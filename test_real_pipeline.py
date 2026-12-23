import json
from pathlib import Path
import tempfile
import unittest
from scheduler import Scheduler,ROOT
from agent_api import validate_bundle,CodexCLIAdapter,DeepSeekHarnessAdapter

SOURCE='def total(values):\n if not isinstance(values,list): raise TypeError()\n for v in values:\n  if type(v) not in (int,float) or v!=v or abs(v)==float("inf"): raise TypeError()\n return sum(values)\n'
class TestAdapter:
    name='test-fixture'
    def __init__(self,fail=False):self.calls=0;self.fail=fail
    def generate(self,requirement,workspace):
        self.calls+=1
        if self.fail:raise TimeoutError('fixture timeout')
        return {'analysis':'测试适配器，不是真实 AI','plan':['代码','测试'],'solution':SOURCE}
class RealPipelineTests(unittest.TestCase):
    def make(self):
        (ROOT/'work').mkdir(exist_ok=True);s=Scheduler(Path(tempfile.mkdtemp(dir=ROOT/'work')));self.addCleanup(s.close);return s
    def test_adapter_contract_end_to_end(self):
        s=self.make();ident=s.add('求和','codex');a=TestAdapter();s.work(adapter=a,confirmed_quota=True)
        self.assertEqual(s.rows()[0]['status'],'completed');self.assertEqual(a.calls,1)
        self.assertEqual(json.loads((s.root/'runs'/ident/'test-result.json').read_text())['returncode'],0)
    def test_unknown_result_never_reissued(self):
        s=self.make();ident=s.add('求和','codex');a=TestAdapter(fail=True);s.work(adapter=a,confirmed_quota=True);s.resume_real(ident);s.work(adapter=a,confirmed_quota=True)
        self.assertEqual(a.calls,1);self.assertEqual(s.rows()[0]['status'],'blocked_external')
    def test_default_blocks_before_adapter_call(self):
        s=self.make();s.add('求和','codex');a=TestAdapter();s.work(adapter=a);self.assertEqual(a.calls,0);self.assertEqual(s.rows()[0]['status'],'awaiting_quota_confirmation')
    def test_resume_reuses_bundle(self):
        s=self.make();s.add('求和','codex');a=TestAdapter();s.work(max_steps=2,adapter=a,confirmed_quota=True);s.work(adapter=a,confirmed_quota=True);self.assertEqual(a.calls,1);self.assertEqual(s.rows()[0]['status'],'completed')
    def test_unsafe_output_rejected(self):
        for code in ['import os\n','x=open("secret")','x=().__class__']:
            with self.assertRaises(ValueError):validate_bundle({'analysis':'x','plan':[],'solution':code})
    def test_no_quota_no_codex_spawn(self):
        with self.assertRaises(PermissionError):CodexCLIAdapter().generate('x',ROOT/'work')
        with self.assertRaises(PermissionError):DeepSeekHarnessAdapter().generate('x',ROOT/'work')
        self.assertIn('headless',DeepSeekHarnessAdapter().command('test'))
    def test_batch_has_only_one_new_external_call(self):
        s=self.make();s.add('求和甲','codex');s.add('求和乙','codex');a=TestAdapter();s.work(adapter=a,confirmed_quota=True)
        self.assertEqual(a.calls,1);self.assertEqual(sum(r['status']=='completed' for r in s.rows()),1)
        self.assertEqual(sum(r['status']=='blocked_external' for r in s.rows()),1)

if __name__=='__main__':unittest.main()
