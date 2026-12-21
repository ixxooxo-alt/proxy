"""Mac Loon L17/J22 在未主动访问韩国的 15 分钟内按进程统计收发总量，然后做 13 个韩国新连接。
默认不访问网络。用户授权独立副本切换、连接与策略、网络测试、请求记录后运行
python3 -B interval_cost.py --apply standard 或 --apply short。后者只改香港和新加坡家宽父组。
仅通过 macOS nettop -P 读取 Loon 隧道进程合计。不能拆分其他软件、背景更新或对话的流量，不据此声称纯测速用量。
"""
import subprocess,re,time,datetime,sys,os,signal,json
import diagnose as d
import timeline as t
import browser_window as b
import loon_snapshot as sn
def pid():
 rows=subprocess.run(['/bin/ps','-axo','pid=,comm='],capture_output=True,text=True,timeout=5).stdout.splitlines()
 p=[v.strip().split(None,1)[0]for v in rows if v.endswith('/com.loon.Loon.LoonTunnelExtension')]
 if len(p)!=1 or not p[0].isdigit():raise ValueError('expected one extension')
 return p[0]
def read_total(process):
 if pid()!=process:raise RuntimeError('restarted')
 q=subprocess.run(['/usr/bin/nettop','-x','-P','-L','1','-n','-J','bytes_in,bytes_out','-p',process],capture_output=True,text=True,timeout=8,check=True)
 m=re.findall(r'^com\.loon\.Loon\.L[a-zA-Z.]*\.'+process+r',(\d+),(\d+),?$',q.stdout,re.M)
 if len(m)!=1:raise ValueError('unexpected accounting fields')
 return [int(x)for x in m[0]]
def run(target,report):
 dest=sn.OUT/('cost-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['cost']=dest.name
 z={'start':t.now(),'changes':report['changes'],'counter':'nettop -P aggregate for tunnel extension','relative_bytes':[],'kr':[]}
 def save():
  f=dest.with_suffix('.part');f.write_text(json.dumps(z,ensure_ascii=False,indent=1));f.replace(dest)
 def guard():
  if not target.startswith('check-')or (sn.OUT/'STOP').exists() or d.active()!=target:raise RuntimeError('context')
  if d.cli('status').get('vpnStatus')!='connected':raise RuntimeError('offline')
 def wait(ts):
  while time.monotonic()<ts:
   time.sleep(min(2,max(0,ts-time.monotonic())))
   if (sn.OUT/'STOP').exists():raise RuntimeError('stop')
 def change(name):
  if name not in ('韩国','香港') or d.active()!=target:raise RuntimeError('guard')
  before=d.cli('policy','get',t.DEFAULT)
  if 'DIRECT'in before.get('members',[]):sn.stop()
  if name not in before.get('members',[]):raise RuntimeError('choice missing')
  r=d.cli('policy','select',t.DEFAULT,name)
  ok=d.err(r)=='none'and d.cli('policy','get',t.DEFAULT).get('selected')==name
  if not ok:raise RuntimeError('selection')
 guard()
 before=d.cli('policy','get',t.DEFAULT)
 if 'DIRECT'in before.get('members',[]):sn.stop()
 if before.get('selected')not in (None,'香港')or before.get('members',[None])[0]!='香港':raise ValueError('unexpected default')
 z['original']='香港'
 proc=pid();base=read_total(proc)
 # 计时原点只读取一次。nettop 跨采样可能出现已结束的连接被移出统计，回落时标明不可相减。
 start=time.monotonic();z['decreases']=[];z['start_accounting']=t.now();save()
 for off in range(0,901,15):
  wait(start+off);guard();v=read_total(proc) if off else base
  a=[v[0]-base[0],v[1]-base[1]]
  if off and any(u<v for u,v in zip(a,z['relative_bytes'][-1][1:])):z['decreases'].append(off)
  z['relative_bytes'].append([round(time.monotonic()-start,3)]+a);save()
  if off%300==0:print(off,a,flush=True)
 z['idle_end']=t.now()
 c=d.cli('request','list','--domain','gstatic.com','--since','15m')
 z['benchmark_filter']={'n':len(c['records']) if d.err(c)=='none' and isinstance(c.get('records'),list) else None,'error':d.err(c)}
 if d.cli('policy','get',t.DEFAULT).get('selected')not in (None,'香港'):raise RuntimeError('external change')
 try:
  guard();ref=time.monotonic();change('韩国')
  for off in range(0,61,5):
   wait(ref+off);guard()
   elapsed=round(time.monotonic()-ref,3);row=t.trace(t.WEB)[0]
   z['kr'].append(dict(seconds=elapsed,trace=row));save()
   print('kr',elapsed,row.get('loc'),[a.get('id')for a in row.get('records',[])],flush=True)
   if row.get('STOP'):report['STOP']=True;sn.stop()
   if row.get('loc')not in (None,'KR')or any('韩国' not in (a.get('path')or'')for a in row['records']):raise RuntimeError('check region')
 finally:
  if d.active()==target:
   change('香港');z['restored_hk']=True
  z['end']=t.now();save()
if __name__=='__main__':
 args=sys.argv[1:]
 if args==['--check']:
  print('process-only counter present',len(read_total(pid()))==2)
 elif len(args)==2 and args[0]=='--apply' and args[1]in ('standard','short'):
  if (sn.OUT/'STOP').exists()or(b.ROOT.exists()and(not b.checkstate()or any(b.ROOT.iterdir()))):raise SystemExit('not ready')
  os.umask(0o077);signal.signal(signal.SIGTERM,lambda *_:sys.exit(2));signal.signal(signal.SIGHUP,lambda *_:sys.exit(2))
  def checked(target,report):
   try:run(target,report)
   except Exception as e:
    import traceback
    frames=traceback.extract_tb(e.__traceback__)
    safe=[(v.name,v.lineno)for v in frames if v.filename.endswith('interval_cost.py')]
    report['measurement_failure']=safe
    print('stage',safe,flush=True)
    raise
  try:d.measure(['candidate']+(['f60hk','f60sg']if args[1]=='short'else[]),checked)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
