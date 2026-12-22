"""国内 DNS 与路由的逐条扫描（2026-10-06 加；GPT 评审 r12 方案时提的要求）。由 tools/check_real_routes.py 调用。
r12 时叫“全集一致性”。2026-10-07 按 GPT 对 r12 的审核改名：它扫的是集合里每个条目的代表主机，不是“全部合法域名”的证明，
扫出来的个数也只是这份快照、这种取代表主机的办法下的计数，不是互联网上实际受影响的主机数。

要回答的问题：有没有哪个域名，名字会被交给国内 DNS，连接却走代理组？
（国内的解析方看到了一个最后从境外出口出去的域名——“DNS 泄露”说的就是这件事。）

以前的核对只看 tests/cases.yaml 里那几百个主机。这里把“名字会被交给国内 DNS”的集合整个拿出来，
逐条取代表主机（条目本身；后缀条目再取它的一个子域），看路由把它交给谁。再反过来，把配置里每一条域名规则的值
（和它的一个子域）也查一遍——“规则比集合条目更具体”的那种重叠，只有这样才看得到。
  sing-box：名字交给国内 DNS = DNS 规则把它的查询交给 dns-cn（要真实地址的名单、比代理规则更具体的直连规则、
            geosite-cn 里没有被“走代理组的产品域名”先接住的部分）。
  mihomo：  名字交给国内 DNS = nameserver-policy 按 mihomo 的匹配方式（见 mihomo_policy）最后落到指向国内 DNS 的条目。
            r14 起 nameserver-policy 里有“走代理组的产品域名 → 境外 DNS”一层（2026-10-07，GPT 审核 r13 的 R13-F01），
            和 sing-box 的 DNS 规则对齐。会去问这份策略的不只是设备发来的查询：mihomo 转发 UDP、经 WireGuard 这类出口连接时，
            也会在本机用它解析目标域名（tools/check_real_routes.py 的“出站时的解析”）。
判断用的是自制模拟器加读进来的真实集合（不是成员快照里那几百条记录），所以可以查任意主机。
模拟器会不会算错：不一致的每个主机，加上按固定间隔抽出来的一批主机，由调用方另外交给官方内核实际跑一遍。
解析结果仍是假定的（tests/fixtures.yaml 的 dns；没列出的主机按境外 IP 算）：只有“没被任何域名规则接住、靠解析到的
IP 决定去向”的主机受它影响，这类主机在记录里标了 by_ip。
局限：代表主机只有“条目本身和它的一个子域”。一条规则只管某个更深的子域、而这个子域既不是集合条目也不是规则的值时，
这里看不到；正则、关键词条目取不出代表主机，只计数。手动切换策略组、客户端改写配置（例如 Clash Verge Rev 的 DNS 覆写）、
真实的解析结果，都不在这项扫描的范围里。
"""
from __future__ import annotations

import ipaddress
import os
import sys
from typing import Dict, Iterable, List, Optional

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, ROOT)

import emulate  # noqa: E402
from generator.model import DIRECT_LIKE  # noqa: E402

SUB = "probe-x1."                     # 后缀条目的代表子域（和 tests/test_routing.py 里用的是同一个前缀）
NOT_PROXIED = ("国内直连", "DIRECT", "REJECT", "广告拦截")


class LiveFixtures(emulate.Fixtures):
    """成员关系直接问读进来的真实集合，所以可以问任意主机（SnapshotFixtures 只有快照里记了的那些）。
    sets：{集合名: real_data.DomainSet}，名字是这一端配置里的写法（mihomo：cn；sing-box：geosite-cn）。"""

    def __init__(self, family: str, sets: dict, cn_nets: list, dns: Dict[str, str], default_ip: str):
        self.ads_on = True
        self.exception_values = set()
        self.family, self.sets, self.cn_nets = family, sets, cn_nets
        self.dns, self.default_ip = dict(dns), default_ip
        self.resolved: set = set()                   # 被拿去解析过的主机（路由结果取决于假定的解析结果）
        self._cn: Dict[str, bool] = {}

    def resolve(self, host: str) -> Optional[str]:
        self.resolved.add(host)
        return self.dns.get(host, self.default_ip)

    def site(self, name: str, host: str) -> bool:
        key = name if self.family == "mihomo" else "geosite-" + name
        if key not in self.sets:
            raise AssertionError(f"{self.family} 的配置引用了没有读进来的域名集合 {name}")
        return bool(self.sets[key].why(host))

    def geoip_match(self, code: str, ip: str) -> bool:
        if code.lower() != "cn":
            raise AssertionError(f"只读了国内 IP 段，配置引用了 {code}")
        if ip not in self._cn:
            addr = ipaddress.ip_address(ip)
            self._cn[ip] = any(addr.version == n.version and addr in n for n in self.cn_nets)
        return self._cn[ip]


def representatives(ds) -> Iterable[str]:
    """一个域名集合的代表主机：精确条目本身；后缀条目本身和它的一个子域；只含子域的后缀取一个子域。"""
    for d in sorted(ds.full):
        yield d
    for s in sorted(ds.suffix):
        yield s
        yield SUB + s
    for s in sorted(ds.subonly):
        yield SUB + s


def _with_sub(values: Iterable, suffix: bool) -> List[str]:
    out = []
    for v in values:
        out.append(v)
        if suffix:
            out.append(SUB + v)
    return out


# ---------------------------------------------------------------------------
# mihomo
# ---------------------------------------------------------------------------

class FastMihomo:
    """mihomo 规则的快速判断：只处理“在第一条会触发解析的 IP 规则之前，被域名类规则接住”的情况，其余返回 None，
    由调用方退回 tests/emulate.py 的逐条模拟。十几万个主机逐条模拟近千条规则太慢；两种算法的结果由调用方抽样互相核对。"""

    def __init__(self, rules: List[str], fx):
        self.fx = fx
        self.exact: Dict[str, tuple] = {}
        self.suffix: Dict[str, tuple] = {}
        self.keywords: List[tuple] = []
        self.geosites: List[tuple] = []
        self.first_resolving = len(rules)
        for i, line in enumerate(rules):
            if emulate.is_mihomo_udp_guard(line):     # UDP 守卫：域名连接这里按 TCP 算，轮不到它（见 tests/emulate.py）
                continue
            parts = [x.strip() for x in line.split(",")]
            t = parts[0]
            if t == "MATCH":
                break
            payload, target, opts = parts[1], parts[2], parts[3:]
            if t == "DOMAIN":
                self.exact.setdefault(payload, (i, target))
            elif t == "DOMAIN-SUFFIX":
                self.suffix.setdefault(payload, (i, target))
            elif t == "DOMAIN-KEYWORD":
                self.keywords.append((i, payload, target))
            elif t == "GEOSITE":
                self.geosites.append((i, payload, target))
            elif t in ("IP-CIDR", "IP-CIDR6", "GEOIP"):
                if "no-resolve" not in opts:
                    self.first_resolving = min(self.first_resolving, i)
            elif t == "DST-PORT" or t in emulate.MIHOMO_PROCESS:
                continue            # 这里只给主机名，不给端口和程序：按端口、按程序的规则轮不到（和 tests/emulate.py 一致）
            else:
                raise ValueError(f"不认识的 mihomo 规则类型 {t}")

    def route(self, host: str) -> Optional[str]:
        best = self.exact.get(host)
        parts = host.split(".")
        for k in range(len(parts)):
            hit = self.suffix.get(".".join(parts[k:]))
            if hit and (best is None or hit[0] < best[0]):
                best = hit
        for i, kw, target in self.keywords:
            if kw in host and (best is None or i < best[0]):
                best = (i, target)
        for i, name, target in self.geosites:                # 按书写顺序
            if best is not None and i > best[0]:
                break
            if self.fx.site(name, host):
                best = (i, target)
                break
        if best is not None and best[0] < self.first_resolving:
            return best[1]
        return None


def valid_and_split(domain: str) -> List[str]:
    """mihomo 检查域名写法的那一步（v1.19.31 component/trie/domain.go 的 ValidAndSplitDomain），照着写：不合格的报 ValueError，
    合格的转成小写、按“.”切开。不合格指：空的；末尾带点；开头或末尾有空白；除第一段以外有空的一段（a..b）；“+”不是单独占
    第一段、或者后面没有别的段；“*”没有单独占一段。第一段可以是空的（.a.com，“全部子域”的写法）。
    以前（r14）这里先去掉两头的空白、对 +. 开头的写法不做检查，比内核宽：内核会拒绝的写法，这里也能插进去
    （2026-10-13，GPT 审核 r14 的建议 S02）。本项目生成的写法都合格，所以以前的结论不受影响。"""
    if domain == "":
        raise ValueError("域名写法是空的")
    if domain.endswith("."):
        raise ValueError(f"域名写法 {domain!r} 末尾带点")
    if domain[0].isspace() or domain[-1].isspace():
        raise ValueError(f"域名写法 {domain!r} 开头或末尾有空白")
    parts = domain.lower().split(".")
    if len(parts) == 1 and parts[0] == "":
        raise ValueError("域名写法是空的")
    for i, part in enumerate(parts[1:], 2):
        if part == "":
            raise ValueError(f"域名写法 {domain!r} 第 {i} 段是空的")
    for i, part in enumerate(parts, 1):
        if "+" in part and (part != "+" or i != 1 or len(parts) == 1):
            raise ValueError(f"域名写法 {domain!r} 里的“+”只能单独占第一段，后面还要有别的段")
        if "*" in part and part != "*":
            raise ValueError(f"域名写法 {domain!r} 里的“*”必须单独占一段")
    return parts


class DomainTrie:
    """mihomo 的域名树（v1.19.31 component/trie/domain.go）：
      +.a.com 等于同时写 a.com（精确）和 .a.com（全部子域）；*.a.com 只管下一级子域；其余是精确写法。
      查找时从顶级域往下走，能往下走就先往下（更具体的优先）：下一级精确的标签 > 这一级的 * > 这一级的“.”（全部子域）。
    和写的先后无关；同一个写法写两次，后写的覆盖先写的。
    写法和查的名字都先按内核的规则检查（valid_and_split）：插入不合格的写法报错（内核加载配置时同样报错），查不合格的名字
    返回 None（内核的 Search 同样当作没有命中）。只在本项目用到的写法上和内核核对过（tests/test_dns_lan.py）。
    search 模拟的是“设备发来的 DNS 查询”这条路，不是单独的 Search：内核先用 dns/util.go 的 msgToDomain 去掉名字末尾的点
    （strings.TrimRight，几个点都去掉，和这里的 rstrip(".") 相同），再查域名树；直接调内核的 Search 时，末尾带点的名字是不合格的。
    （2026-10-13，GPT 审核 r15 指出以前的说法容易读成“和内核 Search 逐字相同”；审核报告说内核只去掉一个根点，按 v1.19.31
    的源码是全部去掉。）另外，valid_and_split 只在本项目用到的 ASCII 写法上和内核一致：Python 和 Go 对“空白”“转小写”的
    Unicode 定义有边缘差异（审核举的例子：U+001C、U+0130），任意 Unicode 输入不保证逐字相同。"""

    def __init__(self):
        self.root: dict = {}

    def insert(self, pattern: str, value) -> None:
        try:
            parts = valid_and_split(pattern)
        except ValueError as e:
            raise ValueError(f"不认识的 nameserver-policy 域名写法：{e}") from None
        if parts[0] == "+":
            self._insert(parts[1:], value)
            self._insert([""] + parts[1:], value)
            return
        self._insert(parts, value)

    def _insert(self, parts: List[str], value) -> None:
        node = self.root
        for part in reversed(parts):
            node = node.setdefault(part, {})
        node[None] = value

    def search(self, host: str):
        # 内核查之前先去掉问题里名字末尾的点（dns/util.go 的 msgToDomain），再用同样的规则检查：不合格、或者以点开头，都当作没有命中
        try:
            parts = valid_and_split(host.rstrip("."))
        except ValueError:
            return None
        if parts[0] == "":
            return None
        return self._search(self.root, parts)

    def _search(self, node: dict, parts: List[str]):
        if not parts:
            return node.get(None)
        child = node.get(parts[-1])
        if child is not None:
            got = self._search(child, parts[:-1])
            if got is not None:
                return got
        star = node.get("*")
        if star is not None:
            got = self._search(star, parts[:-1])
            if got is not None:
                return got
        dot = node.get("")
        return None if dot is None else dot.get(None)


def mihomo_policy(conf: dict, host: str, sets: dict) -> Optional[List[str]]:
    """nameserver-policy 里管到这个主机的那一条的服务器列表（没有返回 None，表示用默认的 nameserver）。
    按 mihomo v1.19.31 的做法（dns/resolver.go 的 makePolicy）：条目按书写顺序；但相邻的普通域名写法合成一棵域名树
    （DomainTrie），树里越具体的越优先、不看先后；geosite:甲,乙 的条目各自单独、按顺序。
    2026-10-07 以前这里按“第一条命中”算：当时策略里只有两条、域名写法不重叠，结果一样；r14 加了产品域名那一层，
    写法之间有包含关系（+.microsoft.com 与 +.delivery.mp.microsoft.com），必须按域名树算。"""
    items = list(conf["dns"].get("nameserver-policy", {}).items())
    i = 0
    while i < len(items):
        key, servers = items[i]
        if key.startswith("geosite:"):
            servers = [servers] if isinstance(servers, str) else list(servers)
            names = key[len("geosite:"):].split(",")
            for n in names:
                if n not in sets:
                    raise AssertionError(f"nameserver-policy 引用了没有读进来的域名集合 {n}")
            if any(sets[n].why(host) for n in names):
                return servers
            i += 1
            continue
        trie = DomainTrie()
        while i < len(items) and not items[i][0].startswith("geosite:"):
            key, servers = items[i]
            if ":" in key:
                raise ValueError(f"不认识的 nameserver-policy 写法 {key}")
            servers = [servers] if isinstance(servers, str) else list(servers)
            for pat in key.split(","):
                trie.insert(pat, servers)
            i += 1
        got = trie.search(host)
        if got is not None:
            return got
    return None


def mihomo_policy_sets(conf: dict, domestic: Iterable[str]) -> List[str]:
    """nameserver-policy 里指向国内 DNS 的 geosite 集合名。"""
    domestic = set(domestic)
    out = []
    for key, servers in conf["dns"].get("nameserver-policy", {}).items():
        servers = [servers] if isinstance(servers, str) else list(servers)
        if key.startswith("geosite:") and set(servers) <= domestic:
            out += key[len("geosite:"):].split(",")
    return out


def _group_defaults_mihomo(conf: dict) -> Dict[str, str]:
    return {g["name"]: (g.get("proxies") or [None])[0] for g in conf.get("proxy-groups", [])}


def sweep_mihomo(conf: dict, sets: dict, fx: LiveFixtures, domestic_servers: Iterable[str]) -> dict:
    """返回 {swept, hosts, to_domestic, consistent, default_direct, mismatch}。sets 要含规则和策略引用到的全部集合。"""
    domestic = set(domestic_servers)
    names = mihomo_policy_sets(conf, domestic)
    if not names:
        raise AssertionError("nameserver-policy 里没有指向国内 DNS 的 geosite 条目：配置的结构变了，这项核对要跟着改")
    fast = FastMihomo(conf["rules"], fx)
    defaults = _group_defaults_mihomo(conf)
    hosts: Dict[str, str] = {}                      # 主机 → 它是从哪里来的
    skipped = {"regex": 0, "keyword": 0}
    for n in names:
        ds = sets[n]
        skipped["regex"] += len(ds.regex)
        skipped["keyword"] += len(ds.keyword)
        for h in representatives(ds):
            hosts.setdefault(h, f"geosite:{n}")
    set_hosts = len(hosts)
    for line in conf["rules"]:
        parts = [x.strip() for x in line.split(",")]
        if parts[0] in ("DOMAIN", "DOMAIN-SUFFIX"):
            for h in _with_sub([parts[1]], parts[0] == "DOMAIN-SUFFIX"):
                hosts.setdefault(h, "规则的值")
    for pat in conf["dns"].get("fake-ip-filter", []):
        if not pat.startswith("geosite:"):
            for h in _with_sub([pat[2:] if pat.startswith("+.") else pat], pat.startswith("+.")):
                hosts.setdefault(h, "fake-ip-filter")
    rec = _empty_record(len(hosts), set_hosts, skipped, {n: len(sets[n]) for n in names})
    slow = 0
    for h in sorted(hosts):
        servers = mihomo_policy(conf, h, sets)
        if servers is None or not set(servers) <= domestic:
            continue
        rec["to_domestic"] += 1
        before = len(fx.resolved)
        group = fast.route(h)
        if group is None:
            slow += 1
            group = emulate.mihomo_route(conf, emulate.Conn(host=h), fx)
        _classify(rec, h, group, defaults, by_ip=len(fx.resolved) > before, via=hosts[h])
    rec["slow_path"] = slow
    return rec


# ---------------------------------------------------------------------------
# sing-box
# ---------------------------------------------------------------------------

def _group_defaults_singbox(conf: dict) -> Dict[str, str]:
    out = {}
    for o in conf["outbounds"]:
        if o["type"] == "selector":
            out[o["tag"]] = o.get("default") or (o["outbounds"] or [None])[0]
    return out


def sweep_singbox(conf: dict, sets: dict, fx: LiveFixtures, domestic_tag: str = "dns-cn") -> dict:
    defaults = _group_defaults_singbox(conf)
    hosts: Dict[str, str] = {}
    skipped = {"regex": 0, "keyword": 0}
    dns_sets = []
    for r in conf["dns"]["rules"]:
        if r.get("server") != domestic_tag:
            continue
        for tag in emulate._as_list(r.get("rule_set", [])):
            if tag not in dns_sets:
                dns_sets.append(tag)
        for h in _with_sub(r.get("domain", []), False) + _with_sub(r.get("domain_suffix", []), True):
            hosts.setdefault(h, "DNS 规则里写明交给国内 DNS 的名单")
    if not dns_sets:
        raise AssertionError("DNS 规则里没有“规则集 → dns-cn”：配置的结构变了，这项核对要跟着改")
    for tag in dns_sets:
        ds = sets[tag]
        skipped["regex"] += len(ds.regex)
        skipped["keyword"] += len(ds.keyword)
        for h in representatives(ds):
            hosts.setdefault(h, tag)
    set_hosts = len(hosts)
    for r in conf["route"]["rules"]:
        for h in _with_sub(r.get("domain", []), False) + _with_sub(r.get("domain_suffix", []), True):
            hosts.setdefault(h, "规则的值")
    rec = _empty_record(len(hosts), set_hosts, skipped, {t: len(sets[t]) for t in dns_sets})
    for h in sorted(hosts):
        a = emulate.singbox_dns(conf, h, "A", fx)
        other = emulate.singbox_dns(conf, h, "HTTPS", fx)
        if domestic_tag not in (a, other):
            continue
        rec["to_domestic"] += 1
        before = len(fx.resolved)
        group = emulate.singbox_route(conf, emulate.Conn(host=h), fx)
        _classify(rec, h, group, defaults, by_ip=len(fx.resolved) > before, via=hosts[h])
    return rec


# ---------------------------------------------------------------------------

def _empty_record(n_hosts: int, set_hosts: int, skipped: dict, set_sizes: dict) -> dict:
    return {"swept": {"hosts": n_hosts, "from_sets": set_hosts, "from_rules": n_hosts - set_hosts,
                      "sets": set_sizes, "skipped": skipped},
            "to_domestic": 0, "consistent": 0, "default_direct": [], "mismatch": [],
            "_routes": {}}                    # 名字交给国内 DNS 的每个主机 → 路由结果（只给调用方抽样用，不进快照）


def _classify(rec: dict, host: str, group: str, defaults: Dict[str, str], by_ip: bool, via: str) -> None:
    rec["_routes"][host] = group
    if group in NOT_PROXIED:
        rec["consistent"] += 1
    elif defaults.get(group) in DIRECT_LIKE:          # 首选是 DIRECT 或“国内直连”组（Apple AI、Apple Push，2026-12-06 起）
        rec["default_direct"].append({"host": host, "route": group, "via": via})
    else:
        item = {"host": host, "route": group, "via": via}
        if by_ip:
            item["by_ip"] = True
        rec["mismatch"].append(item)


def sample(hosts: List[str], n: int) -> List[str]:
    """按固定间隔取大约 n 个（同一份输入每次取到的都一样）。"""
    hosts = sorted(hosts)
    if len(hosts) <= n:
        return hosts
    step = len(hosts) / n
    return [hosts[int(i * step)] for i in range(n)]
