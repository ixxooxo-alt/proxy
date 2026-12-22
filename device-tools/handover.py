"""Single-tunnel profile changes. Never operates a second TUN or a subscription."""
import sys,os,json,re,time,subprocess as sp,pathlib,datetime
P=pathlib.Path
W=P(__file__).resolve().parents[1];sys.path.insert(0,str(W/'device-tools'))
from network_guard import call,cli,up,raw,stamp,route,inspectfc
NAMES={'original':'MESL_1.conf','home':'家宽-Mac-1222.conf','simple':'简易-Mac-1222.conf'}
NAMES.update({k+'_control':NAMES[k][:-5]+'-空项对照.conf' for k in ('home','simple')})
def period(step,**safe):
 data=dict(at=stamp(),step=step,**safe)
 with (W/'results/switch.jsonl').open('a') as f:f.write(json.dumps(data,ensure_ascii=False)+'\n');f.flush();os.fsync(f.fileno())
 print(json.dumps(data,ensure_ascii=False),flush=True)
def which(d):return next((k for k,v in NAMES.items() if d.get('activeProfile')==v),'unknown')
def check(traffic=True):
 d=call('doctor',timeout=12)
 b={'active':which(d),'vpn':d.get('vpnStatus')=='connected','ipc':d.get('tunnelIPCReady')==True,'proxy':d.get('systemProxyEnabled')==True,'v4':route(),'v6':route(True),'nodes':call('node','list',timeout=12).get('count',0)}
 if traffic and b['vpn'] and b['ipc'] and b['nodes']>20:
  b['cf']=up()
  b['http_public']=raw('/usr/bin/curl','-q','-sS','--max-time','7','--noproxy','','--proxy','http://127.0.0.1:'+str(d['httpPort']),'-o','/dev/null','-w','%{http_code}','https://chatgpt.com/robots.txt',timeout=9) in ('200','301','302','403')
 return b
def ok(d):
 return d['vpn'] and d['ipc'] and d['proxy'] and d['nodes']>50 and d['v4'].startswith('utun') and d['v6']==d['v4'] and d.get('cf') and d.get('http_public')
def closed():
 return not any(re.search(r'(?i)/Claude\.app/|(^|/)claude$|/claude/versions/',x) for x in raw('ps','-axo','comm=').splitlines())
def command(k):
 try:
  z=sp.run([cli,'profile','switch',NAMES[k]],capture_output=True,timeout=95)
  err=' '.join([z.stdout.decode(errors='replace'),z.stderr.decode(errors='replace')])
  codes=re.findall('mitm_disabled|plugins_disabled|unauthorized|permission_denied|busy|not_found|profile_invalid|configuration_disabled|timeout|profile_not_found|app_not_running|request_timed_out',err,re.I)
  return {'rc':z.returncode,'codes':list(set(codes))}
 except sp.TimeoutExpired:return {'rc':-1,'codes':['timeout']}
def restore():
 d=call('doctor',timeout=18)
 if which(d)!='original':
  rr=command('original');period('restore_cmd',**rr)
 time.sleep(2)
 for j in range(7):
  d=check()
  if d['active']=='original' and not d['vpn'] and not j:
   call('vpn','start',timeout=22)
  if d['active']=='original' and ok(d):period('restored',**d);return True
  time.sleep(3)
 period('restore_incomplete',**d);return False
def backup_ok(row):
 fc=row.get('fc',{})
 if fc.get('button')!='暂停' or fc.get('sys_proxy') is not False or fc.get('tun') is not False:return False
 for key in ['cloudflare','openai_robots']:
  r=row.get('http',{}).get(key,{})
  if r.get('connect')!=200 or r.get('exit')!=0 or r.get('http')!=200:return False
 return True
def switch(k):
 assert k in NAMES
 if k=='original':return restore()
 before=check();fc=inspectfc();period('before',target=k,flclash=fc,**before)
 assert before['active'] in NAMES and ok(before)
 assert fc.get('tun') is False and fc.get('sys_proxy') is False and fc.get('button')=='暂停'
 assert closed()
 from backup_probe import sample
 # Restoration deliberately remains possible even if the active profile rejects bootstrap DNS.
 if not backup_ok(sample('switch_precheck_'+k)):
  period('skip_unreachable_backup',target=k)
  return False
 assert NAMES[k] in call('profile','list').get('profiles',[])
 assert (W/'results/new-profiles.json').exists()
 # Keep credentials in Loon's own storage. Never emit or store the URL or cache key.
 import hashlib
 root=P('/Library/Application Support/com.loon.Loon/config')
 cache=P.home()/'Library/Application Support/com.loon.Loon/remoteProxy'
 target=root/NAMES[k]
 assert not target.is_symlink() and target.is_file()
 lines=[v for v in target.read_bytes().splitlines() if v.startswith(b'Mac1222-')]
 assert len(lines)==1 and b'enabled=true' in lines[0]
 fingerprint=hashlib.md5(lines[0].split(b'=',1)[1].split(b',')[0].strip()).hexdigest()
 hits=[f for f in cache.rglob('*') if f.is_file() and not f.is_symlink() and f.stem==fingerprint]
 assert len(hits)==1
 data=hits[0].read_text(errors='replace')
 names=[l.split('=',1)[0] for l in data.splitlines() if re.search(r'(?i)^.+?=\s*(?:Shadowsocks|VLESS|VMess|trojan|Hysteria|ss|tuic|AnyTLS)',l)]
 assert len(names)>=100 and all(any(z in n for n in names) for z in ('新加坡 12','台湾 08','日本 08','美国 10','韩国 01'))
 period('cache_verified',target=k,count=len(names))
 assert json.loads((W/'results/new-profiles.json').read_text())['matched_ordinary_cache_nodes']>=100
 if before['active']==k:return True
 done=False;start=time.monotonic()
 try:
  reply=command(k);period('switch_reply',target=k,elapsed=round(time.monotonic()-start,2),**reply)
  for j in range(12):
   time.sleep(2 if j<3 else 4);d=check(False);elapsed=round(time.monotonic()-start,2)
   if d['active']==before['active'] and reply['rc'] not in (0,-1) and j>=1:
    after=check()
    if ok(after):
     period('unchanged',**after);done=True;return False
   if d['active']==k and d['ipc'] and d['nodes']>50 and d['vpn']:
    d=check()
    if ok(d):
     g=call('policy','get','Claude')
     expected=[s+('家宽' if k.startswith('home') else '') for s in ['新加坡','台湾','日本','美国','韩国']]
     if g.get('members')==expected and 'selected' not in g:
      # A first visit may return the default members but no persisted selection.
      # Keep the observation, then make the intended region explicit before probes.
      period('initial_unset',target=k,ordered_members=g['members'])
      call('policy','select','Claude',expected[0])
      time.sleep(.6);g=call('policy','get','Claude')
     if g.get('members')==expected and g.get('selected') in expected:
      period('applied',elapsed=round(time.monotonic()-start,2),members=g['members'],selected=g['selected'],**d)
      done=True;return True
     period('groups_not_ready',count=len(g.get('members',[])))
   if j in (0,2,5,11):period('waiting',elapsed=elapsed,**d)
   if elapsed>105:break
  return False
 finally:
  if not done:restore()
if __name__=='__main__':
 os.umask(0o077);sys.exit(0 if switch(sys.argv[1]) else 2)

