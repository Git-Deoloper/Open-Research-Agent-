import unittest
import subprocess
import sys
import json
from pathlib import Path
import research

class TestResearch(unittest.TestCase):
    def item(self, doi='10.1234/a', title='Example'):
        return {'DOI':doi,'title':[title]}
    def test_plan(self):
        self.assertEqual(research.plan(' question ',['evidence','evidence']),['question','question evidence'])
    def test_limits(self):
        with self.assertRaises(ValueError): research.plan('',[])
        with self.assertRaises(ValueError): research.collect('q',[],lambda q,r: [],21)
    def test_duplicate_case_insensitive(self):
        r=research.collect('q',['a'],lambda q,n:[self.item('10.1234/A'),self.item('10.1234/a')])
        self.assertEqual(len(r['sources']),1); self.assertEqual(len(r['sources'][0]['matches']),2)
    def test_rank_fusion(self):
        r=research.collect('q',['a'],lambda q,n:[self.item('10.1234/a'),self.item('10.1234/b')] if q=='q' else [self.item('10.1234/b')])
        self.assertEqual(r['sources'][0]['doi'],'10.1234/b')
    def test_invalid(self):
        for item in [None,{},self.item('http://bad'),{'DOI':'10.1234/a','title':None}]: self.assertIsNone(research.parse(item))
    def test_failures(self):
        def search(q,n):
            if q=='q': raise OSError('offline')
            return [self.item()]
        r=research.collect('q',['a'],search); self.assertEqual(len(r['failures']),1); self.assertIn('incomplete',research.markdown(r))
    def test_encoded_url(self):
        self.assertIn('%28', research.parse(self.item('10.1234/a(b)'))['url'])
    def test_escaping(self):
        self.assertIn(r'\<script\>',research.markdown(research.collect('q',[],lambda q,n:[self.item(title='<script>')])))
    def test_fixture_cli(self):
        p=subprocess.run([sys.executable,'research.py','agent evaluation','--angle','limitations','--fixture','examples/synthetic.json','--format','json'],capture_output=True,text=True)
        self.assertEqual(p.returncode,0,p.stderr); self.assertEqual(len(json.loads(p.stdout)['sources']),2)
    def test_missing_fixture_query(self):
        p=subprocess.run([sys.executable,'research.py','missing','--fixture','examples/synthetic.json','--format','json'],capture_output=True,text=True)
        self.assertEqual(p.returncode,2); self.assertEqual(len(json.loads(p.stdout)['failures']),1)
