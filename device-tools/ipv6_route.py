"""L02 附加对照。Mac 本机只读查询全局 IPv6 是否存在、是否有默认和目标路由，不建连。
python3 -B ipv6_route.py --local。输出地址类别和布尔值，不保留接口名、地址或完整路由。无需修改 Loon。
"""
import ipaddress,subprocess,re,sys,os,json,datetime
from pathlib import Path
def local():
 result={'at':datetime.datetime.now().isoformat(timespec='seconds')}
 p=subprocess.run(['/sbin/ifconfig'],capture_output=True,timeout=5,check=True)
 result['has_global_ipv6']=any(ipaddress.IPv6Address(x.decode()).is_global for x in re.findall(rb'inet6 ([a-f0-9:]+)',p.stdout))
 for label,dst in [('cloudflare','2606:4700:4700::1111'),('default','default')]:
  x=subprocess.run(['/sbin/route','-n','get','-inet6',dst],capture_output=True,timeout=5,env=dict(os.environ,LC_ALL='C'))
  m=re.search(rb'interface:\s*(\w+)',x.stdout)
  result[label]='not in table' if b'not in table'in x.stderr.lower()else 'unavailable' if x.returncode or not m else 'tunnel' if m[1].startswith(b'utun')else 'physical' if m[1].startswith(b'en')else 'other'
 return result
if __name__=='__main__':
 if sys.argv[1:]!=['--local']:print(__doc__)
 else:
  try:print(json.dumps(local()))
  except Exception as e:print('local query failed',type(e).__name__);sys.exit(1)
