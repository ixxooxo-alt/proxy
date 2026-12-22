"""One local derivative of the live original. No export of profile, cache, locations or raw requests.
Adds a test route for one public destination. Pin AI and Proxy to their prior node on the derivative only.
Do not use while Claude is running. Restore the original in finally. Does not operate any other tunnel."""
import pathlib,time,re,sys,os,subprocess as sp,hashlib
P=pathlib.Path;W=P(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from handover import NAMES,check,which,ok,closed,inspectfc,backup_ok,command,restore,call
from regions import node_by_name,get,select,label
from probes import append,stamp,tickets,mark,route
from backup_probe import sample
ROOT=P('/Library/Application Support/com.loon.Loon/config')
NAMES['provider_probe']='原机场-Mac-1222-单目标对照.conf'
def event(action,**data):
 row={'at':stamp(),'event':action,**data}
 append('T16-provider',row);print(row,flush=True)
def source_valid(d):
 assert which(d)=='original' and closed() and d['tunnelIPCReady'] and d['vpnStatus']=='connected' and d['systemProxyEnabled']
 assert d['permissions']['mitm'] is False
 assert label(get('AI') or '')==label(get('Proxy') or '')=='台湾 08 家宽'
 assert node_by_name('美国 13 家宽') and node_by_name('台湾 08 家宽')
 orig=ROOT/NAMES['original']
 assert orig.is_file() and not orig.is_symlink()
 s=orig.read_text()
 assert not s.startswith('#!MANAGED-CONFIG') and not any(x in s for x in ['[Remote Filter]','[Script]','[Plugin]','AstraProbe','Mac-TW08','Mac-US13'])
 sec=s.split('[Remote Proxy]\n')[1].split('\n[')[0]
 rows=[l for l in sec.splitlines() if l and not l.startswith(('#',';','//')) and 'enabled=true' in l]
 assert len(rows)==1
 key=hashlib.md5(rows[0].partition('=')[2].split(',')[0].strip().encode()).hexdigest()
 root=P.home()/'Library/Application Support/com.loon.Loon/remoteProxy'
 fs=[v for v in root.rglob('*') if v.is_file() and not v.is_symlink() and v.stem==key]
 assert len(fs)==1
 nodes=[l.split('=',1)[0].strip() for l in fs[0].read_text(errors='replace').splitlines() if re.search(r'(?i)^.+?=\s*(?:Shadowsocks|VLESS|VMess|trojan|Hysteria|ss|tuic|AnyTLS)',l)]
 assert len(nodes)>=100 and all(sum(label(n)==q for n in nodes)==1 for q in ('台湾 08 家宽','美国 13 家宽'))
 assert all(s.count('['+h+']\n')==1 for h in ['Proxy Group','Rule','Remote Proxy','Remote Rule'])
 return s
def build():
 assert which(call('doctor'))=='original'
 base=source_valid(call('doctor'))
 for group in ['AI','Proxy']:
  assert re.search(r'(?m)^'+group+r'\s*=\s*select,',base)
 custom=base
 for group in ['AI','Proxy']:
  custom=re.sub(r'(?m)^('+group+r'\s*=\s*select,)',r'\1Mac-TW08,',custom,count=1)
 custom=custom.replace('[Proxy Group]\n','[Remote Filter]\nMac-TW08 = NameRegex, FilterKey = "^.*台湾 08 家宽$"\nMac-US13 = NameRegex, FilterKey = "^.*美国 13 家宽$"\n\n[Proxy Group]\nAstraProbe = select,Mac-US13\n')
 custom=custom.replace('[Rule]\n','[Rule]\nDOMAIN,claude.ai,AstraProbe\n')
 assert custom.count('[Remote Proxy]')==1 and custom.split('[Remote Proxy]')[1].split('\n[')[0]==base.split('[Remote Proxy]')[1].split('\n[')[0]
 assert custom.split('[Mitm]')[-1]==base.split('[Mitm]')[-1]
 out=ROOT/NAMES['provider_probe']
 assert not out.exists() and not out.is_symlink()
 with os.fdopen(os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:
  f.write(custom.encode());f.flush();os.fsync(f.fileno())
 valid=call('profile','validate',str(out)).get('valid') is True
 event('provider_derived_prepare',valid=valid,source_unchanged=(ROOT/NAMES['original']).read_text()==base,original_selection_unchanged=True,cached=True,protected_groups=['AI','Proxy'],derived_target='claude.ai',is_original=False)
 assert valid
def trace(which_profile,g,trial):
 d=call('doctor')
 assert which(d)==which_profile and closed() and d['vpnStatus']=='connected' and d['tunnelIPCReady'] and d['systemProxyEnabled'] and route()==route(True)=='utun4'
 assert label(get(g) or '')=='美国 13 家宽'
 assert label(get('Proxy') or '')=='台湾 08 家宽'
 if g=='AstraProbe':assert label(get('AI') or '')=='台湾 08 家宽'
 m=call('rule','match','claude.ai','--port','443','--protocol','https')
 assert m.get('status')=='matched' and m.get('policy')==g
 a=mark('claude.ai');t=time.time()
 b=sp.run(['/usr/bin/curl','-q','--noproxy','*','-sS','--max-time','15','-w','\nCODE=%{http_code}\n','https://claude.ai/cdn-cgi/trace'],capture_output=True,timeout=19)
 end=time.time();ll=re.search(rb'(?m)^loc=([A-Z]{2})\r?$',b.stdout);hh=re.search(rb'(?m)^CODE=(\d{3})',b.stdout)
 ids=tickets('claude.ai',a,t,end)
 loc=ll[1].decode() if ll else None;code=int(hh[1]) if hh else None
 passed=bool(loc=='US' and code==200 and ids and all(r['explain'] and r['path']==[g,'美国 13 家宽'] for r in ids))
 event('provider_trace',profile=which_profile,trial=trial,http=code,exit=b.returncode,loc=loc,requests=ids,elapsed_ms=round((end-t)*1000),matched=passed)
 assert passed
def isolated():
 source=source_valid(call('doctor'))
 assert ok(check()) and backup_ok(sample('provider_probe_preflight'))
 assert NAMES['provider_probe'] in call('profile','list')['profiles']
 assert call('profile','validate',str(ROOT/NAMES['provider_probe'])).get('valid') is True
 try:
  rep=command('provider_probe')
  event('diagnostic_switch',**rep)
  assert rep['rc']==0
  for i in range(12):
   d=check(False)
   if d['active']=='provider_probe' and d['vpn'] and d['ipc'] and d['proxy'] and d['nodes']>=100:break
   time.sleep(2)
  assert d['active']=='provider_probe' and d['vpn'] and d['ipc'] and d['nodes']>=100
  for group in ['Proxy','AI','AstraProbe']:
   new=node_by_name('美国 13 家宽' if group=='AstraProbe' else '台湾 08 家宽')
   assert call('policy','get',group).get('members',[None])[0]==('Mac-US13' if group=='AstraProbe' else 'Mac-TW08')
   select(group,new)
  assert ok(check())
  for i in range(3):trace('provider_probe','AstraProbe',i+1)
 finally:
  restored=restore()
  if restored:
   event('restore_original',content_equal=source==(ROOT/NAMES['original']).read_text(),AI=label(get('AI') or ''),proxy=label(get('Proxy') or ''))
if __name__=='__main__':
 if sys.argv[1:] == ['prepare']:build()
 elif sys.argv[1:] == ['isolated']:isolated()

