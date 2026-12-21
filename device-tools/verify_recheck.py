"""Mac Loon 在独立候选副本中复现手选组故障，并验证 recheck_hk.py。无参数不操作。
python3 -B verify_recheck.py --apply candidate。经用户允许，需连接与策略、网络测试和请求记录。结束还原。
"""
import sys,time,signal,datetime,json
import diagnose as d
import timeline as t
import loon_snapshot as sn
from recheck_hk import verify,recheck
def collect(target,report):
 start=time.monotonic()
 dest=sn.OUT/('verify-recheck-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['check']=dest.name
 data={'start':t.now(),'events':[]}
 def note(label,**values):
  r={'name':label,'ts':t.now(),'seconds':round(time.monotonic()-start,2),**values}
  data['events'].append(r);dest.write_text(json.dumps(data,ensure_ascii=False,indent=1))
  print(label,r['seconds'],values.get('outcome',''),values.get('path',''),flush=True)
 def choose(g,n):
  verify(target);out=d.cli('policy','select',g,n);state=verify(target)
  if d.err(out)!='none'or state[g]['selected']!=n:raise ValueError('selection')
  note('choose',group=g,choice=n,state=state)
 def test(label):
  z=verify(target);v=t.trace(t.WEB)[0];note(label,groups=z,trace=v,path=[s['path']for s in v['records']])
  if v.get('STOP'):sn.stop()
  return v
 def command(label):
  v=recheck(target);note(label,result=v,outcome=v['outcome'])
  if v['outcome']=='STOP':sn.stop()
  return v['outcome']
 try:
  if verify(target)[t.MAN]['selected']not in (None,t.ONE):raise ValueError('not fresh')
  choose(t.DEFAULT,t.REG);choose(t.MAN,t.FOUR)
  test('fresh04')
  note('fresh-health',bench=t.sample(t.FOUR))
  command('healthy-control')
  choose(t.MAN,t.DOWN)
  test('down')
  for i in range(21):
   if verify(target)[t.REG]['selected']==t.ONE:break
   time.sleep(3)
  else:note('not-reproduced');return
  test('auto01');choose(t.MAN,t.FOUR)
  result=command('targeted-recheck')
  if result=='verified':
   time.sleep(5);test('follow-up')
   command('no-repeat-needed')
  note('complete')
 finally:
  if d.active()==target and not(sn.OUT/'STOP').exists():
   try:choose(t.MAN,t.ONE)
   except Exception:pass
if __name__=='__main__':
 if sys.argv[1:]==['--apply','candidate']and not(sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],extra=collect)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
