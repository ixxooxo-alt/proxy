"""R06 Mac 独立副本未登录请求对照。默认不发请求。手工授权后 python3 -B region_probe.py --apply candidate。
使用官方 CLI「连接与策略」「网络测试」「请求记录」和系统 curl，不读登录态，只访问公开 trace。
参数 --apply candidate 只改独立临时副本内 Claude 的六个可选项，结束后恢复原选项和原配置。
"""
import datetime,sys,signal,json,time
import diagnose as d
import timeline as t
import loon_snapshot as sn
CHOICES=['新加坡家宽','台湾家宽','日本家宽','美国家宽','韩国家宽','其他地区·故障转移']
def run(target,report):
 dest=sn.OUT/('regions-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['regions']=dest.name
 results=dict(transport='curl new process, no cookies, HTTPS',started=d.stamp(),choices=CHOICES,events=[])
 def save():
  tmp=dest.with_suffix('.tmp');tmp.write_text(json.dumps(results,ensure_ascii=False,indent=1));tmp.replace(dest)
 def safe():
  if not target.startswith('check-')or d.active()!=target:raise ValueError('independent local profile required')
 def group():
  g=d.cli('policy','get','Claude')
  if g.get('members')!=CHOICES:
   if 'DIRECT' in g.get('members',[]):sn.stop()
   raise ValueError('group members')
  chosen=g.get('selected')
  return chosen if chosen else CHOICES[0]
 def choose(v):
  safe()
  if v not in CHOICES:raise ValueError('not allowed')
  if group()!=v or not d.cli('policy','get','Claude').get('selected'):
   r=d.cli('policy','select','Claude',v)
   if d.err(r)!='none' or group()!=v:raise ValueError('select')
 def path(n):
  o=d.cli('policy','get',n)
  if 'DIRECT'in o.get('members',[]):sn.stop()
  return d.verified(o.get('selected'))
 safe()
 if (sn.OUT/'STOP').exists():return
 old=group()
 if old not in CHOICES:raise ValueError('no restore')
 results['initial_selector_reported']=bool(d.cli('policy','get','Claude').get('selected'))
 results['original']=old;save()
 try:
  for v in CHOICES:
   choose(v)
   for i in range(2):
    if(sn.OUT/'STOP').exists():return
    safe();g=group();f=path(g)
    item=dict(start=d.stamp(),index=i+1,chosen=g,parent_selection=f,manual_selection=path(f)if f and f.endswith('·手动')else None)
    probe,_=t.trace('claude.ai')
    item['trace']=probe;results['events'].append(item);save()
    print(g,i+1,probe.get('loc'),[(r['id'],r.get('path'))for r in probe.get('records',[])][:2],flush=True)
    if probe.get('STOP'):report['STOP']=True;sn.stop()
    if not probe.get('records') and i:raise ValueError('no evidence')
    if probe.get('loc') and probe.get('records')and i==0:time.sleep(2)
 finally:
  if d.active()==target:
   choose(old);results['restored']=group()==old
  results['end']=d.stamp();save()
if __name__=='__main__':
 if sys.argv[1:]==['--apply','candidate']and not(sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],run)
  except Exception as e:print('stopped',type(e).__name__);sys.exit(1)
 else:print(__doc__)
