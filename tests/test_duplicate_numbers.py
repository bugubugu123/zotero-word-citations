import sys,tempfile,unittest,copy
from pathlib import Path
from docx import Document
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import content_audit as A

class DuplicateNumberTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.source=self.root/'paper.docx'
        self.u='http://zotero.org/users/1/items/AAAA1111';self.v='http://zotero.org/users/1/items/BBBB2222'
        self.lib={'items':[{'key':'AAAA1111','uri':self.u,'csl':{'title':'Monotonic testing of concrete joints','DOI':'10.1234/a','abstract':'Only monotonic tests were conducted.'}},
                           {'key':'BBBB2222','uri':self.v,'csl':{'title':'Cyclic testing of concrete joints','DOI':'10.1234/b','abstract':'Cyclic tests measured energy dissipation.'}}]}
        self.write()
    def tearDown(self):self.temp.cleanup()
    def write(self,same=False,body=None):
        d=Document()
        for s in body or ['Monotonic tests [1].','Cyclic tests [1].']:d.add_paragraph(s)
        d.add_heading('References',1)
        d.add_paragraph('[1] Monotonic testing of concrete joints. 10.1234/a')
        d.add_paragraph('[1] '+('Monotonic testing of concrete joints. 10.1234/a' if same else 'Cyclic testing of concrete joints. 10.1234/b'))
        d.save(self.source)
    def plan(self,extra=None):return C.inventory(self.source,self.lib,{'input_mode':'numeric',**(extra or {})})
    def test_duplicate_list_keeps_all_candidates_and_independent_occurrences(self):
        original=C.digest(self.source);p=self.plan()
        self.assertEqual(len(p['references']),2);self.assertEqual(len(p['structural_issues']),1)
        self.assertEqual(p['structural_issues'][0]['classification'],'ambiguous_number')
        self.assertEqual([o['status'] for o in p['occurrences']],['unresolved','unresolved'])
        for o in p['occurrences']:
            self.assertEqual(o['keys'],[]);self.assertEqual(len(o['candidate_references']),2)
        packet=A.prepare(self.source,self.lib,{'input_mode':'numeric'})
        self.assertNotEqual(*[r['id'] for r in packet['occurrences']])
        self.assertEqual(packet['workload']['identity_review_locations'],2)
        self.assertEqual(packet['occurrences'][0]['candidate_references'][1]['candidate_uris'],[self.v])
        self.assertEqual(C.digest(self.source),original)
    def test_no_false_unused_classification(self):
        p=self.plan();self.assertEqual(p['comparison']['uncited_reference_keys'],[])
        self.assertEqual(p['comparison']['possibly_cited_reference_keys'],['AAAA1111','BBBB2222'])
    def test_repeated_same_work_still_needs_dedup_review(self):
        self.write(same=True);self.assertEqual(self.plan()['structural_issues'][0]['classification'],'same_item_repeated')
    def test_normal_repeated_citation_is_not_conflict(self):
        d=Document(self.source);d.paragraphs[-1].text='[2] Cyclic testing of concrete joints. 10.1234/b';d.save(self.source)
        p=self.plan();self.assertFalse(p['structural_issues']);self.assertTrue(all(o['status']=='resolved' for o in p['occurrences']))
    def test_global_number_override_cannot_hide_different_work(self):
        p=self.plan({'reference_overrides':{'1':'AAAA1111'}})
        self.assertEqual([r['key'] for r in p['references']],['AAAA1111','BBBB2222'])
    def test_apply_blocks_even_after_plan_rows_forged_resolved(self):
        p=self.plan({'allow_drop_uncited_references':True});p['structural_issues']=[]
        for o in p['occurrences']:o.update(status='resolved',keys=['AAAA1111'])
        with self.assertRaises(C.Blocked):C.apply_plan(p,self.lib,self.root/'out.docx','http://www.zotero.org/styles/ieee')
        self.assertFalse((self.root/'out.docx').exists())
    def test_report_lists_conflicts_and_candidates_without_auto_selection(self):
        p=A.prepare(self.source,self.lib,{'input_mode':'numeric'});r=A.report(p,{'reviews':[]});md=A.markdown(r,p)
        self.assertIn('编号冲突 [1]',md);self.assertIn('Cyclic testing',md);self.assertEqual(r['automatic_replacements'],0)
        self.assertEqual(r['counts'],{'pending':2})
    def test_ambiguous_identity_cannot_receive_positive_support(self):
        p=A.prepare(self.source,self.lib,{'input_mode':'numeric'});row=p['occurrences'][0]
        d={'id':row['id'],'claim':row['context'],'status':'supported','reason':'Cannot decide by title alone','reviewer':'test','limitations':'abstract only','evidence':[],'candidates':[]}
        with self.assertRaises(C.Blocked):A.seal(p,[d])
    def test_candidate_text_change_invalidates_previous_insufficiency(self):
        p=A.prepare(self.source,self.lib,{'input_mode':'numeric'});row=p['occurrences'][0]
        d={'id':row['id'],'claim':row['context'],'status':'insufficient','reason':'Identity unresolved','reviewer':'test','limitations':'No full text','evidence':[],'candidates':[]}
        sealed=A.seal(p,[d]);self.assertEqual(A.report(p,sealed)['reused_reviews'],1)
        p=copy.deepcopy(p);p['occurrences'][0]['candidate_references'][1]['text']+=' corrected edition'
        self.assertEqual(A.report(p,sealed)['reused_reviews'],0)

if __name__=='__main__':unittest.main()
