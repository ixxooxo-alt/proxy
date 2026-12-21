"""L14 后备清理方式。只在节点页删除失败且获准清理独立实验副本时使用。
默认演练。python3 -B retire_samples.py --apply 删除 node_cases 本轮加入的 13 行。
不操作原件，不调用 profile replace。计时器独立复核清单及重连。仅用标准库和同目录脚本。
"""
import sys,os,stat,re,json,tempfile,hashlib
from pathlib import Path
from collections import Counter
import node_cases as n
def ensure(v):
 if not v:raise RuntimeError('guard')
def work(apply=False):
 d=n.d
 name=d.active()
 ensure(n.get_stage()=='nodes-selected' and re.fullmatch(r'check-[0-9a-f]{10}\.conf',name))
 path=d.ROOT/name
 ensure(not path.is_symlink() and path.is_file())
 stat1=path.stat()
 ensure(stat1.st_uid==os.getuid() and stat1.st_nlink==1 and stat.S_IMODE(stat1.st_mode)==0o600)
 ensure(not(n.sn.OUT/'STOP').exists())
 data=path.read_bytes()
 lines=data.decode('utf8').splitlines(keepends=True)
 drop=[];kept=[];sec=''
 for row in lines:
  if row.strip().startswith('[')and row.strip().endswith(']'):sec=row.strip()
  key,sep,val=row.partition('=')
  if key.strip() in n.FAKE:
   ensure(sec=='[Proxy]' and sep and val.strip().replace(' ','').lower()=='http,127.0.0.1,2')
   drop.append(key.strip())
  else:kept.append(row)
 ensure(Counter(drop)==Counter(n.FAKE))
 text=''.join(kept)
 ensure(all(k not in text for k in n.FAKE) and '2026.12.19-1'in text)
 # Loon 写入本地样本时会重排原订阅的选项。核对地址与关键设置，保留应用已写回的每个字节。
 a,b=[d.one(v,'订阅1').partition('=')[2].strip().split(',') for v in (text,d.make(['candidate']))]
 ensure(a[0].strip()==b[0].strip() and {v.strip()for v in b[1:]}<={v.strip()for v in a[1:]} and not any('server-dns='in v for v in a[1:]))
 live=n.inventory()
 ensure(sum(live.values())==194 and all(live[k]==1 for k in n.FAKE))
 ensure(n.tl.state()[n.tl.MAN]['selected']==n.FAKE[0])
 print('checked',len(drop),'loopback rows, inventory',sum(live.values()),'other rows',len(kept),flush=True)
 if not apply:return
 dest=n.sn.OUT/'L14-cleanup.json'
 ensure(not dest.exists())
 result={'start':d.stamp(),'inventory':sum(live.values()),'method':'only own 13 literal loopback lines in disposable copy','selected':n.FAKE[0],'removed':len(drop)}
 tmp=None
 try:
  with tempfile.NamedTemporaryFile(dir=d.ROOT,prefix='.audit-local-',delete=False)as f:
   tmp=Path(f.name);f.write(text.encode());f.flush();os.fsync(f.fileno())
  ensure(n.get_stage()=='nodes-selected'and d.active()==name and not path.is_symlink()and path.stat()==stat1 and path.read_bytes()==data)
  os.replace(tmp,path);tmp=None
  result['other_bytes_unchanged']=path.read_bytes()==text.encode()
  result['finish']=d.stamp();dest.write_text(json.dumps(result,ensure_ascii=False,indent=1))
  print('only specified rows removed',result['other_bytes_unchanged'])
 finally:
  if tmp is not None:tmp.unlink(missing_ok=True)
if __name__=='__main__':
 os.umask(0o077)
 if sys.argv[1:] not in ([],['--apply']):raise SystemExit(__doc__)
 try:work(len(sys.argv)>1)
 except Exception as e:print('stopped',type(e).__name__);sys.exit(1)
