from pathlib import Path
import sys
import unittest
import tempfile
from docx import Document
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import citations as C
import style_policy as S
import links


class StylePolicyTests(unittest.TestCase):
    def test_numeric_default_uses_2025(self):
        forms = [S.native_form(t) for t in ['[1]', '[1,3]', '［1，3］', '[1–3]']]
        self.assertEqual(S.resolve(forms)['style'], S.STYLES['numeric'])

    def test_native_narrative_and_parenthetical_year(self):
        for text in ['(Smith et al., 2024)', '（2024）', '(2024a)', '张三等（2024）']:
            self.assertEqual(S.resolve([S.native_form(text)])['style'], S.STYLES['author-date'])

    def test_reviewed_static_author_year(self):
        self.assertEqual(S.resolve(['author-year', 'author-date'])['style'], S.STYLES['author-date'])

    def test_explicit_journal_requirement_wins(self):
        result = S.resolve(['numeric', 'author-date'], 'http://www.zotero.org/styles/ieee')
        self.assertFalse(result['default_applied'])
        self.assertEqual(result['style'], 'http://www.zotero.org/styles/ieee')

    def test_mixed_forms_do_not_majority_vote(self):
        with self.assertRaises(C.Blocked):
            S.resolve(['numeric'] * 100 + ['author-date'])

    def test_missing_evidence_blocks(self):
        with self.assertRaises(C.Blocked):
            S.resolve([])

    def test_custom_or_name_only_needs_review(self):
        for text, custom in [('[1]', True), ('Smith et al.', False)]:
            with self.assertRaises(C.Blocked):
                S.native_form(text, custom)

    def test_reviewed_system_can_resolve_unknown(self):
        self.assertEqual(S.resolve([], citation_system='author-date')['style'], S.STYLES['author-date'])

    def test_standard_2025_number_title_without_author(self):
        item={'type':'standard','number':'GB 50010-2010','title':'混凝土结构设计规范'}
        self.assertTrue(links.bibliography_match(item,'[34]GB 50010—2010\u2003混凝土结构设计规范[S].'))
        for wrong in ['GB 50010-2015','GB 50011-2010','GB 50010-20100']:
            self.assertFalse(links.bibliography_match(item,wrong+' 混凝土结构设计规范[S].'))

    def test_long_standard_title_still_requires_correct_edition(self):
        item={'type':'standard','number':'JTG 3370.1—2018','title':'公路隧道设计规范 第一册 土建工程'}
        self.assertTrue(links.bibliography_match(item,'[32]JTG 3370.1-2018 公路隧道设计规范 第一册 土建工程[S].'))
        self.assertFalse(links.bibliography_match(item,'JTG 3370.1-2024 公路隧道设计规范 第一册 土建工程[S].'))
        self.assertFalse(links.bibliography_match(item,'Undergraduate program for urban underground space engineering in China'))

    def test_static_inference_checks_plan_identity(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'source.docx';Document().save(path)
            plan={'sha256':C.digest(path),'occurrences':[{'kind':'author-year','status':'resolved','keys':['KEY1']} ]}
            self.assertEqual(S.infer(path,plan),['author-year'])
            plan['sha256']='stale'
            with self.assertRaises(C.Blocked):S.infer(path,plan)

    def test_bibliography_indent_fix_is_scoped_and_preserves_spacing(self):
        xml='<w:p xmlns:w="'+C.WNS+'"><w:pPr><w:pStyle w:val="Bib"/><w:spacing w:after="60"/><w:ind w:firstLine="360"/></w:pPr></w:p>'
        p=C.E.fromstring(xml);body=C.E.fromstring(xml)
        entries={'docProps/custom.xml':S.STYLES['numeric'].encode(),'word/styles.xml':('<w:styles xmlns:w="'+C.WNS+'"><w:style w:styleId="Bib"><w:pPr><w:ind w:left="504" w:hanging="504"/></w:pPr></w:style></w:styles>').encode()}
        self.assertEqual(links.normalize_bibliography_indents(entries,[p]),1)
        self.assertIsNone(p.find(C.W+'pPr/'+C.W+'ind'))
        self.assertEqual(p.find(C.W+'pPr/'+C.W+'spacing').get(C.W+'after'),'60')
        self.assertEqual(body.find(C.W+'pPr/'+C.W+'ind').get(C.W+'firstLine'),'360')
        entries['docProps/custom.xml']=b'other style'
        self.assertEqual(links.normalize_bibliography_indents(entries,[body]),0)

    def test_inherited_character_indent_isolated_from_normal(self):
        p=C.E.fromstring('<w:p xmlns:w="'+C.WNS+'"><w:pPr><w:pStyle w:val="Bib"/></w:pPr></w:p>')
        xml=('<w:styles xmlns:w="'+C.WNS+'"><w:style w:styleId="Normal"><w:name w:val="Normal"/><w:pPr><w:ind w:firstLine="420" w:firstLineChars="200"/><w:jc w:val="both"/></w:pPr><w:rPr><w:sz w:val="18"/></w:rPr></w:style><w:style w:styleId="Bib"><w:name w:val="Bibliography"/><w:basedOn w:val="Normal"/><w:pPr><w:ind w:left="504" w:hanging="504"/></w:pPr></w:style></w:styles>')
        entries={'docProps/custom.xml':S.STYLES['numeric'].encode(),'word/styles.xml':xml.encode()}
        links.normalize_bibliography_indents(entries,[p]);styles=C.E.fromstring(entries['word/styles.xml'])
        private=styles.xpath('./w:style[@w:styleId="ZWC2025_Bib"]',namespaces=C.NS)[0]
        self.assertIsNone(private.find(C.W+'basedOn'))
        self.assertEqual(private.find(C.W+'pPr/'+C.W+'ind').attrib,{C.W+'left':'504',C.W+'hanging':'504'})
        self.assertEqual(private.find(C.W+'rPr/'+C.W+'sz').get(C.W+'val'),'18')
        self.assertEqual(private.find(C.W+'pPr/'+C.W+'jc').get(C.W+'val'),'left')
        self.assertTrue(styles.xpath('./w:style[@w:styleId="Normal"]/w:pPr/w:ind[@w:firstLineChars="200"]',namespaces=C.NS))
        saved=entries['word/styles.xml'];links.normalize_bibliography_indents(entries,[p]);self.assertEqual(saved,entries['word/styles.xml'])


if __name__ == '__main__':
    unittest.main()
