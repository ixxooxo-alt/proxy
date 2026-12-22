"""Only paired public trace under the original provider profile. Never edit it."""
from pathlib import Path
import time,sys,subprocess as sp,re
sys.path.insert(0,str(Path(__file__).resolve().parent))
from probes import label,which,stamp,closed,append,tickets,mark,call,route
from dns_matrix import compare
from handover import check,ok
def original_guard():
 assert which(call('doctor'))=='original' and closed()
 assert call('request','status').get('state')=='recording' and route()==route(True)=='utun4'
 for g in ('AI','Proxy'):
  assert label(call('policy','get',g).get('selected',''))=='台湾 08 家宽'
 for h in ('claude.ai','api.anthropic.com'):
  m=call('rule','match',h,'--port','443','--protocol','https')
  assert m.get('status')=='matched' and m.get('policy')=='AI'
def trace(tag,v6=False):
 original_guard()
 h='claude.ai';before=mark(h);when=stamp();t=time.time()
 p=sp.run(['/usr/bin/curl','-q','--noproxy','*','--silent','--max-time','15','-w','\nCODE=%{http_code}\n']+(['-6'] if v6 else [])+['https://claude.ai/cdn-cgi/trace'],capture_output=True,timeout=19)
 end=time.time();loc=re.search(rb'(?m)^loc=([A-Z]{2})\r?$',p.stdout);status=re.search(rb'(?m)^CODE=(\d{3})',p.stdout)
 recs=tickets(h,before,t,end,wait=3)
 row={'at':when,'profile':'original','region':'台湾','tag':tag,'ipv6_only':v6,'expected':'台湾 08 家宽','exit':p.returncode,'http':int(status[1]) if status else None,'loc':loc[1].decode() if loc else None,'elapsed_ms':round((end-t)*1000),'requests':recs}
 row['matched']=bool(recs and all(r['path'] and r['explain'] and r['path'][0]=='AI' and r['path'][-1]==row['expected'] and 'DIRECT' not in str(r['path']) for r in recs) and row['loc']=='TW' and row['http']==200)
 append('T06-route',row);print(row,flush=True)
 if not row['matched']:raise SystemExit('stop unmatched provider trace')
if __name__=='__main__':
 assert ok(check())
 trace('provider_before')
 for j in range(3):
  original_guard()
  compare('provider-tw08-'+str(j+1))
 trace('provider_after',True)

