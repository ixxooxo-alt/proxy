"""Mac 本轮 L14 证据复核，不访问设备。默认只读已脱敏 JSON，只用标准库，不需要 CLI 或外部控制。
python3 -B check_members.py 核对真实清单和添加样本后的成员顺序、占位位置和每一例。输出限节点名和位置。
"""
from pathlib import Path
import json,sys
from node_cases import FAKE
from loon_snapshot import OUT
def check():
 base={z['name']:z for z in json.loads((OUT/'L10-gui-baseline.json').read_text())['groups']}
 now={z['name']:z for z in json.loads((OUT/'L14-gui-full.json').read_text())['groups']}
 if len(now)!=24 or not all(k in base for k in now):raise ValueError('need 24')
 def standard(r,h=False):
  return [r+'·手动',r+'·故障转移']+([r+'家宽·手动',r+'家宽']if h else [])
 expect=[standard('香港'),standard('香港'),standard('日本',True),standard('日本'),standard('新加坡',True),standard('韩国',True),standard('美国'),standard('其他地区'),['香港·手动'],['美国·手动'],['台湾·手动','新加坡·手动'],[],[]]
 result={'tested_groups':len(now),'read_positions':sum(g['read']for g in now.values()),'errors':[],'cases':[]}
 err=result['errors']
 for n,g in now.items():
  for data in (g,base[n]):
   if not data['read']==data['declared']==len(data['members']):raise ValueError('incomplete')
   if 'DIRECT'in data['members']:raise ValueError('stop direct')
  if [m for m in g['members']if m not in FAKE]!=base[n]['members']:err.append(n+' relative order')
 for i,(v,e)in enumerate(zip(FAKE,expect)):
  found={g['name']:g['members'].index(v)+1 for g in now.values()if v in g['members']}
  actual=[n+' #'+str(j)for n,j in found.items()]
  matched=set(e)==set(found)
  if not matched:err.append(v+' groups')
  for name,pos in found.items():
   a=now[name]['members']
   end=next(j+1 for j,k in enumerate(a) if k.endswith('·无可用节点'))
   if (8<=i<=10)!=(pos>end) or a.count(v)!=1:matched=False;err.append(name+' placeholder order '+v)
  result['cases'].append(dict(sample=v,expected=e,actual=actual,match=matched))
 result['all_match']=not err
 return result
if __name__=='__main__':print(json.dumps(check(),ensure_ascii=False,indent=1))
