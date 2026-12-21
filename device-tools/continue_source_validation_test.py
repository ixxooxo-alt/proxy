"""在私有临时目录复核固定公开源码，拒绝未核实的归档、旧补丁或变动输入。
python -I -B device-tools/continue_source_validation_test.py /path/to/source.zip
需要 Python 3.12、PyYAML 和 git。仅输出脱敏 JSON。不调用构建命令行或网络。
"""
from pathlib import Path, PurePosixPath
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
SHA = "32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd"
PRE = {
    "loon-dns-9daa3f9.patch": "c8d4f789919084d022afc0f36ee5911c20e4b00b591641587a44e914056dd348",
    "loon-guard53-optional-after-dns.patch": "f3228ff61aca9bff8123502f53dcc225b4b2fdec7bb32bd3171d7f5f5035fb97",
    "loon-fast-optional-after-guard.patch": "6d73aafef94a3cea216d2c99b1fc1eb4a4e7218357e5ae5f4ae504c377749467",
}
TARGET = "continue_source_validation.patch"


def check(value):
    if not value:
        raise ValueError("inconsistent reference or missing evidence")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def unpack(path, work):
    from io import BytesIO
    check(path.is_file() and not path.is_symlink())
    data = path.read_bytes()
    check(sha(data) == SHA)
    with ZipFile(BytesIO(data)) as z:
        for member in z.infolist():
            parts = PurePosixPath(member.filename).parts
            check(parts and ".." not in parts and not member.filename.startswith("/"))
            name = "/".join(parts[1:])
            if member.is_dir() or not (
                    name == "build.py" or name.startswith(("source/", "generator/", "docs/12-"))
                    or name in ("dist/manifest.json", "dist/loon/loon-jiakuan.conf",
                                "tests/test_home.py", "tests/test_regions.py", "tests/helpers.py",
                                "tests/emulate.py", "tests/cases.yaml", "tools/check_node_names.py",
                                "tests/node_names.yaml", "tests/local_overlay_sample.yaml", "tests/fixtures.yaml")):
                continue
            check(name != "source/local.yaml" and (member.external_attr >> 16) & 0o170000 != 0o120000)
            out = work / name
            out.parent.mkdir(parents=True, exist_ok=True)
            with out.open("xb") as f:
                f.write(z.read(member))


def env(work):
    return {"PATH": "/usr/bin:/bin", "HOME": str(work), "TMPDIR": str(work), "LANG": "en_US.UTF-8",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CEILING_DIRECTORIES": str(work.parent)}


def patch(work, name, digest, reverse=False):
    path = ROOT / "fix" / name
    check(not path.is_symlink() and not path.parent.is_symlink())
    data = path.read_bytes()
    check(sha(data) == digest)
    args = ["/usr/bin/git", "apply", "--whitespace=nowarn"]
    if reverse:
        args.append("--reverse")
    for opts in (["--check"], []):
        subprocess.run(args + opts + ["-"], input=data, cwd=work, env=env(work),
                       capture_output=True, check=True, timeout=20)


def worker(work, code):
    # 新解释器隔离每轮导入，阻止网络和进程调用。HOME 与临时文件仅在本轮临时目录。
    pre = """import sys, os
def offline(event, args):
    if event.startswith(("socket.", "subprocess.")) or event in ("os.system", "os.posix_spawn"):
        raise RuntimeError("offline")
sys.addaudithook(offline)
sys.path.insert(0, os.getcwd())
"""
    result = subprocess.run([sys.executable, "-I", "-B", "-c", pre + code], env=env(work),
                            cwd=work, capture_output=True, timeout=360)
    if result.returncode:
        raise ValueError("isolated worker failed")
    return json.loads(result.stdout)

SUITE = r'''
import build, json
from generator import home,verify,emit_loon
m=build.load(os.getcwd(),include_local=False)
p=build.build_plan(m)
hm,hp=home.derived(m)
spec=verify.simple_spec(m)
A,B="https://alpha.invalid/input?id=one","https://beta.invalid/input?id=two"
H,S="loon/loon-jiakuan.conf","loon/loon-simple.conf"
def pair(urls):
    return emit_loon.build(hm,hp,sub_urls=urls,home=True),emit_loon.build(m,p,sub_urls=urls,simple=True)

import hashlib
from pathlib import Path
def require(ok):
    if not ok: raise ValueError("regression mismatch")
def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()

def replace_row(t, fn):
    rows=verify._sections(t)["Remote Proxy"]
    require(t.count(rows[0])==1)
    return t.replace(rows[0],fn(rows[0]),1)

def mirrored(key,t):
    rows=verify._sections(t)["Remote Proxy"]
    r1,r2=rows
    if key=="duplicate_name":
        return t.replace(r2,r2.replace("订阅2 =","订阅1 ="))
    if key in ("D05_D07_unique_disabled","D06_duplicate_disabled", "disabled_duplicate_first"):
        primary,secondary=r1, r2.replace("enabled=true","enabled=false")
        if key=="D06_duplicate_disabled":
            secondary=secondary.replace("订阅2 =", "订阅1 =")
        if key=="disabled_duplicate_first":
            return t.replace(r1,r1.replace("enabled=true","enabled=false")).replace(r2,r2.replace("订阅2 =", "订阅1 ="))
        require("enabled=false" in secondary and "enabled=true" in primary)
        return t.replace(r2,secondary)
    if key=="duplicate_identical":
        return t.replace(r2,r1)
    if key=="duplicate_spaces":
        return t.replace(r2,r2.replace("订阅2 =", "  订阅1    ="))
    if key=="empty_label":
        return t.replace(r1,r1.replace("订阅1 =", "  ="))
    if key=="empty_address":
        return t.replace(r1,r1.replace(A,""))
    if key=="empty_record":
        return t.replace(r1,"订阅1 = ")
    if key=="no_rows":
        return t.replace(r1,"").replace(r2,"")
    if key=="mixed":
        return t.replace(r1,r1.replace("enabled=true","enabled=false"))
    if key=="all_off":
        return t.replace(r1,r1.replace("enabled=true","enabled=false")).replace(
            r2,r2.replace("enabled=true","enabled=false"))
    if key=="missing_flag":
        return t.replace(r1,r1.replace(", enabled=true",""))
    if key=="contradiction":
        return t.replace(r1,r1.replace("enabled=true","enabled=false, enabled=true"))
    if key=="ambiguous_flag":
        return t.replace(r1,r1.replace("enabled=true","enabled=unknown"))
    if key=="case_whitespace":
        return t.replace(r1,r1.replace("enabled=true"," ENaBlEd = TRUE"))
    if key=="same_name_case_distinct":
        return t.replace(r1,r1.replace("订阅1 =", "Alpha =")).replace(
            r2,r2.replace("订阅2 =","alpha ="))
    raise ValueError("case")

h,s=pair([A,B])
template=pair(None)
require(template == pair([]))
require(verify._sections(h)["Remote Proxy"][0].startswith("订阅1 = "))
require(verify._sections(h)["Remote Proxy"][1].startswith("订阅2 = "))
valid={
    "public_placeholder": template, "empty_list_means_placeholder":pair([]),
    "single":pair([A]), "two":(h,s), "three":pair([A,B,"https://third.invalid/path?x=a=b"]),
    "same_address_two_labels":pair([A,A])
}
invalid={
    "emitted_blank_address":pair([""]), "emitted_spaces":pair(["   "]),
    "emitted_blank_second":pair([A,""]),
}
for key in ("D05_D07_unique_disabled","D06_duplicate_disabled","disabled_duplicate_first",
            "mixed","case_whitespace","same_name_case_distinct","duplicate_name",
            "duplicate_identical","duplicate_spaces","empty_label","empty_address",
            "empty_record","no_rows","all_off","missing_flag","contradiction","ambiguous_flag"):
    dst=valid if key in ("D05_D07_unique_disabled","mixed","case_whitespace","same_name_case_distinct") else invalid
    dst[key]=mirrored(key,h),mirrored(key,s)
invalid["home_only_duplicate"]=mirrored("duplicate_name",h),s
invalid["home_only_disabled"]=mirrored("all_off",h),s
invalid["published_home_duplicate"]=replace_row(template[0],lambda row: row+"\n"+row),template[1]
invalid["published_home_disabled"]=replace_row(template[0],lambda row: row.replace("enabled=true","enabled=false")),template[1]
invalid["published_home_no_address"]=replace_row(template[0],lambda row: "订阅1 = ,"+row.split(",",1)[1]),template[1]

out={}
for key,(x,y) in {**valid,**invalid}.items():
    scope=verify.check_home_loon(x,spec["home"])
    parity=verify.check_home_vs_simple("loon",x,y)
    allprobs=verify.check_outputs({H:x,S:y},spec=spec)
    require(not any(any(v in problem for v in (".invalid","https://","id=one","id=two"))
                    for problem in scope+parity+allprobs))
    out[key]={"expected":"accept" if key in valid else "reject",
              "home_reject":bool(scope),"parity_reject":bool(parity),"combined_reject":bool(allprobs)}

result={"cases":out}
if stage!="upstream":
    files=build.render_public(m,p)
    require(files[H]==template[0] and files[S]==template[1])
    require(files[H]==Path("dist",H).read_text())
    require(verify.check_outputs(files,verify.own_files(m,files),spec)==[])
    manifest=json.loads(files.pop("manifest.json"))
    require(manifest["outputs"]=={k:digest(v) for k,v in files.items()})
    result.update(artifacts=manifest["outputs"],source_sha256=manifest.pop("source_sha256"),
                  manifest_other=digest(json.dumps(manifest,sort_keys=True)),
                  home_sha256=digest(files[H]))
if stage=="candidate":
    import unittest
    sys.path.insert(0,os.path.join(os.getcwd(),"tests"))
    suite=unittest.TestLoader().loadTestsFromNames(["test_home.Loon"])
    r=unittest.TestResult()
    suite.run(r)
    require(r.testsRun>=11 and r.wasSuccessful() and not r.skipped)
    result["loon_tests"]=r.testsRun
print(json.dumps(result,sort_keys=True))
'''

TARGET_SHA = "7ec7dad69310629e71082a42e5539bf009a45f6ce5ed08ac8983add5591c12d7"

def replay(archive):
    check(sys.version_info[:2] == (3, 12) and sys.flags.isolated and sys.dont_write_bytecode)
    with tempfile.TemporaryDirectory(prefix="astra_validation_") as tmp:
        work = Path(tmp)
        unpack(archive, work)
        def run(stage):
            return worker(work, "stage=" + repr(stage) + "\n" + SUITE)
        original = run("upstream")
        for name, digest in PRE.items():
            patch(work, name, digest)
        baseline = run("baseline")
        check(original["cases"] == baseline["cases"])
        touched = ("generator/verify.py", "tests/test_home.py")
        before = {n: sha((work / n).read_bytes()) for n in touched}
        patch(work, TARGET, TARGET_SHA)
        after = run("candidate")
        patch(work, TARGET, TARGET_SHA, reverse=True)
        check(before == {n: sha((work / n).read_bytes()) for n in touched})
        check(baseline["artifacts"] == after["artifacts"])
        check(baseline["manifest_other"] == after["manifest_other"])
        check(baseline["source_sha256"] != after["source_sha256"])
        check(set(baseline["cases"]) == set(after["cases"]))
        cases = {}
        for key, now in after["cases"].items():
            old = baseline["cases"][key]
            reject = now["expected"] == "reject"
            check(now["home_reject"] == now["combined_reject"] == reject)
            check(old["parity_reject"] == now["parity_reject"])
            if not reject:
                check(not old["combined_reject"])
            cases[key] = {"expected": now["expected"], "raw_and_pre_home_reject": old["home_reject"],
                          "pair_comparison_reject": old["parity_reject"],
                          "raw_and_pre_combined_reject": old["combined_reject"],
                          "candidate_combined_reject": now["combined_reject"]}
        missed = [k for k,v in cases.items() if v["expected"] == "reject"
                  and not v["raw_and_pre_combined_reject"]]
        check("duplicate_name" in missed and "all_off" in missed and "emitted_blank_address" in missed)
        check("D06_duplicate_disabled" in missed and "disabled_duplicate_first" in missed)
        check(not cases["D05_D07_unique_disabled"]["candidate_combined_reject"])
        return {
            "input_zip_sha256": SHA, "base": "9daa3f9", "ordered_prerequisites": list(PRE),
            "patches_sha256": {**PRE, TARGET: TARGET_SHA},
            "scope": "固定公开源码，纯合成输入和公开占位模板。未读取客户端或真实来源。",
            "python": sys.version.split()[0], "test_home_Loon_passed": after["loon_tests"],
            "cases_count": len(cases), "valid_count": sum(v["expected"] == "accept" for v in cases.values()),
            "rejected_count": sum(v["expected"] == "reject" for v in cases.values()),
            "prior_combined_misses": missed, "case_matrix": cases, "reverse_clean": True,
            "upstream_and_pre_case_decisions_identical": True, "public_check_outputs": "passed",
            "unchanged_artifacts": len(after["artifacts"]), "loon_home_sha256": after["home_sha256"],
            "manifest_only_source_sha256_changed": True,
            "source_sha256_before": baseline["source_sha256"], "source_sha256_after": after["source_sha256"],
            "limits": [
                "生成器使用递增编号。名称重复主要由模板变异复现，未观察到合法多地址自动产生重名。",
                "校验只约束生成器输出格式。名称去首尾空白后精确比较，不合并大小写，不按地址去重。",
                "明确 enabled 布尔项为本生成器既有输出格式。部分停用可保留，至少一条须启用。",
                "占位模板可以通过静态检查，不保证下载、实际节点数量、运行时选择或路由。",
                "重名不会据此被判为覆盖或故障根因。未运行实机或全仓库测试。"
            ]
        }


if __name__ == "__main__":
    try:
        check(len(sys.argv) == 2)
        print(json.dumps(replay(Path(sys.argv[1])), indent=2, ensure_ascii=False))
    except Exception:
        print('{"status":"固定输入验证或隔离回归未完成"}')
        sys.exit(2)
