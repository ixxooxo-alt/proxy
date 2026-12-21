"""J12 Mac 隧道重启时间线。默认只打印用法，不改设备。仅用户授权后运行 python3 -B boot_watch.py --apply candidate。
需要官方连接与策略、网络测试、请求记录。先确认香港 04 是真实末级，再在同一个本地进程中断开 10 秒并启动。
App 主程序保留，避免切断本机控制，故不可用于证明完整退出应用后的行为。恢复机制见 diagnose.py。
"""
import sys,time,signal,datetime,subprocess,json,os
import timeline as t
import diagnose as d
import loon_snapshot as sn
import browser_window as b
def run(target,report):
 path=sn.OUT/('boot-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['boot']=path.name
 st=time.monotonic();z={'at':t.now(),'mode':'tunnel reboot only','events':[],'changes':report['changes']}
 def save():
  f=path.with_suffix('.tmp');f.write_text(json.dumps(z,ensure_ascii=False,indent=1));f.replace(path)
 def guard():
  if not target.startswith('check-')or (sn.OUT/'STOP').exists() or d.active()!=target or time.monotonic()-st>680:raise RuntimeError('guard')
 def choose(group,v):
  guard()
  if (group,v)not in ((t.MAN,t.FOUR),(t.MAN,t.ONE),(t.DEFAULT,t.REG)):raise ValueError('unknown')
  r=d.cli('policy','select',group,v)
  if d.err(r)!='none'or t.state()[group]['selected']!=v:raise ValueError('not selected')
 def sample(mark,zero,offset):
  while time.monotonic()<zero+offset:
   time.sleep(min(max(0,zero+offset-time.monotonic()),3))
   if(sn.OUT/'STOP').exists():raise RuntimeError('stop')
  guard()
  dt=time.monotonic()-zero
  trace,_=t.trace(t.WEB)
  v={'stage':mark,'seconds':round(dt,3),'planned':offset,'trace':trace,'after':t.state()}
  z['events'].append(v);save()
  paths=[r.get('path')for r in trace['records']if r.get('path')]
  print(mark,v['seconds'],trace.get('loc'),[r['id']for r in trace['records']],paths[:1],flush=True)
  if trace.get('STOP')or trace.get('loc')not in (None,'HK') or any('香港'not in p.split('▶')[-1] for p in paths):
   z['halt']='region or direct';save();report['STOP']=True;sn.stop()
  return trace.get('loc')=='HK'and trace.get('http')=='200'and t.selected(v,t.FOUR)
 guard();z['original']=before=t.state();save()
 if before[t.MAN]['selected']not in (None,t.ONE,t.FOUR)or before[t.DEFAULT]['selected']not in (None,t.REG):raise ValueError('selection')
 try:
  choose(t.DEFAULT,t.REG);choose(t.MAN,t.FOUR)
  if not sample('control',time.monotonic(),0):raise ValueError('control')
  guard()
  z['before_stop']=t.now();save()
  cmd='"$1" vpn stop; /bin/sleep 10; "$1" vpn start'
  q=subprocess.run(['/bin/sh','-c',cmd,'loon-audit',d.BIN],capture_output=True,timeout=150)
  t0=time.monotonic()
  z['start_returned']=t.now();z['last_status']=q.returncode
  z['vpn_steps']=[]
  try:
   s=q.stdout.decode().strip()
   while s:
    obj,j=json.JSONDecoder().raw_decode(s);s=s[j:].strip()
    if isinstance(obj,dict)and obj.get('vpnStatus')in ('connected','connecting','disconnected','disconnecting'):z['vpn_steps'].append(obj['vpnStatus'])
  except Exception:pass
  save()
  v=d.cli('status')
  if v.get('vpnStatus')!='connected':
   z['connect_retry']=True;d.cli('vpn','start',timeout=90)
   for i in range(10):
    if d.cli('status').get('vpnStatus')=='connected':break
    time.sleep(.6)
   else:raise RuntimeError('offline')
  if d.cli('request','status').get('state')!='recording':
   z['resumed_recording']=d.cli('request','start').get('state')=='recording'
   if not z['resumed_recording']:raise RuntimeError('recording')
  for offset in range(0,361,30):
   on04=sample('new',t0,offset)
   if on04 and 'first_04'not in z:z['first_04']=z['events'][-1]['seconds'];save()
  z['complete']=True;save()
 finally:
  if d.active()==target:
   if d.cli('status').get('vpnStatus')!='connected':d.cli('vpn','start',timeout=90)
   if not (sn.OUT/'STOP').exists():choose(t.MAN,before[t.MAN]['selected']or t.ONE)
   z['after']=t.state()
  z['end']=t.now();save()
if __name__=='__main__':
 if sys.argv[1:]!=['--apply','candidate']:print(__doc__);sys.exit(0)
 os.umask(0o077)
 if(sn.OUT/'STOP').exists()or(b.ROOT.exists()and(not b.checkstate()or any(b.ROOT.iterdir()))):raise SystemExit('not ready')
 signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
 try:d.measure(['candidate'],run)
 except Exception as e:print('halt',type(e).__name__);sys.exit(1)
