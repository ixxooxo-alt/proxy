"""r22 第三份送审稿的一次性核对（2026-12-06，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第二份送审稿（3d3d17b）
只变了这一轮有意改的地方吗？做法和 handoff/notes/r22b_private_vs_r22draft.py 相同（两个工程各复制 build.py、generator/、source/，配同一份
虚构的 local.yaml、同一个虚构订阅地址、同一批虚构节点——这一版的 tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次
build.py --singbox-nodes，比 dist/private/ 里的每一份文件）。允许的差别（别的差别都算不符，退出码非 0）：
  1. 查节点服务器域名用的 DNS（使用者 2026-12-06 定的：只用 223.5.5.5、119.29.29.29 这组普通 DNS）：mihomo 的 proxy-server-nameserver
     从两个加密 DNS 换成这两个；Stash 新加同样的 proxy-server-nameserver；Loon 订阅行末尾加 server-dns；sing-box 新加 dns-node
     （udp，223.5.5.5），服务器写域名的节点出站都加 domain_resolver: dns-node；
  2. Apple AI（使用者 2026-12-06 定的）：成员最前面加“国内直连”（sing-box 的默认从“美国”改成“国内直连”），其余成员和顺序不变；
     mihomo 的 nameserver-policy 去掉 Apple AI 的 17 个名字（默认直连的组不进“走代理组的产品域名”那一层，和 Apple 组一样）；
  3. Apple Push（使用者 2026-12-06 定的）：直连那一项从 DIRECT（QX 是 direct）换成“国内直连”，位置不变（sing-box 的默认跟着换）；
  4. 节点按名称分地区的筛选正则（GPT 审核 r22 第二份送审稿 A05：“港德 / 港英 / 港法 / 港欧 / 港歐”回到国名一级）——只有含正则写法的那几处；
  5. Stash 简易版的“国外默认”：include-all 换成 use 引用订阅（GPT 真机测试：Stash 5.0.0 上七个地区不见了）；
  6. 文字报告里的版本号（统一源 2026.11.20-1 → 2026.12.06-1、生成器 1.14.0 → 1.15.0、简易版 2026.10.31-2 → 2026.12.06-1）；
     .conf 的注释行不比（版本号、说明文字都在注释里）；
  7. 私密 manifest.json 不逐项比，另外核对它本身（outputs、摘要、版本、not_refreshed 是空的）。
这一轮别的改动（SFA 转换器对坏写法只跳过一个节点、按端的固定直连、Claude 组规则的 nature 标注……）在这批样例和这份 local.yaml 上
不该产生差别。不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B r22c_private_vs_draft2.py <第二份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import hashlib
import ipaddress
import json
import os
import shutil
import subprocess
import sys
from collections import Counter

import yaml

old, new, out = (os.path.abspath(x) for x in sys.argv[1:4])
VERSIONS = [("2026.11.20-1", "2026.12.06-1"), ("1.14.0", "1.15.0"), ("2026.10.31-2", "2026.12.06-1")]
NODE_DNS = ["223.5.5.5", "119.29.29.29"]
OLD_NODE_DNS = ["https://223.5.5.5/dns-query", "https://1.12.12.12/dns-query"]     # 第二份送审稿 mihomo 的 proxy-server-nameserver
DNS_NODE = {"type": "udp", "tag": "dns-node", "server": "223.5.5.5"}
LOON_SERVER_DNS = ', server-dns="223.5.5.5,119.29.29.29"'
# 第 2 条：Apple AI 的 17 个名字（source/services/apple.yaml 里 Apple AI 组的规则）
APPLE_AI_NAMES = {"+.apple-relay.apple.com", "+.apple-relay.cloudflare.com", "+.apple-relay.fastly-edge.com",
                  "+.apple-relay.mask.apple-dns.net", "+.applesiri.cn", "+.cp4.cloudflare.com", "+.gspe1-ssl.ls.apple.com",
                  "+.mask-h2.icloud.com", "+.mask.icloud.com", "+.siri.apple.com", "+.siri.com", "+.smoot.apple.com",
                  "guzzoni.apple.com", "mask-api.fe.apple-dns.net", "mask-api.icloud.com", "mask-t.apple-dns.net",
                  "mask.apple-dns.net"}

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
for label, root in (("第二份送审稿", old), ("当前", new)):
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


def is_ip(s):
    try:
        ipaddress.ip_address(s)
        return True
    except ValueError:
        return False


def classify(n, path, kind, a, b):
    """这一处差别属于上面哪一条；不属于任何一条时返回 None。"""
    members = (".proxies", ".outbounds")
    if path == ".dns.proxy-server-nameserver":
        if (kind == "列表" and a == OLD_NODE_DNS and b == NODE_DNS) or (kind == "新增键" and b == NODE_DNS and n.startswith("stash")):
            return "节点 DNS"
    if path == ".dns.servers[dns-node]" and kind == "新增项" and b == DNS_NODE:
        return "节点 DNS"
    if path.startswith(".outbounds[") and path.endswith("].domain_resolver") and kind == "新增键" and b == "dns-node":
        return "节点 DNS（出站）"
    if path.startswith(".proxy-groups[Apple AI]") or path.startswith(".outbounds[Apple AI]"):
        if path.endswith(members) and kind == "列表" and b == ["国内直连"] + a:
            return "Apple AI"
        if path.endswith(".default") and (a, b) == ("美国", "国内直连"):
            return "Apple AI"
    if path.startswith(".proxy-groups[Apple Push]") or path.startswith(".outbounds[Apple Push]"):
        if path.endswith(members) and kind == "列表" and "DIRECT" in a and b == ["国内直连" if x == "DIRECT" else x for x in a]:
            return "Apple Push"
        if path.endswith(".default") and (a, b) == ("DIRECT", "国内直连"):
            return "Apple Push"
    if path.startswith(".dns.nameserver-policy.") and kind == "去掉键" and n.startswith("mihomo") \
            and path[len(".dns.nameserver-policy."):] in APPLE_AI_NAMES:
        return "Apple AI 不再进境外 DNS 那一层"
    if path.endswith(".filter") and kind == "改了" and "(?" in str(a) and "(?" in str(b):
        return "地区筛选正则"
    if n.startswith("stash-simple") and path.startswith(".proxy-groups[国外默认]"):
        if (path.endswith(".include-all") and kind == "去掉键" and a is True) or (path.endswith(".use") and kind == "新增键" and b == ["订阅1"]):
            return "Stash 国外默认"
    return None


def check_singbox_resolvers(conf, n, problems):
    """第 1 条的另一半：新配置里服务器写域名的节点出站，每一个都有 domain_resolver: dns-node；写 IP 的不该有。"""
    count = 0
    for o in conf["outbounds"]:
        if "server" not in o:
            continue
        want = None if is_ip(o["server"]) else "dns-node"
        if o.get("domain_resolver") != want:
            problems.append(f"{n}：{o['tag']} 的 domain_resolver 是 {o.get('domain_resolver')!r}，应当是 {want!r}")
        count += want is not None
    return count


def conf_lines(n, a, b, kinds, problems):
    """Loon / QX：不看注释行，逐行配对。改了的行要属于上面某一条。"""
    la = [x for x in read(a).split("\n") if not x.lstrip().startswith("#")]
    lb = [x for x in read(b).split("\n") if not x.lstrip().startswith("#")]
    if len(la) != len(lb):
        problems.append(f"{n}：去掉注释以后行数不同（{len(la)} → {len(lb)}）")
        return
    for x, y in zip(la, lb):
        if x == y:
            continue
        if "(?" in x and "(?" in y and x.split("(?", 1)[0] == y.split("(?", 1)[0]:
            kinds["地区筛选正则"] += 1
        elif n.startswith("loon") and x.startswith("订阅1 = ") and y == x + LOON_SERVER_DNS:
            kinds["节点 DNS（订阅行的 server-dns）"] += 1
        elif x.startswith(("Apple AI = select,", "static=Apple AI, ")) and \
                y == x.replace("select,", "select,国内直连,", 1).replace("static=Apple AI, ", "static=Apple AI, 国内直连, ", 1):
            kinds["Apple AI"] += 1
        elif x.startswith(("Apple Push = select,DIRECT,", "static=Apple Push, direct, ")) and \
                y == x.replace("select,DIRECT,", "select,国内直连,", 1).replace("static=Apple Push, direct, ", "static=Apple Push, 国内直连, ", 1):
            kinds["Apple Push"] += 1
        else:
            problems.append(f"{n}：{x[:90]!r} → {y[:90]!r}")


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


A, B = res["第二份送审稿"], res["当前"]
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
        for path, kind, x, y in walk(ca, cb):
            c = classify(n, path, kind, x, y)
            if c:
                kinds[c] += 1
            else:
                problems.append(f"{n}：{path} {kind} {json.dumps(x, ensure_ascii=False)[:80]} → {json.dumps(y, ensure_ascii=False)[:80]}")
        if n.startswith("mihomo") and kinds["Apple AI 不再进境外 DNS 那一层"] != len(APPLE_AI_NAMES):
            problems.append(f"{n}：nameserver-policy 去掉的 Apple AI 名字是 {kinds['Apple AI 不再进境外 DNS 那一层']} 个，应当是 {len(APPLE_AI_NAMES)} 个")
        if n.startswith("sing-box-"):
            want = check_singbox_resolvers(cb, n, problems)
            if kinds["节点 DNS（出站）"] != want:
                problems.append(f"{n}：新加 domain_resolver 的出站 {kinds['节点 DNS（出站）']} 个，写域名的节点出站 {want} 个")
        for k in ("Apple AI", "Apple Push"):
            if not kinds[k]:
                problems.append(f"{n}：没有看到 {k} 的改动")
        if not (kinds["节点 DNS"] or kinds["节点 DNS（出站）"]):
            problems.append(f"{n}：没有看到节点 DNS 的改动")
        hb = read(b)
        if n.endswith(".yaml") and ("2026.12.06-1" not in hb or "2026.11.20-1" in hb):    # JSON 没有注释头
            problems.append(f"{n}：文件头的统一源版本不是 2026.12.06-1")
        what = "；".join(f"{k} {v} 处" for k, v in kinds.items()) or "解析以后相同"
    elif n.endswith(".conf"):
        conf_lines(n, a, b, kinds, problems)
        for k in ("Apple AI", "Apple Push"):
            if kinds[k] != 1:
                problems.append(f"{n}：{k} 那一行改了 {kinds[k]} 次，应当是 1 次")
        if n.startswith("loon") and kinds["节点 DNS（订阅行的 server-dns）"] != 1:
            problems.append(f"{n}：订阅行没有照预期加 server-dns")
        if "2026.12.06-1" not in read(b) or "2026.11.20-1" in read(b):
            problems.append(f"{n}：文件头的统一源版本不是 2026.12.06-1")
        what = "去掉注释以后：" + ("；".join(f"{k} {v} 行" for k, v in kinds.items()) or "相同")
    else:
        x, y = read(a), read(b)
        same = bump(x) == y
        if not same:
            problems.append(f"{n}：除了版本号应当相同")
        what = "逐字节相同" if x == y else "除了版本号相同" if same else "不同"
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
