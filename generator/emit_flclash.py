"""FlClash 用的扩展脚本（2026-12-22，使用者用的是 FlClash 0.9.7）：机场的订阅直接导入，再挂上这个脚本。

为什么改成脚本：以前的 mihomo-*-profile.yaml 用 proxy-providers 引进订阅，内核只读里面的节点，机场配置里自带的 dns、hosts 都丢了；
使用者的机场要靠这两段才查得到节点地址，导入后大部分节点连不上（问题清单 A1；12 月 4 日的 FlClash 报告里机场原配置 14/15、我们的 0/15）。
FlClash 0.9.7 的脚本由内核运行，拿到的是机场原样的配置（源码 lib/common/recipe.dart、Concord crates/mitm/src/quickjs/profile.rs；
Concord docs/usage.md 的“Making A Profile From A Recipe”），所以能在机场的配置上改：节点和查节点用的 DNS 原样留着，
策略组、规则、查网站用的 DNS 换成我们的——和 YAML 是同一份数据（emit_mihomo 的几个函数），只是按名字挑节点的事由脚本做，
写成明确的名单，不再把几百 KB 的筛选正则交给内核。

文件 = 说明 + 数据（const DATA = {…}：去掉整行的 // 注释就是 JSON，写盘前检查和测试都从这里读）+ 做事的部分（flclash_script.js，两版相同）。"""
from __future__ import annotations

import json
import os
from typing import List

import yaml

from . import backup, emit_mihomo, home as home_mod
from .groups import ALL_LABEL, FOREIGN_DNS_LABEL, GroupSpec, NodeFilter
from .model import Model, Plan
from .regions import MIX_NUMBERS

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "flclash_script.js")
FILL_PAGE = "flclash-fill.html"     # 填开头那几行、换新版时把填过的搬过去的小网页（FlClash 里没有地方能长期存这几行）
# 组上这几项是给“按名字从订阅里筛”用的；脚本写的是明确的名单，不需要
_FILTER_KEYS = ("proxies", "include-all-providers", "filter", "empty-fallback", "exclude-type")
EDITION = {"home": "家宽版", "simple": "简易版"}
# 两个机场同时开（backup.py）：由使用者填进脚本开头的引号里。备用机场的节点由内核按链接下载、加后缀，主机场的由脚本加
AIRPORT_LINES = [
    f'const {backup.NAME}链接 = "";',
    f'const {backup.NAME}名字 = "备用"; // 加在备用机场的节点名后面：台湾 05 家宽·备用',
    'const 主机场名字 = ""; // 加在主机场的节点名后面；空着就不加',
    f'const {backup.NAME}DNS = ""; // 备用机场的配置里 dns: 那一段给节点用的服务器，有几个就用空格隔开；没有就空着',
    f'const {backup.NAME}hosts = ``; // 备用机场的配置里 hosts: 下面那几行，原样粘在两个反引号中间；没有就空着',
]


def _want(m: Model, f: NodeFilter) -> dict:
    """一条节点筛选 → 脚本里的挑法（flclash_script.js 的 picker）。标签的写法见 groups.py、home.py；
    挑出来的和正则筛的一样不一样，写盘前检查和测试拿成千个名字逐组核对。"""
    if f.pinned:
        raise ValueError(f"FlClash 脚本只出公开的两版，没有固定节点这种写法：{f.label}")
    if f.label == ALL_LABEL:
        return {"all": True}
    if f.label == "paypal":
        return {"region": m.special_entries["paypal_fixed"]["region"], "home": True}
    ids = [r["id"] for r in m.regions] + [m.other_region["id"]]
    if f.label in ids:
        return {"region": f.label}
    head, _, tail = f.label.rpartition("-")
    if head in ids and tail in home_mod.tier_ids(m):
        return {"region": head, "sure": True, "tier": tail}
    if head.startswith("u-") and head[2:] in ids and tail in ("all", "home"):
        return {"region": head[2:], "sure": False, **({"home": True} if tail == "home" else {})}
    raise ValueError(f"FlClash 脚本不认识这条节点筛选：{f.label}")


def _members(m: Model, g: GroupSpec) -> list:
    """组的成员：文字是组名或占位节点；{…} 由脚本从机场的节点里按名字挑。先后和 YAML 里排出来的一样：手动层的占位节点
    在 YAML 里靠一条“只选中它名字”的筛选（ph-…-holder）排到位，这里直接写在那个位置。"""
    holder = [f for f in g.tiered if f.label.startswith("ph-")]
    out: list = [] if holder else list(g.members)
    if g.nodes is not None and g.nodes.label == FOREIGN_DNS_LABEL:       # 内部测速组：六个地区里名字只指向一个地区的，按地区排
        out += [{"region": r["id"], "sure": True} for r in m.regions]
    elif g.nodes is not None:
        out.append(_want(m, g.nodes))
    for f in g.tiered:
        out += g.members if f in holder else [_want(m, f)]
    return out


def _group(m: Model, g: GroupSpec) -> dict:
    d = {k: v for k, v in emit_mihomo._group_dict(m, g, True).items() if k not in _FILTER_KEYS}
    return {"name": d.pop("name"), "type": d.pop("type"), "proxies": _members(m, g), **d}


def _regions(m: Model) -> dict:
    """每个地区的正则：wide 名字里有这个地区的；sure 名字只指向这个地区的；numbered 普通节点里编号是 # 的（其他地区只有第一条）。
    前两条脚本自己也用，要 JavaScript 的写法：(?i) 换成 i 标记；字符类外面的 \\- 在 u 模式里不合法，写成 -。numbered 只交给内核。"""
    wide, sure = m.node_regexes(), m.node_regexes_strict()
    out = {k: {"wide": js_regex(v)} for k, v in wide.items()}
    for k, v in sure.items():
        out[k].update(sure=js_regex(v), numbered=home_mod.numbered_regex(m, k, ["#"]))
    return out


def js_regex(rx: str) -> str:
    if not rx.startswith("(?i)") or "(?" + "P" in rx or "(?i)" in rx[4:]:
        raise ValueError(f"节点筛选应以 (?i) 开头，没有别的标记：{rx[:40]!r}")
    out, in_class, i = [], False, 4
    while i < len(rx):
        c = rx[i]
        if c == "\\":
            pair = rx[i:i + 2]
            out.append("-" if pair == "\\-" and not in_class else pair)
            i += 2
            continue
        in_class = c == "[" or (in_class and c != "]")
        out.append(c)
        i += 1
    return "".join(out)


def _j(x) -> str:
    return json.dumps(x, ensure_ascii=False)


def _rows(items: List[str], pad: str) -> List[str]:
    """JSON 数组、对象里的每一行：整行注释原样，其余除了最后一行都加逗号。"""
    last = max(i for i, x in enumerate(items) if not x.startswith("//"))
    return [pad + x + ("," if i < last and not x.startswith("//") else "") for i, x in enumerate(items)]


def _obj(d: dict) -> List[str]:
    return [f"{_j(k)}: {_j(v)}" for k, v in d.items()]


def _rule_rows(m: Model, plan: Plan, dns_group: str) -> List[str]:
    """规则，和 YAML 同一份（build_rules_text）：说明行照抄，每条规则一行；跟在后面的 UDP 拒绝规则由脚本补（withUdpGuard）。"""
    out: List[str] = []
    skip = None
    for ln in emit_mihomo.build_rules_text(m, plan, dns_group):
        text = ln.strip()
        if text.startswith("#"):
            if "AND,((NETWORK,UDP)" not in text and "这个 UDP 在这里被拒绝" not in text:
                out.append("// " + text.lstrip("# "))
            continue
        rule = yaml.safe_load(text[2:])
        if rule == skip:
            skip = None
            continue
        out.append(_j(rule))
        skip = emit_mihomo.udp_guard(rule) if emit_mihomo.needs_udp_guard(rule) else None
    return out


def header(m: Model, home: bool) -> List[str]:
    p = m.project
    kind = EDITION["home" if home else "simple"]
    version = (m.home if home else m.simple)["version"]
    how = ("每个地区先用你点的节点，它挂了只在同一个地区里换；整个地区都挂了就连不上，不会跨地区、不会直连。" if home
           else "每个地区一个组，点哪个节点用哪个；选中的挂了不会自动换。")
    return [
        f"// FlClash 扩展脚本【{kind}】（{version}）。统一源版本 {p['project']['source_version']}；由统一源生成，请勿手工修改。",
        "// 用法（FlClash 0.9.7 起）：",
        "//   1. 机场的订阅链接照常导入：“配置”页 → 添加配置 → 链接。",
        "//   2. “配置”页上方的“配置资源” → 脚本 → 添加 → 通过URL导入，填这个文件的地址。",
        "//   3. 在这个订阅上点右键（手机长按）→ 扩展 → “扩展脚本”选成这个文件；上方出现“立即应用”就点，没有就退出来选中这个订阅。",
        "//   4. 电脑上还要打开“工具” → 网络 → 虚拟网卡。不开的话，终端里的 Claude Code 这类程序不经过 FlClash，会直连。",
        "// 看到“Claude”“国外默认”这些组就是生效了。订阅更新时脚本会自动再跑一遍；脚本自己 FlClash 默认每天按地址更新一次。",
        "// 做了什么：机场的节点、机场给节点用的 DNS 原样保留；策略组、规则、查网站用的 DNS 换成我们的。",
        f"// {how}",
        "// 家宽版、简易版都想用：把链接导入两次，各选一个脚本。别在同一份订阅上换来换去：FlClash 按组名记着点过的节点，换过去会停在旧节点上。",
        "// 不含订阅、节点、密码，可以公开。",
        "",
        "// ---- 有两个机场、想同时开的，才看这一段 ----",
        f"// 1. 把这个文件和同一个文件夹里的 {FILL_PAGE} 下载到电脑上，用浏览器打开后面这个，照着选、照着填，点“生成”。它不联网。",
        "// 2. 上面第 2 步改成：添加 → 通过文件导入，选生成的那个文件（按地址导入的每天会自动更新，填的就没了）。",
        "// 3. 第一次选上它的时候，备用机场的链接要开着，FlClash 去下载一次；以后链接关着，用的是存下来的那份。每份配置各存各的：",
        "//    以后重新导入了主机场，或者家宽版、简易版各导了一份，每一份都要这样来一次。",
        "// 换新版时再用一次那个网页，选上旧的，填过的自动搬过去。填好的文件手机、别的电脑也能直接导入。",
        "// 也可以自己填下面五行。机场名字会加在节点名后面，两个机场有同名的节点也分得清；两个名字要不一样，",
        "// 别带地区名、“家宽”这类字（例如“香港云”）：节点是按名字分组的，会分错。",
        f"// {'“台湾·手动”' if home else '“台湾”'}这类自己点节点的组里，两个机场同一个编号的挨在一起（{MIX_NUMBERS[0]:02d} 到 {MIX_NUMBERS[-1]} 号）；其余的主机场的在前，备用机场的在后。",
        "// 备用机场的配置里有 hosts 这一段的，后两行要填，不然它的节点多半连不上。",
        "// 填过链接的脚本只留在自己的设备上，别发给别人。",
        *AIRPORT_LINES,
    ]


def build(m: Model, plan: Plan, home: bool = False) -> str:
    """home=True 时 m、plan 用 home.derived 算出来的（和 emit_mihomo.build 一样）；否则是简易版。"""
    simple = not home
    groups = emit_mihomo.edition_groups(m, simple, home)
    dns_group = emit_mihomo.dns_group_name(m, simple, home)
    foreign, domestic = emit_mihomo.dns_servers(m, dns_group)
    servers = {"system": ["system"], "foreign": foreign, "domestic": domestic}
    kinds = {tuple(v): k for k, v in servers.items()}
    dns = emit_mihomo.dns_block(m, plan, dns_group)
    policy = [_j([name, kinds[tuple(to)]]) for name, to in dns.pop("nameserver-policy").items()]
    holders = list(dict.fromkeys(g.members[0] for g in groups if g.role in ("home_region_manual", "home_manual")))
    group_rows: List[str] = []
    for g in groups:
        if g.comment:
            group_rows.append(f"// {g.name}：{g.comment}")
        group_rows.append(_j(_group(m, g)))
    out = header(m, home) + ["", "const DATA = {"]

    def block(name: str, brackets: str, rows: List[str], end: str = ",") -> None:
        out.append(f"  {_j(name)}: {brackets[0]}")
        out.extend(_rows(rows, "    "))
        out.append(f"  {brackets[1]}{end}")

    block("head", "{}", _obj(emit_mihomo.head_block(m, "profile")))
    out.append(f"  {_j('sniffer')}: {_j(emit_mihomo.sniffer_block())},")
    out.append("  // 查网站用的 DNS；proxy-server-nameserver 这两项是机场没写自己的 DNS 时才用的")
    block("dns", "{}", _obj(dns))
    block("dnsServers", "{}", _obj(servers))
    out.append("  // 哪些域名不按默认问境外 DNS，或者要写明问哪一边（同 nameserver-policy，先后有意义）")
    block("dnsPolicy", "[]", policy)
    out.append("  // 节点按名字分地区的正则（由 source/regions.yaml 的词表拼出）：wide 名字里有这个地区；sure 名字只指向这个地区；")
    out.append("  // numbered 普通节点里编号是 # 的，# 换成 numbers 里的每个编号（只在两个机场一起用时，见 backupFilter）")
    block("regions", "{}", _obj(_regions(m)))
    out.append(f"  \"numbers\": {_j(MIX_NUMBERS)},")
    out.append(f"  \"anyNode\": {_j(js_regex(m.node_regex_any()))},")
    out.append(f"  \"tiers\": {_j([[t['id'], t['words']] for t in m.home['tiers']])},")
    # 占位节点（只有家宽版有）：连不上（本机 1 号端口）。手动层里名字只指向这个地区的节点一个都没有时，排第一的就是它
    out.append("  \"placeholders\": " + _j([{"name": x, "type": "http", "server": home_mod.PLACEHOLDER_SERVER,
                                              "port": home_mod.PLACEHOLDER_PORT} for x in holders]) + ",")
    sub = {k: v for k, v in emit_mihomo.provider(m, "", "", emit_mihomo.edition_interval(m, simple, home)).items() if k not in ("url", "path")}
    out.append("  // 备用机场：上面填了链接才用")
    out.append("  \"backup\": " + _j({"name": backup.NAME, "provider": sub}) + ",")
    out.append("  // 成员里的 {…} 由脚本从机场的节点里按名字挑（见下面的 picker）")
    block("groups", "[]", group_rows)
    out.append("  // 每条交给策略组的规则后面，脚本会补一条“同样的条件、并且是 UDP 就拒绝”（见下面的 withUdpGuard）")
    block("rules", "[]", _rule_rows(m, plan, dns_group), end="")
    out.append("};")
    out.append("")
    with open(SCRIPT, encoding="utf-8") as f:
        out.append(f.read().rstrip())
    out += ["", backup.clash_js("hostsIn")]
    return "\n".join(out) + "\n"


def fill_page() -> str:
    """两个机场同时开的人用的小网页：在浏览器里打开，选脚本、填几行、存成新脚本。不联网（页面自己写明禁止，verify.check_fill_page 核对）。"""
    with open(os.path.join(HERE, "flclash_fill.html"), encoding="utf-8") as f:
        text = f.read()
    mark = "/* clash_text.js */\n"
    if text.count(mark) != 1:
        raise ValueError("flclash_fill.html 里要正好有一行 /* clash_text.js */")
    return text.replace(mark, backup.clash_js("section", "hostsIn", "serversFor", "serversAt") + "\n")
