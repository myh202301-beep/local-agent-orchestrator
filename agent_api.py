"""One structured AI call, deterministic application/test/acceptance stages."""
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Protocol

class AgentAdapter(Protocol):
    name:str
    def generate(self,requirement:str,workspace:Path)->dict: ...

def validate_bundle(value):
    if not isinstance(value,dict) or set(value)!={'analysis','plan','solution'}:raise ValueError('Agent 产物字段不匹配')
    if not isinstance(value['analysis'],str) or not isinstance(value['plan'],list) or not all(isinstance(x,str) for x in value['plan']):raise ValueError('分析/计划格式错误')
    if not isinstance(value['solution'],str) or len(value['solution'])>20000:raise ValueError('代码输出过长或无效')
    import ast
    ast.parse(value['solution'])
    # Demo code is intentionally pure arithmetic; reject imports and operations
    # capable of filesystem/network/process access before executing local tests.
    allowed_calls={'sum','isinstance','type','any','all','len','float','int','TypeError','ValueError','abs','total'}
    tree=ast.parse(value['solution'])
    for n in ast.walk(tree):
        if isinstance(n,(ast.Import,ast.ImportFrom,ast.Attribute,ast.With,ast.AsyncWith,ast.Global,ast.Nonlocal,ast.While)):
            raise ValueError('代码超出演示任务允许的纯函数范围')
        if isinstance(n,ast.Name) and n.id.startswith('__'):raise ValueError('禁止反射访问')
        if isinstance(n,ast.Call) and (not isinstance(n.func,ast.Name) or n.func.id not in allowed_calls):raise ValueError('包含未允许的函数调用')
    return value

class CodexCLIAdapter:
    name='codex'
    def __init__(self,confirmed_quota=False,timeout=90):
        self.confirmed_quota=confirmed_quota;self.timeout=min(max(timeout,10),120)
    def generate(self,requirement,workspace):
        if not self.confirmed_quota:raise PermissionError('未确认仅使用已有额度；未启动真实 Agent')
        exe=shutil.which('codex')
        if not exe:raise RuntimeError('Codex CLI 未安装')
        workspace=Path(workspace).resolve();workspace.mkdir(parents=True,exist_ok=True)
        schema={'type':'object','properties':{'analysis':{'type':'string'},'plan':{'type':'array','items':{'type':'string'}},'solution':{'type':'string'}},'required':['analysis','plan','solution'],'additionalProperties':False}
        schemafile=workspace/'response-schema.json';schemafile.write_text(json.dumps(schema),encoding='utf-8')
        response=workspace/'response.json'
        prompt=('Complete this small Python development task. Return only structured analysis, plan, and full source for solution.py. '
                'Implement total(values), accept a list of finite int/float numbers, return sum, reject bool/nonfinite/non-numbers with TypeError. '
                'Pure function only: no imports, no attribute access, no network, no file I/O, no tools needed. '
                'To detect nonfinite values use abs(v)==float("inf") or v!=v. '
                'Do not read files outside the working directory. Requirement: '+requirement[:4000])
        env={k:v for k,v in os.environ.items() if k not in ('OPENAI_API_KEY','CODEX_API_KEY')}
        env['TEMP']=env['TMP']=str(workspace)
        args=[exe,'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check','--sandbox','read-only','--json','-C',str(workspace),'--output-schema',str(schemafile),'-o',str(response),'-']
        try:
            p=subprocess.run(args,input=prompt,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=self.timeout)
        except subprocess.TimeoutExpired:
            (workspace/'execution.json').write_text(json.dumps({'status':'timeout','resubmit':False}),encoding='utf-8');raise RuntimeError('真实调用超时，禁止自动再次请求') from None
        # Log event types and numeric usage, not arbitrary model messages/headers.
        events=[]
        for line in p.stdout.splitlines():
            try:
                item=json.loads(line);typ=item.get('type')
                if typ in ('thread.started','turn.started','turn.completed','turn.failed','error'):
                    usage={k:v for k,v in item.get('usage',{}).items() if k in ('input_tokens','output_tokens','cached_input_tokens') and isinstance(v,int)}
                    events.append({'type':typ,'usage':usage})
            except (ValueError,TypeError):pass
        (workspace/'execution.json').write_text(json.dumps({'returncode':p.returncode,'events':events,'resubmit':False},indent=2),encoding='utf-8')
        if p.returncode!=0:raise RuntimeError('Codex CLI 未成功完成；参见 execution.json，不自动重发')
        return validate_bundle(json.loads(response.read_text(encoding='utf-8')))

class DeepSeekHarnessAdapter:
    name='dsh'
    def __init__(self,confirmed_quota=False):self.confirmed_quota=confirmed_quota;self.calls=0
    def command(self,prompt):
        exe=Path('D:/Users/myth/AppData/Local/Programs/DeepSeek Harness/DeepSeek Harness.exe')
        entry=exe.parent/'resources/app.asar/dsh/node_modules/@deepseek-ai/dsh-desktop-host/lib/cli.js'
        if not exe.exists():raise FileNotFoundError('未找到已探测的 Harness 安装')
        # Exact launcher entry confirmed from the installed official dsh.cmd.
        return [str(exe),'--expose-internals',str(entry),'headless',prompt]
    def generate(self,requirement,workspace):
        if not self.confirmed_quota:raise PermissionError('Harness headless 费用和输出尚未实测；未批准则不启动')
        if self.calls:raise RuntimeError('此适配器最多一次调用')
        self.calls+=1
        prompt=('Return only one JSON object with keys analysis(string), plan(array of strings), solution(Python source). '
                'Implement pure total(values) for list sum, reject bool/non-numbers/NaN/infinity, no imports or attribute access. '
                'Do not modify any files or system settings. Requirement: '+requirement[:4000])
        env=os.environ.copy();env['ELECTRON_RUN_AS_NODE']='1'
        workspace=Path(workspace);env['TEMP']=env['TMP']=str(workspace)
        try:p=subprocess.run(self.command(prompt),cwd=workspace,env=env,capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=90)
        except subprocess.TimeoutExpired:raise RuntimeError('Harness 超时，禁止重发') from None
        (workspace/'execution.json').write_text(json.dumps({'provider':'dsh','returncode':p.returncode,'resubmit':False}),encoding='utf-8')
        if p.returncode:raise RuntimeError('Harness 未成功完成；没有自动重发')
        # No invented JSON flag: headless help promises printed task result only.
        # If its actual output differs, fail closed rather than scrape arbitrary logs.
        bundle=validate_bundle(json.loads(p.stdout.strip()))
        (workspace/'response.json').write_text(json.dumps(bundle,ensure_ascii=False),encoding='utf-8')
        return bundle
