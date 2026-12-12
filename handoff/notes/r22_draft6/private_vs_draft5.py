"""r22 第六份送审稿的一次性核对（2026-12-12，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第五份送审稿（30e94ed）
差在哪里？做法照 handoff/notes/r22_draft5/private_vs_draft4.py（两个工程各复制 build.py、generator/、source/，配同一份虚构的
local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次 build.py --singbox-nodes，
比 dist/private/ 里的每一份文件）。

第 33 轮（docs/08）改到私密产物的只有两份报告，这一份逐项写明允许的不同、别的都不许不同：
  - sing-box-节点转换报告.txt：前面和第五份送审稿逐字节相同（换掉生成器版本号以后），最后多一段“可以整段发给别人看”的
    （空行、标题行、“共 N 个节点…”一行，以后每行以“第 ”开头），这一段里不许出现任何一个节点名字；
  - 节点分组报告.txt：开头多几行说明（第一行以“这份报告按订阅里的节点名字算”开头）和一个空行，后面和第五份送审稿逐字节相同；
  - 其余每一份：换掉生成器版本号以后逐字节相同；
  - 私密 manifest.json 逐个字段比（第 33 轮 F16：第五份送审稿的同类脚本说“只差生成器版本号”，其实 source_sha256 也不同，
    它算的是 build.py、generator/、source/ 的摘要，代码一改就变）：generator_version 是旧版 → 新版，source_sha256 不同，
    source_version、simple_version、local_yaml_sha256 相同，not_refreshed 两边都是空的，outputs 的文件名相同、
    每个摘要和各自目录里的文件相符；摘要不同的文件正好是上面两份报告。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft6/private_vs_draft5.py <第五份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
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
if OLD_GEN != "1.18.0":
    sys.exit(f"第五份送审稿的生成器版本应当是 1.18.0，这个目录里是 {OLD_GEN}：给的目录不对？")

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
for label, root in (("第五份送审稿", old), ("当前", new)):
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


A, B = res["第五份送审稿"], res["当前"]
names = sorted(set(os.listdir(os.path.join(A, "private"))) | set(os.listdir(os.path.join(B, "private"))))
print(f"私密产物 {len(names)} 份：" + "、".join(names))
node_names = [p["name"] for p in nodes["proxies"] if isinstance(p.get("name"), str) and len(p["name"]) >= 2]
bad, same, bumped, changed = [], 0, 0, []
for n in names:
    a, b = os.path.join(A, "private", n), os.path.join(B, "private", n)
    if not (os.path.exists(a) and os.path.exists(b)):
        bad.append(f"{n}：只在一边有")
        continue
    if n == "manifest.json":
        continue
    with open(a, "rb") as fa, open(b, "rb") as fb:
        ra, rb = fa.read(), fb.read()
    if ra == rb:
        same += 1
        continue
    ra = ra.replace(OLD_GEN.encode(), NEW_GEN.encode())
    if ra == rb:
        bumped += 1
        continue
    ta, tb = ra.decode("utf-8"), rb.decode("utf-8")
    if n == "sing-box-节点转换报告.txt":
        if not tb.startswith(ta):
            bad.append(f"{n}：前面那部分和第五份送审稿不同")
            continue
        extra = tb[len(ta):].split("\n")
        ok = (len(extra) >= 4 and extra[0] == "" and extra[1].startswith("==== 以下这段可以整段发给别人看")
              and extra[2].startswith("共 ") and extra[-1] == "" and all(x.startswith("第 ") for x in extra[3:-1]))
        leaked = [x for x in node_names if x in "\n".join(extra)]
        if not ok:
            bad.append(f"{n}：最后多出来的那段不是“可以发给别人看”的样子")
        elif leaked:
            bad.append(f"{n}：可以发给别人看的那段里有 {len(leaked)} 个节点名字")
        else:
            changed.append(n)
            print(f"  {n}：前面逐字节相同，最后多一段可以发给别人看的（{len(extra) - 4} 行逐项的，没有节点名字）")
        continue
    if n == "节点分组报告.txt":
        i = tb.find("\n\n" + ta) if ta else -1
        head = tb[:i].split("\n") if i != -1 else []
        if i == -1 or not tb.endswith(ta) or not head or not head[0].startswith("这份报告按订阅里的节点名字算"):
            bad.append(f"{n}：不是“开头几行说明 + 空行 + 第五份送审稿的内容”")
        else:
            changed.append(n)
            print(f"  {n}：开头多 {len(head)} 行说明和一个空行，后面逐字节相同")
        continue
    bad.append(f"{n}：除了生成器版本号还有别的不同")

# 私密 manifest 逐个字段比
ma = json.load(open(os.path.join(A, "private", "manifest.json"), encoding="utf-8"))
mb = json.load(open(os.path.join(B, "private", "manifest.json"), encoding="utf-8"))
pub = json.load(open(os.path.join(B, "manifest.json"), encoding="utf-8"))
if set(ma) != set(mb):
    bad.append(f"manifest.json：字段不同：{sorted(set(ma) ^ set(mb))}")
for k in sorted(set(ma) | set(mb)):
    va, vb = ma.get(k), mb.get(k)
    if k == "generator_version":
        if (va, vb) != (OLD_GEN, NEW_GEN):
            bad.append(f"manifest.json：generator_version 是 {va} → {vb}，应当是 {OLD_GEN} → {NEW_GEN}")
    elif k == "source_sha256":
        if va == vb:
            bad.append("manifest.json：source_sha256 两边相同，但 build.py、generator/ 改过，应当不同")
        if vb != pub.get(k):
            bad.append("manifest.json：source_sha256 和公开 manifest 不同")
    elif k == "outputs":
        if set(va) != set(vb):
            bad.append(f"manifest.json：outputs 的文件名不同：{sorted(set(va) ^ set(vb))}")
        for f in sorted(set(va) & set(vb)):
            if va[f] != sha(os.path.join(A, "private", f)) or vb[f] != sha(os.path.join(B, "private", f)):
                bad.append(f"manifest.json：outputs 里 {f} 的摘要和文件不符")
        diff = sorted(f for f in set(va) & set(vb) if va[f] != vb[f])
        if diff != sorted(changed):
            bad.append(f"manifest.json：摘要不同的文件是 {diff}，应当正好是 {sorted(changed)}")
    elif k == "not_refreshed":
        if va != {} or vb != {}:
            bad.append("manifest.json：not_refreshed 应当两边都是空的")
    elif va != vb:
        bad.append(f"manifest.json：{k} 两边不同")
print("  manifest.json：逐个字段比——generator_version、source_sha256 不同（预期），outputs 里摘要不同的正好是上面两份报告"
      if not [x for x in bad if x.startswith("manifest.json")] else "  manifest.json：有不符")
print(f"逐字节相同 {same} 份；只差生成器版本号 {bumped} 份；按上面写明的方式不同 {len(changed)} 份")
if bad:
    print("不符：")
    for x in bad:
        print("  " + x)
    sys.exit(1)
print(f"全部符合：{len(names)} 份私密产物，相对第五份送审稿只有写明的那几处不同")
