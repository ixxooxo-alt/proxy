"""FlClash 的扩展脚本（dist/flclash/，2026-12-22）：机场的订阅直接导入，再挂上这个脚本。
脚本在 FlClash 0.9.7 里由内核运行（QuickJS），这里用 node 真跑（tests/flclash_run.js）；机器上没有 node 时这几类跳过并写明。
真内核的实验在 handoff/notes/r23_design/flclash_live/nodedns.py。假机场、假节点、假 DNS 的名字都是编的。"""
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

import yaml

from helpers import ROOT, outputs, simple_spec
from generator import verify
import test_mix_by_number as mix

NODE = shutil.which("node")
SCRIPTS = {"家宽版": ("flclash/flclash-jiakuan.js", "mihomo/mihomo-jiakuan-profile.yaml"),
           "简易版": ("flclash/flclash-simple.js", "mihomo/mihomo-simple-profile.yaml")}
OUR_NODE_DNS = ["223.5.5.5", "119.29.29.29"]        # source/project.yaml 的 node_server_dns
SEVEN = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]


LINK = "https://REPLACE-ME.invalid/backup"


def run(edition, configs, link="", names=("备用", ""), dns="", hosts=""):
    """每份机场配置交给脚本的 main 跑一遍，返回 [改好的配置，或者 {"error": 说明}]。link、names：填进脚本里的备用机场链接、备用机场和主机场的名字；
    dns、hosts：备用机场自己的 DNS、hosts 那几行。"""
    return run_text(filled(edition, link, names, dns, hosts), configs)


def filled(edition, link="", names=("备用", ""), dns="", hosts=""):
    text = outputs()[SCRIPTS[edition][0]]
    for what, value in zip(("备用机场链接", "备用机场名字", "主机场名字", "备用机场DNS"), (link, *names, dns)):
        text = re.sub(rf'^const {what} = ".*?";', lambda _, a=what, b=value: f"const {a} = {json.dumps(b)};", text, flags=re.M)
    return text.replace("const 备用机场hosts = ``;", f"const 备用机场hosts = `{hosts}`;")


def run_text(text, configs):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "script.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(text)
        r = subprocess.run([NODE, os.path.join(ROOT, "tests", "flclash_run.js"), path], input=json.dumps(configs),
                           capture_output=True, text=True, encoding="utf-8", timeout=120)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def node(name, server="entry1.airport.example", **more):
    return {"name": name, "type": "anytls", "server": server, "port": 443, "password": "x", **more}


NODES = [node("香港 01"), node("台湾 01"), node("台湾 05 家宽"), node("日本 01"), node("日本 08 家宽"), node("新加坡 01"),
         node("新加坡 12 家宽"), node("韩国 01 家宽"), node("美国 10 家宽"), node("美国 01"), node("英国 01")]


def airport(dns=None, hosts=None, **more):
    c = {"mixed-port": 7890, "mode": "rule", "proxies": NODES, "proxy-groups": [{"name": "Proxy", "type": "select", "proxies": ["香港 01"]}],
         "rules": ["MATCH,Proxy"], **more}
    return {**c, **({"dns": dns} if dns else {}), **({"hosts": hosts} if hosts else {})}


def groups_of(config):
    return {g["name"]: g for g in config["proxy-groups"]}


def reach(config, name, seen=()):
    """从这个组一路往下能碰到的节点和内置出口。"""
    groups = groups_of(config)
    if name not in groups:
        return {name}
    return set() if name in seen else {y for x in groups[name]["proxies"] for y in reach(config, x, seen + (name,))}


@unittest.skipUnless(NODE, "这台机器上没有 node，脚本没有真跑")
class SameAsYaml(unittest.TestCase):
    """脚本跑出来的组、规则、DNS、顶层设置和同一版的 YAML（mihomo 按它自己的写法筛出来的）完全一样。"""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_icu
        cls.names = [n for n in check_icu.sample_names()[0] if not n.endswith("·无可用节点")]    # 我们自己的占位节点名除外

    def test_same(self):
        for edition, (_, twin) in SCRIPTS.items():
            got = run(edition, [{"proxies": [node(n, f"n{i}.airport.example") for i, n in enumerate(self.names)]}])[0]
            self.assertNotIn("error", got, edition)
            want = yaml.safe_load(outputs()[twin])
            for key in sorted(set(want) - {"proxies", "proxy-providers", "proxy-groups"}):
                self.assertEqual(got[key], want[key], f"{edition} {key}")
            self.assertEqual(list(got["dns"]["nameserver-policy"]), list(want["dns"]["nameserver-policy"]), edition)
            self.assertEqual(sorted(set(got) - set(want) - {"proxies"}), ["hosts"], edition)
            self.assertEqual([p["name"] for p in got["proxies"]], self.names + [p["name"] for p in want.get("proxies") or []], edition)
            a, b = groups_of(got), groups_of(want)
            self.assertEqual(list(a), list(b), edition)
            for name, g in b.items():
                self.assertEqual(a[name]["proxies"], verify._mihomo_members(g, self.names) or ["REJECT"], f"{edition} {name}")
                self.assertEqual({k: v for k, v in a[name].items() if k != "proxies"},
                                 {k: v for k, v in g.items() if k not in ("proxies", "include-all-providers", "filter", "empty-fallback", "exclude-type")},
                                 f"{edition} {name}")


@unittest.skipUnless(NODE, "这台机器上没有 node，脚本没有真跑")
class Groups(unittest.TestCase):
    def test_claude_openai_paypal(self):
        """使用者 2026-12-22 定的：Claude 不走直连、不走香港；OpenAI 没有香港节点；PayPal 只有美国家宽；一个节点都没有时拒绝，不直连。"""
        for edition in SCRIPTS:
            full, bare = run(edition, [airport(), airport(proxies=[node("香港 01")])])
            for name in ("Claude", "OpenAI", "PayPal"):
                self.assertFalse({"香港 01", "DIRECT"} & reach(full, name), f"{edition} {name}")
                self.assertFalse([x for x in reach(bare, name) if x != "REJECT" and not x.endswith("·无可用节点")], f"{edition} {name}")
            claude = {x for x in reach(full, "Claude") if not x.endswith("·无可用节点") and x != "REJECT"}
            home = {"新加坡 12 家宽", "台湾 05 家宽", "日本 08 家宽", "美国 10 家宽", "韩国 01 家宽"}
            self.assertEqual(claude, home if edition == "家宽版" else {p["name"] for p in NODES} - {"香港 01", "英国 01"}, edition)
            self.assertEqual({x for x in reach(full, "PayPal") if not x.endswith("·无可用节点") and x != "REJECT"}, {"美国 10 家宽"}, edition)
            default = groups_of(full)["国外默认"]["proxies"]                     # 七个地区组，后面接全部节点
            self.assertEqual((sorted(default[:7]), default[7:]), (sorted(SEVEN), [p["name"] for p in NODES]), edition)

    def test_every_member_exists(self):
        """组里写到的、规则交给的，都是配置里有的组、节点或内置出口：少一个 FlClash 0.9.7 就拒绝整份配置。"""
        for edition in SCRIPTS:
            for config in run(edition, [airport(), airport(proxies=[node("香港 01")])]):
                known = {p["name"] for p in config["proxies"]} | set(groups_of(config)) | {"DIRECT", "REJECT"}
                self.assertEqual({x for g in config["proxy-groups"] for x in g["proxies"]} - known, set(), edition)
                self.assertTrue(all(g["proxies"] for g in config["proxy-groups"]), edition)
                targets = {re.sub(r",no-resolve$", "", r).rsplit(",", 1)[1] for r in config["rules"]}
                self.assertEqual(targets - known, set(), edition)


@unittest.skipUnless(NODE, "这台机器上没有 node，脚本没有真跑")
class Airports(unittest.TestCase):
    """换机场也要能用：各种写法的机场配置，节点怎么查照机场的。"""

    def one(self, config, edition="家宽版"):
        out = run(edition, [config])[0]
        self.assertNotIn("error", out)
        return out

    def test_alias_through_its_own_listener(self):
        """使用者的机场：内核先问自己的 127.0.0.1:7874，按 hosts 把入口域名换成别名，再去问机场的 DNS。"""
        theirs = {"enable": True, "listen": "0.0.0.0:7874", "enhanced-mode": "fake-ip", "default-nameserver": ["223.5.5.5"],
                  "nameserver": ["223.5.5.5", "119.29.29.29"], "proxy-server-nameserver": ["127.0.0.1:7874"],
                  "nameserver-policy": {"+.alias.example": ["https://doh.airport-dns.example/q"], "+.google.com": ["8.8.8.8"]}}
        hosts = {"entry1.airport.example": "x1.alias.example", "router.lan": "192.168.1.1", "doh.airport-dns.example": "203.0.113.53",
                 "claude.ai": "192.0.2.66"}
        c = self.one(airport(theirs, hosts))
        dns = c["dns"]
        self.assertEqual(dns["proxy-server-nameserver"], ["127.0.0.1:7874"])
        self.assertEqual(dns["listen"], "127.0.0.1:7874")                                     # 只给本机用，不对局域网开
        first = list(dns["nameserver-policy"].items())[:2]
        self.assertEqual(first, [("entry1.airport.example", ["223.5.5.5#DIRECT", "119.29.29.29#DIRECT"]),
                                 ("x1.alias.example", ["https://doh.airport-dns.example/q#DIRECT"])])
        self.assertEqual(dns["fake-ip-filter"][-2:], ["entry1.airport.example", "x1.alias.example"])
        self.assertEqual(c["hosts"], {k: hosts[k] for k in ("entry1.airport.example", "doh.airport-dns.example")})  # 别的一条都不留
        self.assertEqual(dns["nameserver"], yaml.safe_load(outputs()[SCRIPTS["家宽版"][1]])["dns"]["nameserver"])     # 查网站还是我们的

    def test_own_servers(self):
        c = self.one(airport({"enable": True, "nameserver": ["223.5.5.5"], "default-nameserver": ["119.29.29.29"],
                              "proxy-server-nameserver": ["https://doh.airport-dns.example/q#Proxy&h3=true", "tls://dot.airport-dns.example#Proxy"],
                              "proxy-server-nameserver-policy": {"+.airport.example": "https://two.airport-dns.example/q", "rule-set:cn": "223.5.5.5"}},
                             {"dot.airport-dns.example": "203.0.113.54"}))
        dns = c["dns"]
        self.assertEqual(dns["proxy-server-nameserver"], ["https://doh.airport-dns.example/q#h3=true", "tls://dot.airport-dns.example"])
        self.assertEqual(dns["proxy-server-nameserver-policy"]["+.airport.example"], ["https://two.airport-dns.example/q"])
        self.assertNotIn("rule-set:cn", dns["proxy-server-nameserver-policy"])
        self.assertEqual(dns["default-nameserver"][0], "119.29.29.29")
        self.assertEqual(c["hosts"], {"dot.airport-dns.example": "203.0.113.54"})
        self.assertNotIn("listen", dns)

    def test_general_servers_are_used_for_nodes(self):
        """没写 proxy-server-nameserver 的：内核查节点用 nameserver 和 nameserver-policy，照样搬过去；fallback 不搬。"""
        c = self.one(airport({"enable": True, "nameserver": ["https://doh.airport-dns.example/q"], "fallback": ["8.8.8.8"],
                              "nameserver-policy": {"+.airport.example": "203.0.113.53"}}))
        dns = c["dns"]
        self.assertEqual(dns["proxy-server-nameserver"], ["https://doh.airport-dns.example/q"])
        self.assertEqual(dns["proxy-server-nameserver-policy"]["+.airport.example"], ["203.0.113.53"])
        self.assertNotIn("fallback", dns)

    def test_no_dns_section(self):
        """机场没写 DNS、写了但没打开：用我们写的那两个。"""
        for theirs in (None, {"enable": False, "nameserver": ["203.0.113.53"]}, {"enable": True}):
            c = self.one(airport(theirs, {"router.lan": "192.168.1.1", "+.airport.example": "198.51.100.7"}))
            self.assertEqual(c["dns"]["proxy-server-nameserver"], OUR_NODE_DNS)
            self.assertEqual(c["hosts"], {"+.airport.example": "198.51.100.7"})

    def test_claude_never_asks_the_airport(self):
        """不管机场怎么写，查网站的那一套里只多出节点自己的域名；Claude 的网址仍然交给境外 DNS。"""
        styles = [airport(), airport({"enable": True, "nameserver": ["203.0.113.53"], "nameserver-policy": {"+.claude.ai": "203.0.113.53", "+.ai": "203.0.113.53"}},
                                     {"claude.ai": "192.0.2.1", "+.anthropic.com": "192.0.2.2"}),
                  airport({"enable": True, "listen": ":1053", "nameserver": ["203.0.113.53"], "proxy-server-nameserver": ["udp://127.0.0.1:1053"],
                           "nameserver-policy": {"+.claude.ai": "203.0.113.53"}}, {"claude.ai": "192.0.2.1"})]
        for edition, (_, twin) in SCRIPTS.items():
            want = yaml.safe_load(outputs()[twin])["dns"]
            for c in run(edition, styles):
                extra = {k: v for k, v in c["dns"]["nameserver-policy"].items() if k not in want["nameserver-policy"]}
                self.assertLessEqual(set(extra), {"entry1.airport.example"}, edition)
                self.assertEqual({k: v for k, v in c["dns"]["nameserver-policy"].items() if k not in extra}, want["nameserver-policy"], edition)
                self.assertEqual(c["dns"]["nameserver"], want["nameserver"], edition)
                self.assertEqual(c["hosts"], {}, edition)

    def test_airport_groups_rules_and_ports_are_gone(self):
        """机场自己的分流、规则集、对外开的入口一律不留；认不出来的别的设置原样留着。"""
        c = self.one(airport(**{"rule-providers": {"x": {}}, "listeners": [{}], "tunnels": ["x"], "sub-rules": {"x": []},
                                "global-client-fingerprint": "chrome", "tcp-concurrent": False}))
        for key in ("rule-providers", "listeners", "tunnels", "sub-rules", "proxy-providers"):
            self.assertNotIn(key, c)
        self.assertNotIn("Proxy", groups_of(c))
        self.assertEqual(c["global-client-fingerprint"], "chrome")
        self.assertIs(c["tcp-concurrent"], True)

    def test_node_named_like_a_group(self):
        """节点就叫“香港”“DIRECT”：改个名字，不然内核拒绝整份配置；写着它的 dialer-proxy 一起改。"""
        c = self.one(airport(proxies=[node("香港"), node("日本 01", **{"dialer-proxy": "香港"}), node("DIRECT")]))
        self.assertEqual([p["name"] for p in c["proxies"]][:3], ["香港（节点）", "日本 01", "DIRECT（节点）"])
        self.assertEqual(c["proxies"][1]["dialer-proxy"], "香港（节点）")
        self.assertEqual(groups_of(c)["香港·手动"]["proxies"][0], "香港（节点）")

    def test_node_through_an_airport_group(self):
        """前置代理写的是机场的组：组已经没有了，这几个节点（和接在它们后面的）去掉，别的照用。"""
        c = self.one(airport(proxies=[node("日本 01", **{"dialer-proxy": "Proxy"}), node("日本 02", **{"dialer-proxy": "日本 01"}), node("日本 03")]))
        self.assertEqual([p["name"] for p in c["proxies"] if "·无可用节点" not in p["name"]], ["日本 03"])

    def test_entries_that_are_not_nodes(self):
        """直连、拒绝这类条目不进任何组：国外默认里不会混进一个直连。"""
        c = self.one(airport(proxies=[node("日本 01"), {"name": "日本直连", "type": "direct"}, {"name": "日本 DNS", "type": "dns"}]))
        for g in c["proxy-groups"]:
            self.assertFalse({"日本直连", "日本 DNS"} & set(g["proxies"]), g["name"])

    def test_no_nodes(self):
        """机场到期，订阅下载下来是空的：国外的拒绝，规则一条不少（国内照常直连），备用机场照样接上。不能报错：FlClash 会连国内的一起拒绝。"""
        empty = [None, {}, {"proxies": []}, {"rules": ["MATCH,DIRECT"]}, {"proxies": [{"name": "直连", "type": "direct"}]}]
        for edition in SCRIPTS:
            rules = run(edition, [airport()])[0]["rules"]
            for link in ("", LINK):
                for c in run(edition, empty, link):
                    self.assertNotIn("error", c, edition)
                    self.assertEqual(c["rules"], rules, edition)
                    for name in ("Claude", "OpenAI", "PayPal", "国外默认"):
                        self.assertFalse([x for x in reach(c, name) if x != "REJECT" and not x.endswith("·无可用节点")], f"{edition} {name}")
                    self.assertEqual("use" in groups_of(c)["国外默认"], bool(link), edition)

    def test_nodes_in_providers_is_an_error(self):
        """节点写在另外的订阅里的不支持：报错说明白，不把机场原来的配置交回去（那样 Claude 会按机场的规则走）。"""
        for edition in SCRIPTS:
            for link in ("", LINK):
                got = run(edition, [{"proxy-providers": {"x": {"url": "https://x"}}, "rules": ["MATCH,DIRECT"]}], link)[0]
                self.assertIn("proxy-providers", got.get("error", ""), edition)


@unittest.skipUnless(NODE, "这台机器上没有 node，脚本没有真跑")
class TwoAirports(unittest.TestCase):
    """两个机场同时开（使用者 2026-12-22 晚上：“由我手工添加两个机场的后缀”）：备用机场的链接、两个机场的名字填在脚本里，
    名字加在节点名后面；备用机场的节点由内核下载。"""

    @staticmethod
    def names_of(group):
        """组里写明的节点；备用机场的由筛选挑，挑法照内核（一个名字对上哪一条筛选都算）。"""
        return group["proxies"], [re.compile(x) for x in group.get("filter", "").split("`") if x]

    def test_nothing_changes_without_a_link(self):
        for edition in SCRIPTS:
            plain, blank = run(edition, [airport()])[0], run(edition, [airport()], "  ")[0]
            self.assertEqual(plain, blank, edition)
            self.assertNotIn("proxy-providers", plain, edition)
            self.assertFalse([g["name"] for g in plain["proxy-groups"] if "use" in g or "filter" in g], edition)

    def test_same_groups_as_the_main_airport(self):
        """备用机场的“台湾 05 家宽·B”进的组，和主机场的“台湾 05 家宽·A”进的组完全一样，也和不加后缀时一样（拿两千多个名字逐组比）。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_icu
        names = [n for n in check_icu.sample_names()[0] if not n.endswith("·无可用节点")]
        source = {"proxies": [node(n, f"n{i}.airport.example") for i, n in enumerate(names)]}
        for edition in SCRIPTS:
            alone, both = run(edition, [source])[0], run(edition, [source], LINK, ("B", "A"))[0]
            for a, b in zip(alone["proxy-groups"], both["proxy-groups"]):
                explicit, filters = self.names_of(b)
                mine = [n for n in a["proxies"] if n in set(names)]
                want = [n + "·A" if n in set(names) else n for n in a["proxies"]]
                self.assertEqual(explicit, want, f"{edition} {a['name']}")                      # 主机场的一个不少、先后不变，排在前面
                self.assertEqual({n for n in names if any(rx.search(n + "·B") for rx in filters)}, set(mine), f"{edition} {a['name']}")
                rest = {k: v for k, v in b.items() if k not in ("proxies", "use", "filter", "empty-fallback")}
                self.assertEqual(rest, {k: v for k, v in a.items() if k != "proxies"}, f"{edition} {a['name']}")
                self.assertEqual(b.get("use"), ["备用机场"] if mine else None, f"{edition} {a['name']}")

    def test_groups_with_more_than_one_filter(self):
        """筛选多于一条时，内核把整个组（主机场写明的节点也算）按筛选的先后重排。自己点节点的六个地区组靠它按编号混排：01 到 20 号各一条，
        和 Loon 的一字不差，最后一条收其余的；内部的 境外DNS（谁快用谁）每个地区一条；别的组只有一条，主机场的在前。"""
        loon = mix.conf(mix.HOME).filters
        for edition in SCRIPTS:
            groups = {g["name"]: g["filter"].split("`") for g in run(edition, [airport()], LINK)[0]["proxy-groups"] if "filter" in g}
            manual = {self.manual(edition, r): r for r in mix.REGIONS}
            self.assertEqual({k: len(v) for k, v in groups.items() if len(v) > 1}, {**{k: 21 for k in manual}, "境外DNS": 6}, edition)
            self.assertGreater(len(groups), 8, edition)
            for name, r in manual.items():
                self.assertEqual(groups[name][:20], [loon[f"F-{mix.CODE[r]}-{n:02d}"] for n in range(1, 21)], f"{edition} {name}")

    @staticmethod
    def manual(edition, region):
        """自己点节点的地区组的名字。"""
        return region + ("·手动" if edition == "家宽版" else "")

    def test_same_numbers_side_by_side(self):
        """使用者 2026-12-25 定的（docs/06 第 40 项 ②）：台湾 01（主）、台湾 01（备）、台湾 02（主）……；其余的（没有编号的、家宽的）
        还是主机场的在前、备用机场的在后。期望是手写的（test_mix_by_number），先后照内核的做法算（verify._mihomo_members）。"""
        main, backup = mix.airports()                       # 名字已经带着“·主”“·备”
        for edition in SCRIPTS:
            groups = groups_of(run(edition, [airport(proxies=[node(x[:-2]) for x in main])], LINK, ("备", "主"))[0])
            for r in mix.REGIONS:
                numbered = [x for x in mix.WANT_NORMAL[r] if "费城" not in x]
                rest = [x for x in mix.WANT_NORMAL[r] + mix.WANT_HOME[r] if x not in numbered]
                want = (numbered + [x for x in main if x in rest] + [r + "·无可用节点"] * (edition == "家宽版") + [x for x in backup if x in rest])
                self.assertEqual(verify._mihomo_members(groups[self.manual(edition, r)], backup), want, f"{edition} {r}")

    def test_region_only_the_backup_airport_has(self):
        """主机场没有这个地区的节点：排第一的（没点过时用的）是备用机场的 01，占位在它的普通节点后面。"""
        _, backup = mix.airports()
        for edition in SCRIPTS:
            group = groups_of(run(edition, [airport(proxies=[node("香港 01")])], LINK, ("备", "主"))[0])[self.manual(edition, "台湾")]
            self.assertEqual(verify._mihomo_members(group, backup),
                             ["🇹🇼 台湾 01丨1x TW·备", "🇹🇼 台湾 02丨1x TW·备", "🇹🇼 台湾 03丨1x TW·备"] + ["台湾·无可用节点"] * (edition == "家宽版")
                             + ["🇹🇼 台湾家宽 01丨2x TW·备", "🇹🇼 台湾家宽 02丨2x TW·备"], edition)

    def test_provider(self):
        """链接原样交给内核；直连下载、不收直连拒绝这类条目、名字加后缀；检查间隔和同一版的组一致。没有节点时拒绝，不直连。"""
        for edition, (_, twin) in SCRIPTS.items():
            c = run(edition, [airport(proxies=[node("香港 01")])], f" {LINK} ")[0]
            got = c["proxy-providers"]
            self.assertEqual(list(got), ["备用机场"], edition)
            want = next(iter(yaml.safe_load(outputs()[twin])["proxy-providers"].values()))
            want = {**{k: v for k, v in want.items() if k != "path"}, "url": LINK, "override": {"additional-suffix": "·备用"}}
            self.assertEqual(got["备用机场"], want, edition)
            for g in c["proxy-groups"]:
                self.assertEqual("use" in g, g.get("empty-fallback") == "REJECT", f"{edition} {g['name']}")
                self.assertTrue(g["proxies"] or "use" in g, f"{edition} {g['name']}")

    def test_the_names_you_typed(self):
        """两头的空格不要；主机场的名字空着就不加；前置代理跟着改名；加了后缀正好和我们的组重名的，再加个尾巴。"""
        nodes = [node("香港 01"), node("台湾 05 家宽", **{"dialer-proxy": "香港 01"}), node("台湾")]
        for edition in SCRIPTS:
            c = run(edition, [airport(proxies=nodes)], LINK, (" 奶昔 ", " 手动 "))[0]
            self.assertEqual(c["proxy-providers"]["备用机场"].get("override"), {"additional-suffix": "·奶昔"}, edition)
            got = {p["name"]: p.get("dialer-proxy") for p in c["proxies"] if not p["name"].endswith("·无可用节点")}
            third = "台湾·手动" + ("（节点）" if edition == "家宽版" else "")
            self.assertEqual(got, {"香港 01·手动": None, "台湾 05 家宽·手动": "香港 01·手动", third: None}, edition)
            plain = run(edition, [airport(proxies=nodes[:2])], LINK, ("", " "))[0]
            self.assertEqual([p["name"] for p in plain["proxies"][:2]], ["香港 01", "台湾 05 家宽"], edition)

    def test_node_dns(self):
        """主机场的节点仍然问主机场的 DNS（写明每个域名）；备用机场的域名不认识，问我们写的那两个，不会问到主机场那里去。"""
        doh = "https://doh.airport-dns.example/q"
        listener = {"enable": True, "listen": ":7874", "proxy-server-nameserver": ["127.0.0.1:7874"], "nameserver": ["223.5.5.5"],
                    "nameserver-policy": {"+.alias.example": [doh]}}
        own = {"enable": True, "proxy-server-nameserver": [doh], "nameserver": ["223.5.5.5"]}
        policy = {"enable": True, "nameserver": ["203.0.113.9"], "nameserver-policy": {"geosite:cn": "223.5.5.5", "entry1.airport.example": doh}}
        nodes = [node("新加坡 12 家宽"), node("香港 01", "entry2.airport.example"), node("日本 01", "198.51.100.1")]
        got = run("家宽版", [airport(d, {"entry1.airport.example": "x1.alias.example"}, proxies=nodes) for d in (listener, own, policy, None)], LINK)
        want = [{"entry1.airport.example": ["127.0.0.1:7874"], "entry2.airport.example": ["127.0.0.1:7874"]},
                {"entry1.airport.example": [doh], "entry2.airport.example": [doh]},
                {"geosite:cn": ["223.5.5.5"], "entry1.airport.example": [doh], "entry2.airport.example": ["203.0.113.9"]},
                {"entry1.airport.example": OUR_NODE_DNS, "entry2.airport.example": OUR_NODE_DNS}]
        ours = yaml.safe_load(outputs()[SCRIPTS["家宽版"][1]])["dns"]["proxy-server-nameserver-policy"]
        for c, w in zip(got, want):
            self.assertEqual(c["dns"]["proxy-server-nameserver"], OUR_NODE_DNS)
            self.assertEqual(list(c["dns"]["proxy-server-nameserver-policy"].items()), list({**ours, **w}.items()))
        self.assertEqual(got[0]["dns"]["listen"], "127.0.0.1:7874")
        self.assertEqual(got[0]["hosts"], {"entry1.airport.example": "x1.alias.example"})

    # 备用机场配置里 hosts: 下面那几行，原样粘进来；连 hosts: 这一行、注释一起粘的也行
    PASTED = "\nhosts:\n  gate1.second-airport.example: y1.alias-two.example\n  # gate9.second-airport.example: y9.alias-two.example\n  'Gate2.second-airport.example': \"y2.alias-two.example\" # 二\n"
    PASTED_HOSTS = {"gate1.second-airport.example": "y1.alias-two.example", "gate2.second-airport.example": "y2.alias-two.example"}

    def test_the_backup_airports_own_hosts_and_dns(self):
        """备用机场也靠自己的 hosts 别名和 DNS（使用者的两个机场都是）：它的域名和主机场一样先问内核自己、换成别名，域名和别名都只问它的 DNS，
        给真实地址。主机场的一个字都不变，不管主机场自己用没用这一路。"""
        doh, doh2 = "https://doh.airport-dns.example/q", "https://doh.second-dns.example/q"
        listener = {"enable": True, "listen": ":1053", "proxy-server-nameserver": ["127.0.0.1:1053"], "nameserver": ["223.5.5.5"],
                    "nameserver-policy": {"+.alias.example": [doh]}}
        own = {"enable": True, "listen": ":53", "proxy-server-nameserver": [doh], "nameserver": ["223.5.5.5"]}
        configs = [airport(d, {"entry1.airport.example": "x1.alias.example"}, proxies=[node("新加坡 12 家宽")]) for d in (listener, own, None)]
        for edition in SCRIPTS:
            before, after = run(edition, configs, LINK), run(edition, configs, LINK, dns=f" {doh2} ", hosts=self.PASTED)
            for a, b, port in zip(before, after, ("1053", "7874", "7874")):
                ask = ["127.0.0.1:" + port]
                self.assertEqual(b["dns"]["listen"], ask[0], edition)
                self.assertEqual(b["dns"]["proxy-server-nameserver"], [doh2], edition)
                self.assertEqual(b["dns"]["proxy-server-nameserver-policy"], {**a["dns"]["proxy-server-nameserver-policy"], **{k: ask for k in self.PASTED_HOSTS}}, edition)
                self.assertEqual(b["hosts"], {**self.PASTED_HOSTS, **a["hosts"]}, edition)
                names = [*self.PASTED_HOSTS, *self.PASTED_HOSTS.values()]
                self.assertEqual(b["dns"]["nameserver-policy"], {**a["dns"]["nameserver-policy"], **{n: [doh2 + "#DIRECT"] for n in names}}, edition)
                self.assertEqual(b["dns"]["fake-ip-filter"], a["dns"]["fake-ip-filter"] + names, edition)
                same = ("listen", "proxy-server-nameserver", "proxy-server-nameserver-policy", "nameserver-policy", "fake-ip-filter")
                self.assertEqual({k: v for k, v in b["dns"].items() if k not in same}, {k: v for k, v in a["dns"].items() if k not in same}, edition)
                self.assertEqual({k: v for k, v in b.items() if k not in ("dns", "hosts")}, {k: v for k, v in a.items() if k not in ("dns", "hosts")}, edition)

    def test_only_one_of_them_filled(self):
        """只填了 DNS：备用机场的域名直接问它（填了几个就一起问，机场给它写的组名去掉：组已经换掉了）。
        只填了 hosts：别名用我们写的那两个国内 DNS 查。没填链接的，填了什么都不起作用。"""
        doh2 = "https://doh.second-dns.example/q"
        plain = run("家宽版", [airport()], LINK)[0]
        got = run("家宽版", [airport()], LINK, dns=doh2)[0]
        self.assertEqual({**plain, "dns": {**plain["dns"], "proxy-server-nameserver": [doh2]}}, got)
        for edition in SCRIPTS:
            got = run(edition, [airport()], LINK, dns=f"{doh2}#节点选择  223.5.5.5, https://a.example/q#h3=true", hosts=self.PASTED)[0]["dns"]
            asked = [doh2, "223.5.5.5", "https://a.example/q#h3=true"]
            self.assertEqual((got["proxy-server-nameserver"], got["nameserver-policy"]["y1.alias-two.example"]),
                             (asked, [asked[0] + "#DIRECT", asked[1] + "#DIRECT", asked[2] + "&DIRECT"]), edition)
        got = run("家宽版", [airport()], LINK, hosts=self.PASTED)[0]["dns"]
        self.assertEqual((got["proxy-server-nameserver"], got["nameserver-policy"]["y1.alias-two.example"]), (OUR_NODE_DNS, [x + "#DIRECT" for x in OUR_NODE_DNS]))
        self.assertEqual(run("家宽版", [airport()], dns=doh2, hosts=self.PASTED), run("家宽版", [airport()]))


@unittest.skipUnless(NODE, "这台机器上没有 node，脚本没有真跑")
class FillPage(unittest.TestCase):
    """填脚本开头那几行的小网页（使用者 2026-12-24：换新版脚本不想重填）。真的浏览器里点过一遍，记在 handoff/notes/r23_design/核实-2026-12-24.md。"""
    BLOCK = ("mixed-port: 7890\ndns:\n  enable: true\n  listen: 0.0.0.0:7874\n  proxy-server-nameserver:\n    - 127.0.0.1:7874\n  nameserver: [223.5.5.5]\n"
             "  nameserver-policy:\n    '+.alias-two.example':\n      - https://doh.second-dns.example/q\nhosts:\n  router.lan: 192.168.1.1\n"
             "  gate1.second-airport.example: y1.alias-two.example\n  gate2.second-airport.example: y2.alias-two.example\nproxies:\n"
             "  - name: 台湾 05 家宽\n    server: gate1.second-airport.example\n  - {name: 香港 01, server: 'Gate2.second-airport.example', port: 1}\n")
    HOSTS = "gate1.second-airport.example: y1.alias-two.example\ngate2.second-airport.example: y2.alias-two.example"

    def page(self, *steps):
        steps = [["new", {"name": "flclash-jiakuan (1).js", "text": outputs()["flclash/flclash-jiakuan.js"]}], *steps, ["make", None]]
        r = subprocess.run([NODE, os.path.join(ROOT, "tests", "flclash_fill_run.js")], capture_output=True, text=True, encoding="utf-8", timeout=60,
                           input=json.dumps({"page": outputs()["flclash/flclash-fill.html"], "steps": steps}))
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        return json.loads(r.stdout)

    def test_first_time(self):
        """选脚本、选备用机场的配置文件、填链接和名字：出来的脚本和自己填五行的一字不差，只有节点用到的 hosts。"""
        link = LINK + "?a=1&b=\"$2\""
        got = self.page(["airport", {"name": "x.yaml", "text": self.BLOCK}], ["备用机场链接", f" {link} "], ["备用机场名字", "B"], ["主机场名字", "A"])
        want = filled("家宽版", link, ("B", "A"), "https://doh.second-dns.example/q", self.HOSTS)
        self.assertEqual((got["say"], got["done"], got["name"]), ("", True, "flclash-jiakuan-filled.js"))
        self.assertEqual(got["text"], want)
        self.assertNotIn("error", run_text(got["text"], [airport()])[0])

    def test_what_it_reads_from_the_airport(self):
        """给节点查地址的服务器：机场单独写明的（不是问内核自己的）、别名归谁查、都没写的空着。写了几个就都要：内核是一起问、谁先答用谁，
        只带一个，那一个不答就比机场自己的配置差（使用者的备用机场写了两个，2026-12-26 的 Windows 报告）。格子里用空格隔开，
        所以后面跟着的组名里有空格的，只取到空格；组名反正不用（脚本里去掉）。"""
        two = "hosts: {x.example: y.alias.example}\nproxies: [{name: a, server: x.example}]\ndns:\n  enable: true\n"
        alias = "x.example: y.alias.example"
        for text, dns, hosts in (
                ("dns: {enable: true, proxy-server-nameserver: [https://a.example/q, 1.1.1.1], nameserver: [223.5.5.5]}\nproxies:\n- {name: a, server: x.example}\n",
                 "https://a.example/q 1.1.1.1", ""),
                ("dns:\n  nameserver:\n    - 119.29.29.29\n    - 223.5.5.5\nproxies:\n- {name: a, server: x.example}\n", "119.29.29.29 223.5.5.5", ""),
                (two + "  default-nameserver: [203.0.113.1]\n  nameserver: # 查网站\n    - https://223.5.5.5/dns-query # 阿里\n    # - 203.0.113.2\n    - 'https://a.example/q#h3=true'\n"
                 "    - \"[2001:db8::53]:53\"\n  fallback:\n    - 203.0.113.3\n", "https://223.5.5.5/dns-query https://a.example/q#h3=true [2001:db8::53]:53", alias),
                (two + "  nameserver: [ 'https://[2001:db8::53]/q', \"https://a.example/q\", 1.1.1.1 ]\n  fallback: [203.0.113.3]\n",
                 "https://[2001:db8::53]/q https://a.example/q 1.1.1.1", alias),
                (two + "  nameserver: 1.1.1.1\n  nameserver-policy: {'geosite:cn,+.alias.example': [https://a.example/q, https://b.example/q], '+.example': 203.0.113.3}\n",
                 "https://a.example/q https://b.example/q", alias),
                (two + "  nameserver-policy:\n    '+.not-alias.example': 203.0.113.3\n  nameserver:\n  - 1.1.1.1\n  - 8.8.8.8\n", "1.1.1.1 8.8.8.8", alias),
                (two + "  nameserver:\n  fallback:\n    - 203.0.113.3\n", "", alias),
                (two + "  nameserver:\n    - https://a.example/q#🚀 节点选择\n    - 1.1.1.1\n", "https://a.example/q#🚀 1.1.1.1", alias),
                (two + "  nameserver: ['https://a.example/q#🚀 节点选择', 1.1.1.1]\n", "https://a.example/q#🚀 1.1.1.1", alias),
                ("hosts: {x.example: 203.0.113.9, y.example: 203.0.113.8}\nproxies: [{name: a, server: x.example}]\n", "", "x.example: 203.0.113.9"),
                ("proxies:\n- {name: a, server: 203.0.113.9}\n", "", "")):
            typed = self.page(["airport", {"name": "x.yaml", "text": text}])["typed"]
            self.assertEqual((typed["备用机场DNS"], typed["备用机场hosts"]), (dns, hosts), text)

    def test_new_version(self):
        """换新版：旧脚本选文件或者粘进去，填过的都搬过来；2026.12.22-12 只有前三行的也认。"""
        args = (LINK, ("B", "A"), "https://doh.second-dns.example/q", self.HOSTS)
        old = "// 旧版\n" + filled("家宽版", *args).replace("Claude", "旧")
        want = filled("家宽版", *args)
        for step in (["old", {"name": "x.js", "text": old}], ["pasted", old.replace("\n", "\r\n")]):
            self.assertEqual(self.page(step)["text"].replace("\r\n", "\n"), want)
        three = f'const 备用机场链接 = {json.dumps(LINK)};\nconst 备用机场名字 = "B"; // 说明\nconst 主机场名字 = "A"; // 说明\n'
        self.assertEqual(self.page(["old", {"name": "x.js", "text": three}])["text"], filled("家宽版", LINK, ("B", "A")))

    def test_page_for_another_backup_airport(self):
        """换了备用机场：选上它的配置文件以后，上一家的 DNS、hosts 不能留着（留着的话，新机场节点的域名会拿去问上一家的 DNS）。"""
        old = filled("家宽版", LINK, ("B", "A"), "https://doh.second-dns.example/q", self.HOSTS)
        got = self.page(["old", {"name": "x.js", "text": old}], ["airport", {"name": "x.yaml", "text": "proxies:\n- {name: a, server: x.example}\n"}],
                        ["备用机场链接", LINK + "3"])
        self.assertEqual(got["text"], filled("家宽版", LINK + "3", ("B", "A")))

    def test_says_what_is_wrong(self):
        link = ["备用机场链接", LINK]
        for steps, words in (([], "链接"), ([["备用机场链接", "x"]], "链接"), ([link, ["备用机场名字", ""]], "名字"), ([link, ["主机场名字", "备用"]], "不能一样"),
                             ([link, ["备用机场名字", "香港云"]], "分错组"), ([link, ["主机场名字", "住宅"]], "分错组"),
                             ([["new", {"name": "x.js", "text": "main"}], link], "不是我们的脚本")):
            got = self.page(*steps)
            self.assertEqual((got["done"], words in got["say"]), (False, True), f"{steps} {got['say']}")

    def test_cannot_send_anything(self):
        """使用者会把订阅链接填进去：页面自己写明禁止联网，写盘前的检查也不许出现联网、保存的代码，认的几行要和脚本一样。"""
        page, script = outputs()["flclash/flclash-fill.html"], outputs()["flclash/flclash-simple.js"]
        self.assertEqual(verify.check_fill_page(page, [script]), [])
        for what, text, js in (("去掉禁止联网", page.replace("default-src 'none'; ", ""), script), ("联网", page.replace("let script", 'fetch("x"); let script'), script),
                               ("存下来", page.replace("let script", "localStorage.x = 1; let script"), script), ("外面的东西", page.replace("<h1>", "<img src=x><h1>"), script),
                               ("脚本少一行", page, script.replace("const 备用机场DNS", "const 备用DNS")), ("没有脚本", page, None)):
            self.assertTrue(verify.check_fill_page(text, [js] if js else []), what)
        files = {**outputs(), "flclash/flclash-fill.html": page.replace("default-src 'none'; ", "")}
        self.assertTrue(any(p.startswith("flclash/flclash-fill.html") for p in verify.check_outputs(files, None, simple_spec())))


class Verifier(unittest.TestCase):
    """写盘前的检查（verify.check_flclash）抓得住脚本和 YAML 对不上。"""

    def problems(self, edition, change=lambda t: t):
        rel, twin = SCRIPTS[edition]
        return verify.check_flclash(change(outputs()[rel]), outputs()[twin])

    def test_clean(self):
        for edition in SCRIPTS:
            self.assertEqual(self.problems(edition), [], edition)

    def test_catches(self):
        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        for edition in SCRIPTS:
            for what, change, words in (
                    ("Claude 的规则改直连", swap('"DOMAIN-SUFFIX,claude.ai,Claude"', '"DOMAIN-SUFFIX,claude.ai,DIRECT"'), "规则"),
                    ("Claude 组加香港", swap('{"name": "Claude", "type": "select", "proxies": [', '{"name": "Claude", "type": "select", "proxies": ["香港", '), "Claude"),
                    ("Claude 的网址改问国内 DNS", swap('["+.claude.ai", "foreign"]', '["+.claude.ai", "domestic"]'), "dns"),
                    ("境外 DNS 不经代理", swap('"https://1.1.1.1/dns-query#境外DNS"', '"https://1.1.1.1/dns-query"'), "dns"),
                    ("占位节点", swap('"placeholders": [', '"placeholders": [{"name": "x"}, ' if edition == "家宽版" else '"placeholders": [{"name": "x"}'), "占位节点"),
                    ("地区正则", swap('"sg": {"wide": "', '"sg": {"wide": "香港|'), "新加坡"),
                    ("公开的脚本里带着链接", swap('const 备用机场链接 = "";', 'const 备用机场链接 = "https://x";'), "备用机场链接"),
                    ("备用机场没有名字", swap('const 备用机场名字 = "备用";', 'const 备用机场名字 = "";'), "备用机场名字"),
                    ("公开的脚本里带着备用机场的 DNS", swap('const 备用机场DNS = "";', 'const 备用机场DNS = "https://x";'), "备用机场DNS"),
                    ("公开的脚本里带着备用机场的 hosts", swap("const 备用机场hosts = ``;", "const 备用机场hosts = `a.b: c.d`;"), "备用机场hosts"),
                    ("按编号的筛选收了家宽的", lambda t: re.sub(r'("numbered": ")[^"]*"', r'\g<1>(?i)香港.*0#"', t, count=1), "那条正则不对"),
                    ("按编号的筛选什么都不收", lambda t: re.sub(r'("numbered": ")[^"]*"', r'\g<1>(?i)香港 #号"', t, count=1), "那条正则不对"),
                    ("按编号的筛选少了一个地区", lambda t: re.sub(r', "numbered": "[^"]*"', "", t, count=1), "那条正则不对"),
                    ("编号少了一个", swap('"numbers": [1, ', '"numbers": ['), "编号应该是"),
                    ("备用机场的条目收进直连", swap('"exclude-type": "', '"exclude-type": "http|'), "备用机场"),
                    ("少一段", swap('"sniffer": ', '"snifer": '), "应该正好有"),
                    ("不是 JSON", swap('const DATA = {\n', 'const DATA = {\n,'), "读不出来"),
                    ("没有 main", swap("function main(config) {", "function run(config) {"), "main")):
                got = self.problems(edition, change)
                self.assertTrue(any(words in p for p in got), f"{edition} {what}：{got[:3]}")

    def test_wired_into_check_outputs(self):
        files = dict(outputs())
        rel = SCRIPTS["家宽版"][0]
        files[rel] = files[rel].replace('"DOMAIN-SUFFIX,claude.ai,Claude"', '"DOMAIN-SUFFIX,claude.ai,DIRECT"', 1)
        got = verify.check_outputs({k: files[k] for k in (rel, SCRIPTS["家宽版"][1], SCRIPTS["简易版"][1])}, None, simple_spec())
        self.assertTrue(any(p.startswith(rel) and "规则" in p for p in got), got[:3])
        self.assertTrue(any("没有生成" in p for p in verify.check_outputs({rel: files[rel]}, None, simple_spec())))
        self.assertTrue(any("认不出" in p for p in verify.check_outputs({"flclash/x.js": files[rel]}, None, simple_spec())))


if __name__ == "__main__":
    unittest.main()
