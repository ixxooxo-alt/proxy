"""若 L14 仅删除实验副本指定样本后工具仍读到缓存，可临时重载该副本。
只在本批已授权脚本运行中操作，默认只读。--apply 临时切回日用再回到本批实验副本。
只暂停同一目录运行的 node_cases 计时脚本，最长 310 秒。网络回切仍由本机子进程执行。
"""
import sys,os,re,signal,subprocess,time,json
from pathlib import Path
import node_cases as n
d=n.d
def require(v):
 if not v:raise RuntimeError('precondition')
def own(pid):
 r=subprocess.run(['ps','-p',str(pid),'-o','command='],capture_output=True,text=True)
 if not r.stdout.strip().endswith('/device-tools/node_cases.py --apply candidate'):return False
 s=subprocess.run(['/usr/sbin/lsof','-a','-p',str(pid),'-d','cwd','-Fn'],capture_output=True,text=True)
 return any((Path(k[1:])/'deliver'/'device-tools'/'node_cases.py').resolve()==Path(n.__file__).resolve() for k in s.stdout.splitlines()if k.startswith('n'))
def perform(apply):
 p=d.active();require(n.get_stage()=='nodes-selected' and re.fullmatch(r'check-[0-9a-f]{10}\.conf',p))
 path=d.ROOT/p
 require(not path.is_symlink()and not any(k in path.read_text()for k in n.FAKE))
 require(len(n.diff(n.inventory()))==13 and n.tl.state()[n.tl.MAN]['selected']==n.FAKE[0] and not(n.sn.OUT/'STOP').exists())
 ids=subprocess.run(['pgrep','-f','[pP]ython.*node_cases.py --apply candidate$'],capture_output=True,text=True).stdout.splitlines()
 eligible=[int(pid)for pid in ids if own(int(pid))]
 require(len(eligible)==1)
 pid=eligible[0]
 print('verified single owned watcher, 13 stale entries',flush=True)
 if not apply:return
 report={'at':d.stamp(),'why':'13 cached after same profile switch and reboot of tunnel'}
 dest=n.sn.OUT/'L14-reload-profile.json';require(not dest.exists())
 def save():dest.write_text(json.dumps(report,ensure_ascii=False,indent=1))
 def resume():
  if own(pid):os.kill(pid,signal.SIGCONT)
 signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
 safety=os.fork()
 if not safety:
  try:
   time.sleep(310)
   resume()
  finally:os._exit(0)
 try:
  require(own(pid)and d.active()==p and n.get_stage()=='nodes-selected')
  os.kill(pid,signal.SIGSTOP)
  require(d.active()==p and n.get_stage()=='nodes-selected')
  report['old']=d.select(d.OLD);save();print('original active',report['old'],flush=True)
  require(report['old'][0]and d.active()==d.OLD)
  require(all(d.cli('policy','get',k).get('selected')=='🇨🇳 台湾 08 家宽'for k in ('AI','Proxy')))
  require(not any(k in path.read_text() for k in n.FAKE)and not (n.sn.OUT/'STOP').exists())
  report['test']=d.select(p);save();print('test active',report['test'],flush=True)
  require(report['test'][0]and d.active()==p)
  report['cached_after']=len(n.diff(n.inventory()));report['policies']=n.tl.state()
  report['end']=d.stamp();save();print('remaining',report['cached_after'],report['policies'],flush=True)
 finally:
  resume()
  try:os.kill(safety,signal.SIGTERM);os.waitpid(safety,0)
  except ProcessLookupError:pass
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:] not in ([],['--apply']):raise SystemExit(__doc__)
 try:perform(len(sys.argv)>1)
 except Exception as e:print('halt',type(e).__name__);sys.exit(1)
