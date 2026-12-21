"""Mac Loon L22 额外对照。仅访问两个公共域名的根页面，不登录，不允许不安全连接。先看 apple_lookup.py 的记录。
无参数不发起请求。需要 web_session.py 正在独立副本执行，且用户同意临时改选 Apple AI。
python3 -B apple_pair.py --probe usa 在已获准并完成 --mark apple 后执行。--probe domestic 在还原默认组后执行。
不修改设备。每个主机发起三个独立请求，只记录响应状态、耗时、Loon 记录和规则匹配。
"""
import sys,os,json,subprocess,datetime,time
import browser_window as b
import diagnose as d
import loon_snapshot as sn
def run(which):
 expect={'usa':('apple','美国'),'domestic':('normal','国内直连')}[which]
 profile=d.active()
 def check():
  if not b.checkstate() or not profile.startswith('check-')or d.active()!=profile or (sn.OUT/'STOP').exists():raise RuntimeError('profile')
  if (b.ROOT/'web_ready').read_text()!=expect[0]:raise RuntimeError('wrong stage')
  g=d.cli('policy','get','Apple AI')
  if 'DIRECT'in g.get('members',[]):sn.stop()
  if (g.get('selected')or g['members'][0])!=expect[1]:raise RuntimeError('wrong choice')
 check()
 rows=[]
 path=sn.OUT/('apple-pair-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 for repeat in (1,2,3):
  for host in ('smoot.apple.com','api.smoot.apple.com','guzzoni.apple.com'):
   check()
   if host not in b.WEB:b.WEB.append(host)
   m=sn.match(host,dict(kind='host',expected='',target=host));m.pop('comparison',None)
   if m.get('policy')!='Apple AI':raise RuntimeError('rule mismatch')
   epoch=int(time.time()*1000)
   q=subprocess.run(['/usr/bin/curl','-q','-sS','--http1.1','-m','6','-o','/dev/null','-w','%{http_code} %{time_connect} %{time_appconnect} %{time_starttransfer}','https://'+host+'/'],capture_output=True,timeout=9)
   r={'phase':which,'repeat':repeat,'host':host,'match':m,'time':datetime.datetime.fromtimestamp(epoch/1000).isoformat(timespec='milliseconds'),'exit':q.returncode}
   if q.stdout and all(c in b'0123456789. 'for c in q.stdout):r['http_connect_tls_firstbyte']=q.stdout.decode().strip().split(' ')
   time.sleep(.25);xs,err=b.requests(host,epoch-100)
   for x in xs:x['explain']=b.explain(x['id'])
   r['records']=xs;r['query_status']=err
   rows.append(r)
   f=path.with_suffix('.part');f.write_text(json.dumps(rows,ensure_ascii=False,indent=1));f.replace(path)
   print(repeat,host,q.returncode,r.get('http_connect_tls_firstbyte',[None])[0],[(x['id'],x['policy'])for x in xs],flush=True)
   if which=='usa' and any(x['direct']or 'DIRECT'in str(x['explain'])for x in xs):sn.stop()
if __name__=='__main__':
 if len(sys.argv)==3 and sys.argv[1]=='--probe'and sys.argv[2]in ('usa','domestic'):
  os.umask(0o077)
  try:run(sys.argv[2])
  except Exception as e:print(type(e).__name__);sys.exit(1)
 else:print(__doc__)
