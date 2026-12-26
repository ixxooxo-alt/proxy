"""离线复核 8 个例子与 384 份合成样本。仅接受此轮 4 种已核验构建和指定测试入口。
用法  python3 -IB replay_loon_fields.py <本地仓库根目录>
读取 tests/backup_run.js、dist/backup/backup-parser.js。无须订阅、本机配置或应用权限。
运行环境同本次测试使用的 Python 3.12.13、PyYAML 6.0.3、Node 24.16.0。
退出码 0 代表所有样例符合期望。退出码 1 代表存在差异。退出码 2 代表输入或执行错误。
"""
from pathlib import Path
import os,sys,hashlib,subprocess,json,random,tempfile
import yaml
PARSERS={'df570a2519f289165d42a7cb32664a83a2c179f696aad6f433fb7053952579f2': 'base before', '555af32c1e0dfec00f2599242a9f5d1d2ac59679f51929dcf35060dcac38c775': 'base after', 'ad60f1002f75aa8710473246af345198009bdbb74327274a0eb98ebdfb826e21': 'combined before', '63ac35b9b9f9deb4e2796acdd72e7a69a3d2c985d3a1d071fe5b6d15d7128523': 'combined after'}
RUNNER='baa4f3e5d49e630ce7b3ae38729c357c51ead6c167309ebd68fb0445a6fca2b5'

def check(ok,why):
    if not ok:raise ValueError(why)
def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def fixtures():
    return {
        'plain':"proxies:\n  - name: 台湾 01\n    type: ss\n    server: fixture.invalid\n    port: 443\n    cipher: aes-128-gcm\n    password: synthetic\n",
        'flow_after':"proxies:\n  - {name: 台湾 01, type: ss, server: fixture.invalid, port: 443, cipher: aes-128-gcm, password: 'sample, name: fake'}\n",
        'quoted_before':"proxies:\n  - {type: ss, password: 'sample, name: fake', name: 台湾 01, server: fixture.invalid, port: 443, cipher: aes-128-gcm}\n",
        'comment_before':"proxies:\n  - type: ss  # name: example\n    name: 台湾 01\n    server: fixture.invalid\n    port: 443\n    cipher: aes-128-gcm\n    password: synthetic\n",
        'nested_before':"proxies:\n  - type: vmess\n    network: ws\n    ws-opts:\n      headers:\n        name: nested\n    name: 台湾 01\n    server: fixture.invalid\n    port: 443\n    uuid: 00000000-0000-0000-0000-000000000000\n    cipher: auto\n",
        'native_plain':'[Proxy]\n台湾 01 = AnyTLS,fixture.invalid,443,"synthetic",tls-name=fixture.invalid\n',
        'native_tag':'[Proxy]\n台湾 01 = AnyTLS,fixture.invalid,443,"synthetic, tag=example",tls-name=fixture.invalid\n',
        'one_line_list':"proxies: [{type: ss, name: 台湾 01, server: fixture.invalid, port: 443, cipher: aes-128-gcm, password: synthetic}]\n"}

def compare(source,transformed):
    if source.startswith('[Proxy]'):
        a,b=[v.splitlines()[1].partition(' = ') for v in (source,transformed)]
        return dict(parseable=bool(b[1]),correct_name=b[0]==a[0]+'·A',other_fields_intact=a[2]==b[2])
    expected=yaml.safe_load(source)
    check(len(expected['proxies'])==1,'fixture')
    name=expected['proxies'][0].pop('name')
    try:
        result=yaml.safe_load(transformed)
        current=result['proxies'][0].pop('name')
    except (yaml.YAMLError,TypeError,KeyError,IndexError,AttributeError):
        return dict(parseable=False,correct_name=None,other_fields_intact=None)
    return dict(parseable=True,correct_name=current==name+'·A',other_fields_intact=expected==result)

def cases():
    rnd=random.Random(261225)
    names=["台湾 01","🇯🇵 日本 02 家宽","美国 '03'","韩国 05 #a","香港 01, ordinary","a: b","x # 12","星链 [x1.5]","日本#123","A {B}","A B·A","测试🧩", "quoted \"x\"","a\\b"]
    fields=["a, name: trap","a # b","password 'a'","x,tag=hold"," \"name\": x","x,[y], {z}","a:b/c","x\\\\y"]
    def record(i):
        items=[('name',names[i%len(names)]),('type','vmess'),('server','fixture.invalid'),('port',443),
            ('uuid','00000000-0000-0000-0000-000000000000'),('network','ws'),('ws-opts',{'headers':{'name':'unchanged','label':fields[i%len(fields)]}}),
            ('detail',fields[(i+5)%len(fields)])]
        rnd.shuffle(items)
        return dict(items)
    for i in range(64):
        contents={'proxies':[record(i*3+j) for j in range(3)],'proxy-groups':[{'name':'test','proxies':['sample']}],'rules':['MATCH,Proxy']}
        for flow in [False, True]:
            for unicode in [False,True]:
                body=yaml.safe_dump(contents,sort_keys=False,allow_unicode=unicode,default_flow_style=flow,width=100000)
                if flow:
                    yield 'inline',body
                    yield 'flow', 'proxies:\n'+''.join('  - '+yaml.safe_dump(k,sort_keys=False,allow_unicode=unicode,default_flow_style=True,width=100000).strip()+'\n' for k in contents['proxies'])
                else:yield 'block',body

def evaluate(text,got,letter='A'):
    before=yaml.safe_load(text)
    for rec in before['proxies']:rec['name']+='·'+letter
    try:after=yaml.safe_load(got)
    except Exception:return 'invalid'
    if after==before:return 'ok'
    if got==text:return 'unchanged'
    try:
        for d in (before,after):
            for node in d['proxies']:node.pop('name')
        if after==before:return 'wrong_name'
    except (TypeError,KeyError,AttributeError):pass
    return 'other_fields'

def main(repo):
    runner=repo/'tests/backup_run.js'
    parser=repo/'dist/backup/backup-parser.js'
    r,p=runner.read_bytes(),parser.read_bytes()
    check(digest(r)==RUNNER,'测试入口校验失败')
    label=PARSERS.get(digest(p))
    check(label,'解析器校验失败。请先在对应副本重新构建')
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        (d/'vm.js').write_bytes(r)
        (d/'parser.js').write_bytes(p)
        def call(texts):
            data=[dict(loon=dict(text=t,type=1,argument=dict(name='A'))) for t in texts]
            proc=subprocess.run(['node','vm.js','parser.js'],cwd=d,env=dict(PATH=os.environ['PATH'],HOME=tmp,TMPDIR=tmp),
                input=json.dumps(data).encode(),capture_output=True,timeout=120)
            check(proc.returncode==0,'Node 执行失败')
            out=json.loads(proc.stdout)
            check(len(out)==len(texts) and all(isinstance(s,str) for s in out),'返回值数量或类型异常')
            return out
        short=fixtures()
        baseline=None
        for _ in range(3):
            got=call(list(short.values()))
            scores={k:compare(short[k],v) for k,v in zip(short,got)}
            check(baseline is None or scores==baseline,'结果不可重复')
            baseline=scores
        rows=list(cases())
        check(len(rows)==384,'样本数异常')
        signals={}
        for start in range(0,len(rows),64):
            batch=rows[start:start+64]
            got=call([s for k,s in batch])
            for (k,src),out in zip(batch,got):
                v=evaluate(src,out)
                hist=signals.setdefault(k,{})
                hist[v]=hist.get(v,0)+1
        total=sum(z.get('ok',0) for z in signals.values())
        content=dict(version=label,parser_sha256=digest(p),eight_samples=baseline,rounds=3,
            fixture_sha256=digest(json.dumps(rows,ensure_ascii=False,separators=(',',':')).encode()),
            fixtures=len(rows),matched=total,by_style=signals)
        print(json.dumps(content,indent=2,ensure_ascii=False))
        return 0 if total==len(rows) and all(all(v.values()) for v in baseline.values()) else 1
if __name__=='__main__':
    os.umask(0o077)
    try:
        check(len(sys.argv)==2,'请提供一个本地仓库根目录')
        sys.exit(main(Path(sys.argv[1])))
    except Exception as error:
        print('复核未完成',type(error).__name__,str(error) if isinstance(error,ValueError) else '',file=sys.stderr)
        sys.exit(2)
