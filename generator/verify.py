"""写盘前的结构检查（审核 F09）：生成的配置里，每个组成员、规则目标都要能找到，组之间不能循环引用，
sing-box 的出站标签不能重名。以前这些只在单独运行测试时检查，正常生成不会拦住坏配置。

这里的解析只看结构（名字和引用），不模拟匹配；匹配行为由 tests/ 里独立写的模拟器检查。

严格版（loon-strict.conf、quantumultx-strict.conf，2026-10-06）另查几条它赖以成立的结构：
  Loon：[Rule] 里每一条按 IP 判断的规则都带 no-resolve（漏一条，没命中域名规则的域名就又要在本机解析）；
  Quantumult X：[filter_remote] 的最后一条是域名兜底、交给“国外默认”，而且没有用 inserted-resource；
  两端：广告集合在前、国内域名清单在后，清单交给“国内直连”（Loon 2026-12-12 起交给内置的 DIRECT，第 24 项；第九份送审稿起
  还核对 Loon 的国内清单正好是这次的两份、按顺序、都交给 DIRECT，GEOIP,CN 只有一条、交给 DIRECT，“国内直连”组只有 DIRECT，第 36 轮 D8-03）；
  引用的自有远程规则文件确实在这次生成的产物里；
  自有文件本身：国内清单只有域名和后缀两类规则，兜底文件只有那一条关键词规则。
Stash（stash.yaml、stash-strict.yaml，2026-10-13）另查的几条见 check_stash。
简易版（文件名带 -simple，2026-10-21）另查策略组的结构，见 check_simple；按文件名认格式（check_outputs），
认不出的配置文件算错，不再悄悄跳过（以前按完整文件名认，新文件名会被跳过，handoff/notes/simple_generator 的演示）。
家宽版（文件名带 -jiakuan）另查 check_home_loon 等四个和 check_home_vs_simple（除了策略组，和同一次的简易版一样）。
盖在机场配置上用的（Stash 覆写、FlClash 扩展脚本）和同一次生成的 YAML 对着查：check_stash_on_airport、check_flclash；
圈叉家宽版自动换节点的小脚本：check_qx_switch；
给备用机场的节点名加后缀的解析器和 Loon 插件：check_backup。
"""
from __future__ import annotations

import itertools
import json
import re
from typing import Dict, List, Optional, Set, Tuple

import yaml

from . import backup
from . import nodes
from . import strict as strict_mod
from .home import QX_SWITCH_REL
from .model import DOMESTIC_GROUP

BUILTIN = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
LOON_IP_RULES = {"IP-CIDR", "IP-CIDR6", "GEOIP", "IP-ASN"}


def _sections(text: str) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, [])
        elif cur is not None:
            out[cur].append(line)
    return out


def _cycles(graph: Dict[str, List[str]]) -> List[str]:
    """返回第一条环（组名链），没有环返回空列表。"""
    state: Dict[str, int] = {}

    def visit(n, stack):
        state[n] = 1
        for mem in graph.get(n, []):
            if mem not in graph:
                continue
            if state.get(mem) == 1:
                return stack + [n, mem]
            if state.get(mem) is None:
                found = visit(mem, stack + [n])
                if found:
                    return found
        state[n] = 2
        return []

    for n in graph:
        if state.get(n) is None:
            found = visit(n, [])
            if found:
                return found
    return []


# mihomo 的 UDP（第 28 轮审核第一部分第 1 条；使用者 2026-12-08 选的写法，docs/00、docs/08 第 29 轮）。
# 订阅上不写 override：使用者 2026-12-16 选的“乙”（docs/00）。FlClash v0.9.6 读到 override-expr 时整个订阅一个节点都不放进来，
# 无条件的 override.udp 在官方 mihomo 上遇到 Snell v1 / v2 节点时整份订阅读不进来
_MIHOMO_BUILTIN_OUT = {"DIRECT", "REJECT", "REJECT-DROP"}
MIHOMO_EXCLUDE_TYPES = "direct|dns|reject|rematch"   # 和 generator/emit_mihomo.py 的同名常量一致（这里另写一份，免得两边一起改错）
# 使用者 2026-12-13、12-22（docs/00）定的三个组的成员。这里写死，不从规则源取（规则源改错了也拦得住）；家宽版的在 HOME_FIXED_MEMBERS
CLAUDE_GROUP = "Claude"                                      # 没有直连、香港、国外默认、其他地区
CLAUDE_REGIONS = ["新加坡", "台湾", "日本", "美国", "韩国"]
OPENAI_GROUP = "OpenAI"                                      # 组里不放香港节点：没有香港、国外默认（里面有全部节点），也没有直连
OPENAI_REGIONS = ["日本", "韩国", "台湾", "新加坡", "美国", "其他地区"]
PAYPAL_GROUP = "PayPal"                                      # 固定美国家宽，只有那一个入口（special_entries.paypal_fixed）
# 那个入口的筛选按名字试：该收的、不该收的
PAYPAL_TAKES = ("美国 家宽 01", "US 家寬 02", "🇺🇸 蜂窝 03", "美国 星链 04", "美国 住宅 05")
PAYPAL_LEAVES = ("美国 01", "香港 家宽 01", "日本 家宽 01", "新加坡 蜂窝 01", "美国→香港 家宽 01", "家宽 01", "剩余流量：10 GB 美国家宽")


def _without_nodes(c: dict) -> Set[str]:
    """内置出口，和选项只有 DIRECT、REJECT 的组（国内直连、广告拦截）：都能转发 UDP，交给它们的规则后面不跟 UDP 拒绝规则。"""
    return _MIHOMO_BUILTIN_OUT | {g["name"] for g in c.get("proxy-groups") or [] if g.get("proxies") and set(g["proxies"]) <= _MIHOMO_BUILTIN_OUT
                                  and not {"use", "include-all", "include-all-providers"} & set(g)}


def _check_mihomo_udp(c: dict) -> List[str]:
    """v1.19.31 tunnel/tunnel.go 的 match()：UDP 命中规则、出口选中的节点不能转发 UDP 时跳过这条往下找，最后返回 DIRECT。
    1. 订阅：不能有 override（哪一种都不行，空的也不行）：override-expr 让 FlClash v0.9.6 的订阅为空，
       无条件的 udp 让有 Snell v1 / v2 节点的订阅在官方 mihomo 上读不进来；别的键也不该在这里改节点。
    2. 规则：交给代理组的每一条后面紧跟 AND,((NETWORK,UDP),(同样的条件)),REJECT；拒绝规则不能单独出现、不能条件对不上
       （写成 OR、换了条件、少了 no-resolve 都算对不上）。选项只有 DIRECT、REJECT 的组不是代理组：都能转发 UDP，后面不该跟。
    3. 最后是 MATCH,国外默认 再接 MATCH,REJECT（“国外默认”转发不了时拒绝，不直连）。"""
    problems: List[str] = []
    for name, pv in (c.get("proxy-providers") or {}).items():
        if not isinstance(pv, dict) or "override" in pv:
            problems.append(f"订阅 {name} 不能写 override（使用者 2026-12-16 选的“乙”）：override-expr 让 FlClash v0.9.6 "
                            "整个订阅没有节点，无条件的 udp 在有 Snell v1 / v2 节点时整份订阅读不进来")
        # 待决第 30 项 ②（使用者 2026-12-12）：订阅里 direct、dns、reject、rematch 这几种不是代理节点的条目按类型排除，
        # 不然名字像地区的 direct 条目会进地区组（选到它就是直连），写坏的 rematch 条目会让整个订阅读不进来
        # mihomo 按 | 拆开、逐个不分大小写比，不去空格（v1.19.31 adapter/provider/provider.go 的 NewProxiesParser）：
        # 写成 "direct| dns" 时 dns 排除不掉，所以这里也不去空格
        et = pv.get("exclude-type") if isinstance(pv, dict) else None
        if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):
            problems.append(f"订阅 {name} 应该写 exclude-type: \"{MIHOMO_EXCLUDE_TYPES}\"（不是代理节点的条目不进任何组）")
    rules = [str(r) for r in c.get("rules", [])]
    no_nodes = _without_nodes(c)
    i = 0
    while i < len(rules):
        r = rules[i]
        parts = [x.strip() for x in r.split(",")]
        if parts[0] == "AND":
            problems.append(f"第 {i + 1} 条规则 {r} 前面没有同样条件的规则（UDP 拒绝规则只能紧跟在它管的那条后面）")
            i += 1
            continue
        nr = parts[-1] == "no-resolve"
        core = parts[:-1] if nr else parts
        if parts[0] != "MATCH" and len(core) == 3 and core[2] not in no_nodes:
            want = "AND,((NETWORK,UDP),(" + ",".join(core[:2] + (["no-resolve"] if nr else [])) + ")),REJECT"
            nxt = rules[i + 1] if i + 1 < len(rules) else None
            if nxt != want:
                problems.append(f"第 {i + 1} 条规则 {r} 后面应该紧跟 {want}：这个组选中的节点不能转发 UDP 时，"
                                "UDP 会接着往下找、从别的组出去或者直连")
                i += 1
                continue
            i += 2
            continue
        i += 1
    kinds = [[x.strip() for x in r.split(",")] for r in rules]
    matches = [i for i, r in enumerate(kinds) if r[0] == "MATCH"]
    # 倒数第二条以前只排除了 REJECT、DIRECT：写成 MATCH,PASS、MATCH,COMPATIBLE 或别的组也放过（第 32 轮 R09）。
    # 现在要求按逗号拆开、去掉两边空白以后逐项一样（空白不同、字段相同的照样放过：mihomo 读规则时也去掉空白；
    # 产物要逐字节一样由 build.py --check 管，第 33 轮 F14 指出以前这里写“逐字”不准确）；“国外默认”这个名字和生成器（emit_mihomo）写的是同一个
    if matches != [len(kinds) - 2, len(kinds) - 1] or kinds[-1] != ["MATCH", "REJECT"] or kinds[-2] != ["MATCH", "国外默认"]:
        problems.append("规则最后应该是 MATCH,国外默认 再接 MATCH,REJECT（UDP 兜底：上面的出口都不能转发时拒绝，不直连）")
    return problems


def check_mihomo(text: str) -> List[str]:
    c = yaml.safe_load(text)
    problems = []
    groups = {g["name"]: list(g.get("proxies") or []) for g in c.get("proxy-groups", [])}
    if len(groups) != len(c.get("proxy-groups", [])):
        problems.append("策略组重名")
    providers = set((c.get("proxy-providers") or {}).keys())
    proxies = {p["name"] for p in (c.get("proxies") or [])}
    known = set(groups) | proxies | BUILTIN
    for g in c.get("proxy-groups", []):
        for mem in g.get("proxies") or []:
            if mem not in known:
                problems.append(f"组 {g['name']} 引用了不存在的 {mem}")
        for u in g.get("use") or []:
            if u not in providers:
                problems.append(f"组 {g['name']} 引用了不存在的订阅 {u}")
        if g["name"] in (g.get("proxies") or []):
            problems.append(f"组 {g['name']} 引用了自己")
    for r in c.get("rules", []):
        parts = [x.strip() for x in r.split(",")]
        if parts[0] in ("AND", "OR", "NOT"):
            target = parts[-1]
        else:
            target = parts[1] if parts[0] == "MATCH" else (parts[2] if len(parts) > 2 else None)
        if target is None or target not in known:
            problems.append(f"规则 {r} 的目标不存在")
    loop = _cycles(groups)
    if loop:
        problems.append("组循环引用：" + " → ".join(loop))
    problems += _check_mihomo_udp(c)
    # 2026-12-22：拦 53 端口、按程序分流的几条（逻辑规则 AND 只有 UDP 拒绝规则这一种，_check_mihomo_udp 查，这里跳过）
    problems += _front_problems([p for p in ([x.strip() for x in str(r).split(",")] for r in c.get("rules", [])) if p[0] != "AND"],
                                MIHOMO_FRONT_RULES, MIHOMO_FRONT_TYPES, "rules")
    if c.get("find-process-mode") not in ("strict", "always"):
        problems.append(f"find-process-mode 应写 strict（off 时内核不查是哪个程序，按程序分流的规则都不起作用），实际 {c.get('find-process-mode')!r}")
    tun = c.get("tun") or {}
    if tun.get("strict-route") is not True:
        problems.append("tun.strict-route 应写 true（Windows 上不写时，系统可能把 Claude 的网址同时问别的网卡的 DNS）")
    if "mixed-port" not in c and set(tun) != {"strict-route"}:
        problems.append(f"客户端托管版的 tun 只该写 strict-route（别的由客户端定），实际 {sorted(tun)}")
    # DNS 服务器地址后面的 #名字（简易版的境外 DNS 用它指定经哪个组去问）：名字必须是已有的组或节点，或者 RULES。
    # 不是的话 mihomo 不报错，而是把它当成网卡名（v1.19.31 tunnel/dns_dialer.go 的 DialContext），DNS 就悄悄断了
    for where, server in _mihomo_dns_servers(c.get("dns") or {}):
        frag = server.split("#", 1)[1] if "#" in server else ""
        for part in frag.split("&") if frag else []:
            if "=" not in part and part not in known | {"RULES"}:
                problems.append(f"dns.{where} 的 {server} 指定经 {part} 去问，但没有这个组或节点（mihomo 会把它当成网卡名）")
    # DNS 段里 mihomo 自己会拒绝加载的两种写法（v1.19.31 config/config.go 的 parseDNS）：这里先拦住，不用等到拿官方内核去试。
    # 都和 proxy-server-nameserver（解析节点服务器地址的 DNS）有关：respect-rules 和节点专用的解析策略都要求它不为空
    dns = c.get("dns") or {}
    if not dns.get("proxy-server-nameserver"):
        if dns.get("respect-rules"):
            problems.append("dns.respect-rules 打开时 dns.proxy-server-nameserver 不能为空（mihomo 会拒绝加载）")
        if dns.get("proxy-server-nameserver-policy"):
            problems.append("写了 dns.proxy-server-nameserver-policy 时 dns.proxy-server-nameserver 不能为空（mihomo 会拒绝加载）")
    for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
        for pattern, servers in (dns.get(key) or {}).items():
            if not servers:
                problems.append(f"dns.{key} 的 {pattern} 没有写 DNS 服务器")
    return problems


def _mihomo_dns_servers(dns: dict) -> List[Tuple[str, str]]:
    """mihomo 的 dns 段里写的全部服务器地址：[(在哪一项, 地址)]。"""
    out: List[Tuple[str, str]] = []
    for key in ("default-nameserver", "nameserver", "fallback", "proxy-server-nameserver", "direct-nameserver"):
        for x in dns.get(key) or []:
            out.append((key, str(x)))
    for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
        for pattern, servers in (dns.get(key) or {}).items():
            for x in ([servers] if isinstance(servers, str) else servers or []):
                out.append((f"{key}.{pattern}", str(x)))
    return out


STASH_IP_RULES = {"IP-CIDR", "IP-CIDR6", "GEOIP", "IP-ASN"}


def check_stash(text: str, strict: bool = False, simple: bool = False) -> List[str]:
    """Stash（2026-10-13）：引用都找得到、组不循环；另查两条这份配置赖以成立的结构——
      每个按节点筛选的组（include-all + filter），筛选正则正好选中一个占位节点（名字以“·无可用节点”结尾的那几个）：
        Stash 的文档说没有代理的组会被当作直连，占位节点保证组永远不空（这里用 Python 的正则判断；Stash 的引擎未知）；
        筛选也不能选中内置策略的名字（DIRECT、REJECT、REJECT-DROP，大小写的几种写法都试）：文档说远程代理集为空时以 DIRECT 替代
        （2026-10-14，GPT 审核 r16 的 R16-F01：以前“其他地区”的筛选会收它，这里没有查）；
      拦 53 端口的规则正好一条、紧跟在局域网规则后面（2026-12-22，_front_problems，和 Loon 同一个检查）；
      严格版：每一条按 IP 判断的规则都带 no-resolve，国内域名清单（RULE-SET → 国内直连）排在广告集合、GEOSITE,geolocation-!cn 之后，
        最后一条是 MATCH,国外默认；
      完整版（simple=False，2026-10-31）：选择组都写负数的 interval（不定时测延迟，使用者定的），自动测速、故障转移、负载均衡组
        写正数（同一地区里自动换节点靠它们的测速，不能关）。简易版组上的 interval 由 check_simple 按规则源核对。"""
    from .emit_stash import BUILTIN_POLICIES, PLACEHOLDER_PORT, PLACEHOLDER_SERVER, PLACEHOLDER_SUFFIX
    c = yaml.safe_load(text)
    problems = []
    groups = {g["name"]: list(g.get("proxies") or []) for g in c.get("proxy-groups", [])}
    if len(groups) != len(c.get("proxy-groups", [])):
        problems.append("策略组重名")
    proxies = [p for p in (c.get("proxies") or [])]
    names = [p["name"] for p in proxies]
    if len(names) != len(set(names)):
        problems.append("代理（占位节点）重名")
    holders = [p for p in proxies if str(p.get("name", "")).endswith(PLACEHOLDER_SUFFIX)]
    for p in holders:
        if (p.get("server"), p.get("port"), p.get("type")) != (PLACEHOLDER_SERVER, PLACEHOLDER_PORT, "http"):
            problems.append(f"占位节点 {p['name']} 应该是连 {PLACEHOLDER_SERVER}:{PLACEHOLDER_PORT} 的 http 代理（连不上）")
    if len(holders) != len(proxies):
        problems.append("proxies 里只应该有占位节点（真节点从订阅来）")
    # 测速地址和超时（家宽版审核第 2 轮 B06，2026-12-14）：Stash 的组上不写测速地址，按文档用订阅、节点上的 benchmark-url、
    # benchmark-timeout（秒）；以前这里只核对占位节点的地址、端口、类型，把它们改掉写盘前检查是 0 错。期望值写死（HOME_TEST），不从模型取
    want_bm = (HOME_TEST["url_http"], HOME_TEST["timeout_ms"] // 1000)
    for kind, items in (("占位节点", [(p.get("name"), p) for p in proxies]),
                        ("订阅", list((c.get("proxy-providers") or {}).items()))):
        for name, p in items:
            have = (p.get("benchmark-url"), p.get("benchmark-timeout"))
            if have != want_bm:
                problems.append(f"{kind} {name} 的 benchmark-url、benchmark-timeout 应为 {want_bm}（组上不写，测速按它），实际 {have}")
    # 待决第 27 项 ②（使用者 2026-12-12）：给 App 的 DNS 回答不带 IPv6 地址，和另外几端一样。没写时 Stash 按网络自己决定；
    # 写成顶层 ipv6: false 会连 Stash 自己连节点也只用 IPv4（只有 IPv6 入口的节点连不上），不是这次定的
    # follow-rule 打开以后 Stash 自己的 DNS 查询也按规则走（文档“内置 DNS 服务”），去 53 端口的（查节点域名那一组）会被拦掉、节点连不上
    if (c.get("dns") or {}).get("follow-rule") is not False:
        problems.append("dns.follow-rule 应写明 false：打开以后 Stash 自己问 DNS 也按规则走，会被拦 53 端口的规则拒绝")
    if (c.get("dns") or {}).get("ipv6") is not False:
        problems.append("dns 段应该写 ipv6: false（不给 App 返回 IPv6 地址；没写时 Stash 按网络自己决定）")
    if "ipv6" in c:
        problems.append("不写顶层 ipv6（写成 false 时 Stash 自己连节点也只用 IPv4，只有 IPv6 入口的节点会连不上）")
    providers = set((c.get("proxy-providers") or {}).keys())
    rule_providers = c.get("rule-providers") or {}
    known = set(groups) | set(names) | BUILTIN
    for g in c.get("proxy-groups", []):
        for mem in g.get("proxies") or []:
            if mem not in known:
                problems.append(f"组 {g['name']} 引用了不存在的 {mem}")
        for u in g.get("use") or []:
            if u not in providers:
                problems.append(f"组 {g['name']} 引用了不存在的订阅 {u}")
        if g.get("use"):
            # 用 use 引用订阅的组（简易版的“国外默认”）要引用全部订阅，每个只写一次：漏掉一个，那个订阅的节点就进不了这个组
            # （2026-12-08，对比另一个 AI 的重写版时加的生成前检查；现在的生成器是把全部订阅原样写进去，这一条防以后改坏）
            use = list(g["use"])
            missing = sorted(providers - set(use))
            if missing:
                problems.append(f"组 {g['name']} 没有引用订阅 {missing}：这些订阅里的节点进不了这个组")
            if len(use) != len(set(use)):
                problems.append(f"组 {g['name']} 的 use 里有重复的订阅")
        if g["name"] in (g.get("proxies") or []):
            problems.append(f"组 {g['name']} 引用了自己")
        if "filter" in g:
            if g.get("proxies"):
                # 写明了成员、又要接节点的组（简易版的“国外默认”）：用 use 引用订阅，不能开 include-all——Stash 早期版本开了它
                # 会丢掉写明的成员（现行文档“策略组”的成员组装一节；GPT 在 5.0.0 上看到七个地区都不见了，2026-12-06 处理）
                if g.get("include-all"):
                    problems.append(f"组 {g['name']} 写明了成员又开了 include-all：Stash 早期版本（GPT 实测 5.0.0）会丢掉写明的成员，要改用 use 引用订阅")
                if not g.get("use"):
                    problems.append(f"组 {g['name']} 写明了成员、有 filter，却没有用 use 引用订阅（节点进不来）")
            elif not g.get("include-all"):
                problems.append(f"组 {g['name']} 有 filter 却没有 include-all（本项目只按文档的 include-all + filter 写法核对过）")
            try:
                rx = re.compile(g["filter"])
            except re.error as e:
                problems.append(f"组 {g['name']} 的筛选正则 Python 也读不懂：{e}")
                continue
            hit = [p["name"] for p in holders if rx.search(p["name"])]
            if g.get("proxies"):
                # 写明了成员的组（简易版的“国外默认”：七个地区再接全部节点）不会是空组，筛选不该再选连不上的占位节点
                if hit:
                    problems.append(f"组 {g['name']} 有写明的成员，筛选却选中了占位节点 {hit}（会让人点到连不上的节点）")
            elif len(hit) != 1:
                problems.append(f"组 {g['name']} 的筛选应该正好选中一个占位节点，实际 {hit}：选不中就可能变成空组（Stash 当作直连）")
            builtin = [x for name in BUILTIN_POLICIES for x in (name, name.lower(), name.title()) if rx.search(x)]
            if builtin:
                problems.append(f"组 {g['name']} 的筛选会选中内置策略 {builtin}：订阅为空时 Stash 用 DIRECT 替代，会被它收进组里")
        elif not g.get("proxies"):
            problems.append(f"组 {g['name']} 没有成员（Stash 当作直连）")
        if not simple:
            iv = g.get("interval")
            ok_int = isinstance(iv, int) and not isinstance(iv, bool)
            if g.get("type") == "select" and not (ok_int and iv < 0):
                problems.append(f"选择组 {g['name']} 应该写负数的 interval（不定时测延迟；不写时 Stash 默认每 600 秒测一次），实际 {iv!r}")
            if g.get("type") in ("url-test", "fallback", "load-balance") and not (ok_int and iv > 0):
                problems.append(f"组 {g['name']}（{g['type']}）的 interval 应该是正数：关掉定时测速，它就不会在同一地区里换节点，实际 {iv!r}")
    rules = c.get("rules", [])
    problems += _front_problems([[x.strip() for x in r.split(",")] for r in rules], STASH_FRONT_RULES, STASH_FRONT_TYPES, "rules")
    for r in rules:
        parts = [x.strip() for x in r.split(",")]
        target = parts[1] if parts[0] == "MATCH" else (parts[2] if len(parts) > 2 else None)
        if target is None or target not in known:
            problems.append(f"规则 {r} 的目标不存在")
        if parts[0] == "RULE-SET" and parts[1] not in rule_providers:
            problems.append(f"规则 {r} 引用的规则集合不存在")
    for name, rp in rule_providers.items():
        if not any(r.split(",")[:2] == ["RULE-SET", name] for r in rules):
            problems.append(f"规则集合 {name} 没有被任何规则引用")
    loop = _cycles(groups)
    if loop:
        problems.append("组循环引用：" + " → ".join(loop))
    dns = c.get("dns") or {}
    if not dns.get("nameserver"):
        problems.append("dns.nameserver 不能为空")
    for pattern, servers in (dns.get("nameserver-policy") or {}).items():
        if not servers:
            problems.append(f"dns.nameserver-policy 的 {pattern} 没有写 DNS 服务器")
    if strict:
        for r in rules:
            parts = [x.strip() for x in r.split(",")]
            if parts[0].upper() in STASH_IP_RULES and "no-resolve" not in parts[3:]:
                problems.append(f"严格版里按 IP 判断的规则 {r} 没有 no-resolve：没命中域名规则的域名又要在本机解析")
        kinds = [[x.strip() for x in r.split(",")] for r in rules]
        cn = [i for i, k in enumerate(kinds) if k[0] == "RULE-SET" and k[2] == "国内直连"]
        ads = [i for i, k in enumerate(kinds) if k[0] in ("GEOSITE", "RULE-SET") and k[2] == "广告拦截"]
        foreign = [i for i, k in enumerate(kinds) if k[:2] == ["GEOSITE", "geolocation-!cn"]]
        if not cn:
            problems.append("严格版里没有交给“国内直连”的国内域名清单（RULE-SET）")
        elif (ads and min(cn) < max(ads)) or (foreign and min(cn) < max(foreign)):
            problems.append("严格版的国内域名清单应该排在广告集合和 GEOSITE,geolocation-!cn 之后")
        if not kinds or kinds[-1] != ["MATCH", "国外默认"]:
            problems.append("严格版最后一条应该是 MATCH,国外默认")
    return problems


def node_problems(o: dict) -> List[str]:
    """一个出站（节点）的检查：写盘前检查对每个出站都跑；转换器每转一个节点也跑一遍（generator/nodes.py 的 convert），
    有问题只跳过这一个节点，不拖累整批（第 28 轮审核第一部分第 4 条：以前空的 Host 列表转换器收下、这里不收，整次生成失败）。"""
    problems: List[str] = []
    t, tls = o.get("type"), o.get("tls")
    if t in ("trojan", "hysteria2", "tuic", "anytls") and not (isinstance(tls, dict) and tls.get("enabled") is True):
        problems.append(f"节点 {o.get('tag')}（{t}）没有开 TLS：这个协议只能走 TLS，mihomo 用同一份订阅时也总是用 TLS")
    if t in ("vmess", "vless") and o.get("packet_encoding", "") not in ("", "packetaddr", "xudp"):
        problems.append(f"节点 {o.get('tag')} 的 packet_encoding 是 {nodes._val(o.get('packet_encoding'), 'packet-encoding')}，sing-box 只认 packetaddr、xudp")
    if isinstance(tls, dict) and "insecure" in tls and tls["insecure"] is not True:
        problems.append(f"节点 {o.get('tag')} 的 tls.insecure 是 {nodes._val(tls['insecure'], 'insecure')}：只在订阅要求跳过证书校验时写，写了就是 true")
    # 同一类（F03）：sing-box 只认一部分取值的字段，取值表和转换器共用（generator/nodes.py，来自官方程序的逐个核对）
    utls = tls.get("utls") if isinstance(tls, dict) else None
    mux = o.get("multiplex")
    for field, value, allowed in (
            ("method", o.get("method") if t == "shadowsocks" else None, nodes.SS_METHODS),
            ("security", o.get("security") if t == "vmess" else None, nodes.VMESS_SECURITY),
            ("flow", o.get("flow") or None if t == "vless" else None, nodes.VLESS_FLOWS),
            ("congestion_control", o.get("congestion_control") if t == "tuic" else None, nodes.TUIC_CONGESTION),
            ("tls.utls.fingerprint", utls.get("fingerprint") if isinstance(utls, dict) and utls.get("enabled") else None,
             nodes.UTLS_FINGERPRINTS),
            ("multiplex.protocol", mux.get("protocol") if isinstance(mux, dict) and mux.get("enabled") else None,
             nodes.MUX_PROTOCOLS)):
        if value is not None and value not in allowed:
            problems.append(f"节点 {o.get('tag')} 的 {field} 是 {nodes._val(value, field)}：sing-box 1.14.1、1.12.0 不认，建出站时报错")
    if isinstance(tls, dict) and isinstance(tls.get("reality"), dict) and tls["reality"].get("enabled") and \
            not (isinstance(utls, dict) and utls.get("enabled")):
        problems.append(f"节点 {o.get('tag')} 用了 Reality 却没有 uTLS：sing-box 建出站时报错")
    if "multiplex" in o and t not in nodes.MULTIPLEX_TYPES and t not in ("selector", "urltest", "direct", "block"):
        problems.append(f"节点 {o.get('tag')}（{t}）写了 multiplex：sing-box 的这种出站没有这个字段，读配置时就报错")
    if t == "hysteria2" and any(not re.fullmatch(r"\d+:\d+", str(x)) for x in o.get("server_ports") or []):
        problems.append(f"节点 {o.get('tag')} 的 server_ports 每一项都要写成 a:b（现在是{nodes._desc(o.get('server_ports'))}）")
    reality = tls.get("reality") if isinstance(tls, dict) else None
    if isinstance(reality, dict) and reality.get("enabled") and (
            not isinstance(reality.get("public_key"), str) or not re.fullmatch(r"(?:[0-9a-fA-F]{2}){0,8}", str(reality.get("short_id", "")))):
        problems.append(f"节点 {o.get('tag')} 的 Reality 公钥或 short_id 写法不对：sing-box 建出站时报错")
    # GPT 审核 r22 送审稿：SS2022 的密钥（R22-F07，和转换器同一个判据）、QUIC 出站上的 uTLS（R22-F10）、VMess 的 auto 加 TLS（R22-F09）
    if t == "shadowsocks":
        why = nodes.ss2022_key_problem(o.get("method"), o.get("password"))
        if why:
            problems.append(f"节点 {o.get('tag')} 的 SS2022 密钥不合格（{why}）：sing-box 建出站时报错，整份配置启动不了")
    if t in ("tuic", "hysteria2") and isinstance(utls, dict) and utls.get("enabled"):
        problems.append(f"节点 {o.get('tag')}（{t}）开了 uTLS：这两种走 QUIC，sing-box 用 uTLS 拨号会报错")
    if t == "vmess" and o.get("security", "auto") == "auto" and isinstance(tls, dict) and tls.get("enabled"):
        problems.append(f"节点 {o.get('tag')} 是 VMess 的 auto 加 TLS：sing-box 会把内层加密改成 zero，转换器应该写明加密方式")
    # GPT 审核 r22 第二份送审稿（A01–A03、F-I1、F-I2）：类型和范围。sing-box 读配置时就报错的（UoT 版本、early data 越界、
    # 列表字段不是文字列表），整份配置启动不了；节点出站里出现小数、null 说明转换器漏了类型检查
    # 第 33 轮 F12：Python 的 True 等于 1（bool 是 int 的子类），True in (1, 2) 成立：版本写成 true 以前放过，JSON 里是 true、不是数字
    uot = o.get("udp_over_tcp")
    if isinstance(uot, dict) and uot.get("enabled") and (isinstance(uot.get("version", 2), bool) or uot.get("version", 2) not in (1, 2)):
        problems.append(f"节点 {o.get('tag')} 的 udp_over_tcp.version 是 {nodes._val(uot.get('version'), 'version')}：sing-box 只认 1、2")
    tr = o.get("transport") if isinstance(o.get("transport"), dict) else {}
    for field, value in (("tls.alpn", tls.get("alpn") if isinstance(tls, dict) else None),
                         ("transport.host", tr.get("host") if tr.get("type") == "http" else None)):
        if value is not None and not (isinstance(value, list) and value and all(isinstance(x, str) and x for x in value)):
            problems.append(f"节点 {o.get('tag')} 的 {field} 应该是非空的文字列表（现在是{nodes._desc(value)}）")
    # sing-box 里是 Go 的 int 的字段：以前这里只查到 64 位，2^63 照样放过（第 32 轮 R07，官方 sing-box 两个版本实测读配置报错）
    for field, value in (("alter_id", o.get("alter_id")), ("min_idle_session", o.get("min_idle_session")),
                         ("up_mbps", o.get("up_mbps")), ("down_mbps", o.get("down_mbps")),
                         *((f"multiplex.{k}", mux.get(k)) for k in ("max_connections", "min_streams", "max_streams")
                           if isinstance(mux, dict))):
        why = nodes.singbox_int_problem(value) if value is not None else None
        if why:
            problems.append(f"节点 {o.get('tag')} 的 {field} {why}")
    if "max_early_data" in tr and not (isinstance(tr["max_early_data"], int) and not isinstance(tr["max_early_data"], bool)
                                       and 0 <= tr["max_early_data"] <= nodes.UINT32_MAX):
        problems.append(f"节点 {o.get('tag')} 的 transport.max_early_data 是 {nodes._val(tr['max_early_data'], 'max-early-data')}：sing-box 只认 0–{nodes.UINT32_MAX}")
    # 第 28 轮审核第一部分第 4 条：TUIC 的 uuid 认不出来、时长超出 Go 的范围，sing-box 读配置时就报错，整份配置启动不了
    if t == "tuic":
        why = nodes.uuid_problem(o.get("uuid"))
        if why:
            # 不写出 uuid 本身：TUIC 的 uuid 是登录凭据（第 28 轮自查，同第一部分第 3 条“报错不回显凭据”）
            problems.append(f"节点 {o.get('tag')} 的 uuid 不是合格的 UUID（{why}）：sing-box 读不出来，整份配置启动不了")
    for field in ("hop_interval", "heartbeat", "idle_session_check_interval", "idle_session_timeout"):
        if field in o:
            m = re.fullmatch(r"(-?\d+)(ms|s)", o[field]) if isinstance(o[field], str) else None
            if not m or abs(int(m.group(1))) * nodes._DURATION_NS[m.group(2)] > nodes.INT64_MAX_NS:
                problems.append(f"节点 {o.get('tag')} 的 {field} 是 {nodes._val(o[field], field)}：应该是转换器写的整数秒 / 毫秒，且不超出 Go 时长的范围（约 292 年）")
    # 第 33 轮 F12：端口以前只有转换器查，这里不查：单独传进来的 65536、0、true 都放过。sing-box 的 server_port 是 uint16
    # （option/outbound.go 的 ServerOptions；1.12.0 同一个文件），0 读得进去但连不上任何服务器，按业务上不合格算
    if t not in ("selector", "urltest", "direct", "block") and "server_port" in o:
        port = o["server_port"]
        if isinstance(port, bool) or not isinstance(port, int):
            problems.append(f"节点 {o.get('tag')} 的 server_port 不是整数（{type(port).__name__}）：JSON 里不是数字，sing-box 读配置时报错")
        elif not 0 <= port <= 65535:
            problems.append(f"节点 {o.get('tag')} 的 server_port 是 {port}，超出 0–65535：sing-box 读配置时报错，整份配置启动不了")
        elif port == 0:
            problems.append(f"节点 {o.get('tag')} 的 server_port 是 0：sing-box 读得进去，但连不上任何服务器")
    if t not in ("selector", "urltest", "direct", "block"):
        try:
            nodes._plain_json(o, f"节点 {o.get('tag')}")
        except nodes.Unsupported as e:
            problems.append(f"{e}（节点出站里不该有小数、null）")
    return problems


def check_singbox(text: str) -> List[str]:
    c = json.loads(text)
    problems = []
    tags = [o["tag"] for o in c.get("outbounds", [])] + [e["tag"] for e in c.get("endpoints", [])]
    dup = sorted({t for t in tags if tags.count(t) > 1})
    if dup:
        problems.append(f"出站标签重名：{dup}")
    known = set(tags)
    graph = {}
    for o in c.get("outbounds", []):
        if o.get("type") in ("selector", "urltest"):
            graph[o["tag"]] = list(o.get("outbounds") or [])
            for mem in o.get("outbounds") or []:
                if mem not in known:
                    problems.append(f"组 {o['tag']} 引用了不存在的 {mem}")
            if o["tag"] in (o.get("outbounds") or []):
                problems.append(f"组 {o['tag']} 引用了自己")
            if "default" in o and o["default"] not in (o.get("outbounds") or []):
                problems.append(f"组 {o['tag']} 的默认值 {o['default']} 不在成员里")
    for o in c.get("outbounds", []):
        if o.get("type") == "urltest":
            # sing-box 要求检查间隔不超过 idle_timeout（v1.14.1 protocol/group/urltest.go 的 NewURLTestGroup）：
            # 超过时 sing-box check 照样通过，内核启动才失败（handoff/notes/simple_singbox/typecheck）
            iv, idle = _duration_s(o.get("interval") or "3m"), _duration_s(o.get("idle_timeout") or "30m")
            if iv is None or idle is None:
                problems.append(f"组 {o['tag']} 的 interval / idle_timeout 写法不认识：{o.get('interval')!r} / {o.get('idle_timeout')!r}")
            elif iv > idle:
                problems.append(f"组 {o['tag']} 的检查间隔 {o.get('interval')} 超过了 idle_timeout {o.get('idle_timeout')}（内核会启动失败）")
    # 节点出站（全项目复核 F01–F03）：只能走 TLS 的协议必须开着 TLS（mihomo 对它们总是用 TLS）；packet_encoding 只能是
    # sing-box 认的值（1.14.1、1.12.0 的 protocol/vmess、vless 的 outbound.go，别的值建立出站时报错，sing-box check 不一定先报）；
    # tls.insecure 只在订阅要求跳过证书校验时写，写了就必须是 true
    for o in c.get("outbounds", []):
        problems += node_problems(o)
    for hc in c.get("http_clients", []):
        if hc.get("detour") and hc["detour"] not in known:
            problems.append(f"http_clients 的 {hc.get('tag')} 指向不存在的出站 {hc['detour']}")
    route = c.get("route", {})
    for r in route.get("rules", []):
        if "outbound" in r and r["outbound"] not in known:
            problems.append(f"路由规则指向不存在的出站 {r['outbound']}")
    if route.get("final") and route["final"] not in known:
        problems.append(f"route.final 指向不存在的出站 {route['final']}")
    for rs in route.get("rule_set", []):
        if rs.get("download_detour") and rs["download_detour"] not in known:
            problems.append(f"规则集 {rs.get('tag')} 的下载出站不存在")
    for s in c.get("dns", {}).get("servers", []):
        if s.get("detour") and s["detour"] not in known:
            problems.append(f"DNS 服务器 {s.get('tag')} 的出站不存在")
    # 规则集与 DNS 服务器的引用（sing-box check 不一定在检查阶段报出来，这里先拦住）
    set_tags = [rs.get("tag") for rs in route.get("rule_set", [])]
    dup = sorted({t for t in set_tags if set_tags.count(t) > 1})
    if dup:
        problems.append(f"规则集标签重名：{dup}")
    dns = c.get("dns", {})
    servers = {s.get("tag") for s in dns.get("servers", [])}
    for where, rules in (("路由规则", route.get("rules", [])), ("DNS 规则", dns.get("rules", []))):
        for r in rules:
            for tag in ([r["rule_set"]] if isinstance(r.get("rule_set"), str) else r.get("rule_set") or []):
                if tag not in set_tags:
                    problems.append(f"{where}引用了不存在的规则集 {tag}")
    for r in dns.get("rules", []):
        if "server" in r and r["server"] not in servers:
            problems.append(f"DNS 规则指向不存在的服务器 {r['server']}")
    if dns.get("final") and dns["final"] not in servers:
        problems.append(f"dns.final 指向不存在的服务器 {dns['final']}")
    # 拨号解析用到的 DNS 服务器：路由规则的 resolve 动作、出站自己的 domain_resolver、route.default_domain_resolver
    for r in route.get("rules", []):
        if r.get("action") == "resolve" and r.get("server") and r["server"] not in servers:
            problems.append(f"路由规则的 resolve 动作指向不存在的 DNS 服务器 {r['server']}")
    for o in c.get("outbounds", []):
        dr = o.get("domain_resolver")
        tag = dr.get("server") if isinstance(dr, dict) else dr
        if tag and tag not in servers:
            problems.append(f"出站 {o.get('tag')} 的 domain_resolver 指向不存在的 DNS 服务器 {tag}")
    ddr = route.get("default_domain_resolver")
    tag = ddr.get("server") if isinstance(ddr, dict) else ddr
    if tag and tag not in servers:
        problems.append(f"route.default_domain_resolver 指向不存在的 DNS 服务器 {tag}")
    loop = _cycles(graph)
    if loop:
        problems.append("组循环引用：" + " → ".join(loop))
    return problems


_DURATION = re.compile(r"(\d+(?:\.\d+)?)(h|ms|m|s)")


def _duration_s(text: str) -> Optional[float]:
    """Go 的时长写法（300s、30m、1h30m）换成秒；不认识的返回 None。"""
    t = str(text).strip()
    parts = _DURATION.findall(t)
    if not t or "".join(n + u for n, u in parts) != t:
        return None
    return sum(float(n) * {"h": 3600, "m": 60, "s": 1, "ms": 0.001}[u] for n, u in parts)


def own_files(model, files: Dict[str, str]) -> dict:
    """这次生成的自有远程规则文件：{"base": 发布前缀, "files": {地址: (相对路径, 内容)}}。
    私密产物里的严格版引用的也是这几个公开文件，所以检查私密产物时传同一份。"""
    base = model.strict["publish_base"]
    # 严格版的国内域名清单该有哪几条、按什么顺序（第 36 轮 D8-03：以前只查“有一条交给国内的清单”，上游那条改去向、被删掉都放过）
    domestic = {fam: [x["url"] if "url" in x else base + x["own"] for x in lists]
                for fam, lists in model.strict["domestic_lists"].items()}
    return {"base": base, "files": {base + rel: (rel, files[rel]) for rel in strict_mod.OWN_FILES if rel in files},
            "domestic": domestic}


def _remote_entries(lines: List[str], policy_key: str) -> List[dict]:
    out = []
    for line in lines:
        parts = [x.strip() for x in line.split(",")]
        kv = dict(x.split("=", 1) for x in parts[1:] if "=" in x)
        out.append({"url": parts[0], "policy": (kv.get(policy_key) or "").strip(), "enabled": kv.get("enabled", "true").strip(),
                    "raw": line, "flags": {k.strip() for k in kv}})
    return out


def _check_own_refs(entries: List[dict], own: Optional[dict]) -> List[str]:
    if not own:
        return []
    return [f"远程规则 {e['url']} 在自有文件的发布位置下，但这次生成的产物里没有这个文件"
            for e in entries if e["url"].startswith(own["base"]) and e["url"] not in own["files"]]


def _check_domestic_after_ads(entries: List[dict], what: str, domestic: str = "国内直连") -> List[str]:
    """domestic：国内域名清单交给的策略。Quantumult X 是“国内直连”组；Loon 2026-12-12 起直接写 DIRECT（docs/06 第 24 项 ②）。"""
    problems = []
    ads = [i for i, e in enumerate(entries) if e["policy"] == "广告拦截"]
    cn = [i for i, e in enumerate(entries) if e["policy"] == domestic]
    if not cn:
        problems.append(f"严格版的{what}里没有交给“{domestic}”的国内域名清单（国内网站会全部走代理）")
    elif ads and min(cn) < max(ads):
        problems.append(f"严格版的{what}里国内域名清单排在了广告集合前面（清单里的域名下的广告主机拦不到了）")
    for e in entries:
        if e["enabled"] != "true":
            problems.append(f"严格版的远程规则 {e['url']} 没有启用")
    return problems


# Loon [General] 里取值有限的参数和已弃用的参数（官方“通用配置”页，2026-11-18 读取；第二份全项目复核 C1、C7）
LOON_ENUMS = {"ip-mode": {"v4-only", "dual", "prefer-v4", "prefer-v6", "v6-only"},
              "ipv6-vif": {"off", "auto", "always"},
              "dns-reject-mode": {"LOOPBACKIP", "NOANSWER", "NXDOMAIN"},
              "domain-reject-mode": {"DNS", "Request"},
              "udp-fallback-mode": {"DIRECT", "REJECT"},
              "interface-mode": {"auto", "cellular", "performance"}}
LOON_DEPRECATED = {"ipv6", "switch-node-after-failure-times", "force-http-engine-hosts", "skip-first-packet"}


LOON_SUB_PLACEHOLDER_HOST = "REPLACE-ME.invalid"


def _loon_subscription_problems(lines: List[str]) -> List[str]:
    """[Remote Proxy] 每一行（2026-12-21，第三轮真机 L-DNS-01、J17；五份 Loon 都查）：
    不写 server-dns（官方“订阅”页：主配置给订阅写的 server-dns 排在订阅自带的 [DNS] 前面、查不到不往下退，使用者的机场订阅
    自带 DNS，写了以后节点全连不上）；enabled 正好写一次，占位订阅是 false、填了真订阅的是 true；订阅名不重名（第三轮真机
    D06：同名的两条订阅一开一停时 Loon 选错节点）。报错只写第几行，不写链接（私有版里是真的订阅链接）。"""
    problems: List[str] = []
    names: List[str] = []
    for i, line in enumerate(lines, 1):
        where = f"Loon [Remote Proxy] 第 {i} 行"
        if "=" not in line:
            problems.append(f"{where} 不是“名字 = 链接, 参数”的写法")
            continue
        name, rest = (x.strip() for x in line.split("=", 1))
        names.append(name)
        url, *fields = [x.strip() for x in rest.split(",")]
        keys = [x.split("=", 1)[0].strip() for x in fields if "=" in x]
        values = {x.split("=", 1)[0].strip(): x.split("=", 1)[1].strip() for x in fields if "=" in x}
        if "server-dns" in keys:
            problems.append(f"{where} 写了 server-dns：会盖掉机场订阅自带的 DNS，查不到也不往下退（docs/08 第三轮真机 L-DNS-01）")
        if keys.count("enabled") != 1:
            problems.append(f"{where} 的 enabled 写了 {keys.count('enabled')} 次（应正好一次）")
        else:
            want = "false" if LOON_SUB_PLACEHOLDER_HOST in url else "true"
            if values["enabled"] != want:
                problems.append(f"{where} 的 enabled 应是 {want}（占位订阅停用、真订阅启用），实际 {values['enabled']!r}")
    dup = sorted({n for n in names if names.count(n) > 1})
    if dup:
        problems.append(f"Loon 订阅重名：{dup}")
    return problems


# 局域网规则后面、别的规则前面的几条（2026-12-22 使用者定的，docs/06）。单独写一份、不从模型取（理由同 HOME_FIXED_MEMBERS）：
# 改这里要和 source/project.yaml 的 front_rules、tests/test_claude_first.py 一起改
LOON_FRONT_RULES = ["DEST-PORT,53,REJECT", "PROCESS-NAME,claude*,Claude", "PROCESS-NAME,/*/Claude.app/*,Claude",
                    "PROCESS-NAME,/*/.local/share/claude/versions/*,Claude"]
LOON_FRONT_TYPES = {"DEST-PORT", "SRC-PORT", "PROCESS-NAME"}
# Stash：按程序的两条只在 Mac 上起作用，iPhone、iPad 忽略（官方“规则类型”页）
STASH_FRONT_RULES = ["DST-PORT,53,REJECT", "PROCESS-NAME,claude*,Claude", "PROCESS-NAME,/Applications/Claude.app/,Claude"]
STASH_FRONT_TYPES = {"DST-PORT", "SRC-PORT", "PROCESS-NAME", "PROCESS-PATH"}
# mihomo（FlClash）：每条交给 Claude 组的后面还跟着自己的 UDP 拒绝规则，那几条由 _check_mihomo_udp 查，这里比的时候先去掉
MIHOMO_FRONT_RULES = ["DST-PORT,53,REJECT", "PROCESS-NAME-REGEX,^claude,Claude", "PROCESS-NAME,com.anthropic.claude,Claude",
                      r"PROCESS-PATH-REGEX,/\.local/share/claude/versions/,Claude", r"PROCESS-PATH-REGEX,/Claude\.app/,Claude",
                      r"PROCESS-PATH-REGEX,\\WindowsApps\\Claude_,Claude", r"PROCESS-PATH-REGEX,\\Packages\\Claude_,Claude"]
MIHOMO_FRONT_TYPES = {"DST-PORT", "SRC-PORT", "IN-PORT"} | {f"PROCESS-{x}{y}" for x in ("NAME", "PATH") for y in ("", "-REGEX", "-WILDCARD")}
# 必须排在 53 端口那条前面的局域网段（漏了的话，路由器上的 DNS 也被拦掉）
LAN_BEFORE_PORT = ("10.0.0.0/8", "127.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")


def _front_problems(rules: List[List[str]], want: List[str], types: Set[str], where: str) -> List[str]:
    """rules：拆开的规则（按书写顺序）。拦 53 端口、按程序分流的几条要正好是 want、挨在一起、这个顺序；前面只有固定直连、
    而且局域网的几段都在；这几种类型的规则别处不能再有。"""
    got = [i for i, r in enumerate(rules) if r[0].upper() in types]
    if [",".join(rules[i]) for i in got] != want:
        return [f"{where}：拦 53 端口、按程序分流的规则应正好是 {want}，实际 {[','.join(rules[i]) for i in got]}"]
    problems = []
    if got != list(range(got[0], got[0] + len(want))):
        problems.append(f"{where}：拦 53 端口、按程序分流的规则没有挨在一起")
    before = rules[:got[0]]
    bad = [",".join(r) for r in before if len(r) < 3 or r[2] != "DIRECT"]
    if bad:
        problems.append(f"{where}：拦 53 端口的规则前面只该有固定直连的局域网规则，实际还有 {bad[:3]}")
    miss = [c for c in LAN_BEFORE_PORT if not any(len(r) > 1 and r[1] == c for r in before)]
    if miss:
        problems.append(f"{where}：局域网 {miss} 要排在拦 53 端口的规则前面（不然路由器上的 DNS 也被拦）")
    return problems


def check_loon(text: str, strict: bool = False, own: Optional[dict] = None, home: bool = False, simple: bool = False) -> List[str]:
    s = _sections(text)
    problems = _front_problems([[x.strip() for x in line.split(",")] for line in s.get("Rule", [])],
                               LOON_FRONT_RULES, LOON_FRONT_TYPES, "[Rule]")
    general = [tuple(x.strip() for x in line.split("=", 1)) for line in s.get("General", []) if "=" in line]
    if [v for k, v in general if k == "ipv6-vif"] not in (["auto"], ["always"]):
        problems.append("[General] 要正好写一行 ipv6-vif = auto（或 always）：不写、写 off 时，直接连 IPv6 地址的可能不进 Loon、直连出去")
    for key, value in general:
        if key in LOON_DEPRECATED:
            problems.append(f"[General] 写了 Loon 已弃用的参数 {key}")
        if key in LOON_ENUMS and value not in LOON_ENUMS[key]:
            problems.append(f"[General] 的 {key} = {value} 不是 Loon 认的取值（{'、'.join(sorted(LOON_ENUMS[key]))}）")
    filters = {line.split("=", 1)[0].strip() for line in s.get("Remote Filter", [])}
    graph: Dict[str, List[str]] = {}
    for line in s.get("Proxy Group", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        if name in graph:
            problems.append(f"策略组重名 {name}")
        graph[name] = [x for x in items[1:] if "=" not in x]
    # 占位节点（[Proxy] 里写的本地节点）只在家宽版、简易版（2026-12-22 起）里算已知的成员；完整版没有本地节点，组引用它们算错
    # （审核第 1 轮第 4 节，2026-12-14：以前对所有 Loon 文件都放宽）
    local_nodes = {line.split("=", 1)[0].strip() for line in s.get("Proxy", []) if "=" in line} if home or simple else set()
    known = set(graph) | filters | local_nodes | {"DIRECT", "REJECT"}
    for name, mem in graph.items():
        for x in mem:
            if x not in known:
                problems.append(f"组 {name} 引用了不存在的 {x}")
            if x == name:
                problems.append(f"组 {name} 引用了自己")
    for line in s.get("Rule", []):
        parts = [x.strip() for x in line.split(",")]
        target = parts[1] if parts[0] == "FINAL" else (parts[2] if len(parts) > 2 else None)
        if target not in known:
            problems.append(f"规则 {line} 的目标不存在")
    for line in s.get("Remote Rule", []):
        m = re.search(r"policy\s*=\s*([^,]+)", line)
        if not m or m.group(1).strip() not in known:
            problems.append(f"远程规则 {line} 的策略不存在")
        elif m.group(1).strip() == DOMESTIC_GROUP:
            problems.append(f"远程规则 {line} 交给了“{DOMESTIC_GROUP}”组：Loon 上国内的去向直接写 DIRECT（docs/06 第 24 项 ②；"
                            "切换配置的那一刻组可能还没加载，Loon 会改用第一个节点）")
    # 第 24 项 ②（2026-12-12）：Loon 的规则不再指向“国内直连”组。组本身保留（Apple AI、Apple Push 的选项里还用它），只查规则的去向
    for line in s.get("Rule", []):
        parts = [x.strip() for x in line.split(",")]
        target = parts[1] if parts[0] == "FINAL" else (parts[2] if len(parts) > 2 else None)
        if target == DOMESTIC_GROUP:
            problems.append(f"规则 {line} 交给了“{DOMESTIC_GROUP}”组：Loon 上国内的去向直接写 DIRECT（docs/06 第 24 项 ②；"
                            "切换配置的那一刻组可能还没加载，Loon 会改用第一个节点）")
    loop = _cycles(graph)
    if loop:
        problems.append("组循环引用：" + " → ".join(loop))
    problems += _loon_subscription_problems(s.get("Remote Proxy", []))
    # 家宽版、简易版自带两个小插件（2026-12-28，generator/backup.py）；订阅按标签认它们。别的版本一个都没有
    want = [rf"https://\S+/dist/{re.escape(rel)},policy=国外默认,tag=机场{which}的名字,pin=false,enabled=true"
            for which, rel in backup.PLUGIN_RELS.items()] if home or simple else []
    got = s.get("Plugin", [])
    if len(got) != len(want) or not all(map(re.fullmatch, want, got)):
        problems.append(f"[Plugin] 应该{'正好是自带的两个小插件，标签是“机场一的名字”“机场二的名字”，都启用' if want else '是空的'}，实际 {len(got)} 行")
    # 第 36 轮 D8-03：以前只查目标找得到、不是“国内直连”组，国内的去向写成另一个找得到的组（例如国外默认）也放过。
    # “国内直连”组本身（Apple AI、Apple Push 的选项里用它）只能是 select,DIRECT；按 IP 判断国内的 GEOIP,CN 只有一条、交给 DIRECT
    for line in s.get("Proxy Group", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        if name == DOMESTIC_GROUP:
            items = [x.strip() for x in rest.split(",") if "=" not in x]
            if items != ["select", "DIRECT"]:
                problems.append(f"“{DOMESTIC_GROUP}”组应该只有 DIRECT 一个成员（select,DIRECT），实际是 {','.join(items)}")
    geoip = [[x.strip() for x in line.split(",")] for line in s.get("Rule", [])]
    geoip = [r for r in geoip if r[0].upper() == "GEOIP" and len(r) > 2 and r[1].upper() == "CN"]
    if len(geoip) != 1 or geoip[0][2] != "DIRECT":
        problems.append("[Rule] 里应该正好有一条 GEOIP,CN，交给 DIRECT：" + ("没有" if not geoip else "；".join(",".join(r) for r in geoip)))
    remote = _remote_entries(s.get("Remote Rule", []), "policy")
    problems += _check_own_refs(remote, own)
    if strict:
        for line in s.get("Rule", []):
            parts = [x.strip() for x in line.split(",")]
            if parts[0].upper() in LOON_IP_RULES and "no-resolve" not in parts[3:]:
                problems.append(f"严格版里按 IP 判断的规则 {line} 没有 no-resolve：没命中域名规则的域名又要在本机解析")
        problems += _check_domestic_after_ads(remote, " [Remote Rule] ", domestic="DIRECT")
        # 第 36 轮 D8-03：远程规则只有两种去向——广告集合交给“广告拦截”，国内域名清单交给 DIRECT；
        # 国内清单要正好是规则源写的那几条、按那个顺序（给了 own 时；生成时都给）
        for e in remote:
            if e["policy"] not in ("广告拦截", "DIRECT"):
                problems.append(f"严格版的远程规则 {e['url']} 交给了 {e['policy']}：只能交给“广告拦截”（广告集合）或 DIRECT（国内域名清单）")
        want = (own or {}).get("domestic", {}).get("loon")
        got = [e["url"] for e in remote if e["policy"] == "DIRECT"]
        if want is not None and got != want:
            problems.append("严格版交给 DIRECT 的国内域名清单应该正好是规则源（source/strict.yaml 的 domestic_lists.loon）那几条、"
                            f"按那个顺序：应为 {want}，实际 {got}")
    return problems


def check_qx(text: str, strict: bool = False, own: Optional[dict] = None) -> List[str]:
    s = _sections(text)
    problems = []
    graph: Dict[str, List[str]] = {}
    for i, line in enumerate(s.get("policy", []), 1):
        # 审核第 6 轮 F06（2026-12-18，和家宽版同一类）：没有等号的行以前直接抛异常，现在按行报
        if "=" not in line:
            problems.append(f"[policy] 第 {i} 行不是“类型=组名, …”：{line[:80]}")
            continue
        kind, rest = line.split("=", 1)
        items = [x.strip() for x in rest.split(",")]
        name = items[0]
        if name in graph:
            problems.append(f"策略重名 {name}")
        graph[name] = [x for x in items[1:] if "=" not in x]
    # [server_local] 里写的节点（家宽版的占位节点，2026-12-15）：按 tag= 取名字
    local = [m.group(1).strip() for m in (re.search(r"(?:^|,)\s*tag\s*=\s*([^,]+)", x) for x in s.get("server_local", [])) if m]
    known = set(graph) | set(local) | {"direct", "reject", "proxy", "DIRECT", "REJECT"}
    for name, mem in graph.items():
        for x in mem:
            if x not in known:
                problems.append(f"策略 {name} 引用了不存在的 {x}")
            if x == name:
                problems.append(f"策略 {name} 引用了自己")
    for line in s.get("filter_local", []):
        parts = [x.strip() for x in line.split(",")]
        target = parts[1] if parts[0] == "final" else (parts[2] if len(parts) > 2 else None)
        if target not in known:
            problems.append(f"规则 {line} 的目标不存在")
    for line in s.get("filter_remote", []):
        m = re.search(r"force-policy\s*=\s*([^,]+)", line)
        if not m or m.group(1).strip() not in known:
            problems.append(f"远程规则 {line} 的策略不存在")
    loop = _cycles(graph)
    if loop:
        problems.append("策略循环引用：" + " → ".join(loop))
    remote = _remote_entries(s.get("filter_remote", []), "force-policy")
    problems += _check_own_refs(remote, own)
    if strict:
        last = remote[-1] if remote else None
        is_fallback = bool(last) and last["url"].endswith("/" + strict_mod.QX_FALLBACK_REL)
        if not is_fallback:
            problems.append("严格版 [filter_remote] 的最后一条不是域名兜底：没被前面规则接住的域名又要在本机解析")
        elif last["policy"] != "国外默认":
            problems.append(f"严格版的域名兜底交给了 {last['policy']}，应该是“国外默认”")
        if any(e["url"].endswith("/" + strict_mod.QX_FALLBACK_REL) for e in remote[:-1]):
            problems.append("严格版的域名兜底不是最后一条：排在它后面的远程规则不会再有域名命中")
        if any("inserted-resource" in e["flags"] for e in remote):
            problems.append("严格版的远程规则用了 inserted-resource：它会改变远程规则与本地规则的先后，本项目没有按这种写法核对过")
        problems += _check_domestic_after_ads(remote[:-1] if is_fallback else remote, " [filter_remote] ")
    return problems


def check_own_lists(files: Dict[str, str]) -> List[str]:
    """自有远程规则文件的内容：国内清单只能有域名、后缀两类规则；域名兜底只能有那一条关键词规则。"""
    out: List[str] = []

    def rules_of(rel):
        return [[x.strip() for x in ln.split(",")] for ln in files[rel].splitlines() if ln.strip() and not ln.startswith("#")]

    for rel, allowed, fields in ((strict_mod.LOON_CN_REL, {"DOMAIN", "DOMAIN-SUFFIX"}, 2),
                                 (strict_mod.QX_CN_REL, {"HOST", "HOST-SUFFIX"}, 3),
                                 (strict_mod.QX_MAX_REL, {"HOST", "HOST-SUFFIX"}, 3)):
        if rel not in files:
            continue
        rules = rules_of(rel)
        bad = [r for r in rules if r[0] not in allowed or len(r) != fields or not r[1]]
        if bad:
            out.append(f"{rel}：有 {len(bad)} 行不是“域名 / 后缀”规则，例如 {','.join(bad[0])}")
        if len(rules) < 1000:
            out.append(f"{rel}：只有 {len(rules)} 条，不像一份完整的国内域名清单")
        if fields == 3 and any(r[2] != strict_mod.QX_INLINE_DIRECT for r in rules if len(r) == 3):
            out.append(f"{rel}：行内的策略名应全部是 {strict_mod.QX_INLINE_DIRECT}")
    rel = strict_mod.QX_FALLBACK_REL
    if rel in files and rules_of(rel) != [["HOST-KEYWORD", strict_mod.FALLBACK_KEYWORD, strict_mod.QX_INLINE_PROXY]]:
        out.append(f"{rel}：应该只有一条 HOST-KEYWORD,{strict_mod.FALLBACK_KEYWORD},{strict_mod.QX_INLINE_PROXY}")
    return [f"{x}" for x in out]


# 配置文件的文件名（2026-10-21 起按格式认，以前按完整文件名认）：客户端、是不是简易版、是不是严格版
CONFIG_NAME = re.compile(r"^(?:(?P<mihomo>mihomo)(?:(?P<ms>-simple)|(?P<mh>-jiakuan))?-(?:profile|core)\.yaml"
                         r"|(?P<singbox>sing-box)(?P<ss>-simple)?-1\.1[24]\.json"
                         r"|(?P<loon>loon)(?:(?P<ls>-simple)|(?P<lh>-jiakuan))?(?P<lt>-strict)?\.conf"
                         r"|(?P<qx>quantumultx)(?:(?P<qs>-simple)|(?P<qh>-jiakuan))?(?P<qt>-strict)?\.conf"
                         r"|(?P<stash>stash)(?:(?P<ts>-simple)|(?P<th>-jiakuan))?(?P<tt>-strict)?\.yaml)$")
CONFIG_SUFFIXES = (".conf", ".yaml", ".json")


def config_kind(base: str) -> Optional[Tuple[str, bool, bool]]:
    """文件名 → (客户端, 简易版?, 严格版?)；不是配置文件名返回 None。"""
    m = CONFIG_NAME.match(base)
    if not m:
        return None
    fam = next(k for k in ("mihomo", "singbox", "loon", "qx", "stash") if m.group(k))
    simple = bool(m.group({"mihomo": "ms", "singbox": "ss", "loon": "ls", "qx": "qs", "stash": "ts"}[fam]))
    strict = bool({"loon": m.group("lt"), "qx": m.group("qt"), "stash": m.group("tt")}.get(fam))
    return fam, simple, strict


def is_home(base: str) -> bool:
    """家宽版（2026-12-13）的文件：文件名里带 -jiakuan。"""
    return "-jiakuan" in base


# 家宽版的几条硬要求（使用者 2026-12-13 定的）在这里单独写一份，不从模型取：审核第 1 轮 F04（2026-12-14）指出，
# 生成和核对都从同一个模型算，模型错了两边一起错、仍然相等。改这里要和 source/home.yaml、tests/test_home.py 一起改。
HOME_NO_DIRECT = ("Claude", "OpenAI", "Google AI", "Grok", "其他 AI", "PayPal")     # 一路往下都碰不到直连
HOME_FIXED_MEMBERS = {
    "Claude": ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"],   # 12-19 去掉国外默认（第 35 项 ①），12-22 去掉其他地区
    "PayPal": ["美国家宽·手动"],                                                # 12-28“不换”：不是会自动换的“美国家宽”（docs/06 第 41 项）
    "OpenAI": ["台湾", "日本", "新加坡", "韩国", "美国", "其他地区"],            # 12-22 去掉国外默认：它后面接着全部节点，香港的也在里面
    "国外默认": ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区", "all"],     # 最后的 all：全部节点那条筛选（12-22）
}
# 圈叉没有“美国家宽·手动”，“美国家宽”会被小脚本换：PayPal 自己放节点（占位 + 美国的家宽、蜂窝、星链）
HOME_PAYPAL_QX = ["美国·无可用节点", "m-us-anyhome"]
# 每个地区组（X、X·手动、X家宽、X家宽·手动、X·Y档）只放自己地区的节点，所有软件都一样；除了国外默认（使用者 2026-12-22 定的，docs/06）。
# 名字对地区也单独写一份，不从模型取
HOME_REGION_IDS = {"香港": "hk", "台湾": "tw", "日本": "jp", "新加坡": "sg", "韩国": "kr", "美国": "us", "其他地区": "other"}
HOME_REGION_GROUP = re.compile("(" + "|".join(HOME_REGION_IDS) + ")(?:家宽)?(?:·手动|·[^·]+档)?")
# 业务组的成员（家宽版审核第 2 轮 B10，2026-12-14）：以前只锁了上面四个组，别的业务组的先后、默认选哪个都从模型算，
# 模型改错了生成和核对一起错。这里按使用者 12-13 定的写死：大多数业务组是“国外默认、七个地区、国内直连”；
# 几个组第一次导入时默认选别的（排在第一个，其余照标准顺序）；Grok、Google AI、其他 AI 不能直连（没有国内直连这一项）。
HOME_REGION_GROUPS = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
HOME_STANDARD = ["国外默认"] + HOME_REGION_GROUPS + ["国内直连"]
HOME_FIXED_MEMBERS.update({
    "Grok": ["国外默认"] + HOME_REGION_GROUPS, "Google AI": ["国外默认"] + HOME_REGION_GROUPS,
    "其他 AI": ["国外默认"] + HOME_REGION_GROUPS,
    "广告拦截": ["REJECT", "DIRECT"], "国内直连": ["DIRECT"],
})
HOME_DEFAULT_FIRST = {"Apple AI": "国内直连", "Bilibili 港澳台": "国内直连", "Apple": "国内直连", "Apple Music/TV": "国内直连",
                      "Apple Push": "国内直连", "Hulu US": "美国", "Hulu Japan": "日本", "Abema": "日本", "DMM": "日本",
                      "日本影音": "日本", "远程控制": "日本", "Bahamut": "台湾"}
HOME_RULE_RETARGET = {"Copilot": "其他 AI"}       # 家宽版的规则和简易版只差这一处：Copilot 的规则改交给“其他 AI”
HOME_FIXED_RULES = ("DOMAIN-SUFFIX,claude.ai,Claude", "DOMAIN-SUFFIX,anthropic.com,Claude", "DOMAIN-SUFFIX,paypal.com,PayPal")
HOME_FIXED_RULES_QX = ("host-suffix,claude.ai,Claude", "host-suffix,anthropic.com,Claude", "host-suffix,paypal.com,PayPal")
HOME_TEST = {"url_http": "http://www.gstatic.com/generate_204", "url_https": "https://www.gstatic.com/generate_204",
             "timeout_ms": 5000, "status": "204", "tolerance_ms": 50}


def home_spec(model) -> dict:
    """家宽版的结构核对要用的东西（从模型算出来；verify 只看文本）。
    filters：{筛选正则: 标签}，标签形如 hk-home（名字只指向这个地区的，按档）、hk-list（同上，不分档，Loon 的 X·手动 用）、
    u-hk-all / u-hk-home（名字说不清落地的，只在手动层排在占位后面）、all（全部节点，只给国外默认）；同一条正则只给一个标签。
    groups：[(组名, 类型, [成员])]，成员是组名、占位节点名或筛选的标签（Loon 的写法，home.loon_members）。"""
    from . import groups as groups_mod, home as home_mod
    hm = home_mod.derive(model)
    gs = groups_mod.build_groups(hm, [], "home")

    def labels_of(gs) -> Dict[str, str]:
        out: Dict[str, str] = {}
        for f in (f for g in gs for f in ([g.nodes] if g.nodes else []) + list(g.tiered) + list(g.after_placeholder)):
            out.setdefault(f.final_regex(), f.label)
        return out

    lg = home_mod.for_loon(hm, gs)
    filters = labels_of(lg)
    flat = home_mod.loon_members(lg)
    groups = [(g.name, g.kind, [x if isinstance(x, str) else filters[x.final_regex()] for x in flat[g.name]]) for g in lg]
    h = hm.home
    n = home_mod.Names(hm)
    # Stash（2026-12-13）：每档一个藏起来的小组（home.with_tier_pools）；筛选组的成员记成它那条筛选的标签
    from .emit_stash import home_filter_regex
    sg = home_mod.with_tier_pools(hm, gs)
    stash = {
        "filters": {home_filter_regex(g): (g.nodes or g.tiered[0]).label for g in sg if g.tiered or g.nodes},
        "groups": [(g.name, g.kind, list(g.members) + [f.label for f in ([g.nodes] if g.nodes else []) + list(g.tiered)], g.hidden) for g in sg],
        "tier_pools": [g.name for g in sg if g.role == "home_tier_pool"],
        "select_interval_s": hm.simple["stash_group_interval_s"],
        "lazy": bool(hm.hc["lazy"]),
    }
    # mihomo（FlClash，2026-12-13）：组照 build_groups，几条筛选连成一条（home.for_mihomo）；成员 = 写明的 + 筛选的标签。
    # 手动层另有一条只选中占位节点名字的筛选（标签 ph-地区-holder，2026-12-14）
    mg = home_mod.for_mihomo(hm, gs)
    mfilters = labels_of(gs)
    for f in (f for g in mg for f in g.tiered):
        mfilters.setdefault(f.final_regex(), f.label)
    dns = next(g for g in mg if g.name == hm.simple["foreign_dns_group"])
    mihomo = {
        "filters": mfilters,
        "groups": [(g.name, g.kind, list(g.members) + [mfilters[f.final_regex()] for f in list(g.tiered) + ([g.nodes] if g.nodes and g is not dns else [])]
                    + (["境外DNS筛选"] if g is dns else []), g.hidden) for g in mg],
        "dns_group": dns.name, "dns_filter": "`".join(dns.nodes.any_of),
        "max_failed_times": hm.hc["max_failed_times"],
    }
    # Quantumult X（2026-12-27 重写，home.for_qx）：按名字筛节点的组 = [写明的占位节点, 那条筛选的标签]；国外默认 = [七个地区组, 全部节点那条的标签]
    qg = home_mod.for_qx(hm, gs)
    qx = {
        "filters": {g.nodes.final_regex(): g.nodes.label for g in qg if g.nodes},
        "groups": [(g.name, g.kind, list(g.members) + ([g.placeholder] if g.placeholder else []) + ([g.nodes.label] if g.nodes else []))
                   for g in qg],
        "task": f"*/{h['health_check_interval_s'] // 60} * * * * {hm.strict['publish_base']}{home_mod.QX_SWITCH_REL}, tag={home_mod.QX_SWITCH_TAG}, enabled=true",
    }
    return {
        "mihomo": mihomo,
        "stash": stash,
        "qx": qx,
        "placeholder_of": {r: home_mod.placeholder_name(hm, r) for r in h["region_order"]},
        "filters": filters, "groups": groups, "interval_s": h["health_check_interval_s"],
        "no_hk": h["no_hk_region"], "us": "us", "other": hm.other_region["id"],
        "claude": "Claude", "openai": "OpenAI", "paypal": "PayPal",
        "business": [g.name for g in hm.groups],
        "foreign_default": next(g.name for g in hm.groups if g.special == "foreign_default"),
        "domestic": DOMESTIC_GROUP,
        "manual_region": {n.of("manual", r): r for r in h["region_order"]},
        "manual_home": {n.of("home_manual", r): r for r in h["home_regions"]},
        "placeholders": home_mod.placeholders(gs),
        "placeholder_server": f"{home_mod.PLACEHOLDER_SERVER},{home_mod.PLACEHOLDER_PORT}",
        "parser": backup.parser_url(hm),
    }


def _composed_problems(where: str, rx: str) -> List[str]:
    """审核第 1 轮 F07（2026-12-14）：家宽版写进配置的每条筛选都要过项目给各端定的正则写法（不许等号、逗号、引号等）。"""
    from .regions import check_composed
    try:
        check_composed(rx)
    except (ValueError, re.error) as e:
        return [f"家宽版 {where} 的筛选不合项目的正则写法：{e}"]
    return []


def check_home_loon(text: str, hs: dict) -> List[str]:
    """家宽版 Loon：策略组、筛选和模型一致；自动换的组碰不到直连；Claude、PayPal、OpenAI 碰不到不该去的地区。"""
    s = _sections(text)
    problems: List[str] = []
    if not s.get("Remote Proxy"):
        # 审核第 1 轮 F02（2026-12-14）：以前订阅整段删掉也是 0 个错误
        problems.append("家宽版没有订阅（[Remote Proxy] 是空的）：所有地区都只剩占位节点")
    fname: Dict[str, str] = {}                      # 筛选名 → 标签
    fregex: Dict[str, str] = {}                     # 筛选名 → 配置里写的正则
    for line in s.get("Remote Filter", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        m = re.fullmatch(r'NameRegex,\s*FilterKey\s*=\s*"(.*)"', rest.strip())
        if not m:
            problems.append(f"筛选 {name} 不是 NameRegex 写法")
            continue
        fregex[name] = m.group(1)
        problems += _composed_problems(name, m.group(1))
        label = hs["filters"].get(m.group(1))
        if label is None:
            problems.append(f"筛选 {name} 的正则不是家宽版的任何一条（按档的地区筛选）")
            continue
        fname[name] = label
    if sorted(fname.values()) != sorted(set(hs["filters"].values())):
        problems.append("家宽版的筛选缺了或多了：应为 " + "、".join(sorted(set(hs["filters"].values()))))
    # 占位节点（2026-12-13）：每个地区一个，连本机 1 号端口；任何筛选都不能挑中它（否则会排到真节点前面、或者出现两次）
    local = {}
    for line in s.get("Proxy", []):
        if "=" in line:
            k, v = [x.strip() for x in line.split("=", 1)]
            local[k] = v
    if list(local) != hs["placeholders"]:
        problems.append(f"家宽版 [Proxy] 应该正好是占位节点 {hs['placeholders']}，实际 {list(local)}")
    for k, v in local.items():
        if v != "HTTP," + hs["placeholder_server"]:
            problems.append(f"家宽版占位节点 {k} 应连本机 1 号端口（HTTP,{hs['placeholder_server']}），实际 {v}")
    for fn, rx in fregex.items():                   # 按配置里实际写的正则查（Python 的正则；客户端的引擎见 docs/02）
        try:
            hit = [k for k in local if re.search(rx, k)]
        except re.error:                            # 编不过的：不是家宽版的任何一条，上面已报（以前这里直接抛异常）
            continue
        if hit:
            problems.append(f"家宽版的筛选 {fn} 会挑中占位节点 {hit}")
    got = []
    params: Dict[str, Dict[str, str]] = {}
    for line in s.get("Proxy Group", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        kind = items[0]
        mem = [fname.get(x, x) for x in items[1:] if "=" not in x]
        params[name] = dict((k.strip(), v.strip()) for k, v in (x.split("=", 1) for x in items[1:] if "=" in x))
        got.append((name, kind, mem))
    if [g[0] for g in got] != [g[0] for g in hs["groups"]]:
        problems.append("家宽版的策略组和规则源不一致（组名或顺序）")
    want = {g[0]: g for g in hs["groups"]}
    for g in got:
        if g[0] in want and g != want[g[0]]:
            problems.append(f"家宽版 {g[0]} 应为 {want[g[0]][1]}：{','.join(want[g[0]][2])}，实际 {g[1]}：{','.join(g[2])}")
    graph = {g[0]: g[2] for g in got}
    kinds = {g[0]: g[1] for g in got}
    for name, kind in kinds.items():
        p = params[name]
        if kind == "select":
            extra = set(p) - {"img-url"}
        else:
            extra = set(p) - {"url", "interval", "max-timeout", "img-url"}
            if (p.get("url"), p.get("interval"), p.get("max-timeout")) != (HOME_TEST["url_http"], str(hs["interval_s"]),
                                                                          str(HOME_TEST["timeout_ms"])):
                problems.append(f"家宽版 {name} 的测试应为 {HOME_TEST['url_http']}、每 {hs['interval_s']} 秒、超时 "
                                f"{HOME_TEST['timeout_ms']} 毫秒，实际 {p.get('url')}、{p.get('interval')}、{p.get('max-timeout')}")
            # 审核第 1 轮 F06：Loon 若忽略 fallback 里的选择组，组里还要剩一个不可用的叶子，不是空组
            if not graph[name] or graph[name][-1] not in local:
                problems.append(f"家宽版 {name} 的最后一个应是占位节点（Loon 忽略组里的 X·手动 时也不是空组）")
        if extra:
            problems.append(f"家宽版 {name} 写了不该有的参数 {sorted(extra)}")
    return problems + _unused_group_problems(graph, kinds) + _home_route_problems(graph, kinds, hs, set(hs["filters"].values()))


def _unused_group_problems(graph: Dict[str, List[str]], kinds: Dict[str, str], dns_group: str = "") -> List[str]:
    """家宽版每个自动换的组都要有别的组用到（docs/06 第 36 项，2026-12-22 使用者定的：没用到的删掉）。
    dns_group：mihomo 的“境外DNS”，只给 DNS 和规则数据的下载用，不算。"""
    used = {x for name, mem in graph.items() for x in mem if x != name}
    extra = [g for g, kind in kinds.items() if kind != "select" and g not in used and g != dns_group]
    return [f"家宽版的 {'、'.join(extra)} 没有任何组用到（docs/06 第 36 项：没用到的组不写出来）"] if extra else []


def _label_region(x: str, hs: dict, labels: Set[str]) -> Optional[str]:
    """成员 x（组名、占位节点或筛选的标签）属于哪个地区：手动层按组名；占位节点按名字；
    筛选标签形如 hk-home、u-hk-all、m-hk-all、ph-hk-holder（地区 id 在最后一段的前面）。"""
    if x in hs["manual_region"]:
        return hs["manual_region"][x]
    if x in hs["manual_home"]:
        return hs["manual_home"][x]
    for r, ph in hs["placeholder_of"].items():
        if x == ph:
            return r
    if x in labels:
        for pre in ("m-", "u-", "ph-"):
            if x.startswith(pre):
                x = x[len(pre):]
                break
        return x.rsplit("-", 1)[0]
    return None


def _home_route_problems(graph: Dict[str, List[str]], kinds: Dict[str, str], hs: dict, labels: Set[str],
                         fixed: Dict[str, List[str]] = HOME_FIXED_MEMBERS) -> List[str]:
    """家宽版各端共用：graph 是 {组名: [成员]}（成员是组名、DIRECT 等、占位节点或筛选的标签；mihomo 是按筛选重排以后的先后），
    kinds 是 {组名: 类型}。自动换的组碰不到直连、拒绝、国内直连；不能直连的业务组（HOME_NO_DIRECT）和国外默认一路往下碰不到直连；
    每个地区组（按名字认，HOME_REGION_GROUP）一路往下只碰得到自己地区的节点（使用者 2026-12-22：所有软件都一样，除了国外默认）；
    业务组的成员是使用者定的那样（HOME_FIXED_MEMBERS、HOME_DEFAULT_FIRST、HOME_STANDARD，审核第 2 轮 B10 起每个业务组都查）；OpenAI 一路往下碰不到香港的节点（12-22 起没有例外）；
    Claude 的每一项往下只碰得到一个地区的节点、不是香港也不是其他地区，没有例外（使用者 2026-12-19、12-22，docs/06）；
    PayPal 只碰得到美国的节点，往下只有手选的组（使用者 2026-12-28：挂了不换）；名字说不清落地的筛选（u-、m-）只在选择组里，u- 排在占位节点后面、占位前面只有名字只指向这个地区的。"""
    problems: List[str] = []

    def reach(starts: List[str]) -> Set[str]:
        seen: Set[str] = set()
        todo = list(starts)
        while todo:
            x = todo.pop()
            if x in seen:
                continue
            seen.add(x)
            todo += graph.get(x, [])
        return seen

    bad_direct = {"DIRECT", "REJECT", hs["domestic"]}
    for name, kind in kinds.items():
        if kind != "select":
            hit = reach([name]) & bad_direct
            if hit:
                problems.append(f"家宽版自动换的组 {name} 碰得到 {sorted(hit)}：自动换不能换成直连或拒绝")
    for name, kind in kinds.items():
        m = HOME_REGION_GROUP.fullmatch(name)
        if m is None:
            if kind == "fallback":
                problems.append(f"家宽版自动换的组 {name} 从名字看不出是哪个地区的：自动换的只该有地区组")
            continue
        other = {_label_region(x, hs, labels) for x in reach([name])} - {None, HOME_REGION_IDS[m.group(1)]}
        if other:
            problems.append(f"家宽版 {name} 碰得到 {'、'.join(sorted(other))} 的节点：这个组只能有自己地区的（使用者 2026-12-22，docs/06）")
    fd = hs["foreign_default"]
    for name in HOME_NO_DIRECT + (fd,):
        if name not in graph:
            problems.append(f"家宽版缺少 {name}")
            continue
        hit = reach([name]) & bad_direct
        if hit:
            problems.append(f"家宽版 {name} 碰得到直连：{sorted(hit)}")
    for name, want in fixed.items():
        if name in graph and graph[name] != want:
            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者定的，docs/06），实际 {graph[name]}")
    # 其余业务组（B10）：默认选别的那几个是 [默认] + 标准顺序去掉它，别的都是标准顺序。业务组的名单从模型来（规则交给哪些组），
    # 成员和先后不从模型来
    for name in list(HOME_FIXED_MEMBERS) + list(HOME_DEFAULT_FIRST):
        if name not in graph:
            problems.append(f"家宽版缺少业务组 {name}")
    for name in hs["business"]:
        if name in HOME_FIXED_MEMBERS or name not in graph:
            continue
        first = HOME_DEFAULT_FIRST.get(name)
        want = [first] + [x for x in HOME_STANDARD if x != first] if first else HOME_STANDARD
        if graph[name] != want:
            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者 2026-12-13 定的"
                            + (f"，第一次导入默认选 {first}" if first else "") + f"），实际 {graph[name]}")
    for name in HOME_RULE_RETARGET:
        if name in graph:
            problems.append(f"家宽版不该有 {name} 组（规则改交给 {HOME_RULE_RETARGET[name]}）")
    # 一路往下，没有例外（Claude 2026-12-19 起，docs/06 第 35 项 ①；OpenAI 2026-12-22 起：以前放过业务组里直接写的“国外默认”，
    # 可是它后面接着全部节点，香港的也在里面）
    for name in (hs["claude"], hs["openai"], hs["paypal"]):
        if name not in graph:
            continue
        regions = {_label_region(x, hs, labels) for x in reach(graph[name])} - {None}
        if "all" in regions:                            # 全部节点那条筛选：哪个地区的都有
            regions = set(HOME_REGION_IDS.values())
        if name == hs["claude"] and regions & {hs["no_hk"], hs["other"]}:
            problems.append(f"家宽版 {name} 碰得到 {'、'.join(sorted(regions & {hs['no_hk'], hs['other']}))} 的节点（香港、其他地区都不行）")
        if name == hs["openai"] and hs["no_hk"] in regions:
            problems.append(f"家宽版 {name} 碰得到{hs['no_hk']}的节点（使用者 2026-12-22：OpenAI 的组里不放香港节点）")
        if name == hs["paypal"] and regions != {hs["us"]}:
            problems.append(f"家宽版 {name} 只能碰到美国的节点，实际 {sorted(regions)}")
        auto = sorted(x for x in reach([name]) if kinds.get(x, "select") != "select")
        if name == hs["paypal"] and auto:
            problems.append(f"家宽版 {name} 碰得到自动换的组 {auto}：用的节点挂了不换（使用者 2026-12-28，docs/06 第 41 项）")
    # Claude 的每一项往下只碰得到一个地区
    for x in graph.get(hs["claude"], []):
        regions = {_label_region(y, hs, labels) for y in reach([x])} - {None}
        if len(regions) != 1:
            problems.append(f"家宽版 {hs['claude']} 的选项 {x} 往下碰得到 {sorted(regions)}：每一项只能在一个地区里换"
                            "（使用者 2026-12-19：只在选的地区里轮，全挂了连不上）")
    holders = set(hs["placeholders"])
    for name, mem in graph.items():
        unsure = [i for i, x in enumerate(mem) if x in labels and x.startswith(("u-", "m-"))]
        if not unsure:
            continue
        if kinds.get(name) != "select":
            problems.append(f"家宽版自动换的组 {name} 直接用了名字说不清落地的节点（{[mem[i] for i in unsure]}）")
            continue
        if not any(mem[i].startswith("u-") for i in unsure):
            continue                                    # Stash 的手动层：一条宽筛选，占位排在最前（check_home_stash 查）
        ph = next((i for i, x in enumerate(mem) if x in holders), None)
        if ph is None or ph > unsure[0]:
            problems.append(f"家宽版 {name}：名字说不清落地的节点要排在占位节点后面（没点过时不能用上它们）")
        elif any(x not in labels or x.startswith(("u-", "m-", "ph-")) for x in mem[:ph]):
            problems.append(f"家宽版 {name}：占位节点前面只能是名字只指向这个地区的节点，实际 {mem[:ph]}")
    return problems


MIHOMO_HOME_KEYS = {"name", "type", "proxies", "hidden", "icon"}
MIHOMO_HOME_FILTER_KEYS = {"include-all-providers", "filter", "empty-fallback", "exclude-type"}
MIHOMO_HOME_TEST_KEYS = {"url", "expected-status", "interval", "timeout", "lazy", "max-failed-times"}


def _mihomo_effective(own: List[str], parts: List[str], labels: List[str]) -> List[str]:
    """mihomo v1.19.31 GetProxies：来源（组自己写的成员算一个来源）和筛选都多于一个时，按筛选的先后把全部成员整体重排，
    哪条都不匹配的按原来的先后排到最后。这里把组自己写的成员放到它最先匹配的那条筛选的位置（同一条里排在订阅节点前面）。"""
    if not own or len(parts) < 2:
        return own + labels
    rx = []
    for x in parts:
        try:
            rx.append(re.compile(x))
        except re.error:
            rx.append(None)
    first = {x: next((i for i, r in enumerate(rx) if r is not None and r.search(x)), None) for x in own}
    out: List[str] = []
    for i, lab in enumerate(labels):
        out += [x for x in own if first[x] == i] + [lab]
    return out + [x for x in own if first[x] is None]


def check_home_mihomo(text: str, hs: dict) -> List[str]:
    """家宽版 mihomo（FlClash，2026-12-13）：组、筛选和规则源一致（几条筛选用反引号连成一条，按先后就是档的先后）；
    订阅上的健康检查间隔是规则源定的间隔（source/home.yaml；组上写的测试地址和订阅的一样时，不另起测速任务，按订阅的间隔测，
    v1.19.31 adapter/provider/healthcheck.go 的 registerHealthCheckTask——家宽版审核第 2 轮 B11：以前写“组上的不起作用”，说宽了）；按名字筛节点的组写了 empty-fallback: REJECT、
    exclude-type；地区组、家宽组写明的手动层被第一条筛选选中（mihomo 按筛选整体重排后仍排在最前）；手动层写明的占位节点最先被
    “只选中它名字的”那条选中（排在严的后面、说不清落地的前面）；国外默认只有一条筛选，七个地区组排在节点前面；
    组上只有认得的键（审核第 1 轮 F03）；自动组的测试地址、状态码、超时、间隔、lazy、max-failed-times；
    自动换的组碰不到直连；Claude、PayPal、OpenAI 碰不到不该去的地区。"""
    from .emit_mihomo import MIHOMO_GROUP_EXCLUDE_TYPES
    mh = hs["mihomo"]
    problems: List[str] = []
    c = yaml.safe_load(text)
    providers = c.get("proxy-providers") or {}
    if not providers:
        problems.append("家宽版没有订阅（proxy-providers 是空的）：按名字筛节点的组都只剩写明的成员")
    for name, pv in providers.items():
        h = pv.get("health-check") or {}
        if (h.get("enable"), h.get("interval"), h.get("lazy"), h.get("url"), str(h.get("expected-status")), h.get("timeout")) != \
                (True, hs["interval_s"], True, HOME_TEST["url_https"], HOME_TEST["status"], HOME_TEST["timeout_ms"]):
            problems.append(f"家宽版订阅 {name} 的健康检查应为每 {hs['interval_s']} 秒一次（lazy）、测 {HOME_TEST['url_https']}、"
                            f"状态码 {HOME_TEST['status']}、超时 {HOME_TEST['timeout_ms']} 毫秒（组上写的地址和它相同时，订阅里的节点只按这一份测；"
                            f"组里写明的成员另由组自己的检查测）；实际 {h}")
    holders = [p.get("name") for p in c.get("proxies") or []]
    if holders != hs["placeholders"]:
        problems.append(f"家宽版 proxies 应该正好是占位节点 {hs['placeholders']}，实际 {holders}")
    for p in c.get("proxies") or []:
        if (p.get("type"), f"{p.get('server')},{p.get('port')}", set(p)) != ("http", hs["placeholder_server"], {"name", "type", "server", "port"}):
            problems.append(f"家宽版占位节点 {p.get('name')} 应只连本机 1 号端口（http,{hs['placeholder_server']}），实际 {p}")
    got = []
    eff: Dict[str, List[str]] = {}
    for g in c.get("proxy-groups") or []:
        name = g.get("name")
        mem = list(g.get("proxies") or [])
        allowed = set(MIHOMO_HOME_KEYS)
        if "filter" in g:
            allowed |= MIHOMO_HOME_FILTER_KEYS
        if g.get("type") in ("fallback", "url-test"):
            allowed |= MIHOMO_HOME_TEST_KEYS | ({"tolerance"} if g.get("type") == "url-test" else set())
        extra = set(g) - allowed
        if extra:
            problems.append(f"家宽版 {name} 写了不该有的键 {sorted(extra)}（会多出成员或改掉筛选，审核第 1 轮 F03）")
        own = list(g.get("proxies") or [])
        eff[name] = own
        if "filter" in g:
            if g.get("include-all-providers") is not True:
                problems.append(f"家宽版 {name} 应该用 include-all-providers + filter")
            if g.get("empty-fallback") != "REJECT":
                problems.append(f"家宽版 {name} 应该写 empty-fallback: REJECT（筛空了拒绝，不直连）")
            if g.get("exclude-type") != MIHOMO_GROUP_EXCLUDE_TYPES:
                problems.append(f"家宽版 {name} 应该写 exclude-type: {MIHOMO_GROUP_EXCLUDE_TYPES}")
            if name == mh["dns_group"]:
                if g["filter"] != mh["dns_filter"]:
                    problems.append(f"家宽版 {name} 的筛选应该是六个地区严筛选的并集（同简易版）")
                for i, x in enumerate(g["filter"].split("`")):        # 家宽版审核第 2 轮 §4.3：这一支以前没逐段过写法检查
                    problems += _composed_problems(f"{name}（第 {i + 1} 条）", x)
                mem.append("境外DNS筛选")
                eff[name] = mem
            else:
                parts = g["filter"].split("`")
                for i, x in enumerate(parts):
                    problems += _composed_problems(f"{name}（第 {i + 1} 条）", x)
                labels = [mh["filters"].get(x) for x in parts]
                if None in labels:
                    problems.append(f"家宽版 {name} 的筛选里有不是家宽版的正则（第 {labels.index(None) + 1} 条）")
                labels = [x or "?" for x in labels]
                mem += labels
                eff[name] = _mihomo_effective(own, parts, labels)
                if own:
                    e = eff[name]
                    if name in hs["manual_region"] or name in hs["manual_home"]:
                        ph = next((x for x in labels if x.startswith("ph-")), None)
                        if ph is None or e.index(own[0]) + 1 != e.index(ph):
                            problems.append(f"家宽版 {name} 写明的占位节点 {own[0]} 应该最先被只选中它名字的那条筛选选中"
                                            "（排在名字只指向这个地区的节点后面）：mihomo 按筛选整体重排后不在该在的位置")
                    elif e[0] != own[0]:
                        problems.append(f"家宽版 {name} 写明的成员 {own[0]} 不被第一条筛选选中：mihomo 按筛选整体重排时它会排到后面")
        got.append((name, g.get("type"), mem, g.get("hidden") is True))
        if g.get("type") in ("fallback", "url-test"):
            want = (hs["interval_s"], True, mh["max_failed_times"], HOME_TEST["url_https"], HOME_TEST["status"], HOME_TEST["timeout_ms"])
            have = (g.get("interval"), g.get("lazy"), g.get("max-failed-times"), g.get("url"), str(g.get("expected-status")), g.get("timeout"))
            if have != want:
                problems.append(f"家宽版 {name} 应写 interval、lazy、max-failed-times、url、expected-status、timeout 为 {want}，实际 {have}")
            # 测速组（境外DNS）的 tolerance（家宽版审核第 2 轮 B06：以前只查它有没有这个键，改成别的数是 0 错）
            if g.get("type") == "url-test" and g.get("tolerance") != HOME_TEST["tolerance_ms"]:
                problems.append(f"家宽版 {name} 应写 tolerance: {HOME_TEST['tolerance_ms']}（同简易版），实际 {g.get('tolerance')!r}")
        elif g.get("type") != "select":
            problems.append(f"家宽版 {name} 是 {g.get('type')}：只该有选择组、故障转移组和“{mh['dns_group']}”")
    if [g[0] for g in got] != [g[0] for g in mh["groups"]]:
        problems.append("家宽版的策略组和规则源不一致（组名或顺序）")
    want = {g[0]: g for g in mh["groups"]}
    for g in got:
        if g[0] in want and g != want[g[0]]:
            w = want[g[0]]
            problems.append(f"家宽版 {g[0]} 应为 {w[1]}{'（藏起来）' if w[3] else ''}：{','.join(w[2])}，"
                            f"实际 {g[1]}{'（藏起来）' if g[3] else ''}：{','.join(g[2])}")
    kinds = {g[0]: g[1] for g in got}
    return problems + _unused_group_problems(eff, kinds, mh["dns_group"]) + _home_route_problems(eff, kinds, hs, set(mh["filters"].values()))


STASH_HOME_KEYS = {"name", "type", "hidden", "icon", "interval", "lazy"}


def check_home_stash(text: str, hs: dict) -> List[str]:
    """家宽版 Stash（2026-12-13）：组、筛选和规则源一致（组套组，各档一个藏起来的小组）；每个筛选组用 include-all + filter、
    排除直连类型，筛选只多选中本地区的占位节点；国外默认写明七个地区组，全部节点用 use 引用订阅再筛，不收占位（2026-12-22 起，同简易版）；
    组上只有认得的键（审核第 1 轮 F03）；选择组、故障转移组的测试间隔；
    自动换的组碰不到直连；Claude、PayPal、OpenAI 碰不到不该去的地区。占位节点的写法、筛选正好选中一个占位节点、
    不选内置策略，check_stash 已经查过。"""
    from .emit_stash import STASH_EXCLUDE_TYPE
    st = hs["stash"]
    problems: List[str] = []
    c = yaml.safe_load(text)
    if not c.get("proxy-providers"):
        problems.append("家宽版没有订阅（proxy-providers 是空的）：所有按名字筛节点的组都只剩占位节点")
    holders = [p.get("name") for p in c.get("proxies") or []]
    if holders != hs["placeholders"]:
        problems.append(f"家宽版 proxies 应该正好是占位节点 {hs['placeholders']}，实际 {holders}")
    got = []
    for g in c.get("proxy-groups") or []:
        name = g.get("name")
        everything = "filter" in g and name == hs["foreign_default"]
        allowed = STASH_HOME_KEYS | ({"proxies", "use", "filter", "exclude-type"} if everything else
                                     {"include-all", "filter", "exclude-type"} if "filter" in g else {"proxies"})
        extra = set(g) - allowed
        if extra:
            problems.append(f"家宽版 {name} 写了不该有的键 {sorted(extra)}（会多出成员或排掉占位，审核第 1 轮 F03）")
        if "filter" in g:
            problems += _composed_problems(name, g["filter"])
            label = st["filters"].get(g["filter"])
            if label is None:
                problems.append(f"家宽版 {name} 的筛选不是家宽版的任何一条")
                label = "?"
            if everything:
                if g.get("use") != list(c.get("proxy-providers") or {}):
                    problems.append(f"家宽版 {name} 应该用 use 引用全部订阅（Stash 早期版本开了 include-all 会丢掉写明的七个地区），实际 {g.get('use')}")
            elif g.get("proxies") or g.get("include-all") is not True:
                problems.append(f"家宽版 {name} 应该只用 include-all + filter（不写 proxies）")
            if g.get("exclude-type") != STASH_EXCLUDE_TYPE:
                problems.append(f"家宽版 {name} 应该写 exclude-type: {STASH_EXCLUDE_TYPE}（订阅里直连类型的条目不进组）")
            region = _label_region(label, hs, set(st["filters"].values()))
            want_ph = [] if everything else [hs["placeholder_of"].get(region)]
            try:
                hit = [h for h in holders if re.search(g["filter"], h)]
            except re.error:
                hit = None
            if hit != want_ph:
                problems.append(f"家宽版 {name} 的筛选应该只选中本地区的占位节点 {want_ph}，实际 {hit}")
            mem = list(g.get("proxies") or []) + [label]
        else:
            mem = list(g.get("proxies") or [])
        got.append((name, g.get("type"), mem, g.get("hidden") is True))
        iv = g.get("interval")
        if g.get("type") == "select":
            if iv != st["select_interval_s"] or "lazy" in g:
                problems.append(f"家宽版选择组 {name} 应写 interval: {st['select_interval_s']}（同简易版），实际 {iv!r}")
        elif g.get("type") == "fallback":
            if iv != hs["interval_s"] or g.get("lazy") is not st["lazy"]:
                problems.append(f"家宽版 {name} 应写 interval: {hs['interval_s']}、lazy: {st['lazy']}，实际 {iv!r}、{g.get('lazy')!r}")
        else:
            problems.append(f"家宽版 {name} 是 {g.get('type')}：只该有选择组和故障转移组")
    if [g[0] for g in got] != [g[0] for g in st["groups"]]:
        problems.append("家宽版的策略组和规则源不一致（组名或顺序）")
    want = {g[0]: g for g in st["groups"]}
    for g in got:
        if g[0] in want and g != want[g[0]]:
            w = want[g[0]]
            problems.append(f"家宽版 {g[0]} 应为 {w[1]}{'（藏起来）' if w[3] else ''}：{','.join(w[2])}，"
                            f"实际 {g[1]}{'（藏起来）' if g[3] else ''}：{','.join(g[2])}")
    graph = {g[0]: g[2] for g in got}
    kinds = {g[0]: g[1] for g in got}
    return problems + _unused_group_problems(graph, kinds) + _home_route_problems(graph, kinds, hs, set(st["filters"].values()))


QX_HOME_PARAMS = {"server-tag-regex", "img-url"}


def _qx_local_nodes(lines: List[str], server: str, edition: str) -> Tuple[List[str], List[str]]:
    """Quantumult X 的 [server_local]（家宽版 2026-12-15 起、简易版 2026-12-22 起只放占位节点）：每行都要有 tag、不重名、
    连本机 1 号端口、不转发 UDP。返回（节点名，问题）。该有哪几个由调用的地方核对。server：“主机,端口”；edition：报错里写的版本名。"""
    host, port = server.split(",")
    local: Dict[str, str] = {}
    problems: List[str] = []
    for line in lines:
        m = re.search(r"(?:^|,)\s*tag\s*=\s*([^,]+)$", line)
        if not m:
            problems.append(f"{edition} [server_local] 有一行没有 tag：{line[:80]}")
            continue
        tag = m.group(1).strip()
        # 审核第 5 轮 E04.1：以前按 tag 存进字典，同名的两行只剩后一行，前面那行写成什么都查不到
        if tag in local:
            problems.append(f"{edition} [server_local] 里 {tag} 写了不止一行")
            continue
        local[tag] = line
    for k, v in local.items():
        if v != f"http={host}:{port}, fast-open=false, udp-relay=false, tag={k}":
            problems.append(f"{edition}占位节点 {k} 应连本机 1 号端口、不转发 UDP（http={host}:{port}, fast-open=false, "
                            f"udp-relay=false, tag={k}），实际 {v[:120]}")
    return list(local), problems


def _qx_subscriptions(s: Dict[str, List[str]], parser: str, edition: str) -> List[str]:
    """Quantumult X 简易版、家宽版的订阅（2026-12-27）：第一条是主机场，开着、不经过解析器；后面的是备用机场，经过解析器（名字后面加标签）；
    解析器是我们的那一个。只查写法；订阅能不能取到、取到几个节点这里查不了。
    审核第 5 轮 E04.2：要有 tag、不重名。审核第 6 轮 F06（2026-12-18）：拆成字段查——第一段是链接，后面每段都要是键=值，
    同一个键不能写两次（写两次 App 用哪一个没核对）。报错只写第几行和 tag，不写链接（私密稿里是真的订阅链接）。"""
    lines = s.get("server_remote", [])
    problems = [] if lines else [f"{edition}没有订阅（[server_remote] 是空的）：按名字筛节点的组都只剩占位节点或写明的成员"]
    if [x for x in s.get("general", []) if x.startswith("resource_parser_url")] != [f"resource_parser_url={parser}"]:
        problems.append(f"{edition} [general] 的 resource_parser_url 应该正好一行，是 {parser}：备用机场的节点名靠它加后缀")
    tags: List[str] = []
    for i, line in enumerate(lines, 1):
        where = f"{edition} [server_remote] 第 {i} 行"
        url, *fields = [x.strip() for x in line.split(",")]
        if not re.fullmatch(r"https?://\S+", url):
            problems.append(f"{where} 的第一段不是 http(s) 链接（这里不显示链接）")
        if any("=" not in x for x in fields):
            problems.append(f"{where} 有一段不是“键=值”")
        kv = [tuple(y.strip() for y in x.split("=", 1)) for x in fields if "=" in x]
        keys = [k for k, _ in kv]
        dup = sorted({k for k in keys if keys.count(k) > 1})
        if dup:
            problems.append(f"{where} 有重复的键 {dup}（重复时 App 用哪一个没核对）")
        d = dict(kv)
        if not d.get("tag"):
            problems.append(f"{where} 没有 tag")
            continue
        tags.append(d["tag"])
        for k, want in (("opt-parser", ("false",) if i == 1 else ("true",)), ("enabled", ("true",) if i == 1 else ("true", "false"))):
            if d.get(k) not in want:
                problems.append(f"{edition}订阅 {d['tag']} 应写 {k}={'、'.join(want)}（实际 {d.get(k)!r}）")
    if len(set(tags)) != len(tags):
        problems.append(f"{edition} [server_remote] 的订阅重名：{tags}")
    return problems


def check_home_qx(text: str, hs: dict) -> List[str]:
    """家宽版 Quantumult X（2026-12-27 重写）：组、筛选和规则源一致（home.for_qx）；只有 static（available 按名字挑不到节点时可能直连），
    参数只有 server-tag-regex、img-url；按名字筛节点的组先写明本地区的占位节点、再写一条筛选，筛选正好也收这一个占位；
    国外默认写明七个地区组，再用一条筛选接全部节点，不收占位（同简易版）；[server_local] 正好是占位节点、连本机 1 号端口、不转发 UDP；
    [task_local] 正好是自动换节点的那一行；Claude、PayPal、OpenAI 碰不到不该去的地区。"""
    qx = hs["qx"]
    s = _sections(text)
    problems: List[str] = _qx_subscriptions(s, hs["parser"], "家宽版")
    local, bad = _qx_local_nodes(s.get("server_local", []), hs["placeholder_server"], "家宽版")
    problems += bad
    if len(s.get("server_local", [])) != len(hs["placeholders"]):
        problems.append(f"家宽版 [server_local] 应该正好 {len(hs['placeholders'])} 行（每个占位节点一行），"
                        f"实际 {len(s.get('server_local', []))} 行")
    if local != hs["placeholders"]:
        problems.append(f"家宽版 [server_local] 应该正好是占位节点 {hs['placeholders']}，实际 {local}")
    got = []
    for i, line in enumerate(s.get("policy", []), 1):
        # 审核第 6 轮 F06：行形状坏了（没有等号）时以前直接抛异常，现在按行报
        if "=" not in line:
            problems.append(f"家宽版 [policy] 第 {i} 行不是“类型=组名, …”：{line[:80]}")
            continue
        kind, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        name = items[0]
        params = [x.split("=", 1) for x in items[1:] if "=" in x]
        explicit = [x for x in items[1:] if "=" not in x]
        first_param = next((i for i, x in enumerate(items[1:]) if "=" in x), len(items) - 1)
        if any("=" not in x for x in items[1 + first_param:]):
            problems.append(f"家宽版 {name}：写明的成员要写在参数前面（官方示例都是这样写的）")
        keys = [k.strip() for k, _ in params]
        extra = set(keys) - QX_HOME_PARAMS
        if extra:
            problems.append(f"家宽版 {name} 写了不该有的参数 {sorted(extra)}")
        if len(keys) != len(set(keys)):
            problems.append(f"家宽版 {name} 有重复的参数（一行只能写一个 server-tag-regex）")
        if kind != "static":
            problems.append(f"家宽版 {name} 是 {kind}：只该有 static（别的类型按名字挑不到节点时可能直连）")
        # Quantumult X 的内置策略写小写（direct、reject）：换成大写再核对，直连检查（_home_route_problems）才认得出来
        mem = [{"direct": "DIRECT", "reject": "REJECT"}.get(x.lower(), x) for x in explicit]
        rx = dict((k.strip(), v.strip()) for k, v in params).get("server-tag-regex")
        if rx is not None:
            problems += _composed_problems(name, rx)
            label = qx["filters"].get(rx)
            if label is None:
                problems.append(f"家宽版 {name} 的筛选不是家宽版的任何一条")
                label = "?"
            try:
                hit = [h for h in local if re.search(rx, h)]
            except re.error:
                hit = None
            own = [x for x in explicit if x in local]
            if hit is not None and hit != own:
                problems.append(f"家宽版 {name} 的筛选收的占位节点应该正好是自己写明的 {own}，实际 {hit}")
            mem.append(label)
        got.append((name, "select" if kind == "static" else kind, mem))
    if [g[0] for g in got] != [g[0] for g in qx["groups"]]:
        problems.append("家宽版的策略组和规则源不一致（组名或顺序）")
    want = {g[0]: g for g in qx["groups"]}
    for g in got:
        if g[0] in want and g != want[g[0]]:
            w = want[g[0]]
            problems.append(f"家宽版 {g[0]} 应为 {w[1]}：{','.join(w[2])}，实际 {g[1]}：{','.join(g[2])}")
    graph = {g[0]: g[2] for g in got}
    kinds = {g[0]: g[1] for g in got}
    if s.get("task_local", []) != [qx["task"]]:
        problems.append(f"家宽版的 [task_local] 应该正好是自动换节点的一行 {qx['task']}，实际 {s.get('task_local')}")
    return problems + _home_route_problems(graph, kinds, hs, set(qx["filters"].values()), {**HOME_FIXED_MEMBERS, "PayPal": HOME_PAYPAL_QX})


def check_qx_switch(text: str, conf: str) -> List[str]:
    """家宽版自动换节点的小脚本（emit_qx.switch_script）。conf：同一次生成的 quantumultx-jiakuan.conf。只改写明了占位节点的那几个组
    （都只放一个地区的节点）；只问圈叉这几样、只改组的选择；除了先不走节点试一次有没有网，不联系任何人。"""
    code = "\n".join(x for x in text.splitlines() if not x.lstrip().startswith("//"))
    m = re.search(r"^const GROUPS = (\[.*\]);$", code, re.M)
    groups = json.loads(m.group(1)) if m else []
    s = _sections(conf)
    # PayPal 不归它管：挂了不换，也不替使用者挑（使用者 2026-12-28：“不换”，docs/06 第 41 项）
    want = [x for x in re.findall(r"^static=([^,]+), [^,]+·无可用节点, server-tag-regex=", "\n".join(s.get("policy", [])), re.M) if x != "PayPal"]
    problems = []
    if groups != want or not want:
        problems.append(f"小脚本管的组应该正好是配置里写明了占位节点的 {want}（没有 PayPal：它不换），实际 {groups}")
    online = [x.split("=", 1)[1] for x in s.get("general", []) if x.startswith("network_check_url=")]
    if re.findall(r"https?://[^\s\"'`]+", code) != online or code.count("$task") != 1 or '{ url: ONLINE, opts: { policy: "direct" } }' not in code:
        problems.append(f"小脚本只该连一个网址，看手机有没有网：{online}")
    asks = re.findall(r'ask\("(\w+)"', code)
    if sorted(set(asks)) != ["get_customized_policy", "get_policy_state", "set_policy_state", "url_latency_benchmark"] or asks.count("set_policy_state") != 1:
        problems.append(f"小脚本只该看组和选择、测节点、改一处选择，实际 {asks}")
    if code.count("sendMessage") != 1 or code.count("$done()") != 1:
        problems.append("小脚本要正好一处 sendMessage、一处 $done()")
    bad = [x for x in ("$httpClient", "$iCloud", "$notify", "eval(", "import(", "Function(") if x in code]
    if bad:
        problems.append(f"小脚本里出现了 {bad}")
    return problems


def _retarget_ok(simple_line: str, home_line: str) -> bool:
    """家宽版的一行规则和简易版的同一行相同，或者只是把 Copilot 改交给“其他 AI”（HOME_RULE_RETARGET）。"""
    if simple_line == home_line:
        return True
    for a, b in HOME_RULE_RETARGET.items():
        if re.sub(r"(?:(?<=,)|(?<==)|(?<=, )|(?<== ))" + re.escape(a) + r"(?=\s*,|\s*$)", b, simple_line) == home_line:
            return True
    return False


def _rules_diff(simple_rules: List[str], home_rules: List[str], where: str) -> List[str]:
    if len(simple_rules) != len(home_rules):
        return [f"家宽版的{where}和简易版的条数不同（{len(home_rules)} / {len(simple_rules)}）：只该把 Copilot 改交给其他 AI"]
    bad = [i for i, (a, b) in enumerate(zip(simple_rules, home_rules)) if not _retarget_ok(a, b)]
    if bad:
        i = bad[0]
        return [f"家宽版的{where}有 {len(bad)} 行和简易版不同（只该把 Copilot 改交给其他 AI），第一处第 {i + 1} 行："
                f"{home_rules[i][:120]}，简易版 {simple_rules[i][:120]}"]
    return []


def check_home_vs_simple(fam: str, home_text: str, simple_text: str) -> List[str]:
    """审核第 1 轮 F05（2026-12-14）：家宽版只换策略组（和占位节点、订阅上的检查间隔），规则、DNS 和其余设置都和简易版相同。
    以前只查“读得进来”，把 claude.ai 改交给别的组、把 UDP 兜底改成直连都查不出来。另有几处固定断言（HOME_FIXED_RULES 等）。"""
    problems: List[str] = []
    if fam == "qx":
        # Quantumult X（2026-12-15）：只差 [policy]、[task_local]（自动换节点，check_home_qx 查）；规则只把 Copilot 改交给其他 AI。
        # [server_local] 的七个占位节点 2026-12-22 起两版一样，只有先后不同（家宽版按 source/home.yaml 的地区先后写），不影响用法
        h, s = _sections(home_text), _sections(simple_text)
        for sec in sorted((set(h) | set(s)) - {"policy", "task_local", "filter_local", "filter_remote"}):
            same = sorted if sec == "server_local" else list
            if same(h.get(sec, [])) != same(s.get(sec, [])):
                problems.append(f"家宽版的 [{sec}] 和简易版不同（家宽版只该换策略组）")
        problems += _rules_diff(s.get("filter_remote", []), h.get("filter_remote", []), " [filter_remote]")
        problems += _rules_diff(s.get("filter_local", []), h.get("filter_local", []), " [filter_local]")
        gen = dict((k.strip(), v.strip()) for k, v in (x.split("=", 1) for x in h.get("general", []) if "=" in x))
        if gen.get("fallback_udp_policy") != "reject":
            problems.append(f"家宽版 [general] 的 fallback_udp_policy 应为 reject（不支持 UDP 的节点不改走直连），实际 {gen.get('fallback_udp_policy')}")
        rules = {",".join(x.strip() for x in ln.split(",")) for ln in h.get("filter_local", [])}
        missing = [r for r in HOME_FIXED_RULES_QX if r not in rules]
        if missing:
            problems.append(f"家宽版缺少这几条规则（或改交给了别的组）：{missing}")
        return problems
    if fam == "loon":
        h, s = _sections(home_text), _sections(simple_text)
        skip = {"Proxy", "Remote Filter", "Proxy Group", "Rule"}
        for sec in sorted((set(h) | set(s)) - skip):
            if sec in ("Remote Rule",):
                problems += _rules_diff(s.get(sec, []), h.get(sec, []), f" [{sec}]")
            elif h.get(sec) != s.get(sec):
                problems.append(f"家宽版的 [{sec}] 和简易版不同（家宽版只该换策略组、筛选和占位节点）")
        problems += _rules_diff(s.get("Rule", []), h.get("Rule", []), " [Rule]")
        rules = set(h.get("Rule", []))
        gen = dict((k.strip(), v.strip()) for k, v in (x.split("=", 1) for x in h.get("General", []) if "=" in x))
        if gen.get("udp-fallback-mode") != "REJECT":
            problems.append(f"家宽版 [General] 的 udp-fallback-mode 应为 REJECT（不支持 UDP 的节点不改走直连），实际 {gen.get('udp-fallback-mode')}")
    else:
        h, s = yaml.safe_load(home_text) or {}, yaml.safe_load(simple_text) or {}
        skip = {"proxy-groups", "proxies", "rules", "proxy-providers"}
        for k in sorted((set(h) | set(s)) - skip):
            if h.get(k) != s.get(k):
                problems.append(f"家宽版的 {k} 和简易版不同（家宽版只该换策略组和占位节点）")
        hp, sp = h.get("proxy-providers") or {}, s.get("proxy-providers") or {}

        def norm(pv):
            pv = json.loads(json.dumps(pv))
            (pv.get("health-check") or {}).pop("interval", None)     # mihomo：订阅上的检查间隔家宽版另定（source/home.yaml）
            return pv
        if {k: norm(v) for k, v in hp.items()} != {k: norm(v) for k, v in sp.items()}:
            problems.append("家宽版的 proxy-providers 和简易版不同（只该差 mihomo 订阅上的检查间隔）")
        problems += _rules_diff(list(s.get("rules") or []), list(h.get("rules") or []), "规则")
        rules = set(h.get("rules") or [])
        if fam == "mihomo":
            dns = h.get("dns") or {}
            if (dns.get("nameserver-policy") or {}).get("+.claude.ai") != dns.get("nameserver") or not dns.get("nameserver"):
                problems.append("家宽版 dns.nameserver-policy 的 +.claude.ai 应交给境外 DNS（和 nameserver 相同）")
    missing = [r for r in HOME_FIXED_RULES if r not in rules]
    if missing:
        problems.append(f"家宽版缺少这几条规则（或改交给了别的组）：{missing}")
    return problems


def simple_spec(model) -> dict:
    """简易版的结构核对要用的名字（verify 只看文本，名字从模型取）。
    2026-12-13 起也带家宽版的（home 一项，见 home_spec）。"""
    from . import home as home_mod
    return {
        "home": home_spec(model),
        "regions": [r["name"] for r in model.regions],
        "other": model.other_region["name"],
        "foreign_default": next(g.name for g in model.groups if g.special == "foreign_default"),
        "mode_names": [f"{r['name']}·{x['suffix']}" for r in model.regions for x in model.project["region_modes"]],
        "dns_group": model.simple["foreign_dns_group"],
        "interval_s": model.simple["health_check_interval_s"],
        "singbox_dns_interval_s": model.simple["singbox_foreign_dns_interval_s"],
        "stash_interval_s": model.simple["stash_group_interval_s"],
        # PayPal 的固定入口（_check_paypal_fixed）
        "paypal_fixed": model.special_entries["paypal_fixed"]["name"],
        "paypal_region": next(r["name"] for r in model.regions if r["id"] == model.special_entries["paypal_fixed"]["region"]),
        "paypal_pinned": model.special_entries["paypal_fixed"].get("pinned_node_name") or "",
        "placeholder_server": f"{home_mod.PLACEHOLDER_SERVER},{home_mod.PLACEHOLDER_PORT}",
        "parser": backup.parser_url(model),
    }


def _check_paypal_fixed(filters: Dict[str, Optional[str]], spec: dict) -> List[str]:
    """PayPal 的固定入口只收美国的家宽、蜂窝、星链（使用者 2026-12-22）。filters：{组名: 这个组在配置里的筛选正则}。
    拿几个写死的名字试（PAYPAL_TAKES、PAYPAL_LEAVES），不和模型算出来的比——以前比的是“和美国组的一样”，要求变了检查也跟着错。
    填了固定节点时只认那一个名字。这里用 Python 的正则试，客户端的正则引擎见 docs/02。
    第 36 轮 D8-14：只删掉筛选时组会收进全部订阅节点。"""
    name, pinned = spec["paypal_fixed"], spec["paypal_pinned"]
    if name not in filters:
        return [f"简易版缺少 {name}"]
    flt = filters[name]
    if not isinstance(flt, str) or not flt:
        return [f"{name} 没有节点筛选：会收进订阅里的全部节点，不只美国家宽"]
    try:
        rx = re.compile(flt)
    except re.error as e:
        return [f"{name} 的节点筛选读不出来：{e}"]
    if pinned:
        if not rx.search(pinned) or any(rx.search(x) for x in PAYPAL_TAKES + PAYPAL_LEAVES if x != pinned):
            return [f"{name} 固定了节点 {pinned!r}，筛选应该只认这个名字"]
        return []
    miss = [x for x in PAYPAL_TAKES if not rx.search(x)]
    extra = [x for x in PAYPAL_LEAVES if rx.search(x)]
    if miss or extra:
        return [f"{name} 的筛选应该只收美国的家宽、蜂窝、星链（使用者 2026-12-22）"
                + (f"，没收 {miss}" if miss else "") + (f"，多收了 {extra}" if extra else "")]
    return []


def _take_placeholders(groups: Dict[str, dict], spec: dict, local: List[str], filters: Dict[str, str], own: bool = False) -> List[str]:
    """Loon、Quantumult X 简易版的占位节点（2026-12-22 使用者定的）：六个地区、其他地区、PayPal 的固定入口各写明一个本地区的占位节点，
    别的组不直接写；筛选不收它们（own：写明了占位的组，筛选正好也收那一个，Quantumult X）。核对完从写明的成员里拿掉，
    后面照“只按节点筛选的组”查。local：配置里写的节点名；filters：{筛选名: 正则}（Quantumult X 的筛选没有名字，用组名）。"""
    from .home import PLACEHOLDER_SUFFIX
    seven = spec["regions"] + [spec["other"]]
    want = {r: r + PLACEHOLDER_SUFFIX for r in seven}
    problems = []
    if local != [want[r] for r in seven]:
        problems.append(f"简易版配置里写的节点应该正好是七个占位节点 {[want[r] for r in seven]}，实际 {local}")
    want[spec["paypal_fixed"]] = spec["paypal_region"] + PLACEHOLDER_SUFFIX
    for name, g in groups.items():
        hold = [x for x in g["members"] if x in local or x.endswith(PLACEHOLDER_SUFFIX)]
        if hold != ([want[name]] if name in want else []):
            problems.append(f"简易版的 {name} 应该" + (f"写明一个占位节点 {want[name]}" if name in want else "没有占位节点") + f"，实际 {hold}")
        g["members"] = [x for x in g["members"] if x not in hold]
    for name, rx in filters.items():
        hit = [x for x in local if re.search(rx, x)]
        if own and name in want:
            if hit != [want[name]]:
                problems.append(f"简易版的筛选 {name} 应该正好也收占位节点 {want[name]}，实际 {hit}")
        elif hit:
            problems.append(f"简易版的筛选 {name} 会挑中占位节点 {hit}")
    return problems


def _simple_common(groups: Dict[str, dict], spec: dict, with_dns: bool) -> List[str]:
    """五端共用的那几条。groups：{组名: {"kind": 类型, "members": [写明的成员], "nodes": 有没有节点筛选}}，
    类型统一成 select / url-test 等（Quantumult X 的 static 记作 select），节点筛选只记有没有。"""
    problems = []
    for name in spec["mode_names"]:
        if name in groups:
            problems.append(f"简易版里不该有完整版的模式组 {name}")
    regions = spec["regions"] + [spec["other"]]
    for name in regions:
        g = groups.get(name)
        if g is None:
            problems.append(f"简易版缺少地区组 {name}")
        elif g["kind"] != "select" or g["members"] or not g["nodes"]:
            problems.append(f"简易版的地区组 {name} 应该是只按节点筛选的选择组（里面直接是节点、不嵌套别的组）")
    fd = groups.get(spec["foreign_default"])
    if fd is None:
        problems.append(f"简易版缺少 {spec['foreign_default']}")
    elif fd["kind"] != "select" or sorted(fd["members"]) != sorted(regions) or not fd["nodes"]:
        problems.append(f"简易版的 {spec['foreign_default']} 应该是选择组：写明的成员正好是七个地区，后面再接全部节点")
    elif fd["members"][0] not in regions:
        problems.append(f"简易版的 {spec['foreign_default']} 第一项应该是一个地区")
    dg = groups.get(spec["dns_group"])
    if with_dns:
        if dg is None:
            problems.append(f"简易版缺少内部组 {spec['dns_group']}（境外 DNS 和规则下载走它）")
        elif dg["kind"] != "url-test" or dg["members"] or not dg["nodes"]:
            problems.append(f"简易版的 {spec['dns_group']} 应该是只按节点筛选的自动测速组")
    elif dg is not None:
        problems.append(f"这个客户端的简易版不该有 {spec['dns_group']}（它的 DNS 不经代理）")
    for name, g in groups.items():
        if g["kind"] != "select" and name != spec["dns_group"]:
            problems.append(f"简易版的 {name} 应该是选择组（简易版不自动换节点），实际是 {g['kind']}")
    # 三个组的成员写死，先后也要对（第一个是默认）；都不能直接收订阅节点（会收进香港节点）
    for name, want, why in (
            (CLAUDE_GROUP, CLAUDE_REGIONS, "不走直连、不走香港，也不放国外默认和其他地区"),
            (OPENAI_GROUP, OPENAI_REGIONS, "组里不放香港节点，所以也没有国外默认；没有直连"),
            (PAYPAL_GROUP, [spec["paypal_fixed"]], "固定美国家宽，只有这一个入口")):
        g = groups.get(name)
        if g is None:
            problems.append(f"简易版缺少 {name} 组")
            continue
        if g["members"] != want:
            problems.append(f"{name} 组的成员应正好是 {want}（使用者 2026-12-22 定的：{why}），实际 {g['members']}")
        if g["nodes"]:
            problems.append(f"{name} 组不该直接收订阅节点（会收进香港节点）")
    return problems


def _check_mihomo_proxy_dns(c: dict, dns_group: str) -> List[str]:
    """第 36 轮 D8-14：默认走代理的组接住的域名（DOMAIN、DOMAIN-SUFFIX 规则），dns.nameserver-policy 里要明写交给境外 DNS
    （和 dns.nameserver 同一组地址），而且写在 geosite: 那几条前面——生成器（emit_mihomo.product_dns_policy）就是这样写的；
    以前把 +.stripe.com 这一条删掉、改成国内 DNS，写盘前的检查都放过。
    “默认走代理”从配置本身看：组的第一个成员一路往下找，落到节点（按节点筛选的组）算走代理，落到 DIRECT、REJECT 不算；
    交给内部组（境外DNS）的那几条（GEO 数据、测速地址的下载）不在这一层，不查。"""
    problems: List[str] = []
    raw = {g["name"]: g for g in c.get("proxy-groups", [])}

    def lands(name: str, seen=()) -> str:
        if name in ("DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"):
            return name
        g = raw.get(name)
        if g is None or name in seen:
            return "?"
        mem = list(g.get("proxies") or [])
        return lands(mem[0], seen + (name,)) if mem else "节点"

    dns = c.get("dns") or {}
    foreign = [str(x) for x in dns.get("nameserver") or []]
    pol = dns.get("nameserver-policy") or {}
    keys = list(pol)
    geo = [i for i, k in enumerate(keys) if str(k).startswith("geosite:")]
    first_geo = geo[0] if geo else len(keys)
    checked = set()
    for r in c.get("rules", []):
        parts = [x.strip() for x in str(r).split(",")]
        if len(parts) < 3 or parts[0] not in ("DOMAIN", "DOMAIN-SUFFIX"):
            continue
        pattern = ("+." + parts[1]) if parts[0] == "DOMAIN-SUFFIX" else parts[1]
        if pattern in checked:          # 同一个写法的第二条规则接不到连接（先写的先生效），DNS 也按先写的那条
            continue
        checked.add(pattern)
        if parts[2] == dns_group or lands(parts[2]) != "节点":
            continue
        if pattern not in pol:
            problems.append(f"{parts[0]},{parts[1]} 交给默认走代理的组 {parts[2]}，dns.nameserver-policy 里却没有 {pattern}（应交给境外 DNS）")
        elif [str(x) for x in (pol[pattern] if isinstance(pol[pattern], list) else [pol[pattern]])] != foreign:
            problems.append(f"dns.nameserver-policy 的 {pattern} 应该交给境外 DNS {foreign}（{parts[2]} 默认走代理），实际 {pol[pattern]}")
        elif keys.index(pattern) > first_geo:
            problems.append(f"dns.nameserver-policy 的 {pattern} 写在了 geosite: 那几条后面（geosite 按书写顺序先比，可能先被国内 DNS 接走）")
    return problems


def check_simple(fam: str, text: str, spec: Optional[dict]) -> List[str]:
    """简易版（2026-10-21，docs/10）的策略组结构：没有完整版的模式组；六个地区和“其他地区”是只按节点筛选的选择组；
    “国外默认”是选择组，写明的成员正好是七个地区、后面再接全部节点；只有 mihomo、sing-box 有内部的自动测速组
    （境外 DNS 和规则下载走它），其余都是选择组。mihomo 另查：内部组藏起来，境外 DNS 地址都经它去问，GEO 数据的下载
    交给它而且前面没有别的规则先接住，订阅上的检查间隔是简易版的间隔；sing-box 另查：境外 DNS 和规则集下载都走它。"""
    if spec is None:
        return ["简易版的结构核对缺少参数（verify.simple_spec(模型)），没法核对"]
    groups: Dict[str, dict] = {}
    problems: List[str] = []
    dns_group = spec["dns_group"]
    if fam == "loon":
        s = _sections(text)
        if not s.get("Remote Proxy"):
            # 家宽版审核第 1 轮 F02 的同一类（2026-12-14 自查）：以前 [Remote Proxy] 整段删掉也是 0 个错误
            problems.append("简易版没有订阅（[Remote Proxy] 是空的）：按节点筛选的组都只剩写明的成员")
        filters = {}
        for line in s.get("Remote Filter", []):
            m = re.fullmatch(r'([^=]+?)\s*=\s*NameRegex,\s*FilterKey\s*=\s*"(.*)"', line)
            if not m:
                problems.append(f"筛选不是 NameRegex 写法：{line[:60]}")
                continue
            filters[m.group(1)] = m.group(2)
        local = {}
        for line in s.get("Proxy", []):
            k, _, v = line.partition("=")
            local[k.strip()] = v.strip()
            if v.strip() != "HTTP," + spec["placeholder_server"]:
                problems.append(f"占位节点 {k.strip()} 应连本机 1 号端口（HTTP,{spec['placeholder_server']}），实际 {v.strip()}")
        for line in s.get("Proxy Group", []):
            name, rest = [x.strip() for x in line.split("=", 1)]
            items = [x.strip() for x in rest.split(",")]
            mem = [x for x in items[1:] if "=" not in x]
            flt = [x for x in mem if x in filters]
            # 先后：写明的组、节点筛选、占位节点。占位要在筛选后面：没点过时用排第一的，平时要是真节点
            rank = [1 if x in filters else 2 if x in local else 0 for x in mem]
            if rank != sorted(rank):
                problems.append(f"组 {name} 的成员应该是 写明的组、节点筛选、占位节点 这个先后，实际 {mem}")
            groups[name] = {"kind": items[0], "members": [x for x in mem if x not in filters], "nodes": bool(flt)}
            if name == spec["paypal_fixed"]:
                problems += _check_paypal_fixed({name: filters[flt[0]] if len(flt) == 1 else None}, spec)
        problems += _take_placeholders(groups, spec, list(local), filters)
        return problems + _simple_common(groups, spec, with_dns=False)
    if fam == "qx":
        kinds = {"static": "select", "available": "fallback", "url-latency-benchmark": "url-test", "dest-hash": "load-balance",
                 "round-robin": "round-robin"}
        s = _sections(text)
        problems += _qx_subscriptions(s, spec["parser"], "简易版")
        local, bad = _qx_local_nodes(s.get("server_local", []), spec["placeholder_server"], "简易版")
        problems += bad
        filters = {}
        for line in s.get("policy", []):
            if "=" not in line:
                continue                          # check_qx 已经按行报了
            kind, rest = line.split("=", 1)
            items = [x.strip() for x in rest.split(",")]
            regex_at = [i for i, x in enumerate(items) if x.startswith("server-tag-regex=")]
            mem = [x for x in items[1:] if "=" not in x]
            if regex_at and any("=" not in x for x in items[regex_at[0]:]):
                problems.append(f"策略 {items[0]} 的 server-tag-regex 应该排在写明的成员后面")
            if regex_at:
                filters[items[0]] = items[regex_at[0]].split("=", 1)[1]
            groups[items[0]] = {"kind": kinds.get(kind.strip(), kind.strip()), "members": mem, "nodes": bool(regex_at)}
        problems += _take_placeholders(groups, spec, local, filters, own=True)
        problems += _check_paypal_fixed(filters, spec)
        return problems + _simple_common(groups, spec, with_dns=False)
    if fam == "stash":
        from .emit_stash import STASH_EXCLUDE_TYPE
        c = yaml.safe_load(text)
        raw = {g["name"]: g for g in c.get("proxy-groups", [])}
        providers = c.get("proxy-providers") or {}
        if not providers:
            problems.append("简易版没有订阅（proxy-providers 是空的）：所有组都只剩占位节点或写明的成员")
        for g in c.get("proxy-groups", []):
            groups[g["name"]] = {"kind": g["type"], "members": list(g.get("proxies") or []),
                                 "nodes": bool((g.get("include-all") or g.get("use")) and g.get("filter"))}
            for u in g.get("use") or []:
                if u not in providers:
                    problems.append(f"组 {g['name']} 引用了不存在的订阅 {u}")
            # 使用者 2026-12-13 选 ②（docs/00）：直接用订阅的组按类型排除直连类型的条目（名字像地区的 direct 条目选到就是直连）；
            # 写明了 DIRECT 的组不能写（组级 exclude-type 对写明的成员也生效，会把 DIRECT 这个选项排掉）。
            # 按 | 拆开、不分大小写比（文档“策略组”：完整协议名、大小写不敏感）
            et = g.get("exclude-type")
            pulls = bool(g.get("include-all") or g.get("include-all-providers") or g.get("use") or g.get("use-url"))
            if pulls:
                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(
                        x.lower() for x in STASH_EXCLUDE_TYPE.split("|")):
                    problems.append(f"组 {g['name']} 直接用订阅，应该写 exclude-type: {STASH_EXCLUDE_TYPE}（订阅里直连类型的条目不进组），实际 {et!r}")
            elif et is not None:
                problems.append(f"组 {g['name']} 不直接用订阅，不该写 exclude-type（写明的 DIRECT 也会被排掉）")
            if "DIRECT" in (g.get("proxies") or []) and et is not None:
                problems.append(f"组 {g['name']} 写明了 DIRECT，又写了 exclude-type：DIRECT 这个选项会被排掉")
        problems += _check_paypal_fixed({name: g.get("filter") for name, g in raw.items()}, spec)
        for g in c.get("proxy-groups", []):
            # Stash 默认每 600 秒给组里的代理测一次延迟（select 组也测，R20-F01）；简易版每个组都写规则源定的间隔
            # （simple.stash_group_interval_s，2026-10-31 起是 3600：每小时刷新显示的延迟）
            iv = g.get("interval")
            if not isinstance(iv, int) or isinstance(iv, bool) or iv != spec["stash_interval_s"]:
                problems.append(f"组 {g['name']} 应该写 interval: {spec['stash_interval_s']}（不写时 Stash 默认每 600 秒测一次延迟），实际 {iv!r}")
        return problems + _simple_common(groups, spec, with_dns=False)
    if fam == "mihomo":
        c = yaml.safe_load(text)
        for g in c.get("proxy-groups", []):
            groups[g["name"]] = {"kind": g["type"], "members": list(g.get("proxies") or []),
                                 "nodes": bool(g.get("include-all-providers") and g.get("filter"))}
            if g.get("filter") and g.get("empty-fallback") != "REJECT" and not g.get("proxies"):
                problems.append(f"组 {g['name']} 只按节点筛选，筛选为空时应该拒绝（empty-fallback: REJECT），不能悄悄直连")
            # 使用者 2026-12-13 选的待决第 31 项 ②（docs/00）：直接用订阅的组在组上也按类型排除（FlClash“自定义配置”入口会丢掉
            # 订阅上那一层）。组上这一层对组装后的全部成员生效，写明的 DIRECT、REJECT 也会被排掉，所以写了它们的组不能写；
            # 不直接用订阅的组也不该写。按 | 拆开、不分大小写比，不去空格（v1.19.31 adapter/outboundgroup/groupbase.go 的
            # NewGroupBase、GetProxies：strings.Split、strings.EqualFold 和 p.Type().String() 比）
            et = g.get("exclude-type")
            pulls = bool(g.get("include-all") or g.get("include-all-providers") or g.get("include-all-proxies") or g.get("use"))
            if pulls:
                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):
                    problems.append(f"组 {g['name']} 直接用订阅，应该在组上也写 exclude-type: \"{MIHOMO_EXCLUDE_TYPES}\""
                                    f"（FlClash 用“自定义配置”导入时订阅上那一层会丢），实际 {et!r}")
            elif et is not None:
                problems.append(f"组 {g['name']} 不直接用订阅，不该写 exclude-type（写明的 DIRECT、REJECT 也会被排掉）")
            listed = [x for x in (g.get("proxies") or []) if str(x).upper() in ("DIRECT", "REJECT")]
            if listed and et is not None:
                problems.append(f"组 {g['name']} 写明了 {listed}，又写了 exclude-type：这些选项会被排掉")
        dg = next((g for g in c.get("proxy-groups", []) if g["name"] == dns_group), None)
        if dg is not None:
            if not dg.get("hidden"):
                problems.append(f"{dns_group} 是内部组，应该藏起来（hidden: true）")
            if dg.get("interval") != spec["interval_s"]:
                problems.append(f"{dns_group} 的检查间隔应该是 {spec['interval_s']} 秒，实际 {dg.get('interval')}")
        dns = c.get("dns") or {}
        foreign = [str(x) for x in dns.get("nameserver") or []]
        if not foreign or any(not x.endswith("#" + dns_group) for x in foreign):
            problems.append(f"dns.nameserver 的每个地址都应该写成“地址#{dns_group}”（经内部组去问，不跟着国外默认）：{foreign}")
        bare = {x.split("#", 1)[0] for x in foreign}
        for where, server in _mihomo_dns_servers(dns):
            if server.split("#", 1)[0] in bare and not server.endswith("#" + dns_group):
                problems.append(f"dns.{where} 用了境外 DNS {server}，没有写成经 {dns_group} 去问")
        rules = [[x.strip() for x in r.split(",")] for r in c.get("rules", [])]
        for url in (c.get("geox-url") or {}).values():
            host = str(url).split("://", 1)[-1].split("/", 1)[0]
            at = [i for i, r in enumerate(rules) if r[:3] == ["DOMAIN", host, dns_group]]
            if not at:
                problems.append(f"GEO 数据的下载主机 {host} 没有交给 {dns_group}（会跟着国外默认里手选的节点）")
                continue
            for r in rules[:at[0]]:
                if len(r) > 2 and ((r[0] == "DOMAIN" and r[1] == host) or
                                   (r[0] == "DOMAIN-SUFFIX" and (host == r[1] or host.endswith("." + r[1])))):
                    problems.append(f"GEO 数据的下载主机 {host} 先被 {','.join(r)} 接住了，交给 {dns_group} 的那条不起作用")
        for name, pv in (c.get("proxy-providers") or {}).items():
            hc = pv.get("health-check") or {}
            if hc.get("enable") and hc.get("interval") != spec["interval_s"]:
                problems.append(f"订阅 {name} 的健康检查间隔应该是简易版的 {spec['interval_s']} 秒（mihomo 按订阅上的间隔检查）")
        # 第 36 轮 D8-14：以前把整个 proxy-providers 删掉也是 0 个错误（遍历空表等于没查）
        if not c.get("proxy-providers"):
            problems.append("简易版没有订阅（proxy-providers 是空的）：所有按节点筛选的组都是空的")
        problems += _check_paypal_fixed({g["name"]: g.get("filter") for g in c.get("proxy-groups", [])}, spec)
        problems += _check_mihomo_proxy_dns(c, dns_group)
        return problems + _simple_common(groups, spec, with_dns=True)
    if fam == "singbox":
        c = json.loads(text)
        tags = {o["tag"] for o in c.get("outbounds", []) if o.get("type") in ("selector", "urltest")}
        for o in c.get("outbounds", []):
            if o.get("type") not in ("selector", "urltest"):
                continue
            members = list(o.get("outbounds") or [])
            explicit = [x for x in members if x in tags or x == "DIRECT"]
            nodes = [x for x in members if x not in explicit]
            if explicit and nodes and members[:len(explicit)] != explicit:
                problems.append(f"组 {o['tag']} 的节点应该排在写明的成员后面")
            if explicit and o.get("type") == "selector" and o.get("default") != members[0]:
                problems.append(f"组 {o['tag']} 首次导入时应该选中第一项 {members[0]}")
            groups[o["tag"]] = {"kind": {"selector": "select", "urltest": "url-test"}[o["type"]], "members": explicit,
                                "nodes": bool(nodes)}
            if o["tag"] == dns_group and _duration_s(o.get("interval") or "") != spec["singbox_dns_interval_s"]:
                problems.append(f"{dns_group} 的检查间隔应该是 {spec['singbox_dns_interval_s']} 秒，实际 {o.get('interval')}")
        # 国外默认没有节点时只剩七个地区，也算对（模板里本来就没有节点）
        fd = groups.get(spec["foreign_default"])
        if fd is not None and not fd["nodes"]:
            fd["nodes"] = True
        for sv in c.get("dns", {}).get("servers", []):
            if sv.get("detour") and sv["detour"] != dns_group:
                problems.append(f"DNS 服务器 {sv.get('tag')} 经 {sv['detour']} 去问，简易版应该经 {dns_group}")
        if not any(sv.get("detour") == dns_group for sv in c.get("dns", {}).get("servers", [])):
            problems.append(f"简易版里没有经 {dns_group} 去问的 DNS 服务器")
        for hc in c.get("http_clients", []):
            if hc.get("detour") != dns_group:
                problems.append(f"http_clients 的 {hc.get('tag')} 经 {hc.get('detour')} 下载，简易版应该经 {dns_group}")
        for rs in c.get("route", {}).get("rule_set", []):
            if rs.get("type") == "remote" and rs.get("download_detour") not in (None, dns_group):
                problems.append(f"规则集 {rs.get('tag')} 经 {rs['download_detour']} 下载，简易版应该经 {dns_group}")
        return problems + _simple_common(groups, spec, with_dns=True)
    raise ValueError(fam)


STASH_SUB_OVERRIDE = "stash-simple-subscription.stoverride"


def check_stash_override(text: str, configs: Dict[str, str]) -> List[str]:
    """Stash 简易版换订阅用的覆写（2026-12-13，emit_stash.build_sub_override）。公开文件，所以：
      不能有任何网址（订阅只在 App 的参数表单里填）；只有展示字段、参数声明和 proxy-providers 一项；
      参数只有一个：必填的输入框 sub_url；proxy-providers 只把“订阅1”的 url 换成 '${args.sub_url}'（加引号，文档建议）；
      configs：这次生成的 Stash 简易版（{文件名: 内容}），“订阅1”要在每一份的 proxy-providers 里（不然覆写加出一个新订阅、原来的占位还在）。"""
    from .emit_stash import SUB_OVERRIDE_ARG
    problems: List[str] = []
    if "://" in text:
        problems.append("覆写里出现了网址：这份是公开文件，订阅只能在 App 的参数里填")
    try:
        c = yaml.safe_load(text)
    except yaml.YAMLError as e:
        return problems + [f"覆写读不出来：{e}"]
    if not isinstance(c, dict):
        return problems + ["覆写应该是一个 YAML 字典"]
    extra = set(c) - {"name", "desc", "arguments-version", "arguments", "proxy-providers"}
    if extra:
        problems.append(f"覆写里不该有别的字段（会改到配置的其他部分）：{sorted(extra)}")
    if c.get("arguments-version") != 1 or isinstance(c.get("arguments-version"), bool):
        problems.append("覆写应该写 arguments-version: 1（文档“覆写参数”）")
    args = c.get("arguments")
    a = args.get(SUB_OVERRIDE_ARG) if isinstance(args, dict) else None
    if not isinstance(args, dict) or list(args) != [SUB_OVERRIDE_ARG] or not isinstance(a, dict) \
            or a.get("type") != "input" or a.get("required") is not True or not a.get("title") \
            or "default" in a or a.get("value-type", "string") != "string":
        problems.append(f"覆写的参数应该只有一个：必填、没有默认值的文字输入框 {SUB_OVERRIDE_ARG}")
    want = {"订阅1": {"url": "${args." + SUB_OVERRIDE_ARG + "}"}}
    if c.get("proxy-providers") != want:
        problems.append(f"覆写的 proxy-providers 应该正好是 {want}（只换“订阅1”的 url）")
    if f"    url: '${{args.{SUB_OVERRIDE_ARG}}}'\n" not in text:
        problems.append("覆写里引用参数的那一行应该加单引号（文档：引用写在 YAML 字符串里，建议加引号）")
    for rel, cfg in sorted(configs.items()):
        if "订阅1" not in ((yaml.safe_load(cfg) or {}).get("proxy-providers") or {}):
            problems.append(f"{rel} 里没有“订阅1”：覆写会另加一个订阅，原来的占位还在")
    return problems


# 盖在机场配置上的 Stash 覆写（2026-12-22，emit_stash.build_on_airport）→ 同一版的完整配置
STASH_ON_AIRPORT = {"stash-jiakuan.stoverride": "stash/stash-jiakuan.yaml", "stash-simple.stoverride": "stash/stash-simple.yaml",
                    "stash-jiakuan-2.stoverride": "stash/stash-jiakuan.yaml", "stash-simple-2.stoverride": "stash/stash-simple.yaml"}
STASH_ON_AIRPORT_KEYS = ["name", "desc", "mode", "log-level", "dns", "proxies", "proxy-groups", "rules"]
STASH_TWO_KEYS = ["name", "desc", "arguments-version", "arguments", "proxy-providers", "rule-providers", "http", "script-providers", *STASH_ON_AIRPORT_KEYS[2:]]
STASH_ON_AIRPORT_DNS = ["follow-rule", "ipv6", "nameserver-policy", "fake-ip-filter"]
STASH_REPLACED = ["proxy-groups: #!replace", "rules: #!replace"]
STASH_CLAUDE_DNS = ["https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"]      # 归 Claude 的网址只问国外的


def _check_two_airports(c: dict) -> List[str]:
    """两个机场的那份多出来的几段：备用机场的假地址由脚本接住，真的链接只在参数里——所以公开的文件里没有链接，也不会拿它去连别的地方。"""
    args, subs, http, scripts = c["arguments"], c["proxy-providers"], c["http"], c["script-providers"]
    problems = []
    if c["arguments-version"] != 1 or list(args) != ["backup_url", "backup_name", "backup_dns"] \
            or any(a.get("type") != "input" or a.get("required") is not True for a in args.values()) or "default" in args["backup_url"]:
        problems.append("两个机场的覆写应该正好有三个必填的参数：backup_url（没有默认值）、backup_name、backup_dns")
    sub = subs.get("备用机场") or {}
    if list(subs) != ["备用机场"] or set(sub) != {"url", "path", "interval", "benchmark-url", "benchmark-timeout"} or sub["path"] != "./providers/backup-airport.yaml":
        problems.append("两个机场的覆写只该加“备用机场”这一个订阅，只写地址、存在哪里、更新间隔和测速两项")
    if c["rule-providers"] != {"backup-airport-domains": {"behavior": "domain", "format": "text", "url": "http://example.com/backup-airport-domains.txt",
                                                          "path": "./rules/backup-airport-domains.txt", "interval": 3600}}:
        problems.append("两个机场的覆写只该加一个规则集：备用机场节点的域名（backup-airport-domains，由脚本交出来）")
    hook = (http.get("script") or [{}])[0]
    if sub.get("url") != "http://example.com/backup-airport.yaml" or http.get("force-http-engine") != ["example.com:80"] \
            or hook.get("match") != r"^http://example\.com/backup-airport" or hook.get("type") != "request":
        problems.append("备用机场的地址应该是 example.com 上的假地址，正好由脚本在请求发出去以前接住")
    if list(http) != ["force-http-engine", "script"] or len(http["script"]) != 1 or list(scripts) != [hook.get("name")] \
            or set(scripts[hook["name"]]) != {"interval", "payload"} or "${" in scripts[hook["name"]]["payload"] \
            or hook.get("argument") != '{"url":${args.backup_url|json},"name":${args.backup_name|json},"dns":${args.backup_dns|json}}':
        problems.append("改名的脚本应该正好一个，写在覆写里，链接、名字、DNS 从参数来（|json：写成带引号的文字）")
    elif f'const usual = "{args.get("backup_dns", {}).get("default")}";' not in scripts[hook["name"]]["payload"]:
        problems.append("脚本拿来判断“DNS 填没填”的地址，应该和参数 backup_dns 的默认值一样")
    return problems


def check_stash_on_airport(text: str, twin: str, two: bool = False) -> List[str]:
    """覆写和同一版的完整配置（按 check_stash、check_home_stash、check_simple 查过）说的是同一件事；只写说好的几项——
    多写一项就可能盖掉机场查节点用的 DNS、hosts。要真实地址的名单不能整个换掉（机场的节点可能靠它才查得到地址），所以多一条：
    归 Claude 的网址都指定国外 DNS。整个换掉的正好是这些网址、策略组、规则：少写一处，机场写的就接在我们的后面。
    two：两个机场同时开用的那一份，多出备用机场的参数、订阅和改名的脚本，别的一个字都不差。"""
    try:
        c, y = yaml.safe_load(text), yaml.safe_load(twin)
    except yaml.YAMLError as e:
        return [f"覆写读不出来：{e}"]
    keys = STASH_TWO_KEYS if two else STASH_ON_AIRPORT_KEYS
    if not isinstance(c, dict) or list(c) != keys:
        return [f"覆写应该正好写这几项 {keys}（别的会改到机场的配置），实际 {list(c) if isinstance(c, dict) else c}"]
    problems = _check_two_airports(c) if two else []
    if list(c["dns"]) != STASH_ON_AIRPORT_DNS:
        problems.append(f"覆写的 dns 只该写 {STASH_ON_AIRPORT_DNS}（机场的 DNS 服务器要原样留着，查节点靠它们），实际 {list(c['dns'])}")
    claude = {}
    for kind, value, target in (x.split(",")[:3] for x in y["rules"] if x.startswith(("DOMAIN,", "DOMAIN-SUFFIX,"))):
        if target == CLAUDE_GROUP:      # 按后缀的写两行：文档说不带通配的更优先，机场写了不带通配的一行时，只写通配的盖不住
            claude.update(dict.fromkeys((["+." + value] if kind == "DOMAIN-SUFFIX" else []) + [value], STASH_CLAUDE_DNS))
    marked = [ln.replace("'", "") for ln in text.splitlines() if "#!" in ln]
    if marked != [f"    {name}: #!replace" for name in claude] + STASH_REPLACED:
        problems.append("覆写里整个换掉的应该正好是归 Claude 的每个网址（dns.nameserver-policy）、proxy-groups、rules"
                        f"（文档“覆写文件”：没写 #!replace 的数组会插在机场的前面，机场写的还留着），实际 {len(marked)} 处：{marked[:2]} … {marked[-3:]}")
    want_dns = {**y["dns"], "nameserver-policy": {**y["dns"]["nameserver-policy"], **claude}}
    if two:         # 备用机场的节点域名：给真实地址、问参数里填的 DNS（主机场的可能只认自己的节点）；默认是普通的国内 DNS
        want_dns["nameserver-policy"]["rule-set:backup-airport-domains"] = "${args.backup_dns}"
        if c["arguments"].get("backup_dns", {}).get("default") != y["dns"]["proxy-server-nameserver"][0]:
            problems.append(f"参数 backup_dns 的默认值应该是 {y['dns']['proxy-server-nameserver'][0]}（和同一版的完整配置查节点用的一样）")
        want_dns["fake-ip-filter"] = ["rule-set:backup-airport-domains", *y["dns"]["fake-ip-filter"]]
    for key in STASH_ON_AIRPORT_DNS:
        if c["dns"].get(key) != want_dns[key]:
            problems.append(f"覆写的 dns.{key} 和同一版的完整配置不同" + ("（另外只该把归 Claude 的网址都指定国外 DNS）" if key == "nameserver-policy" else ""))
    for key in ("mode", "log-level", "proxies", "rules"):
        if c[key] != y[key]:
            problems.append(f"覆写的 {key} 和同一版的完整配置不同")
    want = [{("include-all" if k == "use" else k): (True if k == "use" else v) for k, v in g.items()} for g in y["proxy-groups"]]
    if [g.get("name") for g in c["proxy-groups"]] != [g["name"] for g in want]:
        problems.append("覆写的策略组（组名、先后）和同一版的完整配置不同")
    else:
        problems += [f"覆写里 {w['name']} 和同一版的完整配置不同（只该把 use 换成 include-all）" for g, w in zip(c["proxy-groups"], want) if g != w]
    return problems


# FlClash 的扩展脚本（2026-12-22，emit_flclash.py）→ 同一版的 YAML。YAML 按上面的全部要求查过，脚本只要和它对得上
FLCLASH_SCRIPTS = {"flclash-jiakuan.js": "mihomo/mihomo-jiakuan-profile.yaml", "flclash-simple.js": "mihomo/mihomo-simple-profile.yaml"}
FLCLASH_FILL_PAGE = "flclash-fill.html"
FLCLASH_DATA_KEYS = {"head", "sniffer", "dns", "dnsServers", "dnsPolicy", "regions", "anyNode", "tiers", "placeholders", "backup", "groups", "rules"}
# 拿这些名字试每个组挑出哪些节点：每个地区每一档、别的写法、中转（名字说不清落地）、别的地区、提示行
FLCLASH_SAMPLE = [f"{r} {t}0{i}" for r in ("香港", "台湾", "日本", "新加坡", "韩国", "美国", "英国")
                  for i, t in enumerate(("", "家宽 ", "蜂窝 ", "星链 "), 1)] + [
    "Hong Kong 05", "US 06", "JP-07 家寬", "🇸🇬 08", "台灣 蜂窩 09", "Los Angeles 10", "香港→日本 11", "日本中转 家宽 12", "美国 家宽 星链 13",
    "Germany 14", "澳大利亚 家宽 15", "台湾 住宅 16", "US 住宅 17", "剩余流量：10 GB", "套餐到期：2026-12-31", "官网 example", "自动选择"]


def flclash_data(text: str) -> dict:
    """脚本里的数据：const DATA = {…}; 去掉整行的 // 注释就是 JSON。读不出来抛 ValueError。"""
    m = re.search(r"^const DATA = (\{\n.*?^\});$", text, re.S | re.M)
    if not m:
        raise ValueError("找不到 const DATA = {…}")
    return json.loads("\n".join(x for x in m.group(1).split("\n") if not x.lstrip().startswith("//")))


def _flclash_picker(data: dict, names: List[str]):
    """脚本里按名字挑节点的那一步（flclash_script.js 的 picker），照它的说明另写一份：{挑法} → 挑中的名字。"""
    wide = {k: {n for n in names if re.search("(?i)" + v["wide"], n)} for k, v in data["regions"].items()}
    sure = {k: {n for n in names if re.search("(?i)" + v["sure"], n)} if "sure" in v else wide[k] for k, v in data["regions"].items()}
    anyone = {n for n in names if re.search("(?i)" + data["anyNode"], n)}
    tier = {n: next((t for t, words in reversed(data["tiers"]) if any(w in n for w in words)), "normal") for n in names}

    def pick(want: dict) -> List[str]:
        if want.get("all"):
            return [n for n in names if n in anyone]
        r = want["region"]
        good = sure[r] if want.get("sure") else wide[r] - (sure[r] if want.get("sure") is False else set())
        return [n for n in names if n in good and want.get("tier") in (None, tier[n]) and not (want.get("home") and tier[n] == "normal")]
    return pick


def _mihomo_members(g: dict, names: List[str]) -> List[str]:
    """YAML 里的一个组在 mihomo 里的成员：写明的，加上几条筛选从订阅里挑的；两种都有、筛选又不止一条时按筛选整体重排（见 _mihomo_effective）。"""
    own, parts = list(g.get("proxies") or []), [re.compile(x) for x in str(g.get("filter") or "").split("`") if x]
    picked = list(dict.fromkeys(n for rx in parts for n in names if rx.search(n)))
    if own and len(parts) > 1:
        both = own + picked
        return list(dict.fromkeys([x for rx in parts for x in both if rx.search(x)] + own))
    return own + picked


def check_flclash(text: str, twin: str) -> List[str]:
    """FlClash 的扩展脚本里的数据和同一版 YAML 说的是同一件事：顶层设置、嗅探、查网站的 DNS（连先后）、规则（补上 UDP 拒绝规则以后）、
    占位节点、每个组的类型和参数，拿一批名字试时每个组挑出的节点和先后。做事的部分（main）由 tests/test_flclash.py 真跑。"""
    try:
        d = flclash_data(text)
    except ValueError as e:
        return [f"脚本里的数据读不出来：{e}"]
    if set(d) != FLCLASH_DATA_KEYS:
        return [f"脚本里的数据应该正好有 {sorted(FLCLASH_DATA_KEYS)}，实际 {sorted(d)}"]
    y = yaml.safe_load(twin)
    problems = [] if "\nfunction main(config) {" in text else ["脚本没有 main(config)（FlClash 只调用它）"]
    for name, value in (("备用机场链接", '""'), ("备用机场名字", '"备用"'), ("主机场名字", '""'), ("备用机场DNS", '""'), ("备用机场hosts", "``")):
        if len(re.findall(rf"^const {name} = {value};", text, re.M)) != 1 or text.count(f"const {name} = ") != 1:
            problems.append(f"脚本开头要正好有一行 const {name} = {value};（由使用者自己在设备上填，公开的脚本里不能带链接）")
    sub = {k: v for k, v in next(iter(y["proxy-providers"].values())).items() if k not in ("url", "path")}
    if d["backup"] != {"name": "备用机场", "provider": sub}:
        problems.append("脚本里备用机场的参数和同一版 YAML 里订阅的不同")
    head = {k: v for k, v in y.items() if k not in ("dns", "sniffer", "proxies", "proxy-groups", "proxy-providers", "rules")}
    servers = d["dnsServers"]
    dns = {**d["dns"], "nameserver-policy": {k: servers.get(v) for k, v in d["dnsPolicy"]}}
    rules, no_nodes = [], _without_nodes(y)
    for r in d["rules"]:
        rules.append(r)
        parts = r.split(",")
        cond, target = (parts[:-2], parts[-2]) if parts[-1] == "no-resolve" else (parts[:-1], parts[-1])
        if parts[0] != "MATCH" and target not in no_nodes:
            rules.append(f"AND,((NETWORK,UDP),({','.join(cond + ['no-resolve'] * (parts[-1] == 'no-resolve'))})),REJECT")
    for what, got, want in (("顶层设置", d["head"], head), ("sniffer", d["sniffer"], y.get("sniffer")), ("dns", dns, y.get("dns")),
                            ("nameserver-policy 的先后", list(dns["nameserver-policy"]), list(y["dns"].get("nameserver-policy") or {})),
                            ("规则", rules, y.get("rules")), ("占位节点", d["placeholders"], y.get("proxies") or [])):
        if got != want:
            problems.append(f"脚本的{what}和同一版的 YAML 不同")
    groups = {g["name"]: g for g in y.get("proxy-groups") or []}
    if [g["name"] for g in d["groups"]] != list(groups):
        return problems + ["脚本的策略组（组名、先后）和同一版的 YAML 不同"]
    skip = {"proxies", "include-all-providers", "filter", "empty-fallback", "exclude-type"}
    pick = _flclash_picker(d, FLCLASH_SAMPLE)
    for g in d["groups"]:
        w = groups[g["name"]]
        if {k: v for k, v in g.items() if k not in skip} != {k: v for k, v in w.items() if k not in skip}:
            problems.append(f"脚本里 {g['name']} 的类型或参数和同一版的 YAML 不同")
        got = list(dict.fromkeys(x for m in g["proxies"] for x in ([m] if isinstance(m, str) else pick(m))))
        want = _mihomo_members(w, FLCLASH_SAMPLE)
        if got != want:
            diff = next((a, b) for a, b in itertools.zip_longest(got, want) if a != b)
            problems.append(f"脚本里 {g['name']} 挑出来的节点和同一版的 YAML 不同：脚本是 {diff[0]}，YAML 是 {diff[1]}")
    return problems


def check_fill_page(text: str, scripts: List[str]) -> List[str]:
    """填脚本开头那几行的小网页（emit_flclash.fill_page）：使用者会把订阅链接填进去，所以页面自己写明禁止联网，代码里也没有联网、保存的东西；
    认的那几行和两份脚本里的一样多。"""
    problems = []
    if text.count("""<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'">""") != 1:
        problems.append("网页要写明禁止联网（Content-Security-Policy）")
    bad = [x for x in ("://", "fetch(", "XMLHttpRequest", "WebSocket", "sendBeacon", "Storage", "cookie", "src=", "<form", "eval(", "import(") if x in text]
    if bad:
        problems.append(f"网页只该在本机改文字，出现了 {bad}")
    m = re.search(r"^const FIELDS = (\[.*\]);$", text, re.M)
    fields = json.loads(m.group(1)) if m else []
    if not scripts or any(re.findall(r"^const (\S+) = [\"`]", x, re.M) != fields for x in scripts):
        problems.append(f"网页认的那几行 {fields} 和脚本开头要填的不一样")
    return problems


def check_backup(rel: str, text: str) -> List[str]:
    """两个机场同时开时给 Loon、Quantumult X 的节点名加后缀用的文件（backup.py）：解析器只下载使用者自己那条订阅的链接、验证书，
    不写死任何网址，两种 App 填的名字都读；两个插件都只有一个参数（主机场的空着，备用机场的默认“备用”）、一条脚本，指向这次生成的解析器。"""
    from . import backup
    if rel == backup.PARSER_REL:
        code = "\n".join(x for x in text.splitlines() if not x.startswith("//"))          # 开头的说明里有网址
        bad = [x for x in ("http://", "https://", "fetch", "$task", "$prefs", "$notif", "eval", "import(") if x in code]
        out = [f"解析器只该改文字、再下载一次同一个订阅，出现了 {bad}"] if bad else []
        if code.count("$httpClient") != 1 or code.count("{ url: $resourceUrl, timeout: 10000, insecure: false, ") != 1:
            out.append("解析器只能下载一样东西：使用者自己那条订阅的链接（$resourceUrl），并且要验证书（insecure: false）")
        return out + [f"解析器里没有 {x}" for x in ("$done(", "$argument", "$resource.tag") if x not in code]
    if rel in backup.PLUGIN_RELS.values():
        suffix = backup.SUFFIX[next(k for k, v in backup.PLUGIN_RELS.items() if v == rel)]
        lines = [x for x in text.splitlines() if x and not x.startswith("#")]
        want = [r"\[Argument\]", f'name = input,"{suffix}",tag=[^,]+,desc=[^,]+', r"\[Script\]",
                rf"generic script-path=https://\S+/dist/{re.escape(backup.PARSER_REL)},tag=[^,]+,timeout=30,argument=\[\{{name\}}\]"]
        if "#!type=parser\n" in text and len(lines) == len(want) and all(map(re.fullmatch, want, lines)):
            return []
        return [f"Loon 插件应该是解析器类型（#!type=parser），只有一个参数 name（没填时是“{suffix}”）、一条脚本，指向 {backup.PARSER_REL}"]
    return ["认不出这是哪个文件"]


# 家宽版、简易版里筛选节点名的正则最多多长：一条、一份配置合计（每个组各算一条）。合计的上限是真机试出来的（2026-12-27，docs/08
# 第 44 轮）：iPhone 上的 Stash 5.1.1，9 条合计 83,151 个字的起得来，41 条合计 380,961 个字的一开就“收到系统内存告警”。
# Loon、圈叉同样跑在 iPhone 上，用同一个上限；mihomo 跑在电脑和安卓上，只管每一条。dist/private/ 的不管：里面多了你在 local.yaml
# 里自己加的词和指定的节点
MAX_FILTER, MAX_FILTERS = 4500, 80000


def written_filters(text: str) -> List[str]:
    """一份配置里写着的节点筛选，一个组一条（YAML 的锚点每引用一次算一条，mihomo 用反引号连着写的几条拆开算）。"""
    out = re.findall(r'^\S+ = NameRegex, FilterKey = "(.+)"$', text, re.M) + re.findall(r"^[a-z].*?, server-tag-regex=([^,\n]+)", text, re.M)
    named: Dict[str, str] = {}
    for v in re.findall(r"^\s+filter: (.+)$", text, re.M):
        mark, name, rest = re.match(r"(?:([&*])(\S+)\s*)?(.*)", v).groups()
        if mark == "&":
            named[name] = rest
        out += (named.get(name, "") if mark == "*" else rest).strip("'\"").split("`")
    return out


def check_filter_size(text: str, phone: bool = True) -> List[str]:
    """phone：跑在 iPhone 上的（Loon、圈叉、Stash），另外管合计。"""
    sizes = [len(x) for x in written_filters(text)]
    out = [f"有一条节点筛选 {max(sizes)} 个字，超过 {MAX_FILTER}"] if sizes and max(sizes) > MAX_FILTER else []
    if phone and sum(sizes) > MAX_FILTERS:
        out.append(f"{len(sizes)} 条节点筛选合计 {sum(sizes)} 个字，超过 {MAX_FILTERS}：iPhone 上可能内存不够、起不来")
    return out


def check_outputs(files: Dict[str, str], own: Optional[dict] = None, spec: Optional[dict] = None) -> List[str]:
    """files：{相对路径: 内容}。按文件名判断格式（CONFIG_NAME），返回“文件：问题”列表。
    own：这次生成的自有远程规则文件（own_files 的返回值）；给了才检查配置里对它们的引用。
    spec：简易版的结构核对要用的名字（simple_spec 的返回值）；有简易版的文件而没给它时算错，不跳过。
    后缀是 .conf / .yaml / .json 而文件名认不出的算错（manifest.json 除外），不再悄悄跳过。"""
    out: List[str] = []
    for rel, text in sorted(files.items()):
        base = rel.rsplit("/", 1)[-1]
        kind = config_kind(base)
        if rel.startswith("backup/"):
            out += [f"{rel}：{p}" for p in check_backup(rel, text)]
            continue
        if ("-simple" in base or "-jiakuan" in base) and not rel.startswith("private/"):
            out += [f"{rel}：{p}" for p in check_filter_size(text, phone=not base.startswith("mihomo"))]
        if base in STASH_ON_AIRPORT:
            twin = files.get(STASH_ON_AIRPORT[base])
            out += ([f"{rel}：{p}" for p in check_stash_on_airport(text, twin, base.endswith("-2.stoverride"))] if twin is not None
                    else [f"{rel}：这次没有生成 {STASH_ON_AIRPORT[base]}，覆写没法核对"])
            continue
        if base.endswith(".stoverride"):
            if base != STASH_SUB_OVERRIDE:
                out.append(f"{rel}：认不出这是哪个覆写（只有 {'、'.join([STASH_SUB_OVERRIDE, *STASH_ON_AIRPORT])}），没有核对")
                continue
            sims = {r: t for r, t in files.items() if config_kind(r.rsplit("/", 1)[-1]) in (("stash", True, False), ("stash", True, True))}
            if not sims:
                out.append(f"{rel}：这次没有生成 Stash 简易版，覆写对不上")
            out += [f"{rel}：{p}" for p in check_stash_override(text, sims)]
            continue
        if base == FLCLASH_FILL_PAGE:
            out += [f"{rel}：{p}" for p in check_fill_page(text, [t for r, t in files.items() if r.rsplit("/", 1)[-1] in FLCLASH_SCRIPTS])]
            continue
        if rel == QX_SWITCH_REL:
            conf = "quantumultx/quantumultx-jiakuan.conf"
            out += [f"{rel}：{p}" for p in check_qx_switch(text, files.get(conf, ""))]
            continue
        if base.endswith(".js"):
            twin = files.get(FLCLASH_SCRIPTS.get(base, ""))
            if twin is None:
                out.append(f"{rel}：" + (f"这次没有生成 {FLCLASH_SCRIPTS[base]}，脚本没法核对" if base in FLCLASH_SCRIPTS
                                         else f"认不出这是哪个脚本（只有 {'、'.join(FLCLASH_SCRIPTS)}），没有核对"))
            else:
                out += [f"{rel}：{p}" for p in check_flclash(text, twin)]
            continue
        if kind is None:
            if base.endswith(CONFIG_SUFFIXES) and base != "manifest.json":
                out.append(f"{rel}：认不出这是哪个客户端的配置（文件名不在 verify.CONFIG_NAME 里），没有核对")
            continue
        fam, simple, strict = kind
        if fam == "mihomo":
            probs = check_mihomo(text)
        elif fam == "singbox":
            probs = check_singbox(text)
        elif fam == "loon":
            probs = check_loon(text, strict=strict, own=own, home=is_home(base), simple=simple)
        elif fam == "qx":
            probs = check_qx(text, strict=strict, own=own)
        else:
            # 家宽版的选择组照简易版写 3600（每小时刷新显示的延迟），由 check_home_stash 核对；这里不按完整版要求负数
            probs = check_stash(text, strict=strict, simple=simple or is_home(base))
        if simple:
            probs += check_simple(fam, text, spec)
        if is_home(base):
            if not spec or "home" not in spec:
                probs.append("家宽版要用规则源算出的组来核对，没给（verify.simple_spec）")
            elif fam == "loon":
                probs += check_home_loon(text, spec["home"])
            elif fam == "stash":
                probs += check_home_stash(text, spec["home"])
            elif fam == "mihomo":
                probs += check_home_mihomo(text, spec["home"])
            elif fam == "qx":
                probs += check_home_qx(text, spec["home"])
                if rel.startswith("quantumultx/") and QX_SWITCH_REL not in files:
                    probs.append(f"这次没有生成自动换节点的小脚本 {QX_SWITCH_REL}")
            else:
                probs.append(f"家宽版还没有 {fam} 的核对")
            # 审核第 1 轮 F05：和同一次生成的简易版比，只许策略组那几处不同
            twin = rel.replace("-jiakuan", "-simple")
            if fam in ("loon", "stash", "mihomo", "qx"):
                if twin not in files:
                    probs.append(f"这次没有生成对应的简易版 {twin}，没法核对家宽版只换了策略组")
                else:
                    probs += check_home_vs_simple(fam, text, files[twin])
        out += [f"{rel}：{p}" for p in probs]
    out += check_own_lists(files)
    return out
