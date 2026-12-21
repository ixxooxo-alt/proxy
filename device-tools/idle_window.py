"""L17 和 L24，Mac 版 Loon 15 分钟观测。未指定参数不改任何状态。
python3 -B idle_window.py --apply candidate 需用户同意 CLI 连接与策略、网络测试、请求记录。
在独立候选副本上运行。人工读两端仪表。仅取连接状态和 gstatic.com 汇总条数，不导出浏览历史。
结果写入 results。第 15 分钟后给人工读取留三分钟，默认最久 20 分钟，--finish 可提前结束。
"""
import json,datetime,time,signal,sys,os
from pathlib import Path
import diagnose as d
import loon_snapshot as sn
import browser_window as b
def run(target,report):
 name='idle-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json'
 report['idle']=name
 record={'begin':d.stamp(),'status':[],'sampling':'Only gstatic.com count, no domains or requests exported.'}
 dest=sn.OUT/name
 def save():
  tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(record,ensure_ascii=False,indent=1));tmp.replace(dest)
 def state():
  s=d.cli('status')
  return dict(at=d.stamp(),connected=s.get('vpnStatus')=='connected',running=s.get('appRunning')is True,has_memory=any('memory' in k.lower()or 'resident'in k.lower() for k in s),has_traffic=any('traffic'in k.lower()or'bytes'in k.lower() for k in s))
 def count():
  z=d.cli('request','list','--domain','gstatic.com','--since','15m','--limit','1000')
  if d.err(z)!='none':z=d.cli('request','list','--domain','gstatic.com','--since','15m')
  return dict(at=d.stamp(),matches=len(z.get('records',[])),reported=z.get('count') if type(z.get('count'))is int else None,error=d.err(z),truncated=z.get('truncated')if type(z.get('truncated'))is bool else None)
 if d.active()!=target or not target.startswith('check-'):raise ValueError('state')
 start=time.monotonic();nxt=0;stamp=None
 try:
  (b.ROOT/'ready').write_text('idle')
  while time.monotonic()-start<1200:
   elapsed=time.monotonic()-start
   if (b.ROOT/'finish').exists()or (sn.OUT/'STOP').exists():break
   if elapsed>=nxt:
    if d.active()!=target:raise ValueError('changed')
    row=state();row['elapsed']=round(elapsed,2);record['status'].append(row);nxt+=30;save()
    if not row['connected']:break
    if elapsed>=900 and 'first15' not in record:record['first15']=count();save()
   if stamp is None and (b.ROOT/'start').is_file():
    stamp=time.monotonic();record['timer_start']=d.stamp();save();print('timer',d.stamp(),flush=True)
   if stamp and time.monotonic()-stamp>=900 and 'timed15'not in record:record['timed15']=count();save();print('time reached',record['timed15'],flush=True)
   time.sleep(.7)
 finally:
  record['end']=d.stamp();record['elapsed']=round(time.monotonic()-start,3)
  if d.active()==target:record['last15']=count()
  save()
  for key in ('ready','start','finish'):(b.ROOT/key).unlink(missing_ok=True)
if __name__=='__main__':
 if sys.argv[1:]in (['--start'],['--finish']) and b.checkstate() and (b.ROOT/'ready').is_file()and(b.ROOT/'ready').read_text()=='idle':
  (b.ROOT/sys.argv[1][2:]).touch();print(d.stamp())
 elif sys.argv[1:]==['--apply','candidate']and not(sn.OUT/'STOP').exists():
  os.umask(0o077);b.ROOT.mkdir(mode=0o700,exist_ok=True)
  if not b.checkstate()or any(b.ROOT.iterdir()):raise ValueError('state')
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],run)
  except Exception as e:print('stopped',type(e).__name__);sys.exit(1)
 else:print(__doc__)
