"""Nonblocking release checks. No credentials, manuscript reads or self-updates."""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.error
import urllib.request
from local_auth import write_receipt

REPOSITORY = 'bugubugu123/zotero-word-citations'
RELEASES = 'https://github.com/' + REPOSITORY + '/releases'
API = 'https://api.github.com/repos/' + REPOSITORY + '/releases/latest'
VERSION_FILE = Path(__file__).resolve().parents[1] / 'VERSION'
INTERVAL = 24 * 60 * 60
TIMEOUT = 5
MAX_BYTES = 1024 * 1024


def version(value):
    if not isinstance(value, str) or len(value) > 64 or not re.fullmatch(r'v?(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)', value):
        raise ValueError('Expected a stable numeric major.minor.patch version')
    return tuple(int(n) for n in value.removeprefix('v').split('.'))


def normalized(value):
    return '.'.join(map(str, version(value)))


def cache_directory():
    if sys.platform == 'win32':
        base = Path(os.environ.get('LOCALAPPDATA') or Path.home() / 'AppData' / 'Local')
    else:
        base = Path(os.environ.get('XDG_CACHE_HOME') or Path.home() / '.cache')
    return base / 'ZoteroWordCitations' / 'updates'


def timestamp(value):
    return datetime.fromtimestamp(value, timezone.utc).isoformat() if value else None


def release_info(data):
    """Allowlist public release fields. Notes remain untrusted display text."""
    if not isinstance(data, dict): raise ValueError('Invalid release response')
    if data.get('draft') is not False or data.get('prerelease') is not False:
        raise ValueError('Not a confirmed stable published release')
    v = normalized(data.get('tag_name'))
    url = data.get('html_url')
    if not isinstance(url, str) or not url.startswith(RELEASES + '/tag/'):
        raise ValueError('Invalid release URL')
    assets = []
    if not isinstance(data.get('assets', []), list): raise ValueError('Invalid asset list')
    for asset in data.get('assets', []):
        if not isinstance(asset, dict): raise ValueError('Invalid asset')
        name, download = asset.get('name'), asset.get('browser_download_url')
        if not isinstance(name, str) or not isinstance(download, str): raise ValueError('Invalid asset fields')
        if not download.startswith(RELEASES + '/download/'): raise ValueError('Invalid asset URL')
        if name.endswith('.zip') or name == 'SHA256SUMS.txt':
            assets.append({'name': name[:200], 'browser_download_url': download, 'size': asset.get('size'),
                           'digest': asset.get('digest')})
    title, published, notes = data.get('name') or '', data.get('published_at'), data.get('body') or ''
    if not all(isinstance(x, str) for x in (title, published, notes)): raise ValueError('Invalid release text')
    return {'version': v, 'tag_name': 'v' + v, 'draft': False, 'prerelease': False,
            'name': title[:500], 'published_at': published, 'body': notes[:100000],
            'html_url': url, 'assets': assets}


def fetch_release(timeout=TIMEOUT):
    # Fixed public endpoint and generic headers; no API key or user data is sent.
    request = urllib.request.Request(API, headers={'Accept': 'application/vnd.github+json',
        'User-Agent': 'zotero-word-citations-update-check', 'X-GitHub-Api-Version': '2022-11-28'})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES: raise ValueError('Release response too large')
    return json.loads(raw)


def read_state(path):
    state = {'schema': 1, 'enabled': True, 'reminders': True}
    if not path.exists(): return state
    if path.stat().st_size > MAX_BYTES: raise ValueError('Cache too large')
    data = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(data, dict) or data.get('schema') != 1: raise ValueError('Invalid cache schema')
    for field in ('enabled', 'reminders'):
        if type(data.get(field, True)) is not bool: raise ValueError('Invalid preference')
        state[field] = data.get(field, True)
    for field in ('last_attempt', 'checked_at', 'notified_at'):
        value = data.get(field, 0)
        if type(value) not in (int, float) or not 0 <= value <= 253402300799: raise ValueError('Invalid cache time')
        state[field] = value
    if data.get('release'): state['release'] = release_info(data['release'])
    if data.get('notified_version'): state['notified_version'] = normalized(data['notified_version'])
    if data.get('last_error') in ('network_unavailable', 'timeout', 'rate_limited', 'http_error', 'invalid_response'):
        state['last_error'] = data['last_error']
    return state


def check(*, version_file=VERSION_FILE, cache_dir=None, refresh=False, skip=False,
          enabled=None, reminders=None, mark_notified=None, now=None, fetch=None):
    """Always return a nonfatal result. An agent acknowledges a notice AFTER showing it."""
    now = time.time() if now is None else now
    fetch = fetch_release if fetch is None else fetch
    result = {'status': 'unavailable', 'continue_task': True, 'should_notify': False,
              'source': 'none', 'fresh': False, 'checked_at': None, 'latest_release': None,
              'release_page': RELEASES + '/latest'}
    try:
        current = normalized(Path(version_file).read_text(encoding='utf-8').strip())
    except (OSError, ValueError):
        result.update(status='invalid_local_version', error='Cannot read a stable version from this installation VERSION file')
        return result
    result['current_version'] = current
    if skip:
        result['status'] = 'skipped'
        return result
    directory = Path(cache_dir) if cache_dir is not None else cache_directory()
    path, lock = directory / 'state.json', directory / 'check.lock'
    acquired = False
    try:
        directory.mkdir(parents=True, exist_ok=True)
        # Concurrent task starts must not all call GitHub. No polling or background worker.
        try:
            if lock.exists() and now - lock.stat().st_mtime > 60: lock.unlink()
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            os.close(fd)
            acquired = True
        except FileExistsError:
            result['status'] = 'check_in_progress'
            return result
        try:
            state = read_state(path)
        except (OSError, ValueError):
            # Do not overwrite unreadable preferences or accidentally re-enable checks.
            result['error'] = 'cache_unreadable; keep processing the manuscript and repair the cache explicitly'
            if not refresh: return result
            state = {'schema': 1, 'enabled': True, 'reminders': True}
            result['cache_warning'] = 'Manual refresh used without replacing the unreadable cache'
        writable = 'cache_warning' not in result
        if enabled is not None or reminders is not None or mark_notified is not None:
            if not writable: return result
            if enabled is not None: state['enabled'] = enabled
            if reminders is not None: state['reminders'] = reminders
            if mark_notified is not None:
                target = normalized(mark_notified)
                if state.get('release', {}).get('version') != target:
                    raise ValueError('Only the last verified release can be marked as notified')
                state.update(notified_version=target, notified_at=now)
            write_receipt(path, state)
            result['status'] = 'settings_updated'
            return result
        if not state['enabled'] and not refresh:
            result['status'] = 'disabled'
            return result
        attempt = state.get('last_attempt', 0)
        due = refresh or not attempt or not -60 <= now - attempt < INTERVAL
        if due:
            state['last_attempt'] = now
            if writable:
                try: write_receipt(path, state)  # Persist attempt BEFORE I/O, including failures.
                except OSError:
                    result['cache_warning'] = 'cache_unwritable'
                    if not refresh: return result
                    writable = False
            error = None
            try:
                info = release_info(fetch(TIMEOUT))
            except urllib.error.HTTPError as exc:
                error = 'rate_limited' if exc.code in (403, 429) else 'http_error'
            except TimeoutError:
                error = 'timeout'
            except (urllib.error.URLError, ConnectionError, OSError) as exc:
                error = 'timeout' if isinstance(getattr(exc, 'reason', None), TimeoutError) else 'network_unavailable'
            except (ValueError, TypeError, KeyError):
                error = 'invalid_response'
            if error:
                state['last_error'] = error
            else:
                state.update(release=info, checked_at=now)
                state.pop('last_error', None)
            if writable:
                try: write_receipt(path, state)
                except OSError: result['cache_warning'] = 'cache_unwritable'
            result['source'] = 'network'
        else:
            result['source'] = 'cache'
        result.update(checked_at=timestamp(state.get('checked_at')), last_attempt=timestamp(state.get('last_attempt')),
                      latest_release=state.get('release'))
        if state.get('last_error'):
            result['error'] = state['last_error']
            return result  # A stale known release is not evidence of being up to date.
        if not state.get('release'):
            result['error'] = 'No confirmed release information'
            return result
        result['fresh'] = 0 <= now - state['checked_at'] < INTERVAL
        if not result['fresh']:
            result['error'] = 'No fresh release information'
            return result
        latest = state['release']['version']
        result['status'] = ('update_available' if version(current) < version(latest) else
                            'ahead' if version(current) > version(latest) else 'up_to_date')
        result['should_notify'] = (result['status'] == 'update_available' and state['reminders']
                                   and state.get('notified_version') != latest)
        return result
    except (OSError, ValueError):
        result.update(error='Local update settings could not be read or saved; citation work can continue')
        return result
    finally:
        if acquired:
            try: lock.unlink()
            except OSError: pass


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--refresh', action='store_true', help='User-requested live check; overrides the 24-hour interval and disabled checks')
    mode.add_argument('--skip', action='store_true', help='Skip this check without changing preferences or contacting GitHub')
    mode.add_argument('--disable-checks', dest='enabled', action='store_false', default=None)
    mode.add_argument('--enable-checks', dest='enabled', action='store_true')
    mode.add_argument('--disable-reminders', dest='reminders', action='store_false', default=None)
    mode.add_argument('--enable-reminders', dest='reminders', action='store_true')
    mode.add_argument('--mark-notified', metavar='VERSION', help='Record a version only after the agent actually showed its update notice')
    args = parser.parse_args(argv)
    try:
        result = check(**vars(args))
    except Exception:
        # An optional check must never abort a manuscript job. Never print response bodies/headers.
        result = {'status': 'unavailable', 'continue_task': True, 'should_notify': False,
                  'error': 'Update check could not complete; continue using the installed skill'}
    # ASCII JSON is valid UTF-8 and survives legacy Windows console encodings.
    print(json.dumps(result, ensure_ascii=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
