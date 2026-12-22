import subprocess as sp, os, sys, re, json, time, datetime, pathlib, ipaddress,hashlib,runpy
P=pathlib.Path;W=P(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from network_guard import raw,call,view,route,up,stamp
def cu(n,k={}):
 a=raw('cua-driver','call',n,json.dumps(dict(k,session="astra1222-mac-pm"),ensure_ascii=False),timeout=20)
 try:return json.loads(a)
 except:return {}
def wins(n):return [w for w in cu('list_windows',{'app':n}).get('windows',[]) if w.get('app_name')==n and w.get('layer')==0]
def target(n):
 ww=[w for w in wins(n) if w.get('title')==n and w['bounds']['width']>600]
 if len(ww)!=1:raise RuntimeError('need window')
 return {k:ww[0][k] for k in ['window_id','pid']}
def ui(t,**kw):
 a=dict(t,include_screenshot=False,full_output=True,timeout_ms=3000,max_elements=1200)
 a.update(kw)
 return cu('get_window_state',a)
def click(t,i,obs=True):
 a=dict(t,steps=[{'click':{'element_token':i['element_token']}}])
 if obs:a['observe']={'include_screenshot':False}
 r=cu('run_steps',a);print('click',r.get('ok'),r.get('executed'));return r.get('ok')
def press(t,phrase,role='AXButton',exact=True):
 s=[i for i in ui(t)['elements'] if i.get('role')==role and any(i.get(k,'')==phrase if exact else phrase in str(i.get(k,'')) for k in ['title','label','description'])];assert len(s)==1,('matches',len(s));return click(t,s[0])
from probes import guard,append,records,mark,stamp
from handover import check,which,inspectfc
BROWSER='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
def start_browser(kind='standard'):
 import tempfile
 assert kind in ('standard','quic_tun')
 assert guard('新加坡')=='home_control'
 assert route()==route(True)=='utun4' and inspectfc().get('tun') is False
 host='cloudflare-quic.com'
 d=P(tempfile.mkdtemp(prefix='T11_'+kind+'_',dir=W/'private'))
 args=[BROWSER,'--user-data-dir='+str(d),'--incognito','--no-first-run','--disable-sync','--disable-default-apps','--no-default-browser-check','--disable-component-update','--disable-background-networking','--disable-features=SigninInterception','--window-size=1000,730']
 if kind=='quic_tun':args+=['--enable-quic','--no-proxy-server','--origin-to-force-quic-on=cloudflare-quic.com:443,www.cloudflare.com:443']
 before=mark(host);t=time.time()
 z=sp.Popen(args+['https://cloudflare-quic.com/'],stdin=sp.DEVNULL,stdout=sp.DEVNULL,stderr=sp.DEVNULL,start_new_session=True,close_fds=True)
 path=W/'private'/('T11-browser-'+kind+'.json')
 with path.open('x') as f:json.dump({'pid':z.pid,'dir':str(d),'start':t,'id':before,'kind':kind},f)
 print('isolated launch',z.pid,kind)
def browser_info(kind='standard'):
 r=json.loads((W/'private'/('T11-browser-'+kind+'.json')).read_text())
 assert P(r['dir']).parent==W/'private' and P(r['dir']).name.startswith('T11_'+kind+'_')
 cmd=raw('ps','-p',str(r['pid']),'-o','command=')
 assert cmd.startswith(BROWSER) and '--user-data-dir='+r['dir'] in cmd
 return r
def chrome_window(kind='standard'):
 r=browser_info(kind);q=cu('list_windows',{'pid':r['pid']})
 a=[w for w in q.get('windows',[]) if w.get('pid')==r['pid'] and w.get('layer')==0 and w['bounds']['width']>520]
 if len(a)!=1:print('window count',len(a));return None
 return {k:a[0][k] for k in ('pid','window_id')}
from probes import label,cleanrule
def protocol(t):
 r=ui(t,max_elements=220,timeout_ms=1150)
 hints=[i.get('label','') for i in r.get('elements',[]) if i['role']=='AXStaticText' and re.fullmatch(r'HTTP/[123](?:\.[01])?',i.get('label',''))]
 if len(hints)==1:return hints[0]
 return 'no_protocol_indicator'
def reload5(kind):
 r=browser_info(kind);t=chrome_window(kind);host='cloudflare-quic.com'
 assert t and t['pid']==r['pid']
 for idx in range(6):
  assert guard('新加坡',require_closed=False)=='home_control'
  if idx:
   s=ui(t,max_elements=75,timeout_ms=1200)
   assert 'QUIC' in s.get('window_title','') or any('Cloudflare' in x.get('label','') for x in s.get('elements',[]))
   b=[i for i in s['elements'] if i['role']=='AXButton' and i.get('label','') in ('重新加载','Reload')]
   assert len(b)==1 and click(t,b[0],obs=False)
   time.sleep(2.5)
  p=protocol(t)
  if p=='no_protocol_indicator':time.sleep(3);p=protocol(t)
  q=records(host,limit=80)
  hits=[]
  for x in q:
   if x['requestStartTime']/1000<r['start']-.25 or x['id']<=r['id'] or x['directAddress'].split(':')[0]!=host:continue
   y=call('rule','explain','--request',str(x['id']))
   hits.append({'id':x['id'],'relative_s':round(x['requestStartTime']/1e3-r['start'],2),'rule':cleanrule(x.get('rule',''),host),'path':[label(n) for n in x.get('policyPath','').split('▶') if n],'confirmed':y.get('id')==x['id'] and y.get('rule')==x.get('rule') and y.get('policyPath')==x.get('policyPath')})
  row={'at':stamp(),'kind':kind,'reload':idx,'indicator':p,'domain':host,'new_3m_ids':[q for q in hits if q['id']>r['id']]}
  append('T11-chrome',row)
  print(kind,idx,p,[(z['id'],z['path'][-1:] if z['path'] else [],z['confirmed']) for z in hits][:10],flush=True)
  if hits:r['id']=max(x['id'] for x in hits)

