"""L14/L25，Mac 版 Loon 独立测试副本。默认只显示说明。运行前需明确授权加、删 13 个本地回环测试项及重连。
python3 -B node_cases.py --apply candidate 需要 CLI 查询与校验、配置管理、连接与策略、网络测试和请求记录。
以下两步由操作者完成。提示 ready 后在策略页记录实际成员。执行 --select，看到 selected 后从节点页只删除本批 13 项。
删除后脚本自动检测并用一行命令完成断开和连接。--finish 可中止，退出时由独立副本管理器切回原配置并移除临时文件。
可用 --status 读取当前进度，不接触原始配置或请求正文。数据写 results，不导出地址或订阅。
"""
import sys,os,datetime,time,json,subprocess,signal,socket
from collections import Counter
import diagnose as d
import timeline as tl
import browser_window as b
import loon_snapshot as sn
FAKE=['测试 香港 蜂窝 98','测试 HK Starlink 98','测试 日本 星鏈 98','测试 🇯🇵 东京 98','测试 新加坡 家寬 98','测试 韩国 家宽 蜂窝 98','测试 美国 住宅 98','测试 德国 98','测试 深港中转 98','测试 Premium 98 | 解锁美国','测试 台湾 新加坡 98','剩余流量：100GB','套餐到期：2027-01-01']
def inventory():
 result=d.cli('node','list',timeout=125)
 if d.err(result)!='none' or not result.get('items'):raise ValueError('inventory')
 return Counter(n.get('name') for n in result['items'])
def diff(names):
 return [n for n in FAKE if names[n]]
def loop_only():
 with socket.socket(socket.AF_INET,socket.SOCK_STREAM)as p:
  p.settimeout(.25)
  if p.connect_ex(('127.0.0.1',2))==0:raise ValueError('loopback in use')
def stage(s):
 f=b.ROOT/'ready'
 tmp=f.with_suffix('.tmp');tmp.write_text('nodes-'+s);tmp.replace(f)
 print(d.stamp(),s,flush=True)
def get_stage():
 if b.checkstate()and(b.ROOT/'ready').is_file():return (b.ROOT/'ready').read_text()
 return ''
def reconnect(target):
 if d.active()!=target or not target.startswith('check-'):raise ValueError('changed')
 script='"$1" vpn stop; /bin/sleep 5; "$1" vpn start; /bin/sleep 10; "$1" policy get "$2"'
 # 重连命令作为单个本机进程运行，聊天断线时也会执行后半段。
 q=subprocess.run(['/bin/sh','-c',script,'loon-audit',d.BIN,tl.MAN],capture_output=True,timeout=160)
 result={'last_status':q.returncode,'at':d.stamp()}
 items=[]
 try:
  raw=q.stdout.decode().strip()
  while raw:
   v,n=json.JSONDecoder().raw_decode(raw)
   if isinstance(v,dict):
    items.append({k:d.verified(v[k]) for k in ('vpnStatus','status','selected','state')if k in v})
   raw=raw[n:].strip()
 except (ValueError,UnicodeError):pass
 result['steps']=items
 if d.active()!=target:raise ValueError('profile change')
 if d.cli('status').get('vpnStatus')!='connected':
  d.cli('vpn','start',timeout=80);time.sleep(9);result['needed_retry']=True
 result['connected']=d.cli('status').get('vpnStatus')=='connected'
 return result
def run(target,report):
 start=time.monotonic();dest=sn.OUT/('node-cases-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 report['node_cases']=dest.name
 data={'at':d.stamp(),'artificial':FAKE,'added':[],'local_only':True,'phases':[]}
 def save():
  p=dest.with_suffix('.tmp');p.write_text(json.dumps(data,ensure_ascii=False,indent=1));p.replace(dest)
 def guard():
  if not target.startswith('check-') or (sn.OUT/'STOP').exists() or d.active()!=target:raise ValueError('guard')
  if (b.ROOT/'finish').exists()or time.monotonic()-start>3300:raise TimeoutError('limit')
 def mark(tag):
  it={'at':d.stamp(),'name':tag,'policies':tl.state(),'fake_left':diff(inventory())}
  data['phases'].append(it);save();return it
 def select(value):
  guard()
  if value not in (FAKE[0],tl.FOUR,tl.ONE)or not inventory()[value]:raise ValueError('node unavailable')
  r=d.cli('policy','select',tl.MAN,value)
  if d.err(r)!='none' or tl.state()[tl.MAN]['selected']!=value:raise ValueError('selection failed')
 guard();loop_only()
 if not d.cli('doctor').get('permissions',{}).get('configuration'):raise ValueError('module')
 if 'candidate'not in report['changes']:raise ValueError('profile')
 orig=inventory();old=tl.state()[tl.MAN]['selected']
 if diff(orig)or len(orig)<170 or old not in (None,tl.ONE)or not orig[tl.FOUR]:raise ValueError('preconditions')
 data['before']=sum(orig.values());mark('initial')
 try:
  for i,name in enumerate(FAKE):
   guard();loop_only()
   before=inventory()
   if before[name]:raise ValueError('duplicate')
   began=time.monotonic()
   try:e=d.cli('node','add',name+' = http,127.0.0.1,2',timeout=165)
   except subprocess.TimeoutExpired:e={'error':'tool_timeout'}
   # 请求超时也可能已生效。只复核清单，绝不重发添加动作。
   if d.active()!=target:raise ValueError('profile switched')
   for _ in range(8):
    now=inventory()
    if now[name]:break
    time.sleep(.5)
   data['added'].append({'case':i+1,'at':d.stamp(),'seconds':round(time.monotonic()-began,3),'error':d.err(e),'visible':now[name]==1});save()
   if now!=before+Counter([name]):raise ValueError('unexpected delta')
   print('checked addition',i+1,round(time.monotonic()-began,1),flush=True)
  guard();mark('added')
  data['expanded_by_cli']=sn.groups(target);save()
  stage('ready')
  while not(b.ROOT/'select').exists():guard();time.sleep(3)
  guard()
  if inventory()!=orig+Counter(FAKE):raise ValueError('unexpected inventory')
  select(FAKE[0]);mark('chosen fake');stage('selected')
  while True:
   guard()
   live=inventory()
   if any(live[k]!=orig[k]for k in orig):raise ValueError('original inventory changed')
   if not diff(live):break
   time.sleep(2)
  mark('just deleted');time.sleep(3);mark('deleted plus 3 s')
  if inventory()!=orig:raise ValueError('restoration mismatch')
  select(tl.FOUR);mark('real selected')
  guard();stage('reconnecting');data['reconnect']=reconnect(target);save()
  if not data['reconnect']['connected']:raise ValueError('connection')
  mark('after reconnect')
  select(old or tl.ONE);mark('restored to effective original')
  data['complete']=True;save()
 finally:
  if d.active()==target:
   data['remaining_before_profile_removal']=diff(inventory())
   data['all_fakes_absent_before_profile_removal']=not data['remaining_before_profile_removal']
   data['inventory_matches_initial']=inventory()==orig
  data['end']=d.stamp();save()
  for k in ('ready','select','finish'):(b.ROOT/k).unlink(missing_ok=True)
if __name__=='__main__':
 args=sys.argv[1:]
 if args==['--status']:
  tag=get_stage();print(d.stamp(),tag if tag.startswith('nodes-')else 'not running')
  if tag in ('nodes-ready','nodes-selected'):print('remaining',len(diff(inventory())))
 elif args==['--apply','candidate']and not(sn.OUT/'STOP').exists():
  os.umask(0o077);b.ROOT.mkdir(mode=0o700,exist_ok=True)
  if not b.checkstate()or any(b.ROOT.iterdir())or not d.cli('doctor').get('permissions',{}).get('configuration'):raise SystemExit('not ready')
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure(['candidate'],run)
  except Exception as e:print('stopped',type(e).__name__);sys.exit(1)
 elif (args==['--select']and get_stage()=='nodes-ready')or(args==['--finish']and get_stage().startswith('nodes-')):
  (b.ROOT/args[0][2:]).touch();print('requested',args[0])
 else:print(__doc__)
