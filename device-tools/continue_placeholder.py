"""在 Mac 复现 Loon 1219 占位订阅问题，无需设备或网络权限。
Python 3.12 + 已有 PyYAML。只处理固定归档和临时源码，输出无凭据 JSON。
python -I -B device-tools/continue_placeholder.py /path/to/source-9daa3f9.zip
"""
from pathlib import Path
import sys, tempfile, subprocess, json
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_source_validation_test import check, sha, unpack, PRE, TARGET, TARGET_SHA, env, ROOT, SHA, worker
from continue_generator import add_support
from continue_probe_variant import DOCS,DOC_SHA

FIX="continue_placeholder.patch"
DIGEST="cea84364c7f4569c87f9a29f6d0b83c9f48f4ee834a81830c062c6c18f14ee2e"
CHAIN=[*PRE.items(),(TARGET,TARGET_SHA),(DOCS,DOC_SHA)]
CODE=r"""
import build, json, hashlib
from generator import emit_loon, home, verify
m=build.load(os.getcwd(),include_local=False)
p=build.build_plan(m)
hm,hp=home.derived(m)
spec=verify.simple_spec(m)
hs=spec["home"]
files=build.render_public(m,p)
H="loon/loon-jiakuan.conf"
S="loon/loon-simple.conf"
s=files[S]
t=files[H]
row,=verify._sections(t)["Remote Proxy"]
assert emit_loon.SUB_PLACEHOLDER in row
a=t.replace(row,row.rsplit("enabled=",1)[0]+"enabled=true")
b=t.replace(row,row.rsplit("enabled=",1)[0]+"enabled=false")
def digest(t):return hashlib.sha256(t.encode()).hexdigest()
def issues(text):
    errors=verify.check_home_loon(text,hs)
    assert all(".invalid" not in e and "DEMO" not in e for e in errors)
    return bool(errors)
def parity(text):return bool(verify.check_home_vs_simple("loon",text,s))
tests=dict(disabled=row.endswith(", enabled=false"),reject_on=issues(a),accept_off=not issues(b),
           paired_reject_on=parity(a),paired_accept_off=not parity(b))
problems=verify.check_outputs(files,verify.own_files(m,files),spec)
assert not problems
hashes={k:digest(v) for k,v in files.items() if k!="manifest.json"}
assert json.loads(files["manifest.json"])["outputs"]==hashes
real=emit_loon.build(hm,hp,sub_urls=["DEMO-A","DEMO-B"],home=True)
assert not issues(real)
assert all(r.endswith("enabled=true") for r in verify._sections(real)["Remote Proxy"])
assert issues(real.replace("enabled=true","enabled=false"))
assert issues(real.replace("订阅2 =", "订阅1 ="))
assert not issues(real.replace("enabled=true","enabled=false",1))
clean=lambda text:"\n".join(x for x in text.splitlines() if x and not x.startswith("#"))
variants={}
for title,args in [("standard",{}),("guard",dict(deny_external_plain_dns=True)),
                   ("hk60",dict(fast_parents=("香港",))),("fast",dict(fast_parents=("香港","新加坡家宽")))]:
    text=emit_loon.build(hm,hp,home=True,**args)
    assert not verify.check_home_loon(text,hs,fast_parents=args.get("fast_parents",()))
    if title=="guard":assert not verify.check_loon_guard_variant(text,s)
    if title=="hk60":
        assert text=="".join(x.replace("interval = 300,","interval = 60,") if x.startswith("香港 = fallback,") else x for x in t.splitlines(True))
        assert t!=text
    assert verify._sections(text)["Remote Proxy"]==[row]
    variants[title]=[digest(text),digest(clean(text.replace(row,"TEMPLATE")))]
print(json.dumps(dict(tests=tests,public=hashes,real=digest(clean(real)),variants=variants,
                      full_validation_errors=len(problems),real_cases=4)))
"""
def apply(work,name,digest,reverse=False):
    f=ROOT/"fix"/name
    check(not f.is_symlink() and not f.parent.is_symlink())
    data=f.read_bytes()
    check(sha(data)==digest)
    proc=subprocess.run(["/usr/bin/patch","-p1","-F","0","-t","-R" if reverse else "-N"],
                        input=data,cwd=work,env=env(work),capture_output=True,timeout=30,check=True)
    check(not any(x in proc.stdout.lower() for x in (b"fuzz",b"offset",b"failed")))
def replay(path):
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.version_info[:2]==(3,12))
    with tempfile.TemporaryDirectory(prefix="loon_placeholder_") as d:
        w=Path(d)
        unpack(path,w)
        add_support(path,w)
        for pair in CHAIN:apply(w,*pair)
        def state():return {f.relative_to(w).as_posix():sha(f.read_bytes()) for f in w.rglob("*") if f.is_file() and not f.name.endswith(".orig")}
        before=state()
        old=worker(w,CODE)
        check(not any(old["tests"].values()))
        apply(w,FIX,DIGEST)
        new=worker(w,CODE)
        check(all(new["tests"].values()))
        check(old["real"]==new["real"])
        check(old["public"].keys()==new["public"].keys())
        changed=[k for k in old["public"] if old["public"][k]!=new["public"][k]]
        check(changed==["loon/loon-jiakuan.conf"])
        for mode,(h,n) in new["variants"].items():
            q,r=old["variants"][mode]
            check(q!=h and r==n)
        apply(w,FIX,DIGEST,True)
        check(state()==before)
        return dict(source=SHA,patches=dict(CHAIN+[(FIX,DIGEST)]),before=old["tests"],after=new["tests"],
                    public_count=len(old["public"]),changed_excluding_manifest=changed,
                    only_placeholder_setting_changed_in=list(new["variants"]),full_validation_errors=new["full_validation_errors"],
                    real_source_behavior_unchanged=True,reverse_exact=True,device_claim=False,
                    template_sha256=new["public"][changed[0]])
if __name__=="__main__":
    check(len(sys.argv)==2)
    print(json.dumps(replay(Path(sys.argv[1])),indent=2,ensure_ascii=False))
