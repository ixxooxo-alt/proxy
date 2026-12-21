"""在 Mac 或装有 Git 的电脑离线复核 9daa3f9 生成器补丁及公开产物。只用标准库，不需要任何 Loon 权限。
python3 -B device-tools/verify_patch.py /path/to/public-repository
仅在临时目录展开已固定的七份源码，不修改工作区。不读取实机配置，不联网，不使用用户订阅。
"""
import hashlib,sys,re,json,subprocess,tempfile,os
from pathlib import Path
BASE='9daa3f92017b82c43df4c361eaca6b7ccad94d10'
SOURCE='379870de3a620f97d51767f1275a7af45db8783611ea8894e2057b0b696ae5d3'
FIX='cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319'
CONF='dist/loon/loon-jiakuan.conf'
def digest(data):return hashlib.sha256(data).hexdigest()
def git(root,*args):
 return subprocess.run(['git','-C',str(root),*args],capture_output=True,check=True,timeout=30).stdout
def verify(repo):
 p=Path(__file__).resolve().parent.parent/'fix'
 changes=p/'loon-dns-9daa3f9.patch'
 candidates=git(repo,'ls-tree','--name-only','-r','-z',BASE,'--','docs').decode().split(chr(0))
 docs=[s for s in candidates if s.startswith('docs/12-')and '家宽版真机验收'in s]
 if len(docs)!=1:raise ValueError('guide')
 names=docs+[CONF,'dist/manifest.json','generator/emit_loon.py','generator/home.py','generator/verify.py','tests/test_home.py']
 with tempfile.TemporaryDirectory()as root:
  tmp=Path(root)
  git(tmp,'init','-q')
  for name in names:
   f=tmp/name;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(git(repo,'show',BASE+':'+name))
  a=(tmp/CONF).read_bytes()
  if digest(a)!=SOURCE:raise ValueError('base')
  git(tmp,'apply','--check',str(changes));git(tmp,'apply',str(changes));git(tmp,'apply','-R','--check',str(changes))
  b=(tmp/CONF).read_bytes()
  if digest(b)!=FIX or b!=(p/'loon-jiakuan-9daa3f9-dns-fix.conf').read_bytes():raise ValueError('candidate')
  if FIX not in (tmp/'dist/manifest.json').read_text():raise ValueError('manifest')
  aa=a.splitlines(keepends=True);bb=b.splitlines(keepends=True)
  dif=[i for i,(x,y) in enumerate(zip(aa,bb),1)if x!=y]
  if len(aa)!=len(bb)or dif!=[8,50,51]or not all(aa[i-1].startswith(b'#')and bb[i-1].startswith(b'#')for i in [8,50]):raise ValueError('line count')
  if re.sub(rb', server-dns="[0-9,.]+"(?=\s*$)',b'',aa[50])!=bb[50]or b'REPLACE-ME.invalid' not in bb[50]:raise ValueError('delta')
  git(tmp,'apply','-R',str(changes))
  if not all((tmp/n).read_bytes()==git(repo,'show',BASE+':'+n)for n in names):raise ValueError('reversal')
  return dict(base=BASE,paths=len(names),applied=True,reversible=True,candidate=digest(b),changed=dif,effective=[51],placeholder=True)
if __name__=='__main__':
 if len(sys.argv)!=2:print(__doc__);sys.exit()
 try:print(json.dumps(verify(Path(sys.argv[1]).resolve()),indent=2))
 except Exception as e:print('未通过',type(e).__name__);sys.exit(1)
