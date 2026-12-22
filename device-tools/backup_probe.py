"""Compare the same local FlClash listener with different active Loon profiles.
Observations are limited to three public test resolver addresses and anonymous public URLs."""
import subprocess as sp,os,sys,re,time,ipaddress
from pathlib import Path as P
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(P(__file__).resolve().parent))
from handover import which,check,closed,inspectfc
from probes import call,raw,stamp,append,mark,records,cleanrule,label,route

def fcport():
 p=P.home()/'Library/Application Support/com.follow.clash/config.yaml'
 with p.open() as stream:
  for l in stream:
   m=re.fullmatch(r'mixed-port:\s*["\x27]?(\d+)["\x27]?\s*',l)
   if m:return int(m[1])
 return None

def sample(tag,sites=None):
 port=fcport();d=call('doctor')
 assert port and 1024<port<65535 and port not in (d['socksPort'],d['httpPort'])
 live=check(False);fc=inspectfc()
 assert live['vpn'] and live['ipc'] and live['proxy'] and live['v4']==live['v6']=='utun4'
 assert fc.get('button')=='暂停' and fc.get('sys_proxy') is False and fc.get('tun') is False
 hosts=['223.5.5.5','119.29.29.29','114.114.114.114']
 before={h:mark(h) for h in hosts}
 sites=sites or {'cloudflare':'www.cloudflare.com/cdn-cgi/trace','openai_robots':'chatgpt.com/robots.txt'}
 def probe(t):
  k,url=t
  argv=['/usr/bin/curl','-q','--silent','-o','/dev/null','-w','%{http_code} %{time_total} %{http_connect}','--max-time','11','--noproxy','','--proxy','http://127.0.0.1:'+str(port),'https://'+url]
  p=sp.run(argv,capture_output=True,timeout=14);out=p.stdout.decode().split()
  return (k,dict(exit=p.returncode,http=int(out[0]),ms=round(float(out[1])*1000),connect=int(out[2])))
 start=time.time();when=stamp()
 if tag.endswith('_idle'):
  time.sleep(6);info={}
 else:
  with ThreadPoolExecutor(4) as pool:info=dict(pool.map(probe,sites.items()))
 end=time.time()
 time.sleep(.35)
 associated=[]
 for j,h in enumerate(hosts):
  for r in records(h,before[h]):
   delta=round(r['requestStartTime']-start*1000)
   if delta<0 or delta>(end-start)*1000+125 or r['id']<=before[h]:continue
   if r.get('rule')!='DEST-PORT,53,REJECT' and r.get('remotePort')!=53:continue
   associated.append({'id':r['id'],'resolver':j+1,'relative_ms':delta,'rule':cleanrule(r.get('rule',''),h),'policy':[label(m) for m in r.get('policyPath','').split('▶') if m]})
 row={'at':when,'tag':tag,'active':live,'fc':fc,'http':info,'observed53':associated,'elapsed_ms':round((end-start)*1000)}
 append('backup-connection',row);print(tag,live['active'],info,len(associated),sorted(set(q['resolver'] for q in associated)),sorted(set(q['rule'] for q in associated)),flush=True)
 return row
if __name__=='__main__':
 for t in sys.argv[1:]:sample(t)

