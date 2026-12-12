"""连接记录分析工具（tools/check_connections.py）：解析 mihomo 的日志 / 连接快照，并对照统一源分类。"""
import json
import os
import sys
import tempfile
import unittest

from helpers import ROOT, emulate, load_yaml, model_and_plan, route

sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_connections as cc  # noqa: E402

LOG_LINES = [
    # /logs 接口的 JSON 行（mihomo v1.19.31 tunnel.go 的写法：match 规则(内容) using 组[节点]）
    {"type": "info", "payload": "[TCP] 127.0.0.1:50001 --> chatgpt.com:443 match DomainSuffix(chatgpt.com) using OpenAI[🇯🇵 日本 01 [IEPL]]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50002 --> robinfrontend-pa.googleapis.com:443 match DomainSuffix(googleapis.com) using Google[日本 01]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50003 --> api.newservice.example:443 match Match using 国外默认[日本 01]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50004 --> tracker.example:443 match GeoSite(category-ads-all) using 广告拦截[REJECT]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50005 --> hulu.playback.edge.bamgrid.com:443 match GeoSite(category-ads-all) using 广告拦截[REJECT]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50006 --> www.gov.cn:443 match GeoSite(cn) using 国内直连[DIRECT]"},
    {"type": "info", "payload": "[UDP] 127.0.0.1:50007 --> 91.108.56.100:443 match IPCIDR(91.108.56.0/22) using Telegram[日本 01]"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50008 --> nas.lan:5000 match DomainSuffix(lan) using DIRECT"},
    {"type": "info", "payload": "[TCP] 127.0.0.1:50009 --> api.newservice.example:443 match Match using 国外默认[日本 02]"},
    {"type": "warning", "payload": "[TCP] dial 国外默认 (match Match/) 127.0.0.1:50010 --> x.example:443 error: timeout"},
]
# 从 Clash Verge Rev“日志”页面复制的文本（前面带时间和级别）
TEXT_LINES = [
    "2026-09-25 20:00:01 INFO [TCP] 127.0.0.1:50123 --> api.anthropic.com:443 match DomainSuffix(anthropic.com) using Claude[日本 02]",
    "这一行不是连接日志",
]
CONNECTIONS = {"downloadTotal": 1, "uploadTotal": 1, "memory": 0, "connections": [{
    "id": "x", "upload": 1, "download": 1, "start": "2026-09-25T12:00:00Z", "rule": "DomainSuffix", "rulePayload": "netflix.com",
    "metadata": {"network": "tcp", "type": "Tun", "host": "www.netflix.com", "process": "chrome.exe",
                 "destinationIP": "198.18.0.9", "destinationPort": "443"},
    # chains：第一项是节点，最后一项是规则指向的组
    "chains": ["美国 03", "美国·手动", "美国·手动优先", "美国", "Netflix"],
}]}


def _write(tmp, name, text):
    p = os.path.join(tmp, name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


class ConnectionLogTool(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        cls.files = [
            _write(cls.tmp, "netflix.jsonl", "\n".join(json.dumps(x, ensure_ascii=False) for x in LOG_LINES) + "\n"),
            _write(cls.tmp, "verge.txt", "\n".join(TEXT_LINES) + "\n"),
            _write(cls.tmp, "connections.json", json.dumps(CONNECTIONS, ensure_ascii=False)),
        ]
        cls.m, cls.plan = model_and_plan()
        cls.records = cc.read_records(cls.files)
        cls.result = cc.analyze(cls.records, cls.m, cls.plan, "netflix")

    def cat(self, host):
        for k, items in self.result["by_cat"].items():
            for x in items:
                if x["host"] == host:
                    return k
        return None

    def test_parsing(self):
        hosts = [r.host for r in self.records]
        # 9 条匹配日志 + 1 条拨号失败（第 33 轮起也读，单独记成拨号失败）+ 1 行复制文本 + 1 个连接快照；杂行被忽略
        self.assertEqual(len(self.records), 12)
        dial = [r for r in self.records if r.kind == "dial_error"]
        self.assertEqual([(r.host, r.rule, r.group, r.net) for r in dial], [("x.example", "Match", "国外默认", "TCP")])
        self.assertIn("91.108.56.100", hosts)
        first = self.records[0]
        self.assertEqual((first.rule, first.payload, first.group, first.node),
                         ("DomainSuffix", "chatgpt.com", "OpenAI", "🇯🇵 日本 01 [IEPL]"))
        conn = [r for r in self.records if r.host == "www.netflix.com"][0]
        self.assertEqual((conn.group, conn.node, conn.process), ("Netflix", "美国 03", "chrome.exe"))
        lan = [r for r in self.records if r.host == "nas.lan"][0]
        self.assertEqual((lan.group, lan.node), ("DIRECT", "DIRECT"))

    def test_classification(self):
        self.assertEqual(self.cat("chatgpt.com"), "ok")
        self.assertEqual(self.cat("api.anthropic.com"), "ok")
        self.assertEqual(self.cat("www.netflix.com"), "ok")
        self.assertEqual(self.cat("91.108.56.100"), "ok")
        self.assertEqual(self.cat("nas.lan"), "ok")
        self.assertEqual(self.cat("robinfrontend-pa.googleapis.com"), "mismatch")      # 统一源应进 Google AI
        self.assertEqual(self.cat("api.newservice.example"), "fallback_foreign")
        self.assertEqual(self.cat("tracker.example"), "ads_upstream")
        self.assertEqual(self.cat("hulu.playback.edge.bamgrid.com"), "ads_over_product")
        self.assertEqual(self.cat("www.gov.cn"), "fallback_cn")          # 国内常用网站清单（cn_common）以外的国内主机
        merged = [x for x in self.result["by_cat"]["fallback_foreign"] if x["host"] == "api.newservice.example"][0]
        self.assertEqual(merged["count"], 2)
        self.assertEqual(merged["nodes"], {"日本 01", "日本 02"})

    def test_report_and_exit_code(self):
        report = cc.render(self.result, self.m, self.files)
        self.assertIn("与统一源不一致", report)
        self.assertIn("Netflix（本次测试对象）", report)
        self.assertNotIn("127.0.0.1", report)             # 报告不含来源地址
        out = os.path.join(self.tmp, "report.md")
        self.assertEqual(cc.main(["--service", "netflix", "--out", out] + self.files), 1)   # 有不一致 → 1
        ok_file = _write(self.tmp, "ok.jsonl", json.dumps(LOG_LINES[0], ensure_ascii=False) + "\n")
        self.assertEqual(cc.main(["--out", out, ok_file]), 0)

    def test_udp_rejected_by_guard_is_its_own_category(self):
        """2026-12-08 起 mihomo 配置的 UDP 守卫：组里选中的节点不能转发 UDP 时，UDP 被紧跟的守卫或最后的 MATCH,REJECT 拒绝。
        日志的写法取自官方 mihomo v1.19.31 的实测（handoff/notes/r22_draft4/logs/udp-dist-probe.log）。
        这是按设计拒绝，不算“与统一源不一致”，也不让退出码变成 1；报告里单独列出，写明应进的组。"""
        lines = [
            {"type": "info", "payload": "[UDP] 127.0.0.1:50011 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT"},
            {"type": "info", "payload": "[UDP] 127.0.0.1:50012 --> 203.0.113.10:443 match Match using REJECT"},
            {"type": "info", "payload": "[UDP] 127.0.0.1:50013 --> 91.108.4.1:443 match AND(((Network,udp) && (IPCIDR,91.108.4.0/22))) using REJECT"},
        ]
        p = _write(self.tmp, "udp.jsonl", "\n".join(json.dumps(x, ensure_ascii=False) for x in lines) + "\n")
        recs = cc.read_records([p])
        self.assertEqual([(r.net, r.rule, r.group) for r in recs], [("UDP", "AND", "REJECT"), ("UDP", "Match", "REJECT"),
                                                                     ("UDP", "AND", "REJECT")])
        res = cc.analyze(recs, self.m, self.plan)
        self.assertEqual({k: [x["host"] for x in v] for k, v in res["by_cat"].items()},
                         {"udp_rejected": ["203.0.113.10", "91.108.4.1", "claude.ai"]})
        claude = [x for x in res["by_cat"]["udp_rejected"] if x["host"] == "claude.ai"][0]
        self.assertEqual(claude["expected"], "Claude")
        report = cc.render(res, self.m, [p])
        self.assertIn("UDP 被拒绝（组里选中的节点不能转发 UDP）：3 行，3 个主机，3 条记录", report)
        self.assertIn("| `claude.ai` | Claude | [UDP] AND(", report)
        self.assertIn("| `203.0.113.10` | （没有专门规则：由 GeoSite / GeoIP / Match 兜底） | [UDP] Match |", report)
        self.assertEqual(cc.main(["--out", os.path.join(self.tmp, "udp.md"), p]), 0)
        # TCP 的 Match → REJECT 不是守卫（只有 UDP 的才是）；AND 但不是 UDP 守卫的也不算
        tcp = cc.Record("x.example", "Match", "", "REJECT", "REJECT", net="TCP")
        other = cc.Record("x.example", "AND", "((Network,tcp) && (DomainSuffix,x.example))", "REJECT", "REJECT", net="UDP")
        self.assertFalse(cc.is_udp_rejected(tcp))
        self.assertFalse(cc.is_udp_rejected(other))

    # 第 32 轮 R03 的反例（GPT 审核第四份送审稿时手写的日志；这里照它的六种写法，主机都是 claude.ai，应进 Claude）
    R03 = {
        "guard_ok": "[UDP] 127.0.0.1:50021 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT",
        "guard_other": "[UDP] 127.0.0.1:50022 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,google.com))) using REJECT",
        "udp_match": "[UDP] 127.0.0.1:50023 --> claude.ai:443 match Match using REJECT",
        "tcp_match": "[TCP] 127.0.0.1:50024 --> claude.ai:443 match Match using REJECT",
        "claude_direct": "[TCP] 127.0.0.1:50025 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[DIRECT]",
        "foreign_direct": "[TCP] 127.0.0.1:50026 --> new.example:443 match Match using 国外默认[DIRECT]",
        "fallback_guard": "[UDP] 127.0.0.1:50027 --> new.example:443 match AND(((Network,udp) && (GeoSite,geolocation-!cn))) using REJECT",
    }

    def _run(self, keys, name):
        p = _write(self.tmp, name, "\n".join(self.R03[k] for k in keys) + "\n")
        recs = cc.read_records([p])
        res = cc.analyze(recs, self.m, self.plan, facts=self.facts)
        cats = sorted((k, x["host"], x["net"], x["count"]) for k, v in res["by_cat"].items() for x in v)
        return cats, cc.main(["--out", os.path.join(self.tmp, name + ".md"), p])

    @classmethod
    def facts_once(cls):
        if not hasattr(cls, "_facts"):
            cls._facts = cc.ConfigFacts(cls.m, cls.plan)
        return cls._facts

    @property
    def facts(self):
        return self.facts_once()

    def test_guard_is_checked_against_the_rule_it_follows(self):
        """第 32 轮 R03：以前只看日志像不像守卫。拒绝 claude.ai 的是 google.com 那条规则的守卫、或者一路落到最后的
        MATCH,REJECT，都算“按设计拒绝”、退出码 0。现在按生成的配置核对：守卫得紧跟在它该进的组那条规则后面。"""
        for keys, want, code in ((["guard_ok"], "udp_rejected", 0), (["guard_other"], "udp_wrong_stage", 1),
                                 (["udp_match"], "udp_wrong_stage", 1), (["tcp_match"], "mismatch", 1),
                                 (["fallback_guard"], "udp_rejected", 0)):
            cats, rc = self._run(keys, "r03-" + keys[0])
            self.assertEqual([c[0] for c in cats], [want], keys)
            self.assertEqual(rc, code, keys)
        self.assertEqual(self.facts.guard_groups("((Network,udp) && (DomainSuffix,claude.ai))"), {"Claude"})
        self.assertEqual(self.facts.guard_groups("((Network,udp) && (DomainSuffix,no-such-rule.example))"), set())

    def test_same_records_in_any_order_give_the_same_result(self):
        """第 32 轮 R03：同样两条记录（UDP、TCP 都落到 Match → REJECT），先 UDP 后 TCP 退出码 0，先 TCP 后 UDP 退出码 1。
        现在逐条判、再按结论汇总，顺序不影响结论和退出码。"""
        keys = list(self.R03)
        a = self._run(keys, "r03-order-a")
        b = self._run(list(reversed(keys)), "r03-order-b")
        self.assertEqual(a, b)
        c = self._run(["udp_match", "tcp_match"], "r03-order-c")
        d = self._run(["tcp_match", "udp_match"], "r03-order-d")
        self.assertEqual(c, d)
        self.assertEqual(c[1], 1)
        self.assertEqual(sorted(x[0] for x in c[0]), ["mismatch", "udp_wrong_stage"])

    def test_direct_at_the_end_is_not_passed_on_the_group_name(self):
        """第 32 轮 R03：规则进 Claude、最后是 DIRECT，以前按组名算“符合”。Claude 的菜单里有 DIRECT（最后一项），
        单独列出来让人确认是不是自己选的（不算错）；“国外默认”顺着成员选不到 DIRECT，最后却是 DIRECT，说明配置被改过，退出码 1。
        第 33 轮 F03：“待确认”不能算符合，退出码从 0 改成 3。"""
        cats, rc = self._run(["claude_direct"], "r03-direct-a")
        self.assertEqual([c[0] for c in cats], ["direct_selected"])
        self.assertEqual(rc, 3)
        cats, rc = self._run(["foreign_direct"], "r03-direct-b")
        self.assertEqual([c[0] for c in cats], ["direct_unexpected"])
        self.assertEqual(rc, 1)
        self.assertIn("Claude", self.facts.direct)
        self.assertNotIn("国外默认", self.facts.direct)
        self.assertIn("国内直连", self.facts.direct_default)

    def test_connection_snapshot_keeps_the_network(self):
        """第 32 轮 R03：/connections 的记录以前没留 TCP / UDP。"""
        conn = [r for r in self.records if r.host == "www.netflix.com"][0]
        self.assertEqual(conn.net, "TCP")

    def test_expectation_agrees_with_generated_mihomo_config(self):
        """用模拟器按生成的 mihomo 配置路由 cases.yaml 的全部主机，把结果当作日志喂给工具：
        凡是统一源有专门规则的主机，工具都应判定为“符合统一源”。"""
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"), ads_on=True)
        exp = cc.Expectation(self.plan)
        bad = []
        for case in load_yaml("cases.yaml")["cases"]:
            host = case.get("host") or case.get("ip")
            got = route("mihomo-profile", emulate.Conn(host=case.get("host"), ip=case.get("ip")), fx)
            e = exp.target(host)
            if e is None:
                continue
            if got == "广告拦截" and e != "广告拦截":
                # 只有上游广告集合会把产品规则里的主机拦掉（自有拦截条目会让统一源的预期本身就是“广告拦截”）
                rec, want = cc.Record(host, "GeoSite", "category-ads-all", got, "REJECT"), "ads_over_product"
            else:
                # 第 33 轮起先核对规则条件对不对得上主机：这里照主机本身写一条对得上的规则
                rule = ("IPCIDR", host + "/32") if case.get("ip") else ("DomainSuffix", host)
                rec, want = cc.Record(host, *rule, got, "节点"), "ok"
            if cc.classify(rec, e) != want:
                bad.append(f"{host}: 统一源 {e}，配置 {got}")
        self.assertFalse(bad, "\n".join(bad))


    # ---- 第 33 轮（GPT 审核第五份送审稿 F02–F04）的反例 ----
    def _lines(self, name, lines, *extra):
        p = _write(self.tmp, name, "\n".join(lines) + "\n")
        recs, stats = cc.read_all([p])
        res = cc.analyze(recs, self.m, self.plan, facts=self.facts, stats=stats)
        cats = sorted((k, x["host"], x["net"], x["count"]) for k, v in res["by_cat"].items() for x in v)
        return recs, stats, res, cats, cc.main(["--out", os.path.join(self.tmp, name + ".md"), *extra, p])

    def test_source_detail_with_spaces_is_read(self):
        """F02：来源一栏带进程名和 uid（v1.19.31 SourceDetail：“地址:端口(进程, uid=1)”，中间有空格）。以前按空格切，
        这种行整行读不出来、又不报：同一主机一条正确的 TCP 加一条错落 Match、实际 DIRECT 的 UDP，只剩 TCP，判“符合”。"""
        tcp = "[TCP] 127.0.0.1:50101(Google Chrome, uid=501) --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[日本 01]"
        udp = "[UDP] 127.0.0.1:50102(Google Chrome Helper, uid=501) --> claude.ai:443 match Match using 国外默认[DIRECT]"
        for order in ((tcp, udp), (udp, tcp)):
            recs, stats, res, cats, rc = self._lines("f02", list(order))
            self.assertEqual(len(recs), 2)
            self.assertEqual(stats["unparsed"], 0)
            self.assertEqual(sorted(c[0] for c in cats), ["mismatch", "ok"])
            self.assertEqual(rc, 1)
        inner = "[TCP] mihomo --> api.anthropic.com:443 match DomainSuffix(anthropic.com) using Claude[日本 01]"
        self.assertEqual(cc.parse_log_line(inner).host, "api.anthropic.com")

    def test_unreadable_candidate_lines_are_counted(self):
        """F02：像连接记录却读不出来的行要计数，有一行就不能判“符合”（退出码 3），报告里写出行数、不写内容。"""
        good = "[TCP] 127.0.0.1:50103 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[日本 01]"
        odd = "[UDP] 127.0.0.1:50104 --> claude.ai:443 某个 App 自己的格式"
        recs, stats, res, cats, rc = self._lines("f02-odd", [good, odd, "无关的一行"])
        self.assertEqual((stats["candidates"], stats["parsed"], stats["unparsed"]), (2, 1, 1))
        self.assertEqual([c[0] for c in cats], ["ok"])
        self.assertEqual(rc, 3)
        report = cc.render(res, self.m, ["f02-odd"])
        self.assertIn("读不出来 1 行", report)
        self.assertNotIn("某个 App", report)
        self.assertNotIn("50104", report)

    def test_dial_errors_are_checked_but_not_forwarded(self):
        """F02：拨号失败的警告单独记：交给了哪个组照样核对（组错了不通过），组对了记“拨号失败”，不算转发成功。"""
        ok = "[UDP] dial Claude (match DomainSuffix/claude.ai) 127.0.0.1:50105(chrome, uid=1) --> claude.ai:443 error: refused"
        bad = "[UDP] dial Google (match DomainSuffix/claude.ai) 127.0.0.1:50106 --> claude.ai:443 error: refused"
        guard = "[UDP] dial Claude (match AND/((Network,udp) && (DomainSuffix,claude.ai))) 127.0.0.1:50107 --> claude.ai:443 error: x"
        recs, stats, res, cats, rc = self._lines("f02-dial", [ok])
        self.assertEqual([(c[0], c[2]) for c in cats], [("dial_failed", "UDP")])
        self.assertEqual(stats["dial_errors"], 1)
        self.assertEqual(rc, 0)
        recs, stats, res, cats, rc = self._lines("f02-dial-bad", [bad])
        self.assertEqual([c[0] for c in cats], ["mismatch"])
        self.assertEqual(rc, 1)
        self.assertEqual(cc.parse_log_line(guard).payload, "((Network,udp) && (DomainSuffix,claude.ai))")

    def test_group_is_checked_before_direct_and_reject(self):
        """F03 的前三行：Claude 的域名实际 Google[DIRECT]，以前先归到“选中的是直连”、退出码 0，现在先比组：不通过；
        Claude[DIRECT] 待确认（退出码 3）；Claude[REJECT] 以前算符合，现在是“组里最后是 REJECT”，证据不足（退出码 3）。
        广告拦截组最后是 REJECT 照旧是正常的。"""
        line = "[TCP] 127.0.0.1:50110 --> claude.ai:443 match DomainSuffix(claude.ai) using {}"
        for chain, want, code in (("Google[DIRECT]", "mismatch", 1), ("Claude[DIRECT]", "direct_selected", 3),
                                  ("Claude[REJECT]", "group_reject", 3), ("Claude[日本 01]", "ok", 0)):
            recs, stats, res, cats, rc = self._lines("f03-" + chain[:6], [line.format(chain)])
            self.assertEqual([c[0] for c in cats], [want], chain)
            self.assertEqual(rc, code, chain)
        ads = "[TCP] 127.0.0.1:50111 --> tracker.example:443 match GeoSite(category-ads-all) using 广告拦截[REJECT]"
        self.assertEqual([c[0] for c in self._lines("f03-ads", [ads])[3]], ["ads_upstream"])
        self.assertIn("广告拦截", self.facts.reject_ok)
        self.assertNotIn("Claude", self.facts.reject_ok)

    def test_rule_condition_must_match_the_host(self):
        """F03 第 4、5 行：claude.ai 被 anthropic.com 那条的守卫拒绝（两条都属于 Claude，条件却不是同一条），以前算“按设计拒绝”；
        claude.ai 命中 DomainSuffix(google.com)、组却是 Claude，以前算符合。日志里没有嗅探到的名字时：前者证据不足，
        后者按规则内容推出的组（Google）和实际的组不同，不通过。连接快照里有嗅探信息：对不上就是不通过。"""
        guard = "[UDP] 127.0.0.1:50112 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,anthropic.com))) using REJECT"
        recs, stats, res, cats, rc = self._lines("f03-guard", [guard])
        self.assertEqual([c[0] for c in cats], ["condition_unverified"])
        self.assertEqual(rc, 3)
        rule = "[TCP] 127.0.0.1:50113 --> claude.ai:443 match DomainSuffix(google.com) using Claude[日本 01]"
        recs, stats, res, cats, rc = self._lines("f03-rule", [rule])
        self.assertEqual([c[0] for c in cats], ["mismatch"])
        self.assertEqual(rc, 1)
        snap = {"connections": [{"rule": "DomainSuffix", "rulePayload": "google.com", "chains": ["日本 01", "Claude"],
                                 "metadata": {"network": "tcp", "host": "claude.ai", "sniffHost": ""}}]}
        p = _write(self.tmp, "f03-snap.json", json.dumps(snap))
        self.assertEqual(cc.main(["--out", os.path.join(self.tmp, "f03-snap.md"), p]), 1)
        rec = cc.read_records([p])[0]
        self.assertEqual(cc.classify(rec, "Claude", self.facts), "condition_mismatch")

    def test_sniff_host_is_what_rules_match(self):
        """F04：规则按嗅探到的名字（sniffHost）匹配（v1.19.31 RuleHost）。host 是 Google、sniffHost 是 Claude、走 Claude：
        以前按 host 判“不一致”；两个名字对调、仍走 Claude：以前判“符合”。现在都按 sniffHost 判。"""
        def snap(host, sniff):
            return {"connections": [{"rule": "DomainSuffix", "rulePayload": "claude.ai", "chains": ["日本 01", "Claude"],
                                     "metadata": {"network": "tcp", "host": host, "sniffHost": sniff}}]}
        a = cc.parse_connections(snap("www.google.com", "claude.ai"))[0]
        b = cc.parse_connections(snap("claude.ai", "www.google.com"))[0]
        exp = cc.Expectation(self.plan)
        self.assertEqual((a.rule_host, cc.classify(a, exp.target(a.rule_host), self.facts)), ("claude.ai", "ok"))
        self.assertEqual(cc.classify(b, exp.target(b.rule_host), self.facts), "condition_mismatch")

    def test_payload_case_follows_the_kernel(self):
        """F04：内核把 GeoIP、GeoSite、域名类的内容改成小写（v1.19.31 NewGEOIP 的 strings.ToLower），日志里是 GeoIP,cn；
        以前按配置原样（GEOIP,CN）找守卫，找不到，判“命中了统一源里没有的规则”。"""
        self.assertTrue(self.facts.guard_groups("((Network,udp) && (GeoIP,cn))"))
        line = "[UDP] 127.0.0.1:50114 --> 203.0.113.20:443 match AND(((Network,udp) && (GeoIP,cn))) using REJECT"
        self.assertEqual([c[0] for c in self._lines("f04-geoip", [line])[3]], ["udp_rejected"])
        self.assertTrue(cc.condition_matches("DomainSuffix", "Claude.AI", "api.claude.ai"))
        self.assertTrue(cc.condition_matches("IPCIDR", "91.108.4.1/22", "91.108.5.9"))
        self.assertIsNone(cc.condition_matches("IPCIDR", "91.108.4.0/22", "telegram.org"))

    def test_rows_and_hosts_are_counted_separately(self):
        """F03 末尾：同一主机各有一条 TCP、UDP 时，以前报告同时写“1 个不同主机”和“符合 2 个主机”。分桶写行数，主机另去重。"""
        tcp = "[TCP] 127.0.0.1:50115 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[日本 01]"
        udp = "[UDP] 127.0.0.1:50116 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[日本 01]"
        recs, stats, res, cats, rc = self._lines("f03-count", [tcp, udp, tcp])
        report = cc.render(res, self.m, ["f03-count"])
        self.assertIn("符合统一源：2 行，1 个主机，3 条记录", report)
        self.assertIn("| Claude | 1 | 3 |", report)

    def test_step_modes(self):
        """F03、F05：docs/09 第 0c 节第 1、2 步的判定（不通过 / 证据不足 / 未取样 / 符合本步）。"""
        site = "[UDP] 127.0.0.1:50120 --> cloudflare-quic.com:443 match Match using {}"
        tcp_only = "[TCP] 127.0.0.1:50121 --> cloudflare-quic.com:443 match Match using 国外默认[日本 01]"
        cases = [
            (1, [tcp_only], "未取样", 3),
            (1, [site.format("国外默认[日本 01]")], "符合本步", 0),
            (1, ["[UDP] 127.0.0.1:50122 --> cloudflare-quic.com:443 match Match using REJECT"], "符合本步", 0),
            (1, [site.format("国外默认[DIRECT]")], "不通过", 1),
            (1, [site.format("国外默认")], "证据不足", 3),                        # 只见组名
            (1, [site.format("国外默认[日本 01]"), "[UDP] 127.0.0.1:50123 --> cloudflare-quic.com:443 ???"], "证据不足", 3),
            (2, ["[UDP] 127.0.0.1:50124 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[美国 01]"], "符合本步", 0),
            (2, ["[UDP] 127.0.0.1:50125 --> claude.ai:443 match Match using REJECT"], "不通过", 1),
            (2, ["[UDP] 127.0.0.1:50126 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[DIRECT]"], "不通过", 1),
            (2, ["[UDP] 127.0.0.1:50127 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT"],
             "符合本步", 0),
            (2, [site.format("国外默认[日本 01]")], "未取样", 3),
        ]
        for i, (step, lines, want, code) in enumerate(cases):
            p = _write(self.tmp, f"step-{i}.log", "\n".join(lines) + "\n")
            recs, stats = cc.read_all([p])
            res = cc.analyze(recs, self.m, self.plan, facts=self.facts, stats=stats, step=step)
            self.assertEqual(res["step_verdict"][0], want, (step, lines))
            self.assertEqual(cc.exit_code(res), code, (step, lines))
            self.assertIn(f"第 {step} 步：**{want}**", cc.render(res, self.m, [p]))

    @unittest.skipUnless(os.name == "posix", "权限位只在 macOS / Linux 上有意义")
    def test_report_file_is_private(self):
        """F11：--out 的报告里有访问过的网站和节点名，只让自己能读；文件原来就在、权限更宽时也改成 600。"""
        out = os.path.join(self.tmp, "private-report.md")
        with open(out, "w") as f:
            f.write("old")
        os.chmod(out, 0o644)
        p = _write(self.tmp, "f11.log", self.R03["guard_ok"] + "\n")
        cc.main(["--out", out, p])
        self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
