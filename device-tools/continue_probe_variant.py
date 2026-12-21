"""Offline, pinned single-field probe comparators only. No network or subscription input.

Run the verification with the same interpreter and archive as continue_generator:
python -I -B device-tools/continue_probe_variant.py /path/to/source.zip
No profile is installed or written by the verifier.
"""
from pathlib import Path
import ast
import json
import sys
import tempfile
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_source_validation_test import check,sha,ROOT,unpack,PRE,TARGET,TARGET_SHA,patch,env
from continue_generator import add_support,WORKER

DOCS="continue_probe_docs.patch"
DOC_SHA="a86c5e125f80bcdb5debc3853dbe7ee4dd6207d345a2265f5f7649a2fb927bc0"
REFERENCE="cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319"
BASE=ROOT/"fix/loon-jiakuan-9daa3f9-dns-fix.conf"
ORIGINAL="http://www.gstatic.com/generate_204"
CONTROL="http://1.1.1.1/generate_204"
SCOPES=("General","香港","新加坡","新加坡家宽","韩国家宽")

def locate(text,scope,expected):
    check(type(scope) is str and scope in SCOPES)
    rows=text.splitlines(keepends=True)
    section=None
    match=[]
    for i,line in enumerate(rows):
        if line.startswith("["):
            section=line.strip()
        if scope=="General":
            if section=="[General]" and line.strip()=="proxy-test-url = "+expected:
                match.append(i)
        elif section=="[Proxy Group]" and line.startswith(scope+" = fallback,"):
            check(line.count(",url = "+expected+",interval = 300,max-timeout = 5000,")==1)
            match.append(i)
    check(len(match)==1)
    i=match[0]
    check(rows[i].count(expected)==1)
    return rows,i

def variant(raw,scope):
    check(type(raw) is bytes and sha(raw)==REFERENCE)
    rows,i=locate(raw.decode("utf-8"),scope,ORIGINAL)
    rows[i]=rows[i].replace(ORIGINAL,CONTROL)
    after="".join(rows).encode("utf-8")
    check(after!=raw and after.count(CONTROL.encode())==raw.count(CONTROL.encode())+1)
    check(revert(after,scope)==raw)
    return after

def revert(candidate,scope):
    check(type(candidate) is bytes)
    rows,i=locate(candidate.decode("utf-8"),scope,CONTROL)
    rows[i]=rows[i].replace(CONTROL,ORIGINAL)
    result="".join(rows).encode("utf-8")
    check(sha(result)==REFERENCE)
    return result

def compare():
    check(not BASE.is_symlink() and not BASE.parent.is_symlink())
    raw=BASE.read_bytes()
    out=[]
    for scope in SCOPES:
        alt=variant(raw,scope)
        a,b=raw.splitlines(keepends=True),alt.splitlines(keepends=True)
        diff=[i for i,(x,y) in enumerate(zip(a,b),1) if x!=y]
        check(len(a)==len(b) and len(diff)==1 and revert(alt,scope)==raw)
        out.append(dict(scope=scope,line=diff[0],changed_fields=1,reverse_clean=True,sha256=sha(alt)))
    check(len({r['sha256'] for r in out})==len(out))
    return out

def check_patch(archive):
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.version_info[:2]==(3,12))
    with tempfile.TemporaryDirectory(prefix="loon_probe_") as td:
        work=Path(td)
        unpack(archive,work)
        add_support(archive,work)
        for name,digest in list(PRE.items())+[(TARGET,TARGET_SHA)]:
            patch(work,name,digest)
        src=work/"generator/emit_loon.py"
        before=src.read_bytes()
        patch(work,DOCS,DOC_SHA)
        after=src.read_bytes()
        check(before!=after and "测试和连接都马上失败" not in after.decode("utf-8"))
        check(ast.dump(ast.parse(before))==ast.dump(ast.parse(after)))
        header=f"stage='candidate'\nmodules=[]\nfix={str(ROOT/'fix')!r}\n"
        p=subprocess.run([sys.executable,"-I","-B","-c",header+WORKER],
                         cwd=work,env=env(work),timeout=120,check=True,capture_output=True)
        rendered=json.loads(p.stdout)['results']
        check(len(rendered)==3 and all(x["match"] and x["internal_problems"]==0 for x in rendered))
        patch(work,DOCS,DOC_SHA,reverse=True)
        check(src.read_bytes()==before)
        return dict(patch=DOCS,sha256=DOC_SHA,reverse_clean=True,identical_ast=True,renders=rendered)

if __name__=="__main__":
    check(len(sys.argv)==2)
    print(json.dumps(dict(reference=REFERENCE,variants=compare(),source_comment=check_patch(Path(sys.argv[1])),
        live_profile_changed=False,device_tested=False,latency_cause_proven=False),indent=2,ensure_ascii=False))
