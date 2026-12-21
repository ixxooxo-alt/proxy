"""Mac Loon 独立测试副本中，短时间内用节点测速包夹全新网页请求。对照 L11、R03b，不改组选择。
需已获准的连接、网络测试和请求记录。与 timeline.py 配套使用。默认只显示说明，--probe 只向测试目标发请求。
"""
import json,sys,time,datetime
import timeline as t
from pathlib import Path
import diagnose as d
import loon_snapshot as sn
def run():
 f=max(sn.OUT.glob('timeline-*.json'),key=lambda p:p.stat().st_mtime_ns)
 v=json.loads(f.read_text());a=d.active()
 if not a or not a.startswith('check-')or v.get('end')or (sn.OUT/'STOP').exists() or d.cli('request','status').get('state')!='recording':raise ValueError()
 if not v['events'][-1]['action'].startswith('R03b-up'):raise ValueError()
 groups=t.state()
 if groups[t.MAN]['selected']!=t.FOUR or groups[t.REG]['selected']!=t.ONE:raise ValueError()
 z={'start':t.now(),'timeline':f.name,'before':groups,'node1':t.sample(t.FOUR)}
 if d.active()!=a:raise ValueError()
 z['trace']=t.trace(t.WEB)[0]
 if z['trace'].get('STOP'):(sn.OUT/'STOP').touch()
 elif d.active()==a:z['node2']=t.sample(t.FOUR);z['after']=t.state()
 z['end']=t.now()
 dest=sn.OUT/('paired-04-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'.json')
 dest.write_text(json.dumps(z,ensure_ascii=False,indent=1))
 print(dest.name,z['node1'],z['trace'],z.get('node2'),z.get('after'))
if __name__=='__main__':
 if sys.argv[1:]==['--probe']:
  try:run()
  except Exception as e:print('window closed',type(e).__name__)
 else:print(__doc__)
