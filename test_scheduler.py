from pathlib import Path
import tempfile
import tkinter as tk
import unittest
import time
from scheduler import Scheduler,ROOT
from adapters import CodexAdapter,inventory

class Tests(unittest.TestCase):
    def make(self):
        (ROOT/'work').mkdir(exist_ok=True);s=Scheduler(Path(tempfile.mkdtemp(dir=ROOT/'work')));self.addCleanup(s.close);return s
    def test_real_files_test_acceptance(self):
        s=self.make();ident=s.add('开发求和函数');s.work();self.assertEqual(s.rows()[0]['status'],'completed');self.assertTrue((s.root/'runs'/ident/'acceptance.json').exists())
    def test_resume_checkpoint_without_redeveloping(self):
        s=self.make();ident=s.add('求和');s.work(max_steps=3);solution=s.root/'runs'/ident/'solution.py';stamp=solution.stat().st_mtime_ns;s.work();self.assertEqual(s.rows()[0]['status'],'completed');self.assertEqual(solution.stat().st_mtime_ns,stamp)
    def test_retry_limit(self):
        s=self.make();s.add('求和');s.work(fail_role='developer');row=s.rows()[0];self.assertEqual(row['status'],'failed');self.assertIn('"developer": 3',row['attempts'])
    def test_interrupted_running_recovers(self):
        s=self.make();ident=s.add('求和');s.db.execute('UPDATE jobs SET status="running" WHERE id=?',(ident,));s.db.commit();s.work();self.assertEqual(s.rows()[0]['status'],'completed')
    def test_real_adapter_is_default_denied(self):
        with self.assertRaises(PermissionError):CodexAdapter().run_once('hello',ROOT)
    def test_gui_constructs(self):
        from app import App
        r=tk.Tk();r.withdraw();a=App(r);r.update();r.destroy()
    def test_gui_dispatches_real_mock_workflow(self):
        from app import App
        r=tk.Tk();r.withdraw();a=App(r);a.requirement.set('GUI 演示：开发求和函数');a.add();a.start()
        deadline=time.monotonic()+30
        while a.busy and time.monotonic()<deadline:r.update();time.sleep(.03)
        self.assertFalse(a.busy);s=Scheduler();rows=s.rows();s.close()
        self.assertTrue(any(x['requirement']=='GUI 演示：开发求和函数' and x['status']=='completed' for x in rows));r.destroy()

if __name__=='__main__':unittest.main()
