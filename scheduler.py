"""Bounded persistent role workflow. Default mock executes real local code/tests."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import time
import uuid
from contextlib import contextmanager

ROOT=Path(__file__).resolve().parent
ROLES=['analyst','planner','developer','tester','reviewer']

class Scheduler:
    def __init__(self,root=ROOT):
        self.root=Path(root); self.root.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(self.root/'queue.db',timeout=10)
        self.db.row_factory=sqlite3.Row
        self.db.execute('CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, requirement TEXT, stage INTEGER DEFAULT 0, status TEXT DEFAULT "queued", attempts TEXT DEFAULT "{}", error TEXT, updated REAL)')
        self.db.execute('CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, job TEXT, role TEXT, status TEXT, time REAL)');self.db.commit()
        columns={r[1] for r in self.db.execute('PRAGMA table_info(jobs)')}
        if 'backend' not in columns:self.db.execute('ALTER TABLE jobs ADD COLUMN backend TEXT DEFAULT "mock"')
        self.db.execute('CREATE TABLE IF NOT EXISTS external_calls(job TEXT PRIMARY KEY, status TEXT, time REAL)');self.db.commit()
    def close(self):self.db.close()
    def add(self,requirement,backend='mock'):
        if backend not in ('mock','codex','douyin'):raise ValueError('未知 backend')
        if not requirement.strip() or len(requirement)>4000:raise ValueError('需求应为 1–4000 字符')
        ident=uuid.uuid4().hex
        self.db.execute('INSERT INTO jobs(id,requirement,updated,backend) VALUES(?,?,?,?)',(ident,requirement,time.time(),backend));self.db.commit();return ident
    def rows(self):return [dict(r) for r in self.db.execute('SELECT * FROM jobs ORDER BY updated')]
    def event(self,j,role,status):
        self.db.execute('INSERT INTO events(job,role,status,time) VALUES(?,?,?,?)',(j,role,status,time.time()));self.db.commit()
    @contextmanager
    def lock(self):
        # OS lock is released even after crashes. No deletion of lock files.
        import msvcrt
        f=(self.root/'worker.lock').open('a+b');f.seek(0);f.write(b'0');f.flush();f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:f.close();raise RuntimeError('另一个调度器正在执行')
        try:yield
        finally:f.seek(0);msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1);f.close()
    def work(self,max_steps=30,fail_role=None,adapter=None,confirmed_quota=False):
        if not 1<=max_steps<=100:raise ValueError('步数必须在 1–100')
        self._external_remaining=1
        with self.lock():
            # Only the lock holder recovers interrupted stages; stage is not advanced.
            self.db.execute('UPDATE jobs SET status="queued" WHERE status="running"');self.db.commit()
            for _ in range(max_steps):
                row=self.db.execute('SELECT * FROM jobs WHERE status IN ("queued","retry") ORDER BY updated LIMIT 1').fetchone()
                if not row:break
                job=dict(row); role=ROLES[job['stage']]; tries=json.loads(job['attempts']);tries[role]=tries.get(role,0)+1
                if job['backend']=='codex' and not confirmed_quota:
                    self.db.execute('UPDATE jobs SET status="awaiting_quota_confirmation",error="真实调用未确认无新增费用" WHERE id=?',(job['id'],));self.db.commit();continue
                if tries[role]>3:
                    self.db.execute('UPDATE jobs SET status="failed",error="重试额度耗尽" WHERE id=?',(job['id'],));self.db.commit();continue
                self.db.execute('UPDATE jobs SET status="running",attempts=? WHERE id=?',(json.dumps(tries),job['id']));self.db.commit()
                self.event(job['id'],role,'started')
                try:
                    if fail_role==role:raise RuntimeError('测试注入故障')
                    if job['backend']=='douyin':
                        import sys
                        source_path=str(Path('E:/codex/Douyin-Agent'))
                        if source_path not in sys.path:sys.path.insert(0,source_path)
                        from orchestrator_source import execute_stage
                        execute_stage(job,role,self.root/'runs'/job['id'])
                    elif job['backend']=='codex':self.execute_real(job,role,adapter)
                    else:self.execute(job,role)
                    stage=job['stage']+1; status='completed' if stage==len(ROLES) else 'queued'
                    self.db.execute('UPDATE jobs SET stage=?,status=?,error=NULL,updated=? WHERE id=?',(stage,status,time.time(),job['id']))
                    self.event(job['id'],role,'passed')
                except Exception as e:
                    status=('blocked_external' if role=='analyst' else 'failed') if job['backend']=='codex' else ('failed' if tries[role]>=3 else 'retry')
                    self.db.execute('UPDATE jobs SET status=?,error=?,updated=? WHERE id=?',(status,str(e)[:500],time.time(),job['id']))
                    self.event(job['id'],role,status)
                self.db.commit()
    def execute_real(self,job,role,adapter=None):
        from agent_api import validate_bundle
        folder=self.root/'runs'/job['id'];folder.mkdir(parents=True,exist_ok=True)
        bundle_path=folder/'agent-bundle.json'
        if role=='analyst':
            if bundle_path.exists():bundle=validate_bundle(json.loads(bundle_path.read_text(encoding='utf-8')))
            else:
                if adapter is None:raise PermissionError('未提供真实 AgentAdapter')
                if self.db.execute('SELECT 1 FROM external_calls WHERE job=?',(job['id'],)).fetchone():
                    response=folder/'response.json'
                    if not response.exists():raise RuntimeError('原调用结果未知，无响应文件；禁止重复请求')
                    bundle=validate_bundle(json.loads(response.read_text(encoding='utf-8')))
                else:
                    if self._external_remaining<=0:raise RuntimeError('本批真实调用额度已用完；保留任务，需下一批显式恢复')
                    self._external_remaining-=1
                    self.db.execute('INSERT INTO external_calls VALUES(?,?,?)',(job['id'],'attempted',time.time()));self.db.commit()
                    bundle=validate_bundle(adapter.generate(job['requirement'],folder))
                bundle_path.write_text(json.dumps(bundle,ensure_ascii=False,indent=2),encoding='utf-8')
            (folder/'analysis.json').write_text(json.dumps({'analysis':bundle['analysis'],'backend':getattr(adapter,'name','codex')},ensure_ascii=False),encoding='utf-8')
        elif role=='planner':
            bundle=validate_bundle(json.loads(bundle_path.read_text(encoding='utf-8')))
            (folder/'plan.json').write_text(json.dumps({'tasks':bundle['plan'],'backend':'codex'},ensure_ascii=False),encoding='utf-8')
        elif role=='developer':
            bundle=validate_bundle(json.loads(bundle_path.read_text(encoding='utf-8')))
            (folder/'solution.py').write_text(bundle['solution'],encoding='utf-8')
        elif role=='tester':self.execute(job,role)
        elif role=='reviewer':
            result=json.loads((folder/'test-result.json').read_text(encoding='utf-8'))
            if result['returncode']!=0:raise ValueError('真实 Agent 代码测试不通过')
            (folder/'acceptance.json').write_text(json.dumps({'accepted':True,'backend':'codex','external_calls':1,'checks':['Agent 结构化产物校验','纯函数安全约束','实际 unittest 通过']}),encoding='utf-8')
    def resume_real(self,ident):
        self.db.execute('UPDATE jobs SET status="queued" WHERE id=? AND backend="codex" AND status IN ("blocked_external","awaiting_quota_confirmation")',(ident,));self.db.commit()
    def execute(self,job,role):
        folder=self.root/'runs'/job['id'];folder.mkdir(parents=True,exist_ok=True)
        def save(name,data):(folder/name).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
        if role=='analyst':
            if not any(s in job['requirement'].lower() for s in ['求和','sum','加总']):raise ValueError('Mock 支持求和演示；其他需求需未来接入真实 Agent')
            save('analysis.json',{'requirement':job['requirement'],'contract':'实现 total(values)，仅接受有限数字列表，空列表返回 0，拒绝 bool/非数字/非有限数'})
        elif role=='planner':save('plan.json',{'tasks':['实现 total','执行正常/空值/错误输入测试','按测试退出码验收'],'backend':'deterministic mock','network':False})
        elif role=='developer':
            (folder/'solution.py').write_text('import math\ndef total(values):\n    if not isinstance(values, list): raise TypeError("list required")\n    if any(type(v) not in (int,float) or not math.isfinite(v) for v in values): raise TypeError("finite numbers required")\n    return sum(values)\n',encoding='utf-8')
        elif role=='tester':
            (folder/'test_solution.py').write_text('import unittest\nfrom solution import total\nclass Tests(unittest.TestCase):\n def test_sum(self): self.assertEqual(total([1,2,3]),6)\n def test_empty(self): self.assertEqual(total([]),0)\n def test_negative(self): self.assertAlmostEqual(total([-2,0.5]),-1.5)\n def test_reject(self):\n  for value in ([True],["2"],[float("inf")],None):\n   with self.assertRaises(TypeError): total(value)\n',encoding='utf-8')
            p=subprocess.run([sys.executable,'-B','-m','unittest','-v','test_solution'],cwd=folder,capture_output=True,text=True,timeout=20)
            save('test-result.json',{'returncode':p.returncode,'stdout':p.stdout,'stderr':p.stderr})
            if p.returncode:raise RuntimeError('代码测试失败，参见 test-result.json')
        elif role=='reviewer':
            result=json.loads((folder/'test-result.json').read_text(encoding='utf-8'))
            if result['returncode']!=0 or not (folder/'solution.py').exists():raise ValueError('验收不通过')
            save('acceptance.json',{'accepted':True,'checks':['真实 Python 单元测试通过','产物存在'],'backend':'mock','paid_calls':0})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['demo','work','list']);a=p.parse_args();s=Scheduler()
    try:
        if a.command=='demo':s.add('开发一个列表数字求和函数，包含错误输入测试')
        if a.command in ('demo','work'):s.work()
        print(json.dumps(s.rows(),ensure_ascii=False,indent=2))
    finally:s.close()
