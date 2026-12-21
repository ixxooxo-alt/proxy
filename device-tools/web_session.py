"""Loon Mac 的 R04、L21、L22、J15、J16 取样。无参数只显示用法。仅在用户准许本地测试副本和对应组改选后运行。
先运行 python3 -B web_session.py --apply candidate，需要查询、连接与策略、网络测试、请求记录。程序不操作浏览器。
在另一终端运行 python3 -B web_session.py --mark 阶段；核对 ready 行后使用无痕页，刷新后用 --mark check 取数。
sg、jp 依次设置 Claude 新加坡家宽、日本家宽。apple 设置 Apple AI 美国和 Bilibili 港澳台台湾，120 秒内自动归位。
normal 将上述各项恢复。dns_on、dns_old、dns_test、quic 只分隔各轮。finish 恢复原配置并结束。最多运行 20 分钟。
不清缓存，不记录地址、密钥、完整网址、用户请求或原始日志。域名重合时背景流量也可能计入。
"""
import time,os,sys,signal,datetime,json
import diagnose as d
import timeline as t
import loon_snapshot as sn
import browser_window as b
DIR=b.ROOT
CHOICES={'国外默认':['香港'],'OpenAI':['台湾·无港'],'Claude':['新加坡家宽','日本家宽'],'Apple AI':['国内直连','美国'],'Bilibili 港澳台':['国内直连','台湾']}
APPLE=['guzzoni.apple.com','smoot.apple.com','mask.icloud.com','api.bilibili.com']
HOSTS=['claude.ai','chatgpt.com','www.dnsleaktest.com','cloudflare-quic.com','www.cloudflare.com','cloudflare-dns.com','stun.l.google.com']+APPLE
PHASE=['sg','jp','apple','normal','check','dns_on','dns_old','dns_test','quic','finish','halt']
def current(k):
 v=d.cli('policy','get',k)
 if not v.get('members'):raise ValueError('unavailable policy')
 if any(c.upper().strip()=='DIRECT' for c in v['members']):sn.stop()
 result=v.get('selected')or v['members'][0]
 if result not in CHOICES[k]:raise ValueError('unexpected selected policy')
 return result
def run(target,report):
 started=time.monotonic();begin=int(time.time()*1000)
 dst=sn.OUT/('web-session-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['web_session']=dst.name
 z={'start':t.now(),'phase':[],'observations':[],'actions':[]}
 b.WEB=list(dict.fromkeys(b.WEB+HOSTS))
 applied=set();explain={};apple_until=0
 def persist():
  tmp=dst.with_suffix('.part');tmp.write_text(json.dumps(z,ensure_ascii=False,indent=1));tmp.replace(dst)
 def halt():
  report['STOP']=True;z['STOP']=True;persist();sn.stop()
 def guard():
  if not target.startswith('check-')or d.active()!=target or (sn.OUT/'STOP').exists():raise RuntimeError('ownership check')
 def setpolicy(k,name):
  if k not in ('Claude','Apple AI','Bilibili 港澳台')or name not in CHOICES[k]:raise ValueError('guard')
  if d.active()!=target:raise RuntimeError('external switch')
  if current(k)==name:return
  applied.add(k)
  r=d.cli('policy','select',k,name)
  ok=d.err(r)=='none'and current(k)==name
  z['actions'].append([t.now(),k,name,ok]);persist()
  if not ok:raise RuntimeError('select')
 def undo():
  for k in list(applied):
   setpolicy(k,z['original'][k]);applied.discard(k)
 def capture(stage):
  guard();p={'at':t.now(),'tag':stage,'records':[],'query_errors':[]}
  z['observations'].append(p)
  for host in HOSTS:
   rows,err=b.requests(host,begin)
   if err!='none':p['query_errors'].append([host,err])
   for row in rows:
    no=row['id']
    if no not in explain:explain[no]=b.explain(no)
    row['explain']=explain[no]
    p['records'].append(row)
    if row['direct'] or 'DIRECT' in str(row['explain']):
     if host not in APPLE:halt()
     if apple_until and host=='smoot.apple.com' and row['requestStartTime']>=z.get('apple_ready_epoch',10**15):halt()
  persist()
 def makephase(k):
  nonlocal apple_until
  guard()
  if k=='halt':halt()
  capture('before-'+k)
  if k=='check':return
  if k=='apple':
   apple_until=time.monotonic()+120
   for g in ('Apple AI','Bilibili 港澳台'):setpolicy(g,CHOICES[g][1])
   z['apple_ready_epoch']=int(time.time()*1000)
  elif k in ('normal','finish'):
   undo();apple_until=0
  elif k in ('sg','jp'):setpolicy('Claude',CHOICES['Claude'][int(k=='jp')])
  row={'at':t.now(),'phase':k,'groups':{g:current(g)for g in CHOICES}}
  z['phase'].append(row)
  if k in ('apple','normal','init'):
   row['rules']=[]
   for h in APPLE:
    a=sn.match(h,dict(kind='host',target=h,expected=''));a.pop('comparison',None);row['rules'].append(a)
  persist()
 def notify(k):
  f=DIR/'signal.tmp';f.write_text(k);f.replace(DIR/'web_ready')
  print(t.now(),k,len(explain),flush=True)
 try:
  guard()
  z['original']={g:current(g)for g in CHOICES};persist()
  if any(z['original'][g]!=CHOICES[g][0]for g in CHOICES):raise ValueError('unexpected defaults')
  makephase('init');notify('init');due=time.monotonic()+12
  while time.monotonic()-started<1200:
   if (sn.OUT/'STOP').exists():break
   f=DIR/'web_cmd'
   if f.exists() and not f.is_symlink():
    k=f.read_text()
    if k not in PHASE:raise ValueError('bad mark')
    makephase(k);notify(k);f.unlink()
    if k=='finish':break
    due=time.monotonic()+12
   elif apple_until and time.monotonic()>apple_until:
    makephase('normal');notify('normal')
   elif time.monotonic()>=due:
    capture('timer');due=time.monotonic()+12
   else:time.sleep(.33)
 finally:
  try:
   if d.active()==target:
    undo()
    z['after']={g:current(g)for g in CHOICES}
  finally:
   z['end']=t.now();persist()
   for p in ('web_ready','web_cmd','signal.tmp'):
    f=DIR/p
    if f.is_file() and not f.is_symlink():f.unlink()
if __name__=='__main__':
 args=sys.argv[1:];os.umask(0o077)
 if args==['--apply','candidate']:
  DIR.mkdir(exist_ok=True,mode=0o700)
  if not b.checkstate() or any(DIR.iterdir())or(sn.OUT/'STOP').exists():raise SystemExit('busy')
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],run)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 elif len(args)==2 and args[0]=='--mark'and args[1]in PHASE and b.checkstate()and(DIR/'web_ready').is_file():
  f=DIR/'web_cmd'
  if f.exists() or f.is_symlink():raise SystemExit('busy')
  q=DIR/'cmd.part'
  with q.open('x')as stream:stream.write(args[1])
  q.replace(f)
  for _ in range(160):
   if not f.exists():break
   time.sleep(.1)
  if f.exists():raise SystemExit('pending')
  print('phase',(DIR/'web_ready').read_text()if(DIR/'web_ready').exists()else 'ended')
 else:print(__doc__)
