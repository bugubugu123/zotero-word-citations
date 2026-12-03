import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

from docx import Document
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import citations as C
import links
import word_native as N
from word_com_adapter import invoke_refresh


class NativeChecks(unittest.TestCase):
    def setUp(self):
        self.before = {'citations': [{'id': 'unique', 'items': ['uri+locator'],
                        'custom': None, 'text': '[3]'}],
                       'bibliography': 'old bibliography', 'prose': ['Keep appendix'],
                       'style': 'http://www.zotero.org/styles/ieee'}

    def test_style_switch_keeps_identity(self):
        after = copy.deepcopy(self.before)
        after['style'] = 'http://www.zotero.org/styles/elsevier-harvard'
        after['citations'][0]['text'] = '(Smith, 2024)'
        self.assertTrue(all(N.verify_native(self.before, after, after['style']).values()))

    def test_same_counts_wrong_item_or_locator_rejected(self):
        after = copy.deepcopy(self.before)
        after['citations'][0]['items'] = ['other-uri+locator']
        self.assertFalse(all(N.verify_native(self.before, after).values()))

    def test_reinserted_id_rejected(self):
        after = copy.deepcopy(self.before)
        after['citations'][0]['id'] = 'reinserted'
        self.assertFalse(all(N.verify_native(self.before, after).values()))

    def test_prose_loss_rejected(self):
        after = copy.deepcopy(self.before)
        after['prose'] = []
        self.assertFalse(all(N.verify_native(self.before, after).values()))

    def test_roundtrip_display_change_rejected(self):
        after = copy.deepcopy(self.before)
        after['citations'][0]['text'] = '[9]'
        self.assertFalse(all(N.verify_native(self.before, after, exact_display=True).values()))

    def test_noop_and_code_only_changes_do_not_prove_refresh(self):
        old = {'citations': [{'text': '[1]', 'code': 'old'}], 'bibliographies': [{'text': 'Reference'}]}
        current = copy.deepcopy(old)
        current['citations'][0]['code'] = 'new metadata'
        self.assertFalse(N.refresh_ready(old, current, 99, 4))

    def test_refresh_needs_populated_and_stable_results(self):
        old = {'citations': [{'text': '[3]'}], 'bibliographies': [{'text': 'Reference'}]}
        current = copy.deepcopy(old)
        current['citations'][0]['text'] = '[1]'
        self.assertFalse(N.refresh_ready(old, current, 0.1, 4))
        self.assertTrue(N.refresh_ready(old, current, 5, 4))
        current['bibliographies'][0]['text'] = ''
        self.assertFalse(N.refresh_ready(old, current, 5, 4))

    def test_ambiguous_macro_failure_does_not_repeat_request(self):
        word = Mock()
        word.Run.side_effect = RuntimeError('COM result unknown')
        with self.assertRaises(RuntimeError):
            invoke_refresh(word)
        self.assertEqual(word.Run.call_count, 1)

    def test_arbitrary_macro_not_exposed(self):
        word = Mock()
        with self.assertRaises(ValueError):
            invoke_refresh(word, 'DeleteEverything')
        word.Run.assert_not_called()

    def test_only_transient_read_errors_can_retry(self):
        class ComError:
            hresult = -2147352567
            excepinfo = (0, 'Word', 'collection changing', '', 0, -2146822347)
        self.assertTrue(N.transient_read_error(ComError()))
        self.assertFalse(N.transient_read_error(RuntimeError('invalid document')))

    def test_overwrite_and_report_alias_blocked(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp)/'source.docx'
            source.write_bytes(b'unchanged')
            for output, report in ((source, Path(temp)/'report.json'),
                                   (Path(temp)/'out.docx', source)):
                with self.assertRaises(C.Blocked):
                    N.check_paths(source, output, report)
            self.assertEqual(source.read_bytes(), b'unchanged')


class NativePackageChecks(unittest.TestCase):
    def test_snapshot_and_link_target_tampering(self):
        with tempfile.TemporaryDirectory() as temp:
            d = Path(temp)
            doc = Document()
            doc.add_paragraph('中文 Evidence [1].')
            doc.add_heading('参考文献', 1)
            doc.add_paragraph('[1] Smith. A uniquely identifiable scientific paper. 2024. 10.1234/one')
            doc.add_heading('附录', 1)
            doc.add_paragraph('Retain this appendix exactly.')
            source = d/'source.docx'
            doc.save(source)
            library = {'items': [{'key': 'AAAA1111', 'uri': 'http://zotero.org/users/1/items/AAAA1111',
                       'csl': {'title': 'A uniquely identifiable scientific paper', 'DOI': '10.1234/one',
                               'author': [{'family': 'Smith'}], 'issued': {'date-parts': [[2024]]}}}]}
            plan = C.inventory(source, library, {'end_heading': '附录'})
            candidate, linked = d/'candidate.docx', d/'linked.docx'
            C.apply_plan(plan, library, candidate, 'http://www.zotero.org/styles/ieee')
            before = N.native_snapshot(candidate)
            links.link(candidate, linked, end_heading='附录')
            self.assertTrue(all(N.verify_native(before, N.native_snapshot(linked)).values()))
            self.assertTrue(all(N.formatting_checks(linked, '宋体', 'Times New Roman').values()))
            signature = N.link_signature(linked)
            root, entries = C.load_doc(linked)
            bookmark = next(b for b in root.iter(C.W+'bookmarkStart') if b.get(C.W+'name', '').startswith('ZWC_'))
            parent = bookmark.getparent()
            parent.remove(bookmark)
            list(root.iter(C.W+'p'))[-1].append(bookmark)
            bad = d/'wrong-target.docx'
            C.save_doc(bad, root, entries)
            # The anchor still exists: a dangling-link count alone would miss this.
            self.assertEqual(C.inspect_native(bad)['broken_links'], [])
            self.assertNotEqual(signature, N.link_signature(bad))


if __name__ == '__main__':
    unittest.main()
