"""Mac only. Loon single TUN. No logged-in sessions. Use independent short-lived HTTPS probes."""
import sys,os,re,pathlib,json,time,subprocess as sp
W=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from probes import REG,FIVE,guard,call,stamp,append,mark,tickets,saveprobe,label,which,closed,route,restore,raw
def get(s):return call('policy','get',s).get('selected')
def select(g,s):
 if get(g)!=s:
  call('policy','select',g,s)
  time.sleep(.4)
 if get(g)!=s:raise RuntimeError('selection not acknowledged for '+g)
def url_probe(tid,region,tag,timeout=18,ipv6=False,expect=None):
 mode=guard(region)
 after=mark('claude.ai');start=time.time();when=stamp()
 args=['/usr/bin/curl','-q','--noproxy','*','-sS','--max-time',str(timeout),'-w','\nCODE=%{http_code}\n']
 if ipv6:args+=['-6']
 args+=['https://claude.ai/cdn-cgi/trace']
 p=sp.run(args,capture_output=True,timeout=timeout+5)
 end=time.time()
 loc=re.search(rb'(?m)^loc=([A-Z]{2})\r?$',p.stdout);status=re.search(rb'(?m)^CODE=(\d{3})',p.stdout)
 recs=tickets('claude.ai',after,start,end,wait=3)
 row={'at':when,'profile':mode,'region':region,'tag':tag,'ipv6_only':ipv6,'type':'public_trace','expected':label(expect) if expect else None,'exit':p.returncode,'http':int(status[1]) if status else None,'loc':loc[1].decode() if loc else None,'elapsed_ms':round((end-start)*1000),'requests':recs}
 row['matched']=bool(recs and all(r['path'] and r['explain'] and r['path'][0]=='Claude' and region in r['path'][-1] and (not expect or label(expect)==r['path'][-1]) for r in recs) and row['loc']==REG[region] and row['http']==200)
 return saveprobe(tid,row,region)
def assert_session(mode):
 return which(call('doctor'))==mode
def log_select(tid,g,s,reason):
 select(g,s);append(tid+'-changes',{'at':stamp(),'group':g,'chosen':label(s),'event':reason})
def t03():
 mode=guard(None);entry=get('Claude');members=call('policy','get','Claude')['members'];assert entry in members and closed()
 try:
  for r,m in zip(FIVE,members):
   assert closed() and assert_session(mode)
   log_select('T03','Claude',m,'sample');time.sleep(2)
   q=url_probe('T03',r,'first',timeout=20)
   if not q['matched']:
    time.sleep(2)
    if not url_probe('T03',r,'repeat',timeout=20)['matched']:break
 finally:
  if assert_session(mode):log_select('T03','Claude',entry,'restore')

def node_by_name(needle):
 exact=[d['name'] for d in call('node','list').get('items',[]) if label(d.get('name',''))==needle and d.get('enabled') is True]
 if len(exact)!=1:raise RuntimeError('expected one matching active node')
 return exact[0]
def last_actual(mode,region):
 s=[x['requests'][0]['path'][-1] for x in map(json.loads,(W/'results/T03.jsonl').read_text().splitlines()) if x.get('profile')==mode and x.get('matched') and x['region']==region]
 assert s
 return node_by_name(s[-1])
def t04():
 mode=guard('新加坡');home=mode.startswith('home')
 group='台湾家宽·手动' if home else '台湾'
 cl=get('Claude'); saved=get(group);implicit=not saved
 old=saved or last_actual(mode,'台湾')
 placeholder='台湾·无可用节点'
 assert placeholder in call('policy','get',group).get('members',[])
 assert label(old).startswith('台湾') and '无可用' not in old
 # Keep OpenAI outside the failed selection path.
 oa=call('policy','get','OpenAI')
 default=oa.get('selected') or oa['members'][0]
 assert default not in (group,'台湾家宽') and (home or '台湾' not in default)
 append('T04-changes',{'at':stamp(),'profile':mode,'group':group,'old':label(old),'implicit':implicit,'Claude':cl,'OpenAI':label(default),'event':'entry'})
 try:
  log_select('T04','Claude','台湾家宽' if home else '台湾','set_region');time.sleep(2)
  pre=url_probe('T04','台湾','before_failure',expect=old)
  if not pre['matched']:raise RuntimeError('did not reproduce baseline node')
  log_select('T04',group,placeholder,'single_placeholder')
  zero=time.monotonic()
  for j in range(16 if home else 5):
   if home:time.sleep(max(0,zero+j*20-time.monotonic()))
   assert assert_session(mode) and get(group)==placeholder
   q=url_probe('T04','台湾','failure_%02d'%j,timeout=15 if home else 60)
   if not home and (q['loc'] or q['http']):break
 finally:
  if assert_session(mode):
   try:
    log_select('T04',group,old,'restore_observed' if implicit else 'restore')
   finally:
    log_select('T04','Claude',cl,'restore')
   if get(group)!=old or get('Claude')!=cl:raise RuntimeError('restore not verified')
   append('T04-changes',{'at':stamp(),'profile':mode,'event':'restored_readback','Claude':cl,'member':label(old),'now_explicit':implicit})
 if assert_session(mode):url_probe('T04','新加坡','after_restore')

