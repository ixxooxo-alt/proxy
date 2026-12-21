"""Replay the 1219 public home builds offline in a fresh, pinned source tree.

python -I -B device-tools/continue_generator.py /offline/source.zip [--suite render|home|extended]
The render pass only compares text. The home pass runs test_home at each stage.
The extended pass also checks the separate Stash, DNS and routing modules at the final stage.
No device access, local overlays, auto-download, build CLI or changes to a checkout.
"""
from pathlib import Path, PurePosixPath
from io import BytesIO
from zipfile import ZipFile
import argparse
import json
import sys
import subprocess
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from continue_source_validation_test import (TARGET, TARGET_SHA, SHA, ROOT, PRE,
                                              check, sha, unpack, env, patch)

STAGES = ("base", "dns", "guard", "fast", "candidate")
COUNT = (66, 68, 68, 69, 70)
EXTRA = ("test_stash", "test_dns_lan", "test_routing")
WORKER = r'''
import sys, os, unittest, json, hashlib, pathlib, io
def offline(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in (
        "os.system", "os.exec", "os.posix_spawn", "urllib.Request", "webbrowser.open"):
        raise RuntimeError("unexpected external operation")
sys.addaudithook(offline)
root = pathlib.Path.cwd()
sys.path[:0] = [str(root/"tests"), str(root)]
from helpers import model_and_plan
from generator import home, emit_loon, verify
m,p = home.derived(model_and_plan()[0])
hs = verify.home_spec(model_and_plan()[0])
def render(name, **kw):
    text = emit_loon.build(m, p, home=True, **kw)
    problems = verify.check_home_loon(text, hs, **{k:v for k,v in kw.items() if k=="fast_parents"})
    if kw.get("deny_external_plain_dns"):
        problems += verify.check_loon_guard_variant(text,(root/"dist/loon/loon-simple.conf").read_text())
    f = root/"dist/loon/loon-jiakuan.conf" if name=="base" else pathlib.Path(fix)/("loon-jiakuan-9daa3f9-"+name+".conf")
    if f.is_symlink() or not f.is_file():raise ValueError("missing pinned comparator")
    return dict(name=name,hash=hashlib.sha256(text.encode()).hexdigest(),
                match=text.encode()==f.read_bytes(),internal_problems=len(problems))
data = [render("base" if stage=="base" else "dns-fix")]
if stage in ("guard","fast","candidate"):
    data.append(render("dns-guard-experimental",deny_external_plain_dns=True))
if stage in ("fast","candidate"):
    data.append(render("fast-experimental",fast_parents=("香港","新加坡家宽")))
results = {}
for name in modules:
    tests = unittest.defaultTestLoader.loadTestsFromName(name)
    run = unittest.TextTestRunner(stream=io.StringIO(),verbosity=0).run(tests)
    results[name] = dict(total=run.testsRun, failed=len(run.failures), errors=len(run.errors),
                         skipped=len(run.skipped), ok=run.wasSuccessful(),
                         failures=[r.id() for r,_ in run.failures+run.errors])
print(json.dumps(dict(stage=stage, results=data, tests=results)))
'''


def add_support(archive,work):
    data=archive.read_bytes()
    check(sha(data)==SHA)
    with ZipFile(BytesIO(data)) as src:
        for z in src.infolist():
            parts=PurePosixPath(z.filename).parts
            key="/".join(parts[1:])
            if key not in ["dist/loon/loon-simple.conf","tests/node_samples.yaml",
                            "docs/evidence/cursor-对照明细.csv","tools/dns_route_consistency.py"] + [
                    "tests/"+s+".py" for s in EXTRA]:
                continue
            check((z.external_attr >> 16) & 0o170000 != 0o120000)
            (work/key).parent.mkdir(parents=True,exist_ok=True)
            with (work/key).open("xb") as f:
                f.write(src.read(z))


def replay(archive,suite):
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.version_info[:2]==(3,12))
    check(not (ROOT/"fix").is_symlink())
    with tempfile.TemporaryDirectory(prefix="astra_home_") as td:
        work=Path(td)
        unpack(archive,work)
        add_support(archive,work)
        changes=list(PRE.items())+[(TARGET,TARGET_SHA)]
        before={str(f.relative_to(work)):sha(f.read_bytes()) for f in work.rglob("*") if f.is_file()}
        runs=[]
        for n,stage in enumerate(STAGES):
            if n:
                patch(work,*changes[n-1])
            modules=["test_home"] if suite!="render" else []
            if suite=="extended" and stage=="candidate":
                modules.extend(EXTRA)
            header=f"stage={stage!r}\nmodules={modules!r}\nfix={str(ROOT/'fix')!r}\n"
            child=subprocess.run([sys.executable,"-I","-B","-c",header+WORKER],cwd=work,env=env(work),
                                 timeout=10800,check=True,capture_output=True)
            out=json.loads(child.stdout)
            check(out["stage"]==stage and len(out["results"])==min(max(n,1),3))
            check(all(r["match"] and r["internal_problems"]==0 for r in out["results"]))
            for mod,tests in out["tests"].items():
                if not tests["ok"] or tests["skipped"] or not tests["total"]:
                    print(json.dumps({"stage":stage,"module":mod,"counts":tests}),file=sys.stderr,flush=True)
                    raise ValueError("offline suite failure")
                if mod=="test_home":check(tests["total"]==COUNT[n])
            runs.append(out)
            print("verified",stage," ".join(f"{m}={t['total']}" for m,t in out["tests"].items()),file=sys.stderr,flush=True)
        for filename,digest in reversed(changes):
            patch(work,filename,digest,reverse=True)
        check(before=={k:sha((work/k).read_bytes()) for k in before})
        check(runs[-1]["results"]==runs[-2]["results"])
    return dict(base="9daa3f9", archive_sha256=SHA, ordered_patches=dict(changes),
                suite=suite, python=sys.version.split()[0], reverse_clean=True, stages=runs)


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("archive",type=Path)
    ap.add_argument("--suite",choices=("home","render","extended"),default="home")
    args=ap.parse_args()
    try:
        print(json.dumps(replay(args.archive,args.suite),indent=2,ensure_ascii=False))
    except Exception:
        print("offline generator replay failed", file=sys.stderr)
        sys.exit(2)
