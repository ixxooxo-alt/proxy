"""Mac Loon 只在 --apply 后连接临时副本，跟踪 L15 和 L18 加载进度，最后自动还原。默认只显示说明。
需连接与策略、请求记录、网络测试和只读查询权限。只查询三个既定域名，再按照 L15 只读匹配公开 300 项。
python3 -B settled_rules.py --apply candidate tests/cases.yaml。也可选 matched 恢复旧 DNS 参数。
"""
import signal,sys,time
import diagnose as d
import loon_snapshot as sn
def collect(target,report):
 t0=time.monotonic()
 label=report['changes'][0]
 report['sampling']=[]
 items=[(k,v) for k,v in sn.cases(sys.argv[3],'loon') if v['n']in (30,254,255)]
 def observe():
  if d.active()!=target or (sn.OUT/'STOP').exists():raise ValueError('state')
  q=sn.subscriptions()
  got=[sn.match(k,entry.copy()) for k,entry in items]
  if any(v.get('policy')=='DIRECT' for v in got):report['STOP']=True;sn.stop()
  line=dict(time=d.stamp(),elapsed=round(time.monotonic()-t0,3),rules=q,cases=got)
  report['sampling'].append(line)
  print(line['elapsed'],[v.get('reported_count') for v in q],[(v['n'],v['status'],v['policy']) for v in got],flush=True)
 for elapsed in [0,10,30,60]:
  time.sleep(max(0,elapsed-(time.monotonic()-t0)))
  observe()
 report['snapshot']=sn.run(target,sys.argv[3],label+'-settled')
 observe()
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='--apply' and sys.argv[2] in ('candidate','matched') and not (sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure([sys.argv[2]],extra=collect)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
