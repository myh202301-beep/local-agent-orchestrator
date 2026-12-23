"""Explicit opt-in entry: never calls a model unless existing quota is confirmed."""
import argparse
import json
from scheduler import Scheduler
from agent_api import CodexCLIAdapter
p=argparse.ArgumentParser();p.add_argument('--confirm-existing-quota',action='store_true');p.add_argument('--resume');a=p.parse_args()
s=Scheduler()
try:
    if a.resume:ident=a.resume;s.resume_real(ident)
    else:ident=s.add('实现 total 列表求和纯函数，拒绝 bool、非数字与非有限数','codex')
    s.work(adapter=CodexCLIAdapter(a.confirm_existing_quota),confirmed_quota=a.confirm_existing_quota)
    print(json.dumps([r for r in s.rows() if r['id']==ident],ensure_ascii=False,indent=2))
finally:s.close()
