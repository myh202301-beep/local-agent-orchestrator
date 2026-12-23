"""Verified Codex CLI adapter. External model execution is opt-in and NOT tested."""
import shutil
import subprocess
from pathlib import Path

def inventory():
    executable=shutil.which('codex')
    version=None
    if executable:
        p=subprocess.run([executable,'--version'],capture_output=True,text=True,timeout=10)
        version=p.stdout.strip() if p.returncode==0 else None
    return {'codex':executable,'version':version,'dsh_cli':shutil.which('dsh'),
            'dsh_desktop_profile_exists':(Path.home()/'.dsh/profiles/desktop/package.json').exists(),
            'ollama':shutil.which('ollama'),'lms':shutil.which('lms')}

class CodexAdapter:
    def __init__(self):self.calls=0
    def run_once(self,prompt,workspace,allow_external=False):
        if not allow_external:raise PermissionError('真实模型调用未获授权；默认仅 Mock，不消耗外部额度')
        if self.calls>=1 or len(prompt)>4000:raise ValueError('单次调用/输入长度限制')
        exe=shutil.which('codex')
        if not exe:raise RuntimeError('Codex CLI 不存在')
        self.calls+=1
        # Flags confirmed from installed `codex exec --help`. No invented DSH API.
        args=[exe,'exec','--ignore-user-config','--ephemeral','--skip-git-repo-check',
              '--sandbox','read-only','--json','-C',str(Path(workspace).resolve()),prompt]
        return subprocess.run(args,capture_output=True,text=True,timeout=60)
