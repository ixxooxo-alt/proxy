"""按各客户端文档描述的匹配语义，模拟“生成出来的配置文本”会把一个连接交给哪个策略。
这里解析的是 dist/ 里的真实产物，而不是生成器的内部数据，用来发现“生成器写错语法 / 顺序”的问题。
远程集合（广告、国内域名、GeoIP）有两种来源：
  - Fixtures：tests/fixtures.yaml 里的几条样本，用来检查先后顺序这类语义；
  - SnapshotFixtures：tests/data/real_sets.json 记录的真实上游数据成员关系（由 tools/check_real_routes.py 生成），
    用来检查“在真实数据下最后交给谁”（2026-10-03 审核 F01：只用样本看不出 qwen.ai 在真实的国内域名集合里）。
解析结果（某个域名解析到哪个 IP）两种来源下都是 fixtures.yaml 里假定的。
严格版（Loon / Quantumult X）另外引用本项目自己生成的远程规则文件（国内域名清单、Quantumult X 的域名兜底）：
它们不是上游数据，内容就是这次生成的产物，由 register_own_lists 登记进来，两种来源下用的都是真实内容。

Stash（2026-10-13 加的）没有能运行的内核，和 Loon / Quantumult X 一样只有这个模拟器；它的规则语义和 mihomo 相同（按书写顺序），
用同一段模拟，多认 RULE-SET。

这是自制模拟器，不能替代官方解析器与真机验证；mihomo / sing-box 另用官方内核实际跑一遍（tools/check_real_routes.py）。"""
from __future__ import annotations

import fnmatch
import ipaddress
import json
import re
from dataclasses import dataclass
from typing import Dict, List, Optional

import yaml


@dataclass
class Conn:
    host: Optional[str] = None
    ip: Optional[str] = None
    port: Optional[int] = None             # 目标端口；不写就当作没有规则会按端口拦它（2026-12-22）
    process: Optional[str] = None          # 发起连接的程序的完整路径（安卓上是应用的包名）；不写就是不知道（iPhone、iPad 上一直是这样）


def suffix_match(host: str, sfx: str) -> bool:
    return host == sfx or host.endswith("." + sfx)


def in_cidrs(ip: str, cidrs: List[str]) -> bool:
    a = ipaddress.ip_address(ip)
    return any(a in ipaddress.ip_network(c) for c in cidrs)


# 本项目自己生成的远程规则文件：{地址: [(类型, 值)]}，类型已经统一成 DOMAIN / DOMAIN-SUFFIX / DOMAIN-KEYWORD
OWN_LISTS: Dict[str, list] = {}
OWN_BASE: List[str] = []          # 自有文件的发布前缀（只有一个；用列表是为了能原地改）
_OWN_TYPES = {"DOMAIN": "DOMAIN", "HOST": "DOMAIN", "DOMAIN-SUFFIX": "DOMAIN-SUFFIX", "HOST-SUFFIX": "DOMAIN-SUFFIX",
              "DOMAIN-KEYWORD": "DOMAIN-KEYWORD", "HOST-KEYWORD": "DOMAIN-KEYWORD"}


def parse_rule_file(text: str) -> list:
    """自有远程规则文件 → [(类型, 值)]。Loon 的写法是“类型,值”，Quantumult X 的是“类型,值,策略”（策略由配置里的 force-policy 决定）。"""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        parts = [x.strip() for x in line.split(",")]
        if parts[0].upper() not in _OWN_TYPES:
            raise ValueError(f"模拟器不认识自有规则文件里的规则类型 {parts[0]}")
        out.append((_OWN_TYPES[parts[0].upper()], parts[1].lower()))
    return out


def register_own_lists(base: str, files: Dict[str, str]) -> None:
    """base：发布前缀；files：{地址: 文件内容}。重复登记会整体替换。"""
    OWN_LISTS.clear()
    OWN_LISTS.update({url: parse_rule_file(text) for url, text in files.items()})
    OWN_BASE[:] = [base]


def _own_list(url: str):
    """这个地址是不是自有文件：是，返回它的规则；不是，返回 None。在发布前缀下却没有登记的，直接报错。"""
    if url in OWN_LISTS:
        return OWN_LISTS[url]
    if OWN_BASE and url.startswith(OWN_BASE[0]):
        raise AssertionError(f"配置引用了自有远程规则文件 {url}，但模拟器没有它的内容（产物里没有生成，或者没有登记）")
    return None


class Fixtures:
    def __init__(self, data: dict, ads_on: bool = True, exception_values=()):
        """ads_on=False 模拟“关闭广告规则”：去掉广告拦截条目、远程广告集合以及只为对抗它们而存在的误杀例外。"""
        self.ads_on = ads_on
        self.exception_values = set(exception_values) if not ads_on else set()
        self.dns: Dict[str, str] = data["dns"]
        self.geoip = {k.lower(): v for k, v in data["geoip"].items()}
        self.geosite = dict(data["geosite"])
        if not ads_on:
            self.geosite["category-ads-all"] = []
        self.ads = data["ad_list"] if ads_on else []
        self.cn_list = data.get("cn_list", [])

    def resolve(self, host: str) -> Optional[str]:
        return self.dns.get(host)

    def site(self, name: str, host: str) -> bool:
        return any(suffix_match(host, s) for s in self.geosite.get(name, []))

    def geoip_match(self, code: str, ip: str) -> bool:
        return in_cidrs(ip, self.geoip.get(code.lower(), []))

    # Loon / Quantumult X 订阅的上游规则文件（url 是配置里写的地址）。样本按文件名分两类：广告集合（AdvertisingLite，
    # 几个文件共用同一份样本）、Loon 严格版订阅的国内域名集合（ChinaMax）。别的地址直接报错，不当成“没命中”
    def remote_host_hit(self, url: str, host: str) -> bool:
        if "AdvertisingLite" in url:
            sample = self.ads
        elif "ChinaMax" in url:
            sample = self.cn_list
        else:
            raise AssertionError(f"样本数据里没有远程规则文件 {url} 的样本")
        return any((t == "domain" and host == v) or (t == "suffix" and suffix_match(host, v)) or (t == "keyword" and v in host)
                   for t, v in sample)

    def remote_ip_hit(self, url: str, ip: str) -> bool:
        return False


class SnapshotFixtures(Fixtures):
    """真实上游数据的成员快照。family：mihomo / singbox / loon / quantumultx（同名集合在各端的数据不一样，
    例如 mihomo 用 MetaCubeX 的 geosite.dat，sing-box 用 SagerNet 的 .srs）。
    快照里没有某个主机的记录时直接报错，不当成“不在集合里”。"""

    def __init__(self, snap: dict, family: str, dns: Dict[str, str]):
        self.ads_on = True
        self.exception_values = set()
        self.snap, self.family = snap, family
        self.dns = dict(dns)

    def _rec(self, kind: str, key: str) -> dict:
        try:
            return self.snap[kind][key][self.family]
        except KeyError:
            raise KeyError(f"成员快照里没有 {key} 的记录：加了新的用例或排除项之后，要重新运行 "
                           "tools/check_real_routes.py --write-snapshot（需要官方内核和上游数据文件）") from None

    def site(self, name: str, host: str) -> bool:
        if self.family not in ("mihomo", "singbox", "stash"):
            raise AssertionError(f"{self.family} 的配置不应该引用域名集合 {name}")
        return (name if self.family in ("mihomo", "stash") else "geosite-" + name) in self._rec("hosts", host)

    def geoip_match(self, code: str, ip: str) -> bool:
        if code.lower() != "cn":
            raise AssertionError(f"快照只记录了国内 IP 段，配置引用了 {code}")
        # Loon / Quantumult X / Stash 用 App 自带的 GeoIP 库（Stash 的文档说是 MaxMind 的），拿不到；这里假定与 mihomo 的数据一致
        fam = self.family if self.family in ("mihomo", "singbox") else "mihomo"
        try:
            return bool(self.snap["ips"][ip][fam]["cn"])
        except KeyError:
            raise KeyError(f"成员快照里没有 IP {ip} 的记录：重新运行 tools/check_real_routes.py --write-snapshot") from None

    def remote_host_hit(self, url: str, host: str) -> bool:
        if url not in self.snap["sizes"][self.family]:
            raise KeyError(f"成员快照里没有远程规则文件 {url} 的记录：重新运行 tools/check_real_routes.py --write-snapshot")
        return url in self._rec("hosts", host)

    def remote_ip_hit(self, url: str, ip: str) -> bool:
        return url in self._rec("ips", ip)


# ---------------------------------------------------------------------------
# mihomo：严格按书写顺序；IP 类规则在域名连接上会触发解析，除非带 no-resolve
# ---------------------------------------------------------------------------

def parse_mihomo(text: str) -> dict:
    return yaml.safe_load(text)


def mihomo_route(conf: dict, c: Conn, fx: Fixtures) -> str:
    return _clash_route(conf, c, fx, "mihomo")


MIHOMO_PROCESS = {"PROCESS-NAME", "PROCESS-NAME-REGEX", "PROCESS-PATH-REGEX"}


def mihomo_process_hit(kind: str, pattern: str, path: str) -> bool:
    """mihomo v1.19.31 的进程规则（rules/common/process.go）：NAME 比可执行文件名、整名相等，PATH 比完整路径；-REGEX 是正则，
    不要求从头匹配；都不分大小写。安卓上名字、路径都是包名。文件名取最后一个 / 或 \\ 后面的（内核在 Windows 上按 \\ 分）。"""
    text = re.split(r"[/\\]", path)[-1] if kind.startswith("PROCESS-NAME") else path
    if kind.endswith("-REGEX"):
        return re.search(pattern, text, re.IGNORECASE) is not None
    return text.lower() == pattern.lower()


def stash_process_hit(pattern: str, path: str) -> bool:
    """Stash 的 PROCESS-NAME（官方“规则类型”页，2026-12-22 读取；只有 Mac 版认）：不以 / 开头的按可执行文件名比，可以用 * 和 ?；
    以 / 开头的是完整路径，以 / 结尾的是这个文件夹里的所有程序。分不分大小写没写，这里按分大小写算。"""
    if not pattern.startswith("/"):
        return fnmatch.fnmatchcase(path.rsplit("/", 1)[-1], pattern)
    return path.startswith(pattern) if pattern.endswith("/") else path == pattern


def _clash_route(conf: dict, c: Conn, fx: Fixtures, client: str, trace: Optional[dict] = None) -> str:
    """mihomo 和 Stash 共用：严格按书写顺序，第一条命中的规则决定去向。Stash 另有 RULE-SET（只认 domain 行为的远程域名清单）。
    trace：给了一个字典时，域名连接为了判断 IP 规则在本机解析过，就记 trace["resolved"] = True（Stash 严格版要保证它不发生）。"""
    rules = conf["rules"]
    providers = conf.get("rule-providers") or {}
    if not fx.ads_on:
        rules = _mihomo_drop_adblock(rules, fx.exception_values)
    ip = c.ip
    for line in rules:
        if client == "mihomo" and is_mihomo_udp_guard(line):
            # 2026-12-08：交给代理组的规则后面紧跟的 UDP 守卫只在“这个 UDP 连接的出口不能转发 UDP、原规则被内核跳过”时才命中
            # （v1.19.31 tunnel/tunnel.go match()）。模拟器里的连接是 TCP，或者出口能转发的 UDP，原规则已经先命中，守卫轮不到
            continue
        parts = [x.strip() for x in line.split(",")]
        t = parts[0]
        if t == "MATCH":
            return parts[1]
        payload, target, opts = parts[1], parts[2], parts[3:]
        if t == "RULE-SET" and client == "stash":
            rp = providers.get(payload)
            if rp is None:
                raise AssertionError(f"规则引用了没有定义的规则集合 {payload}")
            if rp.get("behavior") not in ("domain-text", "domain") or ("format" in rp and rp["format"] != "text"):
                raise ValueError(f"模拟器只认 domain 行为的文本规则集合：{payload} {rp}")
            if c.host and fx.remote_host_hit(rp["url"], c.host):
                return target
            continue
        if t in ("DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD", "GEOSITE"):
            if not c.host:
                continue
            h = c.host
            ok = ((t == "DOMAIN" and h == payload) or (t == "DOMAIN-SUFFIX" and suffix_match(h, payload))
                  or (t == "DOMAIN-KEYWORD" and payload in h) or (t == "GEOSITE" and fx.site(payload, h)))
            if ok:
                return target
        elif t == "DST-PORT":                       # 2026-12-22：按目标端口（两端的文档都是这个名字、这个意思）
            if c.port is not None and str(c.port) == payload:
                return target
        elif client == "mihomo" and t in MIHOMO_PROCESS:
            if c.process is not None and mihomo_process_hit(t, payload, c.process):
                return target
        elif client == "stash" and t == "PROCESS-NAME":
            if c.process is not None and stash_process_hit(payload, c.process):
                return target
        elif t in ("IP-CIDR", "IP-CIDR6", "GEOIP"):
            cur = ip
            if cur is None and c.host:
                if "no-resolve" in opts:
                    continue
                if trace is not None:
                    trace["resolved"] = True
                cur = fx.resolve(c.host)
            if cur is None:
                continue
            if t == "GEOIP":
                if fx.geoip_match(payload, cur):
                    return target
            elif in_cidrs(cur, [payload]):
                return target
        else:
            raise ValueError(f"模拟器不认识的 {client} 规则类型 {t}")
    raise AssertionError(f"{client} 规则没有 MATCH 兜底")


# ---------------------------------------------------------------------------
# Stash（2026-10-13）：规则语义按官方文档“规则类型”一页——从上到下依次匹配；IP 类规则可能触发 DNS 解析，加 no-resolve 不解析。
# 和 mihomo 用同一个模拟（_clash_route），多认 RULE-SET。GEOSITE 的数据是 Stash 自带的 domain-list-community，
# 真实数据那一遍用 SagerNet 由同一来源转换的 .srs 近似（版本可能不同，见 tools/check_real_routes.py）。
# ---------------------------------------------------------------------------

def parse_stash(text: str) -> dict:
    return yaml.safe_load(text)


def stash_route(conf: dict, c: Conn, fx: Fixtures, trace: Optional[dict] = None) -> str:
    return _clash_route(conf, c, fx, "stash", trace=trace)


_MIHOMO_UDP_GUARD = re.compile(r"AND,\(\(NETWORK,UDP\),\(([^()]+)\)\),REJECT")


def is_mihomo_udp_guard(line: str) -> bool:
    """mihomo 的 UDP 守卫：AND,((NETWORK,UDP),(前一条规则的条件)),REJECT（generator/emit_mihomo.py 的 udp_guard）。"""
    return _MIHOMO_UDP_GUARD.fullmatch(line) is not None


def _mihomo_drop_adblock(rules: List[str], exception_values) -> List[str]:
    """模拟“关闭广告规则”：去掉广告拦截条目与误杀例外（例外只为对抗广告规则而存在）。
    误杀例外只出现在广告拦截条目之前；之后与例外同值的行是产品规则，必须保留。
    去掉的规则后面紧跟的 UDP 守卫一起去掉。"""
    first_ad = next((i for i, line in enumerate(rules) if [x.strip() for x in line.split(",")][2:3] == ["广告拦截"]),
                    len(rules))
    out = []
    dropped = False
    for i, line in enumerate(rules):
        if is_mihomo_udp_guard(line):
            if not dropped:
                out.append(line)
            continue
        parts = [x.strip() for x in line.split(",")]
        dropped = len(parts) >= 3 and (parts[2] == "广告拦截" or (i < first_ad and parts[1] in exception_values))
        if not dropped:
            out.append(line)
    return out


# ---------------------------------------------------------------------------
# sing-box：按顺序；域名类在同一条规则内为“或”；ip_cidr 只匹配已知 IP（IP 直连或 resolve 之后）
# ---------------------------------------------------------------------------

def parse_singbox(text: str) -> dict:
    return json.loads(text)


def singbox_route(conf: dict, c: Conn, fx: Fixtures) -> str:
    resolved = c.ip
    drop_adblock = not fx.ads_on
    rules = conf["route"]["rules"]
    first_ad = next((i for i, r in enumerate(rules) if r.get("action") == "reject"), len(rules))
    for i, r in enumerate(rules):
        # 误杀例外只出现在广告拦截（reject）之前；之后与例外同值的是产品规则，关闭广告时保留
        if drop_adblock and fx.exception_values and i < first_ad and any(k in r for k in ("domain", "domain_suffix")):
            r = dict(r)
            for k in ("domain", "domain_suffix"):
                if k in r:
                    r[k] = [v for v in r[k] if v not in fx.exception_values]
                    if not r[k]:
                        del r[k]
            if not any(k in r for k in ("domain", "domain_suffix", "domain_keyword", "ip_cidr", "rule_set")):
                continue
        action = r.get("action", "route")
        if action in ("sniff",) or r.get("protocol") == "dns":
            continue
        if drop_adblock and action == "reject":
            continue
        conditional = any(k in r for k in ("domain", "domain_suffix", "domain_keyword", "ip_cidr", "rule_set"))
        matched = False
        if any(k in r for k in ("domain", "domain_suffix", "domain_keyword")) and c.host:
            h = c.host
            matched = (h in r.get("domain", []) or any(suffix_match(h, s) for s in r.get("domain_suffix", []))
                       or any(k in h for k in r.get("domain_keyword", [])))
        if "ip_cidr" in r and resolved:
            matched = matched or in_cidrs(resolved, r["ip_cidr"])
        if "rule_set" in r:
            matched = matched or any(_singbox_rule_set(conf, tag, c.host, resolved, fx) for tag in _as_list(r["rule_set"]))
        if action == "resolve":
            # 不带条件的 resolve 对所有连接生效；带条件的（局域网后缀 → 系统 DNS）只对命中的连接生效。
            # 目标本来就是 IP 时什么都不做
            if (matched or not conditional) and c.ip is None and c.host:
                resolved = fx.resolve(c.host)
            continue
        if matched:
            return "REJECT" if action == "reject" else r["outbound"]
    return conf["route"]["final"]


def _as_list(v) -> list:
    return v if isinstance(v, list) else [v]


def _singbox_rule_set(conf: dict, tag: str, host: Optional[str], ip: Optional[str], fx: Fixtures) -> bool:
    """规则集：内联的按它自己写的域名判断；远程的（geosite-* / geoip-*）问数据来源。"""
    rs = next((x for x in conf["route"]["rule_set"] if x["tag"] == tag), None)
    if rs is None:
        raise AssertionError(f"规则引用了没有定义的规则集 {tag}")
    if rs["type"] == "inline":
        for rule in rs["rules"]:
            extra = set(rule) - {"domain", "domain_suffix", "domain_keyword"}
            if extra:
                raise ValueError(f"模拟器不认识内联规则集里的字段 {sorted(extra)}")
            if host and (host in rule.get("domain", []) or any(suffix_match(host, x) for x in rule.get("domain_suffix", []))
                         or any(k in host for k in rule.get("domain_keyword", []))):
                return True
        return False
    if tag.startswith("geoip-"):
        return bool(ip) and fx.geoip_match(tag[len("geoip-"):], ip)
    if tag.startswith("geosite-"):
        return bool(host) and fx.site(tag[len("geosite-"):], host)
    raise ValueError(f"模拟器不认识的规则集 {tag}")


SINGBOX_DNS_RULE_KEYS = {"domain", "domain_suffix", "domain_keyword", "rule_set", "query_type", "server"}


def singbox_dns(conf: dict, host: str, qtype: str, fx: Fixtures) -> str:
    """sing-box 的 DNS 规则：按书写顺序，第一条命中的规则决定这次查询交给哪个 DNS 服务器；都不命中用 final。
    一条规则里域名类条件（含规则集）之间是“或”，与 query_type 之间是“且”（官方文档的默认规则匹配逻辑）。
    返回服务器标签（dns-cn / dns-foreign / dns-fakeip / dns-local）。"""
    for r in conf["dns"]["rules"]:
        extra = set(r) - SINGBOX_DNS_RULE_KEYS
        if extra:
            raise ValueError(f"模拟器不认识 DNS 规则里的字段 {sorted(extra)}")
        if "query_type" in r and qtype not in r["query_type"]:
            continue
        if any(k in r for k in ("domain", "domain_suffix", "domain_keyword", "rule_set")):
            ok = (host in r.get("domain", []) or any(suffix_match(host, x) for x in r.get("domain_suffix", []))
                  or any(k in host for k in r.get("domain_keyword", []))
                  or any(_singbox_rule_set(conf, tag, host, None, fx) for tag in _as_list(r.get("rule_set", []))))
            if not ok:
                continue
        return r["server"]
    return conf["dns"]["final"]


# ---------------------------------------------------------------------------
# Loon / Quantumult X：本地 > 远程；域名类规则全部先于 IP 类规则
# ---------------------------------------------------------------------------

def _sections(text: str) -> Dict[str, List[str]]:
    out: Dict[str, List[str]] = {}
    cur = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith(";"):
            continue
        m = re.match(r"^\[(.+)\]$", line)
        if m:
            cur = m.group(1)
            out.setdefault(cur, [])
            continue
        if cur is not None:
            out[cur].append(line)
    return out


def parse_loon(text: str) -> dict:
    s = _sections(text)
    local, final = [], None
    for line in s.get("Rule", []):
        parts = [x.strip() for x in line.split(",")]
        if parts[0] == "FINAL":
            final = parts[1]
        else:
            local.append(parts)
    remote = []
    for line in s.get("Remote Rule", []):
        parts = [x.strip() for x in line.split(",")]
        kv = dict(x.split("=", 1) for x in parts[1:])
        remote.append({"url": parts[0], "policy": kv["policy"].strip(), "enabled": kv.get("enabled", "true").strip()})
    groups = {}
    for line in s.get("Proxy Group", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        groups[name] = {"type": items[0], "members": [x for x in items[1:] if "=" not in x]}
    filters = {}
    for line in s.get("Remote Filter", []):
        name, rest = [x.strip() for x in line.split("=", 1)]
        m = re.search(r'FilterKey\s*=\s*"(.*)"\s*$', rest)
        filters[name] = m.group(1)
    return {"local": local, "final": final, "remote": remote, "groups": groups, "filters": filters, "sections": s}


LOON_DOMAIN = {"DOMAIN", "DOMAIN-SUFFIX", "DOMAIN-KEYWORD"}
LOON_IP = {"IP-CIDR", "IP-CIDR6", "GEOIP"}
LOON_OTHER = {"DEST-PORT", "PROCESS-NAME"}


def loon_process_hit(pattern: str, path: str) -> bool:
    """Loon 的 PROCESS-NAME（官方“进程规则”页，2026-12-22 读取）：不以 / 开头的按可执行文件名比，不分大小写，可以用通配符；
    以 / 开头、不以 / 结尾的按完整路径比，分大小写，* 可以跨 /；以 / 开头又以 / 结尾的是目录前缀，按字面比。"""
    if not pattern.startswith("/"):
        return fnmatch.fnmatchcase(path.rsplit("/", 1)[-1].lower(), pattern.lower())
    if pattern.endswith("/"):
        return path.startswith(pattern)
    return fnmatch.fnmatchcase(path, pattern)


def _loon_other_hit(p: List[str], c: Conn) -> bool:
    """端口、进程规则命不命中这个连接。"""
    t = p[0].upper()
    if t == "DEST-PORT":
        return c.port is not None and str(c.port) == p[1]
    return c.process is not None and loon_process_hit(p[1], c.process)


def _loon_like_route(local, remote, final, c: Conn, fx: Fixtures, dom_types, ip_types, norm, remote_ip_resolves=False,
                     trace: Optional[dict] = None):
    """先域名类、后 IP 类；同一类里本地规则先于订阅的远程规则（Loon 官方：本地 > 插件 > 订阅；域名规则先于 IP 规则）。
    远程规则之间按书写顺序；没有启用的（enabled 不是 true）不参加。
    remote_ip_resolves：远程规则里的 IP 段遇到域名连接时会不会先解析再比（Loon 的带 no-resolve，不会；Quantumult X 会）。
        “Loon 的带 no-resolve”说的是上游文件现在的内容，不是规定：tools/check_real_routes.py 每次读真实文件时数一遍、
        记进快照，tests/test_real_data.py 核对记录是 0（test_upstream_lists_have_no_ip_rule_that_would_make_loon_strict_resolve）。
    trace：给了一个字典时，域名连接为了判断 IP 规则而在本机解析过，就记 trace["resolved"] = True（严格版要保证它不发生）。"""
    drop_adblock = not fx.ads_on
    remote = [r for r in remote if str(r.get("enabled", "true")).strip() == "true"]

    def resolve(host):
        if trace is not None:
            trace["resolved"] = True
        return fx.resolve(host)
    def dom_ok(t, v, h):
        t = norm(t)
        return (t == "DOMAIN" and h == v) or (t == "DOMAIN-SUFFIX" and suffix_match(h, v)) or (t == "DOMAIN-KEYWORD" and v in h)

    if drop_adblock:
        first_ad = next((i for i, p in enumerate(local) if p[2] == "广告拦截"), len(local))
        local = [p for i, p in enumerate(local)
                 if p[2] != "广告拦截" and not (i < first_ad and p[1] in fx.exception_values)]
        remote = [r for r in remote if r["policy"] != "广告拦截"]
    # 端口、进程规则（2026-12-22，只有 Loon 有）。官方“规则”页：目标是域名时先匹配域名规则，没命中再解析、匹配 IP 规则，
    # “其他规则按配置顺序匹配，越靠前优先级越高”——它们和后面的域名规则谁先，没有说死。这里按“配置里写在前面的先”算：
    # 写在它们前面的局域网规则先看，再看它们，最后才是别的规则。真机上是不是这样，写进 Loon Mac 的真机步骤
    first = next((i for i, p in enumerate(local) if norm(p[0]).upper() in LOON_OTHER), None)
    if first is not None:
        for p in local[:first]:
            t = norm(p[0])
            if t in dom_types and c.host and dom_ok(p[0], p[1].lower(), c.host):
                return p[2]
            if t in ip_types and t != "GEOIP" and c.ip and in_cidrs(c.ip, [p[1]]):
                return p[2]
        for p in local:
            if norm(p[0]).upper() in LOON_OTHER and _loon_other_hit(p, c):
                return p[2]
    if c.host:
        for p in local:
            if norm(p[0]) in dom_types and dom_ok(p[0], p[1].lower(), c.host):
                return p[2]
        for r in remote:
            own = _own_list(r["url"])
            if own is not None:
                if any(dom_ok(t, v, c.host) for t, v in own):
                    return r["policy"]
            elif fx.remote_host_hit(r["url"], c.host):
                return r["policy"]
    ip = c.ip
    for p in local:
        t = norm(p[0])
        if t not in ip_types:
            continue
        cur = ip
        if cur is None and c.host:
            if "no-resolve" in p[3:]:
                continue
            cur = resolve(c.host)
        if cur is None:
            continue
        if t == "GEOIP":
            if fx.geoip_match(p[1], cur):
                return p[2]
        elif in_cidrs(cur, [p[1]]):
            return p[2]
    upstream = [r for r in remote if _own_list(r["url"]) is None]     # 自有文件里没有按 IP 判断的规则
    cur = ip
    if cur is None and c.host and remote_ip_resolves and upstream:
        cur = resolve(c.host)
    if cur is not None:
        for r in upstream:
            if fx.remote_ip_hit(r["url"], cur):
                return r["policy"]
    return final


def loon_route(conf: dict, c: Conn, fx: Fixtures, trace: Optional[dict] = None) -> str:
    return _loon_like_route(conf["local"], conf["remote"], conf["final"], c, fx, LOON_DOMAIN, LOON_IP,
                            lambda t: t, trace=trace)


QX_NORM = {"host": "DOMAIN", "host-suffix": "DOMAIN-SUFFIX", "host-keyword": "DOMAIN-KEYWORD",
           "ip-cidr": "IP-CIDR", "ip6-cidr": "IP-CIDR6", "geoip": "GEOIP"}


def parse_qx(text: str) -> dict:
    s = _sections(text)
    local, final = [], None
    for line in s.get("filter_local", []):
        parts = [x.strip() for x in line.split(",")]
        if parts[0] == "final":
            final = parts[1]
        else:
            local.append(parts)
    remote = []
    for line in s.get("filter_remote", []):
        parts = [x.strip() for x in line.split(",")]
        kv = dict(x.split("=", 1) for x in parts[1:])
        remote.append({"url": parts[0], "policy": kv["force-policy"].strip(), "enabled": kv.get("enabled", "true")})
    policies = {}
    for line in s.get("policy", []):
        kind, rest = line.split("=", 1)
        items = [x.strip() for x in rest.split(",")]
        policies[items[0]] = {"type": kind.strip(), "members": [x for x in items[1:] if "=" not in x],
                              "params": dict(x.split("=", 1) for x in items[1:] if "=" in x)}
    return {"local": local, "final": final, "remote": remote, "policies": policies, "sections": s}


def qx_route(conf: dict, c: Conn, fx: Fixtures, trace: Optional[dict] = None) -> str:
    """只算规则命中哪个策略名（审核第 5 轮 E04.3）：不看组的成员、组选哪个节点、测速、缓存，也不是 App 的行为。"""
    def norm(t):
        return QX_NORM.get(t, t)
    out = _loon_like_route(conf["local"], conf["remote"], conf["final"], c, fx, LOON_DOMAIN, LOON_IP, norm,
                           remote_ip_resolves=True, trace=trace)
    return {"direct": "DIRECT", "reject": "REJECT"}.get(out, out)
