import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import library_metadata as M
import citations as C


class MetadataPlanTests(unittest.TestCase):
    def setUp(self):
        self.item={'key':'ABCD2345','version':7,'data':{'key':'ABCD2345','version':7,'itemType':'journalArticle','title':'A real work','creators':[{'creatorType':'author','lastName':'Xu','firstName':'Wen-jing'}],'collections':['KEEP2345'],'tags':[{'tag':'retain'}]}}
        self.op={'action':'update','key':'ABCD2345','expected_version':7,'before':{'DOI':''},'data':{'DOI':'10.1234/example'},'sources':['publisher record']}
        self.plan={'schema':1,'reviewed':True,'operations':[self.op]}

    def test_patch_preserves_memberships_tags_and_other_fields(self):
        writes,_=M.prepare(self.plan,[self.item])
        self.assertEqual(writes[0]['collections'],['KEEP2345'])
        self.assertEqual(writes[0]['tags'],self.item['data']['tags'])
        self.assertEqual(writes[0]['creators'],self.item['data']['creators'])

    def test_concurrent_change_blocks(self):
        self.item['version']=8
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])

    def test_timeout_recovery_reuses_confirmed_write(self):
        self.item['version']=8;self.item['data']['DOI']='10.1234/example'
        writes,states=M.prepare(self.plan,[self.item])
        self.assertEqual(writes,[]);self.assertEqual(states[0]['status'],'already_verified')

    def test_wrong_before_value_blocks(self):
        self.op['before']['DOI']='10.9999/different'
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])

    def test_missing_doi_title_duplicate_blocks_creation(self):
        self.plan['operations']=[{'action':'create','key':'NEWK2345','data':{'itemType':'journalArticle','title':'A real work','DOI':'10.1234/example'},'sources':['publisher record']}]
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])

    def test_duplicate_create_inside_batch_blocks(self):
        op={'action':'create','key':'NEWK2345','data':{'itemType':'standard','title':'A standard','number':'GB 1234-2010'},'sources':['standard front matter']}
        second=copy.deepcopy(op);second['key']='NEWK2346'
        self.plan['operations']=[op,second]
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[])

    def test_no_evidence_or_unreviewed_plan_blocks(self):
        self.op['sources']=[]
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])
        self.op['sources']=['source'];self.plan['reviewed']=False
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])

    def test_no_delete_or_collection_removal(self):
        self.op['data']['deleted']=1
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])
        self.op['data']={'collections':[]}
        with self.assertRaises(M.Blocked):M.prepare(self.plan,[self.item])

    def test_reference_doi_and_empty_library_doi_are_not_a_conflict(self):
        item={'key':'ABCD2345','csl':{'title':'Connection performance of restrained deformed grouted sleeve splice'}}
        result=C.match_reference('Liu 2018. Connection performance of restrained deformed grouted sleeve splice. 10.1177/1369433217719987.',[item])
        self.assertEqual(result['status'],'resolved')
        self.assertEqual(result['metadata_missing'],['DOI'])

    def test_existing_different_doi_still_blocks(self):
        item={'key':'ABCD2345','csl':{'title':'Connection performance of restrained deformed grouted sleeve splice','DOI':'10.1234/different'}}
        result=C.match_reference('Connection performance of restrained deformed grouted sleeve splice. 10.1177/1369433217719987.',[item])
        self.assertEqual(result['status'],'ambiguous')


if __name__=='__main__':unittest.main()
