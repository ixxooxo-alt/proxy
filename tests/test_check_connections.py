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

    def test_rules_by_process_and_port(self):
        """2026-12-22 起的两种规则不看网址：Claude 的程序去哪里都进 Claude 组（百度也是），连别的 DNS 服务器的 53 端口被拒绝。
        都是按设计，单独列出；规则不在这一版配置里、交给了别的组、最后是直连的，照样不通过。日志的写法取自 v1.19.31 的 RuleType.String。"""
        ok = ["[TCP] 127.0.0.1:50031(claude) --> www.baidu.com:443 match ProcessNameRegex(^claude) using Claude[新加坡 12 家宽]",
              r"[TCP] 127.0.0.1:50032 --> example.org:443 match ProcessPathRegex(/Claude\.app/) using Claude[新加坡 12 家宽]",
              "[TCP] 127.0.0.1:50033 --> 223.5.5.5:53 match DstPort(53) using REJECT",
              "[UDP] 127.0.0.1:50034(claude) --> www.baidu.com:443 match AND(((Network,udp) && (ProcessNameRegex,^claude))) using REJECT",
              "[TCP] dial Claude (match ProcessNameRegex/^claude) 127.0.0.1:50035(claude) --> example.org:443 error: timeout"]
        bad = ["[TCP] 127.0.0.1:50036 --> www.baidu.com:443 match ProcessName(curl) using Claude[新加坡 12 家宽]",
               "[TCP] 127.0.0.1:50037 --> example.org:443 match ProcessNameRegex(^claude) using 国外默认[香港 01]",
               "[TCP] 127.0.0.1:50038 --> example.org:443 match DstPort(853) using REJECT",
               "[TCP] 127.0.0.1:50039 --> example.org:443 match ProcessNameRegex(^claude) using Claude[DIRECT]"]
        got = {}
        for name, lines in (("proc-ok", ok), ("proc-bad", bad)):
            p = _write(self.tmp, name, "\n".join(lines) + "\n")
            recs = cc.read_records([p])
            self.assertEqual(len(recs), len(lines))
            exp = cc.Expectation(self.plan)
            got[name] = [cc.classify(r, exp.target(r.rule_host), self.facts, exp) for r in recs]
            got[name + "-rc"] = cc.main(["--out", os.path.join(self.tmp, name + ".md"), p])
        self.assertEqual(got, {"proc-ok": ["by_process", "by_process", "port_blocked", "udp_rejected", "dial_failed"], "proc-ok-rc": 0,
                               "proc-bad": ["unexpected_rule"] * 3 + ["direct_unexpected"], "proc-bad-rc": 1})

    # 第 32 轮 R03 的反例（GPT 审核第四份送审稿时手写的日志；这里照它的六种写法，主机都是 claude.ai，应进 Claude）
    R03 = {
        "guard_ok": "[UDP] 127.0.0.1:50021 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT",
        "guard_other": "[UDP] 127.0.0.1:50022 --> claude.ai:443 match AND(((Network,udp) && (DomainSuffix,google.com))) using REJECT",
        "udp_match": "[UDP] 127.0.0.1:50023 --> claude.ai:443 match Match using REJECT",
        "tcp_match": "[TCP] 127.0.0.1:50024 --> claude.ai:443 match Match using REJECT",
        "claude_direct": "[TCP] 127.0.0.1:50025 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[DIRECT]",
        # “菜单里有 DIRECT、选了它”用 Grok 举例（Claude 12-13 起、OpenAI 12-22 起没有 DIRECT，使用者定的）
        "grok_direct": "[TCP] 127.0.0.1:50028 --> grok.com:443 match DomainSuffix(grok.com) using Grok[DIRECT]",
        "openai_direct": "[TCP] 127.0.0.1:50029 --> chatgpt.com:443 match DomainSuffix(chatgpt.com) using OpenAI[DIRECT]",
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
        """第 32 轮 R03：规则进某个组、最后是 DIRECT，以前按组名算“符合”。菜单里有 DIRECT 的组（例如 Grok，最后一项），
        单独列出来让人确认是不是自己选的（不算错）；“国外默认”顺着成员选不到 DIRECT，最后却是 DIRECT，说明配置被改过，退出码 1。
        第 33 轮 F03：“待确认”不能算符合，退出码从 0 改成 3。
        Claude（2026-12-13 起）、OpenAI（12-22 起）没有 DIRECT（使用者定的，docs/00）：最后是 DIRECT 也是配置被改过，退出码 1。"""
        cats, rc = self._run(["grok_direct"], "r03-direct-a")
        self.assertEqual([c[0] for c in cats], ["direct_selected"])
        self.assertEqual(rc, 3)
        for key in ("foreign_direct", "claude_direct", "openai_direct"):
            cats, rc = self._run([key], "r03-direct-b-" + key)
            self.assertEqual([c[0] for c in cats], ["direct_unexpected"], key)
            self.assertEqual(rc, 1, key)
        self.assertIn("Grok", self.facts.direct)
        self.assertNotIn("Claude", self.facts.direct)
        self.assertNotIn("OpenAI", self.facts.direct)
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
        广告拦截组最后是 REJECT 照旧是正常的。2026-12-13 起 Claude 组没有 DIRECT（使用者定的）：Claude[DIRECT] 是配置被改过，不通过。"""
        line = "[TCP] 127.0.0.1:50110 --> claude.ai:443 match DomainSuffix(claude.ai) using {}"
        for chain, want, code in (("Google[DIRECT]", "mismatch", 1), ("Claude[DIRECT]", "direct_unexpected", 1),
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

    # ---- 第 34 轮（GPT 审核第六份送审稿 D6-01–D6-05、D6-07）的反例 ----
    def _step(self, step, recs, stats=None):
        res = cc.analyze(recs, self.m, self.plan, facts=self.facts, stats=stats or {}, step=step)
        return res["step_verdict"][0], cc.exit_code(res)

    def _step_lines(self, step, name, lines):
        p = _write(self.tmp, name, "\n".join(lines) + "\n")
        recs, stats = cc.read_all([p])
        return self._step(step, recs, stats)

    def test_step_direct_is_never_a_pass(self):
        """D6-01：第 1 步的网站 GeoIP(cn) → 国内直连[DIRECT]、上游广告集合 → DIRECT[DIRECT]，以前都是“符合本步”、退出码 0
        （排除法：这两类不在“不通过”的几类里）。最后是 DIRECT 的，这一步一律不通过。"""
        cn = "[UDP] 127.0.0.1:50130 --> cloudflare-quic.com:443 match GeoIP(cn) using 国内直连[DIRECT]"
        self.assertEqual(self._step_lines(1, "d601-cn.log", [cn]), ("不通过", 1))
        ads = cc.Record("cloudflare-quic.com", "GeoSite", "category-ads-all", "DIRECT", "DIRECT", net="UDP")
        self.assertEqual(self._step(1, [ads]), ("不通过", 1))
        claude_ads = cc.Record("claude.ai", "GeoSite", "category-ads-all", "广告拦截", "DIRECT", net="UDP")
        self.assertEqual(self._step(2, [claude_ads]), ("不通过", 1))
        # 广告拦截[REJECT] 不是直连，但也不是这一步要的正证据
        rej = cc.Record("cloudflare-quic.com", "GeoSite", "category-ads-all", "广告拦截", "REJECT", net="UDP")
        self.assertEqual(self._step(1, [rej]), ("证据不足", 3))

    def test_step_dial_errors_alone_do_not_pass(self):
        """D6-02：只有拨号失败（组是 DIRECT、或组是国外默认）以前都是“符合本步”。组是 DIRECT 的不通过；组对了、只有拨号失败的，
        证据不足；拨号失败加一条看得到节点的转发，照样符合本步（拨号失败不算证据，也不算反例）。"""
        direct = "[UDP] dial DIRECT (match Match/) 127.0.0.1:50131 --> cloudflare-quic.com:443 error: x"
        foreign = "[UDP] dial 国外默认 (match Match/) 127.0.0.1:50132 --> cloudflare-quic.com:443 error: x"
        good = "[UDP] 127.0.0.1:50133 --> cloudflare-quic.com:443 match Match using 国外默认[日本 01]"
        self.assertEqual(self._step_lines(1, "d602-a.log", [direct]), ("不通过", 1))
        self.assertEqual(self._step_lines(1, "d602-b.log", [foreign]), ("证据不足", 3))
        self.assertEqual(self._step_lines(1, "d602-c.log", [foreign, good]), ("符合本步", 0))

    def test_step_verdict_does_not_depend_on_order_or_borrowed_nodes(self):
        """D6-03：两条原来的目标相同、嗅探到的名字不同（claude.ai、google.com）的记录，以前按先后得到“不通过”或“未取样”；
        同一组一条只见组名、一条看得到节点，以前合并成一行，借了节点，算“符合本步”。"""
        def snap(sniff, chains=("日本 01", "国外默认")):
            return cc.Record("generic.invalid", "Match", "", chains[-1], chains[0], net="UDP", sniff_host=sniff, has_sniff=True)
        a, b = snap("claude.ai"), snap("google.com")
        self.assertEqual(self._step(2, [a, b]), self._step(2, [b, a]))
        self.assertEqual(self._step(2, [a, b])[1], 1)            # 嗅探到 claude.ai、规则却是 Match：配置对不上，一律不通过
        line = "[UDP] 127.0.0.1:50134 --> claude.ai:443 match DomainSuffix(claude.ai) using {}"
        only_group, with_node = line.format("Claude"), line.format("Claude[美国 01]")
        self.assertEqual(self._step_lines(2, "d603-a.log", [only_group]), ("证据不足", 3))
        for order in ((only_group, with_node), (with_node, only_group)):
            self.assertEqual(self._step_lines(2, "d603-b.log", list(order)), ("证据不足", 3))
        self.assertEqual(self._step_lines(2, "d603-c.log", [with_node, with_node]), ("符合本步", 0))
        # 混合好坏：一条符合加一条反例，不管先后都不通过
        bad = "[UDP] 127.0.0.1:50135 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[DIRECT]"
        for order in ((with_node, bad), (bad, with_node)):
            self.assertEqual(self._step_lines(2, "d603-d.log", list(order)), ("不通过", 1))

    def test_step2_only_claude_ai_and_full_chain(self):
        """第 36 轮 D8-04：第 2 步以前凡是交给 Claude 组的都算，Stripe 付款的 UDP 就能替 Claude 签“符合本步”；现在只认 claude.ai。
        D8-05：最后的出站是 REJECT-DROP、或者还是一个组的名字，不算看到了转发；/connections 的整条链留下来。
        D8-07：组名带空格（Apple AI）的拨号失败记录以前读不出来。"""
        stripe = "[UDP] 127.0.0.1:50140 --> js.stripe.com:443 match DomainSuffix(stripe.com) using Claude[美国 01]"
        self.assertEqual(self._step_lines(2, "d804.log", [stripe]), ("未取样", 3))
        ok = "[UDP] 127.0.0.1:50141 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[美国 01]"
        self.assertEqual(self._step_lines(2, "d804b.log", [ok, stripe]), ("符合本步", 0))
        for node in ("REJECT-DROP", "美国", "国外默认"):
            rec = cc.Record("claude.ai", "DomainSuffix", "claude.ai", "Claude", node, net="UDP")
            self.assertEqual(self._step(2, [rec]), ("证据不足", 3), node)
        conns = {"connections": [{"metadata": {"host": "claude.ai", "network": "udp"}, "rule": "DomainSuffix",
                                  "rulePayload": "claude.ai", "chains": ["美国 01", "美国", "Claude"]}]}
        rec = cc.parse_connections(conns)[0]
        self.assertEqual((rec.group, rec.node, rec.chain), ("Claude", "美国 01", ("Claude", "美国", "美国 01")))
        line = "[UDP] dial Apple AI (match DomainSuffix/apple-relay.apple.com) 127.0.0.1:50142 --> mask.icloud.com:443 error: x"
        rec = cc.parse_log_line(line)
        self.assertIsNotNone(rec)
        self.assertEqual((rec.group, rec.rule, rec.payload, rec.host), ("Apple AI", "DomainSuffix", "apple-relay.apple.com", "mask.icloud.com"))
        rec = cc.parse_log_line("[TCP] dial Hulu US (match Match/) 127.0.0.1:50143 --> x.example:443 error: x")
        self.assertEqual((rec.group, rec.rule), ("Hulu US", "Match"))

    def test_report_summary_has_no_hosts_or_nodes(self):
        """第 36 轮 D8-15：报告开头是可以发给别人的摘要，不写主机名、节点名、进程、文件名；细节在分隔线后面，标明不要整份转发。
        工具里的提示不再让人“把这份报告发回来”。"""
        line = "[UDP] 127.0.0.1:50150 --> claude.ai:443 match DomainSuffix(claude.ai) using Claude[美国 私人 07]"
        p = _write(self.tmp, "私人文件名-d815.log", line + "\n")
        recs, stats = cc.read_all([p])
        res = cc.analyze(recs, self.m, self.plan, facts=self.facts, stats=stats, step=2)
        text = cc.render(res, self.m, [p])
        head, sep, tail = text.partition("\n---\n")
        self.assertTrue(sep, text[:300])
        self.assertIn("可以发给别人的摘要", head)
        for secret in ("claude.ai", "美国 私人 07", "私人文件名", "127.0.0.1"):
            self.assertNotIn(secret, head, secret)
        self.assertIn("不要整份转发", tail)
        with open(os.path.join(ROOT, "tools", "check_connections.py"), encoding="utf-8") as f:
            self.assertNotIn("把这份报告发回来", f.read())

    def test_step_records_must_belong_to_the_step_and_rule_must_exist(self):
        """D6-04：原来的目标 claude.ai、嗅探到 google.com、按 Google 规则走 Google，以前第 2 步“符合本步”——借别的网站的记录通关；
        Match / DomainSuffix(ai) / GeoIP(zz) 交给 Claude，以前只看组名也算符合；第 1 步 GeoSite(不存在的集合) → 国外默认也算。
        现在：两个名字指向不同网站的算关联不明（证据不足）；配置里没有这条“类型 + 内容 + 组”的，不通过。"""
        borrowed = cc.Record("claude.ai", "DomainSuffix", "google.com", "Google", "日本 01", net="UDP",
                             sniff_host="google.com", has_sniff=True)
        self.assertEqual(self._step(2, [borrowed]), ("证据不足", 3))
        self.assertEqual(cc.step_relation(2, borrowed, cc.Expectation(self.plan)), "unclear")
        for rule, payload in (("Match", ""), ("DomainSuffix", "ai"), ("GeoIP", "zz")):
            rec = cc.Record("claude.ai", rule, payload, "Claude", "日本 01", net="UDP")
            self.assertEqual(cc.classify(rec, "Claude", self.facts), "unexpected_rule", rule)
            self.assertEqual(self._step(2, [rec]), ("不通过", 1), rule)
        fake = "[UDP] 127.0.0.1:50136 --> cloudflare-quic.com:443 match GeoSite(geolocation-nonexistent) using 国外默认[日本 01]"
        self.assertEqual(self._step_lines(1, "d604.log", [fake]), ("不通过", 1))
        # 原来的目标只是地址、嗅探到这一步的网站：属于这一步
        ip = cc.Record("203.0.113.30", "Match", "", "国外默认", "日本 01", net="UDP", sniff_host="cloudflare-quic.com", has_sniff=True)
        self.assertEqual(self._step(1, [ip]), ("符合本步", 0))
        self.assertTrue(self.facts.has_rule(cc.Record("x", "GeoIP", "CN", "国内直连", "")))       # 内容按内核规范化（小写）
        # Claude 的 IP 段规则、目标是名字、记录里没有地址：条件核对不了，组对了也只算证据不足
        net = sorted(p for k, p, g in self.facts.rules if k == "IPCIDR" and g == "Claude")[0]
        by_ip = cc.Record("claude.ai", "IPCIDR", net, "Claude", "日本 01", net="UDP")
        self.assertEqual(cc.classify(by_ip, "Claude", self.facts), "ok")
        self.assertEqual(self._step(2, [by_ip]), ("证据不足", 3))

    def test_bad_lines_and_snapshot_addresses(self):
        """D6-05：目标写成“[”开头、没有右括号的行，以前抛 ValueError，现在算读不出来的一行；一条连接也读不出来时退出码 2；
        连接快照里有名字也有目标地址时，IP 段规则按地址核对（以前只留名字，IP 段一律核对不了）。"""
        broken = "[UDP] 127.0.0.1:50137 --> [2001:db8::1:443 match Match using 国外默认[日本 01]"
        try:
            host = cc.parse_log_line(broken).host
        except ValueError as e:
            self.fail(f"坏行让工具抛了异常（应该算读不出来的一行）：{e}")
        self.assertEqual(host, "")
        p = _write(self.tmp, "d605.log", broken + "\n")
        recs, stats = cc.read_all([p])
        self.assertEqual((len(recs), stats["unparsed"]), (0, 1))
        self.assertEqual(cc.main([p]), 2)

        def snap(ip):
            return {"connections": [{"rule": "IPCIDR", "rulePayload": "91.108.4.0/22", "chains": ["日本 01", "Telegram"],
                                     "metadata": {"network": "tcp", "host": "telegram.example", "sniffHost": "",
                                                  "destinationIP": ip}}]}
        inside, outside = (cc.parse_connections(snap(ip))[0] for ip in ("91.108.5.9", "8.8.8.8"))
        self.assertEqual(inside.dst_ip, "91.108.5.9")
        self.assertEqual(cc.classify(inside, "Telegram", self.facts), "ok")
        self.assertEqual(cc.classify(outside, "Telegram", self.facts), "condition_mismatch")

    @unittest.skipUnless(os.name == "posix", "权限位只在 macOS / Linux 上有意义")
    def test_report_permissions_are_tightened_before_writing(self):
        """D6-07：文件原来就在、权限更宽时，以前写完才 chmod；写到一半出错，文件留着原来的权限。现在打开以后、写之前就收紧。"""
        from unittest import mock
        out = os.path.join(self.tmp, "d607.md")
        with open(out, "w") as f:
            f.write("old")
        os.chmod(out, 0o644)
        with mock.patch.object(cc.os, "fdopen", side_effect=OSError("写不进去")):
            with self.assertRaises(OSError):
                cc.write_private(out, "新的报告")
        self.assertEqual(os.stat(out).st_mode & 0o777, 0o600)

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
