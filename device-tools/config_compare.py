"""Mac 只读分析。需获准读取本机三份 Loon 配置。未授权时无参数不查。
仅输出许可的非敏感参数、数量和标签，不输出原文、网址、地址、端口、证书或令牌。
不改配置，分析结果写入 results/provider-comparison.md。无需外部库或 Loon CLI。
"""
from pathlib import Path
from collections import Counter
import sys,re
ROOT=Path('/Library/Application Support/com.loon.Loon/config')
DEST=Path(__file__).resolve().parent.parent/'results'/'provider-comparison.md'
def fields(name):
 maps={};section='';n=Counter();nlines={};tags=[];groups=[];rules=[];opts={}
 for pos,s in enumerate((ROOT/name).read_text().splitlines(),1):
  s=s.strip()
  if not s or s.startswith(('#',';','//')):continue
  if re.fullmatch(r'\[[A-Za-z ]+\]',s):section=s[1:-1].lower();continue
  n[section]+=1
  key,_,v=s.partition('=');key=key.strip();v=v.strip()
  if section=='general' and key in ('dns-server','doh-server','ip-mode','interface-mode','proxy-test-url','internet-test-url','test-timeout','hijack-dns','sni-sniffing','disable-stun','udp-fallback-mode','skip-proxy','real-ip','bypass-tun','disconnect-on-policy-change'):
   maps[key]=v;nlines[key]=pos
  if section=='remote proxy':
   for k,x in re.findall(r',\s*([A-Za-z-]+)\s*=\s*(true|false|default|auto)\b',s):
    if k in ('block-quic','udp','fast-open','skip-cert-verify','vmess-aead','enabled','flexible-sni'):opts[k]=x
   m=re.search(r'server-dns\s*=\s*"([^"]+)"',s);opts['server-dns']='与普通 DNS 相同' if m and norm(m[1])==norm(maps.get('dns-server','')) else ('另行指定'if m else '未指定')
   nlines['remote']=pos
  if section=='proxy group' and name=='MESL_2.conf':
   allowed=re.compile(r'^(?:[A-Za-z一-鿿+]{1,24}|(?:max-timeout|interval|tolerance)\s*=\s*\d{1,5})$')
   if allowed.fullmatch(key):groups.append((pos,key,[d.strip() for d in v.split(',') if allowed.fullmatch(d.strip())]))
  if section=='remote rule' and name=='MESL_2.conf':
   bits=dict(re.findall(r'(?:^|,)\s*(tag|enabled|policy)\s*=\s*([a-zA-Z_一-鿿]{1,30})(?=\s*(?:,|$))',s))
   if bits:tags.append((pos,bits.get('tag','—'),bits.get('policy','—'),bits.get('enabled','—')))
  if section=='rule' and name=='MESL_2.conf':
   vs=[z.strip()for z in s.split(',')];k=vs[0]
   if k in ('DOMAIN-SUFFIX','IP-CIDR','IP-CIDR6','GEOIP','FINAL'):
    rules.append((pos,k,next((a for a in vs[1:] if a in ('Proxy','DIRECT','Final','REJECT')),'—'),'no-resolve'in vs))
 return maps,n,nlines,opts,groups,tags,rules
def norm(v):return [u.strip() for u in v.split(',')]
def run():
 profiles=[fields(n)for n in ['MESL_2.conf','MESL_1.conf','loon-jiakuan.conf']]
 out=['# 机场分流版、日常配置与家宽版的脱敏对照','', '仅供审阅，不能导入。统计基于 Mac Loon 保存后的本机文件。订阅、DoH 的专用路径、远程规则地址、证书和设备信息均不导出。表中的行号是各自文件的物理行号。','', '| 参数 | 机场新版 | 日常版 | 家宽版 |','|---|---|---|---|']
 def row(k,values):out.append('| '+' | '.join([k]+list(map(str,values)))+' |')
 for k in ('dns-server','doh-server','ip-mode','interface-mode','test-timeout','proxy-test-url','internet-test-url','hijack-dns','sni-sniffing','disable-stun','udp-fallback-mode','disconnect-on-policy-change','real-ip','bypass-tun','skip-proxy'):
  vals=[];a=profiles[0][0];b=profiles[-1][0]
  for p,n,L,*rest in profiles:
   z=p.get(k,''); v='未指定'
   if z:
    if k=='doh-server':
     airport,standard=set(norm(a[k])),set(norm(b[k]));vv=norm(z)
     v='、'.join('机场专用'if e in airport and e not in standard else '公共' if e in standard else '其他（已省略）' for e in vv)
    elif k=='dns-server':v='与家宽版相同，阿里和腾讯'if norm(z)==norm(b[k])else'其余 DNS'
    elif k in ('proxy-test-url','internet-test-url'):v='与家宽版相同'if z==b[k]else ('与机场新版相同' if z==a[k] else '其他测试目标')
    elif k in ('hijack-dns','real-ip','bypass-tun','skip-proxy'):v=f'{len(norm(z))} 项'
    else:v=z if z in ('true','false','auto','REJECT','v4-only','prefer-v4','dual','v6-only','5')else '其他值'
    v+=f'（L{L[k]}）'
   vals.append(v)
  row(k,vals)
 for k in ('remote proxy','remote filter','proxy group','remote rule','rule'):
  row(k+' 条目数',[p[1][k] for p in profiles])
 row('节点订阅所在行',[p[2].get('remote') for p in profiles])
 for k in ('server-dns','udp','block-quic','fast-open','vmess-aead','skip-cert-verify','enabled','flexible-sni'):
  row('订阅 '+k,[p[3].get(k,'未指定') for p in profiles])
 out.extend(['','家宽版公开文件的第 51 行只显式设置了 udp、fast-open、vmess-aead、enabled、server-dns。本机保存后的订阅行还包含 block-quic、skip-cert-verify 和 flexible-sni，不能把这些新增字段直接归为维护方写入。','', '## 机场新版的策略组顺序','', '列出可公开的组名、类型、成员顺序和部分时间参数，省略图标、测试目标和全部网址。机场版仅作对照。DIRECT 作为备选不代表实测请求使用了直连。','', '| 行号 | 名称 | 类型及成员顺序 |','|---|---|---|'])
 for pos,k,v in profiles[0][4]:row(str(pos),[k,' → '.join(v)])
 out.extend(['','## 机场新版的本地规则','', '域名和网段已省略。','', '| 行号 | 类型 | 动作 | no-resolve |','|---|---|---|---|'])
 for pos,k,v,nr in profiles[0][6]:row(str(pos),[k,v,'有'if nr else '无'])
 out.extend(['','## 机场新版的远程规则标签','', '| 行号 | 规则名 | 策略 | 启用 |','|---|---|---|---|'])
 for pos,k,v,z in profiles[0][5]:row(str(pos),[k,v,z])
 s='\n'.join(out)+'\n'
 if re.search(r'://|@|(?:\d+\.){3}\d+|[A-Za-z0-9_-]{36,}',s):raise ValueError('unapproved output')
 DEST.write_text(s)
 print('groups, local, labels',len(profiles[0][4]),len(profiles[0][6]),len(profiles[0][5]))
if __name__=='__main__':
 if sys.argv[1:]==['--summary']:run()
 else:print('Pass --summary for a consented, local, redacted comparison.')
