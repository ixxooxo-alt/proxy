"""Mac Loon 指定网页的实测字段，需查询与校验、请求记录、网络测试、连接与策略。只保留固定域名的脱敏结果。
无参数仅显示说明。--apply candidate 在独立副本有限时开启记录，--apply matched 为原 DNS 对照。
运行时用无痕浏览器手动打开指定网页。在另一窗口运行 --finish 提前结束。自动恢复及安全前置检查见 diagnose.py。
"""
import datetime,ipaddress,json,os,re,sys,time,signal,subprocess
from pathlib import Path
import diagnose as d
import loon_snapshot as sn
from collections import Counter
OUT=sn.OUT
DNS=['claude.ai','api.anthropic.com','chatgpt.com','www.google.com','github.com','en.wikipedia.org','www.dnsleaktest.com','www.baidu.com']
RTC=['browserleaks.com','ipleak.net','stun.l.google.com','stun1.l.google.com','stun2.l.google.com','stun3.l.google.com','stun4.l.google.com','stun.cloudflare.com']
WEB=DNS+['www.cloudflare.com','cloudflare-quic.com','ipv6.google.com']+RTC
ROOT=Path(os.environ.get('TMPDIR','/tmp'))/'LoonAudit-9daa3f9-Status'
def checkstate():
 return ROOT.is_dir()and not ROOT.is_symlink()and ROOT.stat().st_uid==os.getuid()and ROOT.stat().st_mode&0o077==0
def clean(v):return d.verified(v) if type(v)!=int else v
def requests(h,start):
 if h not in WEB:raise ValueError('domain')
 r=d.cli('request','list','--domain',h,'--since','15m','--limit','100')
 items=[]
 for x in r.get('records',[]):
  if x.get('requestStartTime',0)<start or not isinstance(x.get('id'),int):continue
  path=d.verified(x.get('policyPath'))
  y={k:clean(x[k]) for k in ['id','sessionState','statusCode','dnsTime','protocol','uploadBytes','downloadBytes','requestStartTime','requestEndTime','establishTime'] if k in x}
  y.update(domain=h,policy=path,ruleType=re.findall(r'(?i)DOMAIN-SUFFIX|DOMAIN-KEYWORD|DOMAIN|RULE-SET|IP-CIDR6?|GEOIP|FINAL|UDP|REJECT|DIRECT',str(x.get('rule','')))[:3],direct='DIRECT' in (str(x.get('policyPath'))+' '+str(x.get('rule'))).upper())
  y['start']=datetime.datetime.fromtimestamp(x['requestStartTime']/1000).isoformat(timespec='milliseconds')
  items.append(y)
 return items,d.err(r)
def explain(i):
 e=d.cli('rule','explain','--request',str(int(i)))
 return dict(policy=d.verified(e.get('policyPath')),status=d.err(e),kind=d.verified(e.get('type')))
def probe6():
 flags=subprocess.run(['/sbin/ifconfig'],capture_output=True,text=True).stdout
 has=any(ipaddress.ip_address(z).is_global for z in re.findall(r'inet6\s+([a-f0-9:]+)',flags,re.I)if ':'in z)
 a={'ipv6_global':has}
 if has:
  host='2606:4700:4700::1111'
  cp=subprocess.run(['/usr/bin/curl','-q','-6','-sS','-m','10','https://['+host+']/cdn-cgi/trace'],capture_output=True,timeout=12)
  a['exit']=cp.returncode
  for k,v in re.findall(rb'^(loc|warp)=([a-zA-Z0-9]{2,6})\s*$',cp.stdout,re.M):a[k.decode()]=v.decode()
  a['family']='v6' if re.search(rb'^ip=[0-9a-f]*:',cp.stdout,re.M|re.I)else ('v4' if re.search(rb'^ip=\d+\.',cp.stdout,re.M)else None)
  logs=d.cli('request','list','--domain',host,'--since','1m')
  a['query']=d.err(logs);a['records']=[dict(id=t['id'],policy=d.verified(t.get('policyPath')),direct='DIRECT'in str(t.get('policyPath'))) for t in logs.get('records',[]) if type(t.get('id'))==int]
 return a
def collect(target,report):
 label=report['changes'][0]
 t0=time.monotonic();epoch=int(time.time()*1000)
 payload={'variant':label,'time':d.stamp(),'proxy_env':any(k.lower().endswith('_proxy')for k in os.environ),'records':{},'errors':{},'rules':[]}
 if d.active()!=target:raise RuntimeError('switch')
 path=OUT/('browser-'+label+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['web']=path.name
 def save():
  f=path.with_suffix('.partial')
  f.write_text(json.dumps(payload,ensure_ascii=False,indent=1));f.replace(path)
 def stop():
  payload['STOP']=True;report['STOP']=True;save();sn.stop()
 def query(names=WEB):
  if d.active()!=target:raise RuntimeError('external switch')
  for name in names:
   items,err=requests(name,epoch)
   if err!='none':payload['errors'][name]=err
   for y in items:
    key=str(y['id'])
    previous=payload['records'].get(key)
    if previous:y['explain']=previous['explain']
    else:y['explain']=explain(key)
    payload['records'][key]=y
    if name!='www.baidu.com'and (y['direct']or'DIRECT'in str(y.get('explain'))):stop()
  payload['last']=d.stamp();save()
 try:
  payload['groups']=sn.groups(target)
  payload['ipv6']=probe6()
  if payload['ipv6'].get('loc')=='CN' or any(t['direct']for t in payload['ipv6'].get('records',[])):stop()
  for h in DNS:
   z=sn.match(h,dict(kind='host',expected='',target=h))
   z.pop('comparison',None);payload['rules'].append(z)
   if z['policy']=='DIRECT'and h!='www.baidu.com':stop()
  p=subprocess.run(['/usr/bin/curl','-q','-s','-m','10','-o','/dev/null','-w','%{http_code}','https://www.baidu.com'],capture_output=True,timeout=12)
  payload['baidu']=p.stdout.decode()if p.stdout.isdigit()else 'n/a'
  payload['trace']=d.probes('www.cloudflare.com')
  if payload['trace']['stop']:stop()
  query()
  print('ready',path.name,payload['ipv6'],payload['trace'].get('loc'),payload['baidu'],flush=True)
  (ROOT/'ready').write_text(label)
  limit=780 if label=='candidate'else 180
  while time.monotonic()-t0<limit and not (ROOT/'finish').exists()and not(OUT/'STOP').exists():
   query()
   for i in range(6):
    if (ROOT/'finish').exists()or (OUT/'STOP').exists():break
    time.sleep(1)
  query()
  payload['end']=d.stamp();save()
  print('capture',Counter(x['domain']for x in payload['records'].values()),flush=True)
 finally:
  for n in ('ready','finish'):
   f=ROOT/n
   if f.exists()and not f.is_symlink():f.unlink()
if __name__=='__main__':
 if sys.argv[1:]==['--finish']and checkstate()and(ROOT/'ready').is_file():(ROOT/'finish').touch()
 elif len(sys.argv)==3 and sys.argv[1]=='--apply'and sys.argv[2]in ('candidate','matched')and not (OUT/'STOP').exists():
  os.umask(0o077);ROOT.mkdir(mode=0o700,exist_ok=True)
  if not checkstate()or any(ROOT.iterdir()):raise SystemExit('state')
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure([sys.argv[2]],extra=collect)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
