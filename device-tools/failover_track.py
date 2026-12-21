"""Mac Loon J09/J10 故障和恢复时间线。默认只显示说明。
仅 python3 -B failover_track.py --apply hk|sg standard|short 才在独立候选副本切换，需用户授权。
需查询与校验、网络测试、连接与策略、请求记录。使用本机 curl 无登录新进程，按站点取记录。
standard 保持 300 秒。short 只在实验副本给实际经过的一个父组设 60 秒。结束恢复原选择和配置。
不做全组失效试验，不读取响应正文之外的用户信息，不保存地址或凭据。
"""
import os,time,datetime,sys,signal,re,json
from pathlib import Path
import diagnose as d
import timeline as t
import loon_snapshot as sn
import browser_window as b
SG='🇸🇬 新加坡 12 家宽'
CASES={'hk':(t.DEFAULT,t.REG,t.MAN,t.FOUR,t.DOWN,t.WEB),'sg':('Claude','新加坡家宽','新加坡家宽·手动',SG,'新加坡·无可用节点','claude.ai')}
def interval_edge(s,c):
 if c not in ('f60hk','f60sg'):raise ValueError('variant')
 g=CASES[c[3:]][1]
 v=[ln for ln in s.splitlines()if ln.startswith(g+' = fallback,')]
 if len(v)!=1 or v[0].count('interval = 300,')!=1:raise ValueError('unexpected design')
 return v[0],v[0].replace('interval = 300,','interval = 60,')
def probe(target,report,reg):
 route,parent,child,good,bad,host=CASES[reg]
 path=sn.OUT/('failover-'+reg+'-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['failure_track']=path.name
 start=time.monotonic()
 data={'at':d.stamp(),'case':reg,'changes':report['changes'],'events':[],'fresh_curl':True}
 def save():
  tmp=path.with_suffix('.tmp');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1));tmp.replace(path)
 def halt(msg,stop=False):
  data['halt']=msg;save()
  if stop:report['STOP']=True;sn.stop()
  raise RuntimeError('stopped')
 def guard():
  if not target.startswith('check-')or d.active()!=target or (sn.OUT/'STOP').exists()or time.monotonic()-start>1090:raise ValueError('safety')
 def state():
  a={}
  for n in (route,parent,child):
   r=d.cli('policy','get',n)
   if d.err(r)!='none'or 'members'not in r:raise ValueError('group not readable')
   x=r['members']
   if not x or any(str(y).strip().upper()=='DIRECT'for y in x):halt('empty or direct member',True)
   if n==parent and x[0]!=child:halt('different group')
   if n==route and x[0]!=parent:halt('unexpected default')
   a[n]=d.verified(r.get('selected'))
  return a
 def select(g,v):
  if not((g==route and v==parent)or(g==child and v in (bad,good,t.ONE if reg=='hk' else SG))):raise ValueError('ineligible selection')
  if d.active()!=target:raise ValueError('wrong profile')
  ts=time.monotonic()
  r=d.cli('policy','select',g,v)
  sel=d.cli('policy','get',g).get('selected')
  if d.err(r)!='none' or sel!=v:raise ValueError('select')
  data['events'].append(dict(at=t.now(),choose=v,group=g,cost=round(time.monotonic()-ts,3)));save()
  return ts
 def at(offset,base):
  remain=base+offset-time.monotonic()
  while remain>0:
   time.sleep(min(3,remain))
   if(sn.OUT/'STOP').exists():raise RuntimeError()
   remain=base+offset-time.monotonic()
 def trial(stage,base,offset):
  at(offset,base);guard();vals=state()
  elapsed=round(time.monotonic()-base,3)
  out=t.trace(host)[0]
  for r in out['records']:
   if r.get('id'):r['explanation']=b.explain(r['id'])
  z=dict(stage=stage,time=elapsed,due=offset,selectors=vals,trace=out)
  data['events'].append(z);save()
  if out.get('STOP')or any('DIRECT' in str(r.get('explanation'))for r in out['records']):halt('direct or domestic location',True)
  paths=[r['path']for r in out['records']if r.get('path')]
  last=[p.split('▶')[-1].strip()for p in paths]
  print(stage,elapsed,out['exit'],out.get('loc'),[r['id'] for r in out['records']],last,flush=True)
  if any(x!=bad and (('香港'not in x)if reg=='hk'else(x!=SG))for x in last):halt('unexpected region or tier',True)
  if out.get('loc')and out.get('loc')!=reg.upper():halt('unexpected location',True)
  if not out.get('loc')or not last or out['exit']or out.get('http')!='200':return None
  return last[0] if len(set(last))==1 and last[0]!=bad else None
 guard()
 raw=(d.ROOT/target).read_text()
 key='interval = 60,'if len(report['changes'])>1 else 'interval = 300,'
 line=[v for v in raw.splitlines() if v.startswith(parent+' = fallback,')]
 if len(line)!=1 or key not in line[0]:raise ValueError('interval mismatch')
 data['interval_seconds']=60 if key=='interval = 60,'else 300
 del line,raw
 before=state();data['before']=before;save()
 original=before[child]or(t.ONE if reg=='hk'else SG)
 if before[route]not in(None,parent)or original not in (t.ONE,good):raise ValueError('unexpected selection')
 if reg=='sg':
  sub=json.loads((sn.OUT/'L10-gui-baseline.json').read_text())
  hs=next(x for x in sub['groups']if x['name']==child)
  data['SG_phase_b_has_second_real']=len([v for v in hs['members']if v!=bad])>1
  if hs['members']!=[SG,bad]:raise ValueError('inventory changed')
 try:
  select(route,parent)
  ts=select(child,good)
  if trial('control',ts,0)!=good:
   if trial('control',ts,10)!=good:halt('no initial control')
  ts=select(child,bad)
  usable=None
  for off in range(0,121,8):
   name=trial('down',ts,off)
   if name and usable is None:
    usable=data['events'][-1]['time'];data['first_alternative']=usable;save()
  data['completed_down']=True
  ts=select(child,good)
  for off in range(0,601,30):
   if trial('up',ts,off)==good:
    event=data['events'][-1]
    data.setdefault('first_recovery',event['time'])
    if any(child in (r.get('path')or'')and (r.get('path')or'').endswith(good) for r in event['trace']['records']):
     data['first_manual_return']=event['time'];break
    save()
  data['ended']=d.stamp();save()
 finally:
  if d.active()==target:
   select(child,original);select(route,parent)
   data['after']=state();data['restored_effective']=data['after'][child]==original and data['after'][route]==parent
  save()
if __name__=='__main__':
 args=sys.argv[1:]
 if len(args)!=3 or args[0]!='--apply'or args[1]not in CASES or args[2]not in ('standard','short'):
  print(__doc__);sys.exit(0)
 if (sn.OUT/'STOP').exists()or (b.ROOT.exists() and (not b.checkstate()or any(b.ROOT.iterdir()))):raise SystemExit('not ready')
 os.umask(0o077)
 signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
 changes=['candidate']+(['f60'+args[1]] if args[2]=='short'else[])
 try:d.measure(changes,lambda target,report:probe(target,report,args[1]))
 except Exception as e:print('halt',type(e).__name__);sys.exit(1)
