"""T16. New anonymous connections. Record the requested and actual members separately."""
import sys,time,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from regions import guard,get,closed,log_select,assert_session,call,append,stamp,label,node_by_name,last_actual,url_probe
PLAN={'台湾':[6,7,8,9,10,11],'日本':[9,10,11,12],'美国':[11,12,13,14,15],'韩国':[2,4]}
def run(plan=PLAN):
 v=guard('新加坡');assert v=='home_control'
 entry=get('Claude')
 todo={k:[node_by_name('%s %02d 家宽'%(k,n)) for n in seq] for k,seq in plan.items()}
 for k in plan:assert get(k+'家宽')==k+'家宽·手动'
 try:
  for reg,nodes in todo.items():
   group=reg+'家宽·手动'
   assert assert_session(v) and closed()
   a=get(group);old=a or last_actual(v,reg)
   assert reg in label(old) and '无可用节点' not in old
   append('T16-changes',{'at':stamp(),'group':group,'event':'entry','implicit':not a,'old_observed':label(old)})
   try:
    log_select('T16','Claude',reg+'家宽','region')
    for node in nodes:
     assert closed() and assert_session(v)
     log_select('T16',group,node,'single_member')
     time.sleep(3);assert get(group)==node
     for i in range(3):
      r=url_probe('T16',reg,'trial_'+str(i+1),timeout=20,expect=node)
      if r['matched']:break
      if i<2:time.sleep(3)
     if not r['matched']:
      append('T16-changes',{'at':stamp(),'event':'unresolved_member','requested':label(node)})
      return
   finally:
    if assert_session(v):
     log_select('T16',group,old,'restore_observed' if not a else 'restore')
     assert get(group)==old
 finally:
  if assert_session(v):
   log_select('T16','Claude',entry,'restore')
   assert get('Claude')==entry
   url_probe('T16','新加坡','after_restore',timeout=20)
if __name__=='__main__':run()
