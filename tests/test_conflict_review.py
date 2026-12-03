import sys,tempfile,unittest,copy
from pathlib import Path
from docx import Document
from lxml import etree as E
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import content_audit as A
import conflict_review as R
import error_marks as M

class ConflictReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.src=self.root/'source.docx'
        self.a='http://zotero.org/users/1/items/AAAA1111';self.b='http://zotero.org/users/1/items/BBBB2222'
        lib={'items':[{'key':'AAAA1111','uri':self.a,'csl':{'title':'Monotonic testing of concrete joints','DOI':'10.1234/a','abstract':'Only monotonic tests were conducted.'}},
                      {'key':'BBBB2222','uri':self.b,'csl':{'title':'Cyclic testing of concrete joints','DOI':'10.1234/b','abstract':'Cyclic tests measured energy dissipation.'}}]}
        d=Document();d.add_paragraph('Monotonic tests [1].');d.add_paragraph('Cyclic tests [1].');d.add_heading('References',1)
        d.add_paragraph('[1] Monotonic testing of concrete joints. 10.1234/a');d.add_paragraph('[1] Cyclic testing of concrete joints. 10.1234/b');d.save(self.src)
        self.packet=A.prepare(self.src,lib,{'input_mode':'numeric'})
    def tearDown(self):self.temp.cleanup()
    def unresolved(self):return [{'id':r['id'],'outcome':'unresolved','reason':'Both directions remain plausible from accessible evidence','reviewer':'test'} for r in self.packet['occurrences']]
    def resolved(self):
        result=[]
        for row,uri in zip(self.packet['occurrences'],[self.a,self.b]):
            result.append({'id':row['id'],'outcome':'resolved','reason':'Synthetic fixture identifies the experiment type','reviewer':'test',
                'unique_match':True,'selected_uris':[uri],'limitations':'Abstract-only identity, not numerical claim verification',
                'candidate_assessments':[{'uri':u,'result':'selected' if u==uri else 'not_match','reason':'Positive method distinction in synthetic abstracts'} for u in [self.a,self.b]],
                'evidence':[{'id':e['id'],'page':'abstract','quote':e['pages'][0]['text']} for e in self.packet['evidence']]})
        return result
    def test_all_conflicts_collected_and_bibliography_deduplicated_for_marking(self):
        result=R.assess(self.packet,self.unresolved())
        self.assertEqual(result['status'],'blocked_after_review');self.assertFalse(result['identity_preparation_permitted'])
        self.assertEqual(len(result['mark_plan']['marks']),4)
    def test_partial_review_never_permits_global_renumber(self):
        result=R.assess(self.packet,self.unresolved()[:1]);self.assertEqual(result['status'],'review_incomplete');self.assertEqual(len(result['pending_ids']),1)
    def test_resolved_occurrence_not_marked_while_shared_candidate_stays_marked(self):
        d=self.resolved();d[1]=self.unresolved()[1];r=R.assess(self.packet,d)
        self.assertFalse(r['identity_preparation_permitted'])
        self.assertEqual(len([m for m in r['mark_plan']['marks'] if m['role']=='citation']),1)
        self.assertEqual(len([m for m in r['mark_plan']['marks'] if m['role']=='reference']),2)
    def test_unique_evidence_backed_location_decisions(self):
        r=R.assess(self.packet,self.resolved());self.assertTrue(r['identity_preparation_permitted'])
        self.assertEqual(r['automatic_replacements'],0);self.assertFalse(r['mark_plan']['marks'])
    def test_keywords_metadata_cannot_resolve(self):
        self.packet['evidence'][0]['kind']='metadata'
        with self.assertRaises(C.Blocked):R.assess(self.packet,self.resolved())
    def test_unavailable_or_plausible_competitor_blocks(self):
        d=self.resolved();d[0]['candidate_assessments'][1]['result']='unavailable'
        with self.assertRaises(C.Blocked):R.assess(self.packet,d)
    def test_fabricated_quote_rejected(self):
        d=self.resolved();d[0]['evidence'][0]['quote']='This passage does not exist in the source.'
        with self.assertRaises(C.Blocked):R.assess(self.packet,d)
    def test_ambiguous_cannot_claim_unchanged(self):
        d=self.unresolved();d[0]['outcome']='unchanged'
        with self.assertRaises(C.Blocked):R.assess(self.packet,d)
    def test_missing_bibliography_marks_body_only(self):
        p=copy.deepcopy(self.packet);p['occurrences'][0]['candidate_references']=[];p['references']=[];p['structural_issues']=[]
        r=R.assess(p,self.unresolved());self.assertEqual(len(r['missing_reference_targets']),1)
    def test_red_yellow_preserves_prose_package_and_field_codes(self):
        plan=R.assess(self.packet,self.unresolved())['mark_plan'];out=self.root/'marked.docx'
        r=M.apply(plan,out,self.root/'mark.json');self.assertEqual(r['status'],'marked_xml_verified')
        before,be=C.load_doc(self.src);after,ae=C.load_doc(out);self.assertEqual(C.text(before),C.text(after))
        for name in be:
            if name!='word/document.xml':self.assertEqual(be[name],ae[name])
        para=next(after.iter(C.W+'p'));normal=next(t for t in para.iter(C.W+'t') if 'Monotonic' in (t.text or ''))
        self.assertIsNone(normal.getparent().find(C.W+'rPr/'+C.W+'highlight'))
    def test_native_field_codes_remain_identical(self):
        root,en=C.load_doc(self.src);p=next(root.iter(C.W+'p'));p.clear()
        p.extend(C.make_field('ADDIN ZOTERO_ITEM CSL_CITATION '+__import__('json').dumps({'citationID':'keep-id','citationItems':[{'uris':[self.a]}]}),'[1]'))
        native=self.root/'native.docx';C.save_doc(native,root,en)
        plan={'schema':1,'reviewed':True,'source':str(native),'source_sha256':C.digest(native),'marks':[{'paragraph':0,'start':0,'end':3,'text':'[1]','role':'citation','error_code':'E_TEST','reason':'test'}]}
        M.apply(plan,self.root/'native-marked.docx',self.root/'native-report.json')
        new,_=C.load_doc(self.root/'native-marked.docx');self.assertEqual([(f['code'],f['text']) for f in C.fields(root)],[(f['code'],f['text']) for f in C.fields(new)])
    def test_stale_source_rejected(self):
        plan=R.assess(self.packet,self.unresolved())['mark_plan'];self.src.write_bytes(self.src.read_bytes()+b'drift')
        with self.assertRaises(C.Blocked):M.apply(plan,self.root/'out.docx',self.root/'r.json')
    def test_revision_range_reported_without_destroying_content(self):
        plan=R.assess(self.packet,self.unresolved())['mark_plan'];root,en=C.load_doc(self.src);E.SubElement(next(root.iter(C.W+'p')),C.W+'ins')
        changed=self.root/'revision.docx';C.save_doc(changed,root,en);plan.update(source=str(changed),source_sha256=C.digest(changed))
        r=M.apply(plan,self.root/'out.docx',self.root/'r.json');self.assertEqual(r['status'],'partial_marks_need_native_repair');self.assertEqual(len(r['unmarked']),1)

if __name__=='__main__':unittest.main()
