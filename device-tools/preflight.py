import subprocess as sp, json,re,datetime,hashlib,os,time,sys,ipaddress as ip, pathlib,collections
P=pathlib.Path
W=P(__file__).resolve().parents[1];cli='/Applications/Loon.app/Contents/MacOS/loon-cli'
def raw(*args,timeout=20):
 p=sp.run(args,capture_output=True,timeout=timeout)
 return p.stdout.decode(errors="replace").strip()
def call(*s):
 try:return json.loads(raw(cli,*s))
 except (ValueError,sp.TimeoutExpired):return {"error":"no_data"}
def fields(v,n=2):
 if n<0:return type(v).__name__
 if isinstance(v,dict):return {k:fields(t,n-1) for k,t in list(v.items())[:30] if not re.search(r'[./:@]',k)}
 if isinstance(v,list):return [len(v),fields(v[0],n-1) if v else None]
 if isinstance(v,(bool,int)) or v is None: return v
 return type(v).__name__

def check():
 data={'at':datetime.datetime.now().astimezone().isoformat(timespec='seconds'),'macOS':raw('sw_vers','-productVersion'),'macOSBuild':raw('sw_vers','-buildVersion')}
 d=call('doctor')
 data['Loon']={k:d.get(k) for k in ['appVersion','appBuild','ipcAuthenticated','mcpEnabled','permissions','profilePermissions','systemProxyEnabled','tunnelIPCReady','vpnStatus']}
 data['original']=d.get('activeProfile')=='MESL_1.conf'
 data['policies']={}
 for name in ['AI','Proxy','Claude','OpenAI','国外默认']:
  p=call('policy','get',name); v=p.get("selected","")
  data['policies'][name]='台湾 08 家宽' if '台湾 08 家宽' in v else ('未读得' if not v else '其他')
 data['FlClash']=raw('defaults','read','/Applications/FlClash.app/Contents/Info.plist','CFBundleShortVersionString')
 data['en0GlobalV6Count']=sum(ip.ip_address(s).is_global for s in re.findall(r'inet6 ([A-Fa-f:0-9]+)',raw('ifconfig','en0')))
 data['routes']={}
 for family,addr in [('IPv4','1.1.1.1'),('IPv6','2606:4700:4700::1111')]:
  a=re.search(r'interface: (utun\d+|en\d+)',raw('route','-n','get',addr))
  data['routes'][family]=a[1] if a else 'unknown'
 for key,sha,count in [('jiakuan','dae7dcada6428eb9a707ee3966a602bdeaf914311a116f5eabad9883d8bdbd39',72),('simple','b4319285a65e227c4c565ee3a65c34e492995e60e9aabf9e84a979c71577927f',51)]:
  f=W/'input'/('loon-'+key+'.conf')
  b=f.read_bytes(); lines=b.decode().splitlines()
  assert hashlib.sha256(b).hexdigest()==sha
  section=''; n=0;rules=[]
  for no,line in enumerate(lines,1):
   l=line.strip()
   if l.startswith('['): section=l
   elif section=='[Proxy Group]' and '=' in l and not l.startswith(('#',';','//')): n+=1
   if l.startswith(('DEST-PORT,53,REJECT','PROCESS-NAME,')):rules.append([no,l])
  c=call('profile','validate',str(f))
  data[key]={'sha256':sha,'bytes':len(b),'valid':c.get('valid'),'rule_lines':rules,'groups':n,'expected':count,'group_line':next(l for l in lines if l.startswith('Claude = select'))}
 target=W/'results'/'preflight.json'
 with target.open('x') as h:json.dump(data,h,indent=2,ensure_ascii=False)
 print('preflight',data['original'],data['routes'],data['en0GlobalV6Count'],data['policies'],[(data[k]['valid'],data[k]['groups']) for k in ['jiakuan','simple']])
if __name__=='__main__':check()
