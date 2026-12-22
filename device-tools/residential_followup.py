"""Controlled T16 follow-up, keep active benchmarks separate from passive time series."""
import sys,time,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from regions import guard,get,closed,log_select,assert_session,call,append,stamp,label,node_by_name,last_actual,url_probe
def diagnostic(region='美国',number=13,active=True):
 v=guard();assert v=='home_control'
 node=node_by_name('%s %02d 家宽'%(region,number))
 top=region+'家宽';sub=top+'·手动';old=get(sub) or last_actual(v,region);cl=get('Claude')
 assert label(old).startswith(region) and closed()
 try:
  log_select('T16',sub,node,'followup_member')
  log_select('T16','Claude',top,'followup_region');time.sleep(3)
  assert get(sub)==node
  for j in range(3):
   now=label(get(top) or '');append('T16-changes',{'at':stamp(),'event':'before_probe','selected':label(get(sub)),'top':now})
   probe=url_probe('T16',region,'passive_repeat_'+str(j+1),timeout=20,expect=node)
   if not probe['matched']:break
  if not probe['matched'] and active:
   assert guard(region)==v and closed() and call('doctor')['permissions'].get('network_testing')
   started=stamp()
   rr=call('benchmark','group',top,timeout=36)
   rows=rr.get('results') or []
   append('T16-changes',{'at':started,'end':stamp(),'event':'one_active_group_benchmark','group':top,'reported':len(rows),'returned':bool(rr),'keys':sorted(k for k in rr if k in ('results','name','status','policy','type','id','group'))})
   for j in range(8):
    if get(top)==sub:break
    time.sleep(2)
   append('T16-changes',{'at':stamp(),'event':'after_benchmark','selected':label(get(sub)),'top':label(get(top) or '')})
   for j in range(3):
    assert get(sub)==node
    q=url_probe('T16',region,'active_repeat_'+str(j+1),timeout=20,expect=node)
    if j<2:time.sleep(2)
 finally:
  if assert_session(v):
   try:log_select('T16',sub,old,'restore')
   finally:log_select('T16','Claude',cl,'restore')
   url_probe('T16','新加坡','after_followup_restore')
if __name__=='__main__':diagnostic()
