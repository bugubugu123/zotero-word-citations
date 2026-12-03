import copy
import sys
import tempfile
import unittest
from pathlib import Path
from docx import Document
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import content_audit as A


class ContentAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.base=Path(self.temp.name)
        self.u='http://zotero.org/users/1/items/AAAA1111'
        self.v='http://zotero.org/users/1/items/BBBB2222'
        self.library={'items':[
            {'key':'AAAA1111','uri':self.u,'csl':{'title':'Static strength of grouted structural connections','DOI':'10.1234/a','author':[{'family':'Alpha'}],'issued':{'date-parts':[[2020]]},'abstract':'Only monotonic loading was applied. No cyclic tests were conducted.'}},
            {'key':'BBBB2222','uri':self.v,'csl':{'title':'Cyclic loading of grouted structural connections','DOI':'10.1234/b','author':[{'family':'Beta'}],'issued':{'date-parts':[[2021]]},'abstract':'Cyclic tests showed a twenty percent increase in energy dissipation.'}}]}
        self.source=self.base/'manuscript.docx'
        d=Document();d.add_paragraph('Cyclic tests showed a twenty percent increase in energy dissipation [1].')
        d.add_heading('References',1)
        d.add_paragraph('[1] Alpha. Static strength of grouted structural connections. 2020. 10.1234/a')
        d.add_paragraph('[3] Beta. Cyclic loading of grouted structural connections. 2021. 10.1234/b')
        d.save(self.source)
        self.packet=A.prepare(self.source,self.library,{'input_mode':'numeric'})
        self.row=self.packet['occurrences'][0]
    def tearDown(self):self.temp.cleanup()
    def decision(self,status='insufficient'):
        return {'id':self.row['id'],'claim':self.row['context'],'status':status,
                'reason':'A current-source statement conflicts with the claimed test method; the other paper contains the cited result.',
                'reviewer':'synthetic ground-truth reviewer','limitations':'Synthetic abstracts only; not a real scientific accuracy measurement.',
                'evidence':[],'candidates':[]}
    def proof(self,which):
        ev=self.packet['evidence'][which]
        return {'id':ev['id'],'page':'abstract','quote':ev['pages'][0]['text']}
    def test_swapped_numeric_is_structurally_resolved_but_review_detects_content_issue(self):
        self.assertEqual(self.row['uris'],[self.u])
        self.assertFalse(self.row['mapping_errors'])
        d=self.decision('suspected_mismatch');d['candidates']=[self.v];d['evidence']=[self.proof(0),self.proof(1)]
        report=A.report(self.packet,A.seal(self.packet,[d]))
        self.assertEqual(report['counts'],{'suspected_mismatch':1})
        self.assertEqual(report['automatic_replacements'],0)
    def test_no_evidence_never_auto_passes(self):
        self.assertEqual(A.report(self.packet,{'reviews':[]})['counts'],{'pending':1})
        with self.assertRaises(C.Blocked):A.seal(self.packet,[self.decision('supported')])
    def test_fabricated_quote_blocked(self):
        d=self.decision('contradicted');d['evidence']=[{**self.proof(0),'quote':'Fabricated claim that the paper never contained'}]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_wrong_page_blocked(self):
        d=self.decision('contradicted');d['evidence']=[{**self.proof(0),'page':'99'}]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_other_source_cannot_support_current_citation(self):
        d=self.decision('supported');d['evidence']=[self.proof(1)]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_metadata_only_cannot_prove_support(self):
        self.packet['evidence'][0]['kind']='metadata'
        d=self.decision('supported');d['evidence']=[self.proof(0)]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_unverified_pdf_identity_cannot_support(self):
        self.packet['evidence'][0]['identity_verified']=False
        d=self.decision('supported');d['evidence']=[self.proof(0)]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_mismatch_candidate_requires_own_evidence(self):
        d=self.decision('suspected_mismatch');d['candidates']=[self.v];d['evidence']=[self.proof(0)]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_unchanged_run_reuses_and_changed_evidence_invalidates(self):
        d=self.decision('contradicted');d['evidence']=[self.proof(0)]
        reviews=A.seal(self.packet,[d])
        self.assertEqual(A.report(self.packet,reviews)['reused_reviews'],1)
        self.packet['evidence'][0]['pages'][0]['text']+=' A correction has been issued.'
        self.assertEqual(A.report(self.packet,reviews)['pending_reviews'],1)
    def test_new_candidate_invalidates_insufficient_search(self):
        reviews=A.seal(self.packet,[self.decision()])
        p=A.add_evidence(self.packet,[{'uri':self.v,'kind':'excerpt','source':'local test evidence','identity_verified':True,'identity_basis':'synthetic identity','pages':[{'page':'2','text':'Additional corroborating experimental evidence.'}]}])
        self.assertEqual(A.report(p,reviews)['pending_reviews'],1)
    def test_manuscript_change_blocks_stale_packet(self):
        with self.source.open('ab') as f:f.write(b'changed')
        with self.assertRaises(C.Blocked):A.report(self.packet,{'reviews':[]})
    def test_repeated_same_work_has_distinct_contexts(self):
        d=Document(self.source);d.paragraphs[0].insert_paragraph_before('A different assertion [1].');d.save(self.source)
        p=A.prepare(self.source,self.library,{'input_mode':'numeric'})
        self.assertEqual(len(p['occurrences']),2)
        self.assertNotEqual(p['occurrences'][0]['id'],p['occurrences'][1]['id'])
    def test_native_and_static_inventory_does_not_mutate_source(self):
        plan=C.inventory(self.source,self.library,{'input_mode':'numeric','allow_drop_uncited_references':True})
        output=self.base/'native.docx';C.apply_plan(plan,self.library,output,'http://www.zotero.org/styles/ieee')
        root,entries=C.load_doc(output)
        para=next(root.iter(C.W+'p'));para.append(C.make_run(' Another assertion [3].'))
        mixed=self.base/'mixed.docx';C.save_doc(mixed,root,entries)
        h=C.digest(mixed);p=A.prepare(mixed,self.library,{'input_mode':'numeric'})
        self.assertEqual([r['kind'] for r in p['occurrences']],['native','static'])
        self.assertEqual(h,C.digest(mixed))
    def test_group_incomplete_evidence_is_not_full_support(self):
        self.row['uris'].append(self.v)
        d=self.decision('supported');d['evidence']=[self.proof(0)]
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
        d['status']='partial';self.assertEqual(len(A.seal(self.packet,[d])['reviews']),1)
    def test_cross_library_same_key_not_conflated(self):
        other=copy.deepcopy(self.library['items'][0]);other['uri']='http://zotero.org/users/2/items/AAAA1111'
        self.library['items'].append(other)
        p=A.prepare(self.source,self.library,{'input_mode':'numeric'})
        self.assertTrue(p['occurrences'][0]['mapping_errors'])
    def test_native_embedded_doi_conflict_is_not_silently_accepted(self):
        plan=C.inventory(self.source,self.library,{'input_mode':'numeric','allow_drop_uncited_references':True})
        output=self.base/'native.docx';C.apply_plan(plan,self.library,output,'http://www.zotero.org/styles/ieee')
        self.library['items'][0]['csl']['DOI']='10.9999/different'
        packet=A.prepare(output,self.library,{'input_mode':'numeric'})
        self.assertIn('Embedded native DOI conflicts with current library DOI',packet['occurrences'][0]['mapping_errors'])
    def test_author_year_inventory(self):
        d=Document(self.source);d.paragraphs[0].text='A statement (Alpha 2020).';d.save(self.source)
        p=A.prepare(self.source,self.library,{'input_mode':'author-year'})
        self.assertEqual(p['occurrences'][0]['uris'],[self.u])
    def test_unrelated_claim_rejected(self):
        d=self.decision();d['claim']='Some other paragraph from another document.'
        with self.assertRaises(C.Blocked):A.seal(self.packet,[d])
    def test_evidence_normalization_preserves_inequality(self):
        self.assertEqual(A.clean('<p>x < 5 and y > 3</p>'), 'x < 5 and y > 3')
    def test_internal_source_conflict_needs_both_passages(self):
        p=A.add_evidence(self.packet,[{'uri':self.u,'kind':'excerpt','source':'synthetic source',
            'identity_verified':True,'identity_basis':'Synthetic title and DOI',
            'pages':[{'page':'results','text':'Ductility was unchanged as sleeve length increased.'},
                     {'page':'conclusions','text':'Ductility decreased as sleeve length increased.'}]}])
        ev=p['evidence'][-1]
        d=self.decision('source_conflict')
        d['evidence']=[{'id':ev['id'],'page':q['page'],'quote':q['text'],'stance':s}
                       for q,s in zip(ev['pages'],['conflict','support'])]
        self.assertEqual(A.seal(p,[d])['reviews'][0]['status'],'source_conflict')
        d['evidence'].pop()
        with self.assertRaises(C.Blocked):A.seal(p,[d])
    def test_duplicate_passage_cannot_fake_internal_conflict(self):
        p=A.add_evidence(self.packet,[{'uri':self.u,'kind':'excerpt','source':'synthetic source',
            'identity_verified':True,'identity_basis':'Synthetic title and DOI',
            'pages':[{'page':'results','text':'Ductility was unchanged as sleeve length increased.'}]}])
        ev=p['evidence'][-1];d=self.decision('source_conflict')
        d['evidence']=[{'id':ev['id'],'page':'results','quote':ev['pages'][0]['text'],'stance':s} for s in ['support','conflict']]
        with self.assertRaises(C.Blocked):A.seal(p,[d])
    def test_pdf_ingestion_and_changed_pdf_guard(self):
        from pypdf import PdfWriter
        from pypdf.generic import DictionaryObject,NameObject,DecodedStreamObject
        pdf=self.base/'source.pdf';writer=PdfWriter();page=writer.add_blank_page(width=600,height=800)
        font=DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica')})
        page[NameObject('/Resources')]=DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):font})})
        stream=DecodedStreamObject();stream.set_data(b'BT /F1 12 Tf 30 750 Td (Static strength of grouted structural connections. DOI 10.1234/a. Only monotonic loading was applied.) Tj ET')
        page[NameObject('/Contents')]=writer._add_object(stream)
        with pdf.open('wb') as f:writer.write(f)
        p=A.add_evidence(self.packet,[{'uri':self.u,'kind':'fulltext','path':str(pdf),'source':'synthetic PDF',
            'identity_verified':True,'identity_basis':'Synthetic title and DOI match'}])
        self.assertIn('Only monotonic loading',p['evidence'][-1]['pages'][0]['text'])
        self.assertEqual(p['evidence'][-1]['pages'][0]['page'],'1')
        A.report(p,{'reviews':[]})
        with pdf.open('ab') as f:f.write(b'changed')
        with self.assertRaises(C.Blocked):A.report(p,{'reviews':[]})


if __name__=='__main__':unittest.main()
