"""Loon Mac 版。跨区验证手选节点可用时的上层回切。默认不运行，--apply candidate 仅在临时副本操作。
经用户授权后需官方 CLI 查询、连接与策略、网络测试、请求记录。仅以无痕新进程请求 Cloudflare 的公开 trace。
不改台湾或 OpenAI，不更新订阅。每次只让测试区域的手动子组短时指向本机占位，结束恢复组和日常版。
安全限制会缩短观察期。未在观察期内见到的结果不能视为通过。
"""
import json,datetime,os,signal,sys,time
import diagnose as d
import timeline as t
import loon_snapshot as sn
TESTS=[('日本','JP','08'),('韩国','KR','03'),('美国','US','10'),('新加坡','SG','04')]
def run(target,report):
 started=time.monotonic()
 dest=sn.OUT/('regional-recheck-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['regional_recheck']=dest.name
 data={'start':t.now(),'events':[],'interval':300}
 def log(stage,**fields):
  z=dict(region=reg,stage=stage,at=t.now(),elapsed=round(time.monotonic()-started,3),**fields)
  data['events'].append(z)
  p=dest.with_suffix('.part');p.write_text(json.dumps(data,ensure_ascii=False,indent=1));p.replace(dest)
  v=fields.get('trace',{})
  print(reg,stage,z['elapsed'],v.get('loc'),[(k['id'],k['path'])for k in v.get('records',[])],flush=True)
 def guard():
  if not target.startswith('check-')or d.active()!=target or (sn.OUT/'STOP').exists()or time.monotonic()-started>200:raise RuntimeError('guard')
 def state(g):
  a=d.cli('policy','get',g)
  if not a.get('members') or d.err(a)!='none':raise ValueError('no info')
  if any(u.strip().upper()=='DIRECT'for u in a['members']):report['STOP']=True;sn.stop()
  return a['members'],d.verified(a.get('selected'))
 def choose(g,v):
  guard()
  if not ((g==child and v in (good,bad,orig))or(g==t.DEFAULT and v in (reg,t.REG))):raise ValueError('choice')
  if v not in state(g)[0] and not (g==child and v in m and v in inventory):raise ValueError('not present')
  r=d.cli('policy','select',g,v)
  if d.err(r)!='none' or state(g)[1]!=v:raise ValueError('not selected')
  log('select',group=g,choice=v)
 def probe(label):
  guard()
  a,b,c=map(lambda k:state(k)[1],(t.DEFAULT,reg,child))
  if a!=reg:raise ValueError('selection changed')
  v=t.trace(t.WEB)[0];log(label,selected=[a,b,c],trace=v)
  if v.get('STOP'):report['STOP']=True;sn.stop()
  if v.get('loc')not in (None,code):raise ValueError('unexpected region')
  return bool(v.get('loc')==code and v.get('http')=='200'and len(v['records'])==1 and (v['records'][0]['path']or'').endswith(good))
 if state(t.DEFAULT)[1] not in (None,t.REG)or state(t.DEFAULT)[0][0]!=t.REG:raise ValueError('default')
 inventory={x['name']for x in d.cli('node','list').get('items',[])if x.get('source')=='订阅1'}
 baseline={x['name']:x for x in json.loads((sn.OUT/'L10-gui-baseline.json').read_text())['groups']}
 if len(inventory)!=174:raise ValueError('inventory')
 for reg,code,number in TESTS:
  if time.monotonic()-started>144:break
  guard();child=reg+'·手动';bad=reg+'·无可用节点'
  filters,sel=state(child)
  m=baseline[child]['members'] # CLI 的 members 为筛选名，另核对界面成员及实时订阅源
  if bad not in filters or not set(m).difference({bad}).issubset(inventory)or not all((reg+' ')in n for n in m if n!=bad):raise ValueError('node list differs')
  orig=sel or baseline[child]['selected']
  if state(reg)[0][0]!=child or bad not in m or orig!=m[0]:raise ValueError('layout')
  choices=[x for x in m if reg+' '+number in x]
  if len(choices)!=1 or choices[0]==orig:raise ValueError('sample')
  good=choices[0]
  try:
   a=t.sample(good);log('preflight',node=a)
   if a.get('result')!='success':continue
   choose(child,good);choose(t.DEFAULT,reg)
   if not probe('healthy'):continue
   choose(child,bad);probe('placeholder')
   limit=time.monotonic()+21
   while time.monotonic()<limit:
    guard()
    if state(reg)[1] not in (child,None):break
    time.sleep(1)
   probe('fallback')
   choose(child,good)
   a=t.sample(good);log('node-only',node=a)
   correct=probe('after-manual')
   if not correct and a.get('result')=='success':
    guard();at=time.monotonic();r=d.cli('benchmark','group',reg,timeout=22)
    if any(u.upper()=='DIRECT' for u in r.get('results',{})):report['STOP']=True;sn.stop()
    log('parent-benchmark',error=d.err(r),duration=round(time.monotonic()-at,3))
    probe('after-parent')
   probe('confirm')
  finally:
   if d.active()==target and not (sn.OUT/'STOP').exists():
    choose(t.DEFAULT,t.REG);choose(child,orig);log('restored',active=state(t.DEFAULT)[1],manual=state(child)[1])
 data['end']=t.now();log('end')
if __name__=='__main__':
 if sys.argv[1:]==['--apply','candidate']and not(sn.OUT/'STOP').exists():
  os.umask(0o077);signal.signal(signal.SIGTERM,lambda *_:sys.exit(2));signal.signal(signal.SIGHUP,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],run)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
