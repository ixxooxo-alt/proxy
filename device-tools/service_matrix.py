"""J10、J11、J13、J14、J24 说明附录 C 公开首页及用户指定的私网路由器首页。
默认只列用法。获授权后 python3 -B service_matrix.py --apply candidate，另加 --lan 从终端隐藏输入私网根地址。
使用 Mac 官方 CLI 查询与校验、连接与策略、网络测试、请求记录及本机 curl。无跟随跳转、无登录，不保存正文。
应用范围限独立实验副本，结束恢复。只保留脱敏字段。
"""
import sys,os,getpass,re,datetime,time,subprocess,signal,json,ipaddress
from urllib.parse import urlsplit
import browser_window as b
import diagnose as d
import loon_snapshot as sn
SITES={
 'claude.ai':'Claude',
 'claude.com':'Claude',
 'js.stripe.com':'Claude',
 'chatgpt.com':'OpenAI',
 'gemini.google.com':'Google AI',
 'grok.com':'Grok',
 'www.google.com':'Google',
 'www.youtube.com':'YouTube',
 'www.netflix.com':'Netflix',
 'open.spotify.com':'Spotify',
 'www.tiktok.com':'TikTok',
 'x.com':'X',
 'www.instagram.com':'Meta 社交',
 'www.reddit.com':'Reddit',
 'telegram.org':'Telegram',
 'outlook.live.com':'Microsoft',
 'github.com':'GitHub',
 'registry.npmjs.org':'开发下载',
 'abema.tv':'Abema',
 'ani.gamer.com.tw':'Bahamut',
 'www.paypal.com':'PayPal',
 'www.apple.com':'Apple',
 'en.wikipedia.org':'国外默认',
 'www.cloudflare.com':'国外默认',
 'app-measurement.com':'广告拦截',
 'www.baidu.com':'直连',
 'www.bilibili.com':'直连',
 'www.zhihu.com':'直连',
 'www.jd.com':'直连',
}
def request_log(host,epoch):
 q=d.cli('request','list','--domain',host,'--since','1m','--limit','50')
 rows=[]
 for x in q.get('records',[]):
  if type(x.get('id'))!=int or x.get('requestStartTime',0)<epoch-200:continue
  detail=b.explain(x['id']);rule=str(x.get('rule',''));final=str(x.get('policyPath')or'')
  entry={'id':x['id'],'policy':d.verified(final),'rule':re.findall(r'DOMAIN-SUFFIX|DOMAIN-KEYWORD|DOMAIN|RULE-SET|IP-CIDR6?|GEOIP|FINAL|REJECT|DIRECT|DEST-PORT',rule)[:3],
      'direct':'DIRECT'in (rule+' '+final+' '+str(detail.get('policy'))).upper(),'connected':bool(x.get('establishTime')),'explain':detail}
  if type(x.get('dnsTime'))in (int,float):entry['dns_ms']=x['dnsTime']
  rows.append(entry)
 return rows,d.err(q)
def get_site(host,expected,is_lan=False):
 if not is_lan and host not in SITES:raise ValueError('unlisted')
 ts=time.time();addr=('http://'if is_lan else 'https://')+host+'/'
 cmd=['/usr/bin/curl','-q','-sS','--connect-timeout','5','--max-time','10','--max-redirs','0','--max-filesize','4194304','-w','\ncheck=%{http_code};%{time_starttransfer};%{time_total}','-K','-']
 if not is_lan:cmd+=['-o','/dev/null']
 q=subprocess.run(cmd,input=('url = "'+addr+'"\n').encode(),capture_output=True,timeout=14)
 z={'host':host if not is_lan else 'LAN gateway','expected':expected,'at':datetime.datetime.fromtimestamp(ts).isoformat(timespec='milliseconds'),'exit':q.returncode}
 m=re.search(rb'check=(\d{3});([0-9.]+);([0-9.]+)\s*$',q.stdout)
 if m:z.update(http=int(m[1]),time_first_byte=float(m[2]),elapsed=float(m[3]))
 if is_lan:
  body=q.stdout[:1048576].lower()
  z['html']=b'<html'in body or b'<!doctype'in body
  z['login_mark']=any(k in body for k in (b'login',b'password','登录'.encode(),'密码'.encode()))
  z['redirect']=300<=z.get('http',0)<400
 del q
 for _ in range(3):
  time.sleep(.37)
  rows,e=request_log(host,int(ts*1000))
  if rows:break
 z.update(records=rows,error=e)
 if any(r['direct']for r in rows)and expected not in ('直连','Apple'):z['STOP']=True
 def matches(r):
  a=(r.get('policy')or r['explain'].get('policy')or'').split('▶')
  top,last=a[0].strip(),a[-1].strip()
  if expected=='直连':return r['direct']or last in ('国内直连','DIRECT')
  if expected=='广告拦截':return last=='REJECT' or 'REJECT'in r['rule']
  if expected=='Apple':return top=='Apple'and r['direct']
  if expected=='PayPal':return top==expected and '美国'in last and any(k in last for k in ('家宽','蜂窝','星链'))
  if expected=='Claude':return top==expected and '新加坡'in last and any(k in last for k in ('家宽','蜂窝','星链'))
  if expected=='OpenAI':return top==expected and '台湾'in last
  return top==expected
 z['in_scope_match']=all(matches(r)for r in rows)if rows else None
 return z
def local_input():
 raw=getpass.getpass('Private router root address only: ')if sys.stdin.isatty()else sys.stdin.readline().strip()
 u=urlsplit(raw);ip=ipaddress.IPv4Address(u.hostname)
 if not any(ip in ipaddress.ip_network(k)for k in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16'))or raw not in ('http://'+str(ip),'http://'+str(ip)+'/'):raise ValueError('local root only')
 return str(ip)
def collect(target,report,router):
 path=sn.OUT/('sites-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['sites']=path.name
 z={'at':d.stamp(),'method':'one unauthenticated GET, no redirect or cookie','changes':report['changes'],'groups':{},'sites':[]}
 def save():
  tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(z,ensure_ascii=False,indent=1));tmp.replace(path)
 def guard():
  if(sn.OUT/'STOP').exists()or not target.startswith('check-')or d.active()!=target or d.cli('status').get('vpnStatus')!='connected':raise RuntimeError('guard')
 def stop():
  z['STOP']=True;report['STOP']=True;save();sn.stop()
 guard()
 for k in sn.groups(target):
  if k['name']in ('国外默认','OpenAI','Claude','PayPal','Apple','广告拦截','香港·手动','新加坡家宽·手动'):
   z['groups'][k['name']]=k['selected']or k['members'][0]
 save()
 if any(z['groups'].get(k)!=v for k,v in [('国外默认','香港'),('OpenAI','台湾·无港'),('Claude','新加坡家宽')]):raise RuntimeError('defaults')
 z['openai_trace']=d.probes('chatgpt.com');save()
 if z['openai_trace'].get('stop'):stop()
 for h,v in list(SITES.items())+([(router,'直连')]if router else[]):
  guard()
  a=get_site(h,v,h==router)
  z['sites'].append(a);save()
  print(len(z['sites']),a['host'],a.get('http'),a['in_scope_match'],[i['id']for i in a['records']],flush=True)
  if a.get('STOP'):stop()
 z['end']=d.stamp();save()
if __name__=='__main__':
 if sys.argv[1:] not in (['--apply','candidate'],['--apply','candidate','--lan']):print(__doc__);sys.exit()
 os.umask(0o077)
 if len(SITES)!=29 or (sn.OUT/'STOP').exists()or(b.ROOT.exists()and(not b.checkstate() or any(b.ROOT.iterdir()))):raise SystemExit('not ready')
 signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
 try:
  router=local_input()if '--lan'in sys.argv else None
  d.measure(['candidate'],lambda target,report:collect(target,report,router))
 except Exception as e:print('failed',type(e).__name__);sys.exit(1)
