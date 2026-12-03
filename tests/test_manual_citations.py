import sys,tempfile,unittest
from pathlib import Path
from docx import Document
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import manual_citations as M
import word_native as N
import links

class ManualTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.d=Path(self.tmp.name)
        self.lib={'items':[{'key':'AAAA1111','uri':'http://zotero.org/users/1/items/AAAA1111',
          'csl':{'title':'An identifiable paper about concrete','author':[{'family':'Smith'}],
                 'issued':{'date-parts':[[2024]]},'DOI':'10.1234/one'}}]}
        d=Document();d.add_paragraph('See (Smith, 2024) and (Unknown, 2010).')
        d.add_paragraph('Grant support (52478488, 52220105011).')
        d.add_heading('References',1)
        d.add_paragraph('Smith (2024). An identifiable paper about concrete. 10.1234/one')
        d.add_paragraph('Unknown (2010). Keep this missing manual record.')
        d.add_heading('Appendix',1);d.add_paragraph('Preserve appendix.')
        self.source=self.d/'source.docx';d.save(self.source)
        self.cfg={'input_mode':'author-year','end_heading':'Appendix','preserve_manual_bibliography':True,
                  'exclude_citations':['(Unknown, 2010)']}
    def tearDown(self):self.tmp.cleanup()
    def plan(self):return C.inventory(self.source,self.lib,self.cfg)
    def test_partial_preserves_manual_refs_and_prose(self):
        plan=self.plan();out=self.d/'out.docx'
        result=M.apply_manual(plan,self.lib,out,'http://www.zotero.org/styles/american-society-of-civil-engineers')
        self.assertEqual(result['converted_citation_fields'],1)
        self.assertEqual(result['deferred_citation_groups'],1)
        self.assertEqual(result['manual_reference_paragraphs'],2)
        self.assertTrue(C.verify_plan(plan,out)['passed'])
        snap=N.native_snapshot(out,True,end_heading='Appendix')
        self.assertIn('Keep this missing manual record.',snap['bibliography'])
        with self.assertRaises(C.Blocked):N.native_snapshot(out)
    def test_grant_number_not_author_year(self):
        self.assertEqual(len(self.plan()['occurrences']),2)
    def test_narrative_alias_keeps_author_suppression(self):
        d=Document(self.source);d.paragraphs[0].text='Smith (2024).';d.save(self.source)
        self.cfg['citation_aliases']={'(2024)':['AAAA1111']}
        self.assertTrue(self.plan()['occurrences'][0]['suppress_author'])
    def test_numeric_manual_mode_rejected(self):
        self.cfg['input_mode']='numeric'
        with self.assertRaises(C.Blocked):M.apply_manual(self.plan(),self.lib,self.d/'out.docx','http://www.zotero.org/styles/ieee')
    def test_freezing_bibliography_requires_explicit_plan(self):
        root,entries=C.load_doc(self.source);ps=list(root.find(C.W+'body').iter(C.W+'p'))
        p=ps[3]
        nodes=C.make_field('ADDIN ZOTERO_BIBL {} CSL_BIBLIOGRAPHY','')
        for n in reversed(nodes[:3]):p.insert(0,n)
        p.append(nodes[-1]);frozen=self.d/'existing-bib.docx';C.save_doc(frozen,root,entries)
        self.source=frozen
        with self.assertRaises(C.Blocked):M.apply_manual(self.plan(),self.lib,self.d/'not-written.docx','http://www.zotero.org/styles/apa')
        self.cfg['freeze_existing_bibliography']=True
        result=M.apply_manual(self.plan(),self.lib,self.d/'out.docx','http://www.zotero.org/styles/apa')
        self.assertEqual(result['frozen_bibliography_fields'],1)
        self.assertEqual(C.inspect_native(self.d/'out.docx')['bibliography_fields'],0)
    def test_manual_refresh_needs_changed_native_citations(self):
        a={'citations':[{'text':'(Smith 2024)'}],'bibliographies':[]}
        b={'citations':[{'text':'(Smith, 2024)'}],'bibliographies':[]}
        self.assertFalse(N.refresh_ready(a,a,10,4,True))
        self.assertTrue(N.refresh_ready(a,b,10,4,True))
    def test_cached_page_marker_is_retained_but_hard_break_is_blocked(self):
        root,entries=C.load_doc(self.source)
        run=next(root.iter(C.W+'r'))
        run.insert(0,C.E.Element(C.W+'lastRenderedPageBreak'))
        cached=self.d/'cached.docx';C.save_doc(cached,root,entries);self.source=cached
        out=self.d/'out.docx';plan=self.plan()
        M.apply_manual(plan,self.lib,out,'http://www.zotero.org/styles/american-society-of-civil-engineers')
        result,_=C.load_doc(out)
        self.assertEqual(len(list(result.iter(C.W+'lastRenderedPageBreak'))),1)
        self.assertTrue(C.verify_plan(plan,out)['passed'])
        run.insert(0,C.E.Element(C.W+'br'))
        hard=self.d/'hard.docx';C.save_doc(hard,root,entries);self.source=hard
        with self.assertRaises(C.Blocked):M.apply_manual(self.plan(),self.lib,self.d/'bad.docx','http://www.zotero.org/styles/apa')
    def test_sync_only_year_suffix_in_manual_reference(self):
        out=self.d/'out.docx';plan=self.plan()
        M.apply_manual(plan,self.lib,out,'http://www.zotero.org/styles/american-society-of-civil-engineers')
        root,entries=C.load_doc(out);field=next(f for f in C.fields(root) if 'data' in f)
        field['nodes'][0].text='(Smith, 2024b)'
        refreshed=self.d/'refreshed.docx';C.save_doc(refreshed,root,entries)
        synced=self.d/'synced.docx'
        r=M.sync_year_suffixes(refreshed,synced,end_heading='Appendix')
        self.assertEqual(r['year_suffix_updates'][0]['new'],'2024b')
        snapshot=N.native_snapshot(synced,True,end_heading='Appendix')
        self.assertIn('Smith (2024b)',snapshot['bibliography'])
        self.assertIn('Unknown (2010)',snapshot['bibliography'])
        self.assertTrue(C.verify_plan(plan,synced)['passed'])
    def test_manual_target_font_damage_is_detected(self):
        candidate=self.d/'candidate.docx';linked=self.d/'linked.docx'
        M.apply_manual(self.plan(),self.lib,candidate,'http://www.zotero.org/styles/american-society-of-civil-engineers')
        links.link(candidate,linked,end_heading='Appendix')
        self.assertTrue(all(N.formatting_checks(linked,'宋体','Times New Roman').values()))
        root,entries=C.load_doc(linked)
        bookmark=next(b for b in root.iter(C.W+'bookmarkStart') if b.get(C.W+'name','').startswith('ZWC_'))
        paragraph=next(p for p in bookmark.iterancestors() if p.tag==C.W+'p')
        font=next(paragraph.iter(C.W+'rFonts'));font.set(C.W+'eastAsia','Arial')
        damaged=self.d/'damaged.docx';C.save_doc(damaged,root,entries)
        self.assertFalse(N.formatting_checks(damaged,'宋体','Times New Roman')['font_slots_preserved'])

if __name__=='__main__':unittest.main()
