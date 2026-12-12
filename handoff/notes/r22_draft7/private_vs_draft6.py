"""r22 第七份送审稿的一次性核对（2026-12-12，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第六份送审稿（46ebc96）
差在哪里？做法照 handoff/notes/r22_draft6/private_vs_draft5.py（两个工程各复制 build.py、generator/、source/，配同一份虚构的
local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次 build.py --singbox-nodes，
比 dist/private/ 里的每一份文件）。

第 34 轮（docs/08）只改了检查工具（tools/check_connections.py、tools/check_mutations.py）和测试，build.py、generator/、source/ 都没动，
所以私密产物应当全部逐字节相同：
  - 先核对两边的文件名正好是下面写死的 24 份（第 34 轮 G7：以前取两边文件名的并集，两边同时少了同一份看不出来）；
  - 除 manifest.json 以外每一份逐字节相同；
  - 私密 manifest.json 的字段名正好是写死的那几个，每个字段两边相同（source_sha256 算的是 build.py、generator/、source/，
    这一轮没动，所以也相同），not_refreshed 两边都是空的，outputs 的文件名正好是写死的 22 份
    （不含 manifest.json 和“请勿分享.txt”）、每个摘要和各自目录里的文件相符。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft7/private_vs_draft6.py <第六份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

import yaml

EXPECTED = sorted([
    "loon-simple-strict.conf", "loon-simple.conf", "loon-strict.conf", "loon.conf", "manifest.json",
    "mihomo-core.yaml", "mihomo-profile.yaml", "mihomo-simple-core.yaml", "mihomo-simple-profile.yaml",
    "quantumultx-simple-strict.conf", "quantumultx-simple.conf", "quantumultx-strict.conf", "quantumultx.conf",
    "sing-box-1.12.json", "sing-box-1.14.json", "sing-box-simple-1.12.json", "sing-box-simple-1.14.json",
    "sing-box-节点转换报告.txt", "stash-simple-strict.yaml", "stash-simple.yaml", "stash-strict.yaml", "stash.yaml",
    "节点分组报告.txt", "请勿分享.txt",
])
MANIFEST_KEYS = sorted(["generator_version", "local_yaml_sha256", "not_refreshed", "outputs", "simple_version",
                        "source_sha256", "source_version"])
# manifest 的 outputs 记的是生成的配置和报告：不含 manifest.json 自己和说明文件“请勿分享.txt”（它照样逐字节比）
OUTPUTS = sorted(x for x in EXPECTED if x not in ("manifest.json", "请勿分享.txt"))

old, new, out = (os.path.abspath(x) for x in sys.argv[1:4])
OLD_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(old, "build.py"), encoding="utf-8").read(), re.M).group(1)
NEW_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(new, "build.py"), encoding="utf-8").read(), re.M).group(1)
if OLD_GEN != "1.19.0" or NEW_GEN != "1.19.0":
    sys.exit(f"第六份送审稿和这一稿的生成器版本都应当是 1.19.0，这里是 {OLD_GEN} / {NEW_GEN}：给的目录不对？")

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
for label, root in (("第六份送审稿", old), ("当前", new)):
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


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


A, B = res["第六份送审稿"], res["当前"]
bad = []
for label, d in (("第六份送审稿", A), ("当前", B)):
    got = sorted(os.listdir(os.path.join(d, "private")))
    if got != EXPECTED:
        bad.append(f"{label}的私密产物不是写死的 {len(EXPECTED)} 份：少了 {sorted(set(EXPECTED) - set(got))}，"
                   f"多了 {sorted(set(got) - set(EXPECTED))}")
print(f"私密产物应当是 {len(EXPECTED)} 份：" + "、".join(EXPECTED))
same = 0
for n in EXPECTED:
    a, b = os.path.join(A, "private", n), os.path.join(B, "private", n)
    if n == "manifest.json" or not (os.path.exists(a) and os.path.exists(b)):
        continue
    if sha(a) == sha(b):
        same += 1
    else:
        bad.append(f"{n}：两边不同（这一轮没改生成器，应当逐字节相同）")

ma = json.load(open(os.path.join(A, "private", "manifest.json"), encoding="utf-8"))
mb = json.load(open(os.path.join(B, "private", "manifest.json"), encoding="utf-8"))
pub = json.load(open(os.path.join(B, "manifest.json"), encoding="utf-8"))
for label, m in (("第六份送审稿", ma), ("当前", mb)):
    if sorted(m) != MANIFEST_KEYS:
        bad.append(f"manifest.json（{label}）：字段名不是写死的那 {len(MANIFEST_KEYS)} 个：{sorted(set(m) ^ set(MANIFEST_KEYS))}")
for k in MANIFEST_KEYS:
    if ma.get(k) != mb.get(k):
        bad.append(f"manifest.json：{k} 两边不同")
if mb.get("source_sha256") != pub.get("source_sha256"):
    bad.append("manifest.json：source_sha256 和公开 manifest 不同")
if ma.get("not_refreshed") != {} or mb.get("not_refreshed") != {}:
    bad.append("manifest.json：not_refreshed 应当两边都是空的")
for label, m, d in (("第六份送审稿", ma, A), ("当前", mb, B)):
    outs = m.get("outputs") or {}
    if sorted(outs) != OUTPUTS:
        bad.append(f"manifest.json（{label}）：outputs 的文件名不是写死的 {len(OUTPUTS)} 份")
    for f, digest in outs.items():
        p = os.path.join(d, "private", f)
        if not os.path.exists(p) or digest != sha(p):
            bad.append(f"manifest.json（{label}）：outputs 里 {f} 的摘要和文件不符")
print(f"  manifest.json：字段 {len(MANIFEST_KEYS)} 个，逐个相同；outputs {len(OUTPUTS)} 份、摘要和文件相符"
      if not [x for x in bad if x.startswith("manifest.json")] else "  manifest.json：有不符")
print(f"除 manifest.json 以外逐字节相同 {same} 份（应当是 {len(EXPECTED) - 1} 份）")
if same != len(EXPECTED) - 1:
    bad.append(f"逐字节相同的只有 {same} 份")
if bad:
    print("不符：")
    for x in bad:
        print("  " + x)
    sys.exit(1)
print(f"全部符合：{len(EXPECTED)} 份私密产物，相对第六份送审稿逐字节相同（manifest 逐个字段相同）")
