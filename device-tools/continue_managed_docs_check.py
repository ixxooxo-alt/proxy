"""复核第八补丁。Python 3.12 + PyYAML，-I -B，参数为固定源码 ZIP，可加 --full。
仅在临时目录叠加，读取原报告与脱敏截图的校验值。只向标准输出写 JSON。
"""
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
import json
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from continue_patched_candidate import (CHAIN, FIX7, FIX7_SHA, CANDIDATE, CANDIDATE_SHA,
    ROOT, SHA, apply_patch, add_support, check, sha, unpack, env)
from continue_source_validation_test import worker

P8 = "continue_loon_managed_update_docs.patch"
DOC = "docs/01-导入、更新、诊断与回滚.md"
BASELINE = "02aa9b835f100653e5142b84cfb712a35e3d609fce538c4be5ff1a2627117cbd"
OLD = "+- 在 Loon 里切换到另一份配置时，Loon 会马上去下载新配置里的订阅；那一刻订阅下不来（机场的订阅接口没开、或者手上没有能用的节点），节点可能清零，只剩占位（2026-12-21 iPhone 实测一次：从没有节点的副本切回来时清零）。换配置前先确认订阅能下载。"
CHAIN7 = [*CHAIN, (FIX7, FIX7_SHA)]
EVIDENCE = {
    "11.61": "TestDash7Nodes TestNodesBefore CandidateReapplied CandidateBack7Nodes MeslZeroAfterReapply",
    "11.64": "MeslConfApplied MeslDash174 CandidateBack181 NoMeslRequestAfterSwitch HKManual01Kept",
}

def wording(line):
    words = ("有时会", "没有可用节点的测试副本", "订阅下载失败", "订阅节点清零", "7 个本地占位节点",
             "MESL.conf", "181 个节点全部保留", "请求记录中未见", "不能确定触发条件", "没有测试对同一份配置", "切换前先确认")
    return [w for w in words if w not in line] + [w for w in ("Loon 会马上", "Loon 必定", "不会下载订阅") if w in line]


def evidence():
    report = (ROOT / "docs/evidence/Loon-Stash-20261219.md").read_text()
    index = json.loads((ROOT / "results/continue_capture.json").read_bytes())
    lookup = {item["file"]: item["sha256"] for item in index}
    check(len(lookup) == len(index))
    checked = {}
    for section, labels in EVIDENCE.items():
        section_text = report.split("### " + section + " ", 1)[1].split("\n### ", 1)[0]
        for label in labels.split():
            name, = re.findall(r"\[" + label + r"\]\(\.\./\.\./screenshots/([^/]+?\.png)\)", section_text)
            path = ROOT / "screenshots" / name
            check(not path.is_symlink() and sha(path.read_bytes()) == lookup[name])
            checked[label] = lookup[name]
    return checked


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): sha(p.read_bytes())
            for p in folder.rglob("*") if p.is_file()}


def apply8(folder, data, reverse=False, dry=False):
    args = ["/usr/bin/patch", "-p1", "-F", "0", "-t", "-R" if reverse else "-N"]
    res = subprocess.run(args + (["--dry-run"] if dry else []), input=data, cwd=folder,
                         capture_output=True, check=True, env=env(folder), timeout=30)
    output = (res.stdout + res.stderr).lower()
    check(not any(s in output for s in (b"fuzz", b"offset", b"failed", b"reject")))


BUILD = """
import build, json, hashlib
from generator import verify
m = build.load(os.getcwd(), include_local=False)
files = build.render_public(m, build.build_plan(m))
errors = verify.check_outputs(files, verify.own_files(m, files), verify.simple_spec(m))
with open(reference, "rb") as f:
    same = f.read() == files["loon/loon-jiakuan.conf"].encode("utf-8")
print(json.dumps(dict(check_outputs_errors=len(errors), output_count=len(files), exact_bytes=same,
    candidate=hashlib.sha256(files["loon/loon-jiakuan.conf"].encode()).hexdigest())))
"""

TEST = """
import io, json, time, unittest, os, sys
def offline(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in ("os.system", "os.posix_spawn", "urllib.Request"):
        raise RuntimeError("offline")
sys.addaudithook(offline)
sys.path[:0] = [os.path.join(os.getcwd(), "tests"), os.getcwd()]
start = time.monotonic()
run = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(
    unittest.defaultTestLoader.loadTestsFromName(module))
print(json.dumps(dict(ok=run.wasSuccessful(), tests=run.testsRun, failures=len(run.failures),
    errors=len(run.errors), skipped=len(run.skipped), elapsed_sec=round(time.monotonic()-start,2))))
"""


def verify(archive, full):
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.version_info[:2] == (3, 12))
    patch = ROOT / "fix" / P8
    check(not patch.is_symlink() and not patch.parent.is_symlink())
    data = patch.read_bytes()
    new, = [s for s in data.decode().splitlines() if s.startswith("+- ") and "切换到另一份配置" in s]
    prior = data.replace(new.encode(), OLD.encode(), 1)
    check(sha(prior) == BASELINE and wording(OLD) and not wording(new))
    checks = dict(source=SHA, stack=dict(CHAIN7 + [(P8, sha(data))]), previous_sha256=BASELINE,
                  previous_rejected=True, wording_errors=wording(new), evidence_sha256=evidence())
    with tempfile.TemporaryDirectory(prefix="loon_p8_") as temp:
        work = Path(temp)
        unpack(archive, work)
        add_support(archive, work)
        raw = archive.read_bytes()
        check(sha(raw) == SHA)
        with ZipFile(BytesIO(raw)) as src:
            member, = [s for s in src.namelist() if s.partition("/")[2] == DOC]
            with (work / DOC).open("xb") as f:
                f.write(src.read(member))
        for name, digest in CHAIN7:
            apply_patch(work, name, digest)
        before = snapshot(work)
        apply8(work, prior)
        previous_doc = (work / DOC).read_bytes()
        check(previous_doc.count(OLD[1:].encode()) == 1)
        apply8(work, prior, reverse=True)
        check(before == snapshot(work))
        apply8(work, data, dry=True)
        apply8(work, data)
        after = snapshot(work)
        check(before.keys() == after.keys())
        check([k for k in before if before[k] != after[k]] == [DOC])
        current = (work / DOC).read_bytes()
        check(previous_doc.replace(OLD[1:].encode(), new[1:].encode(), 1) == current)
        check("用链接托管导入时，要在更新策略里关掉全覆盖更新".encode() in current)
        checks.update(changed=[DOC], only_switch_paragraph_revised=True, doc_sha256=sha(current),
                      doc_before_sha256=before[DOC], bytes=len(data))
        checks["build"] = worker(work, "reference = " + repr(str(ROOT / "fix" / CANDIDATE)) + "\n" + BUILD)
        check(checks["build"]["exact_bytes"])
        check(checks["build"]["check_outputs_errors"] == 0)
        check(checks["build"]["candidate"] == CANDIDATE_SHA == sha((ROOT / "fix" / CANDIDATE).read_bytes()))
        if full:
            tests = {}
            for module, count in (("test_home", 74), ("test_stash", 36), ("test_dns_lan", 19), ("test_routing", 6)):
                code = "module = " + repr(module) + "\n" + TEST
                run = subprocess.run([sys.executable, "-I", "-B", "-c", code], env=env(work),
                                     cwd=work, capture_output=True, timeout=1500)
                check(run.returncode == 0)
                tests[module] = json.loads(run.stdout)
                print(module, tests[module], file=sys.stderr, flush=True)
                check(tests[module]["ok"] and tests[module]["tests"] == count and tests[module]["skipped"] == 0)
            checks["suites"] = tests
        apply8(work, data, reverse=True, dry=True)
        apply8(work, data, reverse=True)
        check(snapshot(work) == before and data == patch.read_bytes())
        checks.update(reverse_exact=True, files_compared=len(before), strict_apply=True)
    return checks


if __name__ == "__main__":
    check(len(sys.argv) == 2 or (len(sys.argv) == 3 and sys.argv[2] == "--full"))
    print(json.dumps(verify(Path(sys.argv[1]), len(sys.argv) == 3), ensure_ascii=False, indent=2))
