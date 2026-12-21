"""在 Mac 本机只读已授权的 Loon 家宽版、官方配置和本次订阅缓存。无需网络或新权限。
只导出 DNS 类型和数量、和官方设置是否相同、节点地址类型合计。
python3 subscription_summary.py --counts。默认仅显示说明。无凭据、端点或原文输出。
"""
import ipaddress,hashlib,re,sys,json
from pathlib import Path
import diagnose as d
def section(data,name):
 m=re.search(r'(?ims)^\s*\['+re.escape(name)+r'\]\s*$\n(.*?)(?=^\s*\[|\Z)',data)
 return [s.strip()for s in m[1].splitlines()if s.strip()and not s.lstrip().startswith(('#',';','//'))]if m else []
def cache():
 home=(d.ROOT/d.HOME).read_text()
 key=d.one(home,'订阅1').split('=',1)[1].split(',')[0].strip()
 root=Path.home()/'Library/Application Support/com.loon.Loon/remoteProxy'
 # 与 Loon 现有缓存的本机文件名约定匹配，不导出文件名。
 hit=[p for p in root.rglob('*')if p.is_file() and not p.is_symlink() and p.stem.lower()==hashlib.md5(key.encode()).hexdigest()]
 if len(hit)!=1 or not 0<hit[0].stat().st_size<5000000:raise ValueError('cache unavailable')
 return hit[0].read_text()
def resolvers(raw):
 blocks=section(raw,'DNS')
 vals=[val.strip()for ln in blocks if re.match('(?i)^doh-server\\s*=',ln) for val in ln.partition('=')[2].split(',')if val.strip()]
 if not all(v.startswith('https://') and not re.search(r'[\s,"\r\n]',v)for v in vals):raise ValueError('endpoint format')
 return vals
def read():
 s=cache();dns=section(s,'DNS');hosts=section(s,'Host');nodes=section(s,'Proxy')
 val=resolvers(s)
 def get(k):
  return set(e.strip()for e in d.one((d.ROOT/k).read_text(),'doh-server').partition('=')[2].split(','))
 pinned=0;domains=set();ip=0;na=0;names=set();covered=0
 for line in nodes:
  label,eq,v=line.partition('=');fields=v.split(',')
  if not eq or len(fields)<3:na+=1;continue
  names.add(label.strip())
  target=fields[1].strip('[]" ')
  try:ipaddress.ip_address(target);ip+=1
  except ValueError:
   if not re.fullmatch(r'[\w.-]+',target) or '.'not in target:na+=1;continue
   domains.add(target)
   if any(h.split('=',1)[0].strip().casefold()==target.casefold()for h in hosts):covered+=1
  pinned+=int(bool(re.search(r'(?i),\s*server-dns\s*=',line)))
 return dict(cache_matched=True,has_dns=bool(dns),dns_kinds=[k for k in ['dns-server','doh-server','doq-server','doh3-server'] if any(l.split('=',1)[0].strip().lower()==k for l in dns)],doh_count=len(val),same_as_provider_global=bool(val)and set(val)==get(d.PROVIDER),overlap_provider=len(get(d.PROVIDER)&set(val)),overlap_home=len(get(d.HOME)&set(val)),host_overrides=len(hosts),node_rows=len(nodes),node_labels=len(names),all_samples_present=set(d.SAMPLES)<=names,ip_literals=ip,domain_nodes=len(nodes)-ip-na,distinct_domain_count=len(domains),host_exact_matches=covered,unclassified=na,explicit_node_overrides=pinned)
if __name__=='__main__':
 if sys.argv[1:]==['--counts']:
  try:print(json.dumps(read(),ensure_ascii=False,indent=2))
  except Exception as e:print('核验未完成',type(e).__name__);sys.exit(1)
 else:print(__doc__)
