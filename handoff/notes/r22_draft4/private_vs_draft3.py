"""r22 第四份送审稿的一次性核对（2026-12-07，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第三份送审稿（ff735b4）
只变了这一轮有意改的地方吗？做法照 handoff/notes/r22c_private_vs_draft2.py（两个工程各复制 build.py、generator/、source/，配同一份
虚构的 local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次
build.py --singbox-nodes，比 dist/private/ 里的每一份文件）。允许的差别（别的差别都算不符，退出码非 0）：
  1. mihomo 的 UDP（第 28 轮第一部分第 1 条；写法是使用者 2026-12-08 选的，docs/00）：每个订阅（proxy-providers）新加
     override: {override-expr: [白名单]}（只给 ss / vmess / vless / trojan 里没写 udp 的节点补 udp: true）；每条交给非内置出口的
     规则（不是 MATCH，出口不是 DIRECT / REJECT / REJECT-DROP）后面紧跟一条 AND,((NETWORK,UDP),(同样的条件)),REJECT；
     规则最后多一条 MATCH,REJECT。这里把守卫逐条和前一条规则对上、去掉，剩下的再和第三份送审稿比；
  2. SFA 的节点转换（第 28 轮第一部分第 4 条和第二部分，2026-12-08 的十处小修改第 4、5、7 处）：只限下面 SAMPLE_CHANGES 里
     逐个写明的节点和字段；节点转换报告（文字）只允许这些节点的那几行变；
  5. 规则（第 28 轮第二部分；Bun 的归属是使用者 2026-12-08 选的 ②）：`dhi.io` 加进“开发下载”，`bun.com` 加进“Claude”，
     `bun.sh` 从“开发下载”挪到“Claude”——各端规则里去掉这三个域名的规则以后其余不变，这三个域名的规则正好是新的归属；
     mihomo 的 nameserver-policy 多 +.bun.com、+.dhi.io，值和 +.bun.sh 相同（走代理组的产品域名问境外 DNS）；
     sing-box 的路由规则、“走代理组的产品域名”规则集里，去掉这三个域名以后其余不变，这三个域名各自只进新的组；
  3. 文字报告和文件头里的版本号（统一源、简易版 2026.12.06-1 → 现在 project.yaml 里写的，生成器 1.15.0 → 现在 build.py 里写的）；
     .conf 的注释行不比；
  4. 私密 manifest.json 不逐项比，另外核对它本身（outputs、摘要、版本、not_refreshed 是空的）。
这一轮别的改动（同范围冲突、按端的广告例外、嵌套的服务文件、报错不回显、私密目录权限……）在这批样例和这份 local.yaml 上不该产生差别。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft4/private_vs_draft3.py <第三份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from collections import Counter

import yaml

old, new, out = (os.path.abspath(x) for x in sys.argv[1:4])
_proj = yaml.safe_load(open(os.path.join(new, "source", "project.yaml"), encoding="utf-8"))
NEW_SOURCE = str(_proj["project"]["source_version"])
NEW_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(new, "build.py"), encoding="utf-8").read(), re.M).group(1)
VERSIONS = [("2026.12.06-1", NEW_SOURCE), ("1.15.0", NEW_GEN)]
OLD_DOMAINS = {"bun.sh": "开发下载"}                                   # 第 5 条：第三份送审稿里这几个域名的组
NEW_DOMAINS = {"bun.sh": "Claude", "bun.com": "Claude", "dhi.io": "开发下载"}   # 现在应有的组
UDP_EXPR = ('(select((.type == "ss" or .type == "vmess" or .type == "vless" or .type == "trojan") '
            'and (has("udp") | not)) | .udp) = true')                  # 第 1 条，照 docs/02 抄写，不从生成器取
BUILTIN = ("DIRECT", "REJECT", "REJECT-DROP")
GUARD = re.compile(r"AND,\(\(NETWORK,UDP\),\(([^()]+)\)\),REJECT")
SAMPLE_CHANGES = {}   # 第 2 条：节点名 → 允许变的字段（这批样例里没有 Trojan h2、不带 TLS 的 h2、心跳 ≤ 0 的 TUIC，预计没有）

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


def domain_rule(x):
    """这条规则是不是第 5 条那三个域名的（Loon / Stash / mihomo 是“类型,域名,组”，Quantumult X 是“类型, 域名, 组”）：
    是就返回 (域名, 组)，不是返回 None。"""
    parts = [y.strip() for y in x.split(",")]
    if len(parts) >= 3 and parts[1] in NEW_DOMAINS:
        return parts[1], parts[2]
    return None


def split_domains(lines, want, label, problems):
    """去掉第 5 条那三个域名的规则，核对它们正好是 want（{域名: 组}，每个一条）；返回剩下的规则。"""
    hits = [domain_rule(x) for x in lines]
    got = [h for h in hits if h]
    if sorted(got) != sorted(want.items()):
        problems.append(f"{label}：bun.sh、bun.com、dhi.io 的规则是 {sorted(got)}，应当是 {sorted(want.items())}")
    return [x for x, h in zip(lines, hits) if not h], len(got)


def strip_guards(rules, label, problems):
    """第 1 条：每条守卫要紧跟在条件相同的规则后面；每条交给非内置出口的规则后面都要有守卫；最后两条是 MATCH,国外默认、MATCH,REJECT。
    返回去掉守卫和最后那条 MATCH,REJECT 以后的规则、守卫的条数。"""
    rest, guards = [], 0
    for i, x in enumerate(rules):
        m = GUARD.fullmatch(x)
        if m:
            guards += 1
            prev = rules[i - 1].split(",") if i else []
            nr = bool(prev) and prev[-1] == "no-resolve"
            cond = prev[:-1] if nr else prev
            if len(cond) != 3 or m.group(1) != ",".join(cond[:2] + (["no-resolve"] if nr else [])):
                problems.append(f"{label}：守卫 {x} 和前一条规则 {rules[i - 1] if i else '（没有）'} 的条件对不上")
            continue
        parts = x.split(",")
        if parts[-1] == "no-resolve":
            parts = parts[:-1]
        if parts[0] != "MATCH" and parts[-1] not in BUILTIN and not (i + 1 < len(rules) and GUARD.fullmatch(rules[i + 1])):
            problems.append(f"{label}：交给 {parts[-1]} 的规则 {x} 后面没有 UDP 守卫")
        rest.append(x)
    if rest[-2:] != ["MATCH,国外默认", "MATCH,REJECT"]:
        problems.append(f"{label}：规则最后两条应当是 MATCH,国外默认、MATCH,REJECT，实际 {rest[-2:]}")
    else:
        rest = rest[:-1]
    return rest, guards


def singbox_domains(cfg, label, problems):
    """sing-box：第 5 条那三个域名各自只出现在交给新组的路由规则里。"""
    for d, want in NEW_DOMAINS.items():
        outs = sorted({r.get("outbound") for r in cfg["route"]["rules"] if d in (r.get("domain_suffix") or []) + (r.get("domain") or [])})
        if outs != [want]:
            problems.append(f"{label}：路由规则里 {d} 交给 {outs}，应当只交给 {want}")


def classify(n, path, kind, a, b):
    """这一处差别属于上面哪一条；不属于任何一条时返回 None。规则列表（.rules）在主循环里另外比，不走这里。"""
    if kind == "列表" and n.startswith("sing-box"):
        def drop(xs):
            return [x for x in xs if x not in NEW_DOMAINS]
        if drop(a) == drop(b):
            return ["sing-box 的域名列表里 bun.sh、bun.com、dhi.io 换了组"]
    if n.startswith("mihomo") and kind == "新增键" and path in (".dns.nameserver-policy.+.bun.com", ".dns.nameserver-policy.+.dhi.io") \
            and b == CURRENT["dns"]["nameserver-policy"].get("+.bun.sh"):
        return ["nameserver-policy 加 bun.com、dhi.io"]
    if n.startswith("mihomo") and path.startswith(".proxy-providers.") and path.endswith(".override") and kind == "新增键" \
            and b == {"override-expr": [UDP_EXPR]}:
        return ["订阅加 override-expr 白名单"]
    for tag, fields in SAMPLE_CHANGES.items():
        if path.startswith(f".outbounds[{tag}].") and path.split("].", 1)[1] in fields:
            return [f"SFA 节点 {tag}"]
    return None


def conf_lines(n, a, b, kinds, problems):
    """Loon / QX：不看注释行，逐行比；去掉第 5 条那三个域名的规则以后应当相同。"""
    la, _ = split_domains([x for x in read(a).split("\n") if not x.lstrip().startswith("#")], OLD_DOMAINS, n + "（第三份送审稿）", problems)
    lb, k = split_domains([x for x in read(b).split("\n") if not x.lstrip().startswith("#")], NEW_DOMAINS, n, problems)
    kinds["bun.sh、bun.com、dhi.io 的规则"] += k
    if la != lb:
        diff = [(x, y) for x, y in zip(la, lb) if x != y][:3]
        problems.append(f"{n}：去掉注释和那三个域名的规则以后不同（{len(la)} → {len(lb)} 行）：{diff}")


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
        if isinstance(ca, dict) and "rules" in ca:          # mihomo、Stash：规则列表单独比
            ra, _ = split_domains(ca.pop("rules"), OLD_DOMAINS, n + "（第三份送审稿）", problems)
            rb = cb.pop("rules")
            if n.startswith("mihomo"):
                rb, g = strip_guards(rb, n, problems)
                kinds["UDP 守卫"] += g
                kinds["规则最后加 MATCH,REJECT"] += 1
            rb, k = split_domains(rb, NEW_DOMAINS, n, problems)
            kinds["bun.sh、bun.com、dhi.io 的规则"] += k
            if ra != rb:
                diff = [(x, y) for x, y in zip(ra, rb) if x != y][:3]
                problems.append(f"{n}：规则去掉守卫和那三个域名以后不同（{len(ra)} → {len(rb)} 条）：{diff}")
        if n.startswith("sing-box"):
            singbox_domains(cb, n, problems)
        for path, kind, x, y in walk(ca, cb):
            c = classify(n, path, kind, x, y)
            if c:
                for k in c:
                    kinds[k] += 1
            else:
                problems.append(f"{n}：{path} {kind} {json.dumps(x, ensure_ascii=False)[:80]} → {json.dumps(y, ensure_ascii=False)[:80]}")
        if n.startswith("mihomo"):
            want = len(cb.get("proxy-providers") or {})
            if kinds["订阅加 override-expr 白名单"] != want or not want:
                problems.append(f"{n}：加了 override-expr 白名单的订阅 {kinds['订阅加 override-expr 白名单']} 个，配置里的订阅 {want} 个")
            if not kinds["UDP 守卫"]:
                problems.append(f"{n}：没有 UDP 守卫")
            if kinds["nameserver-policy 加 bun.com、dhi.io"] != 2:
                problems.append(f"{n}：nameserver-policy 没有照预期多 +.bun.com、+.dhi.io 两项")
        hb = read(b)
        if n.endswith(".yaml") and (NEW_SOURCE not in hb or "2026.12.06-1" in hb):    # JSON 没有注释头
            problems.append(f"{n}：文件头的统一源版本不是 {NEW_SOURCE}")
        what = "；".join(f"{k} {v} 处" for k, v in kinds.items()) or "解析以后相同"
    elif n.endswith(".conf"):
        conf_lines(n, a, b, kinds, problems)
        if NEW_SOURCE not in read(b) or "2026.12.06-1" in read(b):
            problems.append(f"{n}：文件头的统一源版本不是 {NEW_SOURCE}")
        what = "去掉注释以后" + ("不同" if problems else "只有 bun.sh、bun.com、dhi.io 的规则不同（照新的归属）")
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
