"""Repeat DNS locally on a matching selected node. No payload is sent to a DNS server by this script except via the system resolver."""
import sys,time,pathlib
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from dns_matrix import compare
from regions import get,guard,closed,node_by_name,label,url_probe,log_select,assert_session,append,stamp,call
def home_tw():
 key='台湾家宽·手动';node=node_by_name('台湾 08 家宽')
 v=guard('新加坡');assert v.startswith('home');s=get('Claude');saved=get(key)
 assert label(saved)=='台湾 05 家宽' and label(s)=='新加坡家宽'
 try:
  log_select('T06',key,node,'hold_for_pair');log_select('T06','Claude','台湾家宽','set_pair');time.sleep(3)
  start=time.monotonic()
  for i in range(10):
   assert closed() and assert_session(v)
   if i and label(get('台湾家宽') or '') not in ['台湾 08 家宽','台湾家宽·手动'] and i < 9:
    time.sleep(14);continue
   t=url_probe('T06-route','台湾','paired_before_'+str(i),expect=node)
   if t['matched']:break
   if i!=9:time.sleep(14)
  if not t['matched']:
   append('T06-changes',{'at':stamp(),'event':'not_matched_no_pair','requested':label(node),'seconds':round(time.monotonic()-start,1)})
   return
  for j in range(3):compare('paired-tw08-'+str(j+1),True,'台湾')
  url_probe('T06-route','台湾','paired_after',expect=node,ipv6=True)
 finally:
  if assert_session(v):
   try:log_select('T06',key,saved,'restore')
   finally:log_select('T06','Claude',s,'restore')
   url_probe('T06-route','新加坡','restore')
if __name__=='__main__':home_tw()
