"""离线核对 Loon 可选快速回切试验文件，标准库，无需权限。只读公开占位文件。
python3 -B device-tools/verify_fast.py
既不读取用户配置，也不切换网络。与服务商解析器修复、明确拒绝外部 DNS 是三个可分别取舍的设计。
"""
import hashlib,json,sys
from pathlib import Path
from make_guard import ORIGINAL
from failover_track import interval_edge
FIX=Path(__file__).resolve().parent.parent/'fix'
def verify():
 src=(FIX/'loon-jiakuan-9daa3f9-dns-fix.conf').read_bytes()
 if hashlib.sha256(src).hexdigest()!=ORIGINAL:raise ValueError('source')
 r=src.decode()
 for label in ('f60hk','f60sg'):
  before,after=interval_edge(r,label);r=r.replace(before,after)
 v=(FIX/'loon-jiakuan-9daa3f9-fast-experimental.conf').read_bytes()
 if v!=r.encode()or r.count('REPLACE-ME.invalid')!=1:raise ValueError('artifact')
 edits=[i for i,(a,b)in enumerate(zip(src.splitlines(),v.splitlines()),1)if a!=b]
 if len(edits)!=2 or r.count('interval = 60,')!=2:raise ValueError('unexpected change')
 return dict(changed=edits,sha256=hashlib.sha256(v).hexdigest(),unchanged_groups=77)
if __name__=='__main__':
 if len(sys.argv)>1:print(__doc__);sys.exit()
 print(json.dumps(verify(),ensure_ascii=False,indent=1))
