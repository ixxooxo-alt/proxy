"""Stash 的两份产物（2026-10-13，r16）：stash.yaml（标准版）、stash-strict.yaml（严格版）。

Stash 没有能在电脑上运行的内核。这里查的是生成出来的文本有没有按设计写、写法是不是都在下载的官方文档里，
和 mihomo 那份应该一样的地方是不是真的一样；按规则走到哪里由 test_routing.py / test_real_data.py 的模拟器查，
严格版“不在本机解析”由 test_strict.py 的行为测试查（它们都把 Stash 算进去了）。真机上的事在 docs/09。
设计和依据见 generator/emit_stash.py 的说明。
"""
import copy
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import unittest

import yaml

from helpers import ROOT, STASH_CLIENTS, is_simple, is_strict, load_yaml, model_and_plan, outputs, parsed, text

from generator import emit_stash, home, verify
from generator.model import SourceError, load

NODE_NAMES = load_yaml("node_names.yaml")


def conf(client):
    return copy.deepcopy(parsed(client))


class StashStructure(unittest.TestCase):
    def test_generated_outputs_pass_the_structure_check(self):
        for client in STASH_CLIENTS:
            self.assertEqual(verify.check_stash(text(client), strict=is_strict(client), simple=is_simple(client)), [], client)

    def test_standard_rules_are_the_mihomo_rules(self):
        """标准版的规则和 mihomo 的逐条相同（同一份产品规则、同样的 GEOSITE 和 GEOIP 写法；顺序也一样）。
        Stash 的规则按书写顺序匹配（文档“规则类型”），和 mihomo 一样，所以不需要像 Loon / Quantumult X 那样另排。
        只差 mihomo 的 UDP 兜底：最后的 MATCH,REJECT（第 28 轮审核），和 2026-12-08 起交给代理组的规则后面紧跟的
        AND,((NETWORK,UDP),(同样的条件)),REJECT。Stash 的 UDP 碰到不能转发的节点怎么办，文档没写，没加（docs/06，待决第 28 项）；
        再差按程序分流的几条（2026-12-22）：两边认的写法不同，各写各的（tests/test_claude_first.py）。拦 53 端口的那一条两边都有，位置也一样。"""
        mihomo = conf("mihomo-core")["rules"]
        guards = [r for r in mihomo if r.startswith("AND,((NETWORK,UDP),")]
        self.assertGreater(len(guards), 800)
        self.assertFalse([r for r in conf("stash")["rules"] if r.startswith(("AND,", "OR,", "NOT,"))])
        stash, mihomo = ([r for r in x if not r.startswith("PROCESS-") and r not in guards] for x in (conf("stash")["rules"], mihomo))
        self.assertEqual(stash.count("DST-PORT,53,REJECT"), 1)
        self.assertEqual(stash + ["MATCH,REJECT"], mihomo)

    def test_groups_are_the_mihomo_groups(self):
        """组名、类型、成员、筛选正则、图标和 mihomo 的相同；只差写法：Stash 用 include-all（文档的例子），完整版没有用 hidden
        （现行文档有这一项，2026-12-22 核对；家宽版用了）、empty-fallback、组上的检测地址（Stash 按节点测，地址写在订阅和占位节点上）。
        筛选正则 r17 起只在开头多一段，排除 Stash 的内置策略名（见 StashBuiltinPolicies）；PayPal 的固定入口只收美国的家宽、蜂窝、
        星链（使用者 2026-12-22），占位节点的名字里没有这几个词，另外加回来。"""
        st = {g["name"]: g for g in conf("stash")["proxy-groups"]}
        mh = {g["name"]: g for g in conf("mihomo-core")["proxy-groups"]}
        self.assertEqual(list(st), list(mh))
        for name, g in st.items():
            h = mh[name]
            self.assertEqual(g["type"], h["type"], name)
            self.assertEqual(g.get("proxies"), h.get("proxies"), name)
            want = emit_stash.exclude_builtins(h["filter"]) if "filter" in h else None
            if name == "PayPal·美国固定":
                want = emit_stash.exclude_builtins(home.keep_placeholder(home.with_condition(h["filter"], home.NO_PLACEHOLDER), "美国·无可用节点"))
            self.assertEqual(g.get("filter"), want, name)
            self.assertEqual(g.get("icon"), h.get("icon"), name)
            self.assertEqual(bool(g.get("include-all")), "filter" in h, name)
            for key in ("hidden", "empty-fallback", "url", "include-all-providers", "use"):
                self.assertNotIn(key, g, f"{name}：{key} 这份配置不用")
            if g["type"] in ("url-test", "fallback", "load-balance"):
                self.assertEqual((g["interval"], g["lazy"]), (h["interval"], h["lazy"]), name)
            else:
                # 选择组不定时测延迟（使用者 2026-10-31 定的；不写时 Stash 默认每 600 秒测一次），mihomo 的选择组本来就不测
                self.assertEqual(g["interval"], model_and_plan()[0].hc["stash_select_interval_s"], name)
                self.assertEqual(g["interval"], -1, name)
                self.assertNotIn("interval", h, name)
            if g["type"] == "load-balance":
                self.assertEqual(g["strategy"], "consistent-hashing")

    def test_strict_differs_from_standard_only_where_intended(self):
        """严格版和标准版：DNS、占位节点、订阅、策略组完全相同；多一个 rule-providers；规则只多一条 RULE-SET（排在
        GEOSITE,geolocation-!cn 后面），GEOIP,CN 多了 no-resolve。"""
        a, b = conf("stash"), conf("stash-strict")
        for key in ("mode", "log-level", "dns", "proxies", "proxy-providers", "proxy-groups"):
            self.assertEqual(a[key], b[key], key)
        self.assertNotIn("rule-providers", a)
        self.assertEqual(list(b["rule-providers"]), ["国内域名-ChinaMax"])
        ra, rb = a["rules"], b["rules"]
        extra = [r for r in rb if r.startswith("RULE-SET,")]
        self.assertEqual(extra, ["RULE-SET,国内域名-ChinaMax,国内直连"])
        self.assertEqual(rb.index(extra[0]), rb.index("GEOSITE,geolocation-!cn,国外默认") + 1)
        self.assertEqual([r for r in rb if r not in extra],
                         [r + ",no-resolve" if r == "GEOIP,CN,国内直连" else r for r in ra])
        self.assertEqual(rb[-1], "MATCH,国外默认")

    def test_strict_resolves_nothing_for_rule_matching(self):
        """严格版每一条按 IP 判断的规则都带 no-resolve；标准版只有最后的 GEOIP,CN 不带（它就是靠解析认国内网站的）。"""
        ip_types = ("IP-CIDR", "IP-CIDR6", "GEOIP", "IP-ASN")
        for client, allowed in (("stash-strict", []), ("stash", ["GEOIP,CN,国内直连"])):
            resolving = [r for r in conf(client)["rules"] if r.split(",")[0] in ip_types and "no-resolve" not in r.split(",")[3:]]
            self.assertEqual(resolving, allowed, client)

    def test_rule_provider_is_the_documented_text_form(self):
        """国内域名清单：domain-text（文档“配置样例”的写法），地址是 source/strict.yaml 登记的上游文件，每天更新一次。"""
        m, _ = model_and_plan()
        rp = conf("stash-strict")["rule-providers"]["国内域名-ChinaMax"]
        self.assertEqual(rp, {"behavior": "domain-text", "url": m.strict["domestic_lists"]["stash"][0]["url"], "interval": 86400})
        self.assertTrue(rp["url"].endswith("/rule/Clash/ChinaMax/ChinaMax_Domain_For_Clash.txt"))


class StashDns(unittest.TestCase):
    def test_dns_block(self):
        """nameserver 是国内 DoH；查节点域名的 proxy-server-nameserver 是那一组普通 DNS（2026-12-06 起）；局域网后缀交给系统 DNS
        （一个后缀一条、值是单个 system）；局域网后缀和“要真实地址的名单”拿真实地址；follow-rule 写明不开；ipv6 写 false
        （2026-12-12 起，使用者选的待决第 27 项 ②：不给 App 返回 IPv6 地址）。DNS 段里没有境外 DNS。"""
        m, _ = model_and_plan()
        lan = m.project["lan"]["domain_suffix"]
        real_ip = [("+." + x["suffix"]) if "suffix" in x else x["domain"] for x in m.dns["real_ip"]]
        for client in STASH_CLIENTS:
            d = conf(client)["dns"]
            self.assertEqual(set(d), {"follow-rule", "ipv6", "nameserver", "proxy-server-nameserver", "nameserver-policy", "fake-ip-filter"}, client)
            self.assertIs(d["follow-rule"], False)
            self.assertIs(d["ipv6"], m.dns["ipv6_answers"])
            self.assertEqual(d["nameserver"], m.dns["domestic_doh"])
            self.assertEqual(d["proxy-server-nameserver"], m.dns["node_server_dns"])
            self.assertEqual(d["nameserver-policy"], {"+." + s: "system" for s in lan})
            self.assertEqual(d["fake-ip-filter"], list(dict.fromkeys(["+." + s for s in lan] + real_ip)))
            for foreign in m.dns["foreign_doh"]:
                self.assertNotIn(foreign, yaml.safe_dump(d, allow_unicode=True))

    def test_wildcard_keys_are_quoted_like_the_docs(self):
        """以 + 开头的域名写法在 DNS 段里加了单引号（文档的例子都加了）。"""
        dns_text = text("stash").split("\ndns:\n", 1)[1].split("\n\n", 1)[0]
        bare = [ln for ln in dns_text.splitlines() if re.match(r"^\s+\+", ln)]
        self.assertEqual(bare, [])
        self.assertIn("'+.lan': system", dns_text)

    def test_only_proxy_server_nameserver_needs_stash_3_6(self):
        """文档标了 iOS 3.6 / macOS 4.3 才有的写法里只用 proxy-server-nameserver（2026-12-06 使用者定的：查节点域名只用一组普通 DNS，
        目标版本跟着提到 3.6 / 4.3；以前一样都不用），值就是规则源的 node_server_dns；加密 DNS bootstrap（default-nameserver）、
        inline 规则集合、GEOIP,UNKNOWN 仍然不用，5.1 才有的 proxy-server-nameserver-policy（文档标 Beta）也不用。
        iOS 3.4.0 / macOS 4.2.0 才有的 nameserver-policy 写法（geosite: 键、一个键配多个服务器）目标版本支持，只是用不上，照旧不用。"""
        m, _ = model_and_plan()
        for client in STASH_CLIENTS:
            c = conf(client)
            t = text(client)
            self.assertEqual(c["dns"]["proxy-server-nameserver"], list(m.dns["node_server_dns"]), client)
            for key in ("default-nameserver", "proxy-server-nameserver-policy"):
                self.assertNotIn(key, c["dns"], client)
            self.assertFalse([k for k in c["dns"]["nameserver-policy"] if k.startswith("geosite:")], client)
            self.assertFalse([v for v in c["dns"]["nameserver-policy"].values() if not isinstance(v, str)], client)
            for rp in (c.get("rule-providers") or {}).values():
                self.assertNotEqual(rp.get("type"), "inline", client)
            self.assertNotIn("UNKNOWN", t, client)


class StashPlaceholders(unittest.TestCase):
    def test_one_placeholder_per_region_that_cannot_connect(self):
        m, _ = model_and_plan()
        proxies = conf("stash")["proxies"]
        want = [r["name"] + "·无可用节点" for r in m.regions] + [m.other_region["name"] + "·无可用节点"]
        self.assertEqual([p["name"] for p in proxies], want)
        for p in proxies:
            self.assertEqual((p["type"], p["server"], p["port"]), ("http", "127.0.0.1", 1), p["name"])
            self.assertEqual(p["benchmark-url"], m.hc["url_http"])

    def test_each_filter_group_picks_exactly_its_own_placeholder(self):
        """每个按节点筛选的组，筛选正则（Python 的正则）正好选中一个占位节点，是它自己地区的那个：
        这个地区一个节点都没有时，组里还有它，不会因为“没有代理”被 Stash 当作直连。"""
        m, _ = model_and_plan()
        ph = emit_stash.placeholders(m)
        paypal_region = m.special_entries["paypal_fixed"]["region"]
        for g in conf("stash")["proxy-groups"]:
            if "filter" not in g:
                continue
            hit = [n for n in ph.values() if re.search(g["filter"], n)]
            region = next((rid for rid, name in ph.items() if g["name"].startswith(name.replace("·无可用节点", ""))), None)
            if g["name"] == m.special_entries["paypal_fixed"]["name"]:
                region = paypal_region
            self.assertEqual(hit, [ph[region]], g["name"])

    def test_placeholders_are_in_the_hand_written_node_name_expectations(self):
        """占位节点的名字写进了 tests/node_names.yaml 的期望（只进自己地区的组）：
        这样 tools/check_icu.py 也用 ICU 跑一遍，test_regions.py 也拿各端的筛选核对（Stash 的正则引擎未知，见 docs/06）。"""
        m, _ = model_and_plan()
        for rid, name in emit_stash.placeholders(m).items():
            self.assertIn(name, NODE_NAMES["expect"][rid], rid)

    def test_pinned_paypal_node_keeps_its_placeholder(self):
        """local.yaml 指定了 PayPal 固定节点时，筛选是“名称完全相同”，另外允许美国的占位节点（不然那个节点被删掉以后组是空的）。"""
        m, plan = model_and_plan()
        m2 = copy.deepcopy(m)
        m2.special_entries["paypal_fixed"]["pinned_node_name"] = "🇺🇸 美国 PayPal, 专用 01"
        t = emit_stash.build(m2, plan)
        g = next(x for x in yaml.safe_load(t)["proxy-groups"] if x["name"] == m.special_entries["paypal_fixed"]["name"])
        rx = re.compile(g["filter"])
        self.assertTrue(rx.search("🇺🇸 美国 PayPal, 专用 01"))
        self.assertFalse(rx.search("🇺🇸 美国 PayPal, 专用 02"))
        self.assertTrue(rx.search("美国·无可用节点"))
        self.assertFalse(rx.search("香港·无可用节点"))
        self.assertEqual(verify.check_stash(t), [])


def all_node_names():
    """tests/node_names.yaml 里所有的节点名（各地区的期望、只进手动组的、已知的局限），去重保序。"""
    names = [n for lst in NODE_NAMES["expect"].values() for n in lst]
    names += [x["name"] for key in ("manual_only", "known_limits", "known_auto_limits") for x in NODE_NAMES[key]]
    return list(dict.fromkeys(names))


class StashBuiltinPolicies(unittest.TestCase):
    """GPT 审核 r16 的 R16-F01（2026-10-14）：文档“远程代理集”说远程代理集为空时以 DIRECT 替代；“其他地区”的筛选是
    “六个地区都不是的都收”，r16 会把 DIRECT 这个名字也收进组里。r17 起每条节点筛选的开头都排除内置策略的名字。
    这里只能查正则本身（Python 的正则）：App 替代之后组里实际有什么、会不会另外塞进 DIRECT，要在真机上看（docs/09）。"""

    NAMES = list(dict.fromkeys(x for n in emit_stash.BUILTIN_POLICIES for x in (n, n.lower(), n.title(), n.capitalize())))

    def test_no_filter_picks_a_builtin_policy(self):
        for client in STASH_CLIENTS:
            for g in conf(client)["proxy-groups"]:
                if "filter" in g:
                    rx = re.compile(g["filter"])
                    self.assertEqual([x for x in self.NAMES if rx.search(x)], [], f"{client}：{g['name']}")

    def test_without_the_prefix_other_regions_would_pick_direct(self):
        """前缀不是摆设：去掉它，“其他地区”那条会选中 DIRECT（r16 就是这样）；六个地区的本来就不会（名字里没有地区词）。"""
        m, _ = model_and_plan()
        rx = m.node_regexes()
        self.assertTrue(re.search(rx["other"], "DIRECT"))
        self.assertTrue(re.search(rx["other"], "reject-drop"))
        self.assertFalse(re.search(emit_stash.exclude_builtins(rx["other"]), "DIRECT"))
        for gid in [r["id"] for r in m.regions]:
            self.assertFalse(re.search(rx[gid], "DIRECT"), gid)

    def test_prefix_changes_nothing_for_node_names(self):
        """前缀只排除这几个名字本身：tests/node_names.yaml 里的每个节点名，加不加前缀，宽、严两套筛选的结果都一样；
        名字里只是含有 DIRECT 之类字样的节点照样按原来的规则选。"""
        m, _ = model_and_plan()
        names = all_node_names() + ["DIRECT 01", "🇭🇰 香港 Direct 02", "Reject 01", "REJECT-DROP-1", "directx", " DIRECT"]
        regexes = [("宽", k, v) for k, v in m.node_regexes().items()] + [("严", k, v) for k, v in m.node_regexes_strict().items()]
        for kind, gid, rx in regexes:
            plain, wrapped = re.compile(rx), re.compile(emit_stash.exclude_builtins(rx))
            for n in names:
                self.assertEqual(bool(wrapped.search(n)), bool(plain.search(n)), (kind, gid, n))

    def test_prefix_only_goes_after_the_documented_head(self):
        """前缀加在“(?i)^”后面；不是这样开头的正则直接报错，不去猜该加在哪里。"""
        self.assertEqual(emit_stash.exclude_builtins("(?i)^x"), "(?i)^(?!(?:DIRECT|REJECT|REJECT-DROP)$)x")
        with self.assertRaises(ValueError):
            emit_stash.exclude_builtins("^(?i)x")


class StashVerifyCatches(unittest.TestCase):
    """写盘前的结构检查（verify.check_stash）要能拦住这几种坏配置。"""

    def mutate(self, client, fn):
        c = conf(client)
        fn(c)
        return verify.check_stash(yaml.safe_dump(c, allow_unicode=True, sort_keys=False), strict=is_strict(client),
                                  simple=is_simple(client))

    def test_missing_placeholder(self):
        probs = self.mutate("stash", lambda c: c["proxies"].pop(0))
        self.assertTrue(any("占位节点" in p and "香港" in p for p in probs), probs)

    def test_placeholder_that_could_connect(self):
        def fn(c):
            c["proxies"][0]["server"] = "1.1.1.1"
        self.assertTrue(any("连不上" in p for p in self.mutate("stash", fn)))

    def test_filter_without_include_all(self):
        def fn(c):
            g = next(x for x in c["proxy-groups"] if "filter" in x)
            del g["include-all"]
        self.assertTrue(any("include-all" in p for p in self.mutate("stash", fn)))

    def test_foreign_default_with_include_all_again(self):
        """简易版的“国外默认”写明了七个地区：再开 include-all 的话，Stash 早期版本会丢掉它们（GPT 在 5.0.0 上实测，2026-12-06）。"""
        def fn(c):
            g = next(x for x in c["proxy-groups"] if x["name"] == "国外默认")
            del g["use"]
            g["include-all"] = True
        probs = self.mutate("stash-simple", fn)
        self.assertTrue(any("会丢掉写明的成员" in p for p in probs), probs)
        self.assertTrue(any("没有用 use 引用订阅" in p for p in probs), probs)

    def test_foreign_default_use_must_name_a_subscription(self):
        def fn(c):
            next(x for x in c["proxy-groups"] if x["name"] == "国外默认")["use"] = ["订阅9"]
        self.assertTrue(any("不存在的订阅 订阅9" in p for p in self.mutate("stash-simple", fn)))

    def test_foreign_default_uses_every_subscription(self):
        """10 处小修改第 9 处（2026-12-08，对比另一个 AI 的重写版时加的生成前检查）：简易版的“国外默认”用 use 引用订阅，
        有两个机场时两个都要引用，每个只写一次——漏掉一个，那个机场的节点就进不了“国外默认”。
        先看生成器现在的写法（两个订阅时 use 里正好是这两个、检查不报），再看检查能拦住漏掉的和重复的。"""
        m, plan = model_and_plan()
        subs = ["https://a.example.invalid/1", "https://b.example.invalid/2"]
        for strict in (False, True):
            t = emit_stash.build(m, plan, subs, strict=strict, simple=True)
            c = yaml.safe_load(t)
            fd = next(x for x in c["proxy-groups"] if x["name"] == "国外默认")
            self.assertEqual(fd["use"], list(c["proxy-providers"]), strict)
            self.assertEqual(len(fd["use"]), 2, strict)
            self.assertEqual(verify.check_stash(t, strict=strict, simple=True), [], strict)

            def check(use):
                g = dict(fd, use=use)
                c2 = dict(c, **{"proxy-groups": [g if x is fd else x for x in c["proxy-groups"]]})
                return verify.check_stash(yaml.safe_dump(c2, allow_unicode=True, sort_keys=False), strict=strict, simple=True)
            probs = check(fd["use"][:1])
            self.assertTrue(any("没有引用订阅" in p and fd["use"][1] in p for p in probs), probs)
            probs = check(fd["use"] + fd["use"][:1])
            self.assertTrue(any("use 里有重复的订阅" in p for p in probs), probs)

    def test_empty_group(self):
        def fn(c):
            c["proxy-groups"].append({"name": "空组", "type": "select"})
        self.assertTrue(any("没有成员" in p for p in self.mutate("stash", fn)))

    def test_select_group_that_benchmarks(self):
        """完整版的选择组没写 interval（Stash 会按默认每 600 秒测）或写成正数，都要拦住（2026-10-31）。"""
        def drop(c):
            g = next(x for x in c["proxy-groups"] if x["type"] == "select")
            del g["interval"]
        def positive(c):
            next(x for x in c["proxy-groups"] if x["type"] == "select")["interval"] = 600
        for client in ("stash", "stash-strict"):          # 简易版的组每小时测一次，规则不同（下面那一项）
            for fn in (drop, positive):
                self.assertTrue(any("应该写负数的 interval" in p for p in self.mutate(client, fn)), client)

    def test_auto_group_without_benchmark(self):
        """自动测速、故障转移、负载均衡组的 interval 关掉（负数）或不写，都要拦住：同一地区里自动换节点靠它们测速。"""
        for kind in ("url-test", "fallback", "load-balance"):
            def fn(c, kind=kind):
                next(x for x in c["proxy-groups"] if x["type"] == kind)["interval"] = -1
            self.assertTrue(any("应该是正数" in p for p in self.mutate("stash", fn)), kind)

    def test_simple_files_are_held_to_their_own_rule(self):
        """简易版的组每小时测一次（interval: 3600，正数）：完整版“选择组写负数”那条不管简易版，简易版的值由 check_simple 按规则源核对。"""
        for client in ("stash-simple", "stash-simple-strict"):
            t = outputs()[f"stash/{client}.yaml"]
            self.assertEqual(verify.check_stash(t, strict=client.endswith("strict"), simple=True), [], client)
            self.assertTrue(any("应该写负数的 interval" in p for p in verify.check_stash(t, simple=False)), client)

    def test_strict_geoip_that_resolves(self):
        def fn(c):
            c["rules"] = [r.replace("GEOIP,CN,国内直连,no-resolve", "GEOIP,CN,国内直连") for r in c["rules"]]
        self.assertTrue(any("no-resolve" in p for p in self.mutate("stash-strict", fn)))

    def test_strict_list_before_geolocation(self):
        def fn(c):
            r = c["rules"]
            i, j = r.index("GEOSITE,geolocation-!cn,国外默认"), r.index("RULE-SET,国内域名-ChinaMax,国内直连")
            r[i], r[j] = r[j], r[i]
        self.assertTrue(any("排在" in p for p in self.mutate("stash-strict", fn)))

    def test_unknown_rule_set_and_unused_provider(self):
        def fn(c):
            c["rules"] = [r.replace("RULE-SET,国内域名-ChinaMax,", "RULE-SET,别的清单,") for r in c["rules"]]
        probs = self.mutate("stash-strict", fn)
        self.assertTrue(any("规则集合不存在" in p for p in probs), probs)
        self.assertTrue(any("没有被任何规则引用" in p for p in probs), probs)

    def test_filter_that_picks_a_builtin_policy(self):
        """把“其他地区”的筛选换回 r16 的写法（没有排除内置策略的前缀）：结构检查要报出来。"""
        m, _ = model_and_plan()

        def fn(c):
            g = next(x for x in c["proxy-groups"] if x["name"] == m.other_region["name"])
            g["filter"] = m.node_regexes()["other"]
        probs = self.mutate("stash", fn)
        self.assertTrue(any("内置策略" in p and "DIRECT" in p for p in probs), probs)

    def test_build_refuses_a_filter_that_picks_a_builtin_policy(self):
        """生成时也核对：筛选不加前缀（会选中 DIRECT）时，生成器直接报错，不写出配置。"""
        from unittest import mock
        m, plan = model_and_plan()
        with mock.patch.object(emit_stash, "exclude_builtins", side_effect=lambda rx: rx):
            with self.assertRaisesRegex(ValueError, "内置策略"):
                emit_stash.build(m, plan)

    def test_build_refuses_a_broken_stash_config(self):
        """生成时就核对占位节点：筛选正则选不中自己地区的占位节点时，生成器直接报错，不写出配置。"""
        from unittest import mock
        m, plan = model_and_plan()
        ph = emit_stash.placeholders(m)
        swapped = dict(ph, hk=ph["jp"], jp=ph["hk"])             # 香港、日本的占位节点对调：各自的筛选都选不中“自己的”那个
        with mock.patch.object(emit_stash, "placeholders", return_value=swapped):
            with self.assertRaises(ValueError):
                emit_stash.build(m, plan)


class StashSourceSettings(unittest.TestCase):
    def test_select_interval_in_the_source_must_be_negative(self):
        """project.yaml 的 health_check.stash_select_interval_s（Stash 完整版选择组上的 interval）不是负整数时，规则源这一层就报错
        （GPT 审核 r21 送审稿的建议）。生成流程那项测试（test_structural_errors_rejected_before_writing）分不出是哪一层拦住的：
        写盘前检查也拒绝正数，两者失败时 build.py 都返回 2——2026-10-31 定稿前试跑变异 M210 时查出来的（docs/08 第 19 轮的补记）。"""
        line = "  stash_select_interval_s: -1"
        with tempfile.TemporaryDirectory() as d:
            for sub in ("source", "generator"):
                shutil.copytree(os.path.join(ROOT, sub), os.path.join(d, sub), ignore=shutil.ignore_patterns("local.yaml", "__pycache__"))
            path = os.path.join(d, "source", "project.yaml")
            with open(path, encoding="utf-8") as f:
                t = f.read()
            self.assertEqual(t.count(line + "\n"), 1)
            for bad in ("600", "60", "0", "true", "'-1'", "-1.5"):
                with open(path, "w", encoding="utf-8") as f:
                    f.write(t.replace(line + "\n", f"  stash_select_interval_s: {bad}\n", 1))
                with self.assertRaises(SourceError, msg=bad) as e:
                    load(d, include_local=False)
                self.assertIn("health_check.stash_select_interval_s 应是负数", str(e.exception), bad)
            with open(path, "w", encoding="utf-8") as f:
                f.write(t)
            self.assertEqual(load(d, include_local=False).hc["stash_select_interval_s"], -1)


class StashRuleSetInTheEmulator(unittest.TestCase):
    def test_strict_list_catches_what_both_geosite_sets_miss(self):
        """样本数据下：只在国内域名清单（ChinaMax 的样本）里的主机，严格版靠 RULE-SET 直连；标准版不解析就认不出，按假定的
        解析结果（样本里没列，算境外）走国外默认。真实数据下的同一件事由 test_real_data.py 的快照核对（例如整段 .ms）。"""
        from helpers import emulate, route
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"))
        self.assertEqual(route("stash-strict", emulate.Conn(host="www.only-in-chinamax-sample.com"), fx), "国内直连")
        self.assertEqual(route("stash", emulate.Conn(host="www.only-in-chinamax-sample.com"), fx), "国外默认")


class StashHeader(unittest.TestCase):
    def test_header_says_what_was_checked(self):
        """文件头写明要什么版本的 Stash、只按文档核对过。组上的 exclude-type 要 5.1（2026-12-22，问题清单 B1），用到它的是简易版、
        家宽版；完整版不用它，要的是 iOS 3.6（proxy-server-nameserver，2026-12-06 起；以前写的是 3.4.0）。"""
        yamls = [x for x in outputs() if x.startswith("stash/") and x.endswith(".yaml")]
        self.assertEqual(len(yamls), 5)
        for rel in yamls:
            head = outputs()[rel].split("\n\n", 1)[0]
            newer = "\n    exclude-type:" in outputs()[rel]
            self.assertEqual(newer, rel not in ("stash/stash.yaml", "stash/stash-strict.yaml"), rel)
            self.assertIn("目标：Stash 5.1 及以上" if newer else "目标：Stash iOS 3.6 / macOS 4.3 及以上", head, rel)
            self.assertIn("docs/09", head, rel)
            self.assertIn("订阅", head, rel)
        self.assertIn("严格版", text("stash-strict").split("\n\n", 1)[0])
        self.assertNotIn("严格版", text("stash"))


def marks(text):
    """覆写里写了 #!replace 的键：每个一条路径。注释读成 YAML 就没了，所以从文字里按缩进找。"""
    found, path = [], []
    for ln in text.splitlines():
        m = re.match(r"^((?:  )*)('[^']+'|[^\s:#'-][^:]*):(?: (.*))?$", ln)
        if m:
            path = path[:len(m.group(1)) // 2] + [m.group(2).strip("'")]
            if m.group(3) == "#!replace":
                found.append(tuple(path))
    return found


def merge(base, over, marks, path=()):
    """官方文档“覆写文件”的合并规则（2026-12-22 读）：文字、数字、开关盖掉原值；字典逐项合并；数组默认插在原数组前面；
    键后面写了 #!replace 的整个换掉（marks：这些键的路径）。"""
    if path in marks or not isinstance(base, type(over)):
        return over
    if isinstance(over, dict):
        return {**base, **{k: merge(base[k], v, marks, path + (k,)) if k in base else v for k, v in over.items()}}
    return over + base if isinstance(over, list) else over


class OnAirport(unittest.TestCase):
    """盖在机场配置上的覆写（2026-12-22）：机场的配置照常导入，查节点用的那几段一个字都不动，策略组和规则换成我们的。"""
    FILES = {"stash/stash-jiakuan.stoverride": "stash/stash-jiakuan.yaml", "stash/stash-simple.stoverride": "stash/stash-simple.yaml"}
    NAMES = ["香港 01", "台湾 01", "台湾 05 家宽", "日本 01", "日本 08 家宽", "新加坡 01", "新加坡 12 家宽", "韩国 01 家宽", "美国 01", "美国 10 家宽", "英国 01"]
    AIRPORT = {
        "mode": "global", "ipv6": False,
        "dns": {"default-nameserver": ["223.5.5.5"], "nameserver": ["223.5.5.5", "119.29.29.29"], "enhanced-mode": "fake-ip",
                "proxy-server-nameserver": ["https://doh.airport-dns.example/q"], "proxy-server-nameserver-policy": {"+.airport.example": "203.0.113.53"},
                "nameserver-policy": {"geosite:cn": "223.5.5.5", "+.claude.ai": ["223.5.5.5"], "claude.com": ["223.5.5.5"]},
                "fake-ip-filter": ["+.claude.ai", "+.airport.example"]},
        "hosts": {"entry1.airport.example": "x1.alias.example"},
        "proxies": [{"name": n, "type": "anytls", "server": "entry1.airport.example", "port": 443} for n in NAMES],
        "proxy-groups": [{"name": "Proxy", "type": "select", "proxies": ["香港 01"]}], "rules": ["DOMAIN-SUFFIX,claude.ai,DIRECT", "MATCH,Proxy"],
    }

    def test_merge_like_the_official_example(self):
        """合并规则先拿文档“合并效果示例”里的那一份核对（#!append 我们没用，不在里面）。"""
        nums = [1, 2, 3]
        got = merge({"dict": {"k1": True, "k2": 1, "k3": nums, "k4": nums}}, {"key": "value", "dict": {"k2": 2, "k3": [0], "k4": [1], "k6": None}},
                    {("dict", "k4")})
        self.assertEqual(got, {"key": "value", "dict": {"k1": True, "k2": 2, "k3": [0, 1, 2, 3], "k4": [1], "k6": None}})

    def on_airport(self, rel):
        """装上这份覆写以后的配置：照文档合并，整个换掉的地方从文件里读。"""
        return merge(self.AIRPORT, yaml.safe_load(outputs()[rel]), marks(outputs()[rel]))

    def test_nodes_dns_and_hosts_of_the_airport_survive(self):
        for rel in self.FILES:
            c = self.on_airport(rel)
            for key in ("default-nameserver", "nameserver", "proxy-server-nameserver", "proxy-server-nameserver-policy"):
                self.assertEqual(c["dns"][key], self.AIRPORT["dns"][key], f"{rel} {key}")
            self.assertEqual(c["hosts"], self.AIRPORT["hosts"], rel)
            self.assertEqual([p for p in c["proxies"] if not p["name"].endswith("·无可用节点")], self.AIRPORT["proxies"], rel)
            # 要真实地址的名单，机场的也要留着：有的机场靠它才查得到节点的地址（换掉以后一个节点都连不上，官方内核上试过）
            self.assertEqual(c["dns"]["fake-ip-filter"][-2:], self.AIRPORT["dns"]["fake-ip-filter"], rel)
            # 机场的规则和组换掉：Claude 不会按机场的规则直连
            self.assertNotIn("DOMAIN-SUFFIX,claude.ai,DIRECT", c["rules"], rel)
            self.assertNotIn("Proxy", [g["name"] for g in c["proxy-groups"]], rel)
            self.assertEqual(c["mode"], "rule", rel)

    def test_claude_names_never_go_to_the_airport_dns(self):
        """机场的名单里就算有 Claude 的网址，还给它指定了国内的 DNS（上面的 +.claude.ai，和不带通配、更优先的 claude.com），
        本机去查它的地址时也只问国外的 DNS；别的网站照机场的来。"""
        for rel in self.FILES:
            c = self.on_airport(rel)
            policy = c["dns"]["nameserver-policy"]
            claude = [r.split(",") for r in c["rules"] if r.startswith("DOMAIN") and r.split(",")[2] == "Claude"]
            self.assertGreater(len(claude), 50, rel)
            want = {x for kind, name, _ in claude for x in (["+." + name, name] if kind == "DOMAIN-SUFFIX" else [name])}
            for name in want:
                self.assertEqual(policy.get(name), ["https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"], (rel, name))
            self.assertTrue({"+.claude.ai", "claude.ai", "claude.com"} <= want, rel)
            self.assertEqual({k: v for k, v in policy.items() if "https://1.1.1.1/dns-query" not in v}, {
                "geosite:cn": "223.5.5.5", **{x: "system" for x in ("+.lan", "+.local", "+.localdomain", "+.home.arpa", "+.localhost")}}, rel)
            self.assertEqual(len(policy), len(want) + 6, rel)

    def test_groups_on_the_airport(self):
        """照文档“组装与过滤顺序”算每个组有谁（组里写明的在前，后面是按名字排序、过了筛选的节点）：Claude 碰不到直连和香港，
        PayPal 只有美国家宽，OpenAI 没有香港节点，国外默认是七个地区加全部节点。"""
        for rel in self.FILES:
            c = self.on_airport(rel)
            names = sorted(p["name"] for p in c["proxies"])
            groups = {}
            for g in c["proxy-groups"]:
                mem = list(g.get("proxies") or [])
                if g.get("include-all"):
                    mem += [n for n in names if re.search(g["filter"], n)]
                self.assertTrue(mem, f"{rel} {g['name']}：空组会被当作直连")
                groups[g["name"]] = mem

            def reach(name, seen=()):
                return {name} if name not in groups else set() if name in seen else {y for x in groups[name] for y in reach(x, seen + (name,))}
            real = lambda name: {x for x in reach(name) if not x.endswith("·无可用节点")}       # noqa: E731
            home = {"新加坡 12 家宽", "台湾 05 家宽", "日本 08 家宽", "美国 10 家宽", "韩国 01 家宽"}
            self.assertEqual(real("Claude"), home if "jiakuan" in rel else set(self.NAMES) - {"香港 01", "英国 01"}, rel)
            self.assertEqual(real("PayPal"), {"美国 10 家宽"}, rel)
            self.assertEqual(real("OpenAI"), set(self.NAMES) - {"香港 01"}, rel)
            self.assertEqual((sorted(groups["国外默认"][:7]), groups["国外默认"][7:]),
                             (sorted(["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]), sorted(self.NAMES)), rel)

    def test_header_and_no_secrets(self):
        for rel in self.FILES:
            t = outputs()[rel]
            head = t.split("\nname:", 1)[0]
            for words in ("Stash 5.1 起", "从 URL 下载", "各点一个真节点"):
                self.assertIn(words, head, rel)
            self.assertNotIn("REPLACE-ME", t, rel)                       # 没有要填的订阅
            for one in (t, outputs()[rel.replace(".", "-2.")]):          # 装的时候看得到：不关“连接助理”，iPhone 会绕开 Stash
                self.assertIn("连接助理", yaml.safe_load(re.sub(r"#!replace", "", one))["desc"], rel)

    def test_verify_catches(self):
        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        for rel, twin in self.FILES.items():
            self.assertEqual(verify.check_stash_on_airport(outputs()[rel], outputs()[twin]), [], rel)
            self.assertTrue(verify.check_stash_on_airport(outputs()[rel.replace(".", "-2.")], outputs()[twin]), rel)      # 两个机场的那份不能顶替
            claude = "    '+.claude.ai': #!replace\n"
            servers = "      - https://1.1.1.1/dns-query\n      - https://8.8.8.8/dns-query\n"
            for what, change, words in (
                    ("规则没写整个换掉", swap("rules: #!replace", "rules:"), "整个换掉"),
                    ("换掉了机场的名单", swap("  fake-ip-filter:", "  fake-ip-filter: #!replace"), "整个换掉"),
                    ("Claude 的网址会接上机场写的 DNS", swap(claude, claude.replace(" #!replace", "")), "整个换掉"),
                    ("Claude 的网址没指定国外 DNS", swap(claude + servers, ""), "nameserver-policy"),
                    ("别的网站也指定了 DNS", swap(claude, "    '+.taobao.com': [223.5.5.5]\n" + claude), "nameserver-policy"),
                    ("改了机场的 DNS", swap("  ipv6: false\n", "  ipv6: false\n  nameserver: [223.5.5.5]\n"), "dns"),
                    ("盖掉 hosts", lambda t: t + "hosts: {}\n", "正好写这几项"),
                    ("Claude 直连", swap("DOMAIN-SUFFIX,claude.ai,Claude", "DOMAIN-SUFFIX,claude.ai,DIRECT"), "rules"),
                    ("Claude 组加香港", swap("name: Claude\n    type: select\n    proxies: [", "name: Claude\n    type: select\n    proxies: [香港, "), "Claude"),
                    ("国外默认不收节点", swap("    include-all: true\n", ""), "和同一版的完整配置不同")):
                got = verify.check_stash_on_airport(change(outputs()[rel]), outputs()[twin])
                self.assertTrue(any(words in p for p in got), f"{rel} {what}：{got[:3]}")
            self.assertTrue(any("没有生成" in p for p in verify.check_outputs({rel: outputs()[rel]})), rel)


NODE = shutil.which("node")


@unittest.skipUnless(NODE, "这台机器上没有 node，改名的脚本没有真跑")
class TwoAirports(unittest.TestCase):
    """两个机场同时开（2026-12-22 晚）：单独的两份覆写。使用者定的：所有节点放在同一批组里直接点，备用机场的节点名后面加上使用者填的名字。
    名字由覆写里的小脚本加，用 node 真跑，变量照官方文档给；Stash 会不会让它接住订阅的下载，要在设备上看。节点名两边一字不差。"""
    FILES = {rel.replace(".", "-2."): twin for rel, twin in OnAirport.FILES.items()}
    LINK = 'https://second-airport.example/sub?a=1&b="c\\d"'
    DEAD = "·无可用节点"

    DOH = "https://doh.second-dns.example/dns-query"

    def over(self, rel, name="B", dns="223.5.5.5"):
        """装上覆写、填好参数以后的样子（文档“覆写参数”：读成 YAML 以后代入；|json 写成带引号的 JSON 文字）。"""
        def fill(x):
            if isinstance(x, dict):
                return {k: fill(v) for k, v in x.items()}
            if isinstance(x, list):
                return [fill(v) for v in x]
            return re.sub(r"\$\{args\.(\w+)(\|json)?\}", lambda m: json.dumps(args[m.group(1)], ensure_ascii=False) if m.group(2) else args[m.group(1)], x) \
                if isinstance(x, str) else x
        args = {"backup_url": self.LINK, "backup_name": name, "backup_dns": dns}
        return fill(yaml.safe_load(outputs()[rel]))

    def rename(self, rel, *answers, name="B", headers=None, what="nodes", dns="223.5.5.5", saved=None, full=False, resting=False, meanwhile=None):
        """Stash 来取备用机场的节点（what=domains：取节点的域名），脚本接住：answers 是机场对下载的回答（文字，或者 {error, status, data}；
        一次用一个的写成列表）。
        saved 是以前存在这台设备上的，full 是存不进去了；resting 是机场刚拒绝过好多次，这一次不该去问；
        meanwhile 是下载的时候，同时来取的另一个刚存下的。"""
        c = self.over(rel, name, dns)
        hook, = c["http"]["script"]
        url = (c["proxy-providers"]["备用机场"] if what == "nodes" else c["rule-providers"]["backup-airport-domains"])["url"]
        self.assertTrue(re.search(hook["match"], url), rel)                    # 接的就是这个假地址
        self.assertIn(re.match(r"http://([^/]+)/", url).group(1) + ":80", c["http"]["force-http-engine"], rel)
        cases = [{"stash": {"url": url, "headers": headers or {"User-Agent": "Stash/5.1"}, "argument": hook["argument"], "saved": saved, "full": full, "meanwhile": meanwhile,
                            "answer": [x if isinstance(x, dict) else {"error": None, "status": 200, "data": x} for x in (a if isinstance(a, list) else [a])]}}
                 for a in answers]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "rename.js")
            with open(path, "w", encoding="utf-8") as f:
                f.write(c["script-providers"][hook["name"]]["payload"])
            r = subprocess.run([NODE, os.path.join(ROOT, "tests", "backup_run.js"), path], input=json.dumps(cases),
                               capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        got = json.loads(r.stdout)
        kept = what == "domains" and saved and json.loads(saved["backup-airport"])["link"] == self.LINK
        for x in got:       # 只去下载你填的链接，下来了就不再下；下不来的，直连再试一次；域名从存着的那份里取，不下载
            self.assertEqual({y["url"] for y in x["asked"]}, set() if kept or resting else {self.LINK}, rel)
            self.assertEqual([y["headers"].get("X-Stash-Selected-Proxy") for y in x["asked"]], [None, "DIRECT"][:len(x["asked"])], rel)
        return got

    def nodes(self, answer):
        try:
            got = yaml.safe_load(answer["response"]["body"])
        except yaml.YAMLError as e:
            self.fail(f"交给 Stash 的读不出来了：{e}")
        self.assertEqual(list(got or []), ["proxies"], answer["response"]["body"][:200])      # 只交节点：机场的组、规则、hosts、dns 不带过来
        return got["proxies"]

    def merged(self, rel, theirs):
        """照文档合并，再照“组装与过滤顺序”算每个组有谁：写明的、主机场的（按名字排序）、备用机场的。"""
        c = merge(OnAirport.AIRPORT, self.over(rel), marks(outputs()[rel]))
        mine, groups = sorted(p["name"] for p in c["proxies"]), {}
        for g in c["proxy-groups"]:
            rx = re.compile(g.get("filter", ""))
            groups[g["name"]] = list(g.get("proxies", [])) + ([n for n in mine + theirs if rx.search(n)] if g.get("include-all") else [])
        return c, groups

    def reach(self, groups, name, seen=()):
        return {name} if name not in groups else set() if name in seen else {y for x in groups[name] for y in self.reach(groups, x, seen + (name,))}

    def test_names(self):
        """只改名字，别的一项都不动：和 YAML 读出来的原样比（YAML 库读的，不靠脚本自己）。各种写法都要认：分行、一行、带引号、带注释、名字不在第一项。"""
        texts = [
            "port: 7890\nproxies:\n  - name: 台湾 05 家宽\n    type: anytls\n    server: entry1.airport.example\n    port: 443\n"
            "  - {name: 香港 01, type: ss, server: entry2.airport.example, port: 1, password: 'a, name: b'}\nproxy-groups:\n  - name: Proxy\n    type: select\n",
            "proxies:\n- name: \"\\U0001F1ED\\U0001F1F0 香港 \\\"01\\\"\"\n  type: ss\n- type: ss\n  name: 'it''s 日本 02'   # 注释\n- { name: \"美国, 03\", type: ss }\n"
            "- {type: ss, 'name': 韩国 04 }\n-\n  \"name\": 新加坡 #05\n  ws-opts:\n    headers:\n      name: 别改我\nrules:\n- MATCH,Proxy\n",
            "# 说明\r\nproxies: # 节点\r\n  # - name: 停用的\r\n  - name: 英国 01 # 晚上慢\r\n    type: ss\r\n\r\n  - name: a: b\r\n    type: ss\r\n".replace("a: b", "a:b"),
            # 整张节点表写在一行里（转换工具 subconverter 的 compact 写法）：以前当成“不是 Clash 格式”，备用机场一个节点都没有（2026-12-26）
            "proxies: [{name: 香港 01, type: ss, ws-opts: {path: /}}, { \"name\": \"日本 02\", type: ss }]\nrules: [\"MATCH,Proxy\"]\n",
            "proxies: [{name: 香港 01, type: wireguard, peers: [{server: a}, {server: b}]}, {name: 日本 02, type: ss}]\n",
            # 真的名字前面先出现别的“name:”（2026-12-26，Loon Mac 报告 M4 的合成样本）：引号里的、注释里的、嵌套的，以前改到那上面去了
            "proxies:\n  - {password: 'a, name: b', name: 香港 01, type: ss}\n  - type: ss # name: 别改我\n    # name: 也别改我\n    name: 日本 02\n"
            "  - ws-opts:\n      headers:\n        name: 别改我\n    name: 台湾 03\n    type: vmess\n  - {ws-opts: {headers: {name: 别改我}}, name: 美国 04, type: vmess}\n",
            # 80 列折行、名字断成两行的（PyYAML 的默认写法）
            "proxies:\n- {password: aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa, name: 台湾\n    05 家宽, type: ss}\n",
        ]
        rel = "stash/stash-jiakuan-2.stoverride"
        for text_, got in zip(texts, self.rename(rel, *texts)):
            want = [{**p, "name": p["name"] + "·B"} for p in yaml.safe_load(text_)["proxies"]]
            self.assertEqual(self.nodes(got), want)
            self.assertEqual(got["response"]["status"], 200)
        # 读不懂的那个（几行连成一个值的、引用别处的）原样留着，只是没有后缀，不连累别的
        got, = self.rename(rel, "proxies:\n  - {name: 香港 01, type: ss, tag: *y}\n  - {name: 日本 02, type: ss}\n  - name: |\n      台湾 03\n    type: ss\n")
        self.assertIn("{name: 香港 01, type: ss, tag: *y}\n  - {name: \"日本 02·B\", type: ss}\n  - name: |\n      台湾 03\n", got["response"]["body"])
        odd = 'A "1"\\ 🐔 '
        self.assertEqual([p["name"] for p in self.nodes(self.rename(rel, texts[0], name=odd)[0])], ["台湾 05 家宽·" + odd.strip(), "香港 01·" + odd.strip()])
        self.assertEqual(self.rename(rel, texts[0], headers={"user-agent": "S/1"})[0]["asked"][0]["headers"], {"User-Agent": "S/1"})

    def test_the_domains_of_the_nodes(self):
        """备用机场节点的域名：主机场的 DNS 可能只认自己的节点，这些名字单独指定。IP 不算，sni、servername 也不算。"""
        rel = "stash/stash-simple-2.stoverride"
        got = self.rename(rel, "proxies:\n- name: 香港 01\n  server: Entry1.airport.example\n  servername: a.example\n- {name: 台湾 01, server: \"entry-2.airport.example\", port: 1, sni: b.example}\n"
                               "- {name: 台湾 02, 'server': 'entry1.airport.example'}\n- name: 日本 01\n  server: 203.0.113.9\n- name: 日本 02\n  server: '2001:db8::1'\nrules:\n- DOMAIN,server.example,DIRECT\n",
                          "proxies:\n- {name: 日本 01, server: 203.0.113.9}\n", {"error": "timeout", "status": 0, "data": None}, what="domains")
        self.assertEqual([(x["response"]["status"], x["response"]["body"]) for x in got],
                         [(200, "entry1.airport.example\nentry-2.airport.example"), (200, "none.invalid"), (502, "failed")])
        for rel in self.FILES:
            alone = yaml.safe_load(outputs()[rel.replace("-2.", ".")])["dns"]
            for dns in ("223.5.5.5", self.DOH):
                self.assertEqual(self.over(rel, dns=dns)["dns"], {**alone, "fake-ip-filter": ["rule-set:backup-airport-domains", *alone["fake-ip-filter"]],
                                 "nameserver-policy": {**alone["nameserver-policy"], "rule-set:backup-airport-domains": dns}}, rel)

    # 备用机场自己的 hosts、DNS（使用者的两个机场都这样写）：入口域名在 hosts 里换成别名，别名只有它自己的 DNS 查得到
    OWN = ("dns:\n  enable: true\n  fake-ip-filter:\n    - '+.alias-two.example'\n  nameserver: [223.5.5.5]\n  nameserver-policy:\n"
           "    '+.alias-two.example': # 专用\n      - " + DOH + "\nhosts:\n  gate1.second-airport.example: y1.alias-two.example\n"
           "  'gate2.second-airport.example': 'y2.alias-two.example'\n  gate3.second-airport.example: 203.0.113.9\nproxies:\n")
    OWN_NODES = ("  - name: 台湾 05 家宽\n    type: anytls\n    server: gate1.second-airport.example\n    port: 443\n    alpn:\n      - h2\n"
                 "  - {name: 香港 01, type: anytls, server: 'gate2.second-airport.example', port: 1, sni: a.example}\n"
                 "  - server: Gate1.second-airport.example\n    name: 日本 01\n    type: trojan\n"
                 "  - {name: 美国 01, type: ss, server: gate3.second-airport.example, port: 2}\n"
                 "  - {name: 韩国 01, type: ss, server: other.second-airport.example, port: 3}\n")

    def test_the_airports_own_hosts_and_dns(self):
        """填了备用机场的 DNS：节点的域名换成别名，TLS 用的名字补成原来的（写明过的不动），清单里是别名，别的一项都不动。
        没填：只有写成地址的换，别名照旧，弹一条通知写明该填哪个地址；取域名清单时不再弹第二条。填的和机场现在写的不一样（机场换过 DNS）：照换，也提醒。
        清单里原来的域名和别名都有，填没填都一样：填好以后只更新节点就行。"""
        for rel in self.FILES:
            text = self.OWN + self.OWN_NODES + "rules:\n  - MATCH,DIRECT\n"
            before = [{**p, "name": p["name"] + "·B"} for p in yaml.safe_load(text)["proxies"]]

            def moved(p, to, *sni):
                return {**p, "server": to, **{k: p["server"] for k in sni}}
            both = ("sni", "servername")
            want = [moved(before[0], "y1.alias-two.example", *both), moved(before[1], "y2.alias-two.example"), moved(before[2], "y1.alias-two.example", *both),
                    moved(before[3], "203.0.113.9", *both), before[4]]
            got, = self.rename(rel, text, dns=" " + self.DOH + " ")
            self.assertEqual((self.nodes(got), got["told"]), (want, []), rel)
            for dns, now in (("223.5.5.5", [*before[:3], want[3], before[4]]), ("https://doh.old-dns.example/dns-query", want)):
                got, = self.rename(rel, text, dns=dns)
                self.assertEqual(self.nodes(got), now, rel)
                self.assertEqual([title for title, _, _ in got["told"]], ["备用机场的 DNS 要改一下"], rel)
                body = got["told"][0][2]
                self.assertEqual(body.rsplit("：", 1)[1], self.DOH, rel)
                self.assertIn(self.over(rel)["arguments"]["backup_dns"]["title"], body, rel)
            for dns in ("223.5.5.5", self.DOH):
                got, = self.rename(rel, text, dns=dns, what="domains")
                self.assertEqual((got["response"]["body"].split("\n"), got["told"]),
                                 (["gate1.second-airport.example", "y1.alias-two.example", "gate2.second-airport.example", "y2.alias-two.example",
                                   "gate3.second-airport.example", "other.second-airport.example"], []), rel)
            # 别名问的就是普通的国内 DNS，或者机场没写 DNS：不用填，直接换，不提醒
            hosts = self.OWN[self.OWN.index("hosts:"):]
            for ordinary in (self.OWN[:self.OWN.index("  nameserver-policy:")] + hosts, hosts):
                self.assertNotIn(self.DOH, ordinary)
                got, = self.rename(rel, ordinary + self.OWN_NODES)
                self.assertEqual((self.nodes(got), got["told"]), (want, []), rel)
            # 机场给别名写了两个 DNS：填的是其中一个就行。使用者的备用机场就是这样，头一个是阿里的公共 DNS，和默认的 223.5.5.5 是同一台，
            # 只是写法不同：默认值不用改、不提醒（2026-12-26；以前会让人把 223.5.5.5 改成 https://223.5.5.5/dns-query，没填之前别名都不换）
            pair = self.OWN.replace("      - " + self.DOH, "      - https://223.5.5.5/dns-query\n      - " + self.DOH)
            self.assertNotEqual(pair, self.OWN)
            for dns in ("223.5.5.5", "https://223.5.5.5/dns-query", self.DOH):
                got, = self.rename(rel, pair + self.OWN_NODES, dns=dns)
                self.assertEqual((self.nodes(got), got["told"]), (want, []), f"{rel} {dns}")
            got, = self.rename(rel, self.OWN + self.OWN_NODES, dns="https://223.5.5.55/dns-query")
            self.assertEqual(len(got["told"]), 1, f"{rel}：只是开头像的不算同一台")
            plain = "proxies:\n" + self.OWN_NODES
            got = self.rename(rel, plain, "\ufeff" + plain)
            self.assertEqual([x["response"]["status"] for x in got], [200, 200], f"{rel}：开头带着看不见的记号（BOM）的也要认")
            self.assertEqual([(self.nodes(x), x["told"]) for x in got], [(before, [])] * 2, rel)

    def test_the_name_used_in_the_handshake(self):
        """换成别名以后补握手用的名字：没写的，vmess、vless 走 ws 时内核用的是 Host，别的用服务器的域名（trojan 走 ws 也是）。补错了连不上。"""
        nodes = ("  - {name: 香港 01, type: vmess, server: gate3.second-airport.example, tls: true, network: ws, ws-opts: {headers: {Host: cdn.example}}}\n"
                 "  - {name: 日本 01, type: vless, server: gate3.second-airport.example, tls: true, network: ws, ws-opts: {path: /}}\n")
        for rel in self.FILES:
            got, = self.rename(rel, self.OWN + nodes)
            self.assertEqual([(p["server"], p["sni"], p["servername"]) for p in self.nodes(got)],
                             [("203.0.113.9", "gate3.second-airport.example", "cdn.example"), ("203.0.113.9", *["gate3.second-airport.example"] * 2)], rel)

    def test_another_backup_airport(self):
        """换了备用机场，DNS 那格还填着上一家的：新机场的配置里没有它，提醒改回默认的；配置里有它（自己查到填上的）就不提醒。"""
        for rel in self.FILES:
            plain = "proxies:\n" + self.OWN_NODES
            theirs = "dns:\n  proxy-server-nameserver:\n    - " + self.DOH + "\n" + plain
            got = self.rename(rel, plain, theirs, dns=self.DOH)
            self.assertEqual([[body.rsplit("：", 1)[1] for _, _, body in x["told"]] for x in got], [["223.5.5.5"], []], rel)
            got, = self.rename(rel, plain, dns="https://223.5.5.5/dns-query")
            self.assertEqual(got["told"], [], f"{rel}：填的和默认的是同一台，不用改回去")

    # 机场的链接平时关着：没连上、403（前两种是拒绝）；登录页、不是 Clash 格式的、空的节点表
    CLOSED = ({"error": "timeout", "status": 0, "data": None}, {"error": None, "status": 403, "data": "proxies:\n- name: a\n"},
              "<html>请先登录</html>", "dmxlc3M6Ly8=", "proxies: []\n", "proxies:\nrules:\n- MATCH,DIRECT\n")

    def test_a_broken_link_is_an_error_not_an_empty_list(self):
        """从来没下载成功过、收到的又读不出节点：回一个错误。回空的节点表会被当作直连（文档“远程代理集”）。"""
        rel = "stash/stash-simple-2.stoverride"
        nodes, names = self.rename(rel, *self.CLOSED[2:]), self.rename(rel, *self.CLOSED, what="domains")
        for x in nodes + names:
            self.assertEqual((x["response"]["status"], x["response"]["body"]), (502, "failed"))
        self.assertEqual([self.refusals(x) for x in nodes], [1] * len(self.CLOSED[2:]))
        self.assertEqual([x["saved"] for x in names], [{}] + [self.REFUSED] * len(self.CLOSED[1:]))

    REFUSED = {"backup-airport": json.dumps({"link": LINK, "refused": 1}, separators=(",", ":"))}

    def refusals(self, got):
        """设备上记着机场连着几次没给节点；时间都是刚才的。"""
        saved = json.loads(got["saved"]["backup-airport"])
        self.assertEqual((set(saved), saved["link"]), ({"link", "refused", "at", "seen"}, self.LINK))
        for key in ("at", "seen"):
            self.assertLess(abs(time.time() * 1000 - saved[key]), 60_000, key)
        return saved["refused"]

    def after(self, times, minutes, seconds=63, link=None):
        """机场连着 times 次没给节点，上一次去问是 minutes 分钟以前，Stash 上一次来取是 seconds 秒以前（它自己隔一分钟来一次）。"""
        now = time.time() * 1000
        return {"backup-airport": json.dumps({"link": link or self.LINK, "refused": times, "at": int(now - minutes * 60_000), "seen": int(now - seconds * 1000)})}

    def test_a_refusal_is_not_asked_again_every_minute(self):
        """拿不到的，Stash 每分钟再来取一次，规则集、节点都是（2026-12-27 iPhone 的脚本日志）。机场答了、却没给节点的（拒绝，或者链接填错了，
        回的是别的东西）：取域名时不再去问机场；取节点连着十次都不行，六小时才去问一次。下来了从头数，换了链接的也是；两条路都没连上的不算。"""
        text, (lost, refused, *useless) = "proxies:\n" + self.OWN_NODES, self.CLOSED
        for rel in self.FILES:
            for saved in (self.REFUSED, self.after(3, 1), self.after(40, 1)):
                got, = self.rename(rel, text, what="domains", saved=saved)          # 不去下载：rename 里查。也不算“刚来取过节点”
                self.assertEqual((got["response"]["status"], got["asked"], got["said"], got["saved"]), (502, [], [], saved), rel)
            half = [refused, lost]                                                   # 走代理被机场拒绝，直连又连不上（订阅的网址被墙了）：机场是答了的，一样算
            names, = self.rename(rel, half, what="domains")
            self.assertEqual({k: json.loads(v) for k, v in names["saved"].items()}, {"backup-airport": {"link": self.LINK, "refused": 1}}, rel)
            for no, status in [(refused, 302), (half, 302)] + [(x, 502) for x in useless]:
                self.assertEqual(self.refusals(self.rename(rel, no, saved=self.REFUSED)[0]), 2, rel)
                for times, minutes in ((1, 1), (9, 1), (10, 361), (40, 361)):
                    got, = self.rename(rel, no, saved=self.after(times, minutes))
                    self.assertEqual((got["response"]["status"], self.refusals(got)), (status, times + 1), f"{rel}：{times} 次，{minutes} 分钟以前")
            for times, minutes in ((10, 1), (40, 359)):
                got, = self.rename(rel, text, saved=self.after(times, minutes), resting=True)
                self.assertEqual((got["response"]["status"], got["response"]["body"], got["asked"], got["said"]), (502, "failed", [], []), rel)
                kept = json.loads(got["saved"]["backup-airport"])
                self.assertEqual((kept["refused"], round((kept["seen"] - kept["at"]) / 60_000)), (times, minutes), f"{rel}：记下它来过，去问的时间不动")
            good, = self.rename(rel, text, saved=self.after(40, 361))
            self.assertEqual((good["response"]["status"], len(good["asked"]), list(json.loads(good["saved"]["backup-airport"]))), (200, 1, ["link", "used"]), rel)
            names, = self.rename(rel, text, what="domains", saved=good["saved"])
            self.assertEqual((names["response"]["status"], names["asked"]), (200, []), rel)
            for what in ("nodes", "domains"):
                self.assertEqual(self.rename(rel, text, what=what, saved=self.after(40, 1, link=self.LINK + "x"))[0]["response"]["status"], 200, rel)
                self.assertEqual(self.rename(rel, lost, what=what)[0]["saved"], {}, rel)

    def test_a_tap_on_update_always_asks(self):
        """机场的链接打开了、你点“更新”：歇着的时候头一次不去问（分不出是谁来的），马上再点一次就去——半分钟里又来的是人，Stash 自己要隔一分钟。"""
        text = "proxies:\n" + self.OWN_NODES
        for rel in self.FILES:
            first, = self.rename(rel, text, saved=self.after(40, 5), resting=True)
            again, = self.rename(rel, text, saved=first["saved"])
            self.assertEqual((first["response"]["status"], again["response"]["status"], len(self.nodes(again))), (502, 200, 5), rel)
            self.assertEqual(self.refusals(self.rename(rel, self.CLOSED[1], saved=first["saved"])[0]), 41, f"{rel}：链接没打开的，再点一次也不会没完没了")
            self.assertEqual(self.rename(rel, text, saved=self.after(40, 5, 45), resting=True)[0]["asked"], [], rel)

    def test_two_requests_at_once(self):
        """节点和域名是一起来取的。机场只答应了一个、拒绝了另一个（例如限制了一秒几次）：被拒绝的那个用刚存好的，别把它盖掉。"""
        text = self.OWN + self.OWN_NODES
        for rel in self.FILES:
            for what in ("nodes", "domains"):
                good, = self.rename(rel, text, what=what)
                for bad in self.CLOSED:
                    got, = self.rename(rel, bad, what=what, meanwhile=good["saved"])
                    self.assertEqual((got["response"], got["saved"]), (good["response"], good["saved"]), f"{rel} {what}")

    def test_refused_by_the_airport(self):
        """机场拒绝小脚本（2026-12-27 iPhone：换身份、照分流、直连都是 403，同一条链接 Stash 当配置下载却成功，备用机场一直 0 个节点）：
        先直连再试一次；还不行，叫 Stash 自己去下载真的链接：节点照样有，只是名字没有后缀。日志里写明是谁拒绝的，不带出链接、地址、密钥。"""
        text = "proxies:\n" + self.OWN_NODES
        page = {"error": None, "status": 403, "headers": {"server": "cloudflare", "cf-mitigated": "challenge"},
                "data": "<html><head><title>Just a moment...</title><style>a.b{c:d}</style></head><body>203.0.113.9 2001:db8::9 " + self.LINK + " 0123456789abcdef0123</body></html>"}
        for rel in self.FILES:
            good, = self.rename(rel, text)
            self.assertEqual((good["response"]["status"], len(good["asked"]), good["said"]), (200, 1, []), rel)
            got, = self.rename(rel, [page, text])
            self.assertEqual((got["response"], got["saved"], len(got["asked"])), (good["response"], good["saved"], 2), rel)
            for bad in (*self.CLOSED[:2], page, [self.CLOSED[2], page]):
                got, = self.rename(rel, bad)
                self.assertEqual(got["response"], {"status": 302, "headers": {"Location": self.LINK}, "body": ""}, rel)
                if bad == self.CLOSED[0]:
                    self.assertEqual(got["saved"], {}, rel)
                else:
                    self.assertEqual(self.refusals(got), 1, rel)
            said = "\n".join(got["said"])
            self.assertRegex(said, r"HTTP 403：cloudflare / challenge / Just a moment", rel)
            self.assertIn("改由 Stash 自己下载", said, rel)
            for private in ("second-airport", "203.0.113", "db8", "0123456789abcdef", "a=1"):
                self.assertNotIn(private, said, rel)

    def test_the_last_good_download_is_kept(self):
        """下载成功的在设备上留一份，下不来时交回它：节点、域名两样都是，存着的那份不动。名字、DNS 改过的，照新的来（填 DNS 时窗口多半已经关了）。"""
        text = self.OWN + self.OWN_NODES + "proxy-groups:\n  - name: 机场的组\nrules:\n  - MATCH,DIRECT\n"
        for rel in self.FILES:
            for what in ("nodes", "domains"):
                good, = self.rename(rel, text, what=what)
                self.assertNotIn("机场的组", json.dumps(good["saved"], ensure_ascii=False), rel)                  # 组、规则用不上，不存
                for bad in self.rename(rel, *self.CLOSED, what=what, saved=good["saved"]):
                    self.assertEqual((bad["response"], bad["saved"]), (good["response"], good["saved"]), rel)
            changed = {"name": "C", "dns": self.DOH}
            self.assertEqual(self.rename(rel, self.CLOSED[1], saved=good["saved"], **changed)[0]["response"], self.rename(rel, text, **changed)[0]["response"], rel)
            newer = "proxies:\n  - {name: 法国 01, type: ss, server: other.second-airport.example}\n"
            again, = self.rename(rel, newer, saved=good["saved"])
            self.assertEqual([p["name"] for p in self.nodes(self.rename(rel, self.CLOSED[0], saved=again["saved"])[0])], ["法国 01·B"], rel)
            for link in (self.CLOSED[1], text):          # 只更新了节点：域名跟着存着的那份走
                self.assertEqual(self.rename(rel, link, what="domains", saved=again["saved"])[0]["response"]["body"], "other.second-airport.example", rel)

    def test_what_is_kept_belongs_to_the_link(self):
        """换了备用机场的链接，上一家存着的不能拿来用；存不进去的时候，下载到的照用。"""
        text, before = "proxies:\n" + self.OWN_NODES, TwoAirports()
        before.LINK = "https://last-airport.example/sub"
        for rel in self.FILES:
            old = before.rename(rel, text)[0]["saved"]
            self.assertEqual(before.rename(rel, self.CLOSED[1], saved=old)[0]["response"]["status"], 200, rel)
            for what in ("nodes", "domains"):       # 和从来没下载过一样
                got, = self.rename(rel, self.CLOSED[1], saved=old, what=what)
                self.assertEqual(got["response"], self.rename(rel, self.CLOSED[1], what=what)[0]["response"], rel)
                self.assertNotEqual(got["response"]["status"], 200, rel)
            self.assertEqual(self.rename(rel, text, full=True)[0]["response"], self.rename(rel, text)[0]["response"], rel)

    def test_the_same_groups_with_everything_in_them(self):
        """组和只有一个机场的那份一字不差；两个机场的节点都在同一个组里，没有同名的；自动换的组里主机场的都排在备用机场的前面。"""
        source = yaml.dump({"proxies": OnAirport.AIRPORT["proxies"]}, allow_unicode=True, sort_keys=False)
        for rel in self.FILES:
            alone = yaml.safe_load(outputs()[rel.replace("-2.", ".")])
            theirs = [p["name"] for p in self.nodes(self.rename(rel, source)[0])]
            self.assertEqual(theirs, [n + "·B" for n in OnAirport.NAMES], rel)
            c, groups = self.merged(rel, theirs)
            self.assertEqual(c["proxy-groups"], alone["proxy-groups"], rel)
            self.assertEqual(c["proxies"][-len(OnAirport.NAMES):], OnAirport.AIRPORT["proxies"], rel)
            self.assertEqual(c["dns"]["proxy-server-nameserver"], OnAirport.AIRPORT["dns"]["proxy-server-nameserver"], rel)
            for name, mem in groups.items():
                self.assertEqual(len(set(mem)), len(mem), f"{rel} {name} 里有同名的")
                backup = [x for x in mem if x.endswith("·B")]
                self.assertEqual(mem[len(mem) - len(backup):], backup, f"{rel} {name}")
                self.assertEqual({x[:-2] for x in backup}, {x for x in mem if x in OnAirport.NAMES}, f"{rel} {name}：两个机场的应该一样多")
            pool = "台湾·手动" if "jiakuan" in rel else "台湾"
            self.assertEqual(groups[pool], ["台湾 01", "台湾 05 家宽", "台湾" + self.DEAD, "台湾 01·B", "台湾 05 家宽·B"], rel)
            self.assertEqual(groups["国外默认"][7:], sorted(OnAirport.NAMES) + theirs, rel)

    def test_claude_openai_paypal(self):
        """规矩不变：Claude 没有香港、直连，OpenAI 没有香港，PayPal 只有美国家宽。备用机场没下载下来时没有空组，主机场照用。"""
        home = ["新加坡 12 家宽", "台湾 05 家宽", "日本 08 家宽", "美国 10 家宽", "韩国 01 家宽"]
        for rel in self.FILES:
            for theirs in ([n + "·B" for n in OnAirport.NAMES], []):
                _, groups = self.merged(rel, theirs)
                self.assertFalse([n for n, mem in groups.items() if not mem], rel)
                real = lambda name: {x for x in self.reach(groups, name) if not x.endswith(self.DEAD)}       # noqa: E731
                both = lambda names: set(names) | {n + "·B" for n in names if theirs}       # noqa: E731
                self.assertEqual(real("Claude"), both(home if "jiakuan" in rel else set(OnAirport.NAMES) - {"香港 01", "英国 01"}), rel)
                self.assertEqual(real("PayPal"), both(["美国 10 家宽"]), rel)
                self.assertEqual(real("OpenAI"), both(set(OnAirport.NAMES) - {"香港 01"}), rel)
                self.assertEqual(real("国外默认"), both(OnAirport.NAMES), rel)

    def test_no_link_in_the_public_file(self):
        for rel in self.FILES:
            t = outputs()[rel]
            self.assertEqual(re.findall(r"https?://[^/\s'\"]+", t.split("\nmode:", 1)[0].split("\nproxy-providers:", 1)[1]),
                             ["http://example.com", "http://www.gstatic.com", "http://example.com", "http://example\\.com"], rel)

    def test_verify_catches(self):
        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        fake = "url: http://example.com/backup-airport.yaml"
        for rel, twin in self.FILES.items():
            self.assertEqual(verify.check_stash_on_airport(outputs()[rel], outputs()[twin], True), [], rel)
            for what, change, words in (
                    ("公开的覆写里带着链接", swap(fake, "url: https://x/sub"), "假地址"),
                    ("地址直接引用参数，脚本接不到", swap(fake, "url: '${args.backup_url}'"), "假地址"),
                    ("脚本接的是别的地址", swap("match: '^http://example", "match: '^http://sub"), "假地址"),
                    ("没让 HTTP 引擎处理", swap("- 'example.com:80'", "- 'example.com:443'"), "假地址"),
                    ("链接有默认值", swap("title: 备用机场的订阅链接\n", "title: 备用机场的订阅链接\n    default: https://x/sub\n"), "必填的参数"),
                    ("名字可以空着", swap("default: 备用\n    required: true\n", "default: 备用\n"), "必填的参数"),
                    ("DNS 的默认值不是普通的国内 DNS", lambda t: swap("default: 223.5.5.5\n", "default: 1.1.1.1\n")(
                        swap('const usual = "223.5.5.5"', 'const usual = "1.1.1.1"')(t)), "backup_dns 的默认值应该是"),
                    ("脚本认的默认值和参数的不一样", swap('const usual = "223.5.5.5"', 'const usual = "119.29.29.29"'), "默认值"),
                    ("填的 DNS 没交给脚本", swap(',"dns":${args.backup_dns|json}', ""), "改名的脚本"),
                    ("参数没写成带引号的文字", swap("${args.backup_name|json}", "${args.backup_name}"), "改名的脚本"),
                    ("脚本改从网上下", swap("  备用机场改名:\n    interval: 86400\n", "  备用机场改名:\n    url: https://x/a.js\n    interval: 86400\n"), "改名的脚本"),
                    ("节点没写存在哪里，重新打开时链接关着就没了", swap("    path: ./providers/backup-airport.yaml\n", ""), "这一个订阅"),
                    ("存到 Stash 管不到的地方", swap("path: ./providers/backup-airport.yaml", "path: ../backup-airport.yaml"), "这一个订阅"),
                    ("域名没写存在哪里", swap("    path: ./rules/backup-airport-domains.txt\n", ""), "只该加一个规则集"),
                    ("备用机场的节点域名不单独指定", swap("    'rule-set:backup-airport-domains': '${args.backup_dns}'\n", ""), "nameserver-policy"),
                    ("域名的清单从别处下", swap("url: http://example.com/backup-airport-domains.txt", "url: https://x/list.txt"), "只该加一个规则集"),
                    ("多加一个订阅", swap("proxy-providers:\n", "proxy-providers:\n  别的:\n    url: https://x/sub\n"), "这一个订阅"),
                    ("组只收主机场的", swap("    include-all: true\n", "    include-all-proxies: true\n"), "和同一版的完整配置不同"),
                    ("改了机场的 DNS", swap("  ipv6: false\n", "  ipv6: false\n  nameserver: [223.5.5.5]\n"), "dns")):
                got = verify.check_stash_on_airport(change(outputs()[rel]), outputs()[twin], True)
                self.assertTrue(any(words in p for p in got), f"{rel} {what}：{got[:3]}")
            got = verify.check_outputs({rel: swap(fake, "url: https://x/sub")(outputs()[rel]), twin: outputs()[twin]})
            self.assertTrue(any(p.startswith(rel) and "假地址" in p for p in got), rel)


if __name__ == "__main__":
    unittest.main()
