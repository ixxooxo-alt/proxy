"""Mac 版 Loon 独立配置归因。默认只查询就绪状态。
需用户本人允许 Mac 临时切换网络、连接与策略、网络测试、请求记录模块。
--apply 切换独立本机临时副本，运行节点与无凭据网页探测，退出时恢复原配置。
本机已导入的凭据只随临时副本留在 Loon 自身目录。无联网下载代码或原始日志。
仅在本机用户已指定以下三个配置的情况下适用。脚本不会修改这三份文件。
"""
import datetime,json,os,re,sys,subprocess,time,uuid,signal,ipaddress
from pathlib import Path
BIN='/Applications/Loon.app/Contents/MacOS/loon-cli'
ROOT=Path('/Library/Application Support/com.loon.Loon/config')
OLD,HOME,PROVIDER='MESL_1.conf','loon-jiakuan.conf','MESL_2.conf'
SAMPLES=['🇸🇬 新加坡 12 家宽','🇨🇳 台湾 01 [0.3X]','🇨🇳 台湾 08 家宽','🇭🇰 香港 01']
def stamp():return datetime.datetime.now().isoformat(timespec='seconds')
def cli(*args,timeout=18):
 r=subprocess.run([BIN,*args],stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=timeout)
 try:d=json.loads(r.stdout if r.returncode==0 else r.stderr)
 except (ValueError,UnicodeError):return {'error':'no_json'}
 if type(d)!=dict:return {'error':'wrong_format'}
 return d
def err(d):
 e=d.get('error','')
 return e if isinstance(e,str) and re.fullmatch('[a-z_]{1,55}',e) else ('unclassified'if e else 'none')
def active():return cli('doctor',timeout=70).get('activeProfile')
def one(s,k):
 x=[l for l in s.splitlines()if re.match('^'+re.escape(k)+r'\s*=',l)]
 if len(x)!=1:raise RuntimeError('key count')
 return x[0]
def make(changes):
 s=(ROOT/HOME).read_text();src=(ROOT/PROVIDER).read_text()
 if '2026.12.19-1' not in s or '新加坡家宽·手动' not in s:raise ValueError('base')
 # 只保留与日常配置完全相同的非活动证书设置，所有变体以同样方式规范化。
 m=re.compile(r'(?im)^\[mitm\][^\S\n]*\n')
 old=m.split((ROOT/OLD).read_text())[-1].strip();tmp=m.split(s)[-1].strip()
 if old!='skip-server-cert-verify = false' or re.sub(r'(?m)^hostname[ \t]*=[ \t]*$','',tmp).strip()!=old:raise ValueError('different security settings')
 s=m.split(s)[0]+'[Mitm]\n'+old+'\n'
 for c in changes:
  if c in ('candidate','matched'):
   from hashlib import sha256
   f=Path(__file__).resolve().parent.parent/'fix'/'loon-jiakuan-9daa3f9-dns-fix.conf'
   public=f.read_bytes()
   if sha256(public).hexdigest()!='cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319':raise ValueError('candidate digest')
   value=public.decode()
   local_row=one(s,'订阅1');public_row=one(value,'订阅1')
   opaque=local_row.partition('=')[2].split(',',1)[0].strip()
   ph=public_row.partition('=')[2].split(',',1)[0].strip()
   if 'REPLACE-ME.invalid' not in ph or value.count(ph)!=1 or not opaque.startswith('https://'):raise ValueError('input')
   if 'server-dns=' in public_row or not public_row.endswith('enabled=true'):raise ValueError('not inheriting')
   sec=m.split(value)
   if len(sec)!=2 or re.sub(r'(?m)^hostname[ \t]*=[ \t]*$','',sec[-1]).strip()!=old:raise ValueError('security delta')
   if c=='matched':
    # 对照使用同样的公开模板并只带回原来的 DNS 字段。
    suffix=re.search(r',\s*server-dns="([0-9.,]+)"\s*$',local_row)
    value=value.replace(public_row,public_row+', server-dns="'+suffix[1]+'"')
   s=m.split(value)[0].replace(ph,opaque)+'[Mitm]\n'+old+'\n'
   continue
  if c=='base':continue
  if c=='inherit':
   a=one(s,'订阅1');b=re.sub(r',\s*server-dns="[^"\r\n]+"\s*$','',a)
  elif c=='providerdns':
   import subscription_summary as ss
   vals=ss.resolvers(ss.cache())
   if not ss.read()['same_as_provider_global'] or len(vals)!=2:raise ValueError('unconfirmed')
   a=one(s,'订阅1');q=re.search(r',\s*server-dns="([^"\r\n]+)"\s*$',a)
   b=a[:q.start()]+',server-dns="'+','.join(vals)+'"'
  elif c in ('sys','dohali','dohtx','dohboth','port53'):
   a=one(s,'订阅1');q=re.search(r',\s*server-dns="([^"\r\n]+)"\s*$',a)
   dd=[i.strip()for i in one(s,'doh-server').split('=',1)[1].split(',')]
   if not len(dd)==2 or not all(re.fullmatch(r'https://[0-9.]+/dns-query',j)for j in dd):raise ValueError('unexpected provider')
   servers=q[1].split(',')
   if len(servers)!=2 or [ipaddress.ip_address(k).version for k in servers]!=[4,4]:raise ValueError('dns type')
   value={'sys':'system','dohali':dd[0],'dohtx':dd[1],'dohboth':','.join(dd),'port53':servers[0]+':53'}[c]
   b=a[:q.start()]+',server-dns="'+value+'"'
  elif c in ('ali','tencent','aliraw','txraw','reverse'):
   a=one(s,'订阅1');q=re.search(r',\s*server-dns="([^"\r\n]+)"\s*$',a)
   servers=q[1].split(',')
   if len(servers)!=2 or [ipaddress.ip_address(k).version for k in servers]!=[4,4]:raise ValueError('dns type')
   value=servers[0]if c in ('ali','aliraw')else servers[1]
   if c=='reverse':value=','.join(reversed(servers))
   if not c.endswith('raw'):value='"'+value+'"'
   b=a[:q.start()]+',server-dns='+value
  elif c in ('doh','dual','probe','plain','real','bypass','skip'):
   k={'doh':'doh-server','dual':'ip-mode','probe':'proxy-test-url','plain':'dns-server','real':'real-ip','skip':'skip-proxy','bypass':'bypass-tun'}[c]
   a=one(s,k);b=one(src,k)
  elif c in ('quic','udp','fast'):
   a=one(s,'订阅1');k={'quic':'block-quic','udp':'udp','fast':'fast-open'}[c]
   b=re.sub(r'(?<=,)' + r'\s*' + k+r'=(true|false)\b',k+'=default',a)
  elif c=='prefer':
   a=one(s,'ip-mode');b=one((ROOT/OLD).read_text(),'ip-mode')
  elif c=='sniff':
   a=one(s,'sni-sniffing');b='sni-sniffing = false'
  elif c in ('f60hk','f60sg'):
   from failover_track import interval_edge
   a,b=interval_edge(s,c)
  elif c=='guard53':
   a=next(l for l in s.splitlines()if l.startswith('# ==== 2b '))
   b='DEST-PORT,53,REJECT\n'+a
  elif c=='all53':a=one(s,'hijack-dns');b='hijack-dns = *:53'
  elif c=='nohijack':a=one(s,'hijack-dns');b='# DNS redirect omitted for local measurement'
  else:raise ValueError('variant')
  if a==b or s.count(a)!=1:raise ValueError('no unique delta')
  s=s.replace(a,b)
 if any('DIRECT' in [f.strip()for f in line.split('=',1)[1].split(',')] and not line.startswith(('广告拦截 ','国内直连 '))for line in s.split('[Proxy Group]',1)[1].split('[Rule]',1)[0].splitlines() if '=' in line and not line.startswith(('#',';'))):raise ValueError('direct')
 return s
def select(name):
 a=time.monotonic()
 try:r=cli('profile','switch',name,timeout=110)
 except subprocess.TimeoutExpired:r={'error':'tool_timeout'}
 for i in range(22):
  d=cli('doctor',timeout=70)
  if d.get('activeProfile')==name and d.get('vpnStatus')=='connected' and d.get('tunnelIPCReady',True):
   return [True,round(time.monotonic()-a,2),err(r)]
  if err(r) not in ('none','tool_timeout','timeout','ipc_timeout') and i>=2:break
  time.sleep(1)
 return [False,round(time.monotonic()-a,2),err(r)]
def verified(v):
 if not isinstance(v,str) or len(v)>112 or re.search(r'://|@|[=:]|\d+\.\d+\.\d+|[A-Za-z0-9_-]{24,}|\.[a-z]{2,5}',v):return None
 return v
def probes(h):
 allowed=['claude.ai','chatgpt.com','www.cloudflare.com']
 if h not in allowed:raise ValueError()
 m=cli('request','list','--domain',h,'--since','2m')
 lo=max([r['id'] for r in m.get('records',[])]+[0])
 a=time.monotonic()
 r=subprocess.run(['/usr/bin/curl','-q','--max-time','7','-sS','-w','\ncode=%{http_code}','https://'+h+'/cdn-cgi/trace'],capture_output=True,timeout=11)
 v={'host':h,'exit':r.returncode,'seconds':round(time.monotonic()-a,3)}
 for k,z in re.findall(rb'^(loc|code)=([A-Z0-9]{2,3})\s*$',r.stdout,re.M):v[k.decode()]=z.decode()
 time.sleep(.42)
 rr=cli('request','list','--domain',h,'--since','1m')
 v['records']=[{'id':q['id'],'group':verified(q.get('policyPath')),'established':bool(q.get('establishTime'))}for q in rr.get('records',[])if q.get('id',0)>lo][:6]
 v['stop']=v.get('loc')=='CN'or any('DIRECT'in str(k['group'])for k in v['records'])
 return v
def measure(changes,extra=None):
 os.umask(0o077)
 report={'no_empty_hostname':True,'start':stamp(),'changes':changes,'mode':'single' if len(changes)==1 else 'combined','probes':[],'nodes':[]}
 target='check-'+uuid.uuid4().hex[:10]+'.conf'
 p=ROOT/target
 dest=Path(__file__).resolve().parent.parent/'results'/('local-test-'+datetime.datetime.now().strftime('%H%M%S')+'-'+'-'.join(changes)+'.json')
 def save():dest.write_text(json.dumps(report,ensure_ascii=False,indent=1))
 d=cli('doctor')
 if d.get('activeProfile')!=OLD or d.get('vpnStatus')!='connected' or not all(d.get('permissions',{}).get(k)for k in ('connections','network_testing','request_records')):raise ValueError('preflight')
 if cli('request','status').get('state')!='stopped':raise ValueError('recording check')
 if any(cli('policy','get',k).get('selected')!='🇨🇳 台湾 08 家宽' for k in ('AI','Proxy')):raise ValueError('original changed')
 if p.exists() or p.is_symlink():raise FileExistsError()
 raw=make(changes)
 started=False;owned=False;attempt=False
 try:
  with p.open('x',encoding='utf-8')as f:owned=True;f.write(raw)
  del raw
  for i in range(6):
   if target in cli('profile','list').get('profiles',[]):break
   time.sleep(.5)
  else:raise RuntimeError('not visible')
  if active()!=OLD:raise RuntimeError('original changed')
  attempt=True
  report['load']=select(target);save()
  print('load',changes,report['load'],flush=True)
  if not report['load'][0]:return
  a=cli('node','list'); names=[x['name'] for x in a.get('items',[])if x.get('source')=='订阅1']
  report['subscribed']=len(names);report['groups']=cli('policy','list','--limit','200').get('count')
  if report['groups']!=79 or not set(SAMPLES).issubset(names):raise RuntimeError('sampling unavailable')
  local=p.read_text()
  report['effective']={'server_override':'server-dns=' in one(local,'订阅1'),'doh_matches_provider':one(local,'doh-server')==one((ROOT/PROVIDER).read_text(),'doh-server'),'ip_mode':verified(one(local,'ip-mode').split('=',1)[1].strip()),'quic_flag':('block-quic=true' in one(local,'订阅1'))}
  reg=re.search(r',\s*server-dns=(.+)$',one(local,'订阅1'))
  report['effective']['guard53']=any(re.fullmatch(r'(?i)DEST-PORT,\s*53,\s*REJECT',u.strip())for u in local.splitlines())
  report['effective']['all53']=one(local,'hijack-dns').split('=',1)[1].strip()=='*:53' if 'nohijack' not in changes else False
  report['effective']['server_count']=len(reg[1].strip('"').split(',')) if reg else 0
  report['effective']['quoted']=reg[1].startswith('"') if reg else None
  del local
  if active()!=target:raise RuntimeError('changed externally')
  started=cli('request','start').get('state')=='recording'
  if not started:raise RuntimeError('logging')
  for name in SAMPLES:
   d=cli('benchmark','node',name,'订阅1')
   rawres=d.get('results',{}).get(name)
   res=rawres if type(rawres)==str and re.fullmatch(r'[0-9ms ,TtiImeouFaAlEd.f-]{1,50}',rawres) else None
   report['nodes'].append([name,verified(d.get('result')),res])
  save()
  for h in ['claude.ai','chatgpt.com','www.cloudflare.com']:
   if active()!=target:raise RuntimeError('lost')
   z=probes(h);report['probes'].append(z);save()
   if z['stop']:report['STOP']=True;break
  if extra and not report.get('STOP'):
   extra(target,report);save()
  print('nodes',[(x[1],x[2])for x in report['nodes']],'trace',[(z['host'],z['exit'],z.get('loc'),z['stop'])for z in report['probes']],flush=True)
 except BaseException as e:report['error']=type(e).__name__;print('halt',type(e).__name__,flush=True)
 finally:
  if started:
   try:cli('request','stop')
   except Exception:pass
  for _ in range(3):
   try:
    cur=active()
    if cur==OLD:break
    if cur!=target and cur is not None:break
    if attempt and cur==target:report['return']=select(OLD)
   except Exception:time.sleep(1)
  v=cli('doctor',timeout=75)
  report['restored']=v.get('activeProfile')==OLD and v.get('vpnStatus')=='connected'
  report['initial_selection_restored']=report['restored'] and all(cli('policy','get',k).get('selected')=='🇨🇳 台湾 08 家宽' for k in ('AI','Proxy'))
  if owned and report['restored'] and p.is_file()and not p.is_symlink():p.unlink()
  report['removed']=not p.exists()
  report['recording_after']=verified(cli('request','status').get('state'));report['end']=stamp();save()
  print('restored',report['restored'],report['initial_selection_restored'],'removed',report['removed'],report['recording_after'],dest.name,flush=True)
if __name__=='__main__':
 if len(sys.argv)>=3 and sys.argv[1]=='--apply':
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:measure(sys.argv[2:])
  except Exception as e:print('stopped',type(e).__name__);sys.exit(1)
 else:print('Original selected',active()==OLD,'local inputs present',all((ROOT/k).is_file()for k in (OLD,HOME,PROVIDER)))
