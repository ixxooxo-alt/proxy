"""Test IPv6 while the original physical interface stays up and TUN stays connected."""
from pathlib import Path
import re, subprocess as sp, sys, ipaddress, time, json
W=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from probes import append,guard,tickets,mark,stamp,route,raw
def run(host,tag):
 d=guard()
 count=sum(ipaddress.ip_address(s).is_global for s in re.findall(r'inet6 ([A-Fa-f:0-9]+)',raw('ifconfig','en0')))
 tun=route(True)
 out=raw('ifconfig',tun)
 vif=any(not ipaddress.ip_address(s).is_link_local for s in re.findall(r'inet6 ([A-Fa-f:0-9]+)',out))
 assert count and tun==route() and tun.startswith('utun')
 literal=':' in host
 url=('https://['+host+']/cdn-cgi/trace') if literal else 'https://'+host+'/'
 args=['/usr/bin/curl','-q','--noproxy','*','-6','-s','--max-time','10','-w','\nCODE=%{http_code}\n',url]
 a=None if literal else mark(host);s=time.time();when=stamp()
 p=sp.run(args,capture_output=True,timeout=15)
 end=time.time()
 m=re.search(rb'(?m)^loc=([A-Z]{2})\r?$',p.stdout);h=re.search(rb'(?m)^CODE=(\d{3})',p.stdout)
 r={'at':when,'profile':d,'tag':tag,'sample':'CF_literal' if literal else 'Google_v6_only','physical_global_count':count,'v6_route_is_tun':True,'vif_non_link_local_v6':vif,'exit':p.returncode,'http':int(h[1]) if h else None,'loc':m[1].decode() if m else None,'ms':round((end-s)*1000),'record_filter':'IPv6 literal rejected by CLI' if literal else 'domain','requests':[] if literal else tickets(host,a,s,end,wait=1.8)}
 append('T07',r);print(json.dumps(r,ensure_ascii=False),flush=True)
 if r['loc']=='CN':raise SystemExit('Unexpected geography on IPv6 test')
if __name__=='__main__':
 for ip in ['2606:4700:4700::1111','ipv6.google.com']:run(ip,sys.argv[1])

