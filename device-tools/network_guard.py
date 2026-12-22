import subprocess as sp, json, re, datetime, hashlib, os, time, sys, ipaddress as ip, pathlib, collections, concurrent.futures
P=pathlib.Path
W=P(__file__).resolve().parents[1]
cli='/Applications/Loon.app/Contents/MacOS/loon-cli'
def stamp():return datetime.datetime.now().astimezone().isoformat(timespec='milliseconds')
def raw(*args,timeout=18):
 try:return sp.run(args,capture_output=True,timeout=timeout).stdout.decode(errors="replace").strip()
 except sp.TimeoutExpired:return ''
def call(*args,timeout=20):
 try:return json.loads(raw(cli,*args,timeout=timeout))
 except (ValueError,TypeError):return {}
def route(v6=False):
 a=re.search(r'interface: (utun\d+|en\d+)',raw('/sbin/route','-n','get','2606:4700:4700::1111' if v6 else '1.1.1.1'))
 return a[1] if a else 'unknown'
def up():
 a=raw('/usr/bin/curl','-q','-sS','--max-time','7','-o','/dev/null','-w','%{http_code}','https://www.cloudflare.com/cdn-cgi/trace',timeout=10)
 return a=='200'
def fcall(name,args):
 try:return json.loads(raw('cua-driver','call',name,json.dumps(dict(args,session='astra-mac1222'),ensure_ascii=False)))
 except (ValueError,TypeError):return {}
def FC():
 w=[i for i in fcall('list_windows',{'app':'FlClash'}).get('windows',[]) if i['is_on_screen'] and i['bounds']['width']>650 and i['title']=='FlClash']
 if len(w)!=1:return {},{}
 t={k:w[0][k] for k in ['pid','window_id']}
 return t,fcall('get_window_state',dict(t,include_screenshot=False,full_output=True))
def inspectfc():
 t,r=FC()
 d={}
 for i in r.get('elements',[]):
  l=i.get('label','') or i.get('title','')
  if i.get('role')=='AXCheckBox':
   for word,k in [('系统代理','sys_proxy'),('虚拟网卡','tun')]:
    if word in l:d[k]=i.get('value')=='1'
  if i.get('role')=='AXButton' and l in ('启动','停止','关闭','断开','暂停','启动服务','停止服务'):d['button']=l
 return d
def pressfc(choices):
 t,r=FC()
 s=[i for i in r.get('elements',[]) if i.get('role')=='AXButton' and (i.get('label') or i.get('title')) in choices and i.get('enabled')]
 assert len(s)==1,'Ambiguous FlClash action'
 x=fcall('run_steps',dict(t,steps=[{'click':{'element_token':s[0]['element_token']}}],observe={'include_screenshot':False}))
 return bool(x.get('ok'))
def view(net=True):
 d=call('doctor',timeout=10)
 n=call('node','list',timeout=8)
 info={'at':stamp(),'original': d.get('activeProfile')=='MESL_1.conf','loon':d.get('vpnStatus') in ('connected','Connected'),'ipc':d.get('tunnelIPCReady',False),'nodes':n.get('count',0),'route4':route(),'route6':route(True),'flclash':inspectfc(),'system_proxy':any('Enable' in line and line.endswith(' 1') for line in raw('scutil','--proxy').splitlines())}
 if net:info['cf']=up()
 return info
def record(tag,data):
 j={'event':tag,**data}
 with (W/'results/network.jsonl').open('a') as f:f.write(json.dumps(j,ensure_ascii=False)+'\n')
 print(json.dumps(j,ensure_ascii=False),flush=True)
def ready(d):return d['loon'] and d['ipc'] and d['nodes']>20 and d.get('cf') and d['route4'].startswith('utun')
RUNNING_LABELS=('暂停','停止','停止服务','断开')
def start():
 # A second TUN changed the default route and all three reachability checks failed.
 # Do not alter the FlClash engine or its preferences on unattended runs.
 raise RuntimeError('同时启用两个 TUN 已导致失联。请核实单隧道与本地备用代理，不自动启动第二张虚拟网卡。')
def stop():
 a=view();record('before_stop_flclash',a)
 assert ready(a) and a['flclash'].get('button') in RUNNING_LABELS
 ok=pressfc(RUNNING_LABELS);print('stop_requested',ok,flush=True)
 time.sleep(2)
 b=view();record('after_stop_flclash',b)
 if not ready(b):
  if not b['loon']:call('vpn','start',timeout=25)
  time.sleep(3);record('verify_loon',view())
if __name__=='__main__':
 op=sys.argv[1] if len(sys.argv)>1 else 'status'
 if op=='start':start()
 elif op=='stop':stop()
 else:print(view())

