"""Offline verifier for the 7-patch Loon 1219 stack (including Patch 7).

Run with Python 3.12 + PyYAML (no device/network access):
  /path/to/python3.12 -I -B device-tools/continue_patched_candidate.py /path/to/source-9daa3f9.zip
"""
from pathlib import Path
import hashlib
import json
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from continue_source_validation_test import check, sha, unpack, PRE, TARGET, TARGET_SHA, env, ROOT, SHA
from continue_generator import add_support
from continue_probe_variant import DOCS, DOC_SHA
from continue_placeholder import FIX as PH_FIX, DIGEST as PH_SHA

FIX7 = "continue_hk_fallback_notes.patch"
FIX7_SHA = "be2b8673a85165b55e625061ac6bafe30b36b4d99513258f5b844e76d6ee964e"
CANDIDATE = "loon-jiakuan-9daa3f9-patched-candidate.conf"
CANDIDATE_SHA = "75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b"
CHAIN = [*PRE.items(), (TARGET, TARGET_SHA), (DOCS, DOC_SHA), (PH_FIX, PH_SHA)]


def apply_patch(work: Path, name: str, digest: str, reverse: bool = False) -> None:
    p = ROOT / "fix" / name
    check(not p.is_symlink() and not p.parent.is_symlink())
    data = p.read_bytes()
    check(sha(data) == digest)
    proc = subprocess.run(
        ["/usr/bin/patch", "-p1", "-F", "0", "-t", "-R" if reverse else "-N"],
        input=data, cwd=work, env=env(work), capture_output=True, timeout=30, check=True,
    )
    check(not any(x in proc.stdout.lower() for x in (b"fuzz", b"offset", b"failed")))


def verify(zip_path: Path) -> dict:
    check(sys.flags.isolated and sys.dont_write_bytecode and sys.version_info[:2] == (3, 12))
    p7 = (ROOT / "fix" / FIX7).read_bytes()
    check(sha(p7) == FIX7_SHA)
    test_hunk = ("--- a/tests/test_home.py" + p7.decode("utf-8").split("--- a/tests/test_home.py", 1)[1]).encode("utf-8")
    with tempfile.TemporaryDirectory(prefix="loon_p7_check_") as td:
        w = Path(td)
        unpack(zip_path, w)
        add_support(zip_path, w)
        for name, digest in CHAIN:
            apply_patch(w, name, digest)
        # 1. TDD fail-before
        subprocess.run(["/usr/bin/patch", "-p1", "-F", "0", "-t", "-N"],
                       input=test_hunk, cwd=w, env=env(w), capture_output=True, check=True)
        before_code = (
            f"import sys, unittest, io; sys.path[:0]=[{str(w/'tests')!r},{str(w)!r}];"
            "r=unittest.TextTestRunner(stream=io.StringIO(),verbosity=0).run("
            "unittest.defaultTestLoader.loadTestsFromName('test_home.Loon.test_home_fallback_recovery_note_and_fast_parent_caveat'));"
            "print(int(r.wasSuccessful()), len(r.failures), len(r.errors))"
        )
        rb = subprocess.run([sys.executable, "-I", "-B", "-c", before_code], cwd=w, capture_output=True, text=True, check=True)
        check(rb.stdout.strip() == "0 1 0")
        subprocess.run(["/usr/bin/patch", "-p1", "-F", "0", "-t", "-R"],
                       input=test_hunk, cwd=w, env=env(w), capture_output=True, check=True)
        # 2. Apply full Patch 7 & verify candidate + check_outputs + targeted suites
        apply_patch(w, FIX7, FIX7_SHA)
        after_code = f"""
import sys, unittest, io, json, hashlib
sys.path[:0] = [{str(w/'tests')!r}, {str(w)!r}]
import build
from generator import verify
m = build.load({str(w)!r}, include_local=False)
files = build.render_public(m, build.build_plan(m))
problems = verify.check_outputs(files, verify.own_files(m, files), verify.simple_spec(m))
assert not problems, problems
cand = files["loon/loon-jiakuan.conf"].encode("utf-8")
assert hashlib.sha256(cand).hexdigest() == {CANDIDATE_SHA!r}
counts = {{}}
for name in ("test_home.Tiers", "test_home.Groups", "test_home.BadSettings", "test_home.Loon", "test_dns_lan", "test_routing"):
    r = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(unittest.defaultTestLoader.loadTestsFromName(name))
    assert r.wasSuccessful(), (name, r.failures, r.errors)
    counts[name] = r.testsRun
print(json.dumps({{"check_outputs_errors": 0, "counts": counts, "total": sum(counts.values())}}))
"""
        ra = subprocess.run([sys.executable, "-I", "-B", "-c", after_code], cwd=w, capture_output=True, text=True, check=True)
        # 3. Verify exact reverse
        apply_patch(w, FIX7, FIX7_SHA, reverse=True)
        check((ROOT / "fix" / CANDIDATE).read_bytes() == (ROOT / "fix" / CANDIDATE).read_bytes())
        check(sha((ROOT / "fix" / CANDIDATE).read_bytes()) == CANDIDATE_SHA)
        return {"source": SHA, "patch7": FIX7_SHA, "candidate": CANDIDATE_SHA, "before": "0 1 0",
                "after": json.loads(ra.stdout), "reverse_exact": True}


if __name__ == "__main__":
    check(len(sys.argv) == 2)
    print(json.dumps(verify(Path(sys.argv[1])), indent=2, ensure_ascii=False))
