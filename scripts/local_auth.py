"""Remember explicitly granted Zotero keys in the current user's Windows vault.

No plaintext fallback, key export, or UI automation. Non-Windows runs can still
use one-shot authorization through library_metadata.Client.
"""
from __future__ import annotations
import argparse
import ctypes
from ctypes import wintypes
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

API_BASE = 'http://127.0.0.1:23119/api/'
APP_NAME = 'Zotero Word Citations'


def recovery_hint(status):
    """Nonsecret, actionable guidance shared by setup and reviewed writes."""
    return {
        'checking': 'Checking the local connection; no library changes yet.',
        'cached': 'A credential is stored, but server acceptance is unverified until an authorized write.',
        'not_cached': 'No saved grant. Optionally run local_auth.py authorize and decide in Zotero yourself.',
        'not_saved': 'Preauthorization was not saved. The next write needs a new grant; use Always Allow only if you want reuse.',
        'cached_authorization': 'Reusing a saved grant; Zotero may reject it if revoked.',
        'awaiting_authorization': 'Confirm or deny in Zotero yourself. Do not start another request while this one is waiting.',
        'authorization_granted': 'Zotero returned a grant. Recheck the reviewed changes before writing.',
        'authorization_required': 'No usable saved grant. Run local_auth.py authorize interactively before resuming.',
        'authorization_expired': 'Zotero rejected the grant. Auto mode permits one new manual confirmation; otherwise stop and reauthorize.',
        'authorization_denied': 'Permission was denied. No automatic retry; resume only if the user decides to authorize again.',
        'authorization_timeout': 'No write submitted. Check and dismiss any stale Zotero dialog, then explicitly retry or resume.',
        'authorization_rate_limited': 'Stop opening dialogs. Retry later only after the user decides to continue.',
        'authorization_unavailable': 'Check that Zotero is running and Local API communication is enabled, then explicitly retry.',
        'authorization_forbidden': 'Zotero returned HTTP 403 without confirming denial. Check communication settings and the dialog before retrying.',
        'authorization_failed': 'No valid grant returned. Check Zotero and explicitly retry; do not assume permission was granted.',
        'communication_disabled': 'Enable Settings > Advanced > Allow other applications on this computer to communicate with Zotero.',
        'local_api_unavailable': 'Open Zotero and check the local connection. Existing results are retained.',
        'local_api_timeout': 'Zotero did not respond. Check the application before explicitly retrying.',
        'local_api_incompatible': 'Use Zotero 10+ with the official Local API and a database server ID.',
        'secure_storage_unavailable': 'Secure storage cannot be used. Interactive writes can use a grant in memory; no plaintext fallback is used.',
        'authorization_interrupted': 'Authorization was interrupted before any item write. Check any remaining Zotero dialog before retrying.',
        'interrupted': 'The operation was interrupted. Inspect the saved phase before resuming.',
        'unknown_requires_readback': 'A write may have completed. Resume the SAME reviewed plan and report to read back first; never blindly repeat writes.',
        'local_authorization_forgotten': 'Only the local cache was removed. Revoke server grants in Zotero with Clear Write Authorizations if desired.',
        'blocked': 'Inspect the recorded error and retained results before retrying.',
        'partial': 'Inspect per-item readback and resolve conflicts before continuing to Word.',
    }.get(status, '')


def write_receipt(path, result):
    """Atomically save a nonsecret receipt; the caller owns overwrite policy."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, pending = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(result, stream, ensure_ascii=False, indent=2)
        os.replace(pending, path)
    finally:
        if os.path.exists(pending): os.unlink(pending)


class StoreUnavailable(RuntimeError):
    status = 'secure_storage_unavailable'


def valid_key(value):
    return isinstance(value, str) and len(value) == 32 and all(33 <= ord(c) <= 126 for c in value)


class WindowsCredentialStore:
    """A generic credential, scoped to endpoint, Zotero database, and OS user."""
    def __init__(self, namespace='ZoteroWordCitations.LocalAPI.v1'):
        self.namespace = namespace
        self._api = None

    def target(self, server_id):
        if not isinstance(server_id, str) or not server_id:
            raise StoreUnavailable('Missing Zotero database identity')
        scope = hashlib.sha256((API_BASE + '\0' + server_id).encode()).hexdigest()
        return self.namespace + ':' + scope

    def _init(self):
        if self._api is not None:
            return
        if sys.platform != 'win32':
            raise StoreUnavailable('Persistent authorization requires Windows Credential Manager')
        class Credential(ctypes.Structure):
            _fields_ = [('Flags', wintypes.DWORD), ('Type', wintypes.DWORD),
                        ('TargetName', wintypes.LPWSTR), ('Comment', wintypes.LPWSTR),
                        ('LastWritten', wintypes.FILETIME), ('CredentialBlobSize', wintypes.DWORD),
                        ('CredentialBlob', ctypes.POINTER(ctypes.c_ubyte)), ('Persist', wintypes.DWORD),
                        ('AttributeCount', wintypes.DWORD), ('Attributes', ctypes.c_void_p),
                        ('TargetAlias', wintypes.LPWSTR), ('UserName', wintypes.LPWSTR)]
        try:
            api = ctypes.WinDLL('Advapi32.dll', use_last_error=True)
            pointer = ctypes.POINTER(Credential)
            api.CredReadW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.POINTER(pointer)]
            api.CredReadW.restype = wintypes.BOOL
            api.CredWriteW.argtypes = [pointer, wintypes.DWORD]
            api.CredWriteW.restype = wintypes.BOOL
            api.CredDeleteW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD]
            api.CredDeleteW.restype = wintypes.BOOL
            api.CredFree.argtypes = [ctypes.c_void_p]
            api.CredFree.restype = None
            self._api, self._credential = api, Credential
        except (OSError, AttributeError):
            raise StoreUnavailable('Windows Credential Manager is unavailable') from None

    def load(self, server_id):
        self._init()
        result = ctypes.POINTER(self._credential)()
        if not self._api.CredReadW(self.target(server_id), 1, 0, ctypes.byref(result)):
            if ctypes.get_last_error() == 1168:  # ERROR_NOT_FOUND
                return None
            raise StoreUnavailable('Cannot read the saved Zotero authorization')
        try:
            record = result.contents
            if record.CredentialBlobSize != 32 or not record.CredentialBlob:
                raise StoreUnavailable('Saved Zotero authorization is malformed')
            try:
                key = ctypes.string_at(record.CredentialBlob, record.CredentialBlobSize).decode('ascii')
            except UnicodeError:
                raise StoreUnavailable('Saved Zotero authorization is malformed') from None
            if not valid_key(key):
                raise StoreUnavailable('Saved Zotero authorization is malformed')
            return key
        finally:
            self._api.CredFree(result)

    def save(self, server_id, key):
        if not valid_key(key):
            raise StoreUnavailable('Invalid Zotero authorization format')
        self._init()
        blob = (ctypes.c_ubyte * 32).from_buffer_copy(key.encode('ascii'))
        record = self._credential()
        record.Type = 1  # CRED_TYPE_GENERIC
        record.TargetName = self.target(server_id)
        record.Comment = 'Zotero Local API: user selected Always Allow'
        record.CredentialBlobSize = 32
        record.CredentialBlob = ctypes.cast(blob, ctypes.POINTER(ctypes.c_ubyte))
        record.Persist = 2  # Same Windows user on this computer; no roaming.
        record.UserName = APP_NAME
        if not self._api.CredWriteW(ctypes.byref(record), 0):
            raise StoreUnavailable('Cannot securely save the Zotero authorization')

    def delete(self, server_id):
        self._init()
        if not self._api.CredDeleteW(self.target(server_id), 1, 0) and ctypes.get_last_error() != 1168:
            raise StoreUnavailable('Cannot remove the saved Zotero authorization')


def main(argv=None):
    from library_metadata import Client
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'authorize', 'forget'])
    parser.add_argument('--timeout', type=int, default=300)
    parser.add_argument('--report', type=Path, help='Optional fresh nonsecret setup receipt; never overwrites an existing file')
    parser.add_argument('--renew', action='store_true', help='Explicitly request a fresh grant instead of reusing the cache (authorize only)')
    args = parser.parse_args(argv)
    if args.action == 'authorize':
        from check_update import require_supported
        require_supported()
    if not 1 <= args.timeout <= 3600:
        parser.error('Use a timeout between 1 and 3600 seconds')
    if args.renew and args.action != 'authorize':
        parser.error('--renew is only valid with authorize')
    if args.report and args.report.exists():
        print(json.dumps({'status': 'blocked', 'error': 'Setup report exists; choose a fresh path. Existing results were not changed.'}))
        return 2
    result = {'schema': 1, 'action': args.action, 'status': 'checking', 'library_write_count': 0,
              'server_validity': 'not tested by a write', 'authorization_events': []}
    def save():
        result['next_action'] = recovery_hint(result['status'])
        if args.report: write_receipt(args.report, result)
    def auth_state(event):
        result['authorization_events'].append(event)
        result['status'] = event['state']
        save()
    client = None
    code = 0
    try:
        save()  # Fail before a dialog if the requested receipt cannot be saved.
        client = Client(auth_timeout=args.timeout, on_auth_state=auth_state)
        result['server_id'] = client.server_id
        if args.action == 'authorize':
            # Authorization only: never perform a dummy library write to test it.
            info = client.authorize(force=args.renew)
            result.update(info, status='cached' if info.get('persistent') else 'not_saved')
            if result['status'] == 'not_saved': code = 2
        elif args.action == 'forget':
            client.auth_store.delete(client.server_id)
            result.update(status='local_authorization_forgotten',
                          server_revocation='Use Zotero Settings > Advanced > Clear Write Authorizations to revoke grants')
        else:
            key = client.auth_store.load(client.server_id)
            if key and not valid_key(key): raise StoreUnavailable('Saved Zotero authorization is malformed')
            result['status'] = 'cached' if key else 'not_cached'
            key = None
    except KeyboardInterrupt:
        result.update(status='authorization_interrupted' if result['status'] == 'awaiting_authorization' else 'interrupted')
        code = 130
    except Exception as exc:
        result.update(status=getattr(exc, 'status', 'blocked'), error=str(exc))
        code = 2
    finally:
        if client is not None:
            client.key = None
    try:
        save()
    except OSError:
        result['report_error'] = 'Could not save the setup receipt; retain this console result and choose a writable path.'
        code = 2
    print(json.dumps(result, ensure_ascii=False))
    return code


if __name__ == '__main__':
    raise SystemExit(main())
