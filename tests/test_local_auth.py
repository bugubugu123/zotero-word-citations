import contextlib
import copy
import io
import json
import secrets
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.path.insert(0, str(SCRIPTS))
import library_metadata as M
from local_auth import WindowsCredentialStore, StoreUnavailable

TOKEN = 'a' * 32  # Synthetic test credential, never a real Zotero grant.
OTHER = 'b' * 32


class MemoryStore:
    def __init__(self):
        self.values = {}
    def load(self, server): return self.values.get(server)
    def save(self, server, key): self.values[server] = key
    def delete(self, server): self.values.pop(server, None)


class UnavailableStore(MemoryStore):
    def load(self, server): raise StoreUnavailable('Secure storage unavailable')
    def save(self, server, key): raise StoreUnavailable('Secure storage unavailable')


class Server:
    def __init__(self):
        self.server_id = 'test-library'
        self.items = [{'key': key, 'version': 7, 'data': {'key': key, 'version': 7,
                       'itemType': 'journalArticle', 'title': 'Work ' + key, 'collections': [], 'creators': []}}
                      for key in ['ABCD2345', 'WXYZ2345']]
        self.version = 7
        self.grants = [{'key': TOKEN, 'remember': True}]
        self.valid = None
        self.remember = False
        self.prompts = 0
        self.writes = 0
        self.submissions = 0
        self.after_commit_timeout = False
        self.on_authorize = None
        self.reject_all = False
    def request(self, client, path, method='GET', payload=None, **kwargs):
        if not path: return None, {'Zotero-Server-ID': self.server_id}
        if path == 'local/authorize':
            self.prompts += 1
            grant = self.grants.pop(0)
            if isinstance(grant, Exception): raise grant
            self.valid = grant.get('key'); self.remember = grant.get('remember') is True
            if self.on_authorize: self.on_authorize()
            return copy.deepcopy(grant), {}
        if path.startswith('users/0/items?'):
            return copy.deepcopy(self.items), {'Last-Modified-Version': str(self.version)}
        if path == 'users/0/collections': return [], {}
        if path.startswith('itemTypeFields?'):
            return [{'field': v} for v in ['title', 'DOI']], {}
        if path.startswith('itemTypeCreatorTypes?'): return [{'creatorType': 'author'}], {}
        if path == 'users/0/items' and method == 'POST':
            self.submissions += 1
            if client.key != self.valid or self.reject_all:
                raise M.APIError(401, method, path)
            if not self.remember: self.valid = None
            assert kwargs['extra']['If-Unmodified-Since-Version'] == str(self.version)
            self.writes += 1; self.version += 1
            for data in payload:
                item = next(x for x in self.items if x['key'] == data['key'])
                item['data'] = copy.deepcopy(data)
                item['version'] = item['data']['version'] = self.version
            if self.after_commit_timeout:
                self.after_commit_timeout = False
                raise TimeoutError('simulated lost response')
            return {'successful': {str(i): {'key': d['key']} for i, d in enumerate(payload)}, 'failed': {}}, {}
        raise AssertionError((path, method))


class AuthorizationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup)
        self.report = Path(self.tmp.name) / 'receipt.json'
        self.store = MemoryStore(); self.server = Server()
        server, store = self.server, self.store
        class FakeClient(M.Client):
            def __init__(self, **kwargs):
                kwargs.setdefault('auth_store', store)
                super().__init__(**kwargs)
            def request(self, *args, **kwargs): return server.request(self, *args, **kwargs)
        self.Client = FakeClient
        self.plan = {'schema': 1, 'reviewed': True, 'server_id': self.server.server_id,
                     'operations': [{'action': 'update', 'key': 'ABCD2345', 'expected_version': 7,
                      'before': {'DOI': ''}, 'data': {'DOI': '10.1234/example'}, 'sources': ['reviewed source']}]}
    def run_plan(self, **kwargs):
        with patch.object(M, 'Client', self.Client), contextlib.redirect_stdout(io.StringIO()):
            return M.run(self.plan, self.report, **kwargs)
    def receipt(self): return json.loads(self.report.read_text(encoding='utf-8'))

    def test_remembered_grant_reused_across_clients_without_prompt(self):
        self.assertEqual(self.run_plan(apply=True)['status'], 'pass')
        self.plan['operations'][0]['key'] = 'WXYZ2345'
        self.report = self.report.with_name('second.json')
        self.assertEqual(self.run_plan(apply=True)['status'], 'pass')
        self.assertEqual((self.server.prompts, self.server.writes), (1, 2))
        self.assertNotIn(TOKEN, self.report.read_text(encoding='utf-8'))

    def test_allow_once_not_saved(self):
        self.server.grants[0]['remember'] = False
        self.assertEqual(self.run_plan(apply=True)['status'], 'pass')
        self.assertEqual(self.store.values, {})

    def test_remember_requires_literal_true(self):
        self.server.grants[0]['remember'] = 'true'
        self.run_plan(apply=True)
        self.assertEqual(self.store.values, {})

    def test_memory_only_mode_ignores_and_preserves_existing_cache(self):
        self.store.values[self.server.server_id] = OTHER
        self.run_plan(apply=True, auth_mode='once')
        self.assertEqual(self.store.values[self.server.server_id], OTHER)
        self.assertEqual(self.server.prompts, 1)

    def test_dry_run_and_already_applied_need_no_authorization(self):
        self.assertEqual(self.run_plan()['status'], 'planned')
        self.assertEqual(self.server.prompts, 0)
        self.server.items[0]['data']['DOI'] = '10.1234/example'
        self.assertEqual(self.run_plan(apply=True, resume=True)['status'], 'already_verified')
        self.assertEqual((self.server.prompts, self.server.writes), (0, 0))

    def test_cached_mode_missing_key_exits_without_dialog(self):
        with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True, auth_mode='cached')
        self.assertEqual(self.receipt()['status'], 'authorization_required')
        self.assertEqual((self.server.prompts, self.server.writes), (0, 0))

    def test_denial_and_rate_limit_are_recorded_without_retry(self):
        for code, status in [(403, 'authorization_denied'), (429, 'authorization_rate_limited')]:
            with self.subTest(code=code):
                self.report = self.report.with_name(f'{code}.json')
                self.server.grants = [M.APIError(code, 'POST', 'local/authorize')]
                before = self.server.prompts
                with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True)
                self.assertEqual(self.receipt()['status'], status)
                self.assertEqual(self.server.prompts, before + 1)
                self.assertEqual(self.server.writes, 0)

    def test_timeout_is_saved_and_same_plan_can_resume(self):
        self.server.grants = [TimeoutError(), {'key': TOKEN, 'remember': True}]
        with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True)
        self.assertEqual(self.receipt()['status'], 'authorization_timeout')
        self.assertEqual(self.receipt()['write_requests'], 0)
        self.assertEqual(self.run_plan(apply=True, resume=True)['status'], 'pass')
        self.assertEqual(len(self.receipt()['attempts']), 1)
        self.assertEqual(self.server.writes, 1)

    def test_awaiting_state_is_saved_before_prompt(self):
        self.server.on_authorize = lambda: self.assertEqual(self.receipt()['status'], 'awaiting_authorization')
        self.run_plan(apply=True)

    def test_cached_revocation_renews_once_and_rechecks(self):
        self.store.values[self.server.server_id] = OTHER
        self.run_plan(apply=True)
        self.assertEqual((self.server.prompts, self.server.submissions, self.server.writes), (1, 2, 1))
        self.assertEqual(self.store.values[self.server.server_id], TOKEN)

    def test_cached_only_revocation_does_not_prompt(self):
        self.store.values[self.server.server_id] = OTHER
        with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True, auth_mode='cached')
        self.assertEqual(self.receipt()['status'], 'authorization_expired')
        self.assertEqual(self.store.values, {})
        self.assertEqual(self.server.prompts, 0)

    def test_failed_new_grant_does_not_loop(self):
        self.store.values[self.server.server_id] = OTHER
        self.server.reject_all = True
        with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True)
        self.assertEqual((self.server.prompts, self.server.submissions, self.server.writes), (1, 2, 0))

    def test_no_plaintext_fallback_when_secure_store_unavailable(self):
        with contextlib.redirect_stdout(io.StringIO()):
            client = self.Client(auth_store=UnavailableStore())
            info = client.authorize()
        self.assertFalse(info['persistent']); self.assertIn('unavailable', info['store_warning'])
        self.assertEqual(list(Path(self.tmp.name).iterdir()), [])

    def test_another_database_does_not_reuse_key(self):
        self.store.values['a-different-library'] = OTHER
        self.run_plan(apply=True)
        self.assertEqual(self.server.prompts, 1)
        self.assertEqual(self.store.values['a-different-library'], OTHER)

    def test_wrong_server_blocks_before_loading_or_prompting(self):
        self.plan['server_id'] = 'other'
        with self.assertRaises(M.Blocked): self.run_plan(apply=True)
        self.assertEqual((self.server.prompts, self.server.writes), (0, 0))

    def test_metadata_changed_while_waiting_blocks_write(self):
        self.server.on_authorize = lambda: self.server.items[0].update(version=8)
        with self.assertRaises(M.Blocked): self.run_plan(apply=True)
        self.assertEqual(self.receipt()['phase'], 'prewrite_check')
        self.assertEqual(self.server.writes, 0)

    def test_lost_write_response_resumes_by_readback_not_duplicate_write(self):
        self.server.after_commit_timeout = True
        with self.assertRaises(TimeoutError): self.run_plan(apply=True)
        self.assertEqual(self.receipt()['status'], 'unknown_requires_readback')
        self.assertEqual(self.run_plan(apply=True, resume=True)['status'], 'already_verified')
        self.assertEqual((self.server.prompts, self.server.writes), (1, 1))

    def test_resume_with_changed_plan_cannot_overwrite_receipt(self):
        self.run_plan(); before = self.report.read_bytes()
        self.plan['operations'][0]['data']['DOI'] = '10.1234/other'
        with self.assertRaises(M.Blocked): self.run_plan(apply=True, resume=True)
        self.assertEqual(self.report.read_bytes(), before)

    def test_existing_receipt_requires_explicit_resume(self):
        self.run_plan()
        with self.assertRaises(M.Blocked): self.run_plan(apply=True)

    def test_invalid_grant_does_not_leak_into_report_or_output(self):
        self.server.grants = [{'key': TOKEN + 'secret', 'remember': True}]
        with self.assertRaises(M.AuthorizationError): self.run_plan(apply=True)
        self.assertNotIn(TOKEN, self.report.read_text(encoding='utf-8'))
        self.assertEqual(self.store.values, {})

    def test_invalidation_preserves_newer_credential(self):
        client = self.Client(); client.key = OTHER
        self.store.values[self.server.server_id] = TOKEN
        client.invalidate_authorization()
        self.assertEqual(self.store.values[self.server.server_id], TOKEN)


@unittest.skipUnless(sys.platform == 'win32', 'Windows Credential Manager integration')
class WindowsVaultTests(unittest.TestCase):
    def test_native_vault_persists_to_new_process_and_is_removed(self):
        namespace = 'ZoteroWordCitations.Test.' + secrets.token_hex(8)
        server = 'synthetic-vault-test'
        store = WindowsCredentialStore(namespace)
        key = secrets.token_hex(16)
        try:
            self.assertIsNone(store.load(server))
            store.save(server, key)
            self.assertEqual(store.load(server), key)
            script = ('import sys;sys.path.insert(0,sys.argv[1]);from local_auth import WindowsCredentialStore,valid_key;'
                      'assert valid_key(WindowsCredentialStore(sys.argv[2]).load(sys.argv[3]))')
            subprocess.run([sys.executable, '-c', script, str(SCRIPTS), namespace, server], check=True, capture_output=True)
            self.assertIsNone(store.load('different-database'))
        finally:
            store.delete(server)
        self.assertIsNone(store.load(server))


if __name__ == '__main__': unittest.main()
