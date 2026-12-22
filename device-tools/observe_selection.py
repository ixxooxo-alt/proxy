"""Capture previous US12 -> US13 transition without a manual benchmark."""
import sys,pathlib,time
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from regions import guard,get,closed,log_select,assert_session,call,append,stamp,label,node_by_name,last_actual,url_probe
def repeat():
 v=guard();assert v=='home_control'
 group='美国家宽·手动';old=get(group);cl=get('Claude')
 assert old and label(old)=='美国 10 家宽'
 try:
  log_select('T16','Claude','美国家宽','replay_region')
  for n in [12,13]:
   assert closed() and assert_session(v)
   node=node_by_name('美国 %02d 家宽'%n)
   log_select('T16',group,node,'replay_member')
   zero=time.monotonic();time.sleep(3);ok=0
   for j in range(19):
    if not j:pass
    elif ok:time.sleep(2)
    else:time.sleep(max(0,zero+min(j*20,300)-time.monotonic()))
    assert closed() and get(group)==node
    q=url_probe('T16','美国','no_benchmark_%02d_%02d'%(n,j),timeout=20,expect=node)
    ok=ok+1 if q['matched'] else 0
    if ok>=(1 if n==12 else 3):break
    if not ok and time.monotonic()-zero>=300:break
   if not ok:break
 finally:
  if assert_session(v):
   try:log_select('T16',group,old,'restore')
   finally:log_select('T16','Claude',cl,'restore')
   url_probe('T16','新加坡','after_no_benchmark_restore')
if __name__=='__main__':repeat()

