"""L26 可选保护。Mac 或其他电脑离线生成核对，只用标准库。无需应用权限，从不读取实机配置。
python3 -B make_guard.py 验证公开候选和唯一新增规则。只有 --write 才新建实验文件，不能覆盖现有文件。
这是用户授权的独立实验，不切换设备。可能影响自行访问外部传统 DNS 的应用。不能过滤任意加密 DNS。
"""
from pathlib import Path
import hashlib,sys,json
FIX=Path(__file__).resolve().parent.parent/'fix'
ORIGINAL='cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319'
NAME='loon-jiakuan-9daa3f9-dns-guard-experimental.conf'
RULE=b'DEST-PORT,53,REJECT\n'
def digest(value):return hashlib.sha256(value).hexdigest()
def data(value):
 if digest(value)!=ORIGINAL:raise ValueError('not public candidate')
 if value.count(b'REPLACE-ME.invalid')!=1:raise ValueError('no placeholder')
 mid=b'# ==== 2b '
 if value.count(mid)!=1 or RULE in value or value.index(b'[Rule]')>value.index(mid):raise ValueError('anchor')
 n=value.index(mid)
 if b'DOMAIN,wifi.vivo.com.cn,DIRECT\n'!=value[:n].splitlines(keepends=True)[-1]:raise ValueError('precedence')
 v=value[:n]+RULE+value[n:]
 if v.count(RULE)!=1 or v.replace(RULE,b'')!=value:raise ValueError('delta')
 return v
def run(write=False):
 a=(FIX/'loon-jiakuan-9daa3f9-dns-fix.conf').read_bytes()
 b=data(a);f=FIX/NAME
 if write:
  with f.open('xb')as out:out.write(b)
 if f.is_symlink()or(f.exists()and f.read_bytes()!=b):raise ValueError('mismatch')
 return dict(input=digest(a),output=digest(b),new_line=b[:b.index(RULE)].count(b'\n')+1,one_rule_only=True,existing_file_verified=f.exists(),placeholder=True)
if __name__=='__main__':
 if sys.argv[1:] not in ([],['--write']):print(__doc__);sys.exit(2)
 try:print(json.dumps(run(len(sys.argv)==2),indent=2))
 except Exception as e:print('拒绝写入或验证失败',type(e).__name__);sys.exit(1)
