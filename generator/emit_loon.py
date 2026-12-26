"""Loon 产物（iPhone / iPad / Mac 共用）。
语法依据：https://nsloon.app/docs/（规则优先级：本地 > 插件 > 订阅；域名规则先于 IP 规则，Loon 3.0.3+）。
[General] 用到的参数里要求最高的是 hijack-dns（3.2.5 (789) 起）；ip-mode 3.2.3 (754) 起，domain-reject-mode、udp-fallback-mode
3.2.0 (702) 起（官方“通用配置”页 https://nsloon.app/docs/General/，2026-11-18 读取）。所以这份配置要 Loon 3.2.5 (789) 及以上。
规则里的 DEST-PORT 要 3.1.7；PROCESS-NAME 只在 Mac 上起作用，iPhone、iPad 忽略它（官方“进程规则”页
https://nsloon.app/docs/Rule/process_rule，2026-12-22 读取；从哪一版起能写，页面没说，要在 iPhone 上确认能导入）。
策略组：select / url-test / fallback / load-balance，支持嵌套；节点筛选用 [Remote Filter] NameRegex
（官方“节点筛选”页 https://nsloon.app/docs/Node/nodefilter 的常用正则里有否定前瞻 ^(?!.*A)，没有说明用的是什么正则引擎；
地区正则由 source/regions.yaml 的词表拼出，见 generator/regions.py）。

严格版（build 的 strict=True，另存为 loon-strict.conf；设定在 source/strict.yaml，说明见 generator/strict.py）与标准版只差两处：
  1. 末尾的 GEOIP,CN 加 no-resolve——官方 IP 规则页：加了它“规则只匹配目标地址已经是 IP 的请求，不会为域名执行 DNS 查询”；
     GEOIP 与 no-resolve 写在一起的官方例子在逻辑规则页（https://nsloon.app/docs/Rule/logic_rule/ 的子规则 (GEOIP,CN,no-resolve)），
     单独一行的写法没有官方例子，要在设备上确认。这样全部 IP 规则都带 no-resolve，没命中域名规则的域名不解析，落到 FINAL；
  2. [Remote Rule] 在广告集合之后多订阅国内域名清单，直接写 DIRECT（见下面“第 24 项”）。
要真实地址的名单（real-ip）的固定直连规则，2026-10-07（待决事项第 15 项）起两版都写，不再是严格版独有的
（以前这里写着第 3 处差别，2026-11-18 第二份全项目复核 C8 指出已经过时）。

第 24 项（docs/06，2026-12-12 使用者选 ②）：规则源里交给“国内直连”组的规则，在 Loon 上直接写 DIRECT——本地规则、
末尾的 GEOIP,CN 兜底、严格版订阅的国内域名清单都是。GPT 两次在 Loon 日志里看到“Can not find policy: 国内直连, use the
global first node.”（推断是切换配置的那一刻组还没加载），写 DIRECT 就不经过这个组，不会退到第一个节点。“国内直连”组本身保留：
Apple AI、Apple Push 两组的选项里还用它。代价是 Loon 的请求记录里这些连接显示 DIRECT，和另外几端不一样。"""
from __future__ import annotations

from dataclasses import replace
from typing import List

from . import home as home_mod
from . import strict as strict_mod
from .groups import ALL_LABEL, GroupSpec, NodeFilter, build_groups, shared_filter_labels, simple_header
from .model import DOMESTIC_GROUP, Model, Plan
from .regions import compose_numbered
from .util import Rule, check_regex_line_safe

MODES = ["manual_first", "manual", "auto", "failover", "balance"]
SUB_PLACEHOLDER = "https://REPLACE-ME.invalid/请替换为你的订阅链接"
MIX_NUMBERS = list(range(1, 21))        # 按编号混排到 20 号；再往后的、认不出编号的按订阅里的先后跟在后面


def loon_target(target: str) -> str:
    """规则的去向：交给“国内直连”组的直接写 DIRECT（第 24 项 ②，见模块说明）；其余照原样。"""
    return "DIRECT" if target == DOMESTIC_GROUP else target


def rule_line(r: Rule) -> str:
    t = loon_target(r.target)
    return {
        "domain": f"DOMAIN,{r.value},{t}",
        "suffix": f"DOMAIN-SUFFIX,{r.value},{t}",
        "keyword": f"DOMAIN-KEYWORD,{r.value},{t}",
        "ip4": f"IP-CIDR,{r.value},{t},no-resolve",
        "ip6": f"IP-CIDR6,{r.value},{t},no-resolve",
    }[r.kind]


def filter_regex(nf: NodeFilter, no_placeholder: bool = False) -> str:
    """写进 [Remote Filter] 的正则。no_placeholder（简易版）：开头另加“不收占位节点的名字”，和家宽版一样——占位是配置里写的节点，
    官方“节点筛选”页说筛选从本地节点和订阅节点中建立分类，不排除的话占位可能混进“国外默认”、或者排到真节点前面。
    固定节点（完整名称相同才算）的那一条选不中占位，不用加。"""
    rx = nf.final_regex()
    if no_placeholder and not nf.pinned:
        rx = home_mod.with_condition(rx, home_mod.NO_PLACEHOLDER)
    check_regex_line_safe(rx)
    return rx


def mix_by_number(m: Model, groups: List[GroupSpec]) -> List[GroupSpec]:
    """使用者 2026-12-25 定的（docs/06 第 39 项 ②）：在组里选节点时，两个机场同一个编号的普通节点挨在一起——
    台湾 01（主）、台湾 01（备）、台湾 02（主）……。Loon 的组按写的先后一条筛选一条筛选地排，一条筛选里按订阅的先后，
    所以把“普通节点”那条按编号拆开：一个编号一条（F-TW-01 到 F-TW-20），其余的在 F-TW-REST，合起来还是原来那些节点，一个不多一个不少。
    改的是家宽版的六个 X·手动、简易版的六个地区组。不改的：其他地区（各国的都有，编号没有可比的）、家宽的手动组和自动换的组——
    备用机场的家宽从 01 开始编，混了以后 Claude、PayPal 没点过时用的就换成备用机场的了；自动换的组仍然先用完主机场。
    别的软件不改：Stash 要多出几十个组，Quantumult X 一个组只能写一条筛选；FlClash 见 docs/06 第 39 项。"""
    barred = [w for t in m.home["tiers"] for w in t["words"]]
    out: List[GroupSpec] = []
    for g in groups:
        if g.role == "region_simple":
            whole = g.nodes
        elif g.role == "home_region_manual" and g.region != m.other_region["id"]:
            whole = g.tiered[0]                                 # 普通档；家宽、蜂窝、星链那几档照旧排在后面
        else:
            out.append(g)
            continue
        numbered = [NodeFilter(f"{g.region}-{n:02d}", compose_numbered(m.region_spec, g.region, barred, [n])) for n in MIX_NUMBERS]
        any_number = compose_numbered(m.region_spec, g.region, barred, MIX_NUMBERS)
        rest = NodeFilter(f"{g.region}-rest",
                          home_mod.with_condition(whole.final_regex(), "(?!" + any_number[len(home_mod.PREFIX):] + ")"))
        out.append(replace(g, nodes=None, tiered=numbered + [rest] + g.tiered[1:]))
    return out


def by_subscription(m: Model, groups: List[GroupSpec]) -> List[GroupSpec]:
    """地区选择组只用一条筛选，保留 Loon 的来源顺序，不依赖用户填写的机场名。
    只改六个地区的手动列表。遇到落地不明的节点，仍只允许在占位后手动选择。
    地区回退池、住宅池与 Claude、PayPal 保留原有的分档和拒绝策略。
    简易版原本每个地区就只有一条筛选，直接保留。
    """
    strict = m.node_regexes_strict()
    ordered = []
    for group in groups:
        if group.role == "home_region_manual" and group.region != m.other_region["id"]:
            rx = home_mod.with_condition(strict[group.region], home_mod.NO_PLACEHOLDER)
            source = NodeFilter(f"{group.region}-source", rx)
            group = replace(group, tiered=[source], comment=(
                "在本地区按订阅顺序选节点。先加备用，再加主机场，确认主机场排在上方。"
                "落地明确的节点先列，然后是不可用占位，最后是仅供手选的待确认节点。"))
        ordered.append(group)
    return ordered


def layout_groups(m: Model, layout: str, *, source_order: bool = False) -> List[GroupSpec]:
    """这一版（full / simple / home）写进配置的策略组。"""
    groups = build_groups(m, MODES, layout)
    if layout == "full":
        return groups
    return by_subscription(m, groups) if source_order else mix_by_number(m, groups)


def simple_filter_names(m: Model, groups: List[GroupSpec]) -> dict:
    """完整版、简易版：{正则: 筛选名}。"""
    return {rx: "F-" + label.upper()
            for rx, label in shared_filter_labels(groups, [r["id"] for r in m.regions] + [m.other_region["id"]]).items()}


def home_filter_names(groups: List[GroupSpec]) -> dict:
    """家宽版：{正则: 筛选名}。全部节点的那条（只给“国外默认”）叫 F-ALL；按档的（名字只指向这个地区的；地区组和手动层共用）叫 F-HK-HOME；
    手动层按编号拆开的叫 F-HK-01、F-HK-REST（mix_by_number）；
    名字说不清落地的（手动层排在占位节点后面，只供手选；审核第 1 轮 F01，2026-12-14）叫 F-HK-UNSURE、F-HK-UNSURE-HOME。
    同一条正则只写一次。"""
    names: dict = {}
    for f in (f for g in groups for f in ([g.nodes] if g.nodes else []) + list(g.tiered) + list(g.after_placeholder)):
        rx = f.final_regex()
        if rx in names:
            continue
        if f.label == ALL_LABEL:
            names[rx] = "F-ALL"
        elif f.label.startswith("u-"):
            rid, kind = f.label[2:].rsplit("-", 1)
            names[rx] = "F-" + rid.upper() + "-UNSURE" + ("-HOME" if kind == "home" else "")
        else:
            rid, tid = f.label.rsplit("-", 1)
            names[rx] = "F-" + rid.upper() + "-" + tid.upper()
    if len(set(names.values())) != len(names):
        raise ValueError("家宽版 Loon 的筛选名重复")
    return names


def build(m: Model, plan: Plan, sub_urls: List[str] | None = None, strict: bool = False, simple: bool = False,
          home: bool = False, *, source_order: bool = False) -> str:
    """simple：简易版（docs/10，2026-10-21）。和完整版只差策略组（[Remote Filter] 多一条全部节点、没有自动类的组）和几行说明。
    home：家宽版（2026-12-13，generator/home.py）。m、plan 要用 home.derived() 得到的；规则、DNS 与简易版相同，只有策略组不同。
    家宽版只出标准版（没有严格版）。"""
    if home and (simple or strict):
        raise ValueError("家宽版只出标准版，不和 simple / strict 一起用")
    p = m.project
    hc = m.hc
    dns = m.dns
    groups = layout_groups(m, "home" if home else ("simple" if simple else "full"), source_order=source_order)
    names = home_filter_names(groups) if home else simple_filter_names(m, groups)
    flat = home_mod.loon_members(groups) if home else {g.name: home_mod.own_items(g) for g in groups}

    def _filter_name(nf: NodeFilter) -> str:
        return names[nf.final_regex()]

    L: List[str] = []
    L.append("# 由统一源生成，请勿手工修改；改动请在 source/ 中进行后重新生成。")
    L.append(f"# 统一源版本 {p['project']['source_version']}；目标：{p['targets']['loon']['core']}")
    L.append("# 适用：iPhone / iPad / Mac 共用同一份配置（平台验收分别记录）")
    if simple:
        L += simple_header(m, "loon-strict.conf" if strict else "loon.conf")
    if home:
        header = home_mod.header(m, "loon-simple.conf", "loon")
        if source_order:
            header[header.index(home_mod.MANUAL_HEAD["loon"])] = (
                "# 六个地区的 X·手动 按订阅顺序列出落地明确的节点，主机场整批在前需要主机场订阅排在第一。"
                "占位之后的节点只供手选。家宽手动组、自动回退池仍按档排列。")
        L += header
    if strict:
        L.append("# 这是【严格版】：没有命中任何域名规则的连接，不为判断规则在本机解析域名，直接交给“国外默认”；国内网站靠 [Remote Rule] 里的国内域名清单认出来。")
        L.append("# 清单里没有的国内网站会走代理（可能变慢，个别网站可能限制境外访问；没有实测）；遇到了可以在 App 里切回标准版 "
                 + ("loon-simple.conf" if simple else "loon.conf") + "。导入后请按 docs/09 的严格版一节验收。")
        L.append(f"# [Remote Rule] 的最后一条引用 {m.strict['publish_base']} 下的规则文件：那个文件还没有发布、改了名、"
                 "或者仓库改成私有时，这条订阅会加载失败，只收在它里面的国内网站（整段 .cn 等）会改走代理。")
    if not sub_urls:
        L.append("# ⚠ 使用前要加上你自己的订阅：[Remote Proxy] 里的“订阅1”只是占位，已停用（怎么加见那一段的说明）。")
    L.append("# 证书：本配置不含任何 MITM 证书或密码，如需复写 / 脚本请在设备上自行生成并信任证书。")
    L.append("")

    lan4 = ",".join(p["lan"]["ipv4"][1:])       # 去掉 0.0.0.0/8
    real_ip = []
    for x in dns["real_ip"]:
        real_ip.append(("*." + x["suffix"]) if "suffix" in x else x["domain"])
    L += [
        "[General]",
        # 官方取值是 v4-only、dual、prefer-v4、prefer-v6、v6-only（通用配置页“IP 模式”）。以前写的 ipv4-only 不在里面
        # （第二份全项目复核 C1），App 照样导入，但不按“只用 IPv4”办；v4-only：不查 AAAA，并拒绝 IPv6 连接
        "ip-mode = " + ("dual" if dns["ipv6_answers"] else "v4-only"),
        # 虚拟网卡要不要配 IPv6 地址（官方“通用配置”页：off / auto / always，没写默认值；官方示例配置写的是 auto）。2026-12-22 加：
        # 不写时第三轮真机的 Mac 界面显示“TUN IPv6 配置 关闭”，那样在有 IPv6 的网络里，程序直接连的 IPv6 地址不进 Loon、直接出去
        # （推断；那次 Mac 的网络没有 IPv6 出口，没验证到）。iPhone 上不写也进了 Loon（事实，同一轮，香港节点出去的）。
        # 使用者定的第一目标里有“IPv6 不泄露”（docs/06 2026-12-22）
        "ipv6-vif = auto",
        "dns-server = " + ",".join(dns["domestic_plain"]),
        "doh-server = " + ",".join(dns["domestic_doh"]),
        "sni-sniffing = true",
        "disable-stun = false",
        "dns-reject-mode = LOOPBACKIP",            # 官方写法是全大写（LOOPBACKIP / NOANSWER / NXDOMAIN），以前写的 LoopbackIP
        "domain-reject-mode = DNS",
        "udp-fallback-mode = REJECT",
        "allow-wifi-access = false",
        "interface-mode = auto",
        f"test-timeout = {hc['timeout_ms'] // 1000}",
        "disconnect-on-policy-change = false",
        # switch-node-after-failure-times 不再写：官方列在“已弃用参数”里（“Loon 现已自动检测节点可用性”；第二份全项目复核 C7）
        f"proxy-test-url = {hc['url_http']}",
        "internet-test-url = http://connectivitycheck.platform.hicloud.com/generate_204",
        "skip-proxy = 192.168.0.0/16,10.0.0.0/8,172.16.0.0/12,100.64.0.0/10,127.0.0.0/8,localhost,*.local,*.lan,captive.apple.com",
        f"bypass-tun = {lan4},192.0.0.0/24,192.0.2.0/24,192.88.99.0/24,198.51.100.0/24,203.0.113.0/24",
        "real-ip = " + ",".join(real_ip),
        # 程序不用系统的 DNS、自己指定服务器时，发往任何服务器 53 端口的 UDP 查询都由 Loon 接管、返回 Fake IP（官方“通用配置”页和
        # 示例配置的写法；2026-12-22 改，以前只写了四个地址）。没接管到的由规则 2a-1 拒绝：TCP 的，和第三轮真机 Mac 的 0.6.0
        # 测试版上看到的那种（写了 *:53 仍有查询直接出去）
        "hijack-dns = *:53",
        "",
        "[Host]",
    ]
    for sfx in m.project["lan"]["domain_suffix"]:          # 与其他三端同一份局域网后缀
        L.append(f"*.{sfx} = server:system")
    # 订阅行不写 server-dns（2026-12-21 起；12-06 到 12-20 写的是 project.yaml 的 node_server_dns）。
    # 官方“订阅”页（https://nsloon.app/docs/Node/subscription）“DNS 与 Host Map 匹配顺序”：订阅自带的 [Host] → 主配置的
    # Host Map → 主配置 [Remote Proxy] 给这条订阅写的 server-dns → 订阅节点行的 server-dns → 订阅自带的 [DNS] → SSID DNS 和
    # 全局 DNS；“一旦命中指定的节点 DNS，查询失败时不会继续回落到下一层配置”。我们写的那一项排在机场订阅自带的 [DNS] 前面：
    # 第三轮真机（docs/08，L-DNS-01）使用者的机场订阅自带两个 DoH 和五条 Host，原版 Mac 上 20 个节点 0 个能用、删掉这一项
    # 19/20，iPhone 上反过来加回去六组全失败。12-06 使用者定的是“和机场自带配置一样”，机场自己的 Loon 配置订阅行也不写这一项。
    # 不写以后：订阅自带 DNS 的机场用它自己的；不带的用 SSID DNS 和上面的全局 DNS（同时写了普通和加密的，官方“DNS”页说优先用
    # 加密的；12-06 担心的就是这条路，Loon 上没有单独对照过，是推断，docs/06）。
    # 服务器是局域网名字的节点（例如 gateway.lan）仍交给系统 DNS：上面 [Host] 的 *.lan 等 = server:system 是主配置的 Host Map，
    # 排在全局 DNS 前面（订阅自带的 [Host] 写了同一个名字时它优先）。只管 [Host] 里写了的那几个后缀（project.yaml 的
    # lan.domain_suffix），不带点的主机名不在内；没有在 App 里验证（docs/03）。
    L += ["", "[Proxy]"]
    if simple:
        # 2026-12-22 使用者定的（和家宽版一样，12-13）：某个地区一个节点都没有时组里还剩一个连不上的，不是空组。
        # 空组在 Loon 上不会断开：第三轮真机（iPhone 3.5.4）请求从全局第一个节点出去，那次是香港 01（docs/02）。
        # 写法、为什么不是“马上失败”见下面家宽版那一段
        L.append("# 占位节点：连不上（本机 1 号端口）。排在每个地区组的最后：这个地区一个节点都没有时组里只剩它，连接失败而不是直连；"
                 "平时没点过用排第一的，是真节点。不要点它")
        for g in groups:
            if g.role in ("region_simple", "other_region"):
                L.append(f"{g.placeholder} = HTTP,{home_mod.PLACEHOLDER_SERVER},{home_mod.PLACEHOLDER_PORT}")
    if home:
        # 占位节点（2026-12-13 使用者定的）：连本机 1 号端口，没有程序在听，测试和连接都会失败。“马上失败”是以前的推断，
        # 第三轮真机（2026-12-20 iPhone）业务请求经过它时等了约 10 秒、另一次约 50 秒才失败（docs/08、docs/11）。放在每个地区手动层里
        # 名字只指向这个地区的节点后面（2026-12-14 起后面还有名字说不清落地的），每个故障转移组的最后也放一个：
        # 这个地区一个节点都没有时组里只剩它，连接失败，不会从香港 01 出去（空组的实测见上面简易版那一段）。写法照官方示例配置的 HTTP 节点，
        # 没有账号密码；导入、测试是否如上，要在设备上看（docs/09）
        L.append("# 占位节点：连不上（本机 1 号端口）。某个地区一个节点都没有时，那个地区的组里只剩它，连接失败而不是直连；"
                 "X·手动 里名字说不清落地的节点排在它后面，按文档没点过时不会被用上（没在 App 上验证）")
        for ph in home_mod.placeholders(groups):
            L.append(f"{ph} = HTTP,{home_mod.PLACEHOLDER_SERVER},{home_mod.PLACEHOLDER_PORT}")
    # 占位订阅默认停用（2026-12-21 起，第三轮真机 J17）：使用者在 App 里另外加了自己的订阅、占位的“订阅1”还开着时，
    # Loon 每次回到前台都去下载这个不存在的网址（iPhone 上停用后两轮 0 次，重新启用又出现）。代价：直接在这一行换网址的，
    # 要把 enabled=false 一起改成 true（或者在 App 里长按这条订阅点“启用”）。填了真订阅的私有版照旧启用。
    L += ["", "[Remote Proxy]"]
    if not sub_urls:
        L.append("# 占位订阅，已停用。在 App 的“订阅节点”里添加你自己的订阅就行（名字别和已有的订阅重名）；"
                 "要直接改这一行，就把网址换成你的、enabled=false 改成 true，后面的参数保留（见 docs/01）")
        # 第三轮真机 J23/C44（2026-12-21 iPhone 3.5.4）：链接导入勾了“托管”的配置，“全覆盖更新”默认开，从网址更新时
        # 在 App 里加的订阅没了；关掉以后保留。托管配置默认每 7 天自动更新一次（同一次看到的界面）
        L.append("# 用链接导入、勾了“托管”的：先在这份配置的“更新策略”里关掉“全覆盖更新”，不然更新配置时会冲掉你加的订阅"
                 "（2026-12-21 iPhone 实测；托管配置默认每 7 天自动更新）")
    for i, u in enumerate(sub_urls or [SUB_PLACEHOLDER], 1):
        on = "true" if sub_urls else "false"
        L.append(f"订阅{i} = {u}, udp=true, fast-open=false, vmess-aead=true, enabled={on}")

    # 节点筛选：正则由 source/regions.yaml 的词表拼出（generator/regions.py）；同一条正则只定义一次
    L += ["", "[Remote Filter]",
          "# 按节点名称分地区。名称只是初筛，不证明实际出口；想看每个节点进了哪个组、为什么，",
          "# 在电脑上运行 tools/check_node_names.py。"]
    if source_order and (home or simple):
        L += ["# 六个地区按订阅顺序列出节点。同一订阅内保留机场提供的次序。",
              "# 先添加备用机场，再添加主机场。已有订阅请确认主机场在第一位。",
              "# 国外默认的 F-ALL 和各业务组的地区范围不变。"]
        if home:
            L += ["# F-XX-SOURCE 只匹配本地区明确落地的节点。落地不明确的仍然排在占位后。",
                  "# 自动换节点和家宽组保持原有分档。"]
    elif home:
        L += ["# 每个地区每档一条（档按名字里的词分：家宽或住宅、蜂窝、星链，繁体也认；都没有是普通；有几档的词按更贵的那档算）：",
              "# F-XX-档 只收名字只指向这个地区的节点（自动换用，X·手动 里也排在前面）；",
              "# F-XX-UNSURE（家宽手动层用 F-XX-UNSURE-HOME）是名字说不清落地的，只在 X·手动 里排在占位节点后面，你点了才用。",
              f"# F-XX-01 到 F-XX-{MIX_NUMBERS[-1]}、F-XX-REST 只给 X·手动 用，合起来就是 F-XX-NORMAL：普通节点一个编号一条，"
              "两个机场同一个编号的就挨在一起",
              "# （台湾 01 主、台湾 01 备、台湾 02 主……）；没有编号的、编号更大的在 F-XX-REST。",
              "# 其他地区只有一套（F-OTHER-档）。F-ALL 是全部节点（去掉“剩余流量”这类提示行），只给“国外默认”用。"]
    elif simple:
        L += [f"# 每个地区：F-XX-01 到 F-XX-{MIX_NUMBERS[-1]} 是普通节点，一个编号一条，两个机场同一个编号的就挨在一起"
              "（台湾 01 主、台湾 01 备、台湾 02 主……）；",
              "# F-XX-REST 是这个地区其余的节点（家宽、没有编号的、编号更大的、名字说不清落地的）。其他地区只有 F-OTHER 一条；",
              "# F-ALL 是全部节点（去掉“剩余流量”这类提示行），给“国外默认”用。每条开头都先排除占位节点的名字。"]
    else:
        L += ["# 每个地区两条：F-XX 是按名字归到这个地区的全部节点（手动组用，含名字说不清落地的）；",
              "# F-XX-AUTO 只收名字只指向这个地区的节点（自动 / 故障转移 / 负载均衡用）。"]
    seen = set()
    for g in groups:
        for nf in (g.nodes, g.backup_nodes, *g.tiered, *g.after_placeholder):
            if nf is None:
                continue
            name = _filter_name(nf)
            if name in seen:
                continue
            seen.add(name)
            L.append(f'{name} = NameRegex, FilterKey = "{filter_regex(nf, no_placeholder=simple)}"')

    L += ["", "[Proxy Group]",
          "# 每行末尾的 img-url 是策略组图标的地址（图片在图标仓库里，只影响显示，不影响分流；见 source/icons.yaml）。"]
    if home:
        L += ["# 家宽版：X·手动 是选择组，你在里面点的节点就是这个地区固定用的；“香港”“台湾”等地区组和 X家宽 是故障转移组",
              "# （fallback：官方策略组页“定期测试节点，并选择列表中第一个可用节点”），里面只有自己地区的：先 X·手动，再这个地区按档的筛选，",
              "# 最后一个本地区的占位节点。官方以前的示例配置（LoonExampleConfig 的 example.conf）在 fallback 的注释里写",
              "# “只支持单个节点和远端节点，其他会被忽略”，现行文档说策略组“支持嵌套”，iPhone 上（2026-12-19、22）里面的 X·手动 是起作用的；",
              "# 万一被忽略，也只是少了“先用你固定的”，剩下的还是这个地区的节点；筛选都是空的时还剩占位（连不上），不是空组。",
              "# “国外默认”是七个地区组，后面接 F-ALL（全部节点），同简易版：选地区时在那个地区里自动换，直接点单个节点就固定用它。",
              "# 写法同官方示例配置（PROXY = select,Auto,Fallback,LoadBalance,SS,…,Subs,HK,DIRECT：策略组、节点、订阅、筛选放在一起）。",
              "# Loon 不能藏组，这些组你都看得到。"]
    elif simple:
        L += ["# 简易版只有选择组（select）：地区组里直接是节点，最后一个是占位（连不上），点哪个用哪个，挂了不会自动换。",
              "# “国外默认”在七个地区后面接 F-ALL（全部节点），写法同官方示例配置",
              "# （PROXY = select,Auto,Fallback,LoadBalance,SS,…,Subs,HK,DIRECT：策略组、节点、订阅、筛选放在一起）。"]
    else:
        L += ["# 注意：Loon 官方示例配置注释写明 url-test / fallback“只支持单个节点和远端节点，其他会被忽略”，",
              "# 而现行文档说策略组“支持嵌套”。为避免“手动优先”组在前一种情况下变成空组，它在两个成员组之后",
              "# 还附带同地区节点：若嵌套生效，按 手动 → 自动 → 同地区节点 的顺序；若嵌套被忽略，退化为同地区顺序故障转移，",
              "# 仍不跨国、不直连。实际是哪一种，需要在设备上查看该组的成员列表确认。"]
    for g in groups:
        if g.comment:
            L.append(f"# {g.name}：{g.comment}")
        if g.name == DOMESTIC_GROUP:
            why = ("# Loon 上国内的规则直接写 DIRECT、不指向这个组（2026-12-12 第 24 项 ②：切换配置的那一刻组可能还没加载，"
                   "Loon 会改用第一个节点）；")
            if home:
                # 家宽版审核第 3 轮 C08：以前照抄简易版写“只留给 Apple AI、Apple Push”，家宽版里它是很多业务组的一项
                users = [x.name for x in groups if x.name != DOMESTIC_GROUP and DOMESTIC_GROUP in flat[x.name]]
                firsts = [x.name for x in groups if x.name != DOMESTIC_GROUP and flat[x.name][:1] == [DOMESTIC_GROUP]]
                L.append(why + f"这个组是 {len(users)} 个业务组里的一项（你手动选了才用），其中 {'、'.join(firsts)} "
                         "第一次导入时默认选它；请求记录里国内连接显示 DIRECT")
            else:
                L.append(why + "这个组只留给 Apple AI、Apple Push 当“直连”选项，请求记录里国内连接显示 DIRECT")
        # 成员组在前，节点筛选在后，再是占位节点（home.own_items）；完整版的“手动优先”另带同地区节点
        members = [x if isinstance(x, str) else _filter_name(x) for x in flat[g.name] + ([g.backup_nodes] if g.backup_nodes else [])]
        head = f"{g.name} = {g.kind}," + ",".join(members)
        interval = g.interval_s or hc["interval_s"]
        if g.kind == "url-test":
            head += f",url = {hc['url_http']},interval = {interval},tolerance = {hc['tolerance_ms']}"
        elif g.kind == "fallback":
            head += f",url = {hc['url_http']},interval = {interval},max-timeout = {hc['timeout_ms']}"
        elif g.kind == "load-balance":
            head += f",url = {hc['url_http']},interval = {hc['interval_s']},max-timeout = {hc['timeout_ms']},algorithm = pcc"
        icon = m.icon_url(g.name)
        if icon:
            head += f",img-url = {icon}"          # 图标只影响显示；地址已做百分号编码，不含逗号和空格
        L.append(head)

    L += ["", "[Rule]"]

    def emit(rules: List[Rule], by_service=True):
        last = None
        for r in rules:
            if by_service and r.service != last:
                L.append(f"# -- {r.service} --")
                last = r.service
            L.append(rule_line(r))

    L.append("# ==== 2 局域网、内网与系统联网检测（固定直连） ====")
    emit(plan.lan_for("loon"))
    # 2026-12-22 使用者定的（docs/06，Claude 组是第一目标）：紧跟在局域网后面、别的规则前面（project.yaml 的 front_rules）
    L.append(f"# ==== 2a-1 程序不用系统的 DNS、自己指定服务器直接连它的 {m.plain_dns_port} 端口：拒绝，免得 Claude 等国外网址交给国内 DNS；"
             "局域网里的（路由器）上面已经放行 ====")
    L.append(f"DEST-PORT,{m.plain_dns_port},REJECT")
    L.append("# ==== 2a-2 Claude 的程序发出的连接都走 Claude 组：只在 Mac 上起作用，iPhone、iPad 忽略这几条；浏览器里的 Claude 按下面的网址分流 ====")
    for kind, value, target in m.process_rules("loon"):
        L.append(f"{kind},{value},{target}")
    L.append("# ==== 2b 要真实地址的名单（[General] 的 real-ip）：这些名字先在本机由国内 DNS 解析、再选出口，所以固定直连 ====")
    emit(plan.real_ip_direct_for("loon"), by_service=False)
    L.append("# ==== 3a 广告误杀例外：按业务目标放行（本地规则优先于订阅的广告集合） ====")
    emit(plan.exceptions_for("loon"), by_service=False)
    L.append("# ==== 3b 自有广告 / 跟踪拦截（位于产品根域下，必须在本地产品规则之前） ====")
    emit(plan.ads_local, by_service=False)
    L.append("# ==== 4-5 产品专属、共享依赖与厂商规则（更具体的规则在前） ====")
    emit(plan.product_for("loon"))
    if strict:
        L.append("# ==== 6 国内外域名分类：国内域名清单在 [Remote Rule] 里（排在广告集合之后）；没被任何域名规则接住的域名落到最后的 FINAL ====")
    else:
        L.append("# ==== 6 国内外域名分类：未引入第三方大集合（其中含宽泛关键词规则），由上面的自有规则与下面的 GEOIP 兜底覆盖 ====")
    L.append("# ==== 7 服务专属 IP（不触发 DNS 解析） ====")
    emit(plan.service_ip_for("loon"))
    if strict:
        L.append("# ==== 8 国内 IP：只对原本就是 IP 的连接生效（no-resolve），不为域名做本机解析 ====")
        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)},no-resolve")
        L.append("# ==== 9 其余目标：包括没被任何域名规则接住的域名（不为判断规则在本机解析） ====")
    else:
        L.append("# ==== 8 国内 IP 兜底 ====")
        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)}")
        L.append("# ==== 9 其余目标 ====")
    L.append("FINAL,国外默认")

    L += ["", "[Remote Rule]",
          "# 3c 广告集合：Loon 中订阅规则优先级低于本地规则（官方文档），因此位于上面产品根域下的广告主机不会被它拦截"]
    for x in m.adblock["remote_lists"]["loon"]:
        L.append(f"{x['url']}, policy=广告拦截, tag={x['tag']}, enabled=true")
    if strict:
        L.append("# 6 国内域名清单（严格版）：订阅规则按书写顺序匹配，排在广告集合之后；本地的产品规则仍然优先于它们")
        for x in m.strict["domestic_lists"]["loon"]:
            url = x["url"] if "url" in x else strict_mod.own_url(m, x["own"])
            L.append(f"{url}, policy={loon_target(DOMESTIC_GROUP)}, tag={x['tag']}, enabled=true")

    L += ["", "[Rewrite]", "", "[Script]", "",
          "[Plugin]",
          "# 未内置第三方插件。可自行添加（例如可莉的去广告插件）；插件规则优先级介于本地规则与订阅规则之间。",
          # 不写空的 hostname：Mac 版 loon-cli 切换到带着空 hostname 的配置时当成“要改 MITM”，拒绝切换（mitm_disabled；2026-12-22 真机）
          "", "[MITM]", "skip-server-cert-verify = false", ""]
    return "\n".join(L)
