"""Mac Loon L11、R03、R05 实机时间线。默认只读显示用法。--apply candidate 只在独立测试副本中操作。
需要用户同意短时切换策略，CLI 查询与校验、连接与策略、网络测试和请求记录。保留匿名请求编号和节点名，不记录地址。
用法 python3 -B timeline.py --apply candidate。用独立 curl 进程保证新连接。最迟每阶段六分钟主动结束，退出自动还原。
"""
import json,sys,signal,os,re,subprocess,time,datetime
from pathlib import Path
import diagnose as d
import loon_snapshot as sn
ONE='🇭🇰 香港 01';FOUR='🇭🇰 香港 04';DOWN='香港·无可用节点'
MAN='香港·手动';ALT='香港·故障转移';REG='香港';DEFAULT='国外默认'
NAMES=[MAN,ALT,REG,DEFAULT]
WEB='www.cloudflare.com'
def now():return datetime.datetime.now().isoformat(timespec='milliseconds')
def state():
 out={}
 for n in NAMES:
  v=d.cli('policy','get',n)
  if not v.get('members')or any(t.strip().upper()=='DIRECT'for t in v['members']):sn.stop()
  out[n]={'selected':d.verified(v.get('selected')),'manual':v.get('manual')if type(v.get('manual'))is bool else None}
 return out
def sample(name):
 t=time.monotonic();v=d.cli('benchmark','node',name,'订阅1')
 z=v.get('results',{}).get(name)
 return dict(name=name,ts=now(),elapsed=round(time.monotonic()-t,3),result=d.verified(v.get('result')),measurement=d.verified(z),error=d.err(v))
def trace(host):
 if host not in (WEB,'claude.ai'):raise ValueError('domain')
 def records():return d.cli('request','list','--domain',host,'--since','1m','--limit','80').get('records',[])
 before=max([0]+[v['id'] for v in records()])
 ts=time.time();q=subprocess.run(['/usr/bin/curl','-q','-sS','-m','8','-w','\nhttp=%{http_code}','https://'+host+'/cdn-cgi/trace'],capture_output=True,timeout=11)
 doc={'target':host,'at':datetime.datetime.fromtimestamp(ts).isoformat(timespec='milliseconds'),'exit':q.returncode,'duration':round(time.time()-ts,3),'records':[]}
 for k,val in re.findall(rb'^(loc|colo|http)=([A-Z0-9]{2,4})\s*$',q.stdout,re.M):doc[k.decode()]=val.decode()
 ip=re.search(rb'^ip=([a-f0-9.:]+)\s*$',q.stdout,re.M|re.I)
 if doc.get('loc')=='CN':doc['STOP']=True
 for j in range(3):
  time.sleep(.33)
  r=[x for x in records() if x.get('id',0)>before and x.get('requestStartTime',0)>=int(ts*1000)-250]
  if r:break
 for x in r:
  path=d.verified(x.get('policyPath'));direct='DIRECT'in (str(x.get('policyPath'))+' '+str(x.get('rule'))).upper()
  if direct:doc['STOP']=True
  doc['records'].append(dict(id=x.get('id'),path=path,direct=direct,established=bool(x.get('establishTime')),rule=(re.findall('DOMAIN-SUFFIX|FINAL|DIRECT|REJECT',str(x.get('rule')))+[None])[0]))
 return doc,ip[1] if ip else None
def selected(row,node):
 return any((r.get('path')or'').endswith(node)for r in row.get('trace',{}).get('records',[]))
def run(target,report):
 start=time.monotonic();stamp=datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
 data={'start':now(),'variant':'candidate','events':[]}
 dest=sn.OUT/('timeline-'+stamp+'.json')
 report['timeline']=dest.name
 def save():
  p=dest.with_suffix('.part');p.write_text(json.dumps(data,ensure_ascii=False,indent=1));p.replace(dest)
 def guard():
  if (sn.OUT/'STOP').exists()or d.active()!=target or time.monotonic()-start>1850:raise RuntimeError('guard')
 def wait(until):
  while time.monotonic()<until:
   time.sleep(min(5,max(0,until-time.monotonic())))
   guard()
 def log(msg,**kwargs):
  v={'at':now(),'elapsed':round(time.monotonic()-start,3),'action':msg,**kwargs}
  data['events'].append(v);save()
  print(v['at'][11:],msg,kwargs.get('node',''),[e.get('selected') for e in kwargs.get('groups',{}).values()][:3],[(z['id'],(z.get('path')or'').split('▶')[-1])for z in kwargs.get('trace',{}).get('records',[])][:3],kwargs.get('bench',{}).get('result',''),flush=True)
  return v
 def move(name,item):
  guard()
  if not((name==MAN and item in (DOWN,ONE,FOUR))or(name==DEFAULT and item==REG)):raise ValueError('selection')
  before=state();at=time.monotonic()
  z=d.cli('policy','select',name,item,timeout=20)
  after=state()
  log('select',group=name,node=item,before=before,groups=after,error=d.err(z))
  if d.err(z)!='none' or after[name]['selected']!=item:raise ValueError('selection rejected')
  return at
 def probe(key,zero=None,pair=False):
  guard();snap=state();other={}
  if pair:
   cl,ip1=trace('claude.ai');other['claude']=cl
   if cl.get('STOP'):log('safety',trace=cl,groups=snap);sn.stop()
  elapsed=round(time.monotonic()-zero,3)if zero is not None else None
  v,ip2=trace(WEB)
  if pair:other['same_address']=bool(ip1==ip2)if ip1 and ip2 else None
  row=log(key,groups=snap,trace=v,seconds_since_select=elapsed,**other)
  if v.get('STOP'):sn.stop()
  return row
 def watch(key,zero,going_down):
  for i in range(25):
   wait(zero+15*i)
   if i%2:
    log(key+'-state',groups=state(),seconds_since_select=round(time.monotonic()-zero,3))
   else:
    row=probe(key,zero)
    if row['trace'].get('loc')and row['trace']['records']:
     if going_down and any('香港 ' in (y['path']or'')and DOWN not in (y['path']or'')for y in row['trace']['records']):return
     if not going_down and selected(row,FOUR):return
  log(key+'-window-end',groups=state())
 def bench(key,node=FOUR):
  guard();result=sample(node);log(key,bench=result,groups=state());return result
 def groupbench(key,name):
  guard();t=time.monotonic();x=d.cli('benchmark','group',name,timeout=75);z=x.get('results',{})
  if any(n.upper()=='DIRECT'for n in z):sn.stop()
  log(key,group=name,seconds=round(time.monotonic()-t,3),status=d.err(x),results={n:d.verified(z.get(n))for n in (ONE,FOUR,MAN,DOWN)if n in z},groups=state())
 guard()
 ns=[t['name']for t in d.cli('node','list').get('items',[])if t.get('source')=='订阅1']
 if not {ONE,FOUR}.issubset(ns):raise ValueError('nodes missing')
 first=state()
 if first[MAN]['selected'] not in (None,ONE):raise ValueError('fresh profile')
 log('initial',groups=first)
 try:
  move(DEFAULT,REG);move(MAN,ONE)
  probe('R05-01',pair=True)
  wait(start+60)
  pre=bench('R03a-before-04')
  if pre['result']!='success':
   wait(time.monotonic()+8);pre=bench('R03a-retry-04')
  if pre['result']!='success':raise ValueError('04 unavailable')
  a=move(MAN,FOUR);probe('R03a-first',a);bench('R03a-after-04')
  probe('R05-04',a,True);wait(a+15);probe('R03a-15s',a)
  b=move(MAN,DOWN);watch('R03b-down',b,True)
  bench('R03b-before-04')
  c=move(MAN,FOUR);watch('R03b-up',c,False)
  bench('R03b-after-04')
  b=move(MAN,DOWN);watch('R03c-down',b,True)
  bench('R03c-before-04')
  c=move(MAN,FOUR)
  groupbench('L11-retest-fallback',ALT)
  probe('L11-after-fallback',c)
  groupbench('R03c-retest-region',REG)
  probe('R03c-after-region',c);bench('R03c-after-04')
  wait(time.monotonic()+15);probe('R03c-confirm',c)
  data['complete']=True
 finally:
  if d.active()==target and not(sn.OUT/'STOP').exists():
   try:move(MAN,ONE)
   except Exception:pass
  data['end']=now();save()
if __name__=='__main__':
 if sys.argv[1:]==['--apply','candidate']and not (sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],extra=run)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
