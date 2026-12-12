"""r22 第八份送审稿的一次性核对（2026-12-12，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第七份送审稿（06da2b4）
差在哪里？两个工程的生成做法照 handoff/notes/r22_draft7/private_vs_draft6.py（各复制 build.py、generator/、source/，配同一份虚构的
local.yaml、同一个虚构订阅地址、同一批虚构节点——tests/node_samples.yaml 加一个叫“境外DNS”的节点——各跑一次 build.py --singbox-nodes）。

这一稿按使用者 12-12 的决定改了配置（docs/08 第 35 轮），私密产物应当只差下面这几类，别的一个字都不该变：
  1. 版本号：统一源 2026.12.08-1 → 2026.12.12-2，简易版同样；生成器 1.19.0 → 1.21.0（只在 manifest 里）。
     （第一次定稿时是 2026.12.12-1、1.20.0；同一天又定了第 24 项，重新定稿，版本号跟着改）；
  2. 待决第 30 项：四份 mihomo 配置的每个订阅加一行 exclude-type: direct|dns|reject|rematch；
  3. 待决第 27 项：四份 Stash 配置的 dns 段加一行 ipv6: false；
  4. 待决第 25 项：带 Stripe、Intercom、Sift 域名（stripe、intercom、sift、link.com）的行——Claude 组收了这三家、
     广告放行例外和 OpenAI 一节的排除项去向改成 Claude；
  5. 节点分组报告里说 direct 这类条目的那一句（样例节点里没有这种条目时不出现）；
  6. 待决第 24 项：四份 Loon 配置里交给“国内直连”组的规则改成直接写 DIRECT——删掉的一行和新增的一行只差去向这一处、
     而且要成对（旧的一行把去向换成 DIRECT 正好是新的一行），加上“国内直连”组上面新增的一行说明；只许出现在 Loon 配置里。
核对办法：
  - 两边的文件名正好是写死的 24 份（第 34 轮 G7）；
  - 文本配置和报告：旧的一份先把版本号换成新的，两边都去掉行尾的逗号和空白，逐行比；每一行增删都要归到上面某一类，
    第 2 类只许出现在 mihomo 配置、第 3 类只许出现在 Stash 配置、而且只许是新增；第 6 类只许出现在 Loon 配置、删掉的和新增的
    条数相同；归不进去的算不符；
  - sing-box 的 JSON：规则对象里的 domain / domain_suffix / domain_keyword / domain_regex 按“一个值一条”展开（带上这条规则的其余字段），
    字符串列表里去掉带这三家域名的值，然后两边的整份结构要完全相同（Claude 组的例外拆成了单独的一条规则，展开以后看得出没有别的变化）；
  - 结构核对：新的四份 mihomo 配置每个订阅都有 exclude-type、值正好是那四种，旧的都没有；新的四份 Stash 配置 dns.ipv6 是 false、
    没有顶层 ipv6，旧的 dns 段没有 ipv6；新的四份 Loon 配置 [Rule]、[Remote Rule] 里没有一条交给“国内直连”，旧的有，
    “国内直连 = select,DIRECT” 这个组两边都在；
  - 私密 manifest.json：字段名正好是写死的那几个；generator_version、source_version、simple_version 分别是旧值和新值；
    local_yaml_sha256 两边相同；not_refreshed 两边都是空的；source_sha256 和这一稿的公开 manifest 相同；
    outputs 的文件名正好是写死的 22 份、每个摘要和各自目录里的文件相符。
不联网，不读、不写仓库里的 source/local.yaml。
用法：python3 -B handoff/notes/r22_draft8/private_vs_draft7.py <第七份送审稿的工程目录> <当前工程目录> <临时输出目录>"""
import difflib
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
OLD_V, NEW_V = "2026.12.08-1", "2026.12.12-2"
OLD_GEN_V, NEW_GEN_V = "1.19.0", "1.21.0"
OLD_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(old, "build.py"), encoding="utf-8").read(), re.M).group(1)
NEW_GEN = re.search(r'^GENERATOR_VERSION = "([^"]+)"', open(os.path.join(new, "build.py"), encoding="utf-8").read(), re.M).group(1)
if (OLD_GEN, NEW_GEN) != (OLD_GEN_V, NEW_GEN_V):
    sys.exit(f"第七份送审稿的生成器版本应当是 {OLD_GEN_V}、这一稿是 {NEW_GEN_V}，这里是 {OLD_GEN} / {NEW_GEN}：给的目录不对？")
EXCLUDE_LINE = "exclude-type: direct|dns|reject|rematch"
VENDOR = re.compile(r"stripe|intercom|sift|(^|[^a-z0-9-])link\.com")
DOMAIN_KEYS = ("domain", "domain_suffix", "domain_keyword", "domain_regex")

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
for label, root in (("第七份送审稿", old), ("当前", new)):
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


def norm_lines(text):
    return [ln.rstrip().rstrip(",") for ln in text.split("\n")]


LOON24_NOTE = "# Loon 上国内的规则直接写 DIRECT、不指向这个组"


def as_domestic_group(line):
    """Loon 的一行规则：去向是 DIRECT 的，换回“国内直连”（第 24 项以前的写法）；不是这种行返回 None。"""
    if "policy=DIRECT" in line:
        return line.replace("policy=DIRECT", "policy=国内直连", 1)
    parts = line.split(",")
    if len(parts) > 2 and not line.startswith("#") and parts[0] != "FINAL" and parts[2].strip() == "DIRECT":
        return ",".join(parts[:2] + ["国内直连"] + parts[3:])
    return None


def classify(name, sign, line, old_set=frozenset(), new_set=frozenset()):
    """old_set / new_set：两边去掉行尾以后的全部行，用来认第 24 项成对的那两行。"""
    s = line.strip()
    if VENDOR.search(s):
        return "Claude 三家（第 25 项）"
    if name.startswith("loon"):
        if sign == "+" and as_domestic_group(line) in old_set:
            return "Loon 国内去向改 DIRECT（第 24 项）"
        if sign == "-" and any(as_domestic_group(x) == line for x in new_set if "DIRECT" in x):
            return "Loon 国内去向改 DIRECT（第 24 项）"
        if sign == "+" and s.startswith(LOON24_NOTE):
            return "Loon 组说明（第 24 项）"
    if name.startswith("mihomo-") and sign == "+" and s == EXCLUDE_LINE:
        return "exclude-type（第 30 项）"
    if name.startswith("stash") and sign == "+" and s == "ipv6: false":
        return "dns.ipv6（第 27 项）"
    if name == "节点分组报告.txt" and ("exclude-type" in s or "地区组只按名字筛" in s):
        return "报告说法（第 30 项）"
    return None


def canon(x):
    """sing-box 的 JSON：规则对象按“一个值一条”展开，字符串列表去掉三家的域名。"""
    if isinstance(x, list):
        outl = []
        for v in x:
            if isinstance(v, str) and VENDOR.search(v):
                continue
            c = canon(v)
            if isinstance(c, dict) and "__atoms__" in c:
                outl.extend(c["__atoms__"])
            else:
                outl.append(c)
        return outl
    if isinstance(x, dict):
        if any(k in x for k in DOMAIN_KEYS):
            rest = {k: canon(v) for k, v in x.items() if k not in DOMAIN_KEYS}
            atoms = [{"field": k, "value": v, "rest": rest} for k in x if k in DOMAIN_KEYS for v in x[k]
                     if not (isinstance(v, str) and VENDOR.search(v))]
            return {"__atoms__": atoms}
        return {k: canon(v) for k, v in x.items()}
    return x


def first_diff(a, b, path="$"):
    if type(a) is not type(b):
        return f"{path}：类型不同"
    if isinstance(a, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                return f"{path}.{k}：只有一边有"
            d = first_diff(a[k], b[k], f"{path}.{k}")
            if d:
                return d
        return None
    if isinstance(a, list):
        for i, (u, v) in enumerate(zip(a, b)):
            d = first_diff(u, v, f"{path}[{i}]")
            if d:
                return d
        return f"{path}：长度 {len(a)} / {len(b)}" if len(a) != len(b) else None
    return None if a == b else f"{path}：{a!r} / {b!r}"


def selftest():
    """先拿几个造出来的例子确认核对办法本身：拆分规则不算变化；改了别的去向、多了别的域名、在不该出现的文件里出现那两行都要查得出来。"""
    a = {"route": {"rules": [{"domain_suffix": ["x.com", "app.link"], "domain": ["m.stripe.network", "challenges.cloudflare.com"],
                              "outbound": "国外默认"}]}}
    b = {"route": {"rules": [{"domain_suffix": ["x.com", "app.link"], "outbound": "国外默认"},
                             {"domain": ["m.stripe.network"], "outbound": "Claude"},
                             {"domain": ["challenges.cloudflare.com"], "outbound": "国外默认"}]}}
    c = json.loads(json.dumps(b))
    c["route"]["rules"][2]["outbound"] = "Claude"
    d = json.loads(json.dumps(b))
    d["route"]["rules"][0]["domain_suffix"].append("blink.com")
    checks = [
        ("拆成单独的一条规则不算变化", first_diff(canon(a), canon(b)) is None),
        ("别的域名去向变了要查得出来", first_diff(canon(a), canon(c)) is not None),
        ("多了 blink.com 要查得出来（不算 link.com）", first_diff(canon(a), canon(d)) is not None),
        ("普通的一行归不进任何一类", classify("loon.conf", "+", "DOMAIN-SUFFIX,example.com,Claude") is None),
        ("Loon 里出现 exclude-type 归不进任何一类", classify("loon.conf", "+", "    " + EXCLUDE_LINE) is None),
        ("Stash 删掉 ipv6: false 归不进任何一类", classify("stash.yaml", "-", "  ipv6: false") is None),
        ("mihomo 新增 exclude-type 归到第 30 项", classify("mihomo-core.yaml", "+", "    " + EXCLUDE_LINE) == "exclude-type（第 30 项）"),
        ("Loon 成对的国内直连 → DIRECT 归到第 24 项（删掉的那行）",
         classify("loon.conf", "-", "DOMAIN-SUFFIX,jd.com,国内直连", {"DOMAIN-SUFFIX,jd.com,国内直连"}, {"DOMAIN-SUFFIX,jd.com,DIRECT"})
         == "Loon 国内去向改 DIRECT（第 24 项）"),
        ("Loon 成对的国内直连 → DIRECT 归到第 24 项（新增的那行，远程规则）",
         classify("loon-strict.conf", "+", "https://x.invalid/a.list, policy=DIRECT, tag=甲, enabled=true",
                  {"https://x.invalid/a.list, policy=国内直连, tag=甲, enabled=true"}) == "Loon 国内去向改 DIRECT（第 24 项）"),
        ("Loon 新出现、旧版没有对应国内直连行的 DIRECT 规则归不进任何一类",
         classify("loon.conf", "+", "DOMAIN-SUFFIX,corp.example.com,DIRECT", {"DOMAIN-SUFFIX,jd.com,国内直连"}) is None),
        ("Loon 改成别的去向（不是 DIRECT）归不进任何一类",
         classify("loon.conf", "+", "DOMAIN-SUFFIX,jd.com,国外默认", {"DOMAIN-SUFFIX,jd.com,国内直连"}) is None),
        ("mihomo 里同样的改动归不进任何一类（第 24 项只改 Loon）",
         classify("mihomo-core.yaml", "+", "  - DOMAIN-SUFFIX,jd.com,DIRECT", {"  - DOMAIN-SUFFIX,jd.com,国内直连"}) is None),
    ]
    for name, ok in checks:
        print(f"  自检 {'通过' if ok else '不通过'}：{name}")
    return all(ok for _, ok in checks)


if not selftest():
    sys.exit("核对办法自检不通过，不往下比")


A, B = res["第七份送审稿"], res["当前"]
bad = []
for label, d in (("第七份送审稿", A), ("当前", B)):
    got = sorted(os.listdir(os.path.join(d, "private")))
    if got != EXPECTED:
        bad.append(f"{label}的私密产物不是写死的 {len(EXPECTED)} 份：少了 {sorted(set(EXPECTED) - set(got))}，"
                   f"多了 {sorted(set(got) - set(EXPECTED))}")
print(f"私密产物应当是 {len(EXPECTED)} 份：" + "、".join(EXPECTED))
totals = {}
for n in EXPECTED:
    a, b = os.path.join(A, "private", n), os.path.join(B, "private", n)
    if n == "manifest.json" or not (os.path.exists(a) and os.path.exists(b)):
        continue
    ta = open(a, encoding="utf-8").read().replace(OLD_V, NEW_V)
    tb = open(b, encoding="utf-8").read()
    if n.endswith(".json"):
        ca, cb = canon(json.loads(ta)), canon(json.loads(tb))
        d = first_diff(ca, cb)
        print(f"  {n}：去掉三家的域名、规则按值展开以后" + ("相同" if d is None else f"不同（{d}）"))
        if d is not None:
            bad.append(f"{n}：去掉三家的域名以后仍不同：{d}")
        continue
    cnt, unexplained = {}, []
    la, lb = norm_lines(ta), norm_lines(tb)
    sa, sb = frozenset(la), frozenset(lb)
    signs = {}
    for ln in difflib.unified_diff(la, lb, lineterm="", n=0):
        if ln.startswith(("---", "+++", "@@")):
            continue
        cat = classify(n, ln[0], ln[1:], sa, sb)
        if cat == "Loon 国内去向改 DIRECT（第 24 项）":
            signs[ln[0]] = signs.get(ln[0], 0) + 1
        if cat is None:
            unexplained.append(ln)
        else:
            cnt[cat] = cnt.get(cat, 0) + 1
            totals[cat] = totals.get(cat, 0) + 1
    print(f"  {n}：" + ("、".join(f"{k} {v} 行" for k, v in sorted(cnt.items())) or "除版本号以外相同")
          + (f"；归不进任何一类的 {len(unexplained)} 行" if unexplained else ""))
    if unexplained:
        bad.append(f"{n}：有 {len(unexplained)} 行增删归不进这一稿有意改的几类，例如：" + " | ".join(unexplained[:5]))
    if n.startswith("mihomo-"):
        pa, pb = (yaml.safe_load(t).get("proxy-providers") or {} for t in (ta, tb))
        if not pb or any(not isinstance(v, dict) or v.get("exclude-type") != "direct|dns|reject|rematch" for v in pb.values()):
            bad.append(f"{n}：这一稿的订阅不是每个都写了 exclude-type: direct|dns|reject|rematch")
        if any(isinstance(v, dict) and "exclude-type" in v for v in pa.values()):
            bad.append(f"{n}：第七份送审稿的订阅已经有 exclude-type？")
        if cnt.get("exclude-type（第 30 项）", 0) != len(pb):
            bad.append(f"{n}：新增的 exclude-type 行数和订阅数对不上")
    if n.startswith("loon"):
        if signs.get("-", 0) != signs.get("+", 0) or not signs.get("+"):
            bad.append(f"{n}：第 24 项删掉的 {signs.get('-', 0)} 行和新增的 {signs.get('+', 0)} 行对不上（或者一行都没有）")
        def rule_targets(t):
            sec, outl = None, []
            for x in t.split("\n"):
                x = x.strip()
                if x.startswith("[") and x.endswith("]"):
                    sec = x
                elif x and not x.startswith("#") and sec in ("[Rule]", "[Remote Rule]"):
                    outl.append(x)
            return [x for x in outl if "policy=国内直连" in x or "国内直连" in [p.strip() for p in x.split(",")[1:3]]]
        if rule_targets(tb):
            bad.append(f"{n}：这一稿还有 {len(rule_targets(tb))} 条规则交给“国内直连”组，例如 {rule_targets(tb)[0]}")
        if not rule_targets(ta):
            bad.append(f"{n}：第七份送审稿里没有交给“国内直连”的规则？")
        for label_, t in (("第七份送审稿", ta), ("这一稿", tb)):
            if not re.search(r"^国内直连 = select,DIRECT,", t, re.M):
                bad.append(f"{n}：{label_}里没有“国内直连 = select,DIRECT”这个组")
        if cnt.get("Loon 组说明（第 24 项）", 0) != 1:
            bad.append(f"{n}：“国内直连”组上面新增的说明不是正好一行")
    if n.startswith("stash"):
        ca_, cb_ = yaml.safe_load(ta), yaml.safe_load(tb)
        if (cb_.get("dns") or {}).get("ipv6") is not False or "ipv6" in cb_:
            bad.append(f"{n}：这一稿的 dns.ipv6 不是 false，或者写了顶层 ipv6")
        if "ipv6" in (ca_.get("dns") or {}):
            bad.append(f"{n}：第七份送审稿的 dns 段已经有 ipv6？")
        if cnt.get("dns.ipv6（第 27 项）", 0) != 1:
            bad.append(f"{n}：新增的 ipv6: false 不是正好一行")

ma = json.load(open(os.path.join(A, "private", "manifest.json"), encoding="utf-8"))
mb = json.load(open(os.path.join(B, "private", "manifest.json"), encoding="utf-8"))
pub = json.load(open(os.path.join(B, "manifest.json"), encoding="utf-8"))
for label, m in (("第七份送审稿", ma), ("当前", mb)):
    if sorted(m) != MANIFEST_KEYS:
        bad.append(f"manifest.json（{label}）：字段名不是写死的那 {len(MANIFEST_KEYS)} 个：{sorted(set(m) ^ set(MANIFEST_KEYS))}")
for k, (va, vb) in {"generator_version": (OLD_GEN_V, NEW_GEN_V), "source_version": (OLD_V, NEW_V),
                    "simple_version": (OLD_V, NEW_V)}.items():
    if (ma.get(k), mb.get(k)) != (va, vb):
        bad.append(f"manifest.json：{k} 应当是 {va} → {vb}，这里是 {ma.get(k)} → {mb.get(k)}")
if ma.get("local_yaml_sha256") != mb.get("local_yaml_sha256"):
    bad.append("manifest.json：local_yaml_sha256 两边不同（用的是同一份虚构的 local.yaml）")
if mb.get("source_sha256") != pub.get("source_sha256"):
    bad.append("manifest.json：source_sha256 和公开 manifest 不同")
if ma.get("not_refreshed") != {} or mb.get("not_refreshed") != {}:
    bad.append("manifest.json：not_refreshed 应当两边都是空的")
for label, m, d in (("第七份送审稿", ma, A), ("当前", mb, B)):
    outs = m.get("outputs") or {}
    if sorted(outs) != OUTPUTS:
        bad.append(f"manifest.json（{label}）：outputs 的文件名不是写死的 {len(OUTPUTS)} 份")
    for f, digest in outs.items():
        p = os.path.join(d, "private", f)
        if not os.path.exists(p) or digest != sha(p):
            bad.append(f"manifest.json（{label}）：outputs 里 {f} 的摘要和文件不符")
print("  manifest.json：" + ("版本号是旧值和新值，其余字段相符，outputs 的摘要和文件相符"
                             if not [x for x in bad if x.startswith("manifest.json")] else "有不符"))
print("各类合计：" + "、".join(f"{k} {v} 行" for k, v in sorted(totals.items())))
if bad:
    print("不符：")
    for x in bad:
        print("  " + x)
    sys.exit(1)
print(f"全部符合：{len(EXPECTED)} 份私密产物，相对第七份送审稿只差这一稿有意改的几类")
