# Public archive only. Resolver placeholders are intentionally disabled.
"""L23 对照。仅在运行中的 Mac Loon 临时副本里调用本地网络测试模块，无参数只显示说明。
python3 -B dns_wall_time.py --sample 运行 9 次官网 DNS 查询和一次本机路由查询，写入 results。
输出只保留供应商、协议、计时、缓存和路由接口类型。无实际 IPv6 连接，不会写出地址。
"""
import subprocess,sys,datetime,time,re,json,os
import diagnose as d
import loon_snapshot as sn

def route_type():
 q=subprocess.run(['/sbin/route','-n','get','-inet6','2606:4700:4700::1111'],capture_output=True,timeout=5)
 m=re.search(rb'interface:\s*(\w+)',q.stdout)
 return ('absent' if q.returncode or not m else 'tunnel' if m[1].startswith(b'utun') else 'physical' if m[1].startswith(b'en') else 'other')

def sample():
 target=d.active()
 if not target.startswith('check-')or(sn.OUT/'STOP').exists():raise RuntimeError('no active test')
 z={'start':d.stamp(),'interface_type':route_type(),'rows':[]}
 p=sn.OUT/('dns-wall-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 for h in ('www.baidu.com','www.taobao.com','www.qq.com'):
  for n in range(1,4):
   if d.active()!=target or (sn.OUT/'STOP').exists():raise RuntimeError('test stopped')
   v=subprocess.run(['/usr/bin/time','-p',d.BIN,'dns','query',h,'--type','A'],capture_output=True,timeout=15,env=dict(os.environ,LC_ALL='C'))
   a=json.loads(v.stdout) if not v.returncode else {}
   tt={k:float(x) for k,x in re.findall(r'^(real|user|sys)\s+(\d+\.\d+)\s*$',v.stderr.decode('utf-8','ignore'),re.M)}
   r=a.get('server')or''
   provider=next((alias for k,alias in [('resolver-9a069c72.invalid','Ali'),('resolver-0759a43d.invalid','Tencent'),('resolver-b11ec1a6.invalid','Tencent')] if k in r),'unreported')
   z['rows'].append(dict(host=h,n=n,wall_s=tt,exit=v.returncode,cache=a.get('fromCache')is True,answers=len(a.get('answers',[])),protocol='DoH' if r.startswith('https://')else 'unknown',provider=provider))
   t=p.with_suffix('.part');t.write_text(json.dumps(z,ensure_ascii=False,indent=1));t.replace(p)
 print(p.name,z['interface_type'],[(x['wall_s'].get('real'),x['protocol'],x['provider'],x['cache'])for x in z['rows']])
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:]==['--sample']:
  try:sample()
  except Exception as e:print('query stopped',type(e).__name__);sys.exit(1)
 else:print(__doc__)
