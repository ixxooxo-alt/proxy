#!/usr/bin/env python3
"""分析 mihomo 系客户端（Clash Verge Rev / Clash Meta for Android / mihomo 内核）的连接记录，
对照统一源判断每个连接是否进了应该进的组，并找出可能漏掉的域名。

只认完整版和简易版的规则：拿家宽版的记录来，Copilot 会被报成分错（家宽版里它归“其他 AI”，没有单独的组）。FlClash 0.9.6 起换了内核
（Concord），日志、控制接口的写法和 mihomo 是不是一样，没有核对过；真机测试用 handoff/notes/r23_design/device-2026-12-22/probe/ 里的小工具。

用法：
  python3 tools/check_connections.py [--service 服务id或组名] [--step 1|2] [--out 报告.md] 记录文件 [记录文件 ...]

记录文件可以是以下任意一种，可以混用：
  1. 控制接口 /logs 的输出：每行一个 JSON，{"type":"info","payload":"[TCP] ... match ... using 组[节点]"}
       curl -sN -H @控制接口密钥.txt "http://127.0.0.1:<端口>/logs?level=info" > netflix.jsonl
     （密钥写在只有自己能读的文件里，一行“Authorization: Bearer 密钥”，用完删掉；不要把密钥直接写进命令。）
     每个新连接一行；即使配置里 log-level 是 warning 也能收到：mihomo v1.19.31 源码 log/log.go 先把每条日志发给订阅者，
     只在打印到终端时按 log-level 过滤，控制接口按请求里的 level 过滤（hub/route/server.go 的 getLogs）。
     订阅者来不及读时，内核会丢掉日志（同一段代码的缓冲满了就跳过），所以“读到的”不等于“全部的”。
  2. 从 Clash Verge Rev“日志”页面复制出来的文本：每行含 “--> 主机:端口 match 规则(内容) using 组[节点]”。
     App 的日志页按 App 里设的日志级别显示，要先把它改成 info（docs/09 第 0c 节）。
  3. 控制接口 /connections 的输出：只包含保存那一刻仍在活动的连接（已经结束、当场被拒绝的看不到），带进程名和嗅探到的名字。
       curl -s -H @控制接口密钥.txt "http://127.0.0.1:<端口>/connections" > netflix-connections.json

判断方法：用统一源（source/）算出每个主机按本项目规则应进的组，与记录里实际命中的组比较。
  - 日志里的 “组[节点]” 是 mihomo 的链路写法：前面是规则指向的组，方括号里是最终节点，中间几层不写
    （mihomo 源码 constant/adapters.go 的 Chain.String()）；/connections 的 chains 数组里，最后一项是组、第一项是节点。
    节点只认名字：不同订阅里重名的节点，凭名字分不出是哪一个、在哪个地区。
  - 日志的来源一栏可能带进程名和 uid（v1.19.31 constant/metadata.go 的 SourceDetail，例如 “1.2.3.4:5(chrome, uid=1)”，
    中间有空格）：按 “ --> ” 切，不按空格切（第 33 轮 F02：以前遇到带空格的来源整行读不出来，又不报，只剩别的行）。
  - 读不出来的行单独计数：像连接记录（有 [TCP] / [UDP] 和 “-->”）却读不出来的有一行，结论就不能算“符合”。
    拨号失败的警告（“[TCP] dial 组 (match 规则/内容) … error: …”）单独记成“拨号失败”：交给了哪个组照样核对，
    但不算转发成功。
  - 先核对规则本身：日志里命中的规则条件能核对的（Domain、DomainSuffix、DomainKeyword、IPCIDR），要真的对得上这个主机；
    对不上时，有嗅探信息的（/connections 的 sniffHost）算不通过，只有日志的算证据不足（日志里只有原来的目标，
    规则可能是按嗅探到的名字匹配的：v1.19.31 constant/metadata.go 的 RuleHost，第 33 轮 F03、F04）。
  - 再核对组：应进的组和实际的组不同，先报“与统一源不一致”（第 33 轮 F03：以前最后是 DIRECT 时先归到“选中的是直连”，
    组错了也看不出来）。组对了，再看最后是什么：组本来选不到 DIRECT 却是 DIRECT，不通过；菜单里有 DIRECT、默认不选它的，
    “待确认”；最后是 REJECT、组又不是广告拦截这类本来就有 REJECT 的，是组空了（订阅没读进来）或者别的原因，证据不足。
  - UDP 被拒绝：组里选中的节点不能转发 UDP，被紧跟在那个组的规则后面的守卫（或最后的 MATCH,REJECT）拒绝，按设计。
    拒绝它的守卫按生成的配置核对：得正是它该进的组那条规则的守卫、条件也对得上这个主机；是别的规则的守卫、
    或者有专门规则却落到了最后的 MATCH,REJECT，不通过（第 32 轮 R03）。
  - 每条记录先单独判，再按结论汇总：同一批记录换个先后，结论和退出码不变（第 32 轮 R03）。
  - 按程序进 Claude 组的（日志里是 ProcessName、ProcessNameRegex、ProcessPathRegex）、连 53 端口被拒绝的（DstPort）单独列
    （2026-12-22 起的规则，不看网址，所以不和“这个主机应进的组”比）；规则不在这一版配置里的照样不通过。
  - 落入国外兜底（GeoSite geolocation-!cn / Match）：本项目没有专门规则的主机。测某个服务时出现的这类主机，
    就是可能漏掉的域名，需要人工判断（第三方统计、验证码、公共 CDN 走国外默认属于正常）。
  - 规则本身要在这一版配置里：交给代理组的记录（转发、拨号失败），“规则类型 + 内容 + 组”要和生成的配置里某一条完全相同
    （第 34 轮 D6-04：以前只核对组名，Match → Claude、DomainSuffix(ai) → Claude 都算符合）。
  - --step 1 / --step 2：docs/09 第 0c 节第 1、2 步的判定，只看那一步的目标主机的 UDP 记录，给出
    “不通过 / 证据不足 / 未取样 / 符合本步”（第 33 轮 F03、F05）。--service 只用来标出、排序，不是验收模式。
    第 34 轮 D6-01–D6-04 起每条记录单独定三件事，再汇总（同一批记录换个先后，结论不变）：
      属不属于这一步：规则用的名字（有嗅探到的名字时是它）和原来的目标都指向这一步的网站才算；两个名字指向不同的网站时
        算“关联不明”，不替这一步签字；
      有没有反例：最后是 DIRECT、组是 DIRECT、或者是上面“不通过”的几类，这一步就不通过；
      是不是正证据：只认两种——看得到最后节点、规则条件核对得上的转发，和该拒绝它的那条拒绝；只有拨号失败、只见组名、
        组里最后是 REJECT、广告集合拦截、条件核对不了的，都只算证据不足。
退出码：0 读到的记录都符合（只说明读到的这些）；1 有不通过的；2 一条连接记录也没读出来（输入不对，不能验收）；
3 没有不通过的，但有证据不足、待确认、未取样或读不出来的行。
报告只包含主机名、命中的规则、组、节点名和进程名，不含来源地址、控制接口密钥或订阅信息；但主机名和节点名也是你的
私人信息，--out 写出的报告只让自己能读（macOS / Linux 上权限 600），发出去之前自己看一遍、删掉不想给人看的。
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
from typing import Iterable, List, Optional, Tuple

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from generator.model import build_plan, load  # noqa: E402

# 一行连接日志（v1.19.31 tunnel/tunnel.go 的 logMetadata）：[网络] 来源 --> 目标 match 规则 using 链路。
# 来源可能带进程名、uid，中间有空格（SourceDetail）：按第一个 “ --> ” 切。目标是 host:port 或 [IPv6]:port，没有空格
LOG_RE = re.compile(r"\[(TCP|UDP)\] (.+?) --> (\S+) (?:match (.+?) using (.+)|doesn't match any rule using (.+)|using (.+))$")
# 拨号失败（logMetadataErr）：[网络] dial 代理 (match 类型/内容) 来源 --> 目标 error: 原因；没有规则时没有括号那一段
DIAL_RE = re.compile(r"\[(TCP|UDP)\] dial (.+?) --> (\S+) error: (.*)$")
# 组名可以带空格（Apple AI、Apple Push、Hulu US……；第 36 轮 D8-07：以前写 \S+，这几个组的拨号失败记录读不出来）。
# 名字取最短的一段：后面先试“ (match 类型/内容)”，再接最后的源地址
DIAL_HEAD_RE = re.compile(r"^(.+?)(?: \(match ([A-Za-z0-9-]+)/(.*)\))? ((?:\[[^\]]*\]|[^\s\[\]()]+):\d+(?:\(.*\))?|mihomo)$")
CANDIDATE_RE = re.compile(r"\[(?:TCP|UDP)\].* --> ")

CATEGORY_ZH = OrderedDict([
    ("mismatch", "与统一源不一致"),
    ("condition_mismatch", "命中的规则条件对不上这个主机（按嗅探到的名字也对不上）"),
    ("unexpected_rule", "命中了统一源里没有的规则"),
    ("udp_wrong_stage", "UDP 被拒绝，但拒绝它的不是它该进的组那一条"),
    ("direct_unexpected", "组本来选不到 DIRECT，最后却是 DIRECT"),
    ("direct_selected", "默认不直连的组，这次是 DIRECT（待确认：菜单里有 DIRECT，是不是你选的）"),
    ("group_reject", "组对了，但组里最后是 REJECT（组空了，或别的原因；证据不足）"),
    ("condition_unverified", "规则条件和日志里的主机对不上，日志里又没有嗅探到的名字（证据不足）"),
    ("ads_over_product", "上游广告集合拦截了产品规则里的主机（要复核）"),
    ("dial_failed", "交给了它该进的组，但拨号失败（不算转发成功）"),
    ("udp_rejected", "UDP 被拒绝（组里选中的节点不能转发 UDP）"),
    ("port_blocked", "程序自己直接连别的 DNS 服务器的 53 端口，被拒绝（按设计）"),
    ("by_process", "Claude 的程序发出的，按程序进 Claude 组（不看网址，按设计）"),
    ("fallback_foreign", "落入国外兜底（可能漏掉的域名）"),
    ("fallback_cn", "落入国内兜底"),
    ("ads_upstream", "上游广告集合拦截"),
    ("ok", "符合统一源"),
])

# 退出码 1 的几类：都说明客户端实际用的配置、或者内核的行为和这一版统一源对不上
BAD = ("mismatch", "condition_mismatch", "unexpected_rule", "udp_wrong_stage", "direct_unexpected")
# 退出码 3 的几类：没有不通过，但不能算符合（第 33 轮 F03）
UNSURE = ("direct_selected", "group_reject", "condition_unverified", "ads_over_product")


@dataclass
class Record:
    host: str
    rule: str          # mihomo 规则类型名，例如 DomainSuffix、GeoSite、Match
    payload: str       # 规则内容，例如 google.com、cn
    group: str         # 规则指向的组
    node: str          # 最终节点（或 DIRECT / REJECT）
    process: str = ""
    source: str = ""   # 来自哪个文件
    net: str = ""      # TCP / UDP
    sniff_host: str = ""     # 嗅探到的名字（只有 /connections 有）
    has_sniff: bool = False  # 这条记录带不带嗅探信息（/connections 带：sniffHost 是空的也说明没嗅探到别的名字）
    kind: str = "conn"       # conn：已经建立的连接；dial_error：拨号失败的警告
    dst_ip: str = ""         # 目标地址（只有 /connections 有：metadata.destinationIP；第 34 轮 D6-05，以前有 host 时就丢了）
    # 整条链，从规则交给的组到最后的出站（/connections 的 chains 倒过来；日志只有组和最后的出站两项）。
    # 第 36 轮 D8-05：以前只留头尾两项，中间选了哪个地区看不到
    chain: Tuple[str, ...] = ()

    @property
    def rule_host(self) -> str:
        """规则匹配用的名字：有嗅探到的名字时用它（v1.19.31 constant/metadata.go 的 RuleHost）。"""
        return self.sniff_host or self.host


def _host_of(dst: str) -> str:
    if dst.startswith("["):                       # [IPv6]:端口
        # 没有右括号的是坏行：返回空，算“读不出来”（第 34 轮 D6-05：以前抛 ValueError，整个工具退出）
        return dst[1:dst.index("]")].lower() if "]" in dst else ""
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


def _payload_of(line: str) -> str:
    line = line.strip()
    if line.startswith("{"):
        try:
            obj = json.loads(line)
        except ValueError:
            obj = None
        if isinstance(obj, dict):
            line = str(obj.get("payload") or obj.get("message") or "")
    return line


def parse_log_line(line: str, source: str = "") -> Optional[Record]:
    line = _payload_of(line)
    if not line:
        return None
    m = LOG_RE.search(line)
    if m:
        _net, _src, dst, rule, chain_matched, chain_none, chain_special = m.groups()
        if rule:
            rtype, payload = _split_rule(rule)
            chain = chain_matched
        elif chain_none:
            rtype, payload, chain = "(未匹配规则)", "", chain_none
        else:
            rtype, payload, chain = "(特殊出站)", "", chain_special
        group, node = _split_chain(chain)
        return Record(_host_of(dst), rtype, payload, group, node, source=source, net=_net,
                      chain=(group, node) if node != group else (group,))
    m = DIAL_RE.search(line)
    if m:
        head = DIAL_HEAD_RE.match(m.group(2))
        if not head:
            return None
        proxy, rtype, payload = head.group(1), head.group(2), head.group(3)
        return Record(_host_of(m.group(3)), rtype or "(未匹配规则)", payload or "", proxy, "", source=source,
                      net=m.group(1), kind="dial_error")
    return None


def parse_connections(obj: dict, source: str = "") -> List[Record]:
    out = []
    for c in obj.get("connections") or []:
        md = c.get("metadata") or {}
        # host 和 sniffHost 分开留：规则按 sniffHost（有的话）匹配（第 33 轮 F04；以前只取一个，先取 host）
        host = (md.get("host") or md.get("destinationIP") or "").lower()
        sniff = (md.get("sniffHost") or "").lower()
        chains = c.get("chains") or []
        # metadata.network 是 "tcp" / "udp"（v1.19.31 constant/metadata.go 的 NetWork.MarshalJSON）
        out.append(Record(host or sniff, c.get("rule", ""), c.get("rulePayload", ""),
                          chains[-1] if chains else "", chains[0] if chains else "",
                          md.get("process", ""), source, str(md.get("network") or "").upper(),
                          sniff_host=sniff, has_sniff="sniffHost" in md,
                          dst_ip=str(md.get("destinationIP") or "").lower(),
                          chain=tuple(str(x) for x in reversed(chains))))
    return out


def read_all(paths: Iterable[str]) -> Tuple[List[Record], dict]:
    """读记录文件。返回 (记录, 统计)：统计里有像连接记录的行数（candidates）、读出来的（parsed）、读不出来的（unparsed）、
    其中拨号失败的（dial_errors）、连接快照里的连接数（snapshot）。"""
    records: List[Record] = []
    stats = {"candidates": 0, "parsed": 0, "unparsed": 0, "dial_errors": 0, "snapshot": 0}
    for p in paths:
        name = os.path.basename(p)
        with open(p, encoding="utf-8", errors="replace") as f:
            text = f.read()
        try:
            whole = json.loads(text)
        except ValueError:
            whole = None
        if isinstance(whole, dict) and "connections" in whole:
            got = parse_connections(whole, name)
            stats["snapshot"] += len(got)
            records += [r for r in got if r.host]
            continue
        for line in text.splitlines():
            payload = _payload_of(line)
            if not CANDIDATE_RE.search(payload):
                continue
            stats["candidates"] += 1
            r = parse_log_line(line, name)
            if r and r.host:
                stats["parsed"] += 1
                stats["dial_errors"] += r.kind == "dial_error"
                records.append(r)
            else:
                stats["unparsed"] += 1
    return records, stats


def read_records(paths: Iterable[str]) -> List[Record]:
    return read_all(paths)[0]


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
    if rec.kind != "conn" or rec.group != "REJECT" or rec.node != "REJECT" or rec.net != "UDP":
        return False
    return (rec.rule == "AND" and rec.payload.startswith(GUARD_PREFIX)) or rec.rule == "Match"


GUARD_PREFIX = "((Network,udp) && "
# 配置里的规则类型 → 日志里的写法（v1.19.31 constant/rule.go 的 RuleType.String；IP-CIDR6 也是 IPCIDR）
LOG_RULE_TYPE = {"DOMAIN": "Domain", "DOMAIN-SUFFIX": "DomainSuffix", "DOMAIN-KEYWORD": "DomainKeyword", "GEOSITE": "GeoSite",
                 "GEOIP": "GeoIP", "IP-CIDR": "IPCIDR", "IP-CIDR6": "IPCIDR", "DST-PORT": "DstPort", "PROCESS-NAME": "ProcessName",
                 "PROCESS-NAME-REGEX": "ProcessNameRegex", "PROCESS-PATH-REGEX": "ProcessPathRegex"}
BY_PROCESS = {"ProcessName", "ProcessNameRegex", "ProcessPathRegex"}       # 按程序的规则：和网址无关（2026-12-22）
# 内核读规则时把这几类的内容改成小写（v1.19.31 rules/common 的 NewDomainSuffix、NewGEOIP 等里的 strings.ToLower），
# 日志里也是小写。以前按配置原样（GEOIP,CN）核对，日志里的 GeoIP,cn 对不上（第 33 轮 F04）
_LOWER_TYPES = {"Domain", "DomainSuffix", "DomainKeyword", "GeoSite", "GeoIP"}


def _norm_payload(kind: str, payload: str) -> str:
    if kind in _LOWER_TYPES:
        return payload.lower()
    if kind == "IPCIDR":
        try:
            return str(ipaddress.ip_network(payload, strict=False))
        except ValueError:
            return payload
    return payload


def condition_matches(kind: str, payload: str, host: str) -> Optional[bool]:
    """日志里的一条规则条件对不对得上这个主机。能核对的返回 True / False；GeoSite、GeoIP、Match 这类要用到远程数据或
    运行状态的，返回 None（核对不了）。"""
    value = _norm_payload(kind, payload)
    host = host.lower().rstrip(".")
    if kind == "Domain":
        return host == value
    if kind == "DomainSuffix":
        return host == value or host.endswith("." + value)
    if kind == "DomainKeyword":
        return value in host
    if kind == "IPCIDR":
        try:
            return ipaddress.ip_address(host) in ipaddress.ip_network(value, strict=False)
        except ValueError:
            return None         # 日志里的目标是名字：IP 规则按解析出的地址匹配，日志里看不到那个地址，核对不了
    return None


def record_condition(rec: "Record", kind: str, payload: str) -> Optional[bool]:
    """一条记录对不对得上规则条件：域名类按规则用的名字（rule_host）；IP 段有目标地址（连接快照的 destinationIP）时按地址
    （第 34 轮 D6-05：以前快照里有 host 就丢了地址，IP 段规则一律核对不了）。"""
    if kind == "IPCIDR" and rec.dst_ip:
        return condition_matches(kind, payload, rec.dst_ip)
    return condition_matches(kind, payload, rec.rule_host)


class ConfigFacts:
    """按统一源生成的 mihomo 配置（完整版和简易版）里查几件事（第 32 轮 R03、第 33 轮 F03）：
    - guard：每条 UDP 守卫的条件（日志写法、内容按内核规范化，如 ("DomainSuffix", "claude.ai")）→ 它紧跟的那条规则交给的组；
    - direct：哪些组顺着成员能选到 DIRECT（直接列着 DIRECT，或者经过别的组）；
    - reject_ok：哪些组直接列着 REJECT（广告拦截）：这些组最后是 REJECT 是正常的；
    - rules：交给组的每条规则（不含 UDP 守卫），写成日志的样子：(类型, 规范化的内容, 组)，如 ("DomainSuffix", "claude.ai", "Claude")、
      ("Match", "", "国外默认")（第 34 轮 D6-04）。
    完整版、简易版两份合在一起查：分不出客户端用的是哪一份（两份的业务规则相同，只差简易版多的一条“境外DNS”）。"""

    def __init__(self, m, plan):
        from generator import emit_mihomo
        self.guard, members, self.rules = {}, defaultdict(set), set()
        for simple in (False, True):
            conf = yaml.safe_load(emit_mihomo.build(m, plan, "profile", simple=simple))
            rules = conf.get("rules") or []
            for line in rules:
                parts = [x.strip() for x in line.split(",")]
                if parts[-1] == "no-resolve":
                    parts = parts[:-1]
                if parts[0] == "MATCH" and len(parts) == 2:
                    self.rules.add(("Match", "", parts[1]))
                elif parts[0] in LOG_RULE_TYPE and len(parts) == 3:
                    kind = LOG_RULE_TYPE[parts[0]]
                    self.rules.add((kind, _norm_payload(kind, parts[1]), parts[2]))
            for prev, cur in zip(rules, rules[1:]):
                if cur.startswith("AND,((NETWORK,UDP),("):
                    parts = [x.strip() for x in prev.split(",")]
                    if parts[-1] == "no-resolve":
                        parts = parts[:-1]
                    kind = LOG_RULE_TYPE.get(parts[0])
                    if kind and len(parts) == 3:
                        self.guard.setdefault((kind, _norm_payload(kind, parts[1])), set()).add(parts[2])
            for g in conf.get("proxy-groups") or []:
                members[g["name"]] |= set(g.get("proxies") or [])
        self.groups = set(members)      # 所有组的名字：链的最后一项是组名时，不算看到了节点（第 36 轮 D8-05）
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
        self.reject_ok = {g for g, mem in members.items() if "REJECT" in mem} | {"REJECT"}

    @staticmethod
    def guard_condition(payload: str) -> Optional[Tuple[str, str]]:
        """“((Network,udp) && (DomainSuffix,claude.ai))” → ("DomainSuffix", "claude.ai")；认不出时是 None。"""
        inner = payload[len(GUARD_PREFIX):] if payload.startswith(GUARD_PREFIX) else ""
        m = re.match(r"^\(([A-Za-z0-9]+),(.*)\)\)$", inner)
        return (m.group(1), m.group(2)) if m else None

    def guard_groups(self, payload: str) -> set:
        """这条守卫紧跟的规则交给的组（找不到时是空集合）。"""
        cond = self.guard_condition(payload)
        return self.guard.get((cond[0], _norm_payload(*cond)), set()) if cond else set()

    def has_rule(self, rec: "Record") -> bool:
        """记录里的“规则类型 + 内容 + 组”在这一版配置里有没有完全相同的一条。"""
        return (rec.rule, _norm_payload(rec.rule, rec.payload), rec.group) in self.rules


def _payload_target(rec: Record, exp) -> Optional[str]:
    """日志里只有原来的目标、规则是按嗅探到的名字匹配的时候：按规则内容推一个应进的组（只有 Domain、DomainSuffix 能推）。"""
    if exp is None or rec.rule not in ("Domain", "DomainSuffix"):
        return None
    return exp.target(_norm_payload(rec.rule, rec.payload))


def classify(rec: Record, expected: Optional[str], facts: Optional[ConfigFacts] = None, exp=None) -> str:
    """一条记录一条记录地判（第 32 轮 R03）。顺序（第 33 轮 F03）：先核对规则条件对不对得上这个主机，再核对组，
    最后看组里最后是什么（DIRECT / REJECT）。facts 是 None 时不核对守卫对应的组、DIRECT、REJECT（只给单独测分类的调用方用；
    main 和 analyze 都会给）。exp 是 Expectation，只在日志的主机和规则条件对不上时用来按规则内容推应进的组。"""
    if is_udp_rejected(rec):
        if rec.rule == "Match":
            # 业务规则和紧跟它的守卫都没接住、一路落到最后：有专门规则的主机不该这样（它自己的守卫应该先拒绝）
            return "udp_rejected" if expected is None else "udp_wrong_stage"
        if facts is None:
            return "udp_rejected"
        cond = facts.guard_condition(rec.payload)
        groups = facts.guard_groups(rec.payload)
        if not groups or cond is None:
            return "unexpected_rule"
        if cond[0] in BY_PROCESS:
            return "udp_rejected"
        if expected is not None and expected not in groups:
            return "udp_wrong_stage"
        if record_condition(rec, cond[0], cond[1]) is False:
            # 守卫是同一个组的另一条（anthropic.com 的守卫拒绝 claude.ai）：组对了，条件对不上（第 33 轮 F03）
            return "condition_mismatch" if rec.has_sniff else "condition_unverified"
        if expected is not None:
            return "udp_rejected"
        # 没有专门规则的主机：只该被兜底那几条（GeoSite / GeoIP）的守卫拒绝
        return "udp_rejected" if cond[0] in ("GeoSite", "GeoIP") else "udp_wrong_stage"
    if rec.rule == "AND" and rec.payload.startswith(GUARD_PREFIX):
        return "mismatch"                       # TCP 不会命中 UDP 守卫；命中了说明配置或日志不对
    if rec.rule == "DstPort" or rec.rule in BY_PROCESS:
        # 2026-12-22 起的两种规则不看网址：只核对这一版配置里有没有这一条，再看组里最后是什么
        if facts is not None and not facts.has_rule(rec):
            return "unexpected_rule"
        if rec.rule == "DstPort":
            return "port_blocked"
        if rec.kind == "dial_error":
            return "dial_failed"
        return {"DIRECT": "direct_unexpected", "REJECT": "group_reject"}.get(rec.node, "by_process")
    if record_condition(rec, rec.rule, rec.payload) is False:
        if rec.has_sniff:
            return "condition_mismatch"
        # 只有日志：规则可能是按嗅探到的名字匹配的，日志里看不到。组和按规则内容推出的组不同，照样不通过
        guess = _payload_target(rec, exp)
        if guess is not None and rec.group != guess:
            return "mismatch"
        return "condition_unverified"
    ads_remote = rec.rule == "GeoSite" and rec.payload.lower() == "category-ads-all"
    if expected is not None and rec.group != expected:
        # 先比组：组错了就是错了，不管最后是 DIRECT 还是别的（第 33 轮 F03：以前 Google[DIRECT] 先归到“选中的是直连”）
        return "ads_over_product" if ads_remote else "mismatch"
    if facts is not None and not facts.has_rule(rec):
        # 组对了（或者没有专门规则），但这一版配置里没有这条“类型 + 内容 + 组”：Match → Claude、DomainSuffix(ai) → Claude、
        # GeoSite(不存在的集合) → 国外默认，以前只要组名对就算符合（第 34 轮 D6-04）
        return "unexpected_rule"
    if rec.kind == "dial_error":
        if expected is None and not (ads_remote or rec.rule in ("GeoSite", "GeoIP", "Match")):
            return "unexpected_rule"
        return "dial_failed"
    if facts is not None and rec.node == "DIRECT" and rec.group not in facts.direct_default and rec.group != "DIRECT":
        # 组顺着成员根本选不到 DIRECT 的，是配置被改过；菜单里有 DIRECT、默认不是它的（Grok 等组的最后一项），待确认。
        # Claude 组 2026-12-13 起没有 DIRECT（使用者定的），Claude 最后是 DIRECT 归前一种
        return "direct_unexpected" if rec.group not in facts.direct else "direct_selected"
    if facts is not None and rec.node == "REJECT" and rec.group not in facts.reject_ok:
        # 组对了，组里最后却是 REJECT：组空了（empty-fallback）或者别的原因；不能当成已经转发（第 33 轮 F03）
        return "group_reject"
    if expected is not None:
        return "ok"
    if ads_remote:
        return "ads_upstream"
    if rec.group == "国内直连" and rec.rule in ("GeoSite", "GeoIP"):
        return "fallback_cn"
    if rec.group == "国外默认" and (rec.rule == "Match" or (rec.rule == "GeoSite" and rec.payload.lower().startswith("geolocation"))):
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


# docs/09 第 0c 节第 1 步的目标网站（第 33 轮 F05）；第 2 步是统一源里应进 Claude 组的主机
STEP1_SITE = "cloudflare-quic.com"
# 第 2 步只认 claude.ai 自己（第 36 轮 D8-04：以前凡是交给 Claude 组的都算，12-12 起 Stripe、Intercom、Sift 整家也进 Claude 组，
# 别家网页的付款、客服连接就能替 Claude 签“符合本步”）
STEP2_SITE = "claude.ai"


def _is_ip(text: str) -> bool:
    try:
        ipaddress.ip_address(text)
        return True
    except ValueError:
        return False


def step_relation(step: int, r: Record, exp) -> Optional[str]:
    """这条记录和第 step 步的关系（第 34 轮 D6-03、D6-04）：None 不属于；"in" 属于；"unclear" 关联不明。
    只看 UDP。规则用的名字（rule_host：有嗅探到的名字时是它）指向这一步的网站，原来的目标也指向它（或者原来的目标只是地址），
    才算属于；两个名字只有一个指向这一步的网站时，说不清这条连接是去哪个网站的，算关联不明（以前任一个名字对上就算，
    判组时却用另一个名字：claude.ai 嗅探成 google.com、按 Google 规则走 Google，第 2 步也算通过）。"""
    if r.net != "UDP":
        return None
    if step == 1:
        def hit(h):
            return h == STEP1_SITE or h.endswith("." + STEP1_SITE)
    else:
        def hit(h):
            return h == STEP2_SITE or h.endswith("." + STEP2_SITE)
    by_rule, by_host = hit(r.rule_host), hit(r.host)
    if not (by_rule or by_host):
        return None
    return "in" if by_rule and (by_host or _is_ip(r.host)) else "unclear"


def step_evidence(r: Record, cat: str, facts: "ConfigFacts") -> str:
    """一条属于这一步的记录算什么证据（第 34 轮 D6-01–D6-03）：
    fail 反例——最后是 DIRECT、组是 DIRECT，或者是“不通过”的几类、待确认的直连（以前排除法：国内直连[DIRECT]、
      广告拦截上游的 DIRECT[DIRECT] 都不在“不通过”的几类里，就算符合本步）；
    good 正证据——看得到最后的节点（不是 DIRECT / REJECT）、规则条件核对得上的转发；或者是该拒绝它的那条拒绝。
      没有专门规则的主机（第 1 步的网站），走的是兜底规则（GeoSite geolocation-!cn / Match → 国外默认）或兜底的拒绝，
      本来就没有条件可核对，规则在这一版配置里就算；
    neutral 只是拨号失败（交给了对的组）：不算正证据，也不算反例（只有拨号失败不能通过，D6-02）；
    weak 其余（只见组名、组里最后是 REJECT、广告集合拦截、条件核对不了……）：证据不足。"""
    if cat in BAD or cat == "direct_selected" or "DIRECT" in (r.node, r.group):
        return "fail"
    if cat == "dial_failed":
        return "neutral"
    if cat == "udp_rejected":
        if r.rule == "Match":
            return "good"
        cond = facts.guard_condition(r.payload)
        if cond and (cond[0] in ("GeoSite", "GeoIP") or record_condition(r, *cond) is True):
            return "good"
        return "weak"
    # 最后的出站是 REJECT、REJECT-DROP，或者还是一个组的名字（链没读全）：不算看到了转发（第 36 轮 D8-05）
    if cat in ("ok", "fallback_foreign") and r.node and r.node not in (r.group, "REJECT", "REJECT-DROP") \
            and (facts is None or r.node not in getattr(facts, "groups", ())):
        if cat == "fallback_foreign" or record_condition(r, r.rule, r.payload) is True:
            return "good"
    return "weak"


def step_verdict(step: int, rows: List[dict], stats: dict) -> Tuple[str, List[str]]:
    """第 0c 节第 1、2 步的判定。rows 是属于这一步（或关联不明）的 UDP 记录（analyze 汇总过的行，每行的证据已经逐条定好）。
    返回 (结论, 说明)。有一条反例就不通过；没有反例时，每一行都是正证据（拨号失败的行除外）、没有关联不明、
    没有读不出来的行，才算符合本步；有记录却没有一条正证据的，证据不足。"""
    if not rows:
        notes = ["没有这一步目标主机的 UDP 记录（只有 TCP、或者只看到网页打开了，都算未取样）"]
        if stats.get("unparsed"):
            notes.append(f"记录文件里有 {stats['unparsed']} 行像连接记录却读不出来，里面可能就有")
        return "未取样", notes
    fail = [x for x in rows if x["evidence"] == "fail"]
    if fail:
        return "不通过", [f"{x['host']}{_sniff_text(x)}：{CATEGORY_ZH[x['category']]}（{_rule_text(x)} → {x['group']}"
                          f"{'[' + _join(x['nodes']) + ']' if x['nodes'] else ''}）" for x in fail]
    unclear = [x for x in rows if x["relation"] == "unclear"]
    weak = [x for x in rows if x["relation"] == "in" and x["evidence"] == "weak"]
    good = [x for x in rows if x["relation"] == "in" and x["evidence"] == "good"]
    dial = [x for x in rows if x["relation"] == "in" and x["evidence"] == "neutral"]
    if unclear or weak or not good or stats.get("unparsed"):
        notes = [f"{x['host']}{_sniff_text(x)}：关联不明——原来的目标和规则用的名字指向不同的网站，说不清这条是不是这一步的"
                 for x in unclear]
        notes += [f"{x['host']}：{'只见组名，看不到最后的节点' if x['category'] in ('ok', 'fallback_foreign') and not x['nodes'] else CATEGORY_ZH[x['category']]}"
                  f"（{_rule_text(x)} → {x['group']}）" for x in weak]
        if not good:
            notes.append("没有一条能核对的正证据（看得到最后节点的转发，或该拒绝它的那条拒绝）"
                         + ("：只有拨号失败" if dial and not weak and not unclear else ""))
        if stats.get("unparsed"):
            notes.append(f"记录文件里有 {stats['unparsed']} 行像连接记录却读不出来，可能漏看了这一步的记录")
        return "证据不足", notes
    forwarded = sum(x["count"] for x in good if x["category"] != "udp_rejected")
    rejected = sum(x["count"] for x in good if x["category"] == "udp_rejected")
    return "符合本步", [f"UDP 转发 {forwarded} 条、被该拒绝它的那条拒绝 {rejected} 条、交给了对的组但拨号失败 "
                        f"{sum(x['count'] for x in dial)} 条（拨号失败不算证据）"
                        "（“拒绝符合预期”和“UDP 成功转发”是两件事：拒绝说明不了订阅上补的 udp 起了作用）",
                        "只说明读到的这些记录；节点只认名字，真实出口在哪个地区要另看"]


def analyze(records: List[Record], m, plan, service: Optional[str] = None, facts: Optional[ConfigFacts] = None,
            stats: Optional[dict] = None, step: Optional[int] = None):
    exp = Expectation(plan)
    facts = facts or ConfigFacts(m, plan)
    label, groups = resolve_service(m, service)
    stats = dict(stats or {})
    rows = OrderedDict()
    for r in records:
        e = exp.target(r.rule_host)
        cat = classify(r, e, facts, exp)
        # 先逐条判、再按结论分桶：同一批记录换个先后，结论和退出码都一样（第 32 轮 R03）。
        # 属不属于这一步、算什么证据也逐条定，放进分桶的依据（第 34 轮 D6-03：以前取同一桶第一条的，节点也在桶里合并，
        # 一条只见组名的记录借另一条的节点就成了“看得到节点”）
        rel = step_relation(step, r, exp) if step else None
        ev = step_evidence(r, cat, facts) if rel else ""
        key = (r.host, r.sniff_host, r.net, r.kind, r.rule, r.payload, r.group, cat, rel, ev)
        if key not in rows:
            rows[key] = {"host": r.host, "net": r.net, "kind": r.kind, "rule": r.rule, "payload": r.payload, "group": r.group,
                         "expected": e, "category": cat, "count": 0, "relation": rel, "evidence": ev,
                         "nodes": set(), "processes": set(), "files": set(), "sniff": set()}
        x = rows[key]
        x["count"] += 1
        if r.node and r.node != r.group:
            x["nodes"].add(r.node)
        if r.process:
            x["processes"].add(r.process)
        if r.source:
            x["files"].add(r.source)
        if r.sniff_host and r.sniff_host != r.host:
            x["sniff"].add(r.sniff_host)
    by_cat = defaultdict(list)
    for x in rows.values():
        by_cat[x["category"]].append(x)
    for v in by_cat.values():
        v.sort(key=lambda x: (-x["count"], x["host"], x["net"], x["rule"], x["payload"], x["group"]))
    result = {"label": label, "groups": groups, "records": len(records),
              "hosts": len({r.host for r in records}), "by_cat": by_cat, "stats": stats, "step": step}
    if step:
        result["step_verdict"] = step_verdict(step, [x for x in rows.values() if x["relation"]], stats)
    return result


def exit_code(result) -> int:
    if result.get("step"):
        return {"不通过": 1, "符合本步": 0}.get(result["step_verdict"][0], 3)
    cats = result["by_cat"]
    if any(cats.get(k) for k in BAD):
        return 1
    if any(cats.get(k) for k in UNSURE) or (result.get("stats") or {}).get("unparsed"):
        return 3
    return 0


def _rule_text(x):
    text = f"{x['rule']}({x['payload']})" if x["payload"] else x["rule"]
    if x.get("kind") == "dial_error":
        text += " 拨号失败"
    return f"[{x['net']}] {text}" if x.get("net") else text


def _sniff_text(x):
    return f"（嗅探到 {_join(x['sniff'])}）" if x.get("sniff") else ""


def _join(values, limit=3):
    v = sorted(values)
    return "、".join(v[:limit]) + ("…" if len(v) > limit else "")


def share_summary(result, m) -> List[str]:
    """可以发给别人的摘要（第 36 轮 D8-15）：只有步骤、结论、各类的行数和记录数、读不出来的行数、退出码；
    不写主机名、嗅探到的名字、节点名、进程、文件名、来源地址。细节在后面，只在本机看。"""
    st = result.get("stats") or {}
    S = ["## 可以发给别人的摘要", "",
         f"- 对照的统一源版本：{m.project['project']['source_version']}；退出码 {exit_code(result)}"]
    if result.get("step"):
        S.append(f"- docs/09 第 0c 节第 {result['step']} 步：**{result['step_verdict'][0]}**")
    cats = result["by_cat"]
    S += [f"- {zh}：{len(cats.get(k, []))} 行，{sum(x['count'] for x in cats.get(k, []))} 条记录"
          for k, zh in CATEGORY_ZH.items() if cats.get(k)]
    if st:
        S.append(f"- 读出来 {st.get('parsed', 0)} 行（拨号失败 {st.get('dial_errors', 0)} 行），读不出来 {st.get('unparsed', 0)} 行，"
                 f"连接快照 {st.get('snapshot', 0)} 个")
    S += ["", "---", "",
          "**以下是本机细节：有访问过的网站、节点名、进程和文件名。不要整份转发；要别人帮忙看时，发上面的摘要，"
          "对方要哪一行再单独挑出来、把不相干的删掉。**", ""]
    return S


def render(result, m, files) -> str:
    L = ["# 连接记录分析", ""]
    L += share_summary(result, m)
    st = result.get("stats") or {}
    L.append(f"- 记录文件：{', '.join(os.path.basename(f) for f in files)}；共 {result['records']} 条记录，{result['hosts']} 个不同主机")
    if st:
        L.append(f"- 日志里像连接记录的 {st.get('candidates', 0)} 行：读出来 {st.get('parsed', 0)} 行（其中拨号失败 "
                 f"{st.get('dial_errors', 0)} 行），**读不出来 {st.get('unparsed', 0)} 行**；连接快照里 {st.get('snapshot', 0)} 个连接")
    L.append(f"- 对照的统一源版本：{m.project['project']['source_version']}")
    if result["label"]:
        L.append(f"- 本次测试的对象：{result['label']}（只用来标出和排序，不是验收模式）")
    L.append("")
    if result.get("step"):
        verdict, notes = result["step_verdict"]
        L.append(f"## docs/09 第 0c 节第 {result['step']} 步：**{verdict}**")
        L.append("")
        L += [f"- {n}" for n in notes]
        L.append("")
    L.append("## 结论")
    L.append("")
    cats = result["by_cat"]
    for k, zh in CATEGORY_ZH.items():
        items = cats.get(k, [])
        # 一行是按（主机、网络、规则、组）合并的，同一个主机的 TCP、UDP 是两行：行数和主机数分开写（第 33 轮 F03）
        L.append(f"- {zh}：{len(items)} 行，{len({x['host'] for x in items})} 个主机，{sum(x['count'] for x in items)} 条记录")
    L.append("")
    code = None if result.get("step") else exit_code(result)
    if code == 1:
        L.append("**有不通过的连接。** 先确认客户端正在用的是这一版生成的配置（`dist/manifest.json` 的版本），"
                 "如果版本一致，把开头的摘要发回来排查（细节留在本机）。")
        L.append("")
    elif code == 3:
        L.append("**没有不通过的，但不能算符合**：有待确认、证据不足的记录，或者有读不出来的行（见上面）。")
        L.append("")
    if st.get("unparsed"):
        L.append(f"**有 {st['unparsed']} 行像连接记录却读不出来**（不在这里显示内容：里面有来源地址）。可能是 App 的日志格式不同，"
                 "这几行里有没有要看的连接，这份报告说不清。")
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
            host = f"`{x['host']}`" + (f"（嗅探到 {_join(x['sniff'])}）" if x.get("sniff") else "")
            L.append(f"| {host} | " + (f"{x['expected'] or '（没有专门规则：由 GeoSite / GeoIP / Match 兜底）'} | " if with_expected else "")
                     + f"{_rule_text(x)} | {x['group']} | {x['count']} | {_join(x['nodes'])} | {_join(x['processes'])} |")
        L.append("")

    table("mismatch", "与统一源不一致", "按统一源应进的组和实际命中的组不同。", True)
    table("condition_mismatch", "命中的规则条件对不上这个主机",
          "记录里命中的规则（或拒绝它的守卫）的条件，和这个主机、嗅探到的名字都对不上：客户端用的配置和这一版不一样，"
          "或者记录是拼起来的。请把开头的摘要发回来（细节留在本机）。", True)
    table("unexpected_rule", "命中了统一源里没有的规则", "通常说明客户端用的不是这一版配置。")
    table("udp_wrong_stage", "UDP 被拒绝，但拒绝它的不是它该进的组那一条",
          "这些 UDP 没被它该进的组那条规则、或紧跟那条的拒绝规则接住：拒绝它的是别的域名 / 地址段的拒绝规则，"
          "或者一路落到了最后的 MATCH,REJECT。结果仍是拒绝、没有直连，但说明客户端实际用的配置和这一版不一样"
          "（规则被覆写、脚本改过，或者不是这一版），请把开头的摘要发回来（细节留在本机）。", True)
    table("direct_unexpected", "组本来选不到 DIRECT，最后却是 DIRECT",
          "这一版配置里，这些组顺着成员选不到 DIRECT，连接记录里最后却是 DIRECT："
          "客户端改过配置（覆写、脚本、自己加的成员），或者用的不是这一版；也可能是订阅里有类型是 direct、名字像地区的条目"
          "（docs/06 待决第 30 项）。请把开头的摘要发回来（细节留在本机）。", True)
    table("direct_selected", "默认不直连的组，这次是 DIRECT（待确认）",
          "这些组的菜单里有 DIRECT（一般是最后一项），默认不选它；连接记录里最后是 DIRECT，说明当时选的是直连"
          "（或者订阅里有类型是 direct 的条目）。是你自己选的就没问题；不是的话，看看 App 有没有改过这个组的选择。"
          "docs/09 第 0c 节第 1、2 步里出现这种情况算不通过。", True)
    table("group_reject", "组对了，但组里最后是 REJECT（证据不足）",
          "规则交给了它该进的组，组里最后却是 REJECT：组是空的（订阅还没读进来、或者没有一个节点进这个组，"
          "组按 empty-fallback 拒绝），或者别的原因。不能当成已经转发，也不是 UDP 守卫的那种拒绝。", True)
    table("condition_unverified", "规则条件和日志里的主机对不上（证据不足）",
          "日志里只有原来的目标（多半是地址，或者 DNS 记下的名字），规则是按嗅探到的名字匹配的，日志里看不到那个名字；"
          "要核对的话，同时导出 /connections（里面有 sniffHost）。", True)
    table("ads_over_product", "上游广告集合拦截了产品规则里的主机（要复核）",
          "统一源把这些主机归给了业务组，但客户端先用上游广告集合拦掉了（上游新加的条目？）。确认是否误杀，"
          "需要的话加进 `source/adblock.yaml` 的误杀例外或自有拦截。", True)
    table("dial_failed", "交给了它该进的组，但拨号失败",
          "规则和组都对，节点没连上（日志里是拨号失败的警告）。这不算转发成功；同一个主机后面有没有成功的记录，看别的几张表。", True)
    table("udp_rejected", "UDP 被拒绝（组里选中的节点不能转发 UDP）",
          "这些是 UDP 连接（多是浏览器的 HTTP/3、语音视频通话）。它们该进的组当前选中的节点不能转发 UDP"
          "（HTTP、SSH、Snell v1/v2 类型的节点，或订阅里写了 `udp: false` 的节点），配置按设计在这里拒绝，"
          "不直连、也不换到别的组的出口；网页和多数 App 会自动改用 TCP，一般不影响使用。"
          "想让它们走 UDP，在“应进的组”里换一个能转发 UDP 的节点。“命中的规则”是 AND(…) 的，是紧跟在那个组的规则后面的守卫"
          "（已核对：正是“应进的组”那条规则的守卫，条件对得上这个主机）；是 Match 的，是最后的 MATCH,REJECT（没有专门规则的主机，"
          "“国外默认”选中的节点不能转发 UDP）。完整版的地区选到“负载均衡”时不会这样拒绝（docs/06 待决第 29 项）。", True)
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
        L.append("| 组 | 主机数 | 记录数 | 例子 |")
        L.append("|---|---|---|---|")
        for g in sorted(per_group, key=lambda g: (g not in target, -len({x['host'] for x in per_group[g]}), g)):
            xs = per_group[g]
            mark = "（本次测试对象）" if g in target else ""
            L.append(f"| {g}{mark} | {len({x['host'] for x in xs})} | {sum(x['count'] for x in xs)} | {_join({x['host'] for x in xs}, 4)} |")
        L.append("")
        if target and not any(g in target for g in per_group):
            L.append(f"**注意：没有任何连接进入 {'、'.join(sorted(target))}。** 可能是测试时没有产生新连接（先关掉浏览器或 App 再测），"
                     "也可能是这个服务的域名都没被收录。")
            L.append("")
    return "\n".join(L)


def write_private(path: str, text: str) -> None:
    """报告里有你访问过的网站和节点名：只让自己能读（macOS / Linux 上 600；Windows 上照常建文件，权限由系统决定）。"""
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    if os.name == "posix":
        # 文件原来就在、权限更宽时，O_CREAT 不会改它：打开以后、写之前就收紧（第 34 轮 D6-07：以前写完才 chmod，
        # 写到一半出错时文件留着原来的宽权限）
        os.fchmod(fd, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="+")
    ap.add_argument("--service", help="本次测试的服务 id（如 netflix）或组名（如 Netflix）；只用来标出、排序")
    ap.add_argument("--step", type=int, choices=(1, 2), help="按 docs/09 第 0c 节第 1 步（cloudflare-quic.com 的 UDP）"
                                                             "或第 2 步（Claude 的 UDP）判定")
    ap.add_argument("--out", help="报告写到这个文件（默认打印到屏幕；写文件时只让自己能读）")
    a = ap.parse_args(argv)
    m = load(ROOT)          # 含 local.yaml：分析的是你实际导入的配置（有 local.yaml 时是 dist/private 里那份）
    plan = build_plan(m)
    records, stats = read_all(a.files)
    if not records:
        extra = f"（有 {stats['unparsed']} 行像连接记录却读不出来）" if stats["unparsed"] else ""
        print("没有从记录文件里解析出任何连接" + extra + "。请确认是 /logs、/connections 的输出，或从“日志”页面复制的文本。",
              file=sys.stderr)
        return 2
    result = analyze(records, m, plan, a.service, stats=stats, step=a.step)
    report = render(result, m, a.files)
    if a.out:
        write_private(a.out, report + "\n")
        # 第 36 轮 D8-15：只有开头的摘要适合发给别人；“只让自己能读”只在 macOS / Linux 上由这里设好，Windows 上看系统怎么设
        perm = "已设成只让自己能读" if os.name == "posix" else "Windows 上没有替你改文件权限"
        print(f"报告已写入 {a.out}（{perm}）。开头“可以发给别人的摘要”一节可以外发；后面的细节有网站、节点名、进程，只在本机看，不要整份转发。")
    else:
        print(report)
    return exit_code(result)


if __name__ == "__main__":
    sys.exit(main())
