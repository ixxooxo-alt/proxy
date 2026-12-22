"""Mac Loon 1222. Read a safe local JSON update from stdin, save, verify exact archive."""
import sys,datetime,json,hashlib,os,zipfile,pathlib,re
P=pathlib.Path
W=P(__file__).resolve().parents[1];B=W.parent/(W.name+'-进度备份')
R=W/'docs/evidence/Loon-Mac-20261222.md'; J=W/'results/ledger.jsonl'
D=W.parent/'GPT接手提示词-Loon-Mac-20261222.txt'
N=B/'最近进度.md'; M=B/'续测记忆.md';H=B/'接手提示词.txt'
tz=datetime.timezone(datetime.timedelta(hours=8))
def write(p,t):
 q=p.with_suffix(p.suffix+'.writing');q.write_text(t,encoding='utf-8');os.replace(q,p)
def digest(b):return hashlib.sha256(b).hexdigest()
def files():
 for root in ['device-tools','results','docs','fix','screenshots','input']:
  for f in sorted((W/root).rglob('*')):
   if f.is_file() and not f.is_symlink() and not any(a.startswith('.') or a=='__pycache__' for a in f.relative_to(W).parts) and f.suffix in ('.md','.json','.jsonl','.txt','.conf','.py','.swift','.sh','.patch','.diff','.c','.png','.csv'):
    yield f.relative_to(W).as_posix(),f
 for p in (N,M,H,D):yield '交接/'+p.name,p
def verify(z):
 with zipfile.ZipFile(z) as f:
  hashes=json.loads(f.read('SHA256.json'))
  assert f.testzip()==None and len(f.namelist())==len(hashes)+1
  live=dict(files());assert set(live)==set(hashes)
  for a,p in live.items(): assert digest(p.read_bytes())==hashes[a]==digest(f.read(a)),a
  assert H.read_bytes()==D.read_bytes() and z.name in N.read_text().splitlines()[0]
  print(json.dumps(dict(zip=z.name,compared_with_live=True,identical_handoffs=True,files=len(live),sha256=digest(z.read_bytes()))))
def save(e):
 now=datetime.datetime.now(tz); s=now.strftime('%Y-%m-%d %H:%M:%S'); z=B/now.strftime('%Y%m%d-%H%M%S.zip')
 assert not z.exists()
 e['time']=s
 for key in ['event','next','state']:assert e.get(key)
 entries=[json.loads(l) for l in J.read_text().splitlines()] if J.exists() else []
 entries.append(e)
 with J.open('a',encoding='utf-8') as f:f.write(json.dumps(e,ensure_ascii=False)+'\n')
 goals={};tests={};issues=[];ideas=[];env=[];pending='';legacy=''
 for v in entries:
  goals.update(v.get('goals',{})); tests.update(v.get('tests',{}))
  for k,a in [('issues',issues),('ideas',ideas),('env',env)]:a.extend(v.get(k,[]))
  pending=v.get('pending',pending);legacy=v.get('legacy',legacy)
 B.mkdir(exist_ok=True,mode=0o700)
 log='\n'.join('- '+v['time']+'　'+v['event'] for v in entries)
 lines=['# Loon（Mac）真机测试报告（配置 2026.12.22-1，提交 112ad17）','','记录截至 '+s+'（北京时间）。只覆盖本机，表中“未测”或“证据不足”均不能视为通过。','','## 一、结论','']
 if e.get('overview'):lines+=['**'+e['overview']+'**','']
 for i in range(1,8):
  key='A'+str(i); lines.append('- '+key+'　'+goals.get(key,'没测'))
 lines+=['','重要问题见第四节。' if issues else '暂未确认严重问题，验收尚未完成。','','## 二、环境','']+['- '+a for a in env]
 lines+=['','## 三、逐项结果','','| 编号 | 版本 | 结论 | 实测或检查结果 | 证据 |','|---|---|---|---|---|']
 for tid in ['01','09','08','07','06','03','04','05','10','12','16','11','13','15']:
  key='T'+tid
  rows=[(k.split('/')[1],*v) for k,v in tests.items() if k.startswith(key+'/')]
  if not rows:rows=[('按任务书','没测','待执行','—')]
  for row in rows:lines.append('| '+' | '.join(t.replace('|','/').replace('\n',' ') for t in (key,*row))+' |')
 if e.get('supersede_issues') is not None:issues=e['supersede_issues']
 lines+=['','### 历史版本范围','',legacy,'','## 四、问题和补丁','']+(['- '+x for x in issues] or ['尚无确认的配置缺陷或补丁。'])
 lines+=['','## 五、没测的和原因','',pending,'','## 六、推断','']+(['- '+x for x in ideas] or ['暂不推断。'])
 lines+=['','## 七、收尾','',e['state'],'','### 进度记录（北京时间）','',log,'']
 write(R,'\n'.join(lines))
 write(N,'最新断点包 '+z.name+'（须用校验命令核对）\n'+s+' 北京时间\n'+e['event']+'\n现场　'+e['state']+'\n下一步　'+e['next']+'\n\n'+log+'\n')
 write(M,'# Mac Loon 续测记忆\n\n'+log+'\n\n现场　'+e['state']+'\n接下来　'+e['next']+'\n')
 msg=f"""请接手 Mac 版 Loon 2026.12.22-1（112ad17）专项。截止 {s} 北京时间，从 {z.name} 继续。
先完整阅读 {W}/private/任务说明.txt、{N}、{M}、{R}，核实新消息和现场。
最新操作　{e['event']}
当前状态　{e['state']}
下一步　{e['next']}
仅操作 Mac。Loon 与 FlClash 至少有一个提供可用 TUN，不再同时开两张 TUN，换配置和填订阅前先确认 FlClash 内核与本地代理可用，保存原配置并备好本机回退，不切无可用节点的配置，不覆盖原配置。只选 Chrome 机场页面的普通 Loon 订阅，禁止带分流的选项，刷新前告知。链接不读不记，不保存隐私。切换地区前确保 Claude 全部退出。12:32 用户要求 Loon 的 TUN 与系统代理都开启，收尾按此要求。账号由用户操作。T07 不断代理。T10 移至最后，须单独询问，只测 Cloudflare。发现 Claude 实际直连或地区错误立即停止、恢复和报告。按任务书先交 P0。只允许新审计分支。
每 25 分钟内、关键变化及暂停前，进入 {W} 用 python3 -I -B device-tools/save_progress.py 输入 JSON 事件（event、state、next 必填，tests、goals 等按需要补充，见已有 results/ledger.jsonl）。再用 python3 -I -B device-tools/save_progress.py --check 最新压缩包文件名核对 compared_with_live 为 true。两份提示逐字节一致。
"""
 if e.get('bridge'):msg='本机交接断点　'+z.name+'　北京时间 '+s+'\n\n'+e['bridge'].rstrip()+'\n'
 write(H,msg);write(D,msg)
 with zipfile.ZipFile(z,'x',zipfile.ZIP_DEFLATED) as f:
  hashes={}
  for a,p in files():
   b=p.read_bytes();f.writestr(a,b);hashes[a]=digest(b)
  f.writestr('SHA256.json',json.dumps(hashes,ensure_ascii=False,indent=2))
 verify(z)
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:2]==['--check']:verify(B/P(sys.argv[2]).name)
 else:save(json.load(sys.stdin))
