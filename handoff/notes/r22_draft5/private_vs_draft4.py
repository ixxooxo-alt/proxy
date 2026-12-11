"""r22 第五份送审稿的一次性核对（2026-12-11，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第四份送审稿（289a187）
只差版本号吗？做法照 handoff/notes/r22_draft4/private_vs_draft3.py（两个工程各复制 build.py、generator/、source/，配同一份虚构的
local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次 build.py --singbox-nodes，
比 dist/private/ 里的每一份文件）。

第 32 轮（docs/08）改的是：SFA 节点转换遇到名字不是文字 / 有换行、几个整数字段超出范围时只跳过那一个节点；报告里的节点名转义；
重复键不显示键名；写盘前检查的 mihomo 结尾、几个整数字段；连接记录分析、规则清单的广告例外、订阅链接可以从输入读。
这批样例和这份 local.yaml 里没有这些情况，所以私密产物应当只差生成器版本号（1.17.0 → 现在 build.py 里写的）：
  - 除 manifest.json 以外的每一份：把旧文件里的“1.17.0”换成新版本号以后，和新文件逐字节相同；
  - 私密 manifest.json 不逐项比，另外核对它本身（outputs 和目录里的文件一致、摘要都相符、版本和公开 manifest 相同、not_refreshed 是空的）。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft5/private_vs_draft4.py <第四份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import yaml

old, new, out = (os.path.abspath(x) for x in sys.argv[1:4])
NEW_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(new, "build.py"), encoding="utf-8").read(), re.M).group(1)
OLD_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(old, "build.py"), encoding="utf-8").read(), re.M).group(1)
if OLD_GEN != "1.17.0":
    sys.exit(f"第四份送审稿的生成器版本应当是 1.17.0，这个目录里是 {OLD_GEN}：给的目录不对？")

nodes = yaml.safe_load(open(os.path.join(new, "tests", "node_samples.yaml"), encoding="utf-8"))
nodes["proxies"].append({"name": "境外DNS", "type": "ss", "server": "dns-node.example.net", "port": 443,
                         "cipher": "aes-128-gcm", "password": "not-a-real-password", "udp": True})
raw = yaml.safe_load(open(os.path.join(new, "tests", "local_overlay_sample.yaml"), encoding="utf-8"))
overlay = yaml.safe_dump({"node_names": raw["node_names"],
                          "special_entries": {"paypal_fixed": {"pinned_node_name": "美国 Trojan WS ed"}},
                          "extra_services": [{"id": "corp", "group": "DIRECT", "title": "公司内网（虚构）",
                                              "rules": [{"suffix": "corp.example.com", "ev": "corp-note"}]}],
                          "evidence": {"corp-note": {"kind": "maintainer", "note": "虚构的内网域名"}}},
                         allow_unicode=True, sort_keys=False)
env = {**os.environ, "SUB_URLS": "https://sub.example.invalid/fake-subscription"}
res = {}
for label, root in (("第四份送审稿", old), ("当前", new)):
    d = os.path.join(out, label)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    for x in ("source", "generator"):
        shutil.copytree(os.path.join(root, x), os.path.join(d, x), ignore=shutil.ignore_patterns("__pycache__", "local.yaml"))
    shutil.copy(os.path.join(root, "build.py"), d)
    with open(os.path.join(d, "source", "local.yaml"), "w", encoding="utf-8") as f:
        f.write(overlay)
    nf = os.path.join(d, "nodes.yaml")
    with open(nf, "w", encoding="utf-8") as f:
        yaml.safe_dump(nodes, f, allow_unicode=True, sort_keys=False)
    p = subprocess.run([sys.executable, "-B", "build.py", "--out", os.path.join(d, "dist"), "--singbox-nodes", nf],
                       cwd=d, env=env, capture_output=True, text=True, encoding="utf-8")
    print(f"{label}：build.py 退出码 {p.returncode}")
    if p.returncode != 0:
        print(p.stdout[-1000:], p.stderr[-1000:])
        sys.exit(1)
    res[label] = os.path.join(d, "dist")


def check_private_manifest(d, problems):
    man = json.load(open(os.path.join(d, "private", "manifest.json"), encoding="utf-8"))
    pub = json.load(open(os.path.join(d, "manifest.json"), encoding="utf-8"))
    files = sorted(f for f in os.listdir(os.path.join(d, "private")) if f not in ("manifest.json", "请勿分享.txt"))
    if sorted(man["outputs"]) != files:
        problems.append(f"私密 manifest 的 outputs 和目录里的文件不一致：{sorted(set(files) ^ set(man['outputs']))}")
    for f in files:
        with open(os.path.join(d, "private", f), "rb") as fh:
            sha = hashlib.sha256(fh.read()).hexdigest()
        if man["outputs"].get(f) != sha:
            problems.append(f"私密 manifest 里 {f} 的摘要和文件不符")
    for k in ("generator_version", "source_version", "simple_version", "source_sha256"):
        if man.get(k) != pub.get(k):
            problems.append(f"私密 manifest 的 {k} 和公开 manifest 不同")
    if man.get("generator_version") != NEW_GEN:
        problems.append(f"私密 manifest 的生成器版本是 {man.get('generator_version')}，应当是 {NEW_GEN}")
    if man.get("not_refreshed") != {}:
        problems.append(f"新目录里私密 manifest 的 not_refreshed 应当是空的：{man.get('not_refreshed')}")
    return len(files)


A, B = res["第四份送审稿"], res["当前"]
names = sorted(set(os.listdir(os.path.join(A, "private"))) | set(os.listdir(os.path.join(B, "private"))))
print(f"私密产物 {len(names)} 份：" + "、".join(names))
bad, same, bumped = [], 0, 0
for n in names:
    a, b = os.path.join(A, "private", n), os.path.join(B, "private", n)
    if not (os.path.exists(a) and os.path.exists(b)):
        bad.append(f"{n}：只在一边有")
        continue
    if n == "manifest.json":
        problems = []
        count = check_private_manifest(B, problems)
        bad += [f"{n}：{x}" for x in problems]
        print(f"  {n}：不逐项比；本身核对：outputs 列了 {count} 个文件，摘要都相符，版本和公开 manifest 相同，not_refreshed 是空的"
              if not problems else f"  {n}：{len(problems)} 处不符")
        continue
    with open(a, "rb") as fa, open(b, "rb") as fb:
        ra, rb = fa.read(), fb.read()
    if ra == rb:
        same += 1
        continue
    if ra.replace(OLD_GEN.encode(), NEW_GEN.encode()) == rb:
        bumped += 1
        print(f"  {n}：只差生成器版本号（{ra.count(OLD_GEN.encode())} 处 {OLD_GEN} → {NEW_GEN}）")
        continue
    la, lb = ra.decode("utf-8", "replace").splitlines(), rb.decode("utf-8", "replace").splitlines()
    diff = [i + 1 for i, (x, y) in enumerate(zip(la, lb)) if x.replace(OLD_GEN, NEW_GEN) != y]
    bad.append(f"{n}：除了版本号还有别的不同（行数 {len(la)} → {len(lb)}；不同的行号前几个：{diff[:5]}）")
print(f"逐字节相同 {same} 份；只差生成器版本号 {bumped} 份")
if bad:
    print("不符：")
    for x in bad:
        print("  " + x)
    sys.exit(1)
print(f"全部符合：{len(names)} 份私密产物，相对第四份送审稿只差生成器版本号；私密 manifest 本身核对过")
