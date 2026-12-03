import sys,tempfile,unittest
from pathlib import Path
from docx import Document
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import citations as C
import run_workspace as R

class RunWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        # Hosted Windows runners may return an 8.3 alias (RUNNER~1) for Temp.
        # Compare canonical directories, as the workspace initializer does.
        self.root=Path(self.temp.name).resolve()
        self.source=self.root/'中文论文.docx';d=Document();d.add_paragraph('Keep original');d.save(self.source)
        self.original=C.digest(self.source)
    def tearDown(self):self.temp.cleanup()
    def test_default_copy_and_process_folder_beside_manuscript(self):
        r=R.initialize(self.source);run=Path(r['run_directory']);copy=Path(r['working_copy'])
        self.assertEqual(run.parent,self.root);self.assertEqual(copy.parent,self.root)
        self.assertEqual(C.digest(copy),self.original);self.assertEqual(C.digest(r['source_snapshot']),self.original)
        self.assertEqual(C.digest(self.source),self.original);self.assertEqual(C.read_json(run/'run.json')['status'],'ready')
        self.assertEqual(Path(r['verified_output']).parent,run)
    def test_repeat_initialization_does_not_overwrite_previous_work(self):
        a=R.initialize(self.source);Path(a['working_copy']).write_bytes(b'user edits')
        b=R.initialize(self.source)
        self.assertNotEqual(a['working_copy'],b['working_copy']);self.assertNotEqual(a['run_directory'],b['run_directory'])
        self.assertEqual(Path(a['working_copy']).read_bytes(),b'user edits');self.assertEqual(C.digest(self.source),self.original)
    def test_explicit_directory(self):
        folder=self.root/'destination';folder.mkdir();r=R.initialize(self.source,folder)
        self.assertEqual(Path(r['working_copy']).parent,folder)
    def test_audit_only_no_delivery_copy(self):
        r=R.initialize(self.source,audit_only=True)
        self.assertIsNone(r['working_copy']);self.assertEqual(list(self.root.glob('*.docx')),[self.source])
    def test_missing_directory_no_silent_fallback(self):
        with self.assertRaises(OSError):R.initialize(self.source,self.root/'missing')
        self.assertEqual(list(self.root.iterdir()),[self.source])
    def test_named_runs_increment_across_dates(self):
        a=R.initialize(self.source,run_date='20261203');b=R.initialize(self.source,run_date='20261204')
        self.assertEqual(Path(a['run_directory']).name,'中文论文_20261203_1')
        self.assertEqual(Path(b['run_directory']).name,'中文论文_20261204_2')
        self.assertEqual(Path(b['working_copy']).name,'中文论文_20261204_2_引用副本.docx')
    def test_sequence_survives_removed_run_and_copy(self):
        import shutil
        a=R.initialize(self.source,run_date='20261203')
        self.assertEqual(Path(a['run_directory']).resolve().parent,self.root.resolve())
        shutil.rmtree(a['run_directory']);Path(a['working_copy']).unlink()
        b=R.initialize(self.source,run_date='20261204');self.assertEqual(b['sequence'],2)
    def test_existing_higher_number_and_new_output_directory(self):
        (self.root/'中文论文_20261120_8').mkdir()
        a=R.initialize(self.source,run_date='20261203');self.assertEqual(a['sequence'],9)
        other=self.root/'elsewhere';other.mkdir()
        b=R.initialize(self.source,other,run_date='20261204');self.assertEqual(b['sequence'],10)
    def test_invalid_date_does_not_create_run(self):
        with self.assertRaises(ValueError):R.initialize(self.source,run_date='20261355')
        self.assertEqual(list(self.root.iterdir()),[self.source])

if __name__=='__main__':unittest.main()
