"""J09/J10、J12、J13 已脱敏时间线汇总。Mac Python 3 标准库。无设备权限，无网络操作。
只读同级 results 内脚本生成的结果，默认输出 Markdown 到标准输出，不改变设备。时间按新建请求调用算。
"""
from pathlib import Path
from collections import Counter
import json,sys
ROOT=Path(__file__).resolve().parent.parent/'results'
def load(f):return json.loads(f.read_bytes())
def row(*values):
 print('| '+' | '.join(str(v if v is not None else '—').replace('|','｜').replace('\n',' ')for v in values)+' |')
def head(*v):row(*v);row(*(['---']*len(v)))
def lastpath(rec):return '、'.join(dict.fromkeys((r.get('path')or '?').split('▶')[-1].strip() for r in rec))or '—'
def traces():
 print('# 2026.12.19-1 · Mac 独立副本故障转移与启动观测\n')
 print('每个采样启动独立 curl，使用检测页的地区和本次新增的请求编号核对。计时从发出选择指令算，取样时点不能当作内部状态刚好切换的时间。各轮启动前先验证有效节点。状态号为空表示没读到网页地区。\n')
 obs=[]
 head('开始时间','上层组','间隔（秒）','故障有效 / 总样本','首次备用（秒）','回到指定末级（秒）','回到手动路径（秒）','已复原选择')
 for f in sorted(ROOT.glob('failover-*.json'),key=lambda f:f.name[-20:]):
  data=load(f);e=[x for x in data['events']if 'stage'in x];down=[x for x in e if x['stage']=='down']
  if not data.get('ended')and not data.get('halt'):continue
  v=data['case'];man='香港·手动'if v=='hk'else'新加坡家宽·手动'
  returned=next((x['time']for x in e if x['stage']=='up'and any(man in (r.get('path')or'')for r in x['trace']['records'])and x['trace'].get('http')=='200'),None)
  n=sum(x['trace'].get('http')=='200' and x['trace'].get('loc')==v.upper()for x in down)
  row(data['at'],'香港'if v=='hk'else'新加坡家宽',data['interval_seconds'],str(n)+' / '+str(len(down)),data.get('first_alternative'),data.get('first_recovery'),returned,'是'if data.get('restored_effective')else'待核')
  obs.append((f,e))
 print('\n新加坡只有新加坡 12 家宽一条真实成员，备用路径可直接使用同一末级。首轮看到同一个末级即结束，未继续测到选回手动组。后续轮次继续观察路径。空值不能推定故障或恢复。\n')
 for f in sorted(ROOT.glob('boot-*.json')):
  u=load(f)
  if 'end'in u:obs.append((f,u['events']))
 for f,e in obs:
  print('## '+f.name+'\n')
  head('阶段','秒','本地请求时间','请求号','curl 退出码','HTTP','地区','链路','直连')
  for x in e:
   v=x['trace'];r=v.get('records',[])
   label={'control':'前测','down':'指定占位','up':'改回真节点','new':'启动后'}[x['stage']]
   row(label,x.get('time',x.get('seconds')),v['at'][11:],'、'.join(str(i['id'])for i in r)or'—',v['exit'],v.get('http'),v.get('loc'),'、'.join(dict.fromkeys(i.get('path')or '未知'for i in r))or'—',('是'if any(i.get('direct')for i in r)else'否')if r else'未知')
  print()
def sites():
 print('# 2026.12.19-1 · Mac 首页、业务及局域网\n')
 print('每个域名只访问根路径，不登录，不自动跳转。只以对应请求匹配的组和末级为依据。网页错误和分流错误分开。等待首字节为本机 curl 计时，单位为秒，不等于浏览器完整渲染。\n')
 for f in sorted(ROOT.glob('sites-*.json')):
  z=load(f)
  if not z.get('end')and not z.get('STOP'):continue
  print('## '+f.name+'\n')
  head('站点','要求','编号','规则类型','实际路径','组匹配','网页状态','首字节')
  for a in z['sites']:
   r=a['records']
   row(a['host'],a['expected'],'、'.join(str(t['id'])for t in r)or'—','、'.join(dict.fromkeys(', '.join(t['rule'])for t in r))or'—','、'.join(dict.fromkeys(t['policy']or'未知'for t in r))or'—',{True:'相符',False:'需复核',None:'未取得'}[a['in_scope_match']],a.get('http'),a.get('time_first_byte'))
  print()
if __name__=='__main__':
 if sys.argv[1:]==['--sites']:sites()
 elif not sys.argv[1:]:traces()
 else:print(__doc__)
