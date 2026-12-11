#!/usr/bin/env python3
"""分析 mihomo 系客户端（Clash Verge Rev / Clash Meta for Android / mihomo 内核）的连接记录，
对照统一源判断每个连接是否进了应该进的组，并找出可能漏掉的域名。

用法：
  python3 tools/check_connections.py [--service 服务id或组名] [--out 报告.md] 记录文件 [记录文件 ...]

记录文件可以是以下任意一种，可以混用：
  1. 控制接口 /logs 的输出：每行一个 JSON，{"type":"info","payload":"[TCP] ... match ... using 组[节点]"}
       curl -sN -H "Authorization: Bearer <密钥>" "http://127.0.0.1:<端口>/logs?level=info" > netflix.jsonl
     每个新连接一行，能收全；即使配置里 log-level 是 warning 也能收到（mihomo v1.19.31 源码 log/log.go）。
  2. 从 Clash Verge Rev“日志”页面复制出来的文本：每行含 “--> 主机:端口 match 规则(内容) using 组[节点]”。
  3. 控制接口 /connections 的输出：只包含保存那一刻仍在活动的连接，但带进程名。
       curl -s -H "Authorization: Bearer <密钥>" "http://127.0.0.1:<端口>/connections" > netflix-connections.json

判断方法：用统一源（source/）算出每个主机按本项目规则应进的组，与记录里实际命中的组比较。
  - 日志里的 “组[节点]” 是 mihomo 的链路写法：前面是规则指向的组，方括号里是最终节点
    （mihomo 源码 constant/adapters.go 的 Chain.String()）；/connections 的 chains 数组里，最后一项是组、第一项是节点。
  - 与统一源不一致：客户端用的配置和统一源不是同一版，或者规则顺序有问题。退出码 1。
  - UDP 被拒绝：组里选中的节点不能转发 UDP，被紧跟在那个组的规则后面的守卫（或最后的 MATCH,REJECT）拒绝，按设计。
    拒绝它的守卫按生成的配置核对：得正是它该进的组那条规则的守卫；是别的规则的守卫、或者有专门规则却落到了最后的
    MATCH,REJECT，单独列出，退出码 1（第 32 轮 R03）。组本来选不到 DIRECT、最后却是 DIRECT 的，同样列出、退出码 1。
  - 每条记录先单独判，再按结论汇总：同一批记录换个先后，结论和退出码不变（第 32 轮 R03）。
  - 落入国外兜底（GeoSite geolocation-!cn / Match）：本项目没有专门规则的主机。测某个服务时出现的这类主机，
    就是可能漏掉的域名，需要人工判断（第三方统计、验证码、公共 CDN 走国外默认属于正常）。
报告只包含主机名、命中的规则、组、节点名和进程名，不含来源地址、控制接口密钥或订阅信息。
Loon、Quantumult X、sing-box 的记录格式不同，本工具不支持，请截图人工核对。
"""
from __future__ import annotations

import argparse
import ipaddress
import json
import os
import re
import sys
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Iterable, List, Optional

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from generator.model import build_plan, load  # noqa: E402

LOG_RE = re.compile(r"\[(TCP|UDP)\] (\S+) --> (\S+) (?:match (.+?) using (.+)|doesn't match any rule using (.+)|using (.+))$")

CATEGORY_ZH = OrderedDict([
    ("mismatch", "与统一源不一致"),
    ("ads_over_product", "上游广告集合拦截了产品规则里的主机"),
    ("unexpected_rule", "命中了统一源里没有的规则"),
    ("udp_wrong_stage", "UDP 被拒绝，但拒绝它的不是它该进的组那一条"),
    ("direct_unexpected", "组本来选不到 DIRECT，最后却是 DIRECT"),
    ("direct_selected", "默认不直连的组，这次是 DIRECT（菜单里有 DIRECT，要确认是不是你选的）"),
    ("udp_rejected", "UDP 被拒绝（组里选中的节点不能转发 UDP）"),
    ("fallback_foreign", "落入国外兜底（可能漏掉的域名）"),
    ("fallback_cn", "落入国内兜底"),
    ("ads_upstream", "上游广告集合拦截"),
    ("ok", "符合统一源"),
])


@dataclass
class Record:
    host: str
    rule: str          # mihomo 规则类型名，例如 DomainSuffix、GeoSite、Match
    payload: str       # 规则内容，例如 google.com、cn
    group: str         # 规则指向的组
    node: str          # 最终节点（或 DIRECT / REJECT）
    process: str = ""
    source: str = ""   # 来自哪个文件
    net: str = ""      # TCP / UDP（日志里有；连接快照里没有被拒绝的连接，不填）


def _host_of(dst: str) -> str:
    if dst.startswith("["):                       # [IPv6]:端口
        return dst[1:dst.index("]")].lower()
    return (dst.rsplit(":", 1)[0] if dst.count(":") == 1 else dst).lower()


def _split_rule(text: str):
    m = re.match(r"^([A-Za-z0-9-]+)(?:\((.*)\))?$", text.strip())
    return (m.group(1), m.group(2) or "") if m else (text.strip(), "")


def _split_chain(text: str):
    """"Google[日本 01]" -> ("Google", "日本 01")；"DIRECT" -> ("DIRECT", "DIRECT")。
    组名不含方括号，节点名可能含，所以按第一个 “[” 切分。"""
    text = text.strip()
    if text.endswith("]") and "[" in text:
        i = text.index("[")
        return text[:i], text[i + 1:-1]
    return text, text


def parse_log_line(line: str, source: str = "") -> Optional[Record]:
    line = line.strip()
    if not line:
        return None
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            line = str(obj.get("payload") or obj.get("message") or "")
    m = LOG_RE.search(line)
    if not m:
        return None
    _net, _src, dst, rule, chain_matched, chain_none, chain_special = m.groups()
    if rule:
        rtype, payload = _split_rule(rule)
        chain = chain_matched
    elif chain_none:
        rtype, payload, chain = "(未匹配规则)", "", chain_none
    else:
        rtype, payload, chain = "(特殊出站)", "", chain_special
    group, node = _split_chain(chain)
    return Record(_host_of(dst), rtype, payload, group, node, source=source, net=_net)


def parse_connections(obj: dict, source: str = "") -> List[Record]:
    out = []
    for c in obj.get("connections") or []:
        md = c.get("metadata") or {}
        host = (md.get("host") or md.get("sniffHost") or md.get("destinationIP") or "").lower()
        chains = c.get("chains") or []
        # metadata.network 是 "tcp" / "udp"（v1.19.31 constant/metadata.go 的 NetWork.MarshalJSON）；以前没留，
        # 同一个主机的 TCP、UDP 混在一起判（第 32 轮 R03）
        out.append(Record(host, c.get("rule", ""), c.get("rulePayload", ""),
                          chains[-1] if chains else "", chains[0] if chains else "",
                          md.get("process", ""), source, str(md.get("network") or "").upper()))
    return out


def read_records(paths: Iterable[str]) -> List[Record]:
    records: List[Record] = []
    for p in paths:
        name = os.path.basename(p)
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
        try:
            whole = json.loads(text)
        except ValueError:
            whole = None
        if isinstance(whole, dict) and "connections" in whole:
            records += parse_connections(whole, name)
            continue
        for line in text.splitlines():
            r = parse_log_line(line, name)
            if r and r.host:
                records.append(r)
    return records


class Expectation:
    """按统一源算出主机应进的组；本项目没有专门规则时返回 None（交给 GeoSite / GeoIP / MATCH 兜底）。"""

    FAMILY = "mihomo"          # 本工具读的是 mihomo 内核的日志 / 连接快照

    def __init__(self, plan):
        self.plan = plan
        self.ip_rules = [r for r in plan.lan_for(self.FAMILY) if r.kind in ("ip4", "ip6")] + list(plan.service_ip_for(self.FAMILY))

    def target(self, host: str) -> Optional[str]:
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            return self.plan.intended_target(host, self.FAMILY)
        for r in self.ip_rules:
            net = ipaddress.ip_network(r.value)
            if ip.version == net.version and ip in net:
                return r.target
        return None


def is_udp_rejected(rec: Record) -> bool:
    """2026-12-08 起 mihomo 配置的 UDP 守卫：交给代理组的规则后面紧跟 AND,((NETWORK,UDP),(同样的条件)),REJECT，
    最后 MATCH,国外默认 后面再接 MATCH,REJECT。组里选中的节点不能转发 UDP 时，内核跳过原规则（v1.19.31 tunnel/tunnel.go match()），
    由守卫拒绝；日志写成 match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT 或 match Match using REJECT。
    这里只认样子；拒绝它的是不是它该进的组那一条，classify 再按配置核对（第 32 轮 R03）。"""
    if rec.group != "REJECT" or rec.node != "REJECT" or rec.net != "UDP":
        return False
    return (rec.rule == "AND" and rec.payload.startswith(GUARD_PREFIX)) or rec.rule == "Match"


GUARD_PREFIX = "((Network,udp) && "
# 配置里的规则类型 → 日志里的写法（v1.19.31 constant/rule.go 的 RuleType.String；IP-CIDR6 也是 IPCIDR）
LOG_RULE_TYPE = {"DOMAIN": "Domain", "DOMAIN-SUFFIX": "DomainSuffix", "DOMAIN-KEYWORD": "DomainKeyword", "GEOSITE": "GeoSite",
                 "GEOIP": "GeoIP", "IP-CIDR": "IPCIDR", "IP-CIDR6": "IPCIDR"}


class ConfigFacts:
    """按统一源生成的 mihomo 配置（完整版和简易版）里查两件事（第 32 轮 R03）：
    - guard：每条 UDP 守卫的条件（日志写法，如 ("DomainSuffix", "claude.ai")）→ 它紧跟的那条规则交给的组；
    - direct：哪些组顺着成员能选到 DIRECT（直接列着 DIRECT，或者经过别的组）。
    以前只看日志“像不像”守卫，拒绝它的是别的域名的守卫、或者业务规则和它的守卫都没命中、落到最后的 MATCH,REJECT，都算正常。"""

    def __init__(self, m, plan):
        from generator import emit_mihomo
        self.guard, members = {}, defaultdict(set)
        for simple in (False, True):
            conf = yaml.safe_load(emit_mihomo.build(m, plan, "profile", simple=simple))
            rules = conf.get("rules") or []
            for prev, cur in zip(rules, rules[1:]):
                if cur.startswith("AND,((NETWORK,UDP),("):
                    parts = [x.strip() for x in prev.split(",")]
                    if parts[-1] == "no-resolve":
                        parts = parts[:-1]
                    kind = LOG_RULE_TYPE.get(parts[0])
                    if kind and len(parts) == 3:
                        self.guard.setdefault((kind, parts[1]), set()).add(parts[2])
            for g in conf.get("proxy-groups") or []:
                members[g["name"]] |= set(g.get("proxies") or [])
        self.direct = set()
        changed = True
        while changed:
            changed = False
            for g, mem in members.items():
                if g not in self.direct and ("DIRECT" in mem or mem & self.direct):
                    self.direct.add(g)
                    changed = True
        self.direct.add("DIRECT")
        self.direct_default = emit_mihomo.direct_default_groups(m)      # 默认就直连的组（国内直连、Apple 等）

    def guard_groups(self, payload: str) -> set:
        """“((Network,udp) && (DomainSuffix,claude.ai))” → 这条守卫紧跟的规则交给的组（找不到时是空集合）。"""
        inner = payload[len(GUARD_PREFIX):] if payload.startswith(GUARD_PREFIX) else ""
        m = re.match(r"^\(([A-Za-z0-9]+),(.*)\)\)$", inner)
        return self.guard.get((m.group(1), m.group(2)), set()) if m else set()


# 退出码 1 的几类：都说明客户端实际用的配置、或者内核的行为和这一版统一源对不上
BAD = ("mismatch", "unexpected_rule", "udp_wrong_stage", "direct_unexpected")


def classify(rec: Record, expected: Optional[str], facts: Optional[ConfigFacts] = None) -> str:
    """一条记录一条记录地判（第 32 轮 R03：以前同一个主机、同一条规则的几条记录只按第一条判，TCP、UDP 换个先后，退出码就变）。
    facts 是 None 时不核对守卫对应的组、不核对 DIRECT（只给单独测分类的调用方用；main 和 analyze 都会给）。"""
    if is_udp_rejected(rec):
        if rec.rule == "Match":
            # 业务规则和紧跟它的守卫都没接住、一路落到最后：有专门规则的主机不该这样（它自己的守卫应该先拒绝）
            return "udp_rejected" if expected is None else "udp_wrong_stage"
        if facts is None:
            return "udp_rejected"
        groups = facts.guard_groups(rec.payload)
        if not groups:
            return "unexpected_rule"
        if expected is not None:
            return "udp_rejected" if expected in groups else "udp_wrong_stage"
        # 没有专门规则的主机：只该被兜底那几条（GeoSite / GeoIP）的守卫拒绝
        return "udp_rejected" if re.match(r"^\(\((?:Network),udp\) && \((?:GeoSite|GeoIP),", rec.payload) else "udp_wrong_stage"
    if rec.rule == "AND" and rec.payload.startswith(GUARD_PREFIX):
        return "mismatch"                       # TCP 不会命中 UDP 守卫；命中了说明配置或日志不对
    if facts is not None and rec.node == "DIRECT" and rec.group not in facts.direct_default:
        # 第 32 轮 R03：以前只看组名，Claude[DIRECT] 也算符合。组顺着成员根本选不到 DIRECT 的，是配置被改过；
        # 菜单里有 DIRECT、默认不是它的（Claude 等组的最后一项），单独列出来让人确认是不是自己选的，不算错
        return "direct_unexpected" if rec.group not in facts.direct else "direct_selected"
    ads_remote = rec.rule == "GeoSite" and rec.payload == "category-ads-all"
    if expected is not None:
        if rec.group == expected:
            return "ok"
        return "ads_over_product" if ads_remote else "mismatch"
    if ads_remote:
        return "ads_upstream"
    if rec.group == "国内直连" and rec.rule in ("GeoSite", "GeoIP"):
        return "fallback_cn"
    if rec.group == "国外默认" and (rec.rule == "Match" or (rec.rule == "GeoSite" and rec.payload.startswith("geolocation"))):
        return "fallback_foreign"
    return "unexpected_rule"


def resolve_service(m, key: Optional[str]):
    """--service 可以是服务 id（如 netflix）或组名（如 Netflix）。返回 (说明, 组名集合)。"""
    if not key:
        return None, set()
    for s in m.services:
        if s.id == key:
            return f"服务 `{s.id}`（{s.title}）→ 组 {s.group}", {s.group}
    if key in m.group_names or key in ("DIRECT", "国内直连"):
        return f"组 {key}", {key}
    raise SystemExit(f"找不到服务或组：{key}（服务 id 见 docs/04-规则清单与证据.md）")


def analyze(records: List[Record], m, plan, service: Optional[str] = None, facts: Optional[ConfigFacts] = None):
    exp = Expectation(plan)
    facts = facts or ConfigFacts(m, plan)
    label, groups = resolve_service(m, service)
    rows = OrderedDict()                      # (host, 网络, rule, payload, group, 结论) -> 统计
    for r in records:
        e = exp.target(r.host)
        cat = classify(r, e, facts)
        # 先逐条判、再按结论分桶：同一批记录换个先后，结论和退出码都一样（第 32 轮 R03）
        key = (r.host, r.net, r.rule, r.payload, r.group, cat)
        if key not in rows:
            rows[key] = {"host": r.host, "net": r.net, "rule": r.rule, "payload": r.payload, "group": r.group,
                         "expected": e, "category": cat, "count": 0,
                         "nodes": set(), "processes": set(), "files": set()}
        x = rows[key]
        x["count"] += 1
        if r.node and r.node != r.group:
            x["nodes"].add(r.node)
        if r.process:
            x["processes"].add(r.process)
        if r.source:
            x["files"].add(r.source)
    by_cat = defaultdict(list)
    for x in rows.values():
        by_cat[x["category"]].append(x)
    for v in by_cat.values():
        v.sort(key=lambda x: (-x["count"], x["host"], x["net"], x["rule"], x["payload"], x["group"]))
    return {"label": label, "groups": groups, "records": len(records),
            "hosts": len({r.host for r in records}), "by_cat": by_cat}


def _rule_text(x):
    text = f"{x['rule']}({x['payload']})" if x["payload"] else x["rule"]
    return f"[{x['net']}] {text}" if x.get("net") else text


def _join(values, limit=3):
    v = sorted(values)
    return "、".join(v[:limit]) + ("…" if len(v) > limit else "")


def render(result, m, files) -> str:
    L = ["# 连接记录分析", ""]
    L.append(f"- 记录文件：{', '.join(os.path.basename(f) for f in files)}；共 {result['records']} 条记录，{result['hosts']} 个不同主机")
    L.append(f"- 对照的统一源版本：{m.project['project']['source_version']}")
    if result["label"]:
        L.append(f"- 本次测试的对象：{result['label']}")
    L.append("")
    L.append("## 结论")
    L.append("")
    cats = result["by_cat"]
    for k, zh in CATEGORY_ZH.items():
        L.append(f"- {zh}：{len(cats.get(k, []))} 个主机")
    L.append("")
    if any(cats.get(k) for k in BAD):
        L.append("**有与统一源不一致的连接。** 先确认客户端正在用的是这一版生成的配置（`dist/manifest.json` 的版本），"
                 "如果版本一致，把这份报告发回来排查。")
        L.append("")

    def table(key, title, note, with_expected=False):
        items = cats.get(key, [])
        if not items:
            return
        L.append(f"## {title}")
        L.append("")
        if note:
            L.append(note)
            L.append("")
        head = "| 主机 | " + ("应进的组 | " if with_expected else "") + "命中的规则 | 实际的组 | 次数 | 节点 | 进程 |"
        L.append(head)
        L.append("|" + "---|" * (head.count("|") - 1))
        for x in items:
            L.append(f"| `{x['host']}` | " + (f"{x['expected'] or '（没有专门规则：由 GeoSite / GeoIP / Match 兜底）'} | " if with_expected else "")
                     + f"{_rule_text(x)} | {x['group']} | {x['count']} | {_join(x['nodes'])} | {_join(x['processes'])} |")
        L.append("")

    table("mismatch", "与统一源不一致", "按统一源应进的组和实际命中的组不同。", True)
    table("ads_over_product", "上游广告集合拦截了产品规则里的主机",
          "统一源把这些主机归给了业务组，但客户端先用上游广告集合拦掉了（上游新加的条目？）。确认是否误杀，"
          "需要的话加进 `source/adblock.yaml` 的误杀例外或自有拦截。", True)
    table("unexpected_rule", "命中了统一源里没有的规则", "通常说明客户端用的不是这一版配置。")
    table("udp_wrong_stage", "UDP 被拒绝，但拒绝它的不是它该进的组那一条",
          "这些 UDP 没被它该进的组那条规则、或紧跟那条的拒绝规则接住：拒绝它的是别的域名 / 地址段的拒绝规则，"
          "或者一路落到了最后的 MATCH,REJECT。结果仍是拒绝、没有直连，但说明客户端实际用的配置和这一版不一样"
          "（规则被覆写、脚本改过，或者不是这一版），请把这份报告发回来。", True)
    table("direct_unexpected", "组本来选不到 DIRECT，最后却是 DIRECT",
          "这一版配置里，这些组顺着成员选不到 DIRECT，连接记录里最后却是 DIRECT："
          "客户端改过配置（覆写、脚本、自己加的成员），或者用的不是这一版。请把这份报告发回来。", True)
    table("direct_selected", "默认不直连的组，这次是 DIRECT",
          "这些组的菜单里有 DIRECT（一般是最后一项），默认不选它；连接记录里最后是 DIRECT，说明当时选的是直连。"
          "是你自己选的就没问题；不是的话，看看 App 有没有改过这个组的选择，把这份报告发回来。", True)
    table("udp_rejected", "UDP 被拒绝（组里选中的节点不能转发 UDP）",
          "这些是 UDP 连接（多是浏览器的 HTTP/3、语音视频通话）。它们该进的组当前选中的节点不能转发 UDP"
          "（HTTP、SSH、Snell v1/v2 类型的节点，或订阅里写了 `udp: false` 的节点），配置按设计在这里拒绝，"
          "不直连、也不换到别的组的出口；网页和多数 App 会自动改用 TCP，一般不影响使用。"
          "想让它们走 UDP，在“应进的组”里换一个能转发 UDP 的节点。“命中的规则”是 AND(…) 的，是紧跟在那个组的规则后面的守卫"
          "（已核对：正是“应进的组”那条规则的守卫）；是 Match 的，是最后的 MATCH,REJECT（没有专门规则的主机，"
          "“国外默认”选中的节点不能转发 UDP）。", True)
    note = ("本项目没有专门规则、最后走国外默认的主机。"
            + ("测试这个服务时出现的这类主机，就是可能漏掉的域名，" if result["label"] else "")
            + "请逐个判断：属于该服务自己的（接口、播放、CDN）应补进 `source/services/*.yaml`；"
              "第三方统计、验证码、公共 CDN 走国外默认属于正常。")
    table("fallback_foreign", "落入国外兜底", note)
    table("fallback_cn", "落入国内兜底", "解析到国内或在国内域名集合里，直连。一般正常；如果其中有境外服务的主机，说明归属需要调整。")

    ok = cats.get("ok", []) + cats.get("ads_upstream", [])
    if ok:
        L.append("## 符合预期的连接（按组汇总）")
        L.append("")
        per_group = defaultdict(list)
        for x in ok:
            per_group[x["group"]].append(x)
        target = result["groups"]
        L.append("| 组 | 主机数 | 例子 |")
        L.append("|---|---|---|")
        for g in sorted(per_group, key=lambda g: (g not in target, -len(per_group[g]), g)):
            xs = per_group[g]
            mark = "（本次测试对象）" if g in target else ""
            L.append(f"| {g}{mark} | {len(xs)} | {_join({x['host'] for x in xs}, 4)} |")
        L.append("")
        if target and not any(g in target for g in per_group):
            L.append(f"**注意：没有任何连接进入 {'、'.join(sorted(target))}。** 可能是测试时没有产生新连接（先关掉浏览器或 App 再测），"
                     "也可能是这个服务的域名都没被收录。")
            L.append("")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--service", help="本次测试的服务 id（如 netflix）或组名（如 Netflix）")
    ap.add_argument("--out", help="报告写到这个文件（默认打印到屏幕）")
    a = ap.parse_args(argv)
    m = load(ROOT)          # 含 local.yaml：分析的是你实际导入的配置（有 local.yaml 时是 dist/private 里那份）
    plan = build_plan(m)
    records = read_records(a.files)
    if not records:
        print("没有从记录文件里解析出任何连接。请确认是 /logs、/connections 的输出，或从“日志”页面复制的文本。", file=sys.stderr)
        return 2
    result = analyze(records, m, plan, a.service)
    report = render(result, m, a.files)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(report + "\n")
        print(f"报告已写入 {a.out}")
    else:
        print(report)
    bad = sum(len(result["by_cat"].get(k, [])) for k in BAD)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
