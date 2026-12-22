"""Mac Loon route evidence. Domain-scoped IDs only. Never persist transport endpoints or payloads."""
import sys,pathlib,subprocess as sp,datetime,time,json,re,os,hashlib,ipaddress
P=pathlib.Path
W=P(__file__).resolve().parents[1];sys.path.insert(0,str(W/'device-tools'))
from network_guard import call,cli,raw,route,stamp
from handover import closed,which,restore
REG={'新加坡':'SG','台湾':'TW','日本':'JP','美国':'US','韩国':'KR','香港':'HK','澳门':'MO','大陆':'CN'}
FIVE=list(REG)[:5]
TARGETS={'cloudflare':'www.cloudflare.com','github':'github.com','baidu':'www.baidu.com','literal':'1.1.1.1','iana':'www.iana.org','claude':'claude.ai'}
AUX={'api.anthropic.com','ipv6.google.com','2606:4700:4700::1111','example.com','223.5.5.5','119.29.29.29','114.114.114.114','cloudflare-quic.com','www.google.com','www.youtube.com','telegram.org','www.paypal.com','www.bilibili.com','www.taobao.com','chatgpt.com'}
def append(name,row):
 assert re.fullmatch(r'[A-Za-z0-9_-]+',name)
 line=json.dumps(row,ensure_ascii=False)
 assert not re.search(r'://|[\w.-]+@[\w.-]+|[0-9a-fA-F]{8}-[a-fA-F0-9-]{27,}|\d+\.\d+\.\d+\.\d+|/[Uu]sers/',line)
 with (W/'results'/(name+'.jsonl')).open('a') as f:f.write(line+'\n');f.flush();os.fsync(f.fileno())
def records(host,after=None,limit=35):
 assert host in set(TARGETS.values())|AUX
 args=['request','list','--domain',host,'--since','3m','--limit',str(limit)]
 if after:args+=['--after-id',str(after)]
 r=call(*args,timeout=8)
 if 'records' not in r:raise RuntimeError('domain records unavailable')
 return r['records']
def mark(host):return max([int(r['id']) for r in records(host,None,3)]+[0])
def label(s):
 # Only retain the regional display label. Drop optional terminal coefficient.
 s=re.sub(r'[\s·|\-]*\[[^\[\]\n]{1,9}\]\s*$','',s)
 s=re.sub(r'[\U0001F1E6-\U0001F1FF\U0001F000-\U0001FAFF\uFE0F]','',s).strip()
 if re.fullmatch(r'(?:新加坡|台湾|日本|美国|韩国|香港|澳门|大陆|其他地区)(?:[ ·\-]*(?:家宽|宽带|住宅|无港|手动|故障转移|无可用节点|自动|自动选择|星链|蜂窝|中继|专线|\d{1,2})){0,6}',s):return s
 if s in ['AstraProbe','Claude','OpenAI','GitHub','国外默认','国内直连','DIRECT','REJECT','REJECT-DROP','PROXY','Proxy','Final','FINAL','PayPal','Google','YouTube','Telegram','Bilibili','AI','Apple','广告拦截','DIRECT-REAL-IP','支付宝','哔哩哔哩','PayPal·美国固定','Bilibili 港澳台']:return s
 if re.fullmatch('F-(SG|TW|JP|US|KR|HK)-(HOME|CELL|SAT|UNSURE-HOME|ALL)',s):return s
 return '其他成员'
def cleanrule(r,host):
 a=r.split(',')
 if r=='Specific,DIRECT':return r
 if len(a)<2 or not re.fullmatch('[A-Z0-9_-]+',a[0]):return '其他规则'
 typ=a[0];v=a[1]
 if typ=='PROCESS-NAME' and v in ('claude*','/*/Claude.app/*','/*/.local/share/claude/versions/*'):val=v
 elif typ=='DEST-PORT' and v in ('53','443','80'):val=v
 elif typ.startswith('DOMAIN') and (v.lower()==host.lower() or host.lower().endswith('.'+v.lower())) and re.fullmatch('[A-Za-z0-9.-]+',v) and not re.fullmatch('[0-9.]+',v):val=v
 elif typ=='GEOIP' and v in ['CN','HK','US','TW']:val=v
 else:val=''
 return ','.join([t for t in [typ,val,label(a[-1])] if t])
def tickets(host,after,since,until=None,wait=3.0):
 deadline=time.monotonic()+wait;until=until or time.time()
 while True:
  rows=records(host,after)
  keep=[]
  for x in rows:
   if x['id']<=after or x.get('requestStartTime',0)<since*1000-240 or x.get('requestStartTime',0)>until*1000+800:continue
   addr=x.get('directAddress','').lower().rstrip('.')
   if addr not in {host.lower(),host.lower()+':443',host.lower()+':53',host.lower()+':80','['+host.lower()+']','['+host.lower()+']:443'}:continue
   y=call('rule','explain','--request',str(x['id']))
   path=[label(t) for t in x.get('policyPath','').split('▶') if t.strip()]
   keep.append({'id':x['id'],'port_category':('443' if x.get('remotePort')==443 else '53' if x.get('remotePort')==53 else 'none' if not x.get('remotePort') else 'other'),'relative_ms':round(x['requestStartTime']-since*1000),'rule':cleanrule(x.get('rule',''),host),'path':path,'explain':bool(y.get('id')==x['id'] and y.get('policyPath')==x.get('policyPath') and y.get('rule')==x.get('rule'))})
  if keep or time.monotonic()>=deadline:return keep
  time.sleep(.35)
def guard(region='新加坡',active=None,require_closed=True):
 d=call('doctor');v=which(d)
 assert v not in ('original','unknown') and (not active or active==v)
 assert d['vpnStatus']=='connected' and d['tunnelIPCReady'] and d['systemProxyEnabled']
 assert route()=='utun4' and route(True)==route()
 assert call('request','status').get('state')=='recording'
 if require_closed:assert closed()
 x=call('policy','get','Claude');expected=[s+('家宽' if v.startswith('home') else '') for s in FIVE]
 assert x.get('members')==expected
 if region:assert x.get('selected')==expected[FIVE.index(region)]
 return v
def anomaly(row,region):
 if row.get('loc') and row['loc']!=REG[region]:return 'unexpected_country'
 for t in row.get('requests',[]):
  path=t['path'];chain=' '.join(path)
  if 'DIRECT' in chain or '国内直连' in chain:return 'direct'
  if any(s in chain for s in REG if s!=region):return 'unexpected_path'
  if path and 'Claude' not in path and not any(s.startswith('REJECT') for s in path):return 'outside_group'
 return None
def saveprobe(n,row,region):
 fail=anomaly(row,region) if region else None
 if fail:row['alarm']=fail
 append(n,row);print(json.dumps(row,ensure_ascii=False),flush=True)
 if fail:
  restore()
  raise SystemExit('STOP: '+fail)
 return row

def t09(target,exe,tag):
 assert exe in ('claude-curl','other-curl')
 assert (W/'private/claude-curl').read_bytes()==(W/'private/other-curl').read_bytes()
 v=guard();host=TARGETS[target]
 url='https://'+host+('/cdn-cgi/trace' if target in ('cloudflare','literal','claude') else '')
 a=mark(host);start=time.time();st=stamp()
 r=sp.run([str(W/'private'/exe),url],capture_output=True,timeout=20)
 m=re.fullmatch(r'curl=(\d+) http=(\d+) loc=([A-Z]{2}|--)\s*',r.stdout.decode())
 assert m
 end=time.time();q=tickets(host,a,start,end)
 row={'at':st,'tag':tag,'profile':v,'test':target,'program':exe,'curl':int(m[1]),'http':int(m[2]),'loc':m[3] if m[3]!='--' else None,'elapsed_ms':round((end-start)*1000),'requests':q}
 return saveprobe('T09',row,'新加坡' if target=='claude' else None)
if __name__=='__main__':
 os.umask(0o077)
 for t in sys.argv[2:]:
  for exe in (['claude-curl'] if t=='iana' else ['claude-curl','other-curl']):t09(t,exe,sys.argv[1])

