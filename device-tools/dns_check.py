"""T08 explicit port-53 refusal with harmless controls, then T06 system queries."""
import pathlib,sys,time,subprocess as sp,re,json,ipaddress
P=pathlib.Path; W=P(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from probes import guard,records,mark,tickets,stamp,append,restore
SERVERS={'A':'223.5.5.5','B':'119.29.29.29','C':'114.114.114.114'}
def digest(p):
 s=(p.stdout+p.stderr).decode(errors='replace');m=re.search('status: ([A-Z0-9]+)',s)
 ans=[]
 for line in s.splitlines():
  if not line or line.startswith(';') or ' IN ' not in ' '.join(line.split()):continue
  parts=line.split()
  if len(parts)<5 or parts[2]!='IN':continue
  if parts[3] in ('A','AAAA'):
   a=ipaddress.ip_address(parts[4])
   tag='synthetic' if a.version==4 and a in ipaddress.ip_network('198.18.0.0/15') else ('public' if a.is_global else 'other')
  else:tag='data'
  ans.append([re.sub('[^A-Z0-9]','',parts[3]),tag])
 return {'reset':('connection reset' in s.lower()),'exit':p.returncode,'rcode':m[1] if m else None,'answers':ans,'no_reply':not m and not ans,'timeout':('timed out' in s or p.returncode==9)}
def query(domain,proto='udp',server=None,rr='A',label='control'):
 assert domain in ['example.com','claude.ai','api.anthropic.com']
 assert proto in ['udp','tcp'] and rr in ['A','AAAA','TYPE65']
 d=guard('新加坡')
 host=SERVERS[server] if server else domain
 before=mark(host);a=time.time()
 args=['/usr/bin/dig','+time=3','+tries=1','+noall','+comments','+answer']
 if proto=='tcp':args+=['+tcp']
 if server:args+=['@'+host]
 args+=[domain,rr]
 start=stamp()
 try:
  p=sp.run(args,capture_output=True,timeout=8)
  result=digest(p)
  if p.returncode==1 and b"Invalid option" in p.stderr+p.stdout:raise RuntimeError("dig option invalid")
 except sp.TimeoutExpired:result={'exit':124,'rcode':None,'answers':[],'no_reply':True,'timeout':True}
 end=time.time();q=tickets(host,before,a,end,wait=1.6 if server else .5)
 row={'at':start,'tag':label,'version':d,'domain':domain,'server':server or 'system','transport':proto,'type':rr,'ms':round((end-a)*1000),'requests':q,**result}
 if server:
  valid=[v for v in q if v['port_category']!='443' and v['relative_ms']>=-20 and v['relative_ms']<=500]
  row['concurrent_443']=len([v for v in q if v['port_category']=='443'])
  row['reject_proven']=bool(row['no_reply'] and (row.get('reset') or row.get('timeout')) and valid and all(v['explain'] and v['rule']=='DEST-PORT,53,REJECT' and 'REJECT' in v['path'] for v in valid))
 append('T08' if server else 'T06',row);print(json.dumps(row,ensure_ascii=False),flush=True)
 if domain!='example.com' and server and (not row.get('no_reply') or any(('DIRECT' in v['path'] or v['rule'].endswith(',DIRECT')) and v['port_category']!='443' for v in q)):
  restore();raise SystemExit('Stop: unexpected DNS reply or direct request')
 return row
def explicit(real=False,tag='first'):
 tests=[('A','udp'),('B','udp'),('C','udp'),('A','tcp')]
 if real:
  run_profile=guard('新加坡')
  pre=[r for r in map(json.loads,(W/'results/T08.jsonl').read_text().splitlines()) if r['domain']=='example.com' and r['version']==run_profile]
  assert len(pre)>=4 and all(x.get('reject_proven') for x in pre[-4:])
  assert {(x['server'],x['transport']) for x in pre[-4:]}==set(tests)
 for server,proto in tests:query('claude.ai' if real else 'example.com',proto,server,label=tag)
if __name__=='__main__':
 if sys.argv[1]=='control':explicit(False,'port_verified_preflight')
 elif sys.argv[1]=='T08':explicit(True,'explicit')
 elif sys.argv[1]=='T06': 
  for tp in ['A','AAAA','TYPE65']:query('claude.ai',rr=tp,label='system_check')
 elif sys.argv[1]=='api':query('api.anthropic.com',rr='TYPE65',label='system_check')

