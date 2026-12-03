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
import sys

API_BASE = 'http://127.0.0.1:23119/api/'
APP_NAME = 'Zotero Word Citations'


class StoreUnavailable(RuntimeError):
    pass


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


def main():
    from library_metadata import Client
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['status', 'authorize', 'forget'])
    parser.add_argument('--timeout', type=int, default=300)
    args = parser.parse_args()
    if not 1 <= args.timeout <= 3600:
        parser.error('Use a timeout between 1 and 3600 seconds')
    client = None
    try:
        client = Client(auth_timeout=args.timeout)
        if args.action == 'authorize':
            # Authorization only: never perform a dummy library write to test it.
            info = client.authorize()
            result = {'status': 'cached' if info.get('persistent') else 'not_saved', **info,
                      'server_validity': 'not tested by a write', 'library_write_count': 0}
        elif args.action == 'forget':
            client.auth_store.delete(client.server_id)
            result = {'status': 'local_authorization_forgotten', 'library_write_count': 0,
                      'server_revocation': 'Use Zotero Settings > Advanced > Clear Write Authorizations to revoke grants'}
        else:
            key = client.auth_store.load(client.server_id)
            result = {'status': 'cached' if key else 'not_cached', 'library_write_count': 0,
                      'server_validity': 'not tested by a write'}
            key = None
        print(json.dumps(result, ensure_ascii=False))
        return 2 if result['status'] == 'not_saved' else 0
    except Exception as exc:
        print(json.dumps({'status': getattr(exc, 'status', 'blocked'), 'error': str(exc)}, ensure_ascii=False))
        return 2
    finally:
        if client is not None:
            client.key = None


if __name__ == '__main__':
    raise SystemExit(main())
