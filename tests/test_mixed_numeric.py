import unittest,tempfile,sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from docx import Document
import citations as C,mixed_numeric as M,word_native as N

class MixedNumericTest(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name)
  src=self.base/'source.docx';d=Document();d.add_paragraph('First [1].');d.add_paragraph('Again [2].');d.add_paragraph('参考文献')
  for x in ('Old A','Old B','Uncited C'):d.add_paragraph(x)
  d.add_paragraph('Appendix');d.add_paragraph('Preserved explanation.');d.save(src)
  root,entries=C.load_doc(src);ps,start,end=C.boundaries(root,end_heading='Appendix')
  old={'citationID':'keep-id','citationItems':[{'id':'old','uris':['http://zotero.org/users/99/items/OLD11111'],'locator':'12','label':'page','prefix':'see ','itemData':{'title':'Old A'}}],'properties':{'plainCitation':'[1]','formattedCitation':'[1]','noteIndex':0}}
  C.replace_span(ps[0],6,9,'[1]',lambda rp:C.make_field('ADDIN ZOTERO_ITEM CSL_CITATION '+json.dumps(old),'[1]',rp))
  C.replace_span(ps[1],6,9,'[2]',lambda rp:C.make_field('REF _RefTest','[2]',rp))
  src2=self.base/'prepared.docx';C.save_doc(src2,root,entries)
  self.lib={'items':[{'key':k,'uri':'http://zotero.org/users/1/items/'+k,'csl':{'id':k,'type':'article-journal','title':t,'author':[{'family':'Smith'}],'issued':{'date-parts':[[2020]]}}} for k,t in [('AAAA1111','A'),('BBBB2222','B'),('CCCC3333','C')]]}
  self.plan={'schema':1,'reviewed':True,'source':str(src2),'sha256':C.digest(src2),'library_sha256':M.library_hash(self.lib),'style':'http://www.zotero.org/styles/ieee','end_heading':'Appendix','native':[{'citation_id':'keep-id','before':old,'keys':['AAAA1111'],'reason':'Reviewed same work'}],'static':[{'paragraph':1,'start':6,'end':9,'text':'[2]','keys':['BBBB2222']}],'reference_fields':[{'paragraph':1,'code':' REF _RefTest ','text':'[2]'}],'references':[{'paragraph':3+i,'number':i+1,'key':k,'text':t} for i,(k,t) in enumerate([('AAAA1111','Old A'),('BBBB2222','Old B'),('CCCC3333','Uncited C')])],'uncited_keys':['CCCC3333']}
 def run_plan(self):return M.prepare(self.plan,self.lib,self.base/'out.docx')
 def test_preserves_semantics_prose_appendix_and_uncited(self):
  result=self.run_plan();self.assertEqual(result['new_citations'],1)
  root,_=C.load_doc(self.base/'out.docx');fs=C.fields(root);native=[f for f in fs if 'data'in f]
  self.assertEqual(native[0]['data']['citationID'],'keep-id');self.assertEqual(native[0]['data']['citationItems'][0]['locator'],'12');self.assertEqual(native[0]['data']['citationItems'][0]['prefix'],'see ')
  self.assertEqual(len(native),2);self.assertFalse(any(f['code'].strip().startswith('REF ') for f in fs))
  self.assertIn('CCCC3333',next(f['code'] for f in fs if 'ZOTERO_BIBL'in f['code']));self.assertIn('Preserved explanation',C.text(root));N.native_snapshot(self.base/'out.docx')
 def test_missing_static_blocks(self):
  self.plan['static']=[]
  with self.assertRaisesRegex(C.Blocked,'coverage'):self.run_plan()
 def test_placeholder_is_discoverable_but_never_completed(self):
  self.run_plan();root,_=C.load_doc(self.base/'out.docx')
  bib=next(f for f in C.fields(root) if 'ZOTERO_BIBL' in f['code'])
  self.assertTrue(bib['text'].strip())
  old={'citations':[{'text':'[8]'}],'bibliographies':[{'text':bib['text']}]}
  current={'citations':[{'text':'[1]'}],'bibliographies':[{'text':bib['text']}]}
  self.assertFalse(N.refresh_ready(old,current,10,4))
  snap=N.native_snapshot(self.base/'out.docx')
  self.assertFalse(N.verify_native(snap,snap)['bibliography_not_placeholder'])
 def test_changed_native_before_blocks(self):
  self.plan['native'][0]['before']['citationItems'][0]['locator']='99'
  with self.assertRaisesRegex(C.Blocked,'before-data'):self.run_plan()
 def test_uncited_cannot_disappear(self):
  self.plan['uncited_keys']=[]
  with self.assertRaisesRegex(C.Blocked,'Uncited'):self.run_plan()
 def test_wrong_number_identity_blocks(self):
  self.plan['static'][0]['keys']=['AAAA1111']
  with self.assertRaisesRegex(C.Blocked,'mapping differs'):self.run_plan()
 def test_unreviewed_ref_is_protected(self):
  self.plan['reference_fields']=[]
  with self.assertRaises(C.Blocked):self.run_plan()
 def test_native_first_bibliography_bookmark_normalization(self):
  self.assertTrue(N.navigation_reached(129,0,True,[(129,0)]))
  self.assertTrue(N.navigation_reached(500,500,True,[(129,0)]))
  self.assertFalse(N.navigation_reached(500,0,True,[(129,0)]))
  self.assertFalse(N.navigation_reached(129,1,True,[(129,0)]))
  self.assertFalse(N.navigation_reached(129,0,False,[(129,0)]))
if __name__=='__main__':unittest.main()
