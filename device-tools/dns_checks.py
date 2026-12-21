# Public archive only. Resolver placeholders are intentionally disabled.
"""Mac Loon L21、L23、L26。标准库调用 Apple curl、dig 和官方 CLI，只输出类别、策略、计时和地区。--apply all53 给修复版的本机副本试用官方示例的通配项。--apply guard53 则不改其余 DNS 设置，只在局域网例外之后加目标端口拒绝规则。
默认不访问网络。--apply candidate 测独立修复副本，需用户允许切换、网络测试、请求记录、连接与策略，结束还原。
--domestic 是随本次测试窗口运行的独立 3×3 国内 DNS 计时查询。无需改动配置或缓存。
"""
import sys,datetime,time,json,ipaddress,re,subprocess,signal
import diagnose as d
import loon_snapshot as sn
from browser_window import requests,explain
def measure_dns():
 out=[]
 for host in ('www.baidu.com','www.taobao.com','www.qq.com'):
  for i in range(3):
   ts=time.perf_counter();q=d.cli('dns','query',host,'--type','A')
   ms=round((time.perf_counter()-ts)*1000,1);server=q.get('server','')
   brand=next((label for k,label in [('resolver-9a069c72.invalid','Ali'),('resolver-0759a43d.invalid','Tencent'),('resolver-b11ec1a6.invalid','Tencent')]if k in server),'not listed')
   out.append(dict(host=host,n=i+1,at=d.stamp(),cli_ms=ms,transport='DoH' if server.startswith('https://')else 'other',provider=brand,via=d.verified(q.get('via')),cache=bool(q.get('fromCache')),answer_count=len(q.get('answers',[])),error=d.err(q)))
 return out
def is_fake(a):return a in ipaddress.ip_network('198.18.0.0/15')
def snitest():
 host='chatgpt.com'
 v=subprocess.run(['/usr/bin/curl','-q','-m','10','-sS','-H','accept: application/dns-json','https://resolver.invalid/dns-query?name=chatgpt.com&type=A'],capture_output=True,timeout=14)
 r={'at':d.stamp(),'resolver_exit':v.returncode}
 try:ip=next(str(ipaddress.IPv4Address(a['data'])) for a in json.loads(v.stdout).get('Answer',[])if a.get('type')==1 and ipaddress.IPv4Address(a['data']).is_global)
 except (StopIteration,KeyError,ValueError,TypeError):return r
 r['address_available']=True
 request='resolve = "chatgpt.com:443:'+ip+'"\n'
 start=int(time.time()*1000)
 q=subprocess.run(['/usr/bin/curl','-q','-sS','-m','10','-K','-','-w','\nhttp=%{http_code}','https://chatgpt.com/cdn-cgi/trace'],input=request.encode(),capture_output=True,timeout=14)
 r['exit']=q.returncode
 for k,v in re.findall(rb'^(loc|colo|http)=([A-Z0-9]{2,4})\s*$',q.stdout,re.M):r[k.decode()]=v.decode()
 time.sleep(.8);rows,err=requests(host,start-150)
 ids={row['id']for row in rows}
 for row in rows:row['matched_by']='domain'
 exact=d.cli('request','list','--domain',ip,'--since','1m','--limit','35')
 r['literal_query']=d.err(exact)
 for q in exact.get('records',[]):
  if q.get('requestStartTime',0)<start-150 or not isinstance(q.get('id'),int)or q['id']in ids:continue
  path=d.verified(q.get('policyPath'));direct='DIRECT' in (str(q.get('rule'))+str(q.get('policyPath'))).upper()
  rows.append(dict(id=q['id'],matched_by='literal',policy=path,direct=direct,ruleType=re.findall('DOMAIN-SUFFIX|FINAL|GEOIP|IP-CIDR|DIRECT',str(q.get('rule','')))))
 if not rows:
  time.sleep(1);rows,err=requests(host,start-150)
  for row in rows:row['matched_by']='domain-delayed'
 for row in rows:row['explain']=explain(row['id'])
 r['records']=rows;r['query']=err
 r['STOP']=r.get('loc')=='CN' or any(t['direct']or 'DIRECT' in str(t['explain'])for t in rows)
 return r
def domestic_web():
 out=[]
 for name in ('www.baidu.com','www.qq.com','www.taobao.com'):
  t=time.monotonic();ts=int(time.time()*1000)
  q=subprocess.run(['/usr/bin/curl','-q','-m','7','-sS','-o','/dev/null','-w','%{http_code}','https://'+name+'/'],capture_output=True,timeout=10)
  row={'host':name,'elapsed':round(time.monotonic()-t,3),'exit':q.returncode,'http':int(q.stdout)if q.stdout.isdigit()else None}
  time.sleep(.4)
  dlist=d.cli('request','list','--domain',name,'--since','1m','--limit','20')
  row['paths']=[{'id':x.get('id'),'policy':d.verified(x.get('policyPath'))} for x in dlist.get('records',[])if x.get('requestStartTime',0)>=ts-120]
  out.append(row)
 return out
def external(resolver,label):
 start=int(time.time()*1000)
 r=subprocess.run(['/usr/bin/dig','+short','+time=3','+tries=1','@'+resolver,'claude.ai','A'],capture_output=True,timeout=6)
 rule=d.cli('rule','match',resolver,'--protocol','udp','--port','53')
 out={'static_check':dict(status=d.verified(rule.get('status')),policy=d.verified(rule.get('policy')),kind=d.verified(rule.get('type')),error=d.err(rule)),'label':label,'at':d.stamp(),'exit':r.returncode,'replies':[]}
 for l in r.stdout.decode(errors='ignore').splitlines():
  try:a=ipaddress.IPv4Address(l)
  except ValueError:continue
  out['replies'].append('fake-range' if is_fake(a)else('routable'if a.is_global else'other'))
 if not out['replies']:out['no_result']='timeout'if r.returncode==9 else 'no A answers'
 time.sleep(.35)
 v=d.cli('request','list','--domain',resolver,'--since','1m','--limit','30')
 out['query']=d.err(v);out['records']=[]
 for x in v.get('records',[]):
  if x.get('requestStartTime',0)<start or not isinstance(x.get('id'),int):continue
  path=d.verified(x.get('policyPath'));q=explain(x['id'])
  out['records'].append(dict(id=x['id'],policy=path,explain=q,rule=re.findall('DEST-PORT|DOMAIN-SUFFIX|IP-CIDR|GEOIP|FINAL|UDP|REJECT|DIRECT',str(x.get('rule','')))[:4],udp='UDP'in str(x.get('rule'))))
  if label in ('Google','Quad9') and 'DIRECT'in str(x.get('policyPath')):out['STOP']=True
 return out
def active_test(profile):
 return d.active()==profile and profile.startswith('check-') and not(sn.OUT/'STOP').exists()
def collect(target,report):
 if not active_test(target):raise ValueError('profile')
 a={'start':d.stamp(),'variant':'+'.join(report['changes']),'domestic':measure_dns(),'external':[]}
 f=sn.OUT/('dns-checks-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 def save():f.write_text(json.dumps(a,ensure_ascii=False,indent=1))
 report['checks']=f.name
 a['sni']=snitest();save()
 if a['sni'].get('STOP'):report['STOP']=True;sn.stop()
 for resolver,label in [('resolver-838c4c25.invalid','Google'),('resolver-1a22570d.invalid','Quad9'),('resolver-802fea72.invalid','114DNS'),('resolver-9a069c72.invalid','Ali')]:
  if not active_test(target):raise ValueError('profile')
  r=external(resolver,label)
  a['external'].append(r);save()
  if r.get('STOP'):report['STOP']=True;sn.stop()
 a['domestic_web']=domestic_web();save()
 a['end']=d.stamp();save()
 print('checks',a['sni'].get('loc'),[(t['label'],t['replies'],t.get('query'))for t in a['external']],flush=True)
if __name__=='__main__':
 if sys.argv[1:]==['--domestic'] and active_test(d.active()or''):
  print(json.dumps(measure_dns(),ensure_ascii=False,indent=1))
 elif len(sys.argv)==3 and sys.argv[1]=='--apply'and sys.argv[2] in ('candidate','all53','guard53') and not(sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate']+([sys.argv[2]] if sys.argv[2]!='candidate'else[]),extra=collect)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
