"""r22 第四份送审稿的一次性核对（2026-12-07，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第三份送审稿（ff735b4）
只变了这一轮有意改的地方吗？做法照 handoff/notes/r22c_private_vs_draft2.py（两个工程各复制 build.py、generator/、source/，配同一份
虚构的 local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次
build.py --singbox-nodes，比 dist/private/ 里的每一份文件）。允许的差别（别的差别都算不符，退出码非 0）：
  1. mihomo 的 UDP（第 28 轮第一部分第 1 条）：每个订阅（proxy-providers）新加 override: {udp: true}；规则最后多一条 MATCH,REJECT；
  2. SFA 的节点转换（第 28 轮第一部分第 4 条和第二部分）：只限下面 SAMPLE_CHANGES 里逐个写明的节点和字段
     （WebSocket / HTTPUpgrade 加 TLS 的节点照 mihomo 补 SNI 或 Host；HTTP 伪装加 TLS 的节点跳过，组里跟着少这一项）；
     节点转换报告（文字）只允许这些节点的那几行变；
  5. 规则（第 28 轮第二部分）：`dhi.io`、`bun.com` 加进“开发下载”——各端规则里多这两条；mihomo 的 nameserver-policy 多这两个后缀，
     值和同组的 `+.bun.sh` 相同（走代理组的产品域名问境外 DNS）；sing-box 的“走代理组的产品域名”规则集和开发下载那条路由规则多这两个后缀；
  3. 文字报告和文件头里的版本号（统一源、简易版 2026.12.06-1 → 2026.12.07-1，生成器 1.15.0 → 1.16.0）；.conf 的注释行不比；
  4. 私密 manifest.json 不逐项比，另外核对它本身（outputs、摘要、版本、not_refreshed 是空的）。
这一轮别的改动（同范围冲突、按端的广告例外、嵌套的服务文件、报错不回显、私密目录权限……）在这批样例和这份 local.yaml 上不该产生差别。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft4/private_vs_draft3.py <第三份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from collections import Counter

import yaml

old, new, out = (os.path.abspath(x) for x in sys.argv[1:4])
VERSIONS = [("2026.12.06-1", "2026.12.07-1"), ("1.15.0", "1.16.0")]
NEW_SOURCE = "2026.12.07-1"
NEW_RULES = ("bun.com", "dhi.io")      # 第 5 条
SAMPLE_CHANGES = {}   # 第 2 条：节点名 → 允许变的字段（这批样例的 SNI、Host 本来都写明了，预计没有）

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
for label, root in (("第三份送审稿", old), ("当前", new)):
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


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def bump(x: str) -> str:
    for a, b in VERSIONS:
        x = x.replace(a, b)
    return x


def walk(a, b, path=""):
    """两份解析结果的差别：(路径, 类别, 旧, 新)。字符串列表按多重集合比（顺序另外核对）；带 name / tag 的字典列表按它对齐。"""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k not in a:
                yield f"{path}.{k}", "新增键", None, b[k]
            elif k not in b:
                yield f"{path}.{k}", "去掉键", a[k], None
            else:
                yield from walk(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list):
        if all(isinstance(x, str) for x in a + b):
            if a != b:
                yield path, "列表", a, b
            return
        key = next((k for k in ("name", "tag") if all(isinstance(x, dict) and k in x for x in a + b)), None)
        if key:
            ia, ib = {x[key]: x for x in a}, {x[key]: x for x in b}
            for k in [x[key] for x in b if x[key] not in ia]:
                yield f"{path}[{k}]", "新增项", None, ib[k]
            for k in [x[key] for x in a if x[key] not in ib]:
                yield f"{path}[{k}]", "去掉项", ia[k], None
            for k in [x[key] for x in a if x[key] in ib]:
                yield from walk(ia[k], ib[k], f"{path}[{k}]")
        elif len(a) == len(b):
            for i, (x, y) in enumerate(zip(a, b)):
                yield from walk(x, y, f"{path}[{i}]")
        else:
            yield path, "长度不同", len(a), len(b)
    elif a != b:
        yield path, "改了", a, b


CURRENT = {}


def strip_new(items):
    """去掉第 5 条新加的两条（规则文字取第二段比，域名列表直接比）。"""
    def new_rule(x):
        parts = [y.strip() for y in x.split(",")]
        return x in NEW_RULES or (len(parts) >= 3 and parts[1] in NEW_RULES and parts[2] == "开发下载")
    return [x for x in items if not new_rule(x)], sum(map(new_rule, items))


def classify(n, path, kind, a, b):
    """这一处差别属于上面哪一条；不属于任何一条时返回 None。可能同时属于两条（mihomo 的规则），所以返回一个列表。"""
    if kind == "列表":
        rest, added = strip_new(b)
        if added == 2 and rest == a:
            return ["规则加 bun.com、dhi.io"]
        if n.startswith("mihomo") and path == ".rules" and added == 2 and rest == a + ["MATCH,REJECT"]:
            return ["规则加 bun.com、dhi.io", "规则最后加 MATCH,REJECT"]
    if n.startswith("mihomo") and kind == "新增键" and path in (".dns.nameserver-policy.+.bun.com", ".dns.nameserver-policy.+.dhi.io") \
            and b == CURRENT["dns"]["nameserver-policy"].get("+.bun.sh"):
        return ["nameserver-policy 加 bun.com、dhi.io"]
    if n.startswith("mihomo"):
        if path.startswith(".proxy-providers.") and path.endswith(".override") and kind == "新增键" and b == {"udp": True}:
            return ["订阅加 override.udp"]
        if path == ".rules" and kind == "列表" and b == a + ["MATCH,REJECT"]:
            return ["规则最后加 MATCH,REJECT"]
    for tag, fields in SAMPLE_CHANGES.items():
        if path.startswith(f".outbounds[{tag}].") and path.split("].", 1)[1] in fields:
            return [f"SFA 节点 {tag}"]
    return None


def conf_lines(n, a, b, kinds, problems):
    """Loon / QX：不看注释行，逐行比；这一轮这两端的私密产物应当只有注释行（版本号）不同。"""
    la = [x for x in read(a).split("\n") if not x.lstrip().startswith("#")]
    lb, added = strip_new([x for x in read(b).split("\n") if not x.lstrip().startswith("#")])
    kinds["规则加 bun.com、dhi.io"] += added
    if added != 2:
        problems.append(f"{n}：新加的开发下载规则 {added} 条，应当是 2 条（bun.com、dhi.io）")
    if la != lb:
        diff = [(x, y) for x, y in zip(la, lb) if x != y][:3]
        problems.append(f"{n}：去掉注释以后不同（{len(la)} → {len(lb)} 行）：{diff}")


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
    if man.get("not_refreshed") != {}:
        problems.append(f"新目录里私密 manifest 的 not_refreshed 应当是空的：{man.get('not_refreshed')}")
    return len(files)


A, B = res["第三份送审稿"], res["当前"]
names = sorted(set(os.listdir(os.path.join(A, "private"))) | set(os.listdir(os.path.join(B, "private"))))
print("私密产物：" + "、".join(names))
bad = []
for n in names:
    a, b = os.path.join(A, "private", n), os.path.join(B, "private", n)
    if not (os.path.exists(a) and os.path.exists(b)):
        bad.append(f"{n}：只在一边有")
        continue
    problems, kinds = [], Counter()
    if n == "manifest.json":
        count = check_private_manifest(B, problems)
        what = f"不逐项比；本身核对：outputs 列了 {count} 个文件，摘要都相符，版本和公开 manifest 相同，not_refreshed 是空的"
    elif n.endswith((".yaml", ".json")):
        load = json.loads if n.endswith(".json") else yaml.safe_load
        ca, cb = load(read(a)), load(read(b))
        CURRENT.clear()
        CURRENT.update(cb)
        for path, kind, x, y in walk(ca, cb):
            c = classify(n, path, kind, x, y)
            if c:
                for k in c:
                    kinds[k] += 1
            else:
                problems.append(f"{n}：{path} {kind} {json.dumps(x, ensure_ascii=False)[:80]} → {json.dumps(y, ensure_ascii=False)[:80]}")
        if n.startswith("mihomo"):
            want = len(cb.get("proxy-providers") or {})
            if kinds["订阅加 override.udp"] != want or not want:
                problems.append(f"{n}：加了 override.udp 的订阅 {kinds['订阅加 override.udp']} 个，配置里的订阅 {want} 个")
            if kinds["规则最后加 MATCH,REJECT"] != 1:
                problems.append(f"{n}：规则最后没有照预期多一条 MATCH,REJECT")
            if kinds["nameserver-policy 加 bun.com、dhi.io"] != 2:
                problems.append(f"{n}：nameserver-policy 没有照预期多 +.bun.com、+.dhi.io 两项")
        if not kinds["规则加 bun.com、dhi.io"] and n.startswith(("mihomo", "stash", "sing-box")):
            problems.append(f"{n}：没有看到 bun.com、dhi.io 两条新规则")
        hb = read(b)
        if n.endswith(".yaml") and (NEW_SOURCE not in hb or "2026.12.06-1" in hb):    # JSON 没有注释头
            problems.append(f"{n}：文件头的统一源版本不是 {NEW_SOURCE}")
        what = "；".join(f"{k} {v} 处" for k, v in kinds.items()) or "解析以后相同"
    elif n.endswith(".conf"):
        conf_lines(n, a, b, kinds, problems)
        if NEW_SOURCE not in read(b) or "2026.12.06-1" in read(b):
            problems.append(f"{n}：文件头的统一源版本不是 {NEW_SOURCE}")
        what = "去掉注释以后" + ("不同" if problems else f"只多了 bun.com、dhi.io 两条规则")
    else:
        x, y = read(a), read(b)
        lx, ly = bump(x).split("\n"), y.split("\n")
        changed = [(u, v) for u, v in zip(lx, ly) if u != v]
        allowed = [(u, v) for u, v in changed if any(t in u and t in v for t in SAMPLE_CHANGES)]
        if len(lx) != len(ly) or len(allowed) != len(changed):
            problems.append(f"{n}：除了版本号和第 2 条那几个节点的行，应当相同（行数 {len(lx)} → {len(ly)}；"
                            f"不同的行：{[c for c in changed if c not in allowed][:3]}）")
        what = "逐字节相同" if x == y else "除了版本号相同" if not changed else f"除了版本号，{len(allowed)} 行是第 2 条的节点" if not problems else "不同"
    print(f"\n{n}：{what}")
    for x in problems[:8]:
        print("    " + x)
    if len(problems) > 8:
        print(f"    ……共 {len(problems)} 处")
    bad += problems
print()
if bad:
    print(f"不符 {len(bad)} 处（见上）")
    sys.exit(1)
print(f"全部符合：{len(names)} 份私密产物里，只有这一轮有意改的地方不同；私密 manifest 本身核对过")
