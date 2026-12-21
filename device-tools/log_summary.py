"""Mac 本地只读 Loon 隧道日志和本次已授权订阅缓存，按测试时段统计 DNS 与 L19 三类固定提示。
默认仅显示说明。python3 -B log_summary.py --summary。无需另开模块，不读取通用上网记录，不保留任何原始行或地址。
"""
from pathlib import Path
from collections import Counter
import re,json,sys,datetime
import subscription_summary as ss
ROOT=Path(__file__).resolve().parent.parent/'results'
PATTERNS=['Can not find policy','Policy match failed. Use global first node:', 'All DNS server response empty']
def run():
 now=datetime.datetime.now();windows=[]
 start=datetime.datetime.fromisoformat('2026-12-19T23:00:00')
 for f in sorted(ROOT.glob('local-test-*.json')):
  d=json.loads(f.read_text())
  if not d.get('load',[False])[0] or len(d.get('probes',[]))!=3:continue
  a=datetime.datetime.fromisoformat(d['start']);b=datetime.datetime.fromisoformat(d['end']) if d.get('end') else now
  windows.append(dict(file=f.name,from_dt=a,loaded=a+datetime.timedelta(seconds=d['load'][1]),end=b))
 raw=ss.cache()
 ali=[s.partition('=')[2].strip().lower() for s in ss.section(raw,'Host')if s.count('=')==1]
 if len(ali)!=5 or not all(re.fullmatch('[a-z0-9._-]+',i) and '.'in i for i in ali):raise ValueError('cache shape')
 logroot=Path('/Library/Application Support/com.loon.Loon/tunnelLog')
 logs=[p for p in logroot.iterdir() if p.is_file() and not p.is_symlink() and p.stat().st_mtime>=start.timestamp() and p.stat().st_size<100000000]
 hits=[];times=[];unknown=0
 date=re.compile(rb'(2026/12/(?:19|20)) (\d\d:\d\d:\d\d)')
 for f in logs:
  with f.open('rb')as fd:
   for ln in fd:
    m=date.search(ln)
    if not m:continue
    tt=datetime.datetime.strptime(m[0].decode(),'%Y/%m/%d %H:%M:%S')
    if tt<start or tt>now:continue
    times.append(tt)
    line=ln.decode('utf-8','replace')
    if PATTERNS[0].casefold()in line.casefold():hits.append((tt,'missing_policy'))
    if PATTERNS[1]in line:hits.append((tt,'first_hk01' if '香港 01'in line else 'first_other'))
    if PATTERNS[2]in line and any(q in line.lower()for q in ali):hits.append((tt,'empty_for_alias'))
 def count(a,b):return dict(Counter(k for t,k in hits if a<=t<b))
 def show(w):
  a=w['from_dt'];b=w['loaded'];e=w['end'];s=datetime.timedelta(seconds=1)
  # 秒精度。丢弃跨界的两个秒，避免混算到核心采样期。
  return dict(file=w['file'],window=[a.isoformat(),e.isoformat()],during=count(a,e+s),interior=count(b+s,e-s),after_return=count(e-s,e+s))
 def phase(n,a,b):
  return dict(name=n,from_time=a.isoformat(),end=b.isoformat(),counts=count(a,b))
 segments=[phase('switch batch',start,datetime.datetime(2026,12,19,23,54,35))]
 for q in sorted(ROOT.glob('timeline-*.json')):
  tl=json.loads(q.read_text());a=datetime.datetime.fromisoformat(tl['start']);b=datetime.datetime.fromisoformat(tl['end'])if tl.get('end')else now
  segments.append(phase(q.name,a,b))
  sample=[i for i in tl['events']if i['action'].startswith('R03b')]
  if sample:segments.append(phase('R03b-observation',datetime.datetime.fromisoformat(sample[0]['at']),datetime.datetime.fromisoformat(sample[-1]['at'])))
  segments.append(phase('last-second-'+q.name,b.replace(microsecond=0),b.replace(microsecond=0)+datetime.timedelta(seconds=1)))
 return dict(checked=now.isoformat(timespec='seconds'),log_files=len(logs),earliest=min(times).isoformat()if times else None,latest=max(times).isoformat()if times else None,precision='second',terms=PATTERNS,segments=segments,windows=[show(w)for w in windows])
if __name__=='__main__':
 if sys.argv[1:]==['--summary']:
  try:print(json.dumps(run(),ensure_ascii=False,indent=1))
  except Exception as e:print('核查失败',type(e).__name__);sys.exit(1)
 else:print(__doc__)
