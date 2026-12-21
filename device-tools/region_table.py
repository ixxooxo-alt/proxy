"""在 Mac 本地只读取本轮 regional_recheck.py 的已去敏结果，按请求编号复核是否出现手动与上层分歧。无设备和网络权限。
python3 -B region_table.py regional-recheck-YYYYMMDD-hhmmss.json。仅输出摘要，不改配置或文件。
"""
import sys,re,json,datetime
from pathlib import Path
import diagnose as d
def table(path):
 if not re.fullmatch('regional-recheck-[0-9]{8}-[0-9]{6}.json',path.name):raise ValueError('filename')
 z=json.loads(path.read_text());rows=z['events']
 groups={'日本':'JP','韩国':'KR','美国':'US','新加坡':'SG'}
 def test(e,code,expected):
  v=e.get('trace',{});r=v.get('records',[])
  if v.get('STOP')or v.get('loc')=='CN'or any(x.get('direct') for x in r):raise ValueError('safety flag')
  if len(r)!=1 or v.get('exit')!=0 or v.get('loc')!=code or v.get('http')!='200' or not r[0].get('established'):return ('未确认',False,None)
  leaf=d.verified(r[0]['path'].split('▶')[-1].strip())
  if not leaf or type(r[0]['id'])!=int:raise ValueError('shape')
  return ('#'+str(r[0]['id'])+' '+leaf,leaf==expected,leaf)
 out=['### 普通地区的故障恢复对照','',
 'Mac 独立 DNS 修复副本，父组保持 300 秒。全程使用 Cloudflare 无登录新连接。用本机占位模拟手动子组失效，观察上层接管，再选回原测试节点。先只测单个节点并发新请求；若仍有偏差，再测实际承载流量的地区父组，连续发两个新请求。所有有效结果须符合 HTTP 200、对应地区和 Loon 的独立请求编号。','',
 '| 地区 | 正常选择 | 模拟故障后 | 重新手选并单测 | 重选后的实际请求 | 测父组耗时 | 测父组后 | 再次确认 |',
 '|---|---|---|---|---|---|---|---|']
 con=[];fixed=[];restored=[]
 for g,code in groups.items():
  a={x['stage']:x for x in rows if x['region']==g}
  if not a:continue
  name=d.verified(a['preflight']['node']['name'])
  before,initial,_=test(a.get('healthy',{}),code,name)
  alt,_,other=test(a.get('fallback',{}),code,name)
  after,ok,which=test(a.get('after-manual',{}),code,name)
  post,ok2,last=test(a.get('after-parent',{}),code,name)
  final,ok3,_=test(a.get('confirm',{}),code,name)
  bench=a.get('node-only',{}).get('node',{})
  value=d.verified(bench.get('measurement')) if bench.get('result')=='success' else '未确认'
  change=a.get('after-manual',{}).get('selected',[])
  took=a.get('parent-benchmark',{}).get('duration')
  if initial and which and which!=name and which==other and change==[g,which,name] and bench.get('result')=='success':
   con.append(g)
   if ok2 and ok3 and a['after-parent']['selected']==[g,g+'·手动',name]and a['parent-benchmark']['error']=='none':fixed.append(g)
  if a.get('restored',{}).get('active')=='香港':restored.append(g)
  out.append('| '+' | '.join((g,before,alt,value or '成功但无单项数值',after,str(took)+' 秒' if took else '未取值',post,final))+' |')
 out.extend(['','本次同时满足「目标节点原先可用、重新测速成功、手动选择未变、父组和请求都留在另一节点」的地区为 '+('、'.join(con)or'暂未确认')+'。其中在父组测速后连续两次回到所选节点的地区为 '+('、'.join(fixed)or'暂未确认')+'。','',
 '表中的耗时仅指父组测速命令本身。这种方式能帮助恢复已有的分歧，不能阻止 App 再次标记故障，也未证明自然网络抖动的具体原因。不能用国家代码替代节点名，地区相同仍可能是不同线路。没有在 Mac 制造台湾故障，以免中断这台电脑的 OpenAI 连接。','',
 '已记录切回香港并还原手动选择的组数为 '+str(len(restored))+'。完整过程见 [新连接和测速记录](../../results/'+path.name+')。'])
 return '\n'.join(out)
if __name__=='__main__':
 if len(sys.argv)==2:print(table(Path(sys.argv[1])))
 else:print(__doc__)
