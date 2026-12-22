"""局域网名字的解析路径：各端（2026-10-13 起含 Stash）都把局域网后缀交给系统 / 本地 DNS，而不是公共 DoH（审核 F04）；
sing-box 拨号时的解析也一样（审核 r9 的 F02）；mihomo 节点自己的服务器地址也一样（审核 r10 的 R10-F01）；
没被任何域名规则接住的域名只问境外 DNS（GPT 审核 r12 的第 10 点）；mihomo 上走代理组的产品域名也只问境外 DNS
（GPT 审核 r13 的 R13-F01，待决事项 16）；以及 mihomo 订阅上的健康检查间隔与组一致（审核 3.4）。"""
import json
import os
import sys
import unittest

import yaml

from helpers import LOON_CLIENTS, ROOT, is_simple, load_yaml, model_and_plan, outputs, parsed, text

from generator import emit_mihomo, emit_singbox, nodes as nodeconv, verify
from generator.model import build_plan, load, most_specific

sys.path.insert(0, os.path.join(ROOT, "tools"))
import dns_route_consistency as drc  # noqa: E402


# 完整版和简易版（2026-10-21）都查。简易版的 DNS 只差一处：mihomo、sing-box 的境外 DNS 经内部的“境外DNS”组去问
# （mihomo 写成地址后面的 #境外DNS，sing-box 是 dns-foreign 的 detour），见 foreign_servers、foreign_detour
MIHOMO_CLIENTS = ("mihomo-profile", "mihomo-core", "mihomo-simple-profile", "mihomo-simple-core")
SINGBOX_CLIENTS = ("singbox-1.14", "singbox-1.12", "singbox-simple-1.14", "singbox-simple-1.12")
STASH_ALL = ("stash", "stash-strict", "stash-simple", "stash-simple-strict")


def foreign_servers(client: str) -> list:
    """mihomo 的 nameserver（境外 DoH）应有的写法：完整版是统一源里的地址；简易版每个地址后面加 #内部组名。"""
    m, _ = model_and_plan()
    if is_simple(client):
        return [u + "#" + m.simple["foreign_dns_group"] for u in m.dns["foreign_doh"]]
    return list(m.dns["foreign_doh"])


def foreign_detour(client: str) -> str:
    """sing-box 的 dns-foreign 经哪个出站发出：完整版是国外默认；简易版是内部组。"""
    return model_and_plan()[0].simple["foreign_dns_group"] if is_simple(client) else "国外默认"


class _NotInAnySet:
    """静态检查不读上游集合：geosite: 的条目一律当作没命中，只看 nameserver-policy 里写明的域名。"""

    def why(self, host):
        return None


def mihomo_policy_matches(patterns, host: str) -> bool:
    """mihomo 域名通配符的含义，只实现策略里用到的两种写法（官方说明 https://wiki.metacubex.one/handbook/syntax/，
    v1.19.31 component/trie/domain.go）：“+.x” 匹配 x 本身和它下面任意多级；单独一个 “*” 只匹配不带点的名字。
    出现别的写法时报错——那时要先弄清它的含义，再决定这里怎么比。"""
    h = host.lower().rstrip(".")
    for pat in patterns:
        if pat == "*":
            if "." not in h:
                return True
        elif pat.startswith("+.") and not set("*+") & set(pat[2:]) and pat[2:]:
            if h == pat[2:] or h.endswith("." + pat[2:]):
                return True
        else:
            raise AssertionError(f"策略里出现了这里不认识的通配写法：{pat}")
    return False


class LanDns(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        m, _ = model_and_plan()
        cls.lan = list(m.project["lan"]["domain_suffix"])
        cls.hc = m.hc

    def test_mihomo_sends_lan_suffixes_to_system_dns_first(self):
        for client in MIHOMO_CLIENTS:
            dns = parsed(client)["dns"]
            policy = list(dns["nameserver-policy"].items())
            key, servers = policy[0]
            # 局域网后缀写在第一条（和下面的不带点的名字、产品域名那一层同在一棵域名树里，树里越具体越优先）
            self.assertEqual(key.split(","), ["+." + s for s in self.lan], client)
            self.assertEqual(servers, ["system"], client)
            self.assertTrue(dns.get("direct-nameserver-follow-policy"), f"{client}：DIRECT 连接的解析要跟随策略")
            # 交给 system 的只有三条：局域网后缀、不带点的名字（*）、上游 private 集合（2026-10-07 起，待决事项第 14 项方案二）
            self.assertEqual([k for k, v in policy if "system" in v], [key, "*", "geosite:private"], client)
            self.assertTrue(all(v == ["system"] for k, v in policy if "system" in v), client)

    def test_mihomo_node_servers_in_the_lan_use_system_dns(self):
        """审核 r10 的 R10-F01：mihomo 解析节点自己的服务器地址用 proxy-server-nameserver，它的例外另写在
        proxy-server-nameserver-policy 里，不看 nameserver-policy；direct-nameserver-follow-policy 也只管直连出口。所以：
          1. 两份 mihomo 产物都有 proxy-server-nameserver-policy：局域网后缀（+.x 的写法）和不带点的名字（单独的 *）交给 system；
          2. proxy-server-nameserver 还在——公网域名的节点由它解析；respect-rules 和这条策略也都要求它不为空；
             2026-12-06 起它是 node_server_dns（普通 DNS 223.5.5.5、119.29.29.29），以前是国内 DoH；
          3. nameserver-policy 里局域网那一条、direct-nameserver-follow-policy 不变（管访问目标的那一半，审核 F04）；
             2026-10-07 起访问目标那边也有“不带点的名字 → system”（待决事项第 14 项方案二），写法和节点这边相同。
        期望是按设计人工写的；官方内核的实际拨号结果另在 test_real_data 里对快照核对。"""
        m, _ = model_and_plan()
        suffixes = ",".join("+." + s for s in self.lan)
        for client in MIHOMO_CLIENTS:
            dns = parsed(client)["dns"]
            self.assertEqual(list(dns.get("proxy-server-nameserver-policy", {}).items()), [(suffixes, ["system"]), ("*", ["system"])], client)
            self.assertEqual(dns["proxy-server-nameserver"], ["223.5.5.5", "119.29.29.29"], client)
            self.assertEqual(dns["proxy-server-nameserver"], list(m.dns["node_server_dns"]), client)
            self.assertTrue(dns["proxy-server-nameserver"], client)
            self.assertTrue(dns["respect-rules"], client)
            self.assertEqual(list(dns["nameserver-policy"].items())[0], (suffixes, ["system"]), client)
            self.assertEqual(list(dns["nameserver-policy"].items())[1], ("*", ["system"]), client)
            self.assertTrue(dns["direct-nameserver-follow-policy"], client)

    def test_mihomo_and_singbox_agree_on_what_a_lan_name_is(self):
        """两个内核的写法不同（mihomo：策略里的通配符；sing-box：生成时用 is_lan_name 判断），对同一个节点服务器名字的
        归类必须相同。两份人工写的拨号用例（cases.yaml 的 mihomo_dial、singbox_dial）也必须是同一批名字、对应的期望。
        IP 地址形式的服务器不查 DNS，不在比较范围里。"""
        patterns = [x for key in parsed("mihomo-core")["dns"]["proxy-server-nameserver-policy"] for x in key.split(",")]
        names = ["gateway.lan", "a.b.local", "proxy.home.arpa", "x.localdomain", "localhost", "printer.localhost", "homeproxy", "nas",
                 "ROUTER", "Gateway.LAN", "lan", "local", "home.arpa", "nas.lan.",
                 "node.example.com", "lan.example.com", "evil-lan.com", "notlan.org", "example.arpa", "home.arpa.example.com",
                 "a.lan.cn", "localhost.example.com", "xn--fiqs8s.example"]
        lan_names = [h for h in names if emit_singbox.is_lan_name(h, self.lan)]
        self.assertEqual(len(lan_names), 14, lan_names)
        for host in names:
            self.assertEqual(mihomo_policy_matches(patterns, host), emit_singbox.is_lan_name(host, self.lan), host)
        cases = load_yaml("cases.yaml")
        same = {"dns-local": "system", "dns-cn": "domestic", "dns-node": "domestic", "dns-foreign": "foreign", "none": "none"}
        self.assertEqual([(c["kind"], c.get("server"), c.get("host"), same[c["expect"]]) for c in cases["singbox_dial"]],
                         [(c["kind"], c.get("server"), c.get("host"), c["expect"]) for c in cases["mihomo_dial"]])
        nodes = [c for c in cases["mihomo_dial"] if c["kind"] == "node"]
        self.assertTrue(any("." not in c["server"] for c in nodes), "要有不带点的节点服务器名字")
        for c in nodes:
            self.assertEqual(mihomo_policy_matches(patterns, c["server"]), c["expect"] == "system", c["server"])
            self.assertEqual(emit_singbox.is_lan_name(c["server"], self.lan), c["expect"] == "system", c["server"])

    def test_lan_suffix_list_also_drives_node_server_resolution(self):
        """公司自己的内网后缀（不在默认那几个里）加进 lan.domain_suffix 之后：mihomo 的两条策略（访问目标的、节点服务器的）
        都带上它；sing-box 把这个后缀下的节点服务器也交给系统 DNS。“改一处、各端同步”对节点服务器同样成立。"""
        m = load(ROOT, include_local=False)
        m.project["lan"]["domain_suffix"] = list(m.project["lan"]["domain_suffix"]) + ["corp.example"]
        plan = build_plan(m)
        suffixes = ",".join("+." + s for s in self.lan + ["corp.example"])
        for flavor in ("core", "profile"):
            text = emit_mihomo.build(m, plan, flavor)
            self.assertEqual(verify.check_mihomo(text), [], flavor)
            dns = yaml.safe_load(text)["dns"]
            self.assertEqual(list(dns["nameserver-policy"])[0], suffixes, flavor)
            self.assertEqual(list(dns["proxy-server-nameserver-policy"]), [suffixes, "*"], flavor)
        proxies = [{"name": "公司里的节点", "type": "socks5", "server": "proxy.corp.example", "port": 1080},
                   {"name": "公网上的节点", "type": "socks5", "server": "proxy.corp.example.com", "port": 1080}]
        conv, report, renamed = nodeconv.convert(proxies, emit_singbox.reserved_tags(m))
        self.assertEqual(report, [])
        conf = json.loads(emit_singbox.build(m, plan, "1.14", nodes=conv, renamed=renamed))
        by_server = {o["server"]: o for o in conf["outbounds"] if "server" in o}
        self.assertEqual(by_server["proxy.corp.example"].get("domain_resolver"), emit_singbox.LOCAL_DNS_TAG)
        self.assertEqual(by_server["proxy.corp.example.com"].get("domain_resolver"), emit_singbox.NODE_DNS_TAG)
        # 没有改动公用的那份模型
        self.assertEqual(list(model_and_plan()[0].project["lan"]["domain_suffix"]), self.lan)

    def test_singbox_uses_local_dns_for_lan_suffixes(self):
        for client in SINGBOX_CLIENTS:
            dns = parsed(client)["dns"]
            local_tags = {s["tag"] for s in dns["servers"] if s.get("type") == "local" or s.get("address") == "local"}
            first = dns["rules"][0]
            self.assertEqual(sorted(first.get("domain_suffix", [])), sorted(self.lan), client)
            self.assertIn(first["server"], local_tags, client)

    def test_singbox_dial_time_resolution_of_lan_names(self):
        """审核 r9 的 F02：sing-box 拨号时解析名字不经过 dns.rules，用的是出站自己的 domain_resolver，没有就用
        route.default_domain_resolver（国内 DoH）。所以：
          1. 节点的服务器地址是局域网里的名字 → 这个节点带 domain_resolver，指向系统 DNS；公网名字的节点指向 dns-node
             （查节点域名专用的普通 DNS，2026-12-06 使用者定的；以前不带）；IP 地址的节点不带；
          2. 域名形式的局域网目标 → 在交给直连之前，有一条用系统 DNS 解析它的 resolve 规则；
          3. 默认解析器不变（dns-cn：直连出站等别的拨号照旧），dns-node 是普通 DNS、地址是 node_server_dns 的第一个。
        期望来自 cases.yaml 的 singbox_dial（人工写的）；官方内核的实际拨号结果另在 test_real_data 里对快照核对。"""
        m, plan = model_and_plan()
        cases = load_yaml("cases.yaml")["singbox_dial"]
        node_cases = [c for c in cases if c["kind"] == "node"]
        proxies = [{"name": f"节点 {i}", "type": "socks5", "server": c["server"], "port": 1080} for i, c in enumerate(node_cases)]
        proxies += [{"name": "地址节点", "type": "socks5", "server": "192.0.2.7", "port": 1080},
                    {"name": "地址节点 v6", "type": "socks5", "server": "2001:db8::7", "port": 1080}]
        conv, report, renamed = nodeconv.convert(proxies, emit_singbox.reserved_tags(m))
        self.assertEqual(report, [])
        for variant, simple in (("1.14", False), ("1.12", False), ("1.14", True), ("1.12", True)):
            text = emit_singbox.build(m, plan, variant, nodes=conv, renamed=renamed, simple=simple)
            conf = json.loads(text)
            self.assertEqual(verify.check_singbox(text), [], variant)
            local = [s["tag"] for s in conf["dns"]["servers"] if s.get("type") == "local"]
            self.assertEqual(local, [emit_singbox.LOCAL_DNS_TAG])
            by_server = {o["server"]: o for o in conf["outbounds"] if "server" in o}
            for c in node_cases:
                want = {"dns-local": emit_singbox.LOCAL_DNS_TAG, "dns-node": emit_singbox.NODE_DNS_TAG}[c["expect"]]
                self.assertEqual(by_server[c["server"]].get("domain_resolver"), want, f"{variant} {c['server']}")
            for ip in ("192.0.2.7", "2001:db8::7"):
                self.assertNotIn("domain_resolver", by_server[ip], ip)
            self.assertEqual(conf["route"]["default_domain_resolver"], "dns-cn", "默认解析器不变")
            node_dns = [s for s in conf["dns"]["servers"] if s["tag"] == emit_singbox.NODE_DNS_TAG]
            self.assertEqual(node_dns, [{"type": "udp", "tag": "dns-node", "server": "223.5.5.5"}], variant)
            direct = [o for o in conf["outbounds"] if o["type"] == "direct"]
            self.assertEqual(direct, [{"type": "direct", "tag": "DIRECT"}],
                             "直连出站不单独指定解析器：直连的公网域名用默认解析器（国内 DNS），局域网名字靠前面那条 resolve 规则")
            rules = conf["route"]["rules"]
            i_resolve = next(i for i, r in enumerate(rules)
                             if r.get("action") == "resolve" and r.get("server") == emit_singbox.LOCAL_DNS_TAG)
            self.assertEqual(sorted(rules[i_resolve]["domain_suffix"]), sorted(self.lan), variant)
            i_direct = next(i for i, r in enumerate(rules) if r.get("outbound") == "DIRECT" and "lan" in r.get("domain_suffix", []))
            self.assertLess(i_resolve, i_direct, "先解析、再交给直连")
            self.assertEqual([r for r in rules[:i_resolve] if "outbound" in r], [], "它前面只有 sniff / hijack-dns 这类动作")
        # 没有节点的公开模板里同样有这条 resolve 规则
        for client in SINGBOX_CLIENTS:
            self.assertTrue(any(r.get("action") == "resolve" and r.get("server") == emit_singbox.LOCAL_DNS_TAG
                                for r in parsed(client)["route"]["rules"]), client)

    def test_what_counts_as_a_lan_name(self):
        lan = self.lan
        for host in ("gateway.lan", "a.b.local", "proxy.home.arpa", "x.localdomain", "localhost", "nas", "ROUTER", "Gateway.LAN", "nas.lan."):
            self.assertTrue(emit_singbox.is_lan_name(host, lan), host)
        for host in ("node.example.com", "lan.example.com", "evil-lan.com", "notlan.org", "192.168.1.1", "::1", "[fe80::1]", ""):
            self.assertFalse(emit_singbox.is_lan_name(host, lan), host)

    def test_loon_and_qx_use_system_dns_for_lan_suffixes(self):
        for client in ("loon", "loon-strict", "loon-simple", "loon-simple-strict"):
            host = parsed(client)["sections"]["Host"]
            self.assertEqual([h for h in host if h.endswith("= server:system")],
                             [f"*.{s} = server:system" for s in self.lan], client)
        for client in ("quantumultx", "quantumultx-strict", "quantumultx-simple", "quantumultx-simple-strict"):
            qx = parsed(client)["sections"]["dns"]
            self.assertEqual([x for x in qx if x.endswith("/system")], [f"server=/*.{s}/system" for s in self.lan], client)

    def test_stash_uses_system_dns_for_lan_suffixes(self):
        """Stash（2026-10-13）：同一份局域网后缀，nameserver-policy 里每个后缀交给 system，fake-ip-filter 里拿真实地址，
        规则第 2 段固定直连。不带点的名字和上游 private 集合没有像 mihomo 那样交给 system（第 14 项使用者选的是只改 mihomo；
        文档没写单独一个 * 的意思；geosite: 写法目标版本 iOS 3.4.0 / macOS 4.2.0 支持，更早的不支持），见 docs/06。"""
        for client in STASH_ALL:
            c = parsed(client)
            self.assertEqual(c["dns"]["nameserver-policy"], {"+." + s: "system" for s in self.lan}, client)
            for s in self.lan:
                self.assertIn("+." + s, c["dns"]["fake-ip-filter"], client)
                self.assertIn(f"DOMAIN-SUFFIX,{s},DIRECT", c["rules"], client)
            self.assertNotIn("*", c["dns"]["nameserver-policy"], client)

    def test_mihomo_unmatched_names_ask_only_the_foreign_doh(self):
        """GPT 审核 r12 的第 10 点（交接时也列为下一版要补的）：没被任何域名规则接住的域名只问境外 DNS——把设计约束直接写成断言。
        以前这一条只靠官方内核的记录：把默认的 DNS 换成国内的（变异 M91），离线测试只报“官方内核的记录过期”，
        要重跑 tools/check_real_routes.py 才看得到具体错在哪。mihomo 上这类域名的查询（设备发来的地址以外的类型、
        为判断最后的 GEOIP,CN 而做的解析）都交给 nameserver，所以：
          1. nameserver 就是统一源里的境外 DoH（source/project.yaml 的 dns.foreign_doh）；
          2. respect-rules 开着：这些 DoH 连接按规则走，落到国外默认，从代理出去；
          3. 没有 fallback：境外查询失败时不安排别的服务器（mihomo v1.19.31 dns/resolver.go 的 ipExchange：没有 fallback 时直接返回）。
        官方内核的实际去向仍由 tools/check_real_routes.py 核对、记进快照。"""
        m, _ = model_and_plan()
        for client in MIHOMO_CLIENTS:
            dns = parsed(client)["dns"]
            self.assertEqual(dns["nameserver"], foreign_servers(client), f"{client}：默认的 nameserver 必须是境外 DoH")
            # 完整版：这些 DoH 连接按规则走（respect-rules），落到国外默认、从代理出去；简易版：地址后面写了组名，经那个组出去
            # （写了组名的地址 respect-rules 不再管，v1.19.31 config/config.go 的 parseNameServer）
            self.assertTrue(dns["respect-rules"], f"{client}：境外 DoH 的连接要按规则走（经代理）")
            for key in ("fallback", "fallback-filter"):
                self.assertNotIn(key, dns, f"{client}：境外查询不安排 {key}")

    def test_singbox_unmatched_names_ask_only_dns_foreign(self):
        """同上，sing-box 这一边（变异 M92、M99）。没被域名规则接住的域名，路由里靠一条不带匹配条件的 resolve 动作解析，
        再按解析出的 IP 判断是不是国内；设备发来的地址以外的查询类型落到 DNS 的 final。所以：
          1. 不带匹配条件的 resolve 正好一条，用 dns-foreign；它排在国内 / 国外域名集合之后、国内 IP 那条之前；
          2. 局域网专用的那条 resolve（带 domain_suffix）用 dns-local——它不在这条约束里，不能要求成 dns-foreign；
          3. dns-foreign 是统一源里的境外 DoH，经“国外默认”发出（detour），DNS 的 final 也是它。"""
        m, _ = model_and_plan()
        foreign_host = m.dns["foreign_doh"][0].split("://", 1)[1].split("/", 1)[0]
        for client in SINGBOX_CLIENTS:
            c = parsed(client)
            rules = c["route"]["rules"]
            resolves = [(i, r) for i, r in enumerate(rules) if r.get("action") == "resolve"]
            generic = [(i, r) for i, r in resolves if set(r) == {"action", "server"}]
            self.assertEqual(len(generic), 1, f"{client}：不带匹配条件的 resolve 应该正好一条")
            i, r = generic[0]
            self.assertEqual(r["server"], "dns-foreign", f"{client}：没被域名规则接住的域名只能交给境外 DNS 解析")
            at = {x["rule_set"]: k for k, x in enumerate(rules) if "rule_set" in x and "outbound" in x}
            self.assertLess(max(at["geosite-cn"], at["geosite-geolocation-!cn"]), i, f"{client}：先按域名集合判断，接不住的才解析")
            self.assertLess(i, at["geoip-cn"], f"{client}：解析完再判断是不是国内 IP")
            self.assertEqual([x["server"] for _, x in resolves if set(x) != {"action", "server"}], [emit_singbox.LOCAL_DNS_TAG],
                             f"{client}：带匹配条件的 resolve 只有局域网那一条，用系统 DNS")
            servers = {s["tag"]: s for s in c["dns"]["servers"]}
            fs = servers["dns-foreign"]
            self.assertEqual((fs["type"], fs["server"], fs.get("detour")), ("https", foreign_host, foreign_detour(client)),
                             f"{client}：dns-foreign 必须是境外 DoH，并且经{foreign_detour(client)}发出")
            self.assertEqual(c["dns"]["final"], "dns-foreign", client)

    def test_policy_lookup_follows_mihomos_domain_trie(self):
        """核对工具（tools/dns_route_consistency.py 的 mihomo_policy）按 mihomo 的方式查 nameserver-policy：相邻的域名写法
        合成一棵树，越具体的越优先、不看先后；精确写法不管子域；*. 只管下一级；geosite: 的条目按顺序（变异 M104）。
        期望按 v1.19.31 component/trie/domain.go 的 search 人工写出。"""
        F, D = ["境外"], ["国内"]
        conf = {"dns": {"nameserver-policy": {"+.a.com": F, "+.b.a.com": D, "x.b.a.com": F, "*.c.com": D, "geosite:cn": D}}}
        sets = {"cn": _NotInAnySet()}
        for host, want in (("a.com", F), ("y.a.com", F), ("b.a.com", D), ("z.b.a.com", D), ("x.b.a.com", F),
                           ("w.x.b.a.com", D), ("c.com", None), ("q.c.com", D), ("r.q.c.com", None), ("other.org", None)):
            self.assertEqual(drc.mihomo_policy(conf, host, sets), want, host)

    def test_domain_trie_checks_patterns_like_mihomo(self):
        """核对工具的域名树检查写法和内核一样严（v1.19.31 component/trie/domain.go 的 ValidAndSplitDomain）：内核加载配置时会拒绝的
        写法，这里插入时也报错；查不合格的名字当作没有命中（2026-10-13，GPT 审核 r14 的建议 S02：以前这里先去掉两头的空白、
        对 +. 开头的写法不检查，内核会拒绝的写法这里也能插进去）。期望按那个函数的源码逐条人工写出。"""
        for bad in (" a.com", "a.com ", "a..com", "a.com.", "", ".", "+", "+.", "a.+.com", "+a.com", "+.a..com", "*a.com", "a*.com",
                    "a.*b.com", "+.a.com ", "+.a.com."):
            with self.assertRaises(ValueError, msg=repr(bad)):
                drc.DomainTrie().insert(bad, ["x"])
        for good in ("a.com", "+.a.com", "*.a.com", ".a.com", "*", "lan", "A.COM"):
            drc.DomainTrie().insert(good, ["x"])
        t = drc.DomainTrie()
        t.insert("+.a.com", ["x"])
        self.assertEqual(t.search("b.a.com"), ["x"])
        self.assertEqual(t.search("b.a.com."), ["x"])          # 内核查之前去掉问题名字末尾的点（dns/util.go 的 msgToDomain）
        for miss in (" b.a.com", "b..a.com", ".a.com", ""):
            self.assertIsNone(t.search(miss), repr(miss))

    def test_mihomo_product_names_go_to_the_foreign_dns(self):
        """GPT 审核 r13 的 R13-F01（待决事项 16，用户 2026-10-07 选了改）：mihomo 转发 UDP、经 WireGuard 这类出口时，会用默认解析器
        在本机解析目标域名，按 nameserver-policy 选服务器。所以 nameserver-policy 上的归类必须和路由一致：
          1. 第一条是局域网后缀 → system，接着是不带点的名字（*）→ system、要真实地址的名单 → 国内 DNS；最后两条是
             geosite:private → system、geosite:cn → 国内 DNS（2026-10-07 待决事项第 14、15 项）；中间只有域名写法（产品域名那一层）；
          2. 每条产品规则（含误杀例外）的值和它的一个子域：路由交给默认走代理的组的，nameserver-policy 交给境外 DNS（和 nameserver
             是同一份）；交给默认直连的组的（国内直连、Apple 那几个组），nameserver-policy 不能交给境外 DNS——mihomo 的直连连接
             也按这份策略解析，交给境外 DNS 会变慢。
        路由用 generator.model.most_specific（更具体的规则优先），DNS 用核对工具的域名树查找（上一项测试核对它）。
        官方内核的实际去向另由 tools/check_real_routes.py 的“出站时的解析”核对、记进快照（变异 M102、M103）。"""
        m, plan = model_and_plan()
        # 首选“国内直连”组的也算（2026-12-06 起 Apple AI、Apple Push）。这里按组的 default 自己算，不用 generator 的 direct_by_default：
        # 那个判断写错时（例如又只认 DIRECT），生成器和这里会一起错、查不出来（变异 M296）
        direct = {g.name for g in m.groups if g.default in ("DIRECT", "国内直连")} | {"DIRECT"}
        self.assertTrue({"Apple AI", "Apple Push"} <= direct)
        rules = [r for r in plan.exceptions + plan.product_for("mihomo") if r.kind in ("domain", "suffix")]
        self.assertGreater(len(rules), 500)
        sets = {"cn": _NotInAnySet(), "private": _NotInAnySet()}
        for client in MIHOMO_CLIENTS:
            conf = parsed(client)
            dns = conf["dns"]
            keys = list(dns["nameserver-policy"])
            self.assertEqual(keys[-2:], ["geosite:private", "geosite:cn"], client)
            self.assertEqual(dns["nameserver-policy"]["geosite:cn"], list(m.dns["domestic_doh"]), client)
            self.assertEqual(dns["nameserver-policy"]["geosite:private"], ["system"], client)
            self.assertEqual(dns["nameserver-policy"][keys[0]], ["system"], client)
            self.assertFalse([k for k in keys[1:-2] if ":" in k or "," in k], f"{client}：中间只能是一条一条的域名写法")
            # 要真实地址的名单：路由固定直连，DNS 交给国内（待决事项第 15 项）
            for r in plan.real_ip_direct:
                pat = ("+." + r.value) if r.kind == "suffix" else r.value
                self.assertEqual(dns["nameserver-policy"].get(pat), list(m.dns["domestic_doh"]), f"{client} {pat}")
                self.assertIn(f"{'DOMAIN-SUFFIX' if r.kind == 'suffix' else 'DOMAIN'},{r.value},DIRECT", conf["rules"], client)
            foreign = foreign_servers(client)
            self.assertEqual(dns["nameserver"], foreign, client)
            wrong = []
            checked = {True: 0, False: 0}
            for r in rules:
                for host in ([r.value, "probe-x1." + r.value] if r.kind == "suffix" else [r.value]):
                    route = most_specific(rules, host).target
                    got = drc.mihomo_policy(conf, host, sets)
                    proxied = route not in direct
                    checked[proxied] += 1
                    if proxied and got != foreign:
                        wrong.append(f"{host} → {route}（默认走代理），nameserver-policy 却是 {got}")
                    if not proxied and got == foreign:
                        wrong.append(f"{host} → {route}（默认直连），nameserver-policy 却交给境外 DNS")
            self.assertEqual(wrong[:10], [], client)
            self.assertGreater(checked[True], 500, client)
            self.assertGreater(checked[False], 50, client)

    def test_mihomo_provider_health_check_matches_groups(self):
        """订阅上的检查间隔和组上的一致（mihomo 按订阅上的检查；简易版两边都是 1 小时，完整版 300 秒）。"""
        simple_iv = model_and_plan()[0].simple["health_check_interval_s"]
        for client in MIHOMO_CLIENTS:
            want = simple_iv if is_simple(client) else self.hc["interval_s"]
            conf = parsed(client)
            for name, prov in conf.get("proxy-providers", {}).items():
                self.assertEqual(prov["health-check"]["interval"], want, f"{client} {name}")
            groups = [g for g in conf["proxy-groups"] if "interval" in g]
            self.assertTrue(groups, client)
            for g in groups:
                self.assertEqual(g["interval"], want, f"{client} {g['name']}")


class NodeServerDns(unittest.TestCase):
    """用 proxy-providers 引进订阅的完整配置（mihomo、Stash）和 sing-box：查节点服务器域名只用一组普通 DNS（223.5.5.5、
    119.29.29.29，2026-12-06 起），节点仍写域名、不写死 IP，访问目标怎么解析不变。当时以为这和使用者机场自带的配置一样，其实
    不一样（project.yaml 的 node_server_dns）；FlClash 的脚本、Stash 的覆写用机场自己的，由 test_flclash、test_stash 查。
    Quantumult X 没有只管节点的设置（官方 sample.conf：写了 doh-server 时普通 DNS 只用于绑定了域名的那几条），不改（docs/06）。
    Loon 2026-12-21 起不写（第三轮真机 L-DNS-01，见下面 test_loon_subscription_lines）。"""

    WANT = ["223.5.5.5", "119.29.29.29"]

    def test_the_group_is_written_once_in_the_rule_source(self):
        m, _ = model_and_plan()
        self.assertEqual(list(m.dns["node_server_dns"]), self.WANT)

    def test_mihomo_and_stash(self):
        for client in MIHOMO_CLIENTS + STASH_ALL:
            dns = yaml.safe_load(text(client))["dns"]
            self.assertEqual(dns.get("proxy-server-nameserver"), self.WANT, client)
            # 访问目标的那一半不变
            self.assertTrue(all(str(x).startswith("https://") for x in dns["nameserver"]), client)

    def test_loon_subscription_lines(self):
        """2026-12-21 起 Loon 订阅行不写 server-dns（第三轮真机 L-DNS-01，docs/08）：官方“订阅”页
        （https://nsloon.app/docs/Node/subscription）写的顺序里，主配置给订阅指定的 server-dns 排在订阅自带的 [DNS] 前面，
        命中以后查不到也不往下退。使用者的机场订阅自带 DNS 和 Host，我们写的这一项把它盖掉，Mac 上 20 个节点 0 个能用、
        删掉后 19/20；iPhone 上反过来加回去也全失败。五份 Loon 共用这一行，一起改。占位订阅默认停用（J17）。"""
        for client in LOON_CLIENTS + ("loon-jiakuan",):
            t = text(client) if client != "loon-jiakuan" else outputs()["loon/loon-jiakuan.conf"]
            section = t.split("\n[Remote Proxy]\n", 1)[1].split("\n[", 1)[0]
            subs = [ln for ln in section.splitlines() if ln and not ln.startswith("#")]
            self.assertTrue(subs, client)
            # 托管导入的“全覆盖更新”会冲掉 App 里加的订阅（第三轮真机 J23/C44），占位订阅那一段写明
            self.assertIn("关掉“全覆盖更新”", section, client)
            for ln in subs:
                self.assertNotIn("server-dns", ln, f"{client}：{ln}")
                self.assertTrue(ln.endswith(", udp=true, fast-open=false, vmess-aead=true, enabled=false"),
                                f"{client}：占位订阅应默认停用：{ln}")
            # 局域网里的名字仍由系统 DNS 解析：主配置的 [Host] 排在全局 DNS 前面（官方“订阅”页的匹配顺序）
            host = t.split("\n[Host]\n", 1)[1].split("\n[", 1)[0]
            self.assertIn("*.lan = server:system", host, client)
            # 全局 DNS 不变（访问目标的那一半）
            self.assertIn("doh-server = https://223.5.5.5/dns-query,https://1.12.12.12/dns-query", t, client)

    def test_loon_pre_write_check_catches_subscription_lines(self):
        """写盘前检查（verify.check_loon）五份 Loon 都拦：加回 server-dns、占位订阅开着、真订阅关着、enabled 写两次、订阅重名。"""
        sub = "订阅1 = https://REPLACE-ME.invalid/请替换为你的订阅链接, udp=true, fast-open=false, vmess-aead=true, enabled=false"
        real = "订阅1 = https://example.com/s, udp=true, fast-open=false, vmess-aead=true, enabled="
        bad = {
            "加回 server-dns": (sub + ', server-dns="223.5.5.5,119.29.29.29"', "写了 server-dns"),
            "占位订阅开着": (sub.replace("enabled=false", "enabled=true"), "enabled 应是 false"),
            "真订阅关着": (real + "false", "enabled 应是 true"),
            "enabled 写两次": (sub + ", enabled=true", "enabled 写了 2 次"),
            "订阅重名": (sub + "\n" + sub, "Loon 订阅重名"),
        }
        for client in LOON_CLIENTS + ("loon-jiakuan",):
            t = text(client) if client != "loon-jiakuan" else outputs()["loon/loon-jiakuan.conf"]
            home = client == "loon-jiakuan"
            self.assertEqual([p for p in verify.check_loon(t, home=home) if "[Remote Proxy]" in p or "订阅重名" in p], [],
                             client)
            self.assertEqual(t.count(sub), 1, client)
            for label, (line, want) in bad.items():
                problems = verify.check_loon(t.replace(sub, line), home=home)
                self.assertTrue([p for p in problems if want in p], f"{client}：{label} 没拦住：{problems}")
                self.assertFalse([p for p in problems if "https://" in p], f"{client}：报错里不该有链接")
        # 真订阅开着不报
        t = text("loon").replace(sub, real + "true")
        self.assertEqual([p for p in verify.check_loon(t) if "[Remote Proxy]" in p], [])

    def test_loon_private_subscription_is_enabled(self):
        """填了真订阅（dist/private，source/local.yaml）的那一行照旧启用，也不带 server-dns。"""
        from generator import emit_loon
        m, p = model_and_plan()
        t = emit_loon.build(m, p, sub_urls=["https://example.com/a", "https://example.com/b"])
        section = t.split("\n[Remote Proxy]\n", 1)[1].split("\n[", 1)[0]
        subs = [ln for ln in section.splitlines() if ln and not ln.startswith("#")]
        self.assertEqual(subs, ["订阅1 = https://example.com/a, udp=true, fast-open=false, vmess-aead=true, enabled=true",
                                "订阅2 = https://example.com/b, udp=true, fast-open=false, vmess-aead=true, enabled=true"])

    def test_singbox_template_has_the_node_resolver(self):
        for client in SINGBOX_CLIENTS:
            conf = json.loads(text(client))
            self.assertIn({"type": "udp", "tag": "dns-node", "server": "223.5.5.5"}, conf["dns"]["servers"], client)
            self.assertEqual(conf["route"]["default_domain_resolver"], "dns-cn", client)
            self.assertFalse([r for r in conf["dns"]["rules"] if r.get("server") == "dns-node"],
                             f"{client}：dns-node 只给节点用，DNS 规则不该指向它")


if __name__ == "__main__":
    unittest.main()
