"""真实上游数据下的路由与 DNS 去向（2026-10-03 GPT 审核 F01 之后加的）。

tests/test_routing.py 里的“国内域名集合”“广告集合”只是 tests/fixtures.yaml 的几条样本，看不出
“某个域名在真实的集合里”这类问题（qwen.ai 就是这样漏掉的）。这里换成 tests/data/real_sets.json：
核对用到的每个主机在真实集合里的成员关系，加上官方内核（mihomo、sing-box）对同一批主机的判断记录。
它由 tools/check_real_routes.py --write-snapshot 生成（需要官方内核和上游数据文件；数据文件的 SHA-256 记在快照里）。

三样东西互相核对，期望都是人工写的（tests/cases.yaml、统一源里排除项的 to）。cases.yaml 的 upstream_followed
一节记的是“跟随上游数据的已知行为”（上游数据是这样、决定不更正），real_only 一节记的是“只在真实数据下才看得到的行为”，
都只在这里核对，同样参加下面三项：
  1. 模拟器按真实成员关系算出的结果 = 人工期望（五个客户端的七份标准版产物，加 Loon / Quantumult X / Stash 的三份严格版）；
  2. 模拟器的结果 = 官方内核的记录（mihomo、sing-box；Loon / Quantumult X / Stash 没有可以在电脑上跑的官方内核）；
  3. 官方内核的记录 = 人工期望。
加了新的用例或排除项、或者改了规则让某个主机的去向变了，都要重新生成快照，否则这里会失败并提示。
解析结果仍是假定的（fixtures.yaml 的 dns；没列出的按境外 IP 算）：没有命中任何域名规则的主机，真实去向取决于当时解析到的 IP。

2026-10-06 起快照里另有三样东西，这里也核对：
  - “国外的连接，名字不要让国内 DNS 看到”的固定核对：走代理组的域名在连接过程中没有被任何 DNS 替身收到；没被域名规则接住的
    域名只有境外 DNS 的替身收到；境外替身只收不答时结果不变（内核没有转去问国内 / 系统 DNS）；
  - 国内 DNS 与路由的逐条扫描（r12 时叫“全集一致性”）：“名字交给国内 DNS、连接却走代理组”的代表主机，每一个都属于
    cases.yaml 里列出的已知类别；
  - Loon 严格版订阅的国内域名集合（blackmatrix7 ChinaMax_Domain）的成员关系。严格版引用的自有远程规则文件不在快照里，
    模拟器直接用这次生成的内容。
2026-10-13 起另有 stash 一类：Stash 没有能运行的内核，只有第 1 项。它用自带的 GEOSITE（domain-list-community），快照里用
SagerNet 由同一来源转换的 .srs 近似（版本可能不同）；严格版订阅的 blackmatrix7 ChinaMax_Domain_For_Clash.txt 按真实文件记录。
"""
import copy
import json
import os
import sys
import unittest

import yaml

from helpers import (CLIENT_FILES, LOON_CLIENTS, LQ_STRICT_OF, QX_CLIENTS, ROOT, STASH_CLIENTS, STRICT_CLIENTS, STRICT_OF,
                     as_written, emulate, family, full_of, is_strict, load_yaml, model_and_plan, parsed, route, text)

sys.path.insert(0, os.path.join(ROOT, "tools"))
import real_data as rd  # noqa: E402

FIX = load_yaml("fixtures.yaml")
CASES = load_yaml("cases.yaml")
HINT = "（重新运行 tools/check_real_routes.py --write-snapshot）"
NOT_PROXIED = {"国内直连", "DIRECT", "广告拦截"}


def snapshot():
    return rd.load_snapshot()


def fx_for(client):
    return emulate.SnapshotFixtures(snapshot(), family(client), FIX["dns"])


# 产物 → 快照里哪一份官方内核的记录。sing-box 的两个版本各有一份（1.14 版配置配 1.14 内核，1.12 兼容版配 1.12 内核）：
# 2026-10-04 审核 r9 指出，以前 1.12 的模拟器结果是拿去和 1.14 的记录比的
OFFICIAL_RECORD = {"mihomo-core": "mihomo", "mihomo-profile": "mihomo", "singbox-1.14": "singbox", "singbox-1.12": "singbox112"}


def expect_key(client):
    """探针的期望按“类”记（mihomo、singbox、loon……），严格版另记一份（loon-strict 等）。简易版的规则和对应的完整版相同，
    用同一份期望：loon-simple 查 loon，loon-simple-strict 查 loon-strict。"""
    return full_of(client) if is_strict(client) else family(client)


def want(probe, client):
    return as_written(client, probe["expect"][expect_key(client)])


def conn(probe):
    return emulate.Conn(host=probe["host"], ip=probe["ip"])


class SnapshotCoverage(unittest.TestCase):
    def setUp(self):
        self.m, self.plan = model_and_plan()
        self.snap = snapshot()

    def test_every_needed_host_and_ip_is_recorded(self):
        missing = [h for h in rd.all_hosts(self.m) if h not in self.snap["hosts"]]
        missing += [i for i in rd.all_ips(self.m) if i not in self.snap["ips"]]
        self.assertEqual(missing, [], "快照里缺这些主机 / IP 的记录" + HINT)
        for rec in self.snap["hosts"].values():
            self.assertEqual(set(rec), set(rd.FAMILIES))

    def test_data_files_are_identified(self):
        for fam in rd.FAMILIES:
            self.assertTrue(self.snap["sources"].get(fam), fam)
            for name, info in self.snap["sources"][fam].items():
                self.assertRegex(info["sha256"], r"^[0-9a-f]{64}$", name)
        self.assertGreater(self.snap["sizes"]["mihomo"]["cn"], 1000)
        self.assertGreater(self.snap["sizes"]["singbox"]["geosite-cn"], 1000)

    def test_configs_reference_exactly_the_recorded_sets(self):
        """配置里引用的远程集合就是快照里记录的那几个：换了集合而没有重新核对时，这里会失败。"""
        geosite = [ln.split(",")[1] for ln in parsed("mihomo-core")["rules"] if ln.startswith("GEOSITE,")]
        self.assertEqual(sorted(geosite), sorted(rd.MIHOMO_SETS))
        for client in ("singbox-1.14", "singbox-1.12"):
            remote = [x["tag"] for x in parsed(client)["route"]["rule_set"] if x["type"] == "remote"]
            self.assertEqual(sorted(remote), sorted(rd.SINGBOX_SETS + rd.SINGBOX_IP_SETS), client)
        # Loon / Quantumult X：标准版和严格版合起来订阅的上游规则文件，就是快照里记了成员关系的那几个；
        # 严格版引用的自有远程规则文件不算（内容就是这次的产物，模拟器直接读）
        base = self.m.strict["publish_base"]
        for fam, clients in (("loon", LOON_CLIENTS), ("quantumultx", QX_CLIENTS)):
            urls = {r["url"] for client in clients for r in parsed(client)["remote"] if not r["url"].startswith(base)}
            self.assertEqual(sorted(urls), sorted(self.snap["sizes"][fam]), fam + HINT)
            self.assertEqual(sorted(urls), sorted(rd.upstream_remote_lists(self.m)[fam]))
        own = {r["url"] for client in LQ_STRICT_OF.values() for r in parsed(client)["remote"] if r["url"].startswith(base)}
        self.assertEqual(own, set(emulate.OWN_LISTS), "严格版引用的自有远程规则文件都要登记给模拟器")
        # Stash（2026-10-13）：GEOSITE 集合就是快照里 stash 一类记的那几个；rule-providers 的地址就是快照里记了成员关系的那几个，
        # 而且不引用本项目自己的文件
        for client in STASH_CLIENTS:
            geosite = [ln.split(",")[1] for ln in parsed(client)["rules"] if ln.startswith("GEOSITE,")]
            self.assertEqual(sorted(geosite), sorted(rd.STASH_SETS), client)
        urls = {rp["url"] for client in STASH_CLIENTS for rp in (parsed(client).get("rule-providers") or {}).values()}
        self.assertEqual(sorted(urls), sorted(self.snap["sizes"]["stash"]), "stash" + HINT)
        self.assertEqual(sorted(urls), sorted(rd.upstream_remote_lists(self.m)["stash"]))
        self.assertFalse([u for u in urls if u.startswith(base)])
        self.assertEqual(sorted(self.snap["sizes"]["stash_geosite"]), sorted(rd.STASH_SETS), HINT)

    def test_loon_ad_list_has_its_domain_part(self):
        """blackmatrix7 把 Loon 版的 AdvertisingLite 拆成两个文件：只订阅 .list 的话只有关键词和 IP 段，
        三万多条域名都在 _Domain.list 里（2026-10-04 以前漏订了它）。"""
        ads = {fam: [x["url"] for x in self.m.adblock["remote_lists"][fam]] for fam in ("loon", "quantumultx")}
        sizes = self.snap["sizes"]["loon"]
        domains = sum(sizes[u]["domain"] + sizes[u]["suffix"] for u in ads["loon"])
        qx = sum(self.snap["sizes"]["quantumultx"][u]["domain"] + self.snap["sizes"]["quantumultx"][u]["suffix"]
                 for u in ads["quantumultx"])
        self.assertGreater(domains, 30000)
        self.assertEqual(domains, qx, "Loon 与 Quantumult X 订阅到的域名条数应该相同（同一份上游集合的两种格式）")

    def test_loon_strict_domestic_list_is_recorded(self):
        """Loon 严格版订阅的上游国内域名集合：只有域名和后缀两类（没有关键词、IP 段、别的规则类型），规模在十万条以上。"""
        urls = [x["url"] for x in self.m.strict["domestic_lists"]["loon"] if x.get("url")]
        self.assertEqual(len(urls), 1)
        info = self.snap["sizes"]["loon"][urls[0]]
        self.assertGreater(info["domain"] + info["suffix"], 100000)
        self.assertEqual((info["keyword"], info["ip"], info["ignored"]), (0, 0, {}),
                         "这份清单里出现了域名、后缀以外的规则：关键词会误伤，IP 规则会引出解析，要先看清楚再用")
        self.assertIn("ChinaMax_Domain.list", self.snap["sources"]["loon"])
        self.assertFalse([x for x in self.m.strict["domestic_lists"]["quantumultx"] if x.get("url")],
                         "Quantumult X 严格版现在只用自有清单；要订阅上游文件得先把它记进快照")

    def test_stash_strict_domestic_list_is_recorded(self):
        """Stash 严格版订阅的上游国内域名清单（2026-10-13）：Clash 的 domain 写法，只有“+.后缀”和精确域名两种行，
        没有读不了的行（以“.”“*”开头的写法各家解释不一样，出现了要先看清楚）；规模在十万条以上；含整段 .ms（见 docs/06）。"""
        urls = [x["url"] for x in self.m.strict["domestic_lists"]["stash"]]
        self.assertEqual(len(urls), 1)
        info = self.snap["sizes"]["stash"][urls[0]]
        self.assertGreater(info["domain"] + info["suffix"], 100000)
        self.assertEqual((info["keyword"], info["ip"], info["ignored"]), (0, 0, {}),
                         "这份清单里出现了“+.后缀”和精确域名以外的写法：要先确认 Stash 怎么解释再用")
        self.assertIn("ChinaMax_Domain_For_Clash.txt", self.snap["sources"]["stash"])
        self.assertIn(urls[0], self.snap["hosts"]["example.ms"]["stash"], "上游这份清单里有整段 .ms" + HINT)


class RealRoutesToolExpectation(unittest.TestCase):
    """tools/check_real_routes.py 给只有模拟器的几端（Loon / Quantumult X / Stash）用的期望，和这里的 want 逐条相同。
    2026-12-18 全套检查查出：Loon 的国内规则 2026-12-12 起直接写 DIRECT（docs/06 第 24 项 ②），这里的 want 换了写法，
    工具没换，真实数据路由核对报 40 处“期望 国内直连，模拟器 DIRECT”。那个工具要下载的官方数据，平时的自动测试不跑它。"""

    def test_same_expectation_as_the_tests(self):
        import check_real_routes as crr
        m, _ = model_and_plan()
        probes = rd.collect_probes(m)
        clients = [c for c, *_ in crr.EMU_CLIENTS]
        self.assertEqual(sorted(clients), sorted(["loon", "loon-strict", "quantumultx", "quantumultx-strict", "stash", "stash-strict"]))
        differ = [(c, p["host"] or p["ip"]) for c in clients for p in probes if crr.emulator_want(c, p) != want(p, c)]
        self.assertEqual(differ, [])
        # 至少有一条的写法和规则源里的去向不同，这项核对才看得见它要防的错
        self.assertTrue(any(crr.emulator_want("loon", p) != p["expect"]["loon"] for p in probes))


class RealRoutes(unittest.TestCase):
    def setUp(self):
        self.m, self.plan = model_and_plan()
        self.snap = snapshot()
        self.probes = rd.collect_probes(self.m)

    def test_probe_list_is_substantial(self):
        self.assertGreater(len(self.probes), 240)
        self.assertGreaterEqual(sum(1 for p in self.probes if p["src"].endswith("的排除项")), 40, "统一源里写了去向的排除项")

    def test_expectations_hold_with_real_sets(self):
        """全部用例与“写了去向的排除项”，在真实集合成员关系下，七份标准版产物和三份严格版都符合人工期望。"""
        failures = []
        for client in CLIENT_FILES:
            fx = fx_for(client)
            for p in self.probes:
                got = route(client, conn(p), fx)
                if got != want(p, client):
                    failures.append(f"[{client}] {p['host'] or p['ip']}：期望 {want(p, client)}，实际 {got}（{p['src']}）")
        self.assertFalse(failures, "\n" + "\n".join(failures[:40]))

    def test_emulator_agrees_with_recorded_official_cores(self):
        """模拟器（真实成员关系）与官方内核的记录逐个主机相同。不同 = 规则改了但没重新核对，或者模拟器的语义不对。"""
        failures = []
        for client, key in OFFICIAL_RECORD.items():
            fx = fx_for(client)
            self.assertIn(key, self.snap["official"], f"快照里没有 {client} 对应的官方内核记录" + HINT)
            rec = self.snap["official"][key]["routes"]
            for p in self.probes:
                t = p["host"] or p["ip"]
                if t not in rec:
                    failures.append(f"[{client}] {t}：官方内核的记录里没有它" + HINT)
                    continue
                got = route(client, conn(p), fx)
                if got != rec[t][1]:
                    failures.append(f"[{client}] {t}：模拟器 {got}，官方内核记录 {rec[t][1]}（{rec[t][0]}）" + HINT)
        self.assertFalse(failures, "\n" + "\n".join(failures[:40]))

    def test_recorded_official_cores_meet_expectations(self):
        failures = []
        for client, key in (("mihomo-core", "mihomo"), ("singbox-1.14", "singbox"), ("singbox-1.12", "singbox112")):
            rec = self.snap["official"][key]["routes"]
            for p in self.probes:
                t = p["host"] or p["ip"]
                if t in rec and rec[t][1] != want(p, client):
                    failures.append(f"[{key}] {t}：期望 {want(p, client)}，官方内核记录 {rec[t][1]}（{rec[t][0]}）")
        self.assertFalse(failures, "\n" + "\n".join(failures[:40]))
        for key in ("mihomo", "singbox", "singbox112"):
            self.assertTrue(self.snap["official"][key]["version"])
        self.assertIn("1.14", self.snap["official"]["singbox"]["version"])
        self.assertIn("1.12", self.snap["official"]["singbox112"]["version"])

    def test_recorded_official_runs_used_the_current_rules(self):
        """快照里记着官方内核当时跑的那份配置的“规则段 + DNS 段”的摘要。它必须等于现在生成的配置的同一个摘要：
        改了任何一条规则或 DNS 设置而没有重新跑官方内核，这里失败。这样“模拟器的结果 = 官方内核的记录”比的才是同一套规则，
        不只是碰巧被抽到的那些主机。注释、版本号、图标不算在摘要里（它们不影响交给谁）。
        这个摘要管的是路由和 DNS 去向的记录（规则把目标交给哪个组、查询交给哪个 DNS 服务器）。拨号时名字交给谁解析的记录
        不归它管——那还取决于出站自己的设置，这两段里没有；拨号记录另有摘要，见下一项（2026-10-05 审核 r10 的建议）。"""
        for client, key in (("mihomo-core", "mihomo"), ("singbox-1.14", "singbox"), ("singbox-1.12", "singbox112")):
            rec = self.snap["official"][key]
            rel = CLIENT_FILES[client]
            self.assertEqual(rec["config"], rel)
            self.assertEqual(rd.routing_digest(rel, text(client)), rec["routing_sha256"], rel + " 的规则或 DNS 改过" + HINT)
        # mihomo 的两份产物规则段、DNS 段相同时，才能共用一份官方记录
        m = self.snap["official"]["mihomo"]["routing_sha256"]
        self.assertEqual(rd.routing_digest(CLIENT_FILES["mihomo-profile"], text("mihomo-profile")), m,
                         "mihomo-profile 与 mihomo-core 的规则段或 DNS 段不同，不能共用一份官方内核记录")

    def test_recorded_dial_runs_used_the_current_dial_config(self):
        """拨号记录（节点服务器的名字、域名形式的直连目标交给谁解析）对应的也必须是现在的配置。上一项的摘要只算规则段和
        DNS 段；sing-box 拨号时的解析还取决于出站自己的设置（节点和直连出站的 domain_resolver 等），光看上一项发现不了
        “出站改了、拨号记录还是旧的”。所以这里把拨号核对用的配置重新生成一遍（生成器带着同一批核对用的节点，和核对工具
        用的是同一个函数），它的拨号摘要必须等于快照里记的。mihomo 的节点由订阅提供、生成的配置里没有，摘要算的是核对时
        原样保留的那部分（规则、DNS、嗅探和几个开关）。"""
        m, plan = model_and_plan()
        nodes = sum(c["kind"] == "node" for c in CASES["singbox_dial"])
        for key, variant in (("singbox", "1.14"), ("singbox112", "1.12")):
            base, tags = rd.singbox_dial_base(m, plan, variant, CASES["singbox_dial"])
            self.assertEqual(len(tags), nodes, variant)
            self.assertEqual(rd.dial_digest("singbox", base), self.snap["official"][key].get("dial_sha256"),
                             f"sing-box {variant} 拨号核对用的配置变了" + HINT)
        core = rd.mihomo_dial_base(text("mihomo-core"))
        self.assertEqual(rd.dial_digest("mihomo", core), self.snap["official"]["mihomo"].get("dial_sha256"),
                         "mihomo 拨号核对用的配置变了" + HINT)
        self.assertEqual(rd.mihomo_dial_base(text("mihomo-profile")), core,
                         "mihomo-profile 与 mihomo-core 在拨号核对原样保留的部分不同，不能共用一份拨号记录")

    def test_dial_digest_sees_what_the_routing_digest_cannot(self):
        """审核 r10 举的例子：把 sing-box 直连出站的解析器改成境外 DNS，规则段与 DNS 段的摘要不变。拨号摘要必须变；
        节点上的 domain_resolver 被拿掉也必须变。反过来，策略组的成员、核对用节点的端口变了不应该变（改这些不必重跑官方内核）。
        mihomo：解析节点服务器的那条策略、直连出口跟随策略的开关变了必须变；策略组（成员、图标）和端口不在里面；
        生成的配置多出一个没有归类的顶层字段（比如 hosts）时直接报错，不悄悄略过。"""
        m, plan = model_and_plan()
        rel = CLIENT_FILES["singbox-1.14"]
        base, _ = rd.singbox_dial_base(m, plan, "1.14", CASES["singbox_dial"])
        dial0, routing0 = rd.dial_digest("singbox", base), rd.routing_digest(rel, json.dumps(base))
        self.assertEqual(routing0, rd.routing_digest(rel, text("singbox-1.14")), "带不带节点，规则段与 DNS 段相同")

        def edited(edit):
            conf = copy.deepcopy(base)
            edit(conf)
            return conf

        def direct(conf):
            return next(o for o in conf["outbounds"] if o["type"] == "direct")

        foreign = edited(lambda c: direct(c).__setitem__("domain_resolver", "dns-foreign"))
        self.assertEqual(rd.routing_digest(rel, json.dumps(foreign)), routing0, "规则段与 DNS 段的摘要看不到这个改动")
        self.assertNotEqual(rd.dial_digest("singbox", foreign), dial0)
        self.assertTrue(any("domain_resolver" in o for o in base["outbounds"]), "核对用的节点里要有带 domain_resolver 的")
        stripped = edited(lambda c: [o.pop("domain_resolver", None) for o in c["outbounds"]])
        self.assertEqual(rd.routing_digest(rel, json.dumps(stripped)), routing0)
        self.assertNotEqual(rd.dial_digest("singbox", stripped), dial0)
        regrouped = edited(lambda c: next(o for o in c["outbounds"] if o["type"] == "selector")["outbounds"].reverse())
        self.assertNotEqual(regrouped, base)
        self.assertEqual(rd.dial_digest("singbox", regrouped), dial0)
        other_port, _ = rd.singbox_dial_base(m, plan, "1.14", CASES["singbox_dial"], port=45678)
        self.assertNotEqual(other_port, base)
        self.assertEqual(rd.dial_digest("singbox", other_port), dial0)

        conf = yaml.safe_load(text("mihomo-core"))

        def mihomo_digest(edit):
            c = copy.deepcopy(conf)
            edit(c)
            return rd.dial_digest("mihomo", rd.mihomo_dial_base(yaml.safe_dump(c, allow_unicode=True, sort_keys=False)))

        m0 = mihomo_digest(lambda c: None)
        self.assertEqual(m0, rd.dial_digest("mihomo", rd.mihomo_dial_base(text("mihomo-core"))))
        self.assertNotEqual(mihomo_digest(lambda c: c["dns"].pop("proxy-server-nameserver-policy")), m0)
        self.assertNotEqual(mihomo_digest(lambda c: c["dns"]["proxy-server-nameserver-policy"].pop("*")), m0)
        self.assertNotEqual(mihomo_digest(lambda c: c["dns"].pop("direct-nameserver-follow-policy")), m0)
        self.assertNotEqual(mihomo_digest(lambda c: c["rules"].pop(0)), m0)
        self.assertEqual(mihomo_digest(lambda c: [g.pop("icon", None) for g in c["proxy-groups"]]), m0)
        self.assertEqual(mihomo_digest(lambda c: c["proxy-groups"][0]["proxies"].reverse()), m0)
        self.assertEqual(mihomo_digest(lambda c: c.__setitem__("mixed-port", 1)), m0)
        with self.assertRaises(ValueError):
            mihomo_digest(lambda c: c.__setitem__("hosts", {"gateway.lan": "192.0.2.1"}))

    def test_qwen_is_in_the_real_domestic_sets(self):
        """这条用例存在的前提：上游的国内域名集合确实收了 qwen.ai（所以必须有显式规则）。
        哪天上游不收了，这里会失败，提醒可以去掉那句“上游收了它”的说明（规则本身留着无害）。"""
        rec = self.snap["hosts"]["chat.qwen.ai"]
        self.assertIn("cn", rec["mihomo"])
        self.assertIn("geosite-cn", rec["singbox"])

    def test_followed_upstream_behaviour_is_real_and_uncorrected(self):
        """“跟随上游的已知行为”（cases.yaml 的 upstream_followed）要名副其实：
        1. 写了差异的那一端，官方内核的记录确实是那个结果，而且确实和“按需求本该去的组”不同（没有差异就不该留在这一节）；
        2. 没写差异的端，官方内核的记录就是本该去的组。
        现在只有一条：MetaCubeX 的国内域名集合里有整段 .ms，SagerNet 的没有。2026-10-04 用户决定删掉 r8 加的
        更正规则（只写进 mihomo 的 DOMAIN-SUFFIX,ms → 国外默认）、跟随上游，所以下面还核对：
        3. 这个差异确实来自上游集合（快照里 example.ms 是 mihomo 的 cn 集合的成员，不是 sing-box 的）；
        4. 统一源里没有整段 .ms 的规则。
        上游改掉以后重新生成快照，这里会失败：把 upstream_followed 里的这一条和 docs/06 里对应的已知行为一起删掉。"""
        followed = CASES["upstream_followed"]
        self.assertTrue(followed)
        official = {fam: self.snap["official"][fam]["routes"] for fam in ("mihomo", "singbox")}
        for c in followed:
            self.assertTrue(c.get("per_client") and c.get("why"), c)
            for fam, routes in official.items():
                exp = c["per_client"].get(fam, c["expect"])
                self.assertIn(c["host"], routes, HINT)
                self.assertEqual(routes[c["host"]][1], exp, f"{fam} {c['host']}（{routes[c['host']][0]}）" + HINT)
            for fam, exp in c["per_client"].items():
                self.assertNotEqual(exp, c["expect"], f"{c['host']} 在 {fam} 上没有差异，不该放在 upstream_followed")
        rec = self.snap["hosts"]["example.ms"]
        self.assertIn("cn", rec["mihomo"], "MetaCubeX 的 cn 集合里的整段 .ms")
        self.assertNotIn("geosite-cn", rec["singbox"])
        self.assertIn("ms", self.snap["oddities"]["mihomo_cn_whole_tld"])
        self.assertFalse(self.snap["oddities"]["singbox_cn_has_ms"])
        whole_ms = [s.id for s in self.m.services for r in s.rules if r.kind == "suffix" and r.value == "ms"]
        self.assertEqual(whole_ms, [], "整段 .ms 的规则已按用户 2026-10-04 的决定删掉；要加回来先改 docs/06 和 upstream_followed")


class SingboxDns(unittest.TestCase):
    """sing-box 的 DNS 去向：按产品规则走代理组的域名不交给国内 DNS。"""

    def check_cases(self, make_fx):
        failures = []
        for client in ("singbox-1.14", "singbox-1.12"):
            fx = make_fx(client)
            for c in CASES["singbox_dns"]:
                got = emulate.singbox_dns(parsed(client), c["host"], c["type"], fx)
                if got != c["expect"]:
                    failures.append(f"[{client}] {c['host']} {c['type']}：期望 {c['expect']}，实际 {got}")
        self.assertFalse(failures, "\n" + "\n".join(failures))

    def test_dns_cases_with_sample_sets(self):
        self.assertGreaterEqual(len(CASES["singbox_dns"]), 20)
        self.check_cases(lambda client: emulate.Fixtures(FIX, ads_on=True))

    def test_dns_cases_with_real_sets(self):
        self.check_cases(fx_for)

    def test_dns_cases_match_recorded_official_core(self):
        failures = []
        for key in ("singbox", "singbox112"):
            rec = snapshot()["official"][key]["dns"]
            failures += [f"[{key}] {c['host']} {c['type']}：期望 {c['expect']}，官方内核记录 {rec.get(c['host'] + ' ' + c['type'])}"
                         for c in CASES["singbox_dns"] if rec.get(f"{c['host']} {c['type']}") != c["expect"]]
        self.assertFalse(failures, "\n" + "\n".join(failures) + HINT)

    def test_dial_resolution_matches_recorded_official_cores(self):
        """审核 r9 的 F02：sing-box 拨号时，局域网里的名字交给系统 DNS，公网名字照旧交给国内 DNS。
        期望在 cases.yaml 的 singbox_dial（人工写的）；这里核对官方内核两个版本的拨号记录都符合，
        并且记录里“去掉修正”的那一遍确实不符合——说明这项核对看得见它要防的错误。"""
        cases = CASES["singbox_dial"]
        self.assertGreaterEqual(len(cases), 6)
        self.assertTrue(any(c["kind"] == "node" for c in cases) and any(c["kind"] == "direct" for c in cases))
        for key in ("singbox", "singbox112"):
            rec = snapshot()["official"][key]
            self.assertIn("dial", rec, f"快照里没有 {key} 的拨号记录" + HINT)
            wrong = [(rd.dial_key(c), c["expect"], rec["dial"].get(rd.dial_key(c))) for c in cases
                     if rec["dial"].get(rd.dial_key(c)) != c["expect"]]
            self.assertEqual(wrong, [], f"{key}：（用例, 期望, 官方内核记录）" + HINT)
            lan = [rd.dial_key(c) for c in cases if c["expect"] == "dns-local"]
            self.assertTrue(lan)
            for k in lan:
                self.assertEqual(rec["dial_without_fix"].get(k), "dns-cn",
                                 f"{key} {k}：去掉修正以后应该回到默认解析器（国内 DNS），记录是 {rec['dial_without_fix'].get(k)}")

    def test_proxied_hosts_never_go_to_domestic_dns(self):
        """对每个“期望走代理组”的主机（来自全部用例和排除项）：A 查询得到假地址，其他类型交给经代理的 DNS。
        样本和真实成员关系各查一遍。
        r12–r14 有一类已知的例外（2026-10-06 逐条扫描查出来的，待决事项 15）：“要真实地址的名单”里的名字，DNS 规则把它们
        交给 dns-cn，路由却不是直连。2026-10-07 用户选了方案二，四端都把这份名单固定直连（2026-10-13 加的 Stash 也是），这一类没有了：期望走代理组的主机里
        不应再有名单里的名字（有的话说明名单和路由又不一致了，这里和 docs/06 一起看）。"""
        m, _ = model_and_plan()
        names = [(r.get("suffix"), r.get("domain")) for r in m.dns["real_ip"]]

        def in_real_ip(host):
            return any((s and emulate.suffix_match(host, s)) or host == d for s, d in names)

        failures, known = [], set()
        checked = 0
        for client in ("singbox-1.14", "singbox-1.12"):
            for label, fx in (("样本", emulate.Fixtures(FIX, ads_on=True)), ("真实集合", fx_for(client))):
                for p in rd.collect_probes(m):
                    if not p["host"] or p["expect"]["singbox"] in NOT_PROXIED:
                        continue
                    checked += 1
                    a = emulate.singbox_dns(parsed(client), p["host"], "A", fx)
                    other = emulate.singbox_dns(parsed(client), p["host"], "HTTPS", fx)
                    if in_real_ip(p["host"]):
                        known.add(p["host"])
                        if (a, other) != ("dns-cn", "dns-cn"):
                            failures.append(f"[{client}，{label}] {p['host']}（要真实地址的名单）：A → {a}，HTTPS → {other}，应为 dns-cn")
                    elif (a, other) != ("dns-fakeip", "dns-foreign"):
                        failures.append(f"[{client}，{label}] {p['host']}（→ {p['expect']['singbox']}）：A → {a}，HTTPS → {other}")
        self.assertGreater(checked, 600)
        self.assertFalse(failures, "\n" + "\n".join(failures[:40]))
        self.assertEqual(sorted(known), [],
                         "期望走代理组的主机里又出现了“要真实地址的名单”里的名字：对照 cases.yaml 的 dns_route_consistency 和 docs/06")

    def test_dns_layers_follow_most_specific_rule(self):
        """DNS 上的产品规则和路由用同一条“更具体优先”：逐条规则取代表主机，DNS 归类要等于路由归类。"""
        from generator.model import most_specific
        m, plan = model_and_plan()
        rules = [r for r in plan.exceptions + plan.product_for("singbox") if r.kind in ("domain", "suffix")]
        fx = emulate.Fixtures({"dns": {}, "geoip": {"cn": []}, "geosite": {"cn": [r.value for r in rules]}, "ad_list": []})
        failures = []
        for client in ("singbox-1.14", "singbox-1.12"):
            for r in rules:
                for h in ([r.value] if r.kind == "domain" else [r.value, "probe-x1." + r.value]):
                    target = most_specific(rules, h).target
                    got = emulate.singbox_dns(parsed(client), h, "A", fx)
                    exp = "dns-cn" if target == "国内直连" else "dns-fakeip"
                    if got != exp:
                        failures.append(f"[{client}] {h}（规则归 {target}）：A → {got}，应为 {exp}")
        self.assertFalse(failures, "\n" + "\n".join(failures[:40]))


class MihomoDial(unittest.TestCase):
    """mihomo 里名字交给哪一类 DNS 解析（2026-10-05 审核 r10 的 R10-F01）：人工写的期望对照快照里官方内核的记录。
    mihomo 内核有三个互不相干的解析器——设备发来的 DNS 查询、直连出口拨号、节点连接自己的服务器——各有各的设置。"""

    WITHOUT = ("node_policy", "follow_policy", "lan_policy")

    def setUp(self):
        self.rec = snapshot()["official"]["mihomo"]
        self.dial = CASES["mihomo_dial"]
        self.dns = CASES["mihomo_dns"]
        self.dial_keys = [rd.dial_key(c) for c in self.dial]
        self.dns_keys = [f"{c['host']} {c['type']}" for c in self.dns]

    def test_dial_resolution_matches_recorded_official_core(self):
        """期望在 cases.yaml 的 mihomo_dial（人工写的）：局域网里的名字交给系统 DNS，公网名字照旧交给国内 DNS。"""
        self.assertGreaterEqual(len(self.dial), 6)
        self.assertTrue(any(c["kind"] == "node" for c in self.dial) and any(c["kind"] == "direct" for c in self.dial))
        self.assertIn("dial", self.rec, "快照里没有 mihomo 的拨号记录" + HINT)
        self.assertEqual(sorted(self.rec["dial"]), sorted(self.dial_keys), "快照里的拨号记录和现在的用例不是同一批" + HINT)
        wrong = [(k, c["expect"], self.rec["dial"][k]) for k, c in zip(self.dial_keys, self.dial) if self.rec["dial"][k] != c["expect"]]
        self.assertEqual(wrong, [], "（用例, 期望, 官方内核记录）" + HINT)

    def test_dns_cases_match_recorded_official_core(self):
        """期望在 cases.yaml 的 mihomo_dns（人工写的）：局域网后缀下的名字交给系统 DNS；普通域名给假地址、不向上游查询。
        标了 limit 的是已知限制的现状，同样要和记录一致。r12–r14 有一条（不带点的名字交给了国内的公共 DNS）；2026-10-07 用户
        定了待决事项第 14 项（方案二），不带点的名字和 private 集合交给系统 DNS，现在没有标 limit 的了。"""
        self.assertGreaterEqual(sum(c["expect"] == "system" for c in self.dns), 2)
        self.assertTrue(any(c["expect"] == "fake-ip" for c in self.dns), "要有一条对照：普通域名不向上游查询")
        self.assertIn("dns", self.rec, "快照里没有 mihomo 的 DNS 去向记录" + HINT)
        self.assertEqual(sorted(self.rec["dns"]), sorted(self.dns_keys), "快照里的 DNS 去向记录和现在的用例不是同一批" + HINT)
        wrong = [(k, c["expect"], self.rec["dns"][k]) for k, c in zip(self.dns_keys, self.dns) if self.rec["dns"][k] != c["expect"]]
        self.assertEqual(wrong, [], "（用例, 期望, 官方内核记录）" + HINT)
        limits = [c for c in self.dns if c.get("limit")]
        self.assertEqual([(c["host"], c["type"], c["expect"]) for c in limits], [], "又出现了已知限制：docs/03、docs/06 要写明")
        for k, want in (("printer A", "system"), ("tplinkwifi.net A", "system"), ("time.windows.com A", "domestic")):
            self.assertEqual(self.rec["dns"][k], want, k)
        # r13 时 qwen.ai 的 TXT 查询交给国内 DNS（待决事项 16）；r14 起产品域名那一层把它交给境外 DNS（R13-F01，用户选了改）
        self.assertEqual(self.rec["dns"]["qwen.ai TXT"], "foreign")
        self.assertFalse(set(self.dns_keys) & set(self.dial_keys))

    def test_each_setting_only_governs_its_own_path(self):
        """快照里另有三组自检的记录，各从 DNS 段里去掉一样东西再跑同一批用例：
          去掉 proxy-server-nameserver-policy        → 只有“节点服务器是局域网名字”的几条变回国内 DNS；
          去掉 direct-nameserver-follow-policy       → 只有“直连目标是局域网名字”的那条变回国内 DNS；
          nameserver-policy 里交给系统 DNS 的几条改成国内 DNS（局域网后缀、不带点的名字、private 集合；2026-10-07 以前只有
          局域网后缀那一条，自检是把它删掉）→ 设备查询局域网名字、直连局域网目标变回国内 DNS，节点的不变。
        这说明核对看得见它要防的错误，也说明三处各管各的：审核 r10 指出的正是“只写了第三处，以为节点也管到了”。"""
        lan = {kind: [k for k, c in zip(self.dial_keys, self.dial) if c["kind"] == kind and c["expect"] == "system"]
               for kind in ("node", "direct")}
        lan["query"] = [k for k, c in zip(self.dns_keys, self.dns) if c["expect"] == "system"]
        for kind, keys in lan.items():
            self.assertTrue(keys, f"用例里要有期望交给系统 DNS 的 {kind}")
        moved = {"node_policy": lan["node"], "follow_policy": lan["direct"], "lan_policy": lan["query"] + lan["direct"]}
        normal = {**{k: c["expect"] for k, c in zip(self.dial_keys, self.dial)},
                  **{k: c["expect"] for k, c in zip(self.dns_keys, self.dns)}}
        for name in self.WITHOUT:
            for part in ("dial", "dns"):
                self.assertIn(f"{part}_without_{name}", self.rec, f"快照里没有 {part}_without_{name}" + HINT)
            got = {**self.rec[f"dial_without_{name}"], **self.rec[f"dns_without_{name}"]}
            self.assertEqual(sorted(got), sorted(normal), name)
            for k, want in normal.items():
                self.assertEqual(got[k], "domestic" if k in moved[name] else want, f"去掉 {name} 后的 {k}")


class StrictWithRealSets(unittest.TestCase):
    """Loon / Quantumult X 严格版在真实数据下（上游的广告集合、Loon 多订阅的国内域名集合取成员快照；自有清单用这次生成的内容）。
    路由结果符合人工期望已经由 RealRoutes.test_expectations_hold_with_real_sets 核对；这里看“不在本机解析”。"""

    def setUp(self):
        self.m, _ = model_and_plan()
        self.probes = rd.collect_probes(self.m)

    def resolved_hosts(self, client):
        fx, out = fx_for(client), []
        for p in self.probes:
            if not p["host"]:
                continue
            trace = {}
            route(client, conn(p), fx, trace=trace)
            if trace.get("resolved"):
                out.append(p["host"])
        return sorted(set(out))

    def test_strict_configs_never_resolve_for_rule_matching(self):
        for client in STRICT_CLIENTS:
            self.assertEqual(self.resolved_hosts(client), [], f"{client}：这些域名仍要先在本机解析才能判断规则")

    def test_upstream_lists_have_no_ip_rule_that_would_make_loon_strict_resolve(self):
        """Loon 严格版的前提之一：它订阅的上游规则文件里，按 IP 判断的规则都带 no-resolve。
        本地规则由写盘前的结构检查管（tests/test_strict.py）；上游文件的内容本工程管不到，由 tools/check_real_routes.py
        在读真实文件时数出来、记进快照，这里核对记录的是 0。模拟器对 Loon 的远程规则就是按“不会为它解析”算的
        （emulate._loon_like_route 的 remote_ip_resolves），所以这一项不成立时，上面那一项“不在本机解析”的结论也不能用。
        Quantumult X 没有 no-resolve 这个参数：它的严格版靠域名兜底先接住域名，不靠这一条。"""
        urls = rd.upstream_remote_lists(self.m)["loon"]
        sizes = snapshot()["sizes"]["loon"]
        self.assertEqual(sorted(urls), sorted(sizes), "Loon 订阅的上游规则文件都要在快照里" + HINT)
        self.assertEqual(len(urls), 3, "标准版的两份广告集合，加严格版多订阅的国内域名集合")
        for url in urls:
            self.assertIn("ip_resolving", sizes[url], url + HINT)
            self.assertEqual(sizes[url]["ip_resolving"], 0,
                             f"{url} 里有不带 no-resolve 的 IP 规则（{sizes[url].get('ip_resolving_examples')}）："
                             "Loon 严格版里没被域名规则接住的域名会为它在本机解析")
        self.assertGreater(sum(sizes[u]["ip"] for u in urls), 100, "广告集合里本来就有一百多条 IP 段：这项检查不是空的")

    def test_standard_configs_do_resolve_unlisted_hosts(self):
        """对照：标准版里没被域名规则接住的域名都要先解析——严格版要解决的就是这件事，这里确认用例里确实有这样的主机。"""
        for client in STRICT_OF:
            hosts = self.resolved_hosts(client)
            self.assertGreater(len(hosts), 10 if family(client) == "stash" else 20, client)
            self.assertIn("never-listed-site.org", hosts)

    def test_where_strict_and_standard_differ(self):
        """真实数据下，严格版和同一个 App 的标准版去向不同的主机，只有用例里写明的那些（per_client 里给严格版单独写了期望的）。"""
        for std, strict in STRICT_OF.items():
            a, b = fx_for(std), fx_for(strict)
            differ = sorted({p["host"] or p["ip"] for p in self.probes if route(std, conn(p), a) != route(strict, conn(p), b)})
            declared = sorted({p["host"] or p["ip"] for p in self.probes if p["expect"][expect_key(strict)] != p["expect"][expect_key(std)]})
            self.assertEqual(differ, declared, strict)
            self.assertIn("unknown-cn.example", differ)


class RealOnlyCases(unittest.TestCase):
    def test_real_only_cases_come_from_upstream_data(self):
        """cases.yaml 的 real_only 要名副其实。现在两条是同一件事：blackmatrix7 的 AdvertisingLite 收了“要真实地址的名单”里的
        主机，domain-list-community 的广告集合没有收。r12–r14 时标准版 Loon / Quantumult X 因此拦了它们（待决事项 18）；
        2026-10-07 起四端都把名单固定直连（待决事项 15 方案二；2026-10-13 加的 Stash 也是），本地规则排在远程广告集合之前，各端都是直连（期望写的就是 DIRECT）。
        这里核对“真实的广告集合里确实有它们”——上游改掉以后重新生成快照，这里会失败：把那一条连同 docs/06 的说明一起删掉。"""
        m, _ = model_and_plan()
        snap = snapshot()
        names = [(r.get("suffix"), r.get("domain")) for r in m.dns["real_ip"]]
        self.assertTrue(CASES["real_only"])
        for c in CASES["real_only"]:
            host = c["host"]
            self.assertTrue(any((s and emulate.suffix_match(host, s)) or host == d for s, d in names), f"{host} 不在要真实地址的名单里")
            rec = snap["hosts"][host]
            for fam in ("loon", "quantumultx"):
                ads = [x["url"] for x in m.adblock["remote_lists"][fam]]
                self.assertTrue(any(u in rec[fam] for u in ads), f"{fam}：真实的广告集合里已经没有 {host} 了" + HINT)
            self.assertEqual(c["expect"], "DIRECT")
            self.assertNotIn("per_client", c, "各端都固定直连，不该再有哪一端不同")
            self.assertNotIn("category-ads-all", rec["mihomo"])
            self.assertNotIn("geosite-category-ads-all", rec["singbox"])
            self.assertTrue(c.get("why"))


class DnsLeakChecks(unittest.TestCase):
    """“国外的连接，名字不要让国内 DNS 看到”的三项固定核对（2026-10-06）。期望在 cases.yaml，人工写的；
    这里对照快照里官方内核（mihomo、sing-box 两个版本）的记录。记录和期望逐条相同已经由 MihomoDial、SingboxDns 里
    的测试核对过，这里补上：三类用例都在、境外 DNS 不应答那一遍确实跑了而且结果不变。"""

    FAMILIES = (("mihomo", "mihomo", "foreign", "domestic"), ("singbox", "singbox", "dns-foreign", "dns-cn"),
                ("singbox112", "singbox", "dns-foreign", "dns-cn"))

    def test_the_three_kinds_of_cases_exist_and_hold(self):
        for key, fam, foreign, domestic in self.FAMILIES:
            cases = CASES[f"{fam}_dial"]
            rec = snapshot()["official"][key]["dial"]
            proxied = [c for c in cases if c["kind"] == "proxied"]
            unlisted = [c for c in cases if c["kind"] == "unlisted"]
            self.assertGreaterEqual(len(proxied), 3, key)
            self.assertGreaterEqual(len(unlisted), 2, key)
            for c in proxied:
                self.assertEqual(c["expect"], "none")
                self.assertEqual(rec[rd.dial_key(c)], "none", f"{key} {c['host']}：走代理组的域名被拿去解析了" + HINT)
            for c in unlisted:
                self.assertEqual(c["expect"], foreign)
                self.assertEqual(rec[rd.dial_key(c)], foreign, f"{key} {c['host']}：没被接住的域名应该只问境外 DNS" + HINT)
            for c in proxied + unlisted:
                self.assertFalse(c["host"].endswith(".example") or c["host"] == "api.anthropic.com",
                                 "这两类名字不能用：上游的 private 集合收了 example 后缀；核对环境的 hosts 文件里有 api.anthropic.com")
        # 两个内核用的是同一批名字，归类一一对应。节点的公网域名：sing-box 有单独的 dns-node（2026-12-06 起查节点域名用的普通 DNS）；
        # mihomo 那边的替身按地址归类，223.5.5.5 这组普通 DNS 和国内 DoH 都算 domestic，分不出来
        pair = {"none": "none", "foreign": "dns-foreign", "domestic": "dns-cn", "system": "dns-local"}

        def paired(c):
            return "dns-node" if (c["kind"], c["expect"]) == ("node", "domestic") else pair[c["expect"]]
        self.assertEqual([(c["kind"], rd.dial_name(c), paired(c)) for c in CASES["mihomo_dial"]],
                         [(c["kind"], rd.dial_name(c), c["expect"]) for c in CASES["singbox_dial"]])

    def test_silent_foreign_dns_changes_nothing(self):
        """境外 DNS 的替身只收不答、每个连接保持十几秒：收到查询的替身和正常那一遍完全相同，
        而且确实有用例问到了境外 DNS（否则这一遍什么也没证明）。"""
        for key, fam, foreign, domestic in self.FAMILIES:
            rec = snapshot()["official"][key]
            cases = rd.silent_cases(CASES[f"{fam}_dial"])
            self.assertIn("dial_foreign_silent", rec, f"快照里没有 {key} 的“境外 DNS 不应答”记录" + HINT)
            silent = rec["dial_foreign_silent"]
            self.assertEqual(sorted(silent), sorted(rd.dial_key(c) for c in cases), key + HINT)
            for c in cases:
                k = rd.dial_key(c)
                self.assertEqual(silent[k], rec["dial"][k], f"{key} {k}：境外 DNS 不应答时结果变了")
                self.assertEqual(silent[k], c["expect"], f"{key} {k}")
            self.assertGreaterEqual(sum(v == foreign for v in silent.values()), 2, key)
            self.assertIn(domestic, silent.values(), f"{key}：要有一条直连公网域名的对照")
            self.assertNotIn(domestic, [silent[rd.dial_key(c)] for c in cases if c["kind"] in rd.SILENT_KINDS])
            # 设备发来的 DNS 查询那一半
            self.assertEqual(rec["dns_foreign_silent"], rec["dns"], f"{key}：境外 DNS 不应答时，查询交给谁变了")
            self.assertGreaterEqual(sum(v == foreign for v in rec["dns_foreign_silent"].values()), 2, key)

    def test_mihomo_device_queries_for_proxied_and_unlisted_names(self):
        """mihomo 上设备发来的查询：A 直接给假地址，HTTPS 回空应答，都不向上游查询；其他类型交给境外 DNS。"""
        rec = snapshot()["official"]["mihomo"]["dns"]
        by = {f"{c['host']} {c['type']}": c for c in CASES["mihomo_dns"]}
        self.assertEqual(rec["chatgpt.com A"], "fake-ip")
        self.assertEqual(rec["api.openai.com HTTPS"], "empty")
        self.assertEqual(rec["claude.ai TXT"], "foreign")
        self.assertEqual(rec["never-listed-query.net A"], "fake-ip")
        self.assertEqual(rec["never-listed-txt.net TXT"], "foreign")
        self.assertEqual(rec["www.qq.com TXT"], "domestic")
        for k in ("chatgpt.com A", "api.openai.com HTTPS", "claude.ai TXT", "never-listed-query.net A", "never-listed-txt.net TXT"):
            self.assertNotIn("limit", by[k])


class DnsRouteConsistency(unittest.TestCase):
    """国内 DNS 与路由的逐条扫描（2026-10-06；怎么扫的见 tools/dns_route_consistency.py；r12 时叫“全集一致性”）。
    快照的 consistency 里记着：名字会交给国内 DNS 的代表主机有多少、其中路由走代理组的是哪些。
    这里核对：集合里的条目确实都扫到了；走代理组的每一个主机都属于 cases.yaml 的 dns_route_consistency 里列出的已知类别，
    判断类别用的是统一源（不是快照自己的说法）；每个已知类别都确实还有主机。"""

    def setUp(self):
        self.m, self.plan = model_and_plan()
        self.snap = snapshot()
        self.assertIn("consistency", self.snap, "快照里没有逐条扫描的记录" + HINT)
        self.cons = self.snap["consistency"]
        self.real_ip = [(r.get("suffix"), r.get("domain")) for r in self.m.dns["real_ip"]]

    def in_real_ip(self, host):
        host = host[len("probe-x1."):] if host.startswith("probe-x1.") else host
        return any((s and emulate.suffix_match(host, s)) or host == d for s, d in self.real_ip)

    def kind_of(self, fam, item):
        from generator.model import most_specific
        host, group = item["host"], item["route"]
        if fam == "singbox":
            return "real_ip" if self.in_real_ip(host) else None
        if item["via"] == "geosite:private":
            return "private"
        rule = most_specific(self.plan.exceptions + self.plan.product_for("mihomo"), host)
        if rule is not None and rule.target == group and group not in NOT_PROXIED:
            return "product_cn"
        return None

    def test_sweep_covered_the_full_sets(self):
        sizes = self.snap["sizes"]
        mi = self.cons["mihomo"]["swept"]
        # 2026-10-07 起 private 集合交给系统 DNS（待决事项 14 方案二），不再是“名字会交给国内 DNS”的集合，不扫
        self.assertEqual(mi["sets"], {"cn": sizes["mihomo"]["cn"]})
        self.assertGreater(mi["from_sets"], sizes["mihomo"]["cn"], "后缀条目除了本身还要取一个子域")
        self.assertGreater(mi["from_rules"], 500)
        for key in ("singbox", "singbox112"):
            sb = self.cons[key]["swept"]
            self.assertEqual(sb["sets"], {"geosite-cn": sizes["singbox"]["geosite-cn"]}, key)
            self.assertGreater(sb["from_sets"], sizes["singbox"]["geosite-cn"], key)
            self.assertGreater(sb["from_rules"], 500, key)
        for key, rec in self.cons.items():
            self.assertEqual(rec["to_domestic"], rec["consistent"] + len(rec["default_direct"]) + len(rec["mismatch"]), key)
            self.assertGreater(rec["consistent"], 0.99 * rec["to_domestic"], key)
            checked = len({x["host"] for x in rec["mismatch"] + rec["default_direct"]})
            self.assertGreaterEqual(rec["official_checked"], checked + 100, f"{key}：交给官方内核核对的主机太少")

    def test_every_mismatch_belongs_to_a_known_kind(self):
        known = {fam: [x["kind"] for x in items] for fam, items in CASES["dns_route_consistency"].items()}
        self.assertEqual(sorted(known), ["mihomo", "singbox"])
        for key, fam in (("mihomo", "mihomo"), ("singbox", "singbox"), ("singbox112", "singbox")):
            rec = self.cons[key]
            seen, unknown = set(), []
            for item in rec["mismatch"]:
                kind = self.kind_of(fam, item)
                if kind is None or kind not in known[fam]:
                    unknown.append(f"{item['host']} → {item['route']}（来自 {item['via']}）")
                else:
                    seen.add(kind)
            self.assertEqual(unknown, [], f"{key}：这些主机的名字会交给国内 DNS、连接却走代理组，而且不属于任何已知类别" + HINT)
            self.assertEqual(sorted(seen), sorted(known[fam]), f"{key}：cases.yaml 里列的已知类别，和实际扫出来的不是同一批")
        for fam, items in CASES["dns_route_consistency"].items():
            for x in items:
                self.assertRegex(x["why"], r"待决事项 \d+", f"{fam} {x['kind']}：每一类都要指到 docs/06 的待决事项")

    def test_default_direct_groups_are_what_they_say(self):
        """归“默认直连、可以切换”的组的主机：那个组的首选确实是直连（Apple 那几个组，2026-10-07 起还有 Bilibili 港澳台；
        2026-12-06 起 Apple AI、Apple Push 的首选写成“国内直连”组，效果和 DIRECT 一样）。默认状态下它们是一致的；
        用户把组切到代理以后，这些名字就变成“国内 DNS 解析、走代理”——docs/06 里写了。"""
        defaults = CASES["defaults"]
        for key, rec in self.cons.items():
            for item in rec["default_direct"]:
                self.assertIn(defaults.get(item["route"]), ("DIRECT", "国内直连"), f"{key} {item['host']} → {item['route']}")

    def test_singbox_and_mihomo_both_have_the_product_layer(self):
        """两个内核的 DNS 上都有“走代理组的产品域名先判断”一层：sing-box 一直在 DNS 规则里；mihomo 是 r14 在 nameserver-policy 里加的
        （2026-10-07，GPT 审核 r13 的 R13-F01，待决事项 16 用户选了改）。同一天用户又定了第 15 项（名单固定直连）、第 14 项
        （mihomo 的 private 集合交给系统 DNS），sing-box 的“要真实地址的名单”、mihomo 的 private 集合两类也没有了：
        两端“名字交给国内 DNS、连接走代理组”的代表主机都应该是 0 个。
        另外，快照里记着两端的自检：把产品域名那一层拿掉再扫，走代理组的主机会多出一大批。"""
        sb = self.cons["singbox"]
        self.assertEqual(sb["mismatch"], [])
        self.assertEqual(self.cons["singbox112"]["mismatch"], [])
        self.assertGreater(sb["without_product_dns_rules"], len(sb["mismatch"]) + 20)
        mi = self.cons["mihomo"]["mismatch"]
        kinds = [self.kind_of("mihomo", x) for x in mi]
        self.assertEqual(kinds.count("product_cn"), 0, "mihomo 上又出现了“名字交给国内 DNS、规则交给代理组”的产品域名")
        self.assertEqual(mi, [])
        # mihomo 的自检：拿掉产品域名那一层再扫，多出来的就是这一层管到的主机，它们都交给官方内核查过 TXT（都由境外 DNS 收到）
        self.assertGreater(self.cons["mihomo"]["without_product_dns_rules"], len(mi) + 50)
        self.assertEqual(self.cons["mihomo"]["product_layer_checked"], self.cons["mihomo"]["without_product_dns_rules"] - len(mi))
        self.assertNotIn("qwen.ai", {x["host"] for x in mi})
        self.assertEqual(self.snap["official"]["mihomo"]["dns"]["qwen.ai TXT"], "foreign")


class ProbeReplyParsing(unittest.TestCase):
    """核对工具怎么认“内核自己回了什么”（tools/check_real_routes.py 的 dns_exchange、reply_kind）。不需要官方内核：
    本机起一个只回一次的假 DNS 服务器，回几种构造好的应答，看每种是不是都认对。
    2026-10-07 处理 GPT 对 r12 的审核时发现：以前只读应答里的 A 记录、按“没有 A 记录”判空应答，所以 AAAA 查询拿到了地址、
    HTTPS 查询拿到了记录，也会被记成 empty——审核方第 8 条说的“AAAA 全部为空应答”这类结论，这个工具其实看不出真假（变异 M100）。"""

    FAKE_NET = None

    @classmethod
    def setUpClass(cls):
        import ipaddress
        import check_real_routes as crr  # noqa: E402（tools/ 已在 sys.path 里）
        cls.crr = crr
        cls.FAKE_NET = ipaddress.ip_network("198.18.0.0/16")

    def ask(self, qtype, answers=(), rcode=0):
        """answers：[(记录类型, 记录内容的字节)]。返回 dns_exchange 的结果。"""
        import socket
        import struct
        import threading
        srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        srv.bind(("127.0.0.1", 0))
        srv.settimeout(5)

        def serve():
            data, addr = srv.recvfrom(4096)
            _, _, end = self.crr._parse_question(data)
            head = data[:2] + struct.pack("!HHHHH", 0x8180 | rcode, 1, len(answers), 0, 0)
            body = b"".join(b"\xc0\x0c" + struct.pack("!HHIH", t, 1, 60, len(rd_)) + rd_ for t, rd_ in answers)
            srv.sendto(head + data[12:end] + body, addr)

        th = threading.Thread(target=serve, daemon=True)
        th.start()
        try:
            return self.crr.dns_exchange(srv.getsockname()[1], "probe.example", qtype)
        finally:
            th.join(5)
            srv.close()

    def kind(self, reply):
        return self.crr.reply_kind(reply, self.FAKE_NET)

    def test_each_kind_of_reply_is_told_apart(self):
        import ipaddress
        import socket
        q = self.crr.QTYPE
        aaaa = self.ask(q["AAAA"], [(28, ipaddress.ip_address("2001:2::5").packed)])
        self.assertEqual(aaaa, (0, ["2001:2::5"], 1), "AAAA 记录要读出来：应答里有地址，不是空应答")
        self.assertEqual(self.kind(aaaa), "answer:2001:2::5", "AAAA 查询拿到了地址，不是空应答")
        https = self.ask(q["HTTPS"], [(65, b"\x00\x01\x00")])
        self.assertEqual(https, (0, [], 1), "HTTPS 记录不是地址，但要算进记录数：它不是空应答")
        self.assertEqual(self.kind(https), "records:1", "HTTPS 查询拿到了一条记录，不是空应答")
        self.assertEqual(self.kind(self.ask(q["AAAA"])), "empty")
        self.assertEqual(self.kind(self.ask(q["HTTPS"])), "empty")
        self.assertEqual(self.kind(self.ask(q["A"], [(1, socket.inet_aton("198.18.0.7"))])), "fake-ip")
        self.assertEqual(self.kind(self.ask(q["A"], [(1, socket.inet_aton("203.0.113.5"))])), "answer:203.0.113.5")
        self.assertEqual(self.kind(self.ask(q["A"], rcode=2)), "rcode-2")
        self.assertEqual(self.kind(None), "no-reply")

    def test_names_ending_in_a_pointer_after_labels_are_read(self):
        """GPT 审核 r13 的 R13-F04：记录的名字可以是“几个标签 + 一个压缩指针”（RFC 1035 第 4.1.4 节），例如 CNAME 之后的
        cdn.example.com 写成“cdn + 指向问题区 example.com 的指针”。以前只在名字的第一个字节看指针，这种合法的应答被读错、
        记成 rcode--1（变异 M101）。读不懂的应答现在记 unparsed，不再冒充应答码。"""
        import socket
        import struct
        import threading

        def serve(build):
            srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            srv.bind(("127.0.0.1", 0))
            srv.settimeout(5)

            def run():
                data, addr = srv.recvfrom(4096)
                srv.sendto(build(data), addr)
            th = threading.Thread(target=run, daemon=True)
            th.start()
            try:
                return self.crr.dns_exchange(srv.getsockname()[1], "www.example.com", self.crr.QTYPE["A"])
            finally:
                th.join(5)
                srv.close()

        def cname_then_a(data):
            _, _, end = self.crr._parse_question(data)
            head = data[:2] + struct.pack("!HHHHH", 0x8180, 1, 2, 0, 0)
            # 问题区的 www.example.com 从偏移 12 开始，example.com 在偏移 16
            cname = b"\xc0\x0c" + struct.pack("!HHIH", 5, 1, 60, 6) + b"\x03cdn\xc0\x10"
            a = b"\x03cdn\xc0\x10" + struct.pack("!HHIH", 1, 1, 60, 4) + socket.inet_aton("192.0.2.7")
            return head + data[12:end] + cname + a

        def cut_short(data):
            _, _, end = self.crr._parse_question(data)
            return data[:2] + struct.pack("!HHHHH", 0x8180, 1, 1, 0, 0) + data[12:end] + b"\xc0\x0c\x00\x01"

        got = serve(cname_then_a)
        self.assertEqual(got, (0, ["192.0.2.7"], 2), "CNAME + A 的正常应答要读出地址和记录数")
        self.assertEqual(self.kind(got), "answer:192.0.2.7")
        self.assertEqual(self.kind(serve(cut_short)), "unparsed", "读不懂的应答记 unparsed，不能冒充应答码")


class Socks5RecorderTool(unittest.TestCase):
    """出站核对用的本机 SOCKS5 接收端（tools/check_real_routes.py 的 Socks5Recorder、received_by_node；2026-10-13，GPT 审核 r14 的
    建议 S01）。不需要官方内核：自己当客户端发 CONNECT、UDP 包（RFC 1928 第 4、7 节的格式），看接收端记下的和认回的主机对不对。
    接收端坏了时，结果会全是“-”，看起来像“内核没有发出”，所以单独核对它。"""

    @classmethod
    def setUpClass(cls):
        import check_real_routes as crr  # noqa: E402（tools/ 已在 sys.path 里）
        cls.crr = crr

    def test_records_names_and_addresses(self):
        import socket
        import struct
        import time
        crr = self.crr
        answers = crr._PerHostLoopback(["a.example", "b.example", "c.example"])
        self.assertEqual(answers.get("B.Example."), "127.0.1.2")
        self.assertEqual(answers.get("other.example"), "127.0.0.1")
        rec = crr.Socks5Recorder()
        rec.start()
        try:
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.sendall(b"\x05\x01\x00")
                self.assertEqual(s.recv(2), b"\x05\x00")
                s.sendall(b"\x05\x01\x00\x03\x09a.example" + struct.pack("!H", 443))
                self.assertEqual(s.recv(10)[:2], b"\x05\x00")
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.sendall(b"\x05\x01\x00")
                s.recv(2)
                s.sendall(b"\x05\x03\x00\x01" + bytes(6))
                rep = s.recv(10)
                relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
                with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                    u.sendto(b"\x00\x00\x00\x01" + socket.inet_aton("127.0.1.2") + struct.pack("!H", 443) + b"x", relay)
                    u.sendto(b"\x00\x00\x00\x03\x09a.example" + struct.pack("!H", 443) + b"x", relay)
                    time.sleep(0.5)
        finally:
            rec.close()
        self.assertEqual(sorted(rec.seen), [("tcp", "domain", "a.example"), ("udp", "domain", "a.example"), ("udp", "ip", "127.0.1.2")])
        self.assertEqual(rec.invalid, [])
        hosts = ["a.example", "b.example", "c.example"]
        self.assertEqual(crr.received_by_node(rec, answers, hosts, "udp"), {"a.example": "domain", "b.example": "ip", "c.example": "-"})
        # 只看指定的传输方式（GPT 审核 r15 的建议：以前 TCP、UDP 的记录混在一起认主机）
        self.assertEqual(crr.received_by_node(rec, answers, hosts, "tcp"), {"a.example": "domain", "b.example": "-", "c.example": "-"})

    def test_refusal_ends_with_fin_not_rst(self):
        """第二份全项目复核 C9、第三份 F05：拒绝不支持的命令时只读了请求的前 3 个字节，剩下的还在接收缓冲区里就 close()，
        内核发的是 RST。Windows 收到 RST 会把还没取走的应答一起丢掉（test_records_every_request_it_refuses 在 Windows 上读到空）；
        Linux 上应答照样读得到，但接着再读会报 ConnectionResetError。现在先发 FIN、读掉剩下的再关：应答之后读到的是正常的结束。"""
        import socket
        import time
        rec = self.crr.Socks5Recorder()
        rec.start()
        try:
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.sendall(b"\x05\x01\x00")
                self.assertEqual(s.recv(2), b"\x05\x00")
                s.sendall(b"\x05\x02\x00\x01" + bytes(6))          # BIND：不支持；后 7 个字节接收端不会去读
                time.sleep(0.15)
                self.assertEqual(s.recv(10)[:2], b"\x05\x07")
                try:
                    end = s.recv(10)
                except ConnectionResetError as e:
                    end = e
                self.assertEqual(end, b"", "应答之后应当是正常的结束（FIN），不是连接被重置")
        finally:
            rec.close()

    def test_read_remote_recognises_clash_lists_with_either_slash(self):
        """第三份全项目复核 F06：以前只认 os.sep，Windows 上传正斜杠的路径时，blackmatrix7 给 Clash 的 .txt 被当成 .list 读，
        “+.cn”这类后缀全成了字面主机名，而且不报错。"""
        import shutil
        import tempfile
        from unittest import mock
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "rule", "Clash", "X"))
            p = os.path.join(d, "rule", "Clash", "X", "X_Domain_For_Clash.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("+.cn\nwww.example.com\n")
            for sep in ("/", "\\"):
                with mock.patch.object(rd.os, "sep", sep):
                    rl = rd.read_remote(p)
                self.assertIn("cn", rl.domains.suffix, sep)
                self.assertNotIn("+.cn", rl.domains.full, sep)
        finally:
            shutil.rmtree(d)

    def test_refuses_what_rfc1928_says_to_refuse(self):
        """RFC 1928 要求拒绝或丢掉的，接收端不能记成“节点收到了”（2026-10-13，GPT 审核 r15 的 R15-F01，三个反例照审核报告的复现写）：
        客户端没提供“不要认证”时回 05 FF（第 3 节）；请求的 RSV 不是 0 时回错误（第 4 节）；UDP 包分了片（FRAG 不是 0）、RSV 不是 0、
        不是从这个关联的客户端地址发来的，都丢掉（第 7 节）；控制用的 TCP 连接断了以后，这个关联就结束（第 6 节）。
        这些都记进 invalid（最后一种不进 invalid：UDP 口已经关了，什么都收不到，测试看的是本机回了“端口不可达”），
        seen 里只有合规的那一个包。"""
        import socket
        import struct
        import time
        crr = self.crr
        rec = crr.Socks5Recorder()
        rec.start()

        def udp_packet(rsv: bytes, frag: int, host: str) -> bytes:
            return rsv + bytes([frag, 3, len(host)]) + host.encode() + struct.pack("!H", 443) + b"payload"
        try:
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.sendall(b"\x05\x01\x02")              # 只提供“用户名 / 密码”
                self.assertEqual(s.recv(2), b"\x05\xff")
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.sendall(b"\x05\x01\x00")
                self.assertEqual(s.recv(2), b"\x05\x00")
                s.sendall(b"\x05\x01\x07\x03\x09r.example" + struct.pack("!H", 443))   # RSV = 7
                self.assertNotEqual(s.recv(10)[:2], b"\x05\x00")
            c = socket.create_connection(("127.0.0.1", rec.port), timeout=5)
            c.sendall(b"\x05\x01\x00")
            c.recv(2)
            c.sendall(b"\x05\x03\x00\x01" + bytes(6))
            rep = c.recv(10)
            relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.sendto(udp_packet(b"\x00\x00", 0, "valid.example"), relay)
                u.sendto(udp_packet(b"\x00\x00", 1, "fragment.example"), relay)
                u.sendto(udp_packet(b"\x00\x01", 0, "rsv.example"), relay)
                time.sleep(0.5)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
                try:
                    other.bind(("127.0.0.2", 0))       # 不是发起这个关联的那个地址
                    stranger = True
                except OSError:                        # Mac 上默认只有 127.0.0.1 这一个本机地址（Errno 49）：这一种不试，别的照查
                    stranger = False
                if stranger:
                    other.sendto(udp_packet(b"\x00\x00", 0, "stranger.example"), relay)
                    time.sleep(0.5)
            c.close()
            time.sleep(0.8)
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.settimeout(3)
                u.connect(relay)
                u.send(udp_packet(b"\x00\x00", 0, "afterclose.example"))
                # UDP 口真的关了：本机回“端口不可达”，连接过的 UDP 套接字接着收就报错（Linux / macOS 是 ConnectionRefusedError，
                # Windows 是 ConnectionResetError）；口还开着的话这里等 3 秒超时，测试失败
                try:
                    closed = not u.recv(100)
                except ConnectionError:
                    closed = True
                except socket.timeout:
                    closed = False
                self.assertTrue(closed, "控制连接断了以后，UDP 口还开着")
        finally:
            rec.close()
        self.assertEqual(rec.seen, [("udp", "domain", "valid.example")])
        reasons = " / ".join(why for why, _ in rec.invalid)
        for word in ("不要认证", "RSV", "FRAG") + (("客户端地址",) if stranger else ()):
            self.assertIn(word, reasons)
        self.assertEqual(len(rec.invalid), 5 if stranger else 4, rec.invalid)

    def test_records_every_request_it_refuses(self):
        """以前拒绝了却没记下的几种请求，现在都记进 invalid（2026-10-14，GPT 审核 r16 的 R16-F02，前三个照审核报告的探针写）：
        地址类型不认识（回 05 08，RFC 1928 第 6 节）；请求只发了一部分就断开（记成“不完整”）；不支持的命令（回 05 07）；
        握手只发了一个字节就断开。一个字节都没发就断开的连接不是不合规的报文：不进 invalid，只数在 empty 里；
        正常 CONNECT 发完、对方关掉，不算异常。"""
        import socket
        import time
        crr = self.crr
        rec = crr.Socks5Recorder()
        rec.start()

        def talk(*chunks, half_close=True, reply_len=0):
            with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
                s.settimeout(3)
                for ch in chunks:
                    s.sendall(ch)
                    time.sleep(0.15)
                if half_close:
                    s.shutdown(socket.SHUT_WR)
                out = b""
                try:
                    while True:
                        d = s.recv(64)
                        if not d:
                            break
                        out += d
                except OSError:
                    pass
            time.sleep(0.3)
            return out
        try:
            self.assertEqual(talk(b"\x05\x01\x00", b"\x05\x01\x00\x09", half_close=False)[2:4], b"\x05\x08")
            self.assertEqual(talk(b"\x05\x01\x00", b"\x05\x01\x00\x01\x7f"), b"\x05\x00")
            self.assertEqual(talk(b"\x05\x01\x00", b"\x05\x02\x00\x01" + bytes(6), half_close=False)[2:4], b"\x05\x07")
            talk(b"\x05")
            n_invalid = len(rec.invalid)
            talk()                                     # 空连接
            talk(b"\x05\x01\x00", b"\x05\x01\x00\x03\x09n.example\x01\xbb")      # 正常的 CONNECT
        finally:
            rec.close()
        reasons = [why for why, _ in rec.invalid]
        self.assertEqual(n_invalid, 4, rec.invalid)
        self.assertEqual(len(rec.invalid), 4, "空连接、正常的 CONNECT 不该记进 invalid：" + repr(rec.invalid))
        self.assertIn("地址类型不认识", reasons[0])
        self.assertIn("请求不完整", reasons[1])
        self.assertIn("不支持的命令", reasons[2])
        self.assertIn("握手不完整", reasons[3])
        self.assertEqual(rec.empty, 1)
        self.assertEqual(rec.seen, [("tcp", "domain", "n.example")])

    def test_dns_stub_keeps_queries_it_cannot_read(self):
        """DNS 替身读不懂的查询记进 unparsed，close_stubs 关的时候报错，不把结果当成“没有收到查询”（2026-10-14，GPT 审核 r16 的
        R16-F02 之后自查的同类问题：以前直接丢掉）。读得懂的照常记在 seen 里、照常回答，关的时候不报错。"""
        import socket
        import time
        crr = self.crr
        ok, bad = crr.DnsStub("ok", {}), crr.DnsStub("bad", {})
        for st in (ok, bad):
            st.start()
        self.assertIsNotNone(crr.dns_query(ok.port, "good.example", 1))
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x05short", ("127.0.0.1", bad.port))   # 名字没写完
            time.sleep(0.3)
        self.assertEqual(ok.seen, [("good.example", 1)])
        self.assertEqual(ok.unparsed, [])
        self.assertEqual(len(bad.unparsed), 1)
        crr.close_stubs([ok])
        with self.assertRaises(RuntimeError) as cm:
            crr.close_stubs([bad])
        self.assertIn("读不懂的查询", str(cm.exception))

    # 下面几项（2026-10-15，GPT 审核 r17 的 R17-F01）核对“停下时先把已经收到的处理完、线程结束，再汇总”。
    # 用 Event 把接收线程拦在处理之前，先后顺序是定死的；“包已经进了 UDP 口”“服务端已经读到 EOF”也是等到看得见了再往下。
    # 剩下一处要给时间：先确认关的那一方已经设了停止标记，再看它 0.5 秒内有没有返回——实现正确时它要等到放行才可能返回，
    # 实现回到以前（不等线程）时它设完标记就返回；“返回得太早”只能这样看（GPT 审核 r18 的 R18-S01）。其余的超时只防卡死。

    def _gate(self, name, when=lambda *a, **k: True):
        """把 check_real_routes 里的函数 name 换成“先拦住、放行以后再照常调用”的版本（when 为真的那一次才拦）。
        返回 (entered, release)；测试结束时自动放行、换回原函数。"""
        import threading
        crr = self.crr
        real = getattr(crr, name)
        entered, release = threading.Event(), threading.Event()

        def gated(*a, **k):
            if not entered.is_set() and when(*a, **k):
                entered.set()
                release.wait(10)
            return real(*a, **k)
        setattr(crr, name, gated)
        self.addCleanup(setattr, crr, name, real)
        self.addCleanup(release.set)
        return entered, release

    def _in_thread(self, fn):
        """在另一个线程里调 fn，结果（返回值或 RuntimeError 的文字）放进返回的列表。"""
        import threading
        out = []

        def run():
            try:
                out.append(fn())
            except RuntimeError as e:
                out.append("RuntimeError: " + str(e))
        t = threading.Thread(target=run, daemon=True)
        t.start()
        return t, out

    def test_close_stubs_waits_for_a_query_already_received(self):
        """替身已经收到查询、还没处理完时，close_stubs 不能先返回；处理完以后它要报出这条读不懂的查询。
        照审核报告的复现一写（同一个截断的查询）：r17 的 close_stubs 在这里直接返回、不报错，放行以后才记下这条查询。
        拦住的时候再到一个正常的查询（还在 socket 里排着）：停下以前到了的也要处理完、记进 seen。"""
        import socket
        crr = self.crr
        packet = bytes.fromhex("1234010000010000000000000573686f7274")
        entered, release = self._gate("_parse_question")
        st = crr.DnsStub("probe", {})
        self.addCleanup(st.stop)
        st.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(packet, ("127.0.0.1", st.port))
            self.assertTrue(entered.wait(5), "替身没有收到查询")
            u.sendto(b"\x56\x78\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x06queued\x00\x00\x01\x00\x01", ("127.0.0.1", st.port))
        t, out = self._in_thread(lambda: crr.close_stubs([st]))
        self.assertTrue(st._dns_stop_event.wait(5), "close_stubs 没有开始停替身")
        t.join(0.5)
        self.assertTrue(t.is_alive(), f"替身还没处理完收到的查询，close_stubs 就返回了：{out}")
        self.assertEqual(st.unparsed, [])
        release.set()
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(len(out), 1, out)
        self.assertIn("读不懂的查询", out[0])
        self.assertIn(packet.hex(), out[0])
        self.assertEqual(st.seen, [("queued", 1)], "停下以前已经到了的查询没有处理")
        self.assertTrue(st.stopped)

    def test_close_stubs_reports_a_receiver_that_does_not_finish(self):
        """接收线程在限定时间里没有结束（这里一直拦着），close_stubs 要报错，不能当作“没有问题”——这时收到的查询可能没有记全。"""
        import socket
        crr = self.crr
        entered, release = self._gate("_parse_question")
        st = crr.DnsStub("probe", {})
        self.addCleanup(st.stop)
        st.start()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x02ok\x00\x00\x01\x00\x01", ("127.0.0.1", st.port))
        self.assertTrue(entered.wait(5), "替身没有收到查询")
        with self.assertRaises(RuntimeError) as cm:
            crr.close_stubs([st], timeout=0.3)
        self.assertIn("没有结束", str(cm.exception))
        self.assertFalse(st.stopped)
        release.set()
        self.assertTrue(st.stop(5))
        self.assertEqual(st.seen, [("ok", 1)])

    def test_recorder_stop_waits_for_a_request_already_received(self):
        """测试节点已经收到 CONNECT、还没记下时，stop() 不能先返回；记下以后返回 True。r17 的 close() 不等处理连接的线程。"""
        import socket
        import struct
        crr = self.crr
        entered, release = self._gate("_socks_addr", when=lambda read, atyp=None: atyp is not None)   # 只拦请求里的地址
        rec = crr.Socks5Recorder()
        self.addCleanup(rec.stop)
        rec.start()
        host = "slow.example"
        with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
            s.sendall(b"\x05\x01\x00")
            self.assertEqual(s.recv(2), b"\x05\x00")
            s.sendall(b"\x05\x01\x00\x03" + bytes([len(host)]) + host.encode() + struct.pack("!H", 443))
            self.assertTrue(entered.wait(5), "测试节点没有收到请求")
            t, out = self._in_thread(rec.stop)
            self.assertTrue(rec._closing.wait(5))
            t.join(0.5)
            self.assertTrue(t.is_alive(), f"测试节点还没记下收到的请求，stop() 就返回了：{out}")
            self.assertEqual(rec.seen, [])
            release.set()
            t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(out, [True])
        self.assertEqual(rec.seen, [("tcp", "domain", host)])

    def test_recorder_stop_reports_a_connection_that_does_not_finish(self):
        """处理连接的线程在限定时间里没有结束（一直拦着），stop() 返回 False；出站核对见到 False 就报错、不记结果。"""
        import socket
        import struct
        crr = self.crr
        entered, release = self._gate("_socks_addr", when=lambda read, atyp=None: atyp is not None)
        rec = crr.Socks5Recorder()
        self.addCleanup(rec.stop)
        rec.start()
        with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
            s.sendall(b"\x05\x01\x00")
            s.recv(2)
            s.sendall(b"\x05\x01\x00\x01" + bytes([192, 0, 2, 1]) + struct.pack("!H", 443))
            self.assertTrue(entered.wait(5), "测试节点没有收到请求")
            self.assertFalse(rec.stop(timeout=1.0))
            self.assertFalse(rec.is_alive(), "接连接的线程该停了（没停下的是处理连接的那个）")
            release.set()
            self.assertTrue(rec.stop())
        self.assertEqual(rec.seen, [("tcp", "ip", "192.0.2.1")])

    def test_recorder_stop_keeps_udp_packets_already_received(self):
        """UDP 关联还开着时停下：UDP 口里已经到了、还没读的包，要先读完再结束（R17-F01 之后自查的同一类问题）。
        第一个包处理时拦住，这时第二个包到了、停止标记也设上了，放行以后第二个包也要记下。"""
        import socket
        import struct
        crr = self.crr
        entered, release = self._gate("_socks_addr", when=lambda read, atyp=None: atyp is None)   # 只拦 UDP 包里的地址
        rec = crr.Socks5Recorder()
        self.addCleanup(rec.stop)
        rec.start()

        def packet(host):
            return b"\x00\x00\x00\x03" + bytes([len(host)]) + host.encode() + struct.pack("!H", 443) + b"x"
        with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as c:
            c.sendall(b"\x05\x01\x00")
            c.recv(2)
            c.sendall(b"\x05\x03\x00\x01" + bytes(6))
            rep = c.recv(10)
            relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.sendto(packet("first.example"), relay)
                self.assertTrue(entered.wait(5), "测试节点没有收到第一个 UDP 包")
                u.sendto(packet("second.example"), relay)
                self._wait_udp_queued(relay[1])
            t, out = self._in_thread(rec.stop)
            self.assertTrue(rec._closing.wait(5))
            release.set()
            t.join(10)
            self.assertFalse(t.is_alive())
        self.assertEqual(out, [True])
        self.assertEqual(rec.seen, [("udp", "domain", "first.example"), ("udp", "domain", "second.example")])
        self.assertEqual(rec.invalid, [])

    def test_recorder_tells_a_timeout_from_a_cut_off(self):
        """收到一部分以后一直没有下一段（超时）和只收到一部分就断开（不完整）分开记（GPT 审核 r17 的建议：IDLE_TIMEOUT 是每一次
        接收的等待上限，不是总时长；超时说明不了对方违反 RFC）。两种都进 invalid。这里把 IDLE_TIMEOUT 调成 0.5 秒。"""
        import socket
        crr = self.crr
        rec = crr.Socks5Recorder()
        rec.IDLE_TIMEOUT = 0.5
        self.addCleanup(rec.stop)
        rec.start()
        with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
            s.sendall(b"\x05")                         # 握手只发一个字节，然后不动
            s.settimeout(5)
            self.assertEqual(s.recv(10), b"", "测试节点该在超时以后断开")
        with socket.create_connection(("127.0.0.1", rec.port), timeout=5) as s:
            s.sendall(b"\x05")
            s.shutdown(socket.SHUT_WR)                 # 握手只发一个字节就断开
            s.settimeout(5)
            self.assertEqual(s.recv(10), b"")
        self.assertTrue(rec.stop())
        reasons = [why for why, _ in rec.invalid]
        self.assertEqual(len(reasons), 2, rec.invalid)
        self.assertIn("握手超时", reasons[0])
        self.assertIn("握手不完整", reasons[1])
        self.assertEqual(rec.empty, 0)

    def _wait_udp_queued(self, port):
        """等到本机 UDP 口 port 的接收队列里有数据（Linux 的 /proc/net/udp；读不到就跳过这一项）。等的是看得见的条件，
        不是估计时间；5 秒只防卡死（GPT 审核 r18 的 R18-S01：以前这里是 sleep(0.2)）。"""
        import time
        deadline = time.monotonic() + 5
        while True:
            try:
                with open("/proc/net/udp", encoding="ascii") as f:
                    rows = [r.split() for r in f.read().splitlines()[1:]]
            except OSError:
                self.skipTest("没有 /proc/net/udp，确认不了包已经进了 UDP 口")
            queued = [int(r[4].split(":")[1], 16) for r in rows if int(r[1].rsplit(":", 1)[1], 16) == port]
            if queued and queued[0] > 0:
                return
            self.assertLess(time.monotonic(), deadline, "包一直没有进 UDP 口")
            time.sleep(0.01)

    def test_recorder_stop_ignores_udp_packets_after_the_control_connection_closed(self):
        """控制连接已经断了（服务端读得到 EOF）以后才到的 UDP 包：关联早已结束，停下时不能记进 seen（GPT 审核 r18 的 R18-F02，
        照报告的固定顺序复现）。和上一项成对：控制连接还开着时，已经到了的包要读完。"""
        import select
        import socket
        import struct
        crr = self.crr
        entered, release = self._gate("_socks_addr", when=lambda read, atyp=None: atyp is None)
        rec = crr.Socks5Recorder()
        self.addCleanup(rec.stop)
        server_side = []
        real_associate = rec._associate
        rec._associate = lambda c, *a: (server_side.append(c), real_associate(c, *a))[1]
        rec.start()

        def packet(host):
            return b"\x00\x00\x00\x03" + bytes([len(host)]) + host.encode() + struct.pack("!H", 443) + b"x"
        c = socket.create_connection(("127.0.0.1", rec.port), timeout=5)
        self.addCleanup(c.close)
        c.sendall(b"\x05\x01\x00")
        c.recv(2)
        c.sendall(b"\x05\x03\x00\x01" + bytes(6))
        rep = c.recv(10)
        relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(packet("before.example"), relay)
            self.assertTrue(entered.wait(5), "测试节点没有收到第一个 UDP 包")
            c.close()                                  # 关掉控制连接，等到服务端确实读得到 EOF
            self.assertTrue(select.select(server_side, [], [], 5)[0], "服务端没有看到控制连接断开")
            self.assertEqual(server_side[0].recv(1, socket.MSG_PEEK), b"")
            u.sendto(packet("after-close.example"), relay)   # 这以后才发
            self._wait_udp_queued(relay[1])
        t, out = self._in_thread(rec.stop)
        self.assertTrue(rec._closing.wait(5))
        release.set()
        t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(out, [True])
        self.assertEqual(rec.seen, [("udp", "domain", "before.example")])
        self.assertEqual(rec.invalid, [])

    def test_recorder_stop_ignores_udp_packets_after_the_control_connection_closes_mid_drain(self):
        """停下时清 UDP 口的队列，清到一半控制连接断了：看到断开以后才到的包不能记进 seen（GPT 审核 r19 送审稿的 R19-F01，
        照报告的固定顺序）。第一个包处理时拦住；排进第二个包，停下、放行；第二个包在清队列时取出、又拦住；这时关掉控制连接、
        等服务端读得到 EOF，再发第三个包、等它进了 UDP 口，然后放行。断开以前取出的第二个包照常记下。"""
        import select
        import socket
        import struct
        import threading
        crr = self.crr
        real = crr._socks_addr
        gates = [(threading.Event(), threading.Event()) for _ in range(2)]
        taken = []

        def gated(read, atyp=None):
            if atyp is None and len(taken) < len(gates):  # 只拦 UDP 包里的地址，前两个
                entered, release = gates[len(taken)]
                taken.append(1)
                entered.set()
                release.wait(10)
            return real(read, atyp)
        crr._socks_addr = gated
        self.addCleanup(setattr, crr, "_socks_addr", real)
        for _, release in gates:
            self.addCleanup(release.set)
        rec = crr.Socks5Recorder()
        self.addCleanup(rec.stop)
        server_side = []
        real_associate = rec._associate
        rec._associate = lambda c, *a: (server_side.append(c), real_associate(c, *a))[1]
        rec.start()

        def packet(host):
            return b"\x00\x00\x00\x03" + bytes([len(host)]) + host.encode() + struct.pack("!H", 443) + b"x"
        c = socket.create_connection(("127.0.0.1", rec.port), timeout=5)
        self.addCleanup(c.close)
        c.sendall(b"\x05\x01\x00")
        c.recv(2)
        c.sendall(b"\x05\x03\x00\x01" + bytes(6))
        rep = c.recv(10)
        relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(packet("first.example"), relay)
            self.assertTrue(gates[0][0].wait(5), "测试节点没有收到第一个 UDP 包")
            u.sendto(packet("drain.example"), relay)
            self._wait_udp_queued(relay[1])
            t, out = self._in_thread(rec.stop)
            self.assertTrue(rec._closing.wait(5))
            gates[0][1].set()
            self.assertTrue(gates[1][0].wait(5), "清队列时没有取出第二个包")
            c.close()                                  # 清到一半：关掉控制连接，等到服务端确实读得到 EOF
            self.assertTrue(select.select(server_side, [], [], 5)[0], "服务端没有看到控制连接断开")
            self.assertEqual(server_side[0].recv(1, socket.MSG_PEEK), b"")
            u.sendto(packet("after-close.example"), relay)
            self._wait_udp_queued(relay[1])
            gates[1][1].set()
            t.join(10)
        self.assertFalse(t.is_alive())
        self.assertEqual(out, [True])
        self.assertEqual(rec.seen, [("udp", "domain", "first.example"), ("udp", "domain", "drain.example")])
        self.assertEqual(rec.invalid, [])

    def test_dns_attribution_uses_the_real_stubs_after_they_stop(self):
        """用真的 DNS 替身、真的 UDP 核对 _attribute_dns（_singbox_run 认查询去向用的就是它；GPT 审核 r19 送审稿的 R19-S01：
        原来那项测试在测试里自己写了一遍按名字和类型的匹配）。late.example 的 A 查询到了只收不答的国内替身，但拦在记下以前
        （像内核停下时还没处理完的那一条）；同名的 HTTPS 查询到了境外替身；fake.example 拿到 fake-ip，没有替身收到。
        替身没停下时不许认；停下以后，A 只算国内、HTTPS 只算境外——只看名字不看类型会把两边混在一起。"""
        import ipaddress
        import socket
        import struct
        crr = self.crr
        entered, release = self._gate("_parse_question", when=lambda data: data[12:17] == b"\x04late" and data[-4:-2] == b"\x00\x01")
        stubs = {"dns-cn": crr.DnsStub("dns-cn", {}, silent=True), "dns-foreign": crr.DnsStub("dns-foreign", {}),
                 "dns-local": crr.DnsStub("dns-local", {})}
        for st in stubs.values():
            self.addCleanup(st.stop)
            st.start()

        def query(name, qtype):
            labels = b"".join(bytes([len(x)]) + x.encode() for x in name.split("."))
            return b"\x12\x34\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00" + labels + b"\x00" + struct.pack("!HH", qtype, 1)
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.settimeout(5)
            u.sendto(query("late.example", 65), ("127.0.0.1", stubs["dns-foreign"].port))
            u.recvfrom(4096)                           # 境外替身回答了：这一条已经记下
            u.sendto(query("late.example", 1), ("127.0.0.1", stubs["dns-cn"].port))
            self.assertTrue(entered.wait(5), "国内替身没有收到查询")
        cases = [{"host": "late.example", "type": "A"}, {"host": "fake.example", "type": "A"},
                 {"host": "late.example", "type": "HTTPS"}]
        answers, fake = [None, ["198.18.0.2"], []], ipaddress.ip_network("198.18.0.0/15")
        with self.assertRaises(RuntimeError):
            crr._attribute_dns(cases, answers, stubs, fake)
        t, out = self._in_thread(lambda: crr.close_stubs(stubs.values()))
        release.set()
        t.join(10)
        self.assertEqual(out, [None])
        self.assertEqual(crr._attribute_dns(cases, answers, stubs, fake),
                         {("late.example", "A"): "dns-cn", ("fake.example", "A"): "dns-fakeip", ("late.example", "HTTPS"): "dns-foreign"})

    # 2026-10-15 在 Python 3.11.17、3.12.3、3.13.16 上取的 threading.Thread 的成员名（类上的和实例上的，不含 __x__），取并集
    THREAD_MEMBERS = ("_after_fork _args _bootstrap _bootstrap_inner _daemonic _delete _handle _ident _initialized "
                      "_invoke_excepthook _is_stopped _kwargs _name _native_id _reset_internal_locks _set_ident _set_native_id "
                      "_set_tstate_lock _started _stderr _stop _target _tstate_lock _wait_for_tstate_lock daemon getName ident "
                      "isDaemon is_alive join name native_id run setDaemon setName start").split()

    def test_threads_do_not_shadow_thread_internals(self):
        """继承 threading.Thread 的 DnsStub、Socks5Recorder，自己赋值的属性和定义的方法不能和 Thread 的成员同名（run 除外，
        那是本来就要覆盖的）。GPT 审核 r18 的 R18-F01：DnsStub 的停止标记叫 _stop，盖住了 Python 3.12 及以前 Thread 自己的
        _stop 方法，正常停下就报 TypeError——在 3.13 上看不出来，所以名单取几个版本的并集，再加上这次运行的解释器的。读源码核对。"""
        import ast
        import inspect
        import threading
        crr = self.crr
        members = set(self.THREAD_MEMBERS) | {n for n in set(dir(threading.Thread)) | set(vars(threading.Thread()))
                                              if not (n.startswith("__") and n.endswith("__"))}
        clash = []
        for cls in (crr.DnsStub, crr.Socks5Recorder):
            tree = ast.parse(inspect.getsource(cls))
            own = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute) and isinstance(n.ctx, ast.Store)
                   and isinstance(n.value, ast.Name) and n.value.id == "self"}
            own |= {k for k in vars(cls) if not (k.startswith("__") and k.endswith("__"))} - {"run"}
            clash += [f"{cls.__name__}.{n}" for n in sorted(own & members)]
        self.assertEqual(clash, [], "和 threading.Thread 的成员同名")

    def test_dns_attribution_uses_name_and_type_after_stubs_stop(self):
        """sing-box 查询用例的去向：替身都停下以后，按名字和类型认（GPT 审核 r18 的 R18-F03）。照报告的反例：上一条 late.example
        客户端等到超时，记录在这之后才进只收不答的国内替身；下一条 fake.example 拿到 fake-ip，没有替身收到。
        以前在运行中按条数增量认，得到的是“没有应答”和“dns-fakeip+dns-cn”。"""
        import ipaddress
        crr = self.crr
        fake = ipaddress.ip_network("198.18.0.0/15")
        seen = {"dns-cn": [("late.example", 1)], "dns-foreign": [], "dns-local": []}

        def where(host, qtype, ips, hold=False):
            return crr._dns_where(ips, [k for k, v in seen.items() if (host, qtype) in v], fake, hold)
        self.assertEqual(where("late.example", 1, None), "dns-cn")
        self.assertEqual(where("fake.example", 1, ["198.18.0.2"]), "dns-fakeip")
        self.assertEqual(where("late.example", 65, []), "没有服务器收到查询")       # 同一个名字、别的类型，不算
        self.assertEqual(where("late.example", 1, ["198.18.0.3"]), "dns-fakeip+dns-cn")
        self.assertEqual(where("late.example", 1, ["198.18.0.3"], hold=True), "dns-cn")
        self.assertEqual(where("nobody.example", 1, None), "没有应答")

    def test_singbox_probe_runs_queries_and_connections_separately(self):
        """连接和查询都有时分两遍，各起一次内核（R18-F03：连接也会引起查询，同一个名字的记录会混在一起）；一遍里两样都有就拒绝。
        读源码：_singbox_run 里不再按替身记录的条数增量认（没有 len(….seen)）。不需要官方内核。"""
        import ast
        import inspect
        crr = self.crr
        calls, real = [], crr._singbox_run

        def fake(binary, srs_dir, config_text, targets, dns_cases, dns_map, silent=(), hold=0.0):
            calls.append((list(targets), list(dns_cases)))
            return {t: ("rule", "out") for t in targets}, {(c["host"], c["type"]): "dns-cn" for c in dns_cases}
        crr._singbox_run = fake
        self.addCleanup(setattr, crr, "_singbox_run", real)
        q = [{"host": "a.example", "type": "A"}]
        routes, dns = crr.singbox_probe("sing-box", "srs", "{}", ["a.example"], q, {})
        self.assertEqual(calls, [([], q), (["a.example"], [])])
        self.assertEqual((routes, dns), ({"a.example": ("rule", "out")}, {("a.example", "A"): "dns-cn"}))
        with self.assertRaises(ValueError):
            real("sing-box", "srs", "{}", ["a.example"], q, {})
        counts = [n for n in ast.walk(ast.parse(inspect.getsource(real)))
                  if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "len" and n.args
                  and isinstance(n.args[0], ast.Attribute) and n.args[0].attr == "seen"]
        self.assertEqual(counts, [], "查询用例又按替身记录的条数增量认了")

    def test_every_dns_stub_is_closed_through_close_stubs(self):
        """出站核对里每个开了 DNS 替身的函数，都经 close_stubs 关掉替身（只有它会在收到读不懂的查询时报错）；
        直接调替身的 close() / stop() 只许出现在 close_stubs 里面。读源码核对，不需要官方内核。
        2026-10-15（R17-F01）起还要：内核停下（terminate）以后、读 seen / invalid / empty 汇总以前，先在 finally 以外调一次
        close_stubs（开了测试节点的，还要先调它的 stop()）；finally 里那一次只管出错时收尾。"""
        import ast
        with open(self.crr.__file__, encoding="utf-8") as f:
            tree = ast.parse(f.read())

        def calls(fn):
            for node in ast.walk(fn):
                if isinstance(node, ast.Call):
                    f = node.func
                    yield f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None

        def call_lines(fn, name, outside_finally=False):
            skip = set()
            if outside_finally:
                for t in ast.walk(fn):
                    if isinstance(t, ast.Try):
                        for stmt in t.finalbody:
                            skip.update(id(n) for n in ast.walk(stmt))
            return [n.lineno for n in ast.walk(fn) if isinstance(n, ast.Call) and id(n) not in skip
                    and (n.func.id if isinstance(n.func, ast.Name) else n.func.attr if isinstance(n.func, ast.Attribute) else None) == name]

        funcs = [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]
        openers = [f.name for f in funcs if "DnsStub" in set(calls(f))]
        self.assertGreaterEqual(len(openers), 6, openers)
        for f in funcs:
            if f.name not in openers:
                continue
            self.assertIn("close_stubs", set(calls(f)), f.name)
            stopped_core = max(call_lines(f, "terminate"), default=None)
            self.assertIsNotNone(stopped_core, f.name)
            reads = [n.lineno for n in ast.walk(f) if isinstance(n, ast.Attribute) and n.attr in ("seen", "invalid", "empty")
                     and n.lineno > stopped_core]
            reads += [ln for ln in call_lines(f, "_attribute_dns") if ln > stopped_core]   # 它也读替身的记录（R19-S01）
            first_read = min(reads, default=10 ** 9)
            early = [ln for ln in call_lines(f, "close_stubs", outside_finally=True) if stopped_core < ln < first_read]
            self.assertTrue(early, f"{f.name}：内核停下以后、汇总以前没有调 close_stubs")
            if "Socks5Recorder" in set(calls(f)):
                stops = [ln for ln in call_lines(f, "stop", outside_finally=True) if stopped_core < ln < first_read]
                self.assertTrue(stops, f"{f.name}：内核停下以后、汇总以前没有停下测试节点")
        closes_by_hand = [f.name for f in funcs if f.name in openers and any(
            isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr in ("close", "stop")
            and isinstance(n.func.value, ast.Name) and n.func.value.id in ("stub", "st", "s")
            for n in ast.walk(f))]
        self.assertEqual(closes_by_hand, [])

    def test_code_closes_the_files_it_opens(self):
        """读写文件都要关（2026-10-14 自查：r16 只改了 _refuse_if_blocked 那一处 ResourceWarning，同一类写法——open(...).read()、
        json.load(open(...)) 这些——在出站核对的报错分支、tools/verify_with_upstream_source.py、tools/check_mutations.py 里还有 14 处，
        测试走不到那些地方，测试日志里看不出来）。读源码核对 tools/、generator/、tests/ 和 build.py。"""
        import ast
        import glob
        files = sorted(glob.glob(os.path.join(ROOT, "tools", "*.py")) + glob.glob(os.path.join(ROOT, "generator", "*.py"))
                       + glob.glob(os.path.join(ROOT, "tests", "*.py")) + [os.path.join(ROOT, "build.py")])
        self.assertGreater(len(files), 40)

        def is_open(n):
            return isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id == "open"

        bad = []
        for path in files:
            with open(path, encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call):
                    continue
                if isinstance(node.func, ast.Attribute) and is_open(node.func.value):        # open(...).read() 这一类
                    bad.append(f"{os.path.relpath(path, ROOT)}:{node.lineno}")
                if any(is_open(a) for a in list(node.args) + [k.value for k in node.keywords]):   # json.load(open(...)) 这一类
                    bad.append(f"{os.path.relpath(path, ROOT)}:{node.lineno}")
        self.assertEqual(bad, [])

    def test_blocked_environment_is_an_error_not_a_result(self):
        """内核日志里出现 operation not permitted（运行环境不许开连接）时报错，不记成“没有解析”。读完日志要把文件关上
        （r15 漏了，测试日志里因此有一条 ResourceWarning；2026-10-13 起这里把它当作失败）。"""
        import gc
        import tempfile
        import warnings
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as f:
            f.write("ERROR dial udp: route ip+net: netlinkrib: operation not permitted\n")
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False, encoding="utf-8") as g:
            g.write("INFO sing-box started\n")
        try:
            with warnings.catch_warnings(record=True) as caught:
                warnings.simplefilter("always")
                with self.assertRaises(RuntimeError):
                    self.crr._refuse_if_blocked(f.name, "测试")
                self.crr._refuse_if_blocked(g.name, "测试")          # 正常的日志不报错
                gc.collect()
            self.assertEqual([str(w.message) for w in caught if issubclass(w.category, ResourceWarning)], [])
        finally:
            os.unlink(f.name)
            os.unlink(g.name)


class OutboundResolve(unittest.TestCase):
    """出站时的解析（2026-10-07，GPT 审核 r13 的 R13-F01；用例在 cases.yaml 的 outbound_resolve，怎么跑的见
    tools/check_real_routes.py 的 mihomo_outbound_probe、singbox_outbound_probe）。走代理的组换成真的出口（连本机空端口），
    看出口自己会不会为连接再解析目标、交给谁。mihomo 转发 UDP、经 WireGuard 时都会在本机解析；r13 时 qwen.ai 这类域名
    因此被交给了国内 DNS，r14 在 nameserver-policy 里加了产品域名那一层。这里核对快照里官方内核的记录和人工期望一致、
    自检确实看得出那一层；记录对应的是不是现在的配置，由上面 dial_sha256 那两项测试管（这项核对用的就是拨号核对那份配置）。"""

    @classmethod
    def setUpClass(cls):
        cls.cases = rd.outbound_cases()
        cls.switched = rd.outbound_switched_cases()
        cls.official = snapshot()["official"]

    def test_cases_cover_the_point_of_the_check(self):
        hosts = {c["host"]: c for c in self.cases}
        self.assertTrue(any(c.get("product") for c in self.cases), "要有“国内域名集合收了、规则交给代理组”的主机")
        self.assertIn("qwen.ai", hosts)
        for c in self.cases:
            self.assertTrue(c.get("why"), c["host"])
        # 要有对照：国内直连的、默认直连组的（Apple）、产品域名那一层里交给国内 DNS 的（更具体的直连规则）
        for h in ("www.qq.com", "www.apple.com", "tlu.dl.delivery.mp.microsoft.com"):
            self.assertEqual(hosts[h]["expect"]["mihomo-wireguard-tcp"], "domestic", h)

    def test_recorded_official_runs_match_the_cases(self):
        """快照里官方内核的记录和人工期望一致：问了哪类 DNS（outbound、outbound_switched），以及 SOCKS 那几种场景下节点
        收到的目标（outbound_received、outbound_switched_received，2026-10-13 起，GPT 审核 r14 的建议 S01）。"""
        for fam, scen_prefix in (("mihomo", "mihomo-"), ("singbox", "singbox-"), ("singbox112", "singbox-")):
            scens = [s for s in rd.OUTBOUND_SCENARIOS if s.startswith(scen_prefix)]
            recv_scens = [s for s in rd.RECEIVED_SCENARIOS if s.startswith(scen_prefix)]
            for key, recv_key, cases in (("outbound", "outbound_received", self.cases),
                                         ("outbound_switched", "outbound_switched_received", self.switched)):
                rec, recv = self.official[fam].get(key), self.official[fam].get(recv_key)
                self.assertTrue(rec and recv, f"快照里没有 {fam} 的 {key} / {recv_key} 记录" + HINT)
                self.assertEqual(sorted(rec), scens, fam + HINT)
                self.assertEqual(sorted(recv), sorted(recv_scens), fam + HINT)
                wrong = [(fam, key, s, c["host"], c["expect"][s], rec[s].get(c["host"])) for s in scens for c in cases
                         if rec[s].get(c["host"]) != c["expect"][s]]
                ver = {"singbox": "1.14", "singbox112": "1.12"}.get(fam, "")
                wrong += [(fam, recv_key, s, c["host"], rd.received_want(c, s, ver), recv[s].get(c["host"])) for s in recv_scens for c in cases
                          if recv[s].get(c["host"]) != rd.received_want(c, s, ver)]
                self.assertEqual(wrong, [], "（记录, 哪一项, 场景, 主机, 期望, 官方内核记录）" + HINT)

    def test_socks_node_gets_the_name_over_tcp(self):
        """走代理的名字经 SOCKS 走 TCP 时，节点收到的就是域名（两个内核）——以前只能说“DNS 替身没有收到查询”，
        连接被提前拒绝也会是这个结果（2026-10-13，GPT 审核 r14 的建议 S01）。mihomo 走 UDP 时节点收到的是本机用境外 DNS
        解析出来的地址。"""
        proxied = [c["host"] for c in self.cases if c["expect"]["mihomo-socks5-tcp"] == "none"]
        self.assertGreaterEqual(len(proxied), 3)
        for fam, scen in (("mihomo", "mihomo-socks5-tcp"), ("singbox", "singbox-socks-tcp"), ("singbox112", "singbox-socks-tcp")):
            got = self.official[fam]["outbound_received"][scen]
            self.assertEqual({h: got[h] for h in proxied}, {h: "domain" for h in proxied}, fam)
        got = self.official["mihomo"]["outbound_received"]["mihomo-socks5-udp"]
        self.assertEqual({h: got[h] for h in proxied}, {h: "ip" for h in proxied})
        for h in proxied:
            self.assertEqual(self.official["mihomo"]["outbound"]["mihomo-socks5-udp"][h], "foreign", h)

    def test_mihomo_never_hands_a_proxied_name_to_the_domestic_dns(self):
        """r14 的目标：名字归走代理组的主机，三种出口下都没有被交给国内 DNS（time.windows.com 在 mihomo 上也没有）。"""
        rec = self.official["mihomo"]["outbound"]
        proxied = [c["host"] for c in self.cases if c["expect"]["mihomo-socks5-tcp"] in ("none", "foreign")]
        self.assertGreaterEqual(len(proxied), 4)
        for s, got in rec.items():
            for h in proxied:
                self.assertNotEqual(got[h], "domestic", f"{s} {h}")

    def test_self_check_sees_the_product_layer(self):
        """去掉 nameserver-policy 里产品域名那一层（r13 的样子）再跑 WireGuard、SOCKS5 走 UDP（UDP 那一遍 2026-10-13 起）：
        只有 product 一类变回国内 DNS。"""
        rec = self.official["mihomo"]
        for key, scen in (("outbound_without_product_layer", "mihomo-wireguard-tcp"), ("outbound_without_product_layer_udp", "mihomo-socks5-udp")):
            without, now = rec[key], rec["outbound"][scen]
            moved = sorted(h for h in now if without[h] != now[h])
            self.assertEqual(moved, sorted(c["host"] for c in self.cases if c.get("product")), scen)
            self.assertTrue(all(without[h] == "domestic" for h in moved), scen)

    def test_switched_groups_follow_the_documented_split(self):
        """待决事项第 21 项的依据（2026-10-13 起是官方内核的实测，不再是推断）：默认直连的组切到代理以后，mihomo 上在国内域名集合里的
        名字（limit 标出的）经 UDP、WireGuard 仍交给国内 DNS；其余的按默认的 nameserver 交给境外。sing-box 都不交给国内。"""
        limited = {c["host"] for c in self.switched if c.get("limit")}
        self.assertEqual(limited, {"www.apple.com.cn", "api.bilibili.com"})
        for scen in ("mihomo-socks5-udp", "mihomo-wireguard-tcp"):
            got = self.official["mihomo"]["outbound_switched"][scen]
            self.assertEqual({h: got[h] for h in limited}, {h: "domestic" for h in limited}, scen)
            self.assertEqual(got["www.apple.com"], "foreign", scen)
        for fam in ("singbox", "singbox112"):
            for scen, got in self.official[fam]["outbound_switched"].items():
                self.assertFalse([h for h in limited if got[h] == "dns-cn"], (fam, scen))


if __name__ == "__main__":
    unittest.main()
