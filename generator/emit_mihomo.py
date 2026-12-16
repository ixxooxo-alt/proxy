"""mihomo（Clash Meta）产物：内核通用版 + 客户端托管版（Clash Verge Rev / CMFA）。
语法依据：mihomo v1.19.31 源码（config/config.go、adapter/outboundgroup/*）与 https://wiki.metacubex.one/config/"""
from __future__ import annotations

from typing import Dict, List, Tuple

import yaml

from .groups import GroupSpec, build_groups, interval_text, shared_filter_labels, simple_header
from . import home as home_mod
from .model import Model, Plan
from .util import Rule, check_regex_line_safe, covers

MODES = ["manual_first", "manual", "auto", "failover", "balance"]
PROVIDER_NAME = "订阅1"
SUB_PLACEHOLDER = "https://REPLACE-ME.invalid/请替换为你的订阅链接"
DOTLESS_NAME = "*"       # mihomo 的域名通配符：单独一个 * 只匹配不带点的主机名（homeproxy、nas）


def node_server_dns_policy(lan_suffixes: List[str]) -> dict:
    """proxy-server-nameserver-policy 的内容：节点自己的服务器地址是局域网里的名字时，交给系统 DNS 解析。

    节点的服务器地址（订阅里每个节点的 server）由 proxy-server-nameserver 解析。这个解析器有自己的一套策略，
    不看 nameserver-policy；direct-nameserver-follow-policy 也只管直连出口（v1.19.31 dns/resolver.go：
    ProxyResolver 的 main 取自 ProxyServer，policy 取自 ProxyServerPolicy）。所以只在 nameserver-policy 里写
    “局域网后缀 → system”是不够的：服务器地址是 gateway.lan、proxy.home.arpa 的节点（自己搭在家里 / 公司内网的代理）
    会被拿去问国内的公共 DNS，查不到，节点不可用，内部的名字还发给了外面（2026-10-05 审核 r10 的 R10-F01）。
    两类名字，与 sing-box 那边的 is_lan_name 判断相同：
      - 以局域网后缀结尾的（+.lan 这种写法同时匹配 lan 本身和它下面的任意多级）；
      - 不带点的主机名（单独一个 *）。
    公网域名的节点不受影响，仍由 proxy-server-nameserver 解析（2026-12-06 起是一组普通 DNS，project.yaml 的 node_server_dns）。"""
    return {
        ",".join("+." + s for s in lan_suffixes): ["system"],
        DOTLESS_NAME: ["system"],
    }


def direct_default_groups(m: Model) -> set:
    """默认直连的组（国内直连、Apple 那几个组，2026-10-07 起还有 Bilibili 港澳台，2026-12-06 起还有 Apple AI）：
    组的首选是 DIRECT 或“国内直连”组（Apple AI、Apple Push 首选写的是“国内直连”，效果和 DIRECT 一样）。"""
    return {g.name for g in m.groups if g.direct_by_default} | {"DIRECT"}


def product_dns_policy(m: Model, plan: Plan) -> List[Tuple[str, bool]]:
    """nameserver-policy 里“走代理组的产品域名”这一层。返回 [(域名写法, True = 交给境外 DNS / False = 交给国内 DNS)]，
    按产品规则的先后。

    为什么要有（2026-10-07，GPT 审核 r13 的 R13-F01；待决事项第 16 项，用户选了“改”）：以前 nameserver-policy 只有
    “局域网后缀 → system”“geosite:cn,private → 国内 DNS”两条，上游国内域名集合收了、规则又交给代理组的域名（qwen.ai、
    google.cn、bilibili.tv、一批微软下载主机……）由国内 DNS 解析。以为只有设备发来的 TXT 这类查询会受影响，其实不止：
    mihomo v1.19.31 转发 UDP 时，几乎所有代理协议都先用默认解析器在本机解析目标域名（adapter/outbound/base.go 的
    ResolveUDP），WireGuard 这类出站连 TCP 也是（wireguard.go 的 DialContext）——这些域名就被交给了国内 DNS。
    官方内核实测见 handoff/notes/r13_review_probes.*。

    做法和 sing-box 的 dns_layers 一样按覆盖关系分层，只是“归哪一类”看的是规则交给的组默认直连不直连：
      - 默认走代理的组（国外默认、Google、Microsoft……）→ 境外 DNS；
      - 默认直连的组（国内直连、Apple、Apple Music/TV、Apple Push，2026-10-07 起还有 Bilibili 港澳台，2026-12-06 起还有 Apple AI）里，被更宽的
        “走代理”规则覆盖的那些 → 国内 DNS（例如 microsoft.com 下的 delivery.mp.microsoft.com）；最外层的默认直连规则不写，
        和以前一样由后面的 geosite:cn 或默认的 nameserver 管。
    默认直连的组不能算进“境外 DNS”：mihomo 的直连连接也按 nameserver-policy 解析（direct-nameserver-follow-policy），
    算进去的话 Apple 默认直连时会拿境外 DNS 的结果、可能变慢。sing-box 那边把它们算作走代理的一类，是因为它的直连出站
    另由 route.default_domain_resolver（国内 DNS）解析，和这里不同。
    写成一条一条的域名：mihomo 把相邻的普通域名写法合成一棵域名树，树里越具体的越优先、不看先后
    （v1.19.31 dns/resolver.go 的 makePolicy、component/trie/domain.go 的 search），和路由规则“更具体的优先”一致；
    geosite: 的条目各自单独、按书写顺序，所以这一层要写在 geosite:private、geosite:cn 之前（2026-10-07 以前这两个
    集合合成一条 geosite:cn,private）。
    关键词规则写不进域名树；现在的产品规则里没有，有了就报错，要另想办法。"""
    direct = direct_default_groups(m)
    # 固定直连的服务（组是 DIRECT：公开规则里只有系统联网检测；local.yaml 的 extra_services 也可以写）一起参加分层：
    # 被更宽的“走代理”规则覆盖的那部分交给国内 DNS（第三份全项目复核 F03：以前不看它们，local.yaml 里写在
    # microsoft.com 之下的直连域名，设备查询和直连拨号都问境外 DNS）
    fixed_direct = [r for r in plan.lan_for("mihomo") if r.service != "lan" and r.target == "DIRECT"]   # 只写给别的客户端的不算（R22-F05）
    rules = [r for r in plan.exceptions_for("mihomo") + plan.product_for("mihomo") + fixed_direct if r.kind in ("domain", "suffix", "keyword")]
    keyword = [f"{r.value} → {r.target}" for r in rules if r.kind == "keyword"]
    if keyword:
        raise ValueError("mihomo 的 nameserver-policy 写不了关键词规则，产品规则里出现了：" + "、".join(keyword))
    is_direct = {id(r): r.target in direct for r in rules}
    depth: Dict[int, int] = {}

    def depth_of(r: Rule, stack=()) -> int:
        if id(r) in depth:
            return depth[id(r)]
        if id(r) in stack:
            raise ValueError(f"规则覆盖关系成环：{r.kind},{r.value}")
        d = 0
        for b in rules:
            if b is not r and covers(b.kind, b.value, r.kind, r.value) and not covers(r.kind, r.value, b.kind, b.value):
                d = max(d, depth_of(b, stack + (id(r),)) + (1 if is_direct[id(b)] != is_direct[id(r)] else 0))
        depth[id(r)] = d
        return d

    out: List[Tuple[str, bool]] = []
    seen = set()
    for r in rules:
        if is_direct[id(r)] and depth_of(r) == 0:
            continue
        pattern = ("+." + r.value) if r.kind == "suffix" else r.value
        if pattern in seen:
            continue
        seen.add(pattern)
        out.append((pattern, not is_direct[id(r)]))
    return out


class _Dumper(yaml.SafeDumper):
    """映射用块格式、纯标量列表用行内格式：既好读又紧凑。"""


def _repr_list(dumper, data):
    flow = all(not isinstance(x, (list, dict)) for x in data)
    return dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=flow)


_Dumper.add_representer(list, _repr_list)


def _y(obj, dumper=None) -> str:
    return yaml.dump(obj, Dumper=dumper or _Dumper, allow_unicode=True, sort_keys=False, width=1000, default_flow_style=False)


class _DnsDumper(_Dumper):
    """dns 段：同一份服务器列表出现多次时，第一次写成锚点（&dns-foreign / &dns-domestic），之后用别名引用——
    nameserver-policy 里几百条产品域名不必每条都把两个地址抄一遍。只有同一个 Python 列表对象才会这样写。"""
    ANCHORS: Dict[Tuple[str, ...], str] = {}

    def generate_anchor(self, node):
        if isinstance(node, yaml.SequenceNode):
            name = self.ANCHORS.get(tuple(x.value for x in node.value))
            if name:
                return name
        return super().generate_anchor(node)


def _scalar(s: str) -> str:
    out = yaml.safe_dump(s, allow_unicode=True, width=10000).strip()
    if out.endswith("\n..."):
        out = out[:-4].strip()
    if out.endswith("..."):
        out = out[:-3].strip()
    return out


def rule_line(r: Rule) -> str:
    t = r.target
    if r.kind == "domain":
        return f"DOMAIN,{r.value},{t}"
    if r.kind == "suffix":
        return f"DOMAIN-SUFFIX,{r.value},{t}"
    if r.kind == "keyword":
        return f"DOMAIN-KEYWORD,{r.value},{t}"
    if r.kind == "ip4":
        return f"IP-CIDR,{r.value},{t},no-resolve"
    if r.kind == "ip6":
        return f"IP-CIDR6,{r.value},{t},no-resolve"
    raise ValueError(r.kind)


# 内置出口：本身就能接 UDP（DIRECT、REJECT 的 SupportUDP 是 true，v1.19.31 adapter/outbound/direct.go、reject.go），后面不用跟拒绝规则
BUILTIN_TARGETS = ("DIRECT", "REJECT", "REJECT-DROP")
# 订阅上只给“常见协议、而且没写 udp 这个键”的节点补 udp: true（使用者 2026-12-08 选的 ②，docs/00）。
# 写了 udp: false 的、Snell（v1/v2 写了 udp 会构造失败，整份订阅读不进来）、HTTP / SSH（写死不能）、别的类型都不动。
# override 里的 udp 先于 override-expr 执行（v1.19.31 adapter/provider/override.go 的 Apply），所以不能再写无条件的 udp。
# override-expr 从 v1.19.29 起有（官方仓库 6d96163e 最早被 v1.19.29 包含，docs/08 第 29 轮）
UDP_OVERRIDE_EXPR = ('(select((.type == "ss" or .type == "vmess" or .type == "vless" or .type == "trojan") '
                     'and (has("udp") | not)) | .udp) = true')
# 订阅里不是代理节点的四种类型，读订阅时按类型排除（使用者 2026-12-12 选的待决第 30 项 ②，docs/00）。
# mihomo 的订阅里能写 direct、dns、reject、rematch（v1.19.31 adapter/parser.go 的 ParseProxy）；地区组只按名字筛，
# 名字像“香港 01”的 direct 条目会进香港组，选到它就是直连。exclude-type 在解析每一条之前按 type 比较、不分大小写
# （v1.19.31 adapter/provider/provider.go 的 NewProxiesParser：strings.Split(excludeType, "|")、strings.EqualFold），
# 所以写坏的 rematch 条目（缺目标字段，解析会失败、整个订阅一个节点都读不进来）也在解析前就被排除。
# 同一处还有一个副作用：开了 exclude-type 以后，没写 type、或 type 不是文字的条目直接略过（不开时这种条目解析失败，整个订阅报错）。
# 官方 v1.19.31 实测：handoff/notes/r22_draft7/mihomo_sub_probe.py（四种类型、缺目标的 rematch、大写写法）
MIHOMO_EXCLUDE_TYPES = "direct|dns|reject|rematch"
# 简易版直接用订阅的组（国外默认、PayPal·美国固定、七个地区、境外DNS）在组上也写同样的 exclude-type（使用者 2026-12-13 选的
# 待决第 31 项 ②，docs/00）：FlClash 的“自定义配置”入口重新拼订阅时丢掉订阅上的 exclude-type，组上这一层它保留。
# 组上这一层是另一处代码（v1.19.31 adapter/outboundgroup/groupbase.go 的 NewGroupBase、GetProxies）：节点读进来以后，
# 按 strings.Split(ExcludeType, "|") 拆开，和每个成员的 p.Type().String()（Direct、Dns、Reject、Rematch，constant/adapters.go）
# 用 strings.EqualFold 比，不去空格；对组装后的全部成员生效，组自己写明的 proxies 也算（parser.go 把它们包成一个订阅放在最前）；
# 筛空了返回 empty-fallback（这些组都写了 REJECT）。所以写了 DIRECT、REJECT 的组不能写它（会把这两个选项也排掉）。
# 它救不了写坏的 rematch 条目让整个订阅读不进来（那在读订阅时，组这一层在后面），也救不了“自定义配置”丢掉的 override-expr。
# 完整版冻结，不写。官方内核上用虚构订阅的核对按使用者 12-13 的要求放到最后一起跑（docs/08 第 36 轮）。
MIHOMO_GROUP_EXCLUDE_TYPES = MIHOMO_EXCLUDE_TYPES


def udp_guard(line: str) -> str:
    """紧跟在一条规则后面的“同样的条件、并且是 UDP 就拒绝”。

    v1.19.31 tunnel/tunnel.go 的 match()：UDP 命中一条规则、出口当前选中的节点又不能转发 UDP 时，跳过这条接着往下找，
    最后返回 DIRECT——UDP 就从别的组的出口出去，或者直连（第 28 轮审核，官方内核复现）。下一条就是这条拒绝规则，
    条件和上一条相同，上一条命中而被跳过时它一定命中，REJECT 能接 UDP，所以停在这里：不换出口、不直连，
    日志和连接记录里看得到是哪一条（AND(((Network,udp) && (DomainSuffix,claude.ai)))）。TCP 在 NETWORK,UDP 那里就不命中。
    使用者 2026-12-08 选的 ②：每条都跟一条（不按段合并），被拒绝的连接也能对到具体的规则（docs/00、docs/08 第 29 轮）。"""
    parts = line.split(",")
    no_resolve = parts[-1] == "no-resolve"
    if no_resolve:
        parts = parts[:-1]
    if len(parts) != 3 or parts[0] in ("MATCH", "AND", "OR", "NOT", "SUB-RULE") or parts[2] in BUILTIN_TARGETS:
        raise ValueError(f"不该给这条规则加 UDP 拒绝：{line}")
    cond = ",".join(parts[:2] + (["no-resolve"] if no_resolve else []))
    return f"AND,((NETWORK,UDP),({cond})),REJECT"


def needs_udp_guard(line: str) -> bool:
    parts = line.split(",")
    if parts[-1] == "no-resolve":
        parts = parts[:-1]
    return parts[0] != "MATCH" and parts[-1] not in BUILTIN_TARGETS


FILTER_MARK = "NODEFILTERPLACEHOLDER"      # 先占位，写出 YAML 后再换成正则或锚点引用（见 _filter_lines）
EXCLUDE_MARK = "NODEEXCLUDEPLACEHOLDER"    # 同上，排除筛选（家宽版不轮香港的轮换）


def _group_dict(m: Model, g: GroupSpec, simple: bool = False) -> dict:
    hc = m.hc
    d = {"name": g.name, "type": g.kind}
    if g.members:
        d["proxies"] = list(g.members)
    if g.tiered:
        # 家宽版（2026-12-13）：几条筛选用反引号连成一条（_tiered_filter），写法和下面按一条筛选的组相同
        if g.nodes is not None:
            raise ValueError(f"mihomo：组 {g.name} 不能同时有 nodes 和 tiered")
        d["include-all-providers"] = True
        d["filter"] = FILTER_MARK
        if g.exclude is not None:
            # 审核第 5 轮 A′（2026-12-16）：不轮香港的轮换，筛选沿用同起点的轮换，再排除名字只指向香港的节点（home.for_mihomo）
            d["exclude-filter"] = EXCLUDE_MARK
        d["empty-fallback"] = "REJECT"
        bad = [x for x in (g.members or []) if x.upper() in ("DIRECT", "REJECT")]
        if bad:
            raise ValueError(f"mihomo 家宽版：组 {g.name} 写明了 {bad}，又要按类型排除（会把它们也排掉）")
        d["exclude-type"] = MIHOMO_GROUP_EXCLUDE_TYPES
    elif g.exclude is not None:
        raise ValueError(f"mihomo：组 {g.name} 只有分档筛选的组才能写排除筛选")
    if g.nodes is not None:
        d["include-all-providers"] = True
        d["filter"] = FILTER_MARK
        d["empty-fallback"] = "REJECT"          # 筛选为空时明确拒绝，不静默 DIRECT（默认 COMPATIBLE 等同直连）
        if simple:
            bad = [x for x in (g.members or []) if x.upper() in ("DIRECT", "REJECT")]
            if bad:
                raise ValueError(f"mihomo 简易版：组 {g.name} 写明了 {bad}，又要按类型排除（会把它们也排掉）")
            d["exclude-type"] = MIHOMO_GROUP_EXCLUDE_TYPES   # 见 MIHOMO_GROUP_EXCLUDE_TYPES 的说明
    if g.kind in ("url-test", "fallback", "load-balance"):
        d["url"] = hc["url_https"]
        d["expected-status"] = str(hc["expected_status"])
        d["interval"] = g.interval_s or hc["interval_s"]
        d["timeout"] = hc["timeout_ms"]
        d["lazy"] = bool(hc["lazy"])
    if g.kind == "url-test":
        d["tolerance"] = hc["tolerance_ms"]
    if g.kind == "fallback":
        d["max-failed-times"] = hc["max_failed_times"]
    elif g.max_failed_times:
        # 简易版的“境外DNS”（url-test）：几个连接接连失败就马上重测，不等 1 小时一次的检查（v1.19.31 groupbase.go 的 onDialFailed；
        # 默认是 5 次，docs/10 第 5.3 节的实测）
        d["max-failed-times"] = g.max_failed_times
    if g.kind == "load-balance":
        d["strategy"] = "consistent-hashing"
    if g.hidden:
        d["hidden"] = True
    icon = m.icon_url(g.name)
    if icon:
        d["icon"] = icon                          # 图标只影响显示（Clash Verge Rev 等界面读取），不影响分流
    return d


class _Filters:
    """节点筛选正则。同一条正则（每个地区的自动 / 故障转移 / 负载均衡三个组、PayPal 固定入口用的美国正则）只写一次：
    第一次出现时定义 YAML 锚点（&flt-hk），之后用别名（*flt-hk）引用。锚点 / 别名是 YAML 标准写法，
    mihomo（go-yaml）和 Clash Verge Rev 读取时会展开；这样每条约 10 KB 的正则不用重复几十遍。"""

    def __init__(self, groups: List[GroupSpec], region_ids: List[str]):
        count: dict = {}
        for g in groups:
            if g.nodes is not None and not g.nodes.any_of:
                rx = g.nodes.final_regex()
                check_regex_line_safe(rx)          # 含反引号时 mihomo 会把它拆成多条正则
                count[rx] = count.get(rx, 0) + 1
        labels = shared_filter_labels(groups, region_ids)
        self.name = {rx: "flt-" + labels[rx] for rx, n in count.items() if n > 1}
        # 家宽版：几个组用同一串分档筛选时也只写一次。2026-12-14 起是跨地区轮换和它第一个地区的池子（锚点名取第一条筛选的标签，
        # 如 tier-hk-normal）；2026-12-16 起（审核第 5 轮 A′）是不轮香港的轮换和同起点的轮换（锚点名 chain-地区，如 chain-tw）。
        # 排除筛选（不轮香港的 6 条共用一条）同样只写一次（锚点名取它的标签，如 no-hk）
        tcount: dict = {}
        tname: dict = {}
        xcount: dict = {}
        for g in groups:
            if g.tiered:
                rx = _tiered_text(g)
                tcount[rx] = tcount.get(rx, 0) + 1
                tname.setdefault(rx, ("chain-" + g.region) if g.role in ("home_chain", "home_chain_no_hk")
                                 else "tier-" + g.tiered[0].label)
            if g.exclude is not None:
                rx = g.exclude.final_regex()
                check_regex_line_safe(rx)
                xcount.setdefault(rx, [g.exclude.label, 0])[1] += 1
        self.tier_name = {rx: tname[rx] for rx, n in tcount.items() if n > 1}
        self.tier_name.update({rx: lab for rx, (lab, n) in xcount.items() if n > 1})
        if len(set(self.tier_name.values())) != len(self.tier_name):
            raise ValueError(f"mihomo 家宽版：分档筛选的锚点名重复 {sorted(self.tier_name.values())}")
        if set(self.tier_name.values()) & set(self.name.values()):
            raise ValueError("mihomo：分档筛选和单条筛选的锚点名重复")
        self.defined: set = set()

    def tiered_line(self, g: GroupSpec) -> str:
        return self._anchored("filter", _tiered_text(g))

    def exclude_line(self, g: GroupSpec) -> str:
        return self._anchored("exclude-filter", g.exclude.final_regex())

    def _anchored(self, key: str, rx: str) -> str:
        anchor = self.tier_name.get(rx)
        if anchor is None:
            return f"{key}: " + _scalar(rx)
        if anchor in self.defined:
            return f"{key}: *{anchor}"
        self.defined.add(anchor)
        return f"{key}: &{anchor} " + _scalar(rx)

    def line(self, nf) -> str:
        if nf.any_of:
            # 几条正则任一条匹配就算（简易版的“境外DNS”）：用反引号连起来，mihomo 按反引号拆成多条、取并集
            # （v1.19.31 adapter/outboundgroup/groupbase.go 的 NewGroupBase、GetProxies）。每一条都不含反引号（上面的检查）
            for rx in nf.any_of:
                check_regex_line_safe(rx)
            return "filter: " + _scalar("`".join(nf.any_of))
        rx = nf.final_regex()
        anchor = self.name.get(rx)
        if anchor is None:
            return "filter: " + _scalar(rx)
        if anchor in self.defined:
            return f"filter: *{anchor}"
        self.defined.add(anchor)
        return f"filter: &{anchor} " + _scalar(rx)


def _tiered_text(g: GroupSpec) -> str:
    """家宽版：组的几条筛选用反引号连成一条（mihomo 按反引号拆开，按先后排节点；v1.19.31 groupbase.go）。每条都不能含反引号。"""
    for f in g.tiered:
        check_regex_line_safe(f.final_regex())
    return "`".join(f.final_regex() for f in g.tiered)


GEOX_URLS = {
    "geoip": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geoip.dat",
    "geosite": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geosite.dat",
    "mmdb": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/geoip.metadb",
    "asn": "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@release/GeoLite2-ASN.mmdb",
}


def geox_hosts() -> List[str]:
    """内核下载 GEO 数据（geox-url）用到的主机，按出现的先后、去重。"""
    return list(dict.fromkeys(u.split("://", 1)[1].split("/", 1)[0] for u in GEOX_URLS.values()))


def build_rules_text(m: Model, plan: Plan, dns_group: str = "") -> List[str]:
    """dns_group：简易版的内部组名（境外 DNS 和规则数据的下载走它）；给了就在 2b 之后加一段，把 GEO 数据的下载交给它。"""
    lines: List[str] = []

    def section(title: str):
        lines.append(f"  # ==== {title} ====")

    def rule(line: str):
        lines.append("  - " + _scalar(line))
        if needs_udp_guard(line):
            lines.append("  - " + _scalar(udp_guard(line)))

    def emit(rules: List[Rule], by_service=True):
        last = None
        for r in rules:
            if by_service and r.service != last:
                lines.append(f"  # -- {r.service} --")
                last = r.service
            rule(rule_line(r))

    lines.append("  # 交给代理组的每一条规则后面都紧跟一条 AND,((NETWORK,UDP),(同样的条件)),REJECT：那个组当前选中的节点不能转发 UDP 时，")
    lines.append("  # 这个 UDP 在这里被拒绝，不会接着往下找、从别的组的出口出去或者直连（见 docs/06 2026-12-08 一节；TCP 不受影响）")

    section("2 局域网、内网与系统联网检测（固定直连）")
    emit(plan.lan_for("mihomo"))
    section("2b 要真实地址的名单（fake-ip-filter 里的那几个）：固定直连，DNS 也交给国内（见 dns 段）")
    emit(plan.real_ip_direct_for("mihomo"), by_service=False)
    if dns_group:
        # 内核按规则下载 GEO 数据：没有这一段时，这个主机被 GEOSITE,geolocation-!cn 交给“国外默认”，
        # 跟着手选的节点走；那个节点挂了，GEO 数据就更新不了（docs/10 第六节）
        section(f"2c 内核下载 GEO 数据（geox-url 的主机）：交给内部的“{dns_group}”，不跟着“国外默认”里手选的节点（简易版）")
        for host in geox_hosts():
            rule(f"DOMAIN,{host},{dns_group}")
    section("3a 广告误杀例外：按没有广告规则时的业务目标放行")
    emit(plan.exceptions_for("mihomo"), by_service=False)
    section("3b 自有广告 / 跟踪拦截")
    emit(plan.ads_local, by_service=False)
    section("3c 广告集合（远程数据）")
    for x in m.adblock["remote_lists"]["mihomo"]:
        rule(f"GEOSITE,{x['value']},广告拦截")
    section("4-5 产品专属、共享依赖与厂商规则（更具体的规则在前，由生成器排序）")
    emit(plan.product_for("mihomo"))
    section("6 国内外域名分类")
    rule("GEOSITE,cn,国内直连")
    rule("GEOSITE,geolocation-!cn,国外默认")
    section("7 服务专属 IP（不触发 DNS 解析）")
    emit(plan.service_ip_for("mihomo"))
    section("8 国内 IP 兜底")
    rule("GEOIP,CN,国内直连")
    section("9 其余目标")
    lines.append("  - " + _scalar("MATCH,国外默认"))
    # 第 28 轮审核：“国外默认”当前选中的节点不能转发 UDP 时，没有专门规则的 UDP 走到这里（上面每条规则后面的拒绝规则管的是有专门规则的）。
    # 没有这一条时内核最后用 DIRECT，这里改成拒绝，和 Loon 的 udp-fallback-mode = REJECT、Quantumult X 的 fallback_udp_policy=reject 一致
    section("10 UDP 兜底：“国外默认”转发不了这个 UDP 包时拒绝，不直连")
    lines.append("  - " + _scalar("MATCH,REJECT"))
    return lines


def build(m: Model, plan: Plan, flavor: str, sub_urls: List[str] | None = None, simple: bool = False,
          home: bool = False) -> str:
    """flavor: core（内核直接运行）| profile（Clash Verge Rev / CMFA 托管端口、TUN、控制面）
    simple：简易版（docs/10，2026-10-21）。和完整版的差别：策略组；境外 DNS 和 GEO 数据的下载走内部的自动测速组
    （project.yaml 的 simple.foreign_dns_group，多一段规则）；订阅上的检查间隔用 simple.health_check_interval_s。
    home：家宽版（2026-12-13；m、plan 用 home.derived 算出来的）。和简易版只差策略组、订阅上的检查间隔（source/home.yaml）和几行说明。"""
    p = m.project
    dns = m.dns
    hc = m.hc
    if home:
        if simple:
            raise ValueError("mihomo 家宽版不分简易版")
        groups = home_mod.for_mihomo(m, build_groups(m, MODES, "home"))
        # 订阅上的检查间隔就是订阅里的节点实际的检查间隔：组上写的测试地址和订阅的相同，不会为订阅再注册一份（v1.19.31
        # adapter/provider/healthcheck.go 的 registerHealthCheckTask：组的测试地址和订阅的相同时直接忽略；不同时也只在订阅没写
        # 间隔时用组的）。组里写明的成员（手动层、地区组这些组）另由组自己的检查测，间隔相同（parser.go：写明的成员单独建一个
        # 兼容来源，带组的检查；家宽版审核第 3 轮 C08，以前这里只说“不另起测速任务”）。
        # 官方内核实测见 handoff/notes/simple_mihomo（gi-prov300-group30、gi-prov30-group300）
        interval_s = m.home["health_check_interval_s"]
    else:
        groups = build_groups(m, MODES, "simple" if simple else "full", foreign_dns=simple)
        interval_s = m.simple["health_check_interval_s"] if simple else hc["interval_s"]
    dns_group = m.simple["foreign_dns_group"] if (simple or home) else ""

    head = {}
    if flavor == "core":
        head.update({
            "mixed-port": p["control"]["mixed_port"],
            "allow-lan": p["control"]["allow_lan"],
            "bind-address": "127.0.0.1",
            "external-controller": p["control"]["external_controller"],
        })
    head.update({
        "mode": "rule",
        "log-level": "warning",
        "ipv6": True,
        "unified-delay": True,
        "tcp-concurrent": True,
        "find-process-mode": "strict",
        "profile": {"store-selected": True, "store-fake-ip": True},
        "geodata-mode": False,
        "geo-auto-update": True,
        "geo-update-interval": 24,
        "geox-url": dict(GEOX_URLS),
    })
    if flavor == "core":
        head["tun"] = {
            "enable": False,
            "stack": "mixed",
            "auto-route": True,
            "auto-detect-interface": True,
            "dns-hijack": ["any:53", "tcp://any:53"],
            "strict-route": True,
        }

    real_ip = []
    for x in dns["real_ip"]:
        real_ip.append(("+." + x["suffix"]) if "suffix" in x else x["domain"])
    foreign = list(dns["foreign_doh"])          # nameserver 和产品域名那一层共用这一个列表：写出来是 &dns-foreign / *dns-foreign
    if simple or home:
        # 简易版（家宽版同）：境外 DNS 经内部的自动测速组去问（地址后面的 #组名，v1.19.31 config/config.go 的 parseNameServer），
        # 不按规则落到“国外默认”——“国外默认”里手选的节点挂了时，DNS 不跟着断（docs/10 第六节的方案 2）。
        # 这样写以后 respect-rules 对这几个地址不再起作用（同一个函数：写了组名就不用 RespectRules）
        foreign = [u + "#" + dns_group for u in foreign]
    domestic_layer = list(dns["domestic_doh"])  # 被更宽的代理规则覆盖的直连规则共用：&dns-domestic / *dns-domestic
    _DnsDumper.ANCHORS = {tuple(foreign): "dns-foreign", tuple(domestic_layer): "dns-domestic"}
    # 局域网后缀和不带点的名字（nas、printer）交给系统 DNS：公共 DNS 不可能认识它们（2026-10-07，待决事项第 14 项方案二：
    # 以前不带点的名字被交给国内的公共 DNS，解析不了）。节点自己的服务器地址另由 proxy-server-nameserver-policy 管，写法相同。
    policy = {",".join("+." + s for s in p["lan"]["domain_suffix"]): ["system"], DOTLESS_NAME: ["system"]}
    # 要真实地址的名单：路由上固定直连（2b），直连就用国内 DNS 的结果（2026-10-07，待决事项第 15 项）。
    # 按整份名单写（局域网后缀除外，它们上面已经交给系统 DNS），和 sing-box 一样。以前按 plan.real_ip_direct 写，
    # 那里为了路由不重复，去掉了系统联网检测服务里已有的三个（msftconnecttest.com、msftncsi.com、captive.apple.com），
    # 它们于是落到缺省的境外 DNS（第三份全项目复核 F01）
    lan_sfx = set(p["lan"]["domain_suffix"])
    for x in dns["real_ip"]:
        if "suffix" in x and x["suffix"] in lan_sfx:
            continue
        policy[("+." + x["suffix"]) if "suffix" in x else x["domain"]] = domestic_layer
    for pattern, to_foreign in product_dns_policy(m, plan):
        want = foreign if to_foreign else domestic_layer
        if pattern in policy:
            if policy[pattern] is want:
                continue           # 同一个名字两边都说交给国内 DNS（例如 local.yaml 的直连规则和要真实地址的名单同值）
            raise ValueError(f"nameserver-policy 里 {pattern} 写了两次、去向不同：要真实地址的名单和产品规则冲突了")
        policy[pattern] = want
    # 上游 private 集合（反向解析域、test / internal 这类保留后缀、tplinkwifi.net 这类路由器管理域名）也交给系统 DNS，
    # 只有路由器才答得对（待决事项第 14 项方案二）；写在 geosite:cn 之前（geosite 条目按书写顺序）。
    policy["geosite:private"] = ["system"]
    policy["geosite:cn"] = list(dns["domestic_doh"])
    dns_block = {
        "dns": {
            "enable": True,
            "ipv6": bool(dns["ipv6_answers"]),
            "enhanced-mode": "fake-ip",
            "fake-ip-range": dns["fakeip_v4"],
            "fake-ip-filter-mode": "blacklist",
            "fake-ip-filter": ["geosite:private"] + real_ip,
            "respect-rules": True,
            "default-nameserver": list(dns["domestic_plain"]),
            # 不能清空：respect-rules 依赖它（清空后 mihomo 拒绝加载），公网域名的节点也由它解析。
            # 2026-12-06 起用 project.yaml 的 node_server_dns（普通 DNS 223.5.5.5、119.29.29.29，和机场自带配置一样；
            # 使用者定的，docs/00）。以前是国内 DoH：GPT 在 FlClash（Mac）上对照，r22 问 DoH 拿到的入口日本 1/5、美国 0/5，
            # 改用机场配置那边的解析以后 5/5（docs/08 第 27 轮）。不用 system：Mac 开虚拟网卡时系统 DNS 会绕回内核自己（docs/03）
            "proxy-server-nameserver": list(dns["node_server_dns"]),
            "proxy-server-nameserver-policy": node_server_dns_policy(p["lan"]["domain_suffix"]),
            "direct-nameserver": list(dns["domestic_doh"]),
            "nameserver": foreign,
            # 局域网后缀、不带点的名字交给系统 DNS（路由器 / 公司内网 DNS 才认识这些名字）；要真实地址的名单交给国内 DNS；
            # 接着是走代理组的产品域名那一层（product_dns_policy）；最后是 geosite:private（系统 DNS）、geosite:cn（国内 DNS）：
            # geosite 条目按书写顺序匹配，相邻的普通域名写法合成一棵域名树、越具体的越优先。direct-nameserver-follow-policy 让 DIRECT 连接的解析也走这份策略，
            # 否则 DIRECT 出站会直接用 direct-nameserver（公共 DoH）。与 sing-box / Loon / QX 的做法一致。
            # 这些管的是“访问的目标”；节点自己的服务器地址另由上面的 proxy-server-nameserver-policy 管。
            "nameserver-policy": policy,
            "direct-nameserver-follow-policy": True,
        }
    }
    sniffer = {
        "sniffer": {
            "enable": True,
            "force-dns-mapping": True,
            "parse-pure-ip": True,
            "override-destination": False,
            "sniff": {
                "HTTP": {"ports": [80, "8080-8880"], "override-destination": True},
                "TLS": {"ports": [443, 8443]},
                "QUIC": {"ports": [443, 8443]},
            },
            "skip-domain": ["+.push.apple.com", "Mijia Cloud"],
        }
    }
    urls = sub_urls or [SUB_PLACEHOLDER]
    providers = {}
    for i, u in enumerate(urls, 1):
        providers[f"订阅{i}"] = {
            "type": "http",
            "url": u,
            "path": f"./proxy_providers/sub{i}.yaml",
            "interval": 86400,
            "proxy": "DIRECT",
            # 不是代理节点的条目不进任何组（见 MIHOMO_EXCLUDE_TYPES 的说明）
            "exclude-type": MIHOMO_EXCLUDE_TYPES,
            "health-check": {
                "enable": True,
                "url": hc["url_https"],
                "expected-status": str(hc["expected_status"]),
                # 与组的检查间隔一致：订阅（provider）上的间隔优先于组上的间隔（mihomo healthcheck.go 的注册逻辑）。
                # 简易版是 1 小时（simple.health_check_interval_s）
                "interval": interval_s,
                "timeout": hc["timeout_ms"],
                "lazy": True,
            },
            # 订阅里没写 udp 的 SS、VMess、VLESS、Trojan 节点 mihomo 算“不能转发 UDP”（各协议 udp 默认 false），选中它们时
            # 境外的 UDP（QUIC、语音、游戏）会被规则后面的拒绝规则拦下。这里只给这四种、而且没写 udp 这个键的补上 udp: true（UDP_OVERRIDE_EXPR）。
            # 2026-12-08 以前写的是无条件的 override: {udp: true}：有 Snell v1 / v2 节点时整份订阅读不进来（官方内核实测，docs/08 第 29 轮）。
            # 节点服务器真不转发 UDP 时，这些包发不出去，程序一般退回 TCP；不会换出口
            "override": {"override-expr": [UDP_OVERRIDE_EXPR]},
        }

    out: List[str] = []
    out.append("# 由统一源生成，请勿手工修改；改动请在 source/ 中进行后重新生成。")
    out.append(f"# 统一源版本 {p['project']['source_version']}；目标：{p['targets']['mihomo']['core']}")
    out.append("# 产物类型：" + ("mihomo 内核直接运行（含端口、控制面、TUN 开关）" if flavor == "core"
                           else "客户端托管版（Clash Verge Rev Windows/macOS、Clash Meta for Android：端口、TUN、控制面由客户端设置）"))
    if simple:
        out += simple_header(m, f"mihomo-{flavor}.yaml", foreign_dns=True)
    if home:
        out += home_mod.header(m, f"mihomo-simple-{flavor}.yaml", "mihomo")
    if not sub_urls:
        out.append("# ⚠ 使用前必须把 proxy-providers 里的 url 换成你的订阅链接（当前是占位符，不可直接使用）。")
    out.append("")
    out.append(_y(head).rstrip())
    out.append("")
    out.append(_y(dns_block, _DnsDumper).rstrip())
    out.append("")
    out.append(_y(sniffer).rstrip())
    out.append("")
    if home:
        # 占位节点（审核第 1 轮 F01，2026-12-14 起；Loon、Stash 2026-12-13 起就有）：连本机 1 号端口，没有程序在听，连接马上被拒绝。
        # 写成手动层自己的成员，排在名字只指向这个地区的节点后面、名字说不清落地的前面（见下面 proxy-groups 的说明）
        holders = list(dict.fromkeys(g.members[0] for g in groups if g.role in ("home_region_manual", "home_manual")))
        out.append("# 占位节点：连不上（本机 1 号端口）。X·手动 里名字只指向这个地区的节点一个都没有时，排第一的就是它，")
        out.append("# 没点过时连接失败而不是直连，也不会用上名字说不清落地的节点（它们排在占位后面，你点了才用）")
        out.append(_y({"proxies": [{"name": x, "type": "http", "server": home_mod.PLACEHOLDER_SERVER,
                                    "port": home_mod.PLACEHOLDER_PORT} for x in holders]}).rstrip())
        out.append("")
    out.append(_y({"proxy-providers": providers}).rstrip())
    out.append("")
    out.append("# 节点筛选（filter）：按节点名称分地区的正则，由 source/regions.yaml 的词表拼出，不手写。")
    if home:
        out.append("# 家宽版：每个地区按名字里的词分四档（普通、家宽、蜂窝、星链；词表在 source/home.yaml，繁体也认；有几档的词时按更贵的算）。")
        out.append("# 一个组的几条筛选用反引号连成一条：mihomo 按反引号拆开、按先后排节点（v1.19.31 adapter/outboundgroup/groupbase.go）。")
        out.append("# X·手动、X家宽·手动：先是名字只指向这个地区的节点（严的，按档排），再是占位节点（组自己写的成员，筛选里另有一条")
        out.append("# 只选中它的名字，mihomo 按筛选的先后整体重排后它就排在这里），最后是名字说不清落地的（宽有严无，你点了才用）。")
        out.append("# 藏起来的地区组、家宽组只用严的，写明的成员（手动层）排在最前。故障转移组按顺序用第一个能用的；全挂了用第一个（手动层选的那个），连接失败。")
        out.append("# 跨地区轮换（香港、台湾……、X·无港）：每个地区组后面直接排上这个地区的各档节点（名字只指向这个地区的），"
                   "一个地区接一个地区；筛选是链里各地区的各档筛选按先后连成一条（每条轮换的用 &chain-xx 写一次）。")
        out.append("# 这样某个地区里正在用的节点刚挂、地区组还没换好时，先用同地区排着的节点，不先跳到下一个地区"
                   "（审核第 5 轮 A′，2026-12-16 起；以前只有第一个地区这样排，第二个地区起可能先跳到再下一个地区）。见文件头“例外”。")
        out.append("# X·无港：筛选和同起点的轮换相同（*chain-xx），写明的成员里没有香港组，再用 exclude-filter（香港的严筛选，&no-hk）"
                   "去掉名字只指向香港的节点；mihomo 先按筛选排、再排除，其余的先后不变（v1.19.31 adapter/outboundgroup/groupbase.go）。")
        out.append("# 按名字筛节点的组都写了 empty-fallback: REJECT：一个节点都筛不到时是“拒绝”，不会直连（手动层有占位，不会是空的）。")
        out.append(f"# 订阅上的健康检查 {interval_text(interval_s)}一次（lazy）：组上写的测试地址和订阅的相同，订阅里的节点不会为每个组"
                   "再注册一份检查，按订阅上的这一份测（v1.19.31 adapter/provider/healthcheck.go）；组里写明的成员（手动层、地区组这些组）"
                   "另由组自己的检查测，间隔相同（adapter/outboundgroup/parser.go）。")
        out.append(f"# 直接用订阅的组在组上也写了 exclude-type: {MIHOMO_GROUP_EXCLUDE_TYPES}（同简易版）：订阅里不是代理节点的条目不进这些组。")
        out.append(f"# “{dns_group}”同简易版：六个地区的严筛选取并集，只给境外 DNS 和规则数据的下载用。")
    elif simple:
        out.append("# 每个地区一条（按名字归到这个地区的全部节点，含名字说不清落地的）；“国外默认”另用一条全部节点（去掉提示行），")
        out.append("# 写明的七个地区排在前面、不过筛选（v1.19.31 adapter/outboundgroup/parser.go、groupbase.go）。")
        out.append(f"# “{dns_group}”用六个地区的严筛选（只收名字只指向这个地区的节点），六条用反引号连在一起：mihomo 按反引号拆开、取并集。")
        out.append(f"# 订阅上的健康检查 {interval_text(interval_s)}一次（简易版只有“{dns_group}”是自动组）。")
        out.append(f"# 直接用订阅的组在组上也写了 exclude-type: {MIHOMO_GROUP_EXCLUDE_TYPES}（和订阅上的一样；FlClash 用“自定义配置”导入")
        out.append("# 会丢掉订阅上那一层，组上这一层还在）：订阅里不是代理节点的条目不进这些组。")
    else:
        out.append("# 每个地区两条：“手动”组用宽的（按名字归到这个地区的全部节点，含名字说不清落地的）；")
        out.append("# “自动 / 故障转移 / 负载均衡”用严的（flt-xx-auto：只收名字只指向这个地区的节点）。")
    if not home:
        out.append("# 同一条正则只写一次：第一次出现时用 &flt-xx 定义，之后用 *flt-xx 引用（YAML 的锚点 / 别名）。")
    out.append("# 名称只是初筛，不证明实际出口；想看每个节点进了哪个组、为什么，运行 tools/check_node_names.py。")
    out.append("proxy-groups:")
    filters = _Filters(groups, [r["id"] for r in m.regions] + [m.other_region["id"]])
    for g in groups:
        d = _group_dict(m, g, simple or home)
        if g.comment:
            out.append(f"  # {g.name}：{g.comment}")
        block = _y([d]).rstrip().splitlines()
        if g.tiered:
            i = block.index(f"  filter: {FILTER_MARK}")
            block[i] = "  " + filters.tiered_line(g)
        if g.exclude is not None:
            i = block.index(f"  exclude-filter: {EXCLUDE_MARK}")
            block[i] = "  " + filters.exclude_line(g)
        if g.nodes is not None:
            i = block.index(f"  filter: {FILTER_MARK}")
            block[i] = "  " + filters.line(g.nodes)
        out.extend("  " + ln for ln in block)
    out.append("")
    out.append("rules:")
    out.extend(build_rules_text(m, plan, dns_group))
    out.append("")
    return "\n".join(out)
