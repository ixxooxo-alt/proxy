"""Stash 产物（iPhone / iPad / Mac 共用）：标准版 stash.yaml、严格版 stash-strict.yaml（2026-10-13 加的，r16）。

语法依据：Stash 官方文档 stash.wiki（最早用的是 2026-10-13 下载的 44 项，2026-12-22 又把现行的 48 页全部读了一遍），见 docs/02“Stash”
一节。Stash 没有能在电脑上运行的内核，和 Loon、Quantumult X 一样只能按文档写，真机交给用户验（docs/09）。下面的“文档：”指这些页面。

和 mihomo 的配置（emit_mihomo.py）共用规则顺序和组的结构。不同的地方：

1. DNS。Stash 一直用假地址（文档“IPv6 兼容性”“编写高效的配置文件”两页），没有 mihomo 的 respect-rules、direct-nameserver；
   proxy-server-nameserver（查节点服务器域名用的 DNS，文档标了 iOS 3.6 / macOS 4.3 才有）2026-12-06 起用：使用者定的，节点域名只用
   一组普通 DNS（project.yaml 的 node_server_dns）。GPT 在同一台 iPhone、同一个 Wi-Fi 上对照：r22 和机场配置
   把同一个节点域名解析成不同的入口，r22 拿到的那个日本 1/12、美国 0/14（握手被重置），机场配置的 12/12、14/14；诊断副本只把节点
   域名指到机场那边的入口就恢复（docs/08 第 27 轮）。
   当时以为“这组普通 DNS 就是机场给节点用的”，2026-12-22 查明不对：那是机场配置里的通用 DNS，节点的域名它靠自己的 hosts、别名和
   DNS 服务器去查。完整配置只引进订阅里的节点，拿不到这些，所以节点域名普通 DNS 查得对的机场才能用；一般用盖在机场配置上的覆写
   （build_on_airport），机场的这几段原样留着。
   写这一项的代价：文档写明节点域名按 hosts → 
   proxy-server-nameserver-policy → proxy-server-nameserver 的顺序解析，不提 nameserver-policy——所以服务器是局域网里的名字
   （nas.lan 这类）的节点会被拿去问公共 DNS、解析不了（推断；不写它时节点域名走 nameserver、nameserver-policy，也是推断）；按域名分开指定要 5.1 的
   proxy-server-nameserver-policy（文档标 Beta），没用（docs/06）。
   这里 nameserver 填国内 DoH——文档“编写高效的配置文件”给中国用户的建议是用国内 DNS；局域网后缀交给 system。
   走代理的连接一般不用本机的 nameserver：TCP 通常把域名交给节点（文档“IPv6 兼容性”：“通常会尽可能地”向代理服务器转发域名——
   文档自己留了余地）；UDP 由 Stash 经代理去查再按地址转发（文档“协议类型”：UDP 只以 IP 形式转发，转发前通过代理发起 DNS 查询，
   默认问 1.0.0.1；订阅里的节点可以用 udp-nameserver 改成别的）。
   本机的 nameserver 只在这几种时候用到：直连的连接；要真实地址的名单（fake-ip-filter）；没被任何域名规则接住、要按 IP 判断的
   域名（标准版最后的 GEOIP,CN）。最后一种和 Loon、Quantumult X 的标准版一样，国内 DNS 看得到这类域名，所以 Stash 也多出一份
   严格版（见下）。
   没有采用 dns.follow-rule（让 DNS 查询按规则走，像 mihomo 那样把没分类的域名经代理交给境外 DNS）。理由都是没有验证过的成本，
   不是“做不到”（GPT 审核 r16 的 R16-F03 之后收窄的说法）：文档说“绝大部分场景下不需要开启”，DNS 经代理“可能”影响 CDN 的
   就近优化、进网络引擎会让延迟略升——没有测过，也不等于一开国内网站就变慢（geosite:cn 仍可以交给国内 DNS、直连去问）；
   “连代理服务器要先解析、解析又要经代理”的循环，文档给的三个条件满足一个即可，这份配置的 DNS 服务器本来就写成 IP；
   订阅、GEOSITE 数据第一次下载时还没有节点，境外 DNS 只能直连去问；Stash 没有 direct-nameserver 那样的分工。
   nameserver-policy 的 geosite: 键、一个键配多个服务器是 iOS 3.4.0 / macOS 4.2.0 加的，目标版本都支持。
   这些都没法在这里验证，所以没有做（docs/03）。
2. 节点筛选为空。文档“策略组”：不包含任何代理的策略组会被当作 DIRECT；“远程代理集”：远程代理集为空时会以 DIRECT 替代。
   Stash 没有 mihomo 的 empty-fallback。这里给每个地区放一个连不上的占位节点（PLACEHOLDER_SERVER 的 1 号端口，没有程序在听，
   连接会失败；多快失败没在 App 上量过，Loon iPhone 第三轮真机等了约 10–50 秒），名字只会被这个地区的筛选正则选中（生成时用 Python 的正则核对，verify.check_stash 再查一遍）：
   这个地区一个节点都没有时，组里只剩它，连接失败而不是直连。文档“远程代理集”还说“远程代理集为空时候，会以 DIRECT 替代”
   （什么情况算为空——订阅第一次就没下载下来、订阅里一个节点都没有——文档没细说，这是推断）：每条节点筛选的开头都排除
   DIRECT、REJECT、REJECT-DROP 这几个名字（exclude_builtins；GPT 审核 r16 的 R16-F01——“其他地区”那条“六个地区都不是的都收”的
   筛选，以前会把 DIRECT 这个名字也收进组里），生成时和 verify.check_stash 都核对。
   替代进来的 DIRECT 在 App 里叫不叫这个名字、App 会不会在筛选之后另外把它塞进组里、自动测速等组会不会选到它，文档没写，
   要在真机上看（docs/09）。
3. 组。select / url-test / fallback / load-balance 都有（文档“策略组”）；节点用 include-all + filter 选（文档的例子就是这样写的）。
   例外是同时写明了成员的组（简易版的“国外默认”）：用 use 引用订阅 + filter（2026-12-06：Stash 5.0.0 上 proxies + include-all
   丢了写明的七个地区，GPT 实测；现行文档说早期版本会这样）。
   筛选正则和其他三端是同一条（只在开头多排除内置策略的名字，见上一条），Stash 用什么正则引擎文档没写——见 docs/02、docs/06
   （如果是不支持否定前瞻的引擎，筛选会出错；GPT 11 月在 5.0.0 上看到各地区组里都有节点）。
   完整版没有用 hidden（子组会显示在界面上，随完整版冻结）；家宽版用了，现行文档“策略组”有“隐藏策略组”一节。健康检查的网址写在订阅（proxy-providers 的 benchmark-url，
   文档“发布说明”2.6.5）和占位节点上——Stash 按节点测延迟；组上只写 interval、lazy（文档“策略组”的定时延迟测试）。
4. 国内外域名分类、广告集合用 Stash 自带的 GEOSITE（文档“规则类型”：domain-list-community，不随 App 分发，首次用到时从
   github.com 下载）。
5. 按程序分流（Claude 的程序整个走 Claude 组，project.yaml 的 front_rules）只在 Mac 版上起作用：文档“规则类型”（2026-12-22 读）说
   iPhone、iPad、Apple TV 上的 Stash 不支持 PROCESS-NAME、PROCESS-PATH，会忽略，所以同一份文件里可以写。

严格版（strict=True）与标准版只差两处：
  1. GEOIP,CN 加 no-resolve（文档“规则类型”：可添加 no-resolve 以避免触发 DNS 解析）。这样全部按 IP 判断的规则都带 no-resolve，
     没命中域名规则的连接不为判断规则在本机解析域名，落到最后的 MATCH（国外默认）；
  2. 在 GEOSITE,geolocation-!cn 之后订阅 blackmatrix7 的 ChinaMax 域名清单（source/strict.yaml 的 domestic_lists.stash），
     交给“国内直连”——只接住两个 GEOSITE 集合都没收的域名。
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

from .emit_mihomo import FILTER_MARK, _Dumper, _scalar, _y, rule_line
from .groups import ALL_LABEL, AUTO_SUFFIX, GroupSpec, NodeFilter, build_groups, shared_filter_labels, simple_header
from . import backup, home as home_mod
from .model import Model, Plan
from .regions import lit
from .util import Rule, check_regex_line_safe

MODES = ["manual_first", "manual", "auto", "failover", "balance"]
SUB_PLACEHOLDER = "https://REPLACE-ME.invalid/请替换为你的订阅链接"
PLACEHOLDER_SUFFIX = "·无可用节点"
PLACEHOLDER_SERVER = "127.0.0.1"      # 本机；1 号端口没有程序在听，连接会失败（多快失败要看设备，见上面第 2 点）
PLACEHOLDER_PORT = 1
DOMAIN_TEXT = "domain-text"           # 文档“配置样例”的写法（“推荐使用 text 格式”）；“规则集合”一页另有 behavior: domain + format: text
# Stash 的内置策略（文档“规则类型”：REJECT、REJECT-DROP 两个内置代理；DIRECT 是直连）。节点筛选一律不选这几个名字（不分大小写）：
# 文档“远程代理集”说远程代理集为空时以 DIRECT 替代——“其他地区”的筛选是“六个地区都不是的都收”，以前会把这个名字也收进来
# （GPT 审核 r16 的 R16-F01）。只在节点筛选上排除；业务组里写明的 DIRECT 照旧可以手动选。
BUILTIN_POLICIES = ("DIRECT", "REJECT", "REJECT-DROP")


class _QuotedWildcards(_Dumper):
    """dns 段：以 + 或 * 开头的域名写法、rule-set: 加单引号，和文档的例子（'+.internal.crop.com'、'*.example.com'、'rule-set:real-ip-domains'）一样。
    不加引号也是合法的 YAML（mihomo 那份就没加），这里只是不让 Stash 的解析器去猜。另起几行的数组比键多缩进两格，也和文档的例子一样。"""

    def increase_indent(self, flow=False, indentless=False):
        return super().increase_indent(flow, False)


def _repr_str(dumper, data):
    style = "'" if data.startswith(("+", "*", "rule-set:", "${")) else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_QuotedWildcards.add_representer(str, _repr_str)


class _Whole(list):
    """覆写里要把机场的整个换掉的数组：注释跟在键后面、内容另起几行，和文档“完全覆盖（#!replace）”的例子一样（注释由 _dns_text 加）。"""


_QuotedWildcards.add_representer(_Whole, lambda dumper, data: dumper.represent_sequence("tag:yaml.org,2002:seq", data, flow_style=False))


def placeholder_name(region_name: str) -> str:
    return region_name + PLACEHOLDER_SUFFIX


def placeholders(m: Model) -> Dict[str, str]:
    """{地区 id: 占位节点名}：六个地区加“其他地区”。"""
    regions = [(r["id"], r["name"]) for r in m.regions] + [(m.other_region["id"], m.other_region["name"])]
    return {rid: placeholder_name(name) for rid, name in regions}


def _region_of(m: Model, nf: NodeFilter) -> str:
    """筛选属于哪个地区：hk / hk-auto → hk；paypal → PayPal 固定入口的地区（美国）；other → other。"""
    if nf.label == "paypal":
        return m.special_entries["paypal_fixed"]["region"]
    return nf.label[:-len(AUTO_SUFFIX)] if nf.label.endswith(AUTO_SUFFIX) else nf.label


def exclude_builtins(rx: str) -> str:
    """在地区筛选正则的开头（“(?i)^”之后）加一个否定前瞻：整个名字是内置策略（BUILTIN_POLICIES，不分大小写）时不选。
    其余部分和其他三端的那一条逐字相同。"""
    head = "(?i)^"
    if not rx.startswith(head):
        raise ValueError(f"Stash：地区筛选正则应该以 {head} 开头：{rx[:40]}")
    return head + "(?!(?:" + "|".join(BUILTIN_POLICIES) + ")$)" + rx[len(head):]


def exclude_placeholders(m: Model, rx: str) -> str:
    """在筛选正则的开头（“(?i)^”和不选内置策略那一段之后）再加一个否定前瞻：整个名字是七个占位节点之一时不选。
    简易版的“国外默认”（全部节点）用：那个组里有写明的七个地区，不会是空组，用不着占位节点，也不该让人点到连不上的占位节点。"""
    head = "(?i)^"
    if not rx.startswith(head):
        raise ValueError(f"Stash：节点筛选正则应该以 {head} 开头：{rx[:40]}")
    return head + "(?!(?:" + "|".join(lit(n) for n in placeholders(m).values()) + ")$)" + rx[len(head):]


def filter_regex(m: Model, nf: NodeFilter) -> str:
    """写进 Stash 的筛选正则。地区的那几条 = 其他三端的同一条，开头另加“不选内置策略”（exclude_builtins；占位节点的名字
    本来就会被它选中）；固定节点（local.yaml 的 PayPal 固定节点）的“名称完全相同”那一条，另外允许这个地区的占位节点，
    不然那个节点被删掉以后组是空的（这一条只认两个写死的名字，不会选中内置策略，生成时照样核对）。
    没填固定节点时，PayPal 的入口（只收美国的家宽、蜂窝、星链）也要另外允许这个占位节点。
    简易版“国外默认”的全部节点（label all）：同一条全部节点正则，开头不选内置策略，也不选占位节点（exclude_placeholders）。"""
    if nf.pinned:
        ph = placeholders(m)[_region_of(m, nf)]
        return "^(?:" + lit(nf.pinned) + "|" + lit(ph) + ")$"
    if nf.label == ALL_LABEL:
        return exclude_builtins(exclude_placeholders(m, nf.final_regex()))
    if nf.label == "paypal":
        # 只收家宽、蜂窝、星链（groups.paypal_entry），占位节点的名字里没有这几个词，要单独加回来，不然一个都没有时组是空的
        rx = home_mod.with_condition(nf.final_regex(), home_mod.NO_PLACEHOLDER)
        return exclude_builtins(home_mod.keep_placeholder(rx, placeholders(m)[_region_of(m, nf)]))
    return exclude_builtins(nf.final_regex())


def check_placeholders(m: Model, groups: List[GroupSpec]) -> None:
    """每个只按节点筛选的组，筛选正则要正好选中一个占位节点，而且是它自己地区的那个；同时有写明成员的组（简易版的“国外默认”）
    一个占位节点都不能选。也不能选中内置策略的名字（大小写的几种写法都试；GPT 审核 r16 的 R16-F01）。
    用 Python 的正则判断；Stash 的引擎未知。"""
    ph = placeholders(m)
    for g in groups:
        if g.nodes is None:
            continue
        rx = re.compile(filter_regex(m, g.nodes))
        hit = [name for name in ph.values() if rx.search(name)]
        if g.members:
            if hit:
                raise ValueError(f"Stash：组 {g.name} 有写明的成员，筛选不应该选中占位节点，实际选中 {hit}")
        else:
            want = ph[_region_of(m, g.nodes)]
            if hit != [want]:
                raise ValueError(f"Stash：组 {g.name} 的筛选应该只选中占位节点 {want}，实际选中 {hit}")
        builtin = [x for name in BUILTIN_POLICIES for x in (name, name.lower(), name.title()) if rx.search(x)]
        if builtin:
            raise ValueError(f"Stash：组 {g.name} 的筛选会选中内置策略 {builtin}（空订阅被替换成 DIRECT 时会被它收进组里）")


class _Filters:
    """同一条正则只写一次：第一次出现时用 &flt-xx 定义（YAML 锚点），之后用 *flt-xx 引用。和 mihomo 那份一样。"""

    def __init__(self, m: Model, groups: List[GroupSpec], region_ids: List[str]):
        count: dict = {}
        labels = shared_filter_labels(groups, region_ids)
        self.label = {}
        for g in groups:
            if g.nodes is not None:
                rx = filter_regex(m, g.nodes)
                check_regex_line_safe(rx)
                count[rx] = count.get(rx, 0) + 1
                self.label[rx] = labels.get(g.nodes.final_regex(), g.nodes.label)
        self.name = {rx: "flt-" + self.label[rx] for rx, n in count.items() if n > 1}
        self.defined: set = set()

    def line(self, rx: str) -> str:
        anchor = self.name.get(rx)
        if anchor is None:
            return "filter: " + _scalar(rx)
        if anchor in self.defined:
            return f"filter: *{anchor}"
        self.defined.add(anchor)
        return f"filter: &{anchor} " + _scalar(rx)


# 组上的 interval（文档“策略组”的“定时执行延迟测试”：Stash 默认每 600 秒为组里的代理测一次延迟，select 组也测，
# 组里有组时递归测；interval 设为负数就不定时测）。值在 project.yaml 里，都是使用者 2026-10-31 定的：
#   完整版的选择组：health_check.stash_select_interval_s（-1，不测；选择组只管手选，不靠测速）；
#   完整版的自动测速、故障转移、负载均衡组：照旧 health_check.interval_s + lazy（同一地区里自动换节点靠它们）；
#   简易版的组（全是选择组）：simple.stash_group_interval_s（3600，每小时测一次、刷新显示的延迟；R20-F01 时是 -1）。

# 简易版里直接用订阅的组（“国外默认”、七个地区、“PayPal·美国固定”）按协议类型排除直连类型的条目（使用者 2026-12-13 选的
# ②，docs/00；mihomo 那边是 12-12 定的待决第 30 项 ②）。订阅里类型是 direct、名字像“香港 01”的条目会被地区组按名字收进来，
# 选到它就是直连。文档“策略组”（stash.wiki，2026-12-01 更新、12-13 读）：组级 exclude-type，多个用 | 分隔，按节点的完整协议
# 类型名比、不分大小写，对组装后的全部成员（含组自己写明的 proxies）生效；标 iOS/tvOS/macOS 5.1+（12-13 读时另标着测试版 Beta，
# 12-22 再读已经没有这个标记）。
# 直连类型的“完整协议类型名”文档没有直接写（协议类型页里 direct 只出现在“指定网卡的直连代理”一节的 type: direct），
# Direct 是推断；5.0 及更早的版本遇到这个字段是略过还是报错没有核对（docs/09）。
# 只写在没有写明 DIRECT 的组上：对写明的成员也生效，写了 DIRECT 的业务组会把这个选项也排掉。
STASH_EXCLUDE_TYPE = "Direct"


def _group_dict(m: Model, g: GroupSpec, simple: bool = False, providers: Optional[List[str]] = None) -> dict:
    """providers：配置里的订阅名；None = 盖在机场配置上的覆写（build_on_airport），节点直接写在配置里，没有订阅。"""
    hc = m.hc
    d = {"name": g.name, "type": g.kind}
    if g.members:
        d["proxies"] = list(g.members)
    if g.nodes is not None:
        if g.members:
            # 既有写明的成员、又要接节点的组（简易版的“国外默认”：七个地区再接全部节点）：用 use 引用订阅，不用 include-all。
            # GPT 2026-11-26 起在 Stash 5.0.0 上实测：这个组写 proxies + include-all 时，七个地区一个都没有进成员列表；
            # 现行文档“策略组”的“成员组装”一节写着“和早期版本不同，开启 include-all 不再丢掉组自己的 proxies 列表”，
            # 即早期版本会丢（哪一版改的没写）。use 引用的订阅节点照样经 filter 筛，写明的成员不经 filter、排在前面
            # （现行文档；5.0.0 上 proxies + use 是不是这样，没有真机核对过，docs/09）。占位节点是配置里的代理，不在订阅里，
            # 本来就不该进这个组（筛选也排除了它们）。
            d.update(_all_nodes(g, providers))
        else:
            d["include-all"] = True          # 文档“策略组”：引用所有的代理和远程代理集（含上面的占位节点），再按 filter 筛
        d["filter"] = FILTER_MARK
        if simple:
            if "DIRECT" in (g.members or []):
                raise ValueError(f"Stash 简易版：组 {g.name} 写明了 DIRECT，又要按类型排除直连类型（会把 DIRECT 也排掉）")
            d["exclude-type"] = STASH_EXCLUDE_TYPE
    if simple:
        if g.kind != "select":
            raise ValueError(f"Stash 简易版只该有选择组：{g.name} 是 {g.kind}")
        d["interval"] = m.simple["stash_group_interval_s"]
    elif g.kind == "select":
        d["interval"] = hc["stash_select_interval_s"]
    if g.kind in ("url-test", "fallback", "load-balance"):
        d["interval"] = hc["interval_s"]
        d["lazy"] = bool(hc["lazy"])
    if g.kind == "load-balance":
        d["strategy"] = "consistent-hashing"  # 文档“策略组”：一般建议 consistent-hashing，避免频繁换 IP
    icon = m.icon_url(g.name)
    if icon:
        d["icon"] = icon                      # 文档“策略组图标”：只影响显示
    return d


def _all_nodes(g: GroupSpec, providers: Optional[List[str]]) -> dict:
    """写明了成员、后面又接全部节点的组怎么收节点：完整配置用 use 引用订阅；覆写里节点直接写在机场的配置里，没有订阅可引用，
    只能用 include-all——Stash 5.1 起它不再丢掉组里写明的成员（文档“策略组”的“引入成员”），覆写本来就要 5.1。"""
    if providers is None:
        return {"include-all": True}
    if not providers:
        raise ValueError(f"Stash：组 {g.name} 要引用订阅，可是没有订阅")
    return {"use": list(providers)}


# 家宽版（2026-12-13，handoff/notes/r23_design/总框架.md 第五节 2）
# ---------------------------------------------------------------------------
# 写法照简易版的地区组：按名字筛节点的组用 include-all + filter，筛选另外选中这个地区的占位节点（配置里的代理），
# 组里永远至少有它——不用 proxies 写占位节点再 use 订阅：GPT 在 5.0.0 上看到 proxies + include-all 丢了写明的成员，
# proxies + use 在 5.0.0 上没人看过；include-all + filter 是简易版、完整版一直用、审过的写法。
# 例外是“国外默认”（2026-12-22 使用者定的：七个地区组后面接全部节点）：写法照简易版的“国外默认”，proxies 写明七个地区组、
# use 引用订阅再按一条筛选收全部节点，不收占位节点。

def home_filter_regex(g: GroupSpec) -> str:
    """家宽版一个筛选组的正则：(?i)^ + 不选内置策略 + （本地区的占位节点 | 家宽版那条正则的其余部分）。
    家宽版的那条（home.tier_filters / manual_filter）本身不收任何占位节点，这里只把本地区的那个加回来（home.keep_placeholder）。
    国外默认（有写明的七个地区组，不会是空组）的全部节点那条不加：一个占位节点都不收。"""
    if g.nodes is not None:
        if g.tiered or g.placeholder or not g.members:
            raise ValueError(f"Stash 家宽版：{g.name} 接全部节点，应该有写明的成员，没有别的筛选和占位节点")
        return exclude_builtins(g.nodes.final_regex())
    if len(g.tiered) != 1 or not g.placeholder or g.members:
        raise ValueError(f"Stash 家宽版：{g.name} 应该正好一条筛选、一个占位节点，没有写明的成员")
    return exclude_builtins(home_mod.keep_placeholder(g.tiered[0].final_regex(), g.placeholder))


def check_home_placeholders(groups: List[GroupSpec], names: List[str]) -> None:
    """生成前核对：每个筛选组的筛选正好选中一个占位节点（它自己地区的；国外默认一个都不选），不选内置策略；
    没有筛选的组要有写明的成员。"""
    for g in groups:
        if not g.tiered and g.nodes is None:
            if not g.members:
                raise ValueError(f"Stash 家宽版：组 {g.name} 没有成员（Stash 当作直连）")
            continue
        rx = re.compile(home_filter_regex(g))
        hit = [n for n in names if rx.search(n)]
        want = [g.placeholder] if g.placeholder else []
        if hit != want:
            raise ValueError(f"Stash 家宽版：组 {g.name} 的筛选应该只选中占位节点 {want}，实际选中 {hit}")
        builtin = [x for name in BUILTIN_POLICIES for x in (name, name.lower(), name.title()) if rx.search(x)]
        if builtin:
            raise ValueError(f"Stash 家宽版：组 {g.name} 的筛选会选中内置策略 {builtin}")


def _home_group_dict(m: Model, g: GroupSpec, providers: Optional[List[str]]) -> dict:
    d = {"name": g.name, "type": g.kind}
    if g.hidden:
        d["hidden"] = True                    # 文档“策略组”的“隐藏策略组”：不出现在列表里，仍可被规则和其他组引用
    if g.members:
        d["proxies"] = list(g.members)
    if g.nodes is not None:
        d.update(_all_nodes(g, providers))    # 有写明的成员又要接节点（见 _group_dict 的说明）
    elif g.tiered:
        d["include-all"] = True
    if g.tiered or g.nodes is not None:
        d["filter"] = FILTER_MARK
        d["exclude-type"] = STASH_EXCLUDE_TYPE  # 同简易版（使用者 12-13 选的 ②）：订阅里直连类型的条目不进组
    if g.kind == "select":
        d["interval"] = m.simple["stash_group_interval_s"]   # 同简易版：每小时测一次、刷新显示的延迟
    elif g.kind == "fallback":
        d["interval"] = g.interval_s          # 家宽版：source/home.yaml 的间隔（使用者先定 8 分钟，后改 5 分钟）
        d["lazy"] = bool(m.hc["lazy"])        # 同完整版的自动类组：一段时间没用到的组跳过定时测试
    else:
        raise ValueError(f"Stash 家宽版只有选择组和故障转移组：{g.name} 是 {g.kind}")
    if g.role != "home_tier_pool":            # 各档小组藏起来，看不到，不配图标
        icon = m.icon_url(g.name)
        if icon:
            d["icon"] = icon
    return d


def _home_groups_text(m: Model, groups: List[GroupSpec], providers: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    for g in groups:
        if g.comment:
            out.append(f"  # {g.name}：{g.comment}")
        block = _y([_home_group_dict(m, g, providers)]).rstrip().splitlines()
        if g.tiered or g.nodes is not None:
            rx = home_filter_regex(g)
            check_regex_line_safe(rx)
            block = ["  filter: " + _scalar(rx) if ln == f"  filter: {FILTER_MARK}" else ln for ln in block]
        out.extend("  " + ln for ln in block)
    return out


def _groups_text(m: Model, groups: List[GroupSpec], simple: bool, providers: Optional[List[str]]) -> List[str]:
    out: List[str] = []
    filters = _Filters(m, groups, [r["id"] for r in m.regions] + [m.other_region["id"]])
    for g in groups:
        if g.comment:
            out.append(f"  # {g.name}：{g.comment}")
        block = _y([_group_dict(m, g, simple, providers)]).rstrip().splitlines()
        if g.nodes is not None:
            block = ["  " + filters.line(filter_regex(m, g.nodes)) if ln == f"  filter: {FILTER_MARK}" else ln for ln in block]
        out.extend("  " + ln for ln in block)
    return out


def _edition(m: Model, simple: bool, home: bool):
    """这一版的组（生成前核对过占位节点）和占位节点的名字。"""
    if home:
        groups = home_mod.with_tier_pools(m, build_groups(m, MODES, "home"))
        names = home_mod.placeholders(groups)
        check_home_placeholders(groups, names)
    else:
        groups = build_groups(m, MODES, "simple" if simple else "full")
        check_placeholders(m, groups)
        names = list(placeholders(m).values())
    return groups, names


def _placeholder_nodes(m: Model, names: List[str]) -> List[dict]:
    return [{"name": name, "type": "http", "server": PLACEHOLDER_SERVER, "port": PLACEHOLDER_PORT,
             "benchmark-url": m.hc["url_http"], "benchmark-timeout": m.hc["timeout_ms"] // 1000} for name in names]


def _dns(m: Model) -> dict:
    dns = m.dns
    lan = m.project["lan"]["domain_suffix"]
    real_ip = [("+." + x["suffix"]) if "suffix" in x else x["domain"] for x in dns["real_ip"]]
    return {
        # 文档“内置 DNS 服务”：默认情况下 Stash 发出的 DNS 查询都直接出站；follow-rule 写明不开（不开也是默认值），原因见文件开头
        "follow-rule": False,
        # 给 App 的 DNS 回答里不带 IPv6 地址（AAAA），和另外几端一样（project.yaml 的 ipv6_answers；使用者 2026-12-12 选的待决第 27 项 ②，docs/00）。
        # 文档“内置 DNS 服务”的“IPv6 解析”（2026-12-12 读）：没写时 Stash 按当前网络有没有 IPv6 自己决定；只有写成 false 才起作用；
        # dns.ipv6: false 只管回答 App 的查询，Stash 自己的连接（连节点）仍可用 IPv6；顶层 ipv6: false 才连 Stash 自己也只用 IPv4，没写。
        # 没有在真机上核对
        "ipv6": bool(dns["ipv6_answers"]),
        "nameserver": list(dns["domestic_doh"]),
        # 查节点服务器域名用的 DNS（文档“DNS”的 Proxy Server Domain Resolution：独立的查询路径，不跟规则走；
        # 多个服务器同时问、用最先返回的）。为什么是普通 DNS、代价是什么，见文件开头第 1 条
        "proxy-server-nameserver": list(dns["node_server_dns"]),
        # 局域网后缀交给系统 DNS（路由器 / 公司内网 DNS 才认识这些名字）。一个后缀一条、值写单个 system：
        # 文档的例子里有 '+.internal.crop.com': system；值写成列表、键写 geosite: 是 iOS 3.4.0 / macOS 4.2.0 加的（发布说明；目标版本支持，这里用不上）
        "nameserver-policy": {"+." + s: "system" for s in lan},
        # 这些名字拿真实地址（文档“配置样例”：列表里的域名不会被解析为 fake ip）：局域网后缀、要真实地址的名单
        "fake-ip-filter": list(dict.fromkeys(["+." + s for s in lan] + real_ip)),
    }


def _home_notes(m: Model) -> List[str]:
    iv = m.home["health_check_interval_s"]
    return [
        "# 占位节点：每个地区一个，连本机一个没有程序在听的端口，连接会失败（多快失败没在 Stash 上量过；Loon iPhone 上等了约 10–50 秒）。",
        "# Stash 的文档说一个代理都没有的策略组会被当作直连（DIRECT）。家宽版每个按名字筛节点的组（X·手动、X家宽·手动、",
        "# 藏起来的“X·Y档”）的筛选都另外选中本地区的占位节点：这个地区（这一档）一个节点都没有时组里只剩它，连接失败而不是直连。",
        "# 文档还说远程代理集为空时以 DIRECT 替代：每条筛选的开头都排除了 DIRECT、REJECT、REJECT-DROP 这几个名字。",
        "# 文档“策略组”的成员组装：配置里的代理（占位节点）排在订阅的节点前面。故障转移组按顺序用第一个能用的，占位节点连不上，",
        "# 按文档应被跳过（测过以后会不会马上跳过、导入后第一次用时要等多久，没在 App 上验证）；还没跳过的那一会儿选到它，",
        "# 连接失败（不会直连）。“X·手动”里请点一个真节点。“国外默认”里没有占位节点（它有写明的七个地区组，不会是空组）。",
        f"# 选择组写 interval: {m.simple['stash_group_interval_s']}（同简易版：每小时测一次、刷新显示的延迟）；"
        f"故障转移组每 {iv} 秒测一次（lazy：一段时间没用到的组跳过）。",
    ]


def _home_filter_notes() -> List[str]:
    return [
        "# 节点筛选（filter）：按节点名称分地区、分档的正则，由 source/regions.yaml 的词表和 source/home.yaml 的档拼出，不手写。",
        "# 每条开头 (?!(?:DIRECT|REJECT|REJECT-DROP)$)：整个名字是内置策略的不选；接着是“本地区的占位节点”，或者“名字不以",
        "# ·无可用节点结尾、落在这个地区（这一档）的节点”。",
        "# X·手动：这个地区的全部节点（宽：含名字说不清落地的）；X家宽·手动：其中名字带家宽或住宅、蜂窝、星链的（繁体也认）；",
        "# 藏起来的“X·Y档”：名字只指向这个地区、落在这一档的（严）。名字里有几档的词时按更贵的那档算（普通 → 家宽 → 蜂窝 → 星链）。",
        "# “香港”“台湾”等地区组 = X·手动 → 这个地区的四个档，X家宽 = X家宽·手动 → 家宽、蜂窝、星链三个档，都不含别的地区的。",
        "# “国外默认”写明七个地区组（proxies），全部节点（去掉提示行）用 use 引用订阅再按一条筛选收，同简易版；",
        "# 不用 include-all：Stash 早期版本开了它会丢掉组里写明的成员。写明的成员排在前面、不经 filter 是按文档写的，没在 App 上看过（docs/09）。",
        "# 按名字筛节点的组写了 exclude-type: " + STASH_EXCLUDE_TYPE + "（同简易版）：订阅里直连类型的条目不进组。文档标 Stash 5.1 起；",
        "# 协议名写 Direct 是推断，5.0 及更早的版本遇到这个字段是略过还是报错没有核对（docs/09）。",
        "# 正则里用了否定前瞻等写法；Stash 用什么正则引擎官方文档没写，导入后请先看各地区的组里有没有节点（docs/09）。",
        "# 名称只是初筛，不证明实际出口；想看每个节点进了哪个地区、哪一档，运行 tools/check_node_names.py --home。",
    ]


def build_rules_text(m: Model, plan: Plan, strict: bool) -> List[str]:
    lines: List[str] = []

    def section(title: str):
        lines.append(f"  # ==== {title} ====")

    def add(line: str):
        lines.append("  - " + _scalar(line))

    def emit(rules: List[Rule], by_service=True):
        last = None
        for r in rules:
            if by_service and r.service != last:
                lines.append(f"  # -- {r.service} --")
                last = r.service
            add(rule_line(r))

    section("2 局域网、内网与系统联网检测（固定直连）")
    emit(plan.lan_for("stash"))
    # 2026-12-22 使用者定的（docs/06 第 37 项，project.yaml 的 front_rules）：紧跟在局域网后面、别的规则前面。DST-PORT 见文档“规则类型”。
    # 不影响 Stash 自己的 DNS 查询：文档“内置 DNS 服务”说它们默认直接出站、不经过规则（follow-rule 写明不开）。
    # App 去问别的 DNS 服务器时，Stash 是自己接过来回答、还是当成普通连接来匹配规则，文档没写，要在设备上看
    section(f"2a App 不用系统的 DNS、自己指定服务器直接连它的 {m.plain_dns_port} 端口：拒绝，免得 Claude 等国外网址交给国内 DNS；"
            "局域网里的（路由器）上面已经放行")
    add(f"DST-PORT,{m.plain_dns_port},REJECT")
    process = m.process_rules("stash")
    section(f"2a-2 {process[0][2]} 的程序不管连哪里都走 {process[0][2]} 组（只在 Mac 上起作用，iPhone、iPad 忽略这几条）")
    for kind, value, group in process:
        add(f"{kind},{value},{group}")
    section("2b 要真实地址的名单（dns 段 fake-ip-filter 里的那些）：先在本机由国内 DNS 解析，所以固定直连")
    emit(plan.real_ip_direct_for("stash"), by_service=False)
    section("3a 广告误杀例外：按没有广告规则时的业务目标放行")
    emit(plan.exceptions_for("stash"), by_service=False)
    section("3b 自有广告 / 跟踪拦截")
    emit(plan.ads_local, by_service=False)
    section("3c 广告集合（Stash 自带的 GEOSITE，首次用到时从 github.com 下载）")
    for x in m.adblock["remote_lists"]["stash"]:
        add(f"GEOSITE,{x['value']},广告拦截")
    section("4-5 产品专属、共享依赖与厂商规则（更具体的规则在前，由生成器排序）")
    emit(plan.product_for("stash"))
    section("6 国内外域名分类" + ("；严格版另用国内域名清单接住两个集合都没收的国内网站" if strict else ""))
    add("GEOSITE,cn,国内直连")
    add("GEOSITE,geolocation-!cn,国外默认")
    if strict:
        for x in m.strict["domestic_lists"]["stash"]:
            add(f"RULE-SET,{x['tag']},国内直连")
    section("7 服务专属 IP（不触发 DNS 解析）")
    emit(plan.service_ip_for("stash"))
    if strict:
        section("8 国内 IP：只对原本就是 IP 的连接生效（no-resolve），不为域名做本机解析")
        add("GEOIP,CN,国内直连,no-resolve")
        section("9 其余目标：包括没被任何域名规则接住的域名（不为判断规则在本机解析；按文档，TCP 一般把域名交给节点）")
    else:
        section("8 国内 IP 兜底（没被域名规则接住的域名在这里由本机的国内 DNS 解析）")
        add("GEOIP,CN,国内直连")
        section("9 其余目标")
    add("MATCH,国外默认")
    return lines


def build(m: Model, plan: Plan, sub_urls: Optional[List[str]] = None, strict: bool = False, simple: bool = False,
          home: bool = False) -> str:
    """simple：简易版（docs/10，2026-10-21）。和完整版只差 proxy-groups（没有自动类的组）和几行说明。
    home：家宽版（2026-12-13；m、plan 用 home.derived 算出来的）。和简易版只差 proxy-groups、占位节点和几行说明。"""
    p = m.project
    hc = m.hc
    if home and (simple or strict):
        raise ValueError("Stash 家宽版只有一份（不分简易版、严格版）")
    groups, ph_names = _edition(m, simple, home)
    dns_block = {"dns": _dns(m)}

    urls = sub_urls or [SUB_PLACEHOLDER]
    providers = {}
    for i, u in enumerate(urls, 1):
        providers[f"订阅{i}"] = {
            "url": u,
            "interval": 86400,
            # 文档“发布说明”2.6.5：Proxy-Providers 里可以设 benchmark-url 与 benchmark-timeout（单位：秒）；
            # 文档“延迟测试”建议只用 HTTP，所以用不带 TLS 的那个检测地址
            "benchmark-url": hc["url_http"],
            "benchmark-timeout": hc["timeout_ms"] // 1000,
        }
    out: List[str] = []
    out.append("# 由统一源生成，请勿手工修改；改动请在 source/ 中进行后重新生成。")
    out.append(f"# 统一源版本 {p['project']['source_version']}；目标：{p['targets']['stash']['core_simple_home' if simple or home else 'core']}")
    out.append("# 适用：iPhone / iPad / Mac 共用同一份配置。Stash 没有能在电脑上运行的内核，这份配置只按官方文档核对过，导入后请按 docs/09 验收。")
    if simple:
        out += simple_header(m, "stash-strict.yaml" if strict else "stash.yaml")
    if home:
        out += home_mod.header(m, "stash-simple.yaml", "stash")
    if (simple or home) and not strict:
        out.append(f"# ⚠ 一般请改用覆写 {'stash-jiakuan' if home else 'stash-simple'}.stoverride（盖在机场的配置上，用法在它的文件头）。"
                   + home_mod.PROVIDER_ONLY.format("Stash "))
    if strict:
        out.append("# 这是【严格版】：没有命中任何域名规则的连接，不为判断规则在本机解析域名，直接交给“国外默认”；国内网站靠 GEOSITE,cn 和 rule-providers 里的国内域名清单认出来。")
        out.append("# 清单里没有的国内网站会走代理（可能变慢，个别网站可能限制境外访问；没有实测）；遇到了可以在 App 里切回标准版 "
                   + ("stash-simple.yaml" if simple else "stash.yaml") + "。")
    if not sub_urls:
        out.append("# ⚠ 使用前必须把 proxy-providers 里的 url 换成你的订阅链接（当前是占位符，不可直接使用）。订阅要选 Clash / Stash 格式。")
        if simple:
            out.append("# 换订阅不改这个文件：Stash 5.0 以上装同一目录的 stash-simple-subscription.stoverride，在它的“参数”里填订阅链接，"
                       "配置更新以后不丢（docs/01“换订阅”一节）。")
    out.append("# 证书：本配置不含任何 MITM 证书或密码。")
    out.append("")
    out.append(_y({"mode": "rule", "log-level": "warning"}).rstrip())
    out.append("")
    out.append(_y(dns_block, _QuotedWildcards).rstrip())
    out.append("")
    if home:
        out += _home_notes(m)
    else:
        out.append("# 占位节点：每个地区一个，连本机一个没有程序在听的端口，连接会失败（多快失败没在 Stash 上量过）。")
        out.append("# Stash 的文档说一个代理都没有的策略组会被当作直连（DIRECT）；放上占位节点，某个地区一个节点都没有时，")
        out.append("# 这个地区的组里只剩它，连接失败而不是直连。它的名字只会被这个地区的筛选正则选中。有真节点时不要选它。")
        out.append("# 文档还说远程代理集为空时以 DIRECT 替代：下面每条节点筛选的开头都排除了 DIRECT、REJECT、REJECT-DROP 这几个名字。")
        if simple:
            out.append("# 简易版：地区组里直接是节点。文档说组内的代理默认按配置文件的顺序排（占位节点写在订阅前面），但 include-all 合并它们时的")
            out.append("# 完整顺序、第一次导入时默认选哪个，文档没写——如果默认选中的是占位节点，")
            out.append("# 走这个地区的连接会失败（不会直连）：导入后先在用到的地区组里点一个真节点（docs/09）。“国外默认”里没有占位节点。")
            out.append(f"# 简易版的组都写 interval: {m.simple['stash_group_interval_s']}：每 {m.simple['stash_group_interval_s']} 秒测一次延迟、刷新显示"
                       "（文档：不写时 Stash 默认每 600 秒测一次，负数关闭）。")
            out.append("# 纯手选：测速只刷新显示的延迟，不决定用哪个节点。")
        else:
            out.append(f"# 选择组都写 interval: {m.hc['stash_select_interval_s']}：不定时测延迟（文档：不写时 Stash 默认每 600 秒测一次，组里有组时递归测）；"
                       f"自动测速、故障转移、负载均衡组照旧每 {m.hc['interval_s']} 秒测（lazy）。")
    out.append(_y({"proxies": _placeholder_nodes(m, ph_names)}).rstrip())
    out.append("")
    out.append(_y({"proxy-providers": providers}).rstrip())
    out.append("")
    if home:
        out += _home_filter_notes()
        out.append("proxy-groups:")
        out += _home_groups_text(m, groups, list(providers))
        out.append("")
        out.append("rules:")
        out.extend(build_rules_text(m, plan, strict))
        out.append("")
        return "\n".join(out)
    out.append("# 节点筛选（filter）：按节点名称分地区的正则，由 source/regions.yaml 的词表拼出，不手写，和另外三个客户端是同一条，")
    out.append("# 只在开头多一段 (?!(?:DIRECT|REJECT|REJECT-DROP)$)：整个名字是内置策略的不选。")
    if simple:
        out.append("# 每个地区一条（按名字归到这个地区的全部节点，含名字说不清落地的）。“国外默认”另用一条全部节点（去掉提示行），")
        out.append("# 开头再多一段：七个占位节点不选。“国外默认”写明七个地区（proxies），节点用 use 引用订阅再按 filter 筛，不用 include-all：")
        out.append("# Stash 早期版本开了 include-all 会丢掉组里写明的成员（现行文档“策略组”；GPT 在 5.0.0 上看到七个地区都不见了）。")
        out.append("# 现行文档说写明的成员排在前面、不经 filter；5.0.0 上是不是这样要在设备上看（docs/09）。")
        out.append(f"# 直接用订阅的组（国外默认、七个地区、PayPal·美国固定）写了 exclude-type: {STASH_EXCLUDE_TYPE}：订阅里直连类型的条目不进组"
                   "（名字像“香港 01”的直连条目，选到它就是直连）。文档“策略组”标 Stash 5.1 起；协议名写 Direct 是推断，")
        out.append("# 5.0 及更早的版本遇到这个字段是略过还是报错没有核对（docs/09）。写明了 DIRECT 的组不写（会把 DIRECT 这个选项也排掉）。")
    else:
        out.append("# 每个地区两条：“手动”组用宽的（按名字归到这个地区的全部节点，含名字说不清落地的）；")
        out.append("# “自动 / 故障转移 / 负载均衡”用严的（flt-xx-auto：只收名字只指向这个地区的节点）。")
    out.append("# 同一条正则只写一次：第一次出现时用 &flt-xx 定义，之后用 *flt-xx 引用（YAML 的锚点 / 别名）。")
    out.append("# 正则里用了否定前瞻等写法；Stash 用什么正则引擎官方文档没写，导入后请先看各地区的组里有没有节点（docs/09）。")
    out.append("# 名称只是初筛，不证明实际出口；想看每个节点进了哪个组、为什么，运行 tools/check_node_names.py。")
    out.append("proxy-groups:")
    out += _groups_text(m, groups, simple, list(providers))
    if strict:
        out.append("")
        out.append("# 严格版的国内域名清单（直接订阅上游，内容跟着上游更新）。文档“配置样例”的写法：behavior: domain-text。")
        rp = {}
        for x in m.strict["domestic_lists"]["stash"]:
            rp[x["tag"]] = {"behavior": DOMAIN_TEXT, "url": x["url"], "interval": 86400}
        out.append(_y({"rule-providers": rp}).rstrip())
    out.append("")
    out.append("rules:")
    out.extend(build_rules_text(m, plan, strict))
    out.append("")
    return "\n".join(out)


# 盖在机场配置上的覆写（2026-12-22）：机场给的 Clash / Stash 配置照常导入、照常更新，这份盖在上面。
# 为什么：完整的 stash-*.yaml 用 proxy-providers 引进订阅，Stash 只读里面的 proxies（文档“远程代理集”），机场配置里自带的 dns、
# hosts 都丢了；有的机场靠这两段才查得到节点地址（使用者的就是：GPT 11 月在同一台 iPhone、同一份订阅上测，机场原配置
# 172 个节点通 168 个，我们的通 129 个，美国 14/14 比 0/14；问题清单 A2）。
# 合并规则（文档“覆写文件”）：文字、数字、开关盖掉原值；字典逐项合并；数组默认插到原数组前面；键后面写 #!replace 的整个换掉。
# 所以这份只写要改的：策略组、规则整个换掉；占位节点、要真实地址的名单插在机场的前面；机场的 proxies、proxy-providers、hosts、
# dns.nameserver、default-nameserver、fallback、proxy-server-nameserver（-policy）一个字都不写，原样留着。
# 要真实地址的名单（fake-ip-filter）不能换掉：有的机场把节点域名写进去、经自己的 DNS 改成别的名字再查，换掉以后一个节点都连不上
# （官方 mihomo 1.19.31 上试出来的，handoff/notes/r23_design/flclash_live/nodedns.py）。
# 机场的名单里万一有 Claude 的网址，本机就会先去查它的地址：给规则里归 Claude 的每个网址指定国外 DNS（claude_dns），
# 查也查不到国内去；每一条都写 #!replace，不然机场给同一个网址写的国内 DNS 会接在我们的后面。别的网站照机场的来（使用者 2026-12-22 放宽的）。
# 查网站：TCP 把域名交给节点，UDP 由 Stash 经节点去查（文件开头第 1 条），都不用本机的 nameserver。
# 改不了的：机场写在 hosts 里的别的域名、没用到的 rule-providers（覆写删不掉键）。
ON_AIRPORT_DNS = ("follow-rule", "ipv6", "nameserver-policy", "fake-ip-filter")

# 两个机场同时开（generator/backup.py）：Stash 没有改节点名的办法，主机场的节点写在它自己的配置里，也改不了；备用机场的用
# proxy-providers 引进来，改名靠一个小脚本（stash_rename.js）：订阅地址写一个假的（BACKUP_NODES），Stash 来取的时候由脚本接住，
# 替它下载使用者填的链接、给每个节点名加上后缀、把结果交回去。做法照 Sub-Store 的官方 Stash 覆写（http://sub.store 就是这样的假地址，
# 走普通的 http，不用装证书）。用 example.com：真的存在、查得到地址、专门留给文档举例用；链接不写在假地址里，
# 脚本万一没有接住，也只是取回一张没用的网页。
# 脚本写在覆写里（文档“管理脚本”的 payload，3.2.5 起），第一次用不必先连得上 GitHub；参数用 |json 写成带引号的文字（文档“覆写参数”）。
# 备用机场的节点域名：主机场的 DNS 可能只认自己的节点（使用者的主机场就让内核先问本机的监听端口，备用机场的名字在那里会得到假地址，
# 官方 mihomo 上试过，备用机场 81 个节点一个都连不上）。同一个脚本再交出一份这些域名的清单（BACKUP_DOMAINS），当规则集引用：
# 给真实地址、问参数“备用机场的 DNS”里填的那个（默认是普通的国内 DNS）。不写 proxy-server-nameserver-policy：文档说主机场没写
# proxy-server-nameserver 时带着它整份配置报错；所以主机场写了 proxy-server-nameserver、那个服务器又查不到别人的域名时，备用机场仍然连不上（没有上过真机）。
# 备用机场自己的 hosts、DNS（2026-12-24，使用者的两个机场都要靠它们）：远程代理集只读节点，所以别名由小脚本换到节点上；DNS 要填一次——
# 覆写里只有参数能写进 nameserver-policy，脚本改不了配置。没让脚本自己去问那个 DNS、把地址写死在节点上：那样换网络、机场换地址以后，要等下一次更新才跟上。
# 有的机场拒绝小脚本（2026-12-27，iPhone 真机：换了五种身份、照分流和直连，十种都是 403；同一条链接，Stash 自己当配置下载成功。认的是什么没查清，
# 日志里会写是谁拒绝的）：小脚本回一个 302，让 Stash 自己去下载真的链接，走的就是普通的远程代理集。这时没有后缀，也没有它的 hosts 和域名清单
# （Windows 上量过，不用 hosts 时 230 个节点通 211–212 个）。
# 机场的链接平时关着（真机上见过 403、401），每天的更新多半下不来。更新失败以后 Stash 留不留旧节点，文档没有写，所以两头都留：
# path 是文档写明的缓存，重新打开时先读它；小脚本另外存一份下载成功的，窗口关了以后填 DNS、换新版的覆写也用得上。
# 域名的清单从存着的那份里取，不用下载，所以一小时更新一次：机场换了入口的域名、使用者只更新了节点，新的域名不会一整天都问错 DNS。
FAKE_HOST = "example.com"
BACKUP_NODES, BACKUP_DOMAINS = f"http://{FAKE_HOST}/backup-airport.yaml", f"http://{FAKE_HOST}/backup-airport-domains.txt"
DOMAINS_SET, RENAME_SCRIPT = "backup-airport-domains", "备用机场改名"
BACKUP_URL_ARG, BACKUP_NAME_ARG, BACKUP_DNS_ARG = "backup_url", "backup_name", "backup_dns"


def claude_dns(m: Model, rules: List[str]) -> dict:
    """规则里归 Claude 的每个网址 → 国外 DNS（文档“内置 DNS 服务”的 nameserver-policy：写明的域名最优先，其次是通配符，最后是集合）。
    从写好的规则里取，不管是哪一段的，一条都不会漏。"""
    found = [re.fullmatch(r"\s*- DOMAIN(-SUFFIX)?,([^,]+),Claude", ln) for ln in rules]
    # 按后缀的写两行：不带通配的更优先，机场要是写了 claude.ai: 223.5.5.5，只写 +.claude.ai 盖不住它
    return {name: _Whole(m.dns["foreign_doh"]) for x in found if x for name in ([f"+.{x.group(2)}"] if x.group(1) else []) + [x.group(2)]}


def _dns_text(dns: dict) -> str:
    """只写 ON_AIRPORT_DNS 那几项。另起几行写的数组（_Whole）都在键后面加上 #!replace。"""
    return re.sub(r"^(    \S+:)$", r"\1 #!replace", _y({"dns": {k: dns[k] for k in ON_AIRPORT_DNS}}, _QuotedWildcards), flags=re.M).rstrip()


def _second_airport(m: Model) -> List[str]:
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "stash_rename.js"), encoding="utf-8") as f:
        code = f.read() + "\n" + backup.clash_js("renameNodes", "editNodes", "splitNodes", "readNode", "section", "hostsIn", "swapServers", "serversFor", "serversAt")
    if "${" in code:
        raise ValueError("Stash：stash_rename.js、clash_text.js 里不能有 ${，会被当成覆写的参数")
    sub = {"url": BACKUP_NODES, "path": "./providers/backup-airport.yaml", "interval": 86400, "benchmark-url": m.hc["url_http"], "benchmark-timeout": m.hc["timeout_ms"] // 1000}
    return [
        _y({"arguments-version": 1, "arguments": {
            BACKUP_URL_ARG: {"type": "input", "title": "备用机场的订阅链接", "required": True,
                             "description": "机场给的订阅链接（Clash / Stash 格式）。只存在这台设备上，分享这个覆写时不会带出去。填好、换过以后，到“远程资源”里把“备用机场”、" + DOMAINS_SET + " 各更新一次：“备用机场”写着“刚刚”才是下载到了，不然用的还是以前的节点。"},
            BACKUP_NAME_ARG: {"type": "input", "title": "备用机场的名字", "default": "备用", "required": True,
                              "description": "加在它每个节点名的后面，例如填 B：“台湾 05 家宽”变成“台湾 05 家宽·B”。别带地区名、“家宽”这类字。改了要更新一次备用机场的节点。"},
            BACKUP_DNS_ARG: {"type": "input", "title": "备用机场的 DNS", "default": m.dns["node_server_dns"][0], "required": True,
                             "description": "先不用改。要改的时候会弹一条通知，把通知里的地址填进来，再更新一次备用机场的节点。"},
        }}).rstrip(), "",
        "# 备用机场：下面两个 example.com 的地址是假的，Stash 来取的时候由小脚本接住，换成你填的链接去下载，改好名字再交给 Stash；",
        "# 第二个取的是备用机场节点的域名，dns 段用它",
        _y({"proxy-providers": {backup.NAME: sub}}).rstrip(),
        _y({"rule-providers": {DOMAINS_SET: {"behavior": "domain", "format": "text", "url": BACKUP_DOMAINS, "path": "./rules/backup-airport-domains.txt", "interval": 3600}}}).rstrip(),
        "http:",
        "  force-http-engine:",
        f"    - '{FAKE_HOST}:80'",
        "  script:",
        f"    - name: {RENAME_SCRIPT}",
        "      match: '^" + BACKUP_NODES.removesuffix(".yaml").replace(".", "\\.") + "'",
        "      type: request",
        "      timeout: 60",
        f"      argument: '{{\"url\":${{args.{BACKUP_URL_ARG}|json}},\"name\":${{args.{BACKUP_NAME_ARG}|json}},\"dns\":${{args.{BACKUP_DNS_ARG}|json}}}}'",
        "script-providers:",
        f"  {RENAME_SCRIPT}:",
        "    interval: 86400",
        "    payload: |",
        *(("      " + ln).rstrip() for ln in code.split("\n")),
        "",
    ]


def build_on_airport(m: Model, plan: Plan, home: bool = False, two: bool = False) -> str:
    """盖在机场配置上的覆写（.stoverride）。home=True 时 m、plan 用 home.derived 算出来的；否则是简易版。
    two：两个机场同时开用的那一份（文件名多一个 -2，装了它就不装另一份）：策略组、规则和另一份一个字都不差，
    多出备用机场的参数、订阅和改名的脚本。"""
    groups, names = _edition(m, not home, home)
    dns, rules = _dns(m), build_rules_text(m, plan, False)
    dns["nameserver-policy"] = {**dns["nameserver-policy"], **claude_dns(m, rules)}
    if two:
        dns["nameserver-policy"]["rule-set:" + DOMAINS_SET] = f"${{args.{BACKUP_DNS_ARG}}}"
        dns["fake-ip-filter"] = ["rule-set:" + DOMAINS_SET, *dns["fake-ip-filter"]]
    kind, version = ("家宽版", m.home["version"]) if home else ("简易版", m.simple["version"])
    how = ("每个地区先用你点的节点，它挂了只在同一个地区里换；整个地区都挂了就连不上，不会跨地区、不会直连。" if home
           else "每个地区一个组，点哪个节点用哪个；没点过的地区连不上，选中的挂了不会自动换。")
    steps = [
        "#   1. 主机场的 Clash / Stash 订阅链接照常导入（首页点配置的名字 → 从 URL 下载），选中它；",
        "#   2. 先去备用机场的网站上把订阅打开；装上这份覆写，在“参数”里填它的订阅链接和名字，启用。装了这份，就不装只有一个机场的那一份。",
        "#      再到“远程资源”里把“备用机场”更新一次，写着“刚刚”才是下载到了：链接填错的，它照旧用以前的节点，别处看不出来（2026-12-27 iPhone）；",
        "#      下载成功一次就行，以后链接关着，用的是存在这台设备上的那份；",
        "#      弹出通知“备用机场的 DNS 要改一下”的，把通知里的地址填进“备用机场的 DNS”，更新一次备用机场的节点；",
        f"#      以后换了链接：备用机场的节点、规则集 {DOMAINS_SET} 各更新一次（规则集不管它，一小时内也会自己跟上）；",
        "#   3. 第一次用时，用到的地区各点一个真节点（“·无可用节点”是占位的，连不上）。",
        "# 两个机场的节点都在同一个组里，直接点：备用机场的节点名后面多了“·备用”（换成你填的名字），主机场的不变。",
        *(["# 自动换的时候先主机场、后备用机场，都在同一个地区里。"] if home else []),
        "# 名字由下面的小脚本在这台设备上加：不用装证书，除了去下载你填的链接，不往别处发任何东西；下载到的节点只存在这台设备的 Stash 里。",
        "# 有的机场拒绝小脚本去下载（2026-12-27 在 iPhone 上碰到过，403）：这时改由 Stash 自己下载，节点照样有，只是名字后面没有“·备用”。",
        "# 这样的机场，链接关着时 Stash 会提示“无法更新”：节点不会少，不用管。想换新节点：在网站上打开链接，再点更新；还提示“无法更新”的，马上再点一次。",
        "# 小脚本接得住、改由 Stash 自己下载，在 iPhone 上都看到过（2026-12-27）。没有上过真机：主机场的配置给查节点另外指定了 DNS 时，备用机场的节点查不查得到地址。",
    ] if two else [
        "#   1. 机场的 Clash / Stash 订阅链接照常导入（首页点配置的名字 → 从 URL 下载），选中它；",
        "#   2. 装上这份覆写，启用；",
        "#   3. 第一次用时，用到的地区各点一个真节点（“·无可用节点”是占位的，连不上）。",
    ]
    out = [
        f"# Stash 覆写【{kind}{'，两个机场同时开' if two else ''}】（{version}）。统一源版本 {m.project['project']['source_version']}；由统一源生成，请勿手工修改。",
        # 2026-12-27 iPhone 真机（docs/08 第 44 轮）：配置里管不了，只能提醒
        "# iPhone 先关掉 设置 → Wi-Fi → 最下面的“连接助理”（iOS 27 以前叫“无线局域网助理”）：开着它，节点慢或者连不上时，iPhone 会自己用",
        "# 手机流量另开一条、不经过 Stash，网站看到的是中国的地址，Claude 也一样（2026-12-27 iPhone 实测；关掉以后没有再漏）。",
        "# 用法（Stash 5.1 起；iPhone、iPad、Mac 相同）：",
        *steps,
        "# 机场的节点、DNS、hosts 原样保留，策略组和规则换成我们的；机场的配置和这份覆写各更新各的，互不影响。",
        f"# {how}",
        "# 不含订阅、节点、密码，可以公开。5.1 以前的 Stash 不能用：那时的 include-all 会丢掉组里写明的地区，也不认 exclude-type。",
        "",
    ]
    out.append(_y({"name": f"统一源{kind}{'（两个机场）' if two else ''}", "desc": f"盖在机场配置上用。{how}iPhone 先关掉 设置 → Wi-Fi → 最下面的“连接助理”，不关 Claude 会漏。"}).rstrip())
    if two:
        out += _second_airport(m)
    out.append(_y({"mode": "rule", "log-level": "warning"}).rstrip())
    out += ["", "# 只写这四项，机场的 DNS 服务器一个都不改（查节点靠它们）。归 Claude 的网址各指定国外 DNS（机场给同一个网址写过的",
            "# 整个换掉）：机场的名单里就算有它们，也不会拿去问国内的 DNS",
            *(["# 备用机场节点的域名问参数里填的 DNS：主机场的可能只认自己的节点"] if two else []), _dns_text(dns)]
    out += ["", "# 占位节点：每个地区一个，连不上（本机 1 号端口）。这个地区一个节点都没有时组里只剩它：连接失败，不会变成直连",
            "# （文档“策略组”：一个代理都没有的组当作直连）。会插在机场的节点前面，不影响机场的节点。"]
    out.append(_y({"proxies": _placeholder_nodes(m, names)}).rstrip())
    out += ["", "# 按名字挑节点的正则由 source/regions.yaml 的词表拼出；include-all：从机场的节点里挑（按名字排序，文档“策略组”）。",
            "# 开头排除 DIRECT 这几个名字，exclude-type 排除直连类型的条目。", "proxy-groups: #!replace"]
    out += _home_groups_text(m, groups, None) if home else _groups_text(m, groups, True, None)
    out += ["", "rules: #!replace"] + rules + [""]
    return "\n".join(out)


# 换订阅用的覆写（使用者 2026-12-13 定的，docs/00：“需要做一下 / 等 GPT 审核报告再改版做进去”）。
# 只给完整的简易版配置（stash-simple*.yaml）用；2026-12-22 起推荐上面那种覆写，机场的配置原样留着，不用在这里填订阅。
# 文档“覆写文件”的“覆写参数”一节（stash.wiki，2026-12-01 更新、12-13 读；iOS/tvOS/macOS 5.0+）：
#   顶层写 arguments-version: 1 和 arguments，正文里用 '${args.参数名}' 引用；input 类型 + required: true 是必填的文本，
#   没填不能启用；arguments、arguments-version 只用来生成表单，不进最终配置；
#   参数值随每个装好的覆写单独存在本设备上，覆写远程更新时保留；分享、导出覆写时只带原始文件（不带填的值）。
# 合并规则（同一页）：字典递归合并——proxy-providers → 订阅1 → url 只换掉 url，interval、benchmark-url 等照旧用配置里的。
# 所以仓库里这份文件不含订阅；订阅链接只在 App 的参数表单里填一次，配置更新、覆写更新都不会冲掉。
# 只覆盖“订阅1”：公开的简易版只有这一个订阅（另加订阅的写法见 docs/01）。标准版、严格版的订阅名相同，一份覆写两份都管。
SUB_OVERRIDE_ARG = "sub_url"


def build_sub_override(m: Model) -> str:
    """Stash 简易版换订阅用的覆写文件（.stoverride）。不含订阅链接、不含节点。"""
    p = m.project
    body = {
        "name": "统一源简易版：换订阅",
        "desc": "装好后在这个覆写的“参数”里填机场给的订阅链接（Clash / Stash 格式）。只改 stash-simple.yaml、"
                "stash-simple-strict.yaml 的“订阅1”；配置、覆写更新后填的链接不丢。要 Stash 5.0 以上。",
        "arguments-version": 1,
        "arguments": {
            SUB_OVERRIDE_ARG: {
                "type": "input",
                "title": "订阅链接",
                "description": "机场给的订阅链接（Clash / Stash 格式）。只存在这台设备上，分享这个覆写时不会带出去。",
                "required": True,
            },
        },
    }
    out = [
        "# 由统一源生成，请勿手工修改；改动请在 source/ 中进行后重新生成。",
        f"# 统一源版本 {p['project']['source_version']}；用于 stash-simple.yaml、stash-simple-strict.yaml（简易版 {m.simple['version']}）。",
        "# 换订阅用的覆写：订阅链接不写在这个文件里，装好以后在 App 的“参数”里填（文档“覆写文件”的“覆写参数”，Stash 5.0 以上）。",
        "# 填的链接只存在这台设备上；覆写、配置远程更新时保留；分享或导出这个覆写只带这个文件本身。",
        "# 5.0 以下的 Stash 不认参数：不要用这份，照 docs/01“换订阅”一节手写四行的覆写。",
        "",
    ]
    out.append(_y(body).rstrip())
    # 引用写在加了引号的字符串里（文档：“引用需要写在 YAML 字符串中，建议加上引号”）；PyYAML 不给这种值加引号，所以手写这三行
    out += ["proxy-providers:", "  订阅1:", "    url: '${args." + SUB_OVERRIDE_ARG + "}'", ""]
    return "\n".join(out)
