import copy,json,sys,tempfile,unittest,zipfile
from pathlib import Path
from docx import Document
from lxml import etree as E
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import links

class CoreTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.d=Path(self.temp.name)
        self.lib={'items':[{'key':'AAAA1111','uri':'http://zotero.org/users/1/items/AAAA1111','csl':{'type':'article-journal','title':'A distinct paper about structures','DOI':'10.1234/one','author':[{'family':'Smith'}],'issued':{'date-parts':[[2024]]}}},{'key':'BBBB2222','uri':'http://zotero.org/users/1/items/BBBB2222','csl':{'type':'article-journal','title':'Another distinct scientific paper','DOI':'10.1234/two','author':[{'family':'Jones'}],'issued':{'date-parts':[[2023]]}}}]}
    def tearDown(self):self.temp.cleanup()
    def source(self,body='Evidence [2] and [1–2].',refs=True):
        d=Document();p=d.add_paragraph();half=len(body)//2;p.add_run(body[:half]).bold=True;p.add_run(body[half:])
        if refs:
            d.add_heading('参考文献',1);d.add_paragraph('[1] Smith. A distinct paper about structures. 2024. 10.1234/one');d.add_paragraph('[2] Jones. Another distinct scientific paper. 2023. 10.1234/two')
        d.add_heading('附录',1);d.add_paragraph('PRESERVE_APPENDIX');p=self.d/'source.docx';d.save(p);return p
    def plan(self,p):return C.inventory(p,self.lib,{'end_heading':'附录','allow_drop_uncited_references':True})
    def apply(self,p):
        out=self.d/'out.docx';C.apply_plan(self.plan(p),self.lib,out,'http://www.zotero.org/styles/ieee');return out
    def test_ranges(self):self.assertEqual(C.expand_numbers('1–3，5;3'),[1,2,3,5])
    def test_bad_range(self):
        with self.assertRaises(C.Blocked):C.expand_numbers('3-1')
    def test_mapping_uses_source_numbers(self):self.assertEqual(self.plan(self.source())['occurrences'][0]['keys'],['BBBB2222'])
    def test_chinese_brackets(self):self.assertEqual(len(self.plan(self.source('文献［1，2］。'))['occurrences'][0]['keys']),2)
    def test_split_runs_content_and_appendix(self):
        p=self.source();out=self.apply(p);old,oe=C.load_doc(p);new,ne=C.load_doc(out)
        self.assertEqual(C.text(old),C.text(new));self.assertEqual(C.inspect_native(out)['item_occurrences'],3)
        for n in oe:
            if n not in ('word/document.xml','docProps/custom.xml','[Content_Types].xml','_rels/.rels'):self.assertEqual(oe[n],ne[n])
    def test_missing_number_blocks(self):
        with self.assertRaises(C.Blocked):self.apply(self.source('See [9].'))
    def test_source_changed_blocks(self):
        p=self.source();plan=self.plan(p);d=Document(p);d.add_paragraph('changed');d.save(p)
        with self.assertRaises(C.Blocked):C.apply_plan(plan,self.lib,self.d/'out.docx','http://www.zotero.org/styles/ieee')
    def test_repeated_citation_same_key(self):
        p=self.plan(self.source('See [1], then [1].'));self.assertEqual(p['occurrences'][0]['keys'],p['occurrences'][1]['keys'])
    def test_author_group_and_narrative(self):
        p=self.plan(self.source('See (Smith, 2024; Jones, 2023). Smith (2024).'))
        self.assertEqual([o['status'] for o in p['occurrences']],['resolved','resolved']);self.assertTrue(p['occurrences'][1]['suppress_author'])
    def test_suffix_needs_mapping(self):self.assertEqual(self.plan(self.source('See (Smith, 2024a).'))['occurrences'][0]['status'],'unresolved')
    def test_duplicate_doi_no_guess(self):
        self.lib['items'].append({**self.lib['items'][0],'key':'CCCC3333'});self.assertEqual(self.plan(self.source())['references'][0]['status'],'ambiguous')
    def test_existing_fields_not_reinserted(self):
        out=self.apply(self.source());plan=self.plan(out);self.assertEqual(len(plan['occurrences']),0);self.assertEqual(len(plan['existing']),2)
    def test_links_keep_codes_and_text(self):
        out=self.apply(self.source('See [1–2].'));linked=self.d/'linked.docx';report=links.link(out,linked,end_heading='附录')
        self.assertEqual(report['targets'],2);self.assertEqual(C.inspect_native(linked)['broken_links'],[])
        again=self.d/'again.docx';links.link(linked,again,end_heading='附录')
        self.assertEqual(C.inspect_native(linked)['internal_link_elements'],C.inspect_native(again)['internal_link_elements'])
    def test_short_chinese_title_needs_author_and_year(self):
        c={'title':'圆拱直墙式隧道的内力分析','author':[{'literal':'李平'}],'issued':{'date-parts':[[2009]]}}
        self.assertTrue(links.bibliography_match(c,'[7]李平. 圆拱直墙式隧道的内力分析[D]. 西安, 2009.'))
        self.assertFalse(links.bibliography_match(c,'[7]王平. 圆拱直墙式隧道的内力分析[D]. 西安, 2009.'))
        self.assertFalse(links.bibliography_match(c,'[7]李平. 圆拱直墙式隧道的内力分析[D]. 西安, 2019.'))
        c['DOI']='10.1234/one'
        self.assertFalse(links.bibliography_match(c,'[7]李平. 圆拱直墙式隧道的内力分析. 2009. DOI:10.1234/two'))
    def test_refreshed_number_mismatch_blocks(self):
        out=self.apply(self.source('See [2].'));root,ent=C.load_doc(out)
        f=next(f for f in C.fields(root) if 'data'in f);f['nodes'][0].text='[1]';bad=self.d/'bad.docx';C.save_doc(bad,root,ent)
        with self.assertRaises(C.Blocked):links.link(bad,self.d/'linked.docx',end_heading='附录')
    def test_metadata_properties_preserved(self):
        p=self.source();root,ent=C.load_doc(p);C.set_style(ent,'http://www.zotero.org/styles/ieee');r=E.fromstring(ent['docProps/custom.xml']);n=E.SubElement(r,C.CP+'property',name='CUSTOM_KEEP',pid='99');E.SubElement(n,C.VT+'lpwstr').text='keep';ent['docProps/custom.xml']=C.xml(r)
        C.set_style(ent,'http://www.zotero.org/styles/apa');self.assertIn(b'CUSTOM_KEEP',ent['docProps/custom.xml'])
    def test_manual_exception_not_silently_renumbered(self):
        p=self.source();plan=C.inventory(p,self.lib,{'exclude_citations':['[2]'],'end_heading':'附录'})
        with self.assertRaises(C.Blocked):C.apply_plan(plan,self.lib,self.d/'out.docx','http://www.zotero.org/styles/ieee')
    def test_uncited_bibliography_requires_decision(self):
        p=self.source('See [1].');plan=C.inventory(p,self.lib,{'end_heading':'附录'})
        with self.assertRaises(C.Blocked):C.apply_plan(plan,self.lib,self.d/'out.docx','http://www.zotero.org/styles/ieee')
    def test_no_citations_does_not_replace_bibliography(self):
        with self.assertRaises(C.Blocked):self.apply(self.source('No citation.'))
    def test_conflicting_doi_title_blocks(self):
        r=C.match_reference('A distinct paper about structures. 10.1234/two',self.lib['items']);self.assertEqual(r['status'],'ambiguous')
    def test_separate_numeric_brackets_after_refresh(self):
        out=self.apply(self.source('See [1–2].'));root,ent=C.load_doc(out);f=next(f for f in C.fields(root) if 'data' in f);f['nodes'][0].text='[1], [2]';refreshed=self.d/'refreshed.docx';C.save_doc(refreshed,root,ent)
        report=links.link(refreshed,self.d/'linked.docx',end_heading='附录');self.assertEqual(report['targets'],2)
    def test_word_roundtrip_space_semantics(self):
        p=self.source('Evidence [1–2] appears here.');plan=self.plan(p);out=self.apply(p);root,ent=C.load_doc(out)
        # Simulate Word discarding edge spaces in text nodes lacking xml:space.
        for t in root.iter(C.W+'t'):
            if t.get(C.XML+'space')!='preserve' and t.text:t.text=t.text.strip(' ')
        saved=self.d/'wordlike.docx';C.save_doc(saved,root,ent)
        self.assertTrue(C.verify_plan(plan,saved)['passed'])
    def test_verifier_detects_prose_damage(self):
        p=self.source();plan=self.plan(p);out=self.apply(p);root,ent=C.load_doc(out)
        next(t for t in root.iter(C.W+'t') if 'PRESERVE_APPENDIX' in (t.text or '')).text='lost'
        bad=self.d/'bad.docx';C.save_doc(bad,root,ent);self.assertFalse(C.verify_plan(plan,bad)['passed'])
    def test_font_defaults_preserve_prose_and_emphasis(self):
        p=self.source('证据 Evidence [1–2].');out=self.apply(p);linked=self.d/'linked.docx';links.link(out,linked,end_heading='附录');root,_=C.load_doc(linked)
        fs=C.fields(root);nodes=[n for f in fs if 'data' in f or 'ADDIN ZOTERO_BIBL' in f['code'] for n in f['nodes']]
        self.assertTrue(nodes)
        for n in nodes:
            fonts=n.getparent().find(C.W+'rPr/'+C.W+'rFonts');self.assertEqual(fonts.get(C.W+'eastAsia'),'宋体');self.assertEqual(fonts.get(C.W+'ascii'),'Times New Roman')
        prose=next(t for t in root.iter(C.W+'t') if '证据' in (t.text or ''))
        self.assertIsNone(prose.getparent().find(C.W+'rPr/'+C.W+'rFonts'));self.assertIsNotNone(prose.getparent().find(C.W+'rPr/'+C.W+'b'))
    def test_locator_not_silently_dropped(self):self.assertEqual(self.plan(self.source('See (Smith, 2024, p. 20).'))['occurrences'][0]['status'],'unresolved')
    def test_empty_notes_and_page_footer_preserved(self):
        p=self.source();root,ent=C.load_doc(p)
        footer=E.Element(C.W+'ftr');para=E.SubElement(footer,C.W+'p');para.extend(C.make_field(' PAGE ','1'))
        ent['word/footer1.xml']=C.xml(footer)
        notes=E.Element(C.W+'footnotes');note=E.SubElement(notes,C.W+'footnote',{C.W+'type':'separator'});E.SubElement(E.SubElement(E.SubElement(note,C.W+'p'),C.W+'r'),C.W+'separator')
        ent['word/footnotes.xml']=C.xml(notes)
        staged=self.d/'stories.docx';C.save_doc(staged,root,ent)
        out=self.apply(staged);_,saved=C.load_doc(out)
        self.assertEqual(saved['word/footer1.xml'],ent['word/footer1.xml']);self.assertEqual(saved['word/footnotes.xml'],ent['word/footnotes.xml'])
    def test_header_citation_blocks_even_if_plan_omits_extra_parts(self):
        p=self.source();root,ent=C.load_doc(p);header=E.Element(C.W+'hdr');E.SubElement(header,C.W+'p').append(C.make_run('Evidence [1]'))
        ent['word/header1.xml']=C.xml(header);staged=self.d/'header.docx';C.save_doc(staged,root,ent)
        plan=self.plan(staged);plan['other_parts']=[]
        with self.assertRaises(C.Blocked):C.apply_plan(plan,self.lib,self.d/'out.docx','http://www.zotero.org/styles/ieee')
    def test_nonpage_field_and_authored_note_block(self):
        footer=E.Element(C.W+'ftr');E.SubElement(footer,C.W+'p').extend(C.make_field('ADDIN ZOTERO_ITEM {}','[1]'))
        note=E.Element(C.W+'footnotes');E.SubElement(E.SubElement(note,C.W+'footnote'),C.W+'p').append(C.make_run('Note content'))
        self.assertEqual(C.unsupported_extra_stories({'word/footer1.xml':C.xml(footer),'word/footnotes.xml':C.xml(note)}),['word/footer1.xml','word/footnotes.xml'])
    def test_math_story_text_is_not_empty(self):
        header=E.Element(C.W+'hdr');E.SubElement(header,'{http://schemas.openxmlformats.org/officeDocument/2006/math}t').text='x+1'
        self.assertEqual(C.unsupported_extra_stories({'word/header1.xml':C.xml(header)}),['word/header1.xml'])

if __name__=='__main__':unittest.main()
