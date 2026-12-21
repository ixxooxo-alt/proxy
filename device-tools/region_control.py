"""Mac Loon 仅在已选中的日用机场配置做同名节点可达性对照。需网络测试与查询模块。
默认不运行。--probe 只按指定 5 个名字测试两遍，不切配置和选择、不读取订阅 URL、不刷新订阅。只输出脱敏时间和结果。
不是同样故障转移结构的对照，不能只凭测速推断登录业务或实际请求一定成功。
"""
from pathlib import Path
import json,time,datetime,os,sys
import diagnose as d
import loon_snapshot as sn
PICKS=['🇯🇵 日本 08 家宽','🇰🇷 韩国 03 家宽','🇺🇸 美国 10 家宽','🇸🇬 新加坡 04','🇭🇰 香港 04']
def run():
 def verify():
  if (sn.OUT/'STOP').exists()or d.active()!=d.OLD or d.cli('status').get('vpnStatus')!='connected':raise ValueError('not ready')
  if not all(d.cli('policy','get',k).get('selected')=='🇨🇳 台湾 08 家宽'for k in ('AI','Proxy')):raise ValueError('changed')
  if d.cli('request','status').get('state')!='stopped':raise ValueError('recording')
 verify()
 rows=d.cli('node','list').get('items',[])
 sources={p:[x.get('source') for x in rows if x.get('name')==p]for p in PICKS}
 if any(len(s)!=1 or d.verified(s[0]) not in ('MESL','订阅1')for s in sources.values()):raise ValueError('source not confirmed')
 f=sn.OUT/('regional-control-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 data=dict(control='original daily',begin=d.stamp(),events=[])
 def save():
  tmp=f.with_suffix('.part');tmp.write_text(json.dumps(data,ensure_ascii=False,indent=1));tmp.replace(f)
 for j in range(2):
  for name in PICKS:
   verify();stamp=d.stamp()
   r=d.cli('benchmark','node',name,sources[name][0])
   v=d.verified(r.get('results',{}).get(name))
   data['events'].append(dict(at=stamp,round=j+1,name=name,result=d.verified(r.get('result')),measure=v,error=d.err(r)))
   save()
   print(name,d.verified(r.get('result')),v,flush=True)
 verify();data.update(end=d.stamp(),unchanged=True);save()
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:]==['--probe']:
  try:run()
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
