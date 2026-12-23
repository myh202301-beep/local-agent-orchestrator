import json
from pathlib import Path
import queue
import threading
import tkinter as tk
from tkinter import ttk
from scheduler import Scheduler,ROOT

class App:
    def __init__(self,r):
        self.r=r;self.busy=False;self.events=queue.Queue();r.title('本地 Agent 调度器');r.geometry('900x680')
        self.requirement=tk.StringVar(value='开发一个数字列表求和函数，测试并验收')
        ttk.Label(r,text='Mock 离线；Codex 需确认已有额度，结果未知时不重发').pack(pady=8)
        self.backend=tk.StringVar(value='mock');ttk.Combobox(r,textvariable=self.backend,values=['mock','codex'],state='readonly').pack()
        self.quota=tk.BooleanVar(value=False)
        ttk.Checkbutton(r,text='我已确认 Codex 只使用已有额度（最多每任务一次，90秒；无 token 硬封顶）',variable=self.quota).pack()
        ttk.Entry(r,textvariable=self.requirement,width=95).pack(padx=10,fill='x')
        bar=ttk.Frame(r);bar.pack(fill='x',padx=10,pady=8)
        ttk.Button(bar,text='加入队列',command=self.add).pack(side='left')
        ttk.Button(bar,text='执行 / 恢复队列',command=self.start).pack(side='left',padx=8)
        ttk.Button(bar,text='刷新状态',command=self.refresh).pack(side='left')
        self.status=tk.StringVar(value='每角色最多 3 次，每批最多 30 步');ttk.Label(r,textvariable=self.status).pack()
        self.text=tk.Text(r,wrap='word');self.text.pack(fill='both',expand=True,padx=10,pady=10)
        self.refresh();r.after(100,self.poll)
    def add(self):
        try:
            s=Scheduler();s.add(self.requirement.get(),self.backend.get());s.close();self.refresh()
        except Exception as e:self.status.set(str(e))
    def refresh(self):
        s=Scheduler();rows=s.rows();s.close();self.text.delete('1.0','end');self.text.insert('end',json.dumps(rows,ensure_ascii=False,indent=2))
    def start(self):
        if self.busy:return
        self.busy=True;self.status.set('执行中；可关闭后用同一队列恢复')
        threading.Thread(target=self.worker,args=(self.quota.get(),),daemon=True).start()
    def worker(self,confirmed=False):
        s=Scheduler()
        try:
            from agent_api import CodexCLIAdapter
            s.work(adapter=CodexCLIAdapter(confirmed),confirmed_quota=confirmed);self.events.put('本批执行完成')
        except Exception as e:self.events.put(str(e))
        finally:s.close()
    def poll(self):
        if not self.events.empty():self.status.set(self.events.get());self.busy=False;self.refresh()
        self.r.after(100,self.poll)

if __name__=='__main__':
    r=tk.Tk();App(r);r.mainloop()
