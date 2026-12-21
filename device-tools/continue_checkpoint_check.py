"""Check an existing checkpoint without extracting, reading phone state, or changing files.

python3 -I -B device-tools/continue_checkpoint_check.py 20261220-HHMMSS.zip
When --current is passed, compare the report, index and progress notes with the live tree.
"""
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile
import argparse,json,re
ROOT=Path(__file__).resolve().parents[1]
STORE=ROOT.with_name(ROOT.name+"-进度备份")
REPORT="docs/evidence/Loon-Stash-20261219.md"
def require(value):
    if not value:raise ValueError("checkpoint consistency check failed")
def check(name,live):
    require(re.fullmatch(r'\d{8}-\d{6}\.zip',name))
    path=STORE/name
    require(path.is_file() and not path.is_symlink())
    with ZipFile(path) as z:
        names=z.namelist()
        hashes=json.loads(z.read("SHA256.json"))
        require(len(names)==len(set(names)) and set(names)==set(hashes)|{"SHA256.json"})
        require(all(sha256(z.read(k)).hexdigest()==v for k,v in hashes.items()))
        idx=json.loads(z.read("results/continue_capture.json"))
        require(len(idx)==len({r["file"] for r in idx}))
        require(all(hashes["screenshots/"+r["file"]]==r["sha256"] for r in idx))
        q=z.read(REPORT).decode()
        links=re.findall(r'\]\(\.\./\.\./screenshots/([^()]+?\.png)\)',q.split('### 11.28 ',1)[1])
        require(links and all("screenshots/"+n in hashes for n in links))
        data=json.loads(z.read("results/continue_series.json"))
        p502=next(i for i in data if i["key"]=="J09-Loon-iPhone-P502")
        require(p502["new_connection_ids"]==[20491,20504,20507,20510,20659])
        require(p502["first_target_action_s"]==60.003 and not p502["stop_reasons"])
        require(p502["exact_recovery_s"] is None)
        p501=json.loads(z.read("results/continue_fault_timeline.json"))
        require(p501["initial_two_minutes_actions"] and not p501["all_routes_verified"])
        require(p501["actions"]==16 and p501["distinct_time_stamps"]==15)
        if live:
            for d in ("device-tools","docs","fix","results","screenshots"):
                for f in (ROOT/d).rglob("*"):
                    if not f.is_file() or (not f.name.startswith("continue_") and not f.name.endswith(".png")):continue
                    if not (f.suffix in {".png",".json",".py",".patch",".yaml",".conf",".md"}):continue
                    key=f.relative_to(ROOT).as_posix()
                    require(not f.is_symlink() and hashes.get(key)==sha256(f.read_bytes()).hexdigest())
            candidate='fix/loon-jiakuan-9daa3f9-patched-candidate.conf'
            require(not (ROOT/candidate).is_symlink() and hashes.get(candidate)=='75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b')
            require(z.read(candidate)==(ROOT/candidate).read_bytes())
            require(z.read(REPORT)==(ROOT/REPORT).read_bytes())
            for archive,source in [("本机续写/progress-note.md","最近进度.md"),("本机续写/handoff-prompt.md","接手提示词.txt"),("本机续写/续测记忆.md","续测记忆.md")]:
                require(z.read(archive)==(STORE/source).read_bytes())
            marker="—— 以下为 08:56 历史提示词，冲突处以本轮原始用户消息及最新核实为准 ——\n\n"
            a=(STORE/"接手提示词.txt").read_text().split(marker)
            b=(STORE.parent/"GPT接手提示词-Loon-Stash-20261219.txt").read_text().split(marker)
            # Keep the original 08:56 copies intact: one begins with an extra ASCII space.
            require(len(a)==len(b)==2 and a[0]==b[0] and b[1] in [a[1]," "+a[1]])
        return dict(file=name,sha256=sha256(path.read_bytes()).hexdigest(),entries=len(hashes),
                    screenshots=sum(n.startswith("screenshots/") and n.endswith(".png") for n in names),
                    indexed=len(idx),references_from_11_28=len(links),compared_with_live=live)
if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("filename")
    ap.add_argument("--current",action="store_true")
    args=ap.parse_args()
    print(json.dumps(check(args.filename,args.current),indent=2))
