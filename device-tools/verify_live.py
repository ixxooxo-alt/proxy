"""Mac 真机复测。默认不切换。仅经用户批准使用连接与策略、请求记录、网络测试模块。
python3 -B verify_live.py --apply candidate tests/cases.yaml 用补丁产物，matched 只恢复 DNS 原参数作对照。
独立临时副本、结束恢复日常配置，详见 diagnose.py。截取测试节点名称、时间和测量值。
"""
import re,time,sys,signal,datetime,json
from pathlib import Path
import diagnose as d
import loon_snapshot as sn
def checks(target,report):
 label=report['changes'][0]
 report['snapshot']=sn.run(target,sys.argv[3],label)
 if d.active()!=target:raise ValueError()
 a=[]
 for name,source in [('香港·无可用节点','local'),(d.SAMPLES[3],'订阅1')]:
  start=time.monotonic();z=d.cli('benchmark','node',name,source)
  a.append({'name':name,'result':d.verified(z.get('result')),'seconds':round(time.monotonic()-start,3),'error':d.err(z)})
 report['placeholder']=a
 b=[]
 for nm in [d.SAMPLES[3],d.SAMPLES[2],d.SAMPLES[0]]:
  z=d.cli('benchmark','udp',nm,'订阅1',timeout=26)
  b.append({'name':nm,'udp':d.verified(z.get('result')),'error':d.err(z)})
 report['udp']=b
 report['latency']=[]
 if label=='candidate':
  for loc in ['香港','台湾','日本','新加坡','韩国','美国']:
   name=loc+'·手动'
   x=d.cli('benchmark','group',name,timeout=65)
   rows={}
   for nm,val in x.get('results',{}).items():
    if nm.upper()=='DIRECT':report['STOP']=True;sn.stop()
    if not d.verified(nm):continue
    if not isinstance(val,str) or not re.fullmatch(r'(?i)[0-9ms ,timeouFald.Rs-]{1,50}',val):val='unclassified'
    rows[nm]=val
   report['latency'].append({'group':name,'results':rows})
   print(loc,sum('ms' in v for v in rows.values()),len(rows),flush=True)
 print('additional',a,b,flush=True)
if __name__=='__main__':
 if len(sys.argv)==4 and sys.argv[1]=='--apply'and sys.argv[2] in ['matched','candidate']and not (sn.OUT/'STOP').exists():
  signal.signal(signal.SIGTERM,lambda *_:sys.exit(2))
  try:d.measure([sys.argv[2]],extra=checks)
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
