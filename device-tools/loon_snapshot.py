"""Mac Loon 只读快照。只需官方查询与校验，按测试集顺序匹配 300 项，不主动访问网址。
python3 loon_snapshot.py tests/cases.yaml。只对家宽版执行，目标为配置级成员和解析前的匹配结果。
不保存原始返回、链接、凭据、解析地址或文件路径，只输出筛选后的 JSON。
"""
from pathlib import Path
from collections import Counter
import sys,re,json,time,datetime
import diagnose as d
from cases_reader import cases,compare
OUT=Path(__file__).resolve().parent.parent/'results'
def clean(t):
 return d.verified(t)if isinstance(t,str) else None
def stop():
 (OUT/'STOP').touch(exist_ok=True)
 raise RuntimeError('stop')
def getnodes():
 r=d.cli('node','list')
 return [dict(name=clean(a.get('name')),udp=a.get('udp') is True,local=a.get('source')=='local')for a in r.get('items',[])]
def groups(target):
 rows=d.cli('policy','list','--limit','200')
 if rows.get('activeProfile')!=target or len(rows.get('items',[]))!=79:raise ValueError('not the expected profile')
 gs=[]
 for i in rows['items']:
  n=i['name'];o=d.cli('policy','get',n)
  if 'members'not in o:raise ValueError('no policy detail')
  ms=o['members']
  if any(str(x).strip().casefold()=='direct' for x in ms)and n not in ['国内直连','广告拦截']:stop()
  gs.append({'name':clean(n),'type':clean(i.get('type')),'members':[clean(m) for m in ms],'selected':clean(o.get('selected'))})
 if not any(i['name']=='Claude' and len(i['members'])==6 and '国外默认'not in i['members'] for i in gs):raise ValueError('version')
 return gs
def match(key,entry):
 argv=['rule','match',key]
 if entry['kind']=='host':argv+=['--protocol','https','--port','443']
 z=d.cli(*argv)
 rule=clean(z.get('type'));policy=clean(z.get('policy'));status=clean(z.get('status'))
 resource=clean(z.get('source'));index=z.get('index')
 entry.update(status=status,source=resource,rule=rule,index=index if isinstance(index,int)else None,policy=policy,needs_dns=status=='needs_dns',comparison=compare(entry,policy))
 if entry['kind']=='host' and re.fullmatch(r'[a-zA-Z0-9_.*-]{1,215}',z.get('key',''))and not re.search(r'\d+\.\d+\.\d+\.\d+',z.get('key','')):
  entry['rule_key']=z['key']
 if not status:entry['failure_class']=d.err(z)
 return entry
def subscriptions():
 q=d.cli('rule','list','--source','subscription','--limit','200')
 out=[]
 for rec in q.get('items',[]):
  t=rec.get('tag')
  if not clean(t):continue
  meta={'tag':clean(t),'enabled':rec.get('enabled')is True,'kind':clean(rec.get('kind')),'policy':clean(rec.get('policy'))}
  v=d.cli('rule','list','--source','subscription','--name',t,'--limit','1')
  meta['reported_count']=v.get('count')if isinstance(v.get('count'),int)else None
  meta['count_type']='entries' if v.get('items')and 'tag'not in v['items'][0] else 'subscriptions_or_unknown'
  meta['truncated']=v.get('truncated') is True
  out.append(meta)
 return out
def run(base,case_path,label):
 if d.active()!=base:raise ValueError('profile')
 if not re.fullmatch('[a-z0-9-]{1,26}', label):raise ValueError('bad label')
 f=OUT/('loon-snapshot-'+datetime.datetime.now().strftime('%Y%m%d-%H%M%S')+'-'+label+'.json')
 tests=list(cases(case_path,'loon'))
 doc={'date':d.stamp(),'variant':label,'groups':groups(base),'nodes':getnodes(),'subscriptions':subscriptions(),'tests':[]}
 def save():
  tmp=f.with_suffix('.part');tmp.write_text(json.dumps(doc,ensure_ascii=False,indent=1));tmp.replace(f)
 save()
 for key,z in tests:
  if len(doc['tests'])%25==0:
   if d.active()!=base or (OUT/'STOP').exists():raise RuntimeError('changed externally')
   save()
  v=match(key,z)
  if not v.get('status')and v.get('failure_class')=='rule_match_timeout':
   repeat={k:q for k,q in z.items()if k in ('n','line','kind','target','expected','synthetic')}
   v=match(key,repeat)
   v['initial_error']='rule_match_timeout'
  doc['tests'].append(v)
  if v['policy']=='DIRECT' and v['expected']not in ('DIRECT','国内直连')and not v['synthetic']:
   doc['safety_review']=v['n'];save();stop()
 if d.active()!=base:raise ValueError('switched')
 doc['counts']={k:dict(Counter(x[k]or 'unknown'for x in doc['tests']))for k in ['status','comparison']}
 doc['finish']=d.stamp();save()
 print('snapshot',f.name,len(doc['groups']),len(doc['nodes']),doc['counts'],doc['subscriptions'],flush=True)
 return f.name
if __name__=='__main__':
 if len(sys.argv)==2:
  try:run(d.HOME,Path(sys.argv[1]),'imported-original')
  except Exception as e:print('halt',type(e).__name__);sys.exit(1)
 else:print(__doc__)
