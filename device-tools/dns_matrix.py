"""Controlled DNS comparison. Saves flags and address relationships, no addresses."""
import sys, pathlib, subprocess as sp, time, json, re
W=pathlib.Path(__file__).resolve().parents[1];P=pathlib.Path
sys.path.insert(0,str(W/'device-tools'))
from probes import guard,which,closed,stamp,call,raw,route,append

from ipaddress import ip_address,ip_network
def one_dns(host,rr):
 p=sp.run(['/usr/bin/dig','+time=3','+tries=1','-t',rr,host],capture_output=True,timeout=6)
 s=p.stdout.decode(errors='replace')
 question=re.findall(r'(?m)^;[^\s;]+\s+IN\s+(\S+)',s)
 ans=[]; values=[]
 for l in s.splitlines():
  a=l.split()
  if not l.startswith(';') and len(a)>=5 and a[2]=='IN':
   x={'type':a[3],'ttl':a[1] if a[1].isdigit() else None}
   if a[3] in ['A','AAAA']:
    z=ip_address(a[4]);values.append(z)
    x.update(global_flag=z.is_global,loop=z.is_loopback,private=z.is_private,unspecified=z.is_unspecified,benchmark=z in ip_network('198.18.0.0/15'),rfc6598=z in ip_network('100.64.0.0/10'),ula=z in ip_network('fc00::/7'),local_route=bool(re.search('interface: utun4',raw('route','-n','get',str(z)))))
   ans.append(x)
 return {'tag':rr,'question':question,'rcode':re.findall('status: ([A-Z0-9]+)',s),'answer':ans},values

def same_prefix(a,b,bits):return a.version==b.version and (int(a)>>(a.max_prefixlen-bits))==(int(b)>>(a.max_prefixlen-bits))
def compare(tag,permit_business=True,region="新加坡"):
 mode=which(call('doctor'))
 assert route(True)==route()=='utun4' and closed()
 if mode=='original':
  d=call('doctor');assert d['vpnStatus']=='connected' and d['tunnelIPCReady']
  for k in ['AI','Proxy']:assert '台湾 08 家宽' in call('policy','get',k).get('selected','')
 else:guard(region)
 resolver=re.findall(r'^nameserver ([0-9.]+)',P('/etc/resolv.conf').read_text(),re.M)
 assert resolver and all(ip_address(x) in ip_network('198.18.0.0/15') for x in resolver)
 marker=str(time.time_ns())[-9:]
 names=[('control1','mx-'+marker+'.invalid'),('control2','nx-'+marker+'.invalid')]
 if permit_business:names+=[('Claude','claude.ai'),('API','api.anthropic.com')]
 a={}; start=stamp()
 rows=[]
 for key,host in names:
  digs={};t=[]
  for rr in ('A','AAAA','TYPE65'):
   s,v=one_dns(host,rr);digs[rr]=v;t.append(s)
  a[key]=digs
  eq=bool(digs['A'] and digs['A']==digs['TYPE65'])
  obj={'name':key,'queries':t,'type65_identical_to_A':eq}
  if digs['A'] and digs['AAAA']:
   v4=digs['A'][0];v6=digs['AAAA'][0]
   obj['v6_ula']=v6 in ip_network('fc00::/7')
   obj['low16_shared']=int(v4)%65536==int(v6)%65536
   obj['low32_shared']=int(v4)==int(v6)%4294967296
   obj['in_own_tunnel_v4_range']=v4 in ip_network('198.18.0.0/15')
   obj['shares_control_16']=bool(a['control1']['A'] and same_prefix(v4,a['control1']['A'][0],16))
   obj['shares_control_8']=bool(a['control1']['A'] and same_prefix(v4,a['control1']['A'][0],8))
   obj['shares_control_v6_64']=bool(a['control1']['AAAA'] and same_prefix(v6,a['control1']['AAAA'][0],64))
  rows.append(obj)
 rec={'at':start,'profile':mode,'selection_context':'台湾' if mode=='original' else region,'tag':tag,'system_resolver_on_tunnel':True,'cases':rows}
 if a['control1']['A'] and a['control2']['A']:
  rec['controls_nearby_v4']=abs(int(a['control1']['A'][0])-int(a['control2']['A'][0]))<30
 append('T06-matrix',rec)
 print(mode,tag,[(q['name'],q['type65_identical_to_A'],q.get('v6_ula'),q.get('shares_control_16'),q.get('shares_control_v6_64'),q.get('low16_shared'),q.get('low32_shared')) for q in rows],flush=True)
if __name__=='__main__':
 for j in range(int(sys.argv[2])):compare(sys.argv[1]+'-'+str(j+1),'--control-only' not in sys.argv)

