"""仅在本地用 Python 3 标准库读取公开测试集，校验版本、顺序与覆盖值。无需设备权限，不改设备。
用法 python3 cases_reader.py tests/cases.yaml。IP 用例仅交给匹配函数，结果以原文件行号定位。
"""
import re,hashlib,ipaddress,sys
from pathlib import Path
def cases(path,client):
 raw=Path(path).read_bytes()
 if hashlib.sha256(raw).hexdigest()!='59d2c9f4a285003b53b61ef1f5b899bd8eb207243e651b826b59ceed4282896d':raise ValueError('文件与 9daa3f9 的核对版本不一致')
 if client not in ('loon','stash'):raise ValueError('client')
 txt=raw.decode()
 span=txt.split('\ncases:\n',1)[1].split('\nupstream_followed:',1)[0]
 offset=txt.index(span)
 entries=list(re.finditer(r'(?m)^  - \{(host|ip):\s*([^,]+),\s*expect:\s*([^},]+)',span))
 if len(entries)!=300:raise ValueError('incomplete')
 for i,m in enumerate(entries):
  line=txt.count('\n',0,offset+m.start())+1
  block=span[m.start():entries[i+1].start() if i<299 else len(span)]
  key=m[2].strip().strip(chr(34)+chr(39))
  if m[1]=='ip':ipaddress.ip_address(key)
  elif not re.fullmatch('[a-zA-Z0-9._-]{1,253}',key):raise ValueError('domain')
  expected=m[3].strip(); spec=re.search(r'per_client:\s*\{([^}]+)\}',block)
  if spec:
   opts=dict((k.strip(),v.strip())for k,v in [q.split(':',1)for q in spec[1].split(',')])
   expected=opts.get(client,expected)
  yield key,dict(n=i+1,line=line,kind=m[1],target=key if m[1]=='host' else 'IP-case-'+str(i+1),expected=expected,synthetic=bool(re.search(r'synthetic:\s*true',block)))
def compare(entry,policy):
 if not policy:return 'unresolved'
 expected=entry['expected']
 if expected==policy:return 'same'
 if expected=='Copilot'and policy=='其他 AI':return 'residential_merge'
 if expected=='国内直连'and policy=='DIRECT':return 'domestic_direct'
 return 'different'
if __name__=='__main__':
 if len(sys.argv)!=2:print(__doc__)
 else:print('verified',len(list(cases(sys.argv[1],'loon'))))
