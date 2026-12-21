"""离线复算 Loon DNS 问题单中的首批样本，读取脱敏 JSON，无网络或设备权限，不修改输入。
在 Mac 或其他电脑运行 python3 -B device-tools/compare_runs.py --summary，默认只显示说明。
"""
from collections import defaultdict,Counter
from pathlib import Path
import sys,json
ROOT=Path(__file__).resolve().parent.parent/'results'
def read(name):return json.loads((ROOT/name).read_text())
def summary():
 out={}
 for kind in ('base','inherit','providerdns','matched','candidate'):
  names=[];nodes=Counter();pages=Counter();v=[]
  for p in sorted(ROOT.glob('local-test-??????-'+kind+'.json')):
   o=read(p)
   if o['changes']!=[kind] or not o.get('end') or o['start']>'2026-12-19T23:42:59' or len(o['probes'])!=3:continue
   if o.get('STOP') or not all(o.get(t)for t in ['restored','removed','initial_selection_restored']) or o['recording_after']!='stopped':raise ValueError('recovery')
   names.append(p.name)
   if len(o['nodes'])!=4 or o['subscribed']!=174:raise ValueError('samples')
   nodes.update(x[1]for x in o['nodes'])
   for x,expected in zip(o['probes'],('SG','TW','HK')):
    if x.get('stop'):raise ValueError('safety stop')
    ok=x.get('exit')==0 and x.get('code')=='200'and x.get('loc')==expected
    pages['expected' if ok else 'other']+=1
  out[kind]=dict(trials=len(names),nodes=nodes,trace=pages,evidence=names)
 docs=[read(f)for f in ['loon-snapshot-20261219-233610-candidate.json','loon-snapshot-20261219-233816-matched.json','loon-snapshot-20261219-234058-candidate-settled.json','loon-snapshot-20261219-234256-matched-settled.json']]
 if not all(len(x['tests'])==300 and len(x['groups'])==79 and len(x['nodes'])==181 for x in docs):raise ValueError('data')
 a,b,c,d=docs
 def diff(x,y):
  return [u['n']for u,v in zip(x['tests'],y['tests'])if u!=v]
 def groups(x):
  return [(g['name'],g['type'],g['members'])for g in x['groups']]
 out['comparison']=dict(identical_group_definitions=all(groups(t)==groups(a)for t in docs),identical_nodes=all(t['nodes']==a['nodes']for t in docs),initial_diff=diff(a,b),settled_diff=diff(c,d),complete_run_diff=diff(a,d),timeouts={t['variant']:[z['n']for z in t['tests']if z.get('failure_class')=='rule_match_timeout']for t in docs},match_counts={t['variant']:t['counts']for t in docs})
 return out
if __name__=='__main__':
 if sys.argv[1:]==['--summary']:print(json.dumps(summary(),ensure_ascii=False,indent=2))
 else:print(__doc__)
