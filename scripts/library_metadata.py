"""Reviewed, version-checked local Zotero 10 metadata writes; no UI automation.

Uses the official Local API. Authorization is granted by Zotero's own dialog.
Only explicitly remembered grants are cached in Windows Credential Manager.
This is not an automatic metadata searcher.
"""
from __future__ import annotations
import argparse
import copy
import hashlib
import json
import re
import socket
import sys
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from local_auth import API_BASE, APP_NAME, WindowsCredentialStore, StoreUnavailable, valid_key, recovery_hint, write_receipt


class Blocked(ValueError):
    pass


class APIError(Blocked):
    def __init__(self, code, method, path, *, denied=False):
        self.code = code
        self.denied = denied
        super().__init__('Local API HTTP ' + str(code) + ' for ' + method + ' ' + path.split('?')[0])


class AuthorizationError(Blocked):
    def __init__(self, status, message):
        self.status = status
        super().__init__(message)


def norm(value):
    return re.sub(r'\W', '', unicodedata.normalize('NFKC', value or '').casefold())


def doi(value):
    value = (value or '').strip().casefold()
    return re.sub(r'^https?://(?:dx\.)?doi\.org/', '', value).rstrip(' .;,')


def matches(data, changes):
    return all(data.get(k, '') == v for k, v in changes.items())


def duplicate_candidates(data, items):
    """Both title and DOI matter, even when one record lacks a DOI."""
    title, identifier = norm(data.get('title')), doi(data.get('DOI'))
    return [i for i in items if i['data'].get('itemType') not in ('note', 'attachment', 'annotation')
            and ((title and norm(i['data'].get('title')) == title)
                 or (identifier and doi(i['data'].get('DOI')) == identifier))]


def prepare(plan, items):
    if plan.get('schema') != 1 or plan.get('reviewed') is not True:
        raise Blocked('A reviewed schema-1 plan is required')
    operations = plan.get('operations', [])
    if not operations or len(operations) > 50:
        raise Blocked('One reviewed batch must contain 1-50 operations')
    by_key = {i['key']: i for i in items}
    keys = [o.get('key') for o in operations]
    if len(set(keys)) != len(keys) or any(not re.fullmatch(r'[A-Z0-9]{8}', k or '') for k in keys):
        raise Blocked('Unique explicit Zotero keys are required')
    writes, states = [], []
    new_records = []
    for op in operations:
        key, changes = op['key'], op.get('data', {})
        if not op.get('sources') or not changes:
            raise Blocked('Each operation needs evidence sources and concrete changes')
        if set(changes) & {'key', 'version', 'deleted', 'parentItem', 'dateAdded', 'dateModified', 'collections', 'tags', 'relations'}:
            raise Blocked('Use the narrow metadata and add-collection interface')
        current = by_key.get(key)
        action = op.get('action')
        add_collections = op.get('add_collections', [])
        if any(not re.fullmatch(r'[A-Z0-9]{8}', c) for c in add_collections):
            raise Blocked('Invalid collection key')
        if action == 'create':
            if not changes.get('title') or changes.get('itemType') not in ('journalArticle', 'standard', 'book', 'report', 'thesis', 'conferencePaper', 'dataset'):
                raise Blocked('Unsupported or incomplete new bibliographic item')
            duplicates = duplicate_candidates(changes, items + new_records)
            if any(i['key'] != key for i in duplicates):
                raise Blocked('Existing DOI/title candidate; review reuse instead of creation: ' + key)
            if current and not matches(current['data'], changes):
                raise Blocked('Preselected creation key already has different data: ' + key)
            new_records.append({'key':key, 'data':changes})
        elif action == 'update':
            if not current or 'itemType' in changes:
                raise Blocked('Update needs an existing item and cannot change its type')
            if not matches(current['data'], changes):
                if current['version'] != op.get('expected_version'):
                    raise Blocked('Item changed after review: ' + key)
                before = op.get('before', {})
                if set(before) != set(changes) or not matches(current['data'], before):
                    raise Blocked('Before-values do not match the reviewed diff: ' + key)
        else:
            raise Blocked('Only create and update are supported')
        already = current and matches(current['data'], changes) and set(add_collections) <= set(current['data'].get('collections', []))
        states.append({'key':key, 'action':action, 'status':'already_verified' if already else 'prepared'})
        if already:
            continue
        merged = copy.deepcopy(current['data']) if current else {'key':key, 'version':0}
        merged.update(changes)
        merged['collections'] = sorted(set(merged.get('collections', [])) | set(add_collections))
        writes.append(merged)
    return writes, states


class Client:
    def __init__(self, auth_mode='auto', auth_timeout=300, auth_store=None, on_auth_state=None):
        if auth_mode not in ('auto', 'once', 'cached') or not 1 <= auth_timeout <= 3600:
            raise Blocked('Invalid authorization mode or timeout')
        self.base = API_BASE
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        self.server_id = None
        self.key = None
        self.auth_mode, self.auth_timeout = auth_mode, auth_timeout
        self.auth_store = auth_store if auth_store is not None else WindowsCredentialStore()
        self.on_auth_state = on_auth_state
        self.auth_source = None
        try:
            _, headers = self.request('', plain=True)
        except APIError as exc:
            if exc.code == 403:
                raise AuthorizationError('communication_disabled', 'Zotero Local API communication is disabled; no write authorization was requested') from None
            raise
        except (TimeoutError, socket.timeout):
            raise AuthorizationError('local_api_timeout', 'Zotero Local API did not respond') from None
        except (urllib.error.URLError, ConnectionError) as exc:
            timed_out = isinstance(getattr(exc, 'reason', None), (TimeoutError, socket.timeout))
            raise AuthorizationError('local_api_timeout' if timed_out else 'local_api_unavailable', 'Cannot connect to Zotero Local API') from None
        self.server_id = headers.get('Zotero-Server-ID')
        if not self.server_id:
            raise AuthorizationError('local_api_incompatible', 'Zotero 10 Local API with a server ID is required')

    def request(self, path, method='GET', payload=None, extra=None, plain=False, timeout=25):
        headers = {'Zotero-API-Version':'3'}
        if self.server_id: headers['Zotero-Server-ID'] = self.server_id
        if self.key and method != 'GET': headers['Zotero-API-Key'] = self.key
        if payload is not None: headers['Content-Type'] = 'application/json'
        headers.update(extra or {})
        req = urllib.request.Request(self.base + path, method=method, headers=headers,
                                     data=json.dumps(payload, ensure_ascii=False).encode() if payload is not None else None)
        try:
            with self.opener.open(req, timeout=timeout) as response:
                body = response.read().decode()
                return (body if plain else json.loads(body) if body else None), response.headers
        except urllib.error.HTTPError as exc:
            # Never log authentication headers, response keys, or arbitrary payloads.
            denied = False
            if path == 'local/authorize' and exc.code == 403:
                try:
                    body = json.loads(exc.read(4096))
                    denied = isinstance(body, dict) and body.get('denied') is True
                except (ValueError, OSError):
                    pass
            raise APIError(exc.code, method, path, denied=denied) from None

    def read_all(self):
        items, headers = self.request('users/0/items?format=json')
        if int(headers.get('Total-Results', len(items))) != len(items):
            raise Blocked('Incomplete library snapshot; refusing duplicate check')
        return items, headers.get('Last-Modified-Version')

    def validate_schema(self, writes):
        allowed_common = {'key','version','itemType','creators','tags','collections','relations','dateAdded','dateModified'}
        schemas = {}
        creators = {}
        collections, _ = self.request('users/0/collections')
        valid_collections = {c['key'] for c in collections}
        for data in writes:
            typ = data['itemType']
            if typ not in schemas:
                fields, _ = self.request('itemTypeFields?itemType='+typ)
                types, _ = self.request('itemTypeCreatorTypes?itemType='+typ)
                schemas[typ] = {f['field'] for f in fields} | allowed_common
                creators[typ] = {c['creatorType'] for c in types}
            if set(data) - schemas[typ]: raise Blocked('Unsupported fields: '+str(sorted(set(data)-schemas[typ])))
            if not set(data.get('collections', [])) <= valid_collections: raise Blocked('Collection missing')
            for person in data.get('creators', []):
                if person.get('creatorType') not in creators[typ] or not (person.get('name') or person.get('lastName')):
                    raise Blocked('Incomplete creator')

    def auth_event(self, state, **extra):
        event = {'state': state, 'next_action': recovery_hint(state), **extra}
        if self.on_auth_state:
            self.on_auth_state(event)
        return event

    def authorize(self, force=False):
        self.key = None
        self.auth_source = None
        store_warning = None
        if self.auth_mode != 'once' and not force:
            try:
                cached = self.auth_store.load(self.server_id)
                if cached:
                    if not valid_key(cached):
                        raise StoreUnavailable('Saved Zotero authorization is malformed')
                    self.key, self.auth_source = cached, 'cached'
                    return self.auth_event('cached_authorization', persistent=True)
            except StoreUnavailable as exc:
                store_warning = str(exc)
        if self.auth_mode == 'cached':
            raise AuthorizationError('authorization_required',
                                     'No usable saved authorization; run local_auth.py authorize interactively')
        if not force:
            self.auth_event('authorization_required', store_warning=store_warning)
        self.auth_event('awaiting_authorization', timeout_seconds=self.auth_timeout, store_warning=store_warning)
        print('Zotero requests write permission. Choose Always Allow to remember it on this computer, '
              'or Allow for this batch only. No library changes yet.', flush=True)
        try:
            result, _ = self.request('local/authorize', method='POST', payload={'appName': APP_NAME}, timeout=self.auth_timeout)
        except APIError as exc:
            if exc.code == 403:
                if exc.denied:
                    raise AuthorizationError('authorization_denied', 'Zotero write authorization was denied; no write submitted') from None
                raise AuthorizationError('authorization_forbidden', 'Zotero refused authorization without a confirmed denial; no write submitted') from None
            if exc.code == 429:
                raise AuthorizationError('authorization_rate_limited', 'Zotero limited authorization prompts; no automatic retry') from None
            raise AuthorizationError('authorization_failed', str(exc)) from None
        except (TimeoutError, socket.timeout):
            raise AuthorizationError('authorization_timeout', 'Authorization timed out; no write submitted. Resume after checking Zotero.') from None
        except (urllib.error.URLError, ConnectionError) as exc:
            timed_out = isinstance(getattr(exc, 'reason', None), (TimeoutError, socket.timeout))
            raise AuthorizationError('authorization_timeout' if timed_out else 'authorization_unavailable',
                                     'Zotero authorization did not complete; no write submitted') from None
        if not isinstance(result, dict) or not valid_key(result.get('key')):
            raise AuthorizationError('authorization_failed', 'No valid local write authorization was granted')
        self.key = result['key']
        remembered = result.get('remember') is True
        self.auth_source = 'granted_remembered' if remembered else 'granted_once'
        persistent = False
        if remembered and self.auth_mode != 'once':
            try:
                self.auth_store.save(self.server_id, self.key)
                persistent = True
            except StoreUnavailable as exc:
                store_warning = str(exc)
        return self.auth_event('authorization_granted', remembered=remembered, persistent=persistent,
                               store_warning=store_warning)

    def invalidate_authorization(self):
        warning = None
        try:
            # Avoid deleting a newer grant stored by another task.
            if self.auth_store.load(self.server_id) == self.key:
                self.auth_store.delete(self.server_id)
        except StoreUnavailable as exc:
            warning = str(exc)
        self.key = None
        self.auth_source = None
        self.auth_event('authorization_expired', store_warning=warning)
        print('Zotero rejected the saved authorization. ' + recovery_hint('authorization_expired'), flush=True)


def run(plan, report, apply=False, *, auth_mode='auto', auth_timeout=300, resume=False):
    report = Path(report)
    plan_hash = hashlib.sha256(json.dumps(plan, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    previous = None
    if report.exists():
        if not resume:
            raise Blocked('Report exists; use --resume for the exact same reviewed plan, or choose a fresh report')
        previous = json.loads(report.read_text(encoding='utf-8'))
        if previous.get('plan_sha256') != plan_hash:
            raise Blocked('Resume requires the exact same reviewed plan')
    elif resume:
        raise Blocked('No saved report to resume')
    receipt = {'schema': 2, 'server_id': plan.get('server_id'), 'plan_sha256': plan_hash,
               'operations': [], 'write_count': 0, 'write_requests': 0, 'status': 'checking',
               'authorization_mode': auth_mode, 'authorization_events': [], 'attempts': []}
    if previous:
        receipt['attempts'] = previous.get('attempts', []) + [{k: v for k, v in previous.items() if k != 'attempts'}]
    def save():
        receipt['phase'] = phase
        receipt['next_action'] = recovery_hint(receipt['status'])
        write_receipt(report, receipt)
    def auth_state(event):
        receipt['authorization_events'].append(event)
        receipt['status'] = event['state']
        save()
    client = None
    phase = 'preflight'
    try:
        save()
        client = Client(auth_mode=auth_mode, auth_timeout=auth_timeout, on_auth_state=auth_state)
        if plan.get('server_id') != client.server_id:
            raise Blocked('Plan belongs to a different library instance')
        items, version = client.read_all()
        writes, states = prepare(plan, items)
        client.validate_schema(writes)
        receipt.update(operations=states, planned_write_count=len(writes), status='planned',
                       before=[i for i in items if i['key'] in {o['key'] for o in plan['operations']}])
        save()
        if not apply or not writes:
            if not writes: receipt['status'] = 'already_verified'
            return receipt
        # At most one renewed prompt, only for an explicitly rejected cached key.
        # No retry after denial, timeout, or an uncertain write result.
        for attempt in range(2):
            phase = 'authorization'
            client.authorize(force=attempt > 0)
            phase = 'prewrite_check'
            items, version = client.read_all()
            writes, states = prepare(plan, items)
            client.validate_schema(writes)
            receipt['operations'] = states
            receipt['remaining_write_count'] = len(writes)
            if not writes:
                receipt['status'] = 'already_verified'
                return receipt
            if not version: raise Blocked('Missing library version')
            phase = 'write'
            receipt['status'] = 'writing'
            receipt['write_requests'] += 1
            save()
            source = client.auth_source
            try:
                result, _ = client.request('users/0/items', method='POST', payload=writes,
                                          extra={'If-Unmodified-Since-Version': str(version)})
                receipt['write_response'] = result
                receipt['write_count'] = len(writes)
                break
            except APIError as exc:
                if exc.code != 401:
                    raise
                client.invalidate_authorization()
                if attempt == 0 and source == 'cached' and auth_mode == 'auto':
                    continue
                raise AuthorizationError('authorization_expired', 'Zotero rejected the authorization; no automatic write retry') from None
        phase = 'readback'
        receipt['status'] = 'requires_readback'
        save()
        after, _ = client.read_all()
        by_key = {i['key']:i for i in after}
        receipt['after']=[by_key[o['key']] for o in plan['operations'] if o['key'] in by_key]
        for op, state in zip(plan['operations'], states):
            record=by_key.get(op['key'])
            good=record and matches(record['data'],op['data']) and set(op.get('add_collections',[])) <= set(record['data'].get('collections',[]))
            state['status']='verified' if good else 'unverified'
        receipt['status']='pass' if all(s['status']=='verified' for s in states) else 'partial'
    except KeyboardInterrupt:
        receipt['status'] = ('unknown_requires_readback' if phase in ('write', 'readback') else
                             'authorization_interrupted' if phase == 'authorization' else 'interrupted')
        receipt['error'] = 'Interrupted by user; inspect the saved phase before resuming'
        raise
    except AuthorizationError as exc:
        receipt['status'], receipt['error'] = exc.status, str(exc)
        raise
    except Exception as exc:
        rejected = isinstance(exc, APIError) and exc.code in (400, 401, 403, 404, 409, 412, 428, 429)
        uncertain = phase == 'readback' or (phase == 'write' and not rejected)
        receipt['status'] = 'unknown_requires_readback' if uncertain else 'blocked'
        receipt['error'] = str(exc)
        raise
    finally:
        if client is not None: client.key=None
        receipt['phase'] = phase
        save()
    return receipt


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan',type=Path,required=True)
    parser.add_argument('--report',type=Path,required=True)
    parser.add_argument('--apply',action='store_true',help='Execute the already-authorized reviewed plan')
    parser.add_argument('--auth-mode', choices=['auto','once','cached'], default='auto',
                        help='Reuse explicit remembered grants; once uses memory only; cached never prompts')
    parser.add_argument('--auth-timeout', type=int, default=300)
    parser.add_argument('--resume', action='store_true', help='Recheck and resume the same plan/report; skip verified operations')
    args=parser.parse_args()
    from check_update import require_supported
    require_supported()
    try:
        result=run(json.loads(args.plan.read_text(encoding='utf-8')),args.report,args.apply,
                   auth_mode=args.auth_mode,auth_timeout=args.auth_timeout,resume=args.resume)
        print(json.dumps({k:result[k] for k in ['status','write_count','operations']},ensure_ascii=False))
        return 0 if result['status'] in ('pass','planned','already_verified') else 2
    except KeyboardInterrupt:
        print('INTERRUPTED: Keep the plan and receipt; inspect the saved phase before using --resume.', file=sys.stderr)
        return 130
    except Exception as exc:
        print('BLOCKED: '+str(exc),file=sys.stderr)
        print(recovery_hint(getattr(exc, 'status', 'blocked')) + ' Keep the plan and receipt for --resume.', file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
