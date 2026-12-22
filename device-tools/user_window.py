"""Private, non-visual observation, no message text. Stop on user signal or independent time limit."""
from pathlib import Path
import re,json,time,sys,os
W=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from real_window import programs,guard,call,stamp,append,read_window,label,cleanrule
def run(begin):
 assert 0<time.time()-begin<300
 stop=W/'private'/('stop-monitor-'+str(int(begin)))
 t0=begin;saved=None;seen=set();last=0
 while time.time()-begin<630 and not stop.exists():
  progs=programs()
  if progs!=saved:
   saved=progs;append('T09-process',{'at':stamp(),'elapsed':round(time.time()-begin,1),'programs':progs});print(stamp(),progs,flush=True)
  if time.time()-last>5:
   assert guard('新加坡',require_closed=False)=='home_control'
   last=time.time()
   for host in ['claude.ai','anthropic.com','claude.com','claudeusercontent.com','claude.app']:
    rr=call('request','list','--domain',host,'--since','12m','--limit','100')
    for row in rr.get('records',[]):
     if row['requestStartTime']<begin*1000 or row['id'] in seen:continue
     if not (row.get('directAddress','').lower().split(':')[0].rstrip('.').endswith('.'+host) or row.get('directAddress','').lower().split(':')[0].rstrip('.')==host):continue
     seen.add(row['id']);path=[label(k) for k in row.get('policyPath','').split('▶') if k]
     item={'at':stamp(),'request_s':round(row['requestStartTime']/1e3-begin,1),'family':host,'id':row['id'],'rule':cleanrule(row.get('rule',''),host),'path':path}
     append('T09-live',item)
     if any(re.search('DIRECT|香港|澳门|大陆|台湾|日本|美国|韩国',s) for s in path):
      append('T05-login-alert',item);raise RuntimeError('first party outside selected region')
  time.sleep(1.5)
 end=time.time()
 if stop.exists():
  try:end=min(end,float(stop.read_text().strip()))
  except ValueError:pass
 append('T09-process',{'at':stamp(),'elapsed':round(end-begin,1),'programs':programs(),'stop':'manual' if stop.exists() else 'limit'})
 read_window(begin,end,'mixed',ready=True)
if __name__=='__main__':run(float(sys.argv[1]))
