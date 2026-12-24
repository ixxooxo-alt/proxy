"""统一源校验：故意写错的数据必须被拒绝（确认校验器真的在工作）。"""
import os
import shutil
import tempfile
import unittest

import yaml

from helpers import ROOT, model_and_plan
from generator.model import SourceError, build_plan, load


class BrokenSource:
    def __init__(self):
        self.dir = tempfile.mkdtemp()
        shutil.copytree(os.path.join(ROOT, "source"), os.path.join(self.dir, "source"))

    def edit(self, rel, fn):
        p = os.path.join(self.dir, "source", rel)
        with open(p, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        fn(data)
        with open(p, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)

    def load(self):
        m = load(self.dir)
        return m, build_plan(m)

    def close(self):
        shutil.rmtree(self.dir)


def add_rule(service_id, rule, file="services/streaming.yaml"):
    def fn(data):
        for s in data["services"]:
            if s["id"] == service_id:
                s["rules"].append(rule)
                return
        raise KeyError(service_id)
    return file, fn


class SourceValidation(unittest.TestCase):
    def assertRejected(self, rel, fn, needle):
        b = BrokenSource()
        try:
            b.edit(rel, fn)
            with self.assertRaises(SourceError) as cm:
                b.load()
            self.assertIn(needle, str(cm.exception))
        finally:
            b.close()

    def test_current_source_is_valid(self):
        m, p = model_and_plan()
        self.assertGreater(len(p.product), 300)

    def test_residual_group_cannot_steal_independent_service(self):
        self.assertRejected(*add_rule("dazn", {"suffix": "tv.apple.com", "ev": "maintainer"}), "剩余集合")

    def test_shared_cloud_root_rejected(self):
        self.assertRejected(*add_rule("netflix", {"suffix": "amazonaws.com", "ev": "maintainer"}), "共享云")

    def test_google_shared_root_not_for_ai(self):
        f, fn = add_rule("google_ai", {"suffix": "googleusercontent.com", "ev": "maintainer"}, "services/ai.yaml")
        self.assertRejected(f, fn, "Google 共享根域")

    def test_duplicate_rule_rejected(self):
        self.assertRejected(*add_rule("netflix", {"suffix": "youtube.com", "ev": "dlc"}), "规则重复")

    def test_unknown_evidence_rejected(self):
        self.assertRejected(*add_rule("netflix", {"suffix": "netflix.example", "ev": "nope"}), "未登记的证据")

    def test_keyword_rule_needs_justification(self):
        self.assertRejected(*add_rule("netflix", {"keyword": "netflix", "ev": "dlc"}), "关键词规则")

    def test_exception_target_conflict_rejected(self):
        def fn(data):
            data["exceptions"].append({"domain": "s2.youtube.com", "target": "国外默认", "ev": "maintainer"})
        b = BrokenSource()
        try:
            b.edit("adblock.yaml", fn)
            with self.assertRaises(SourceError) as cm:
                b.load()
            self.assertIn("产品规则归属是 YouTube", str(cm.exception))
        finally:
            b.close()

    def test_unmatched_exception_needs_target(self):
        def fn(data):
            data["exceptions"].append({"domain": "login.unknown.example", "ev": "maintainer"})
        b = BrokenSource()
        try:
            b.edit("adblock.yaml", fn)
            with self.assertRaises(SourceError) as cm:
                b.load()
            self.assertIn("必须写明 target", str(cm.exception))
        finally:
            b.close()

    def test_paypal_has_only_the_fixed_entry(self):
        def fn(data):
            for g in data["groups"]:
                if g["name"] == "PayPal":
                    g["options"].append("国外默认")
        self.assertRejected("groups.yaml", fn, "PayPal 组只能有")

    def test_front_groups_must_exist_once(self):
        """排在最前面的组（2026-12-24）：写了没有的组名、同一个写两次都报错，不然界面上会少一个或者重复一个。"""
        for bad in (["Claude", "ChatGPT"], ["Claude", "Claude"]):
            self.assertRejected("groups.yaml", lambda data: data.update(front=bad), "groups.yaml front 应是不重复的已有业务组")

    def test_group_member_must_be_region_or_entry(self):
        def fn(data):
            for g in data["groups"]:
                if g["name"] == "OpenAI":
                    g["options"] = ["Grok"]
        self.assertRejected("groups.yaml", fn, "不是地区入口")

    def test_unregistered_service_file_rejected(self):
        """services 目录里多一个没登记的服务文件：以前它改了规则源摘要、却不进模型（GPT 审核 r22 第二份送审稿 A09），现在报错。"""
        b = BrokenSource()
        try:
            with open(os.path.join(b.dir, "source", "services", "shared.yaml"), "w", encoding="utf-8") as f:
                f.write("services: []\n")
            with self.assertRaises(SourceError) as cm:
                b.load()
            self.assertIn("没登记的文件 ['shared.yaml']", str(cm.exception))
        finally:
            b.close()

    def test_domestic_group_as_member_must_stay_direct_only(self):
        """2026-12-06 起 Apple AI、Apple Push 把“国内直连”组当直连选项用（使用者要显示成“国内直连”）。它本身一旦能切到别处，
        选它就不再等于直连，生成器和核对工具“首选是国内直连 = 默认直连”的算法也会错：这时要报错。"""
        def fn(data):
            for g in data["groups"]:
                if g["name"] == "国内直连":
                    g["options"] = ["国外默认"]
        self.assertRejected("groups.yaml", fn, "不是只有 DIRECT 的固定直连组")

    def test_clients_must_be_known_families(self):
        def fn(data):
            for s in data["services"]:
                if s["id"] == "cn_common":
                    s["clients"] = ["mihomo", "clash"]
                    return
            raise KeyError("cn_common")
        self.assertRejected("services/misc.yaml", fn, "clients 只能写")

    def test_community_evidence_needs_upstream_mapping(self):
        # TELASA 在两个快照里都没有，服务没有登记 upstream；标成 dlc 必须被拒绝
        self.assertRejected(*add_rule("telasa", {"suffix": "telasa.example", "ev": "dlc"}), "没有登记 upstream.dlc")


class UpstreamEvidenceRecord(unittest.TestCase):
    """社区来源条目必须有固定快照的核对记录（docs/evidence/upstream-snapshot.json）。
    记录由 tools/check_upstream_evidence.py 在有上游检出目录时生成；这里不需要上游数据，只检查记录与统一源一致，
    防止改了规则却没有重新核对。"""

    @classmethod
    def setUpClass(cls):
        import json
        with open(os.path.join(ROOT, "docs", "evidence", "upstream-snapshot.json"), encoding="utf-8") as f:
            cls.rec = json.load(f)
        cls.m, cls.plan = model_and_plan()

    def test_snapshots_match_evidence_registry(self):
        self.assertEqual(self.rec["snapshots"]["dlc"]["commit"], str(self.m.evidence["dlc"]["snapshot"]))
        self.assertEqual(self.rec["snapshots"]["bm7"]["commit"], str(self.m.evidence["bm7-snap"]["snapshot"]))
        self.assertEqual(self.rec["summary"]["failures"], 0)

    def test_every_community_rule_is_backed(self):
        from generator.model import COMMUNITY_EV_SOURCE, upstream_lists
        index = {(r["service"], r["kind"], r["value"]): r for r in self.rec["rules"]}
        problems = []
        for s in self.m.services:
            if s.file == "local.yaml":
                continue
            for r in s.rules:
                src = COMMUNITY_EV_SOURCE.get(r.ev)
                if not src:
                    continue
                got = index.get((s.id, r.kind, r.value))
                if got is None:
                    problems.append(f"{s.id} {r.kind},{r.value}：没有核对记录（改动后需要重新运行核对工具）")
                    continue
                if got["ev"] != r.ev or got[src]["status"] not in ("same", "covered"):
                    problems.append(f"{s.id} {r.kind},{r.value}：记录为 {got['ev']} / {got[src]['status']}")
                lists = set(upstream_lists(s, src))          # dlc 含 dlc_resolved（例如国内常用网站对照 cn 聚合列表）
                if not any(h.split(":", 1)[0] in lists for h in got[src]["hits"]):
                    problems.append(f"{s.id} {r.kind},{r.value}：记录里的命中不在 upstream.{src} {sorted(lists)}")
        self.assertFalse(problems, "\n" + "\n".join(problems))

    def test_upstream_ads_under_products_are_handled(self):
        """category-ads-all 落在产品规则内的条目，各端都必须一致处理（自有拦截或误杀例外）。"""
        self.assertTrue(self.rec["ads_under_products"])
        self.assertFalse([x for x in self.rec["ads_under_products"] if x["handled_by"] == "未处理"])
        self.assertFalse(self.rec["ads_covering_rules"])
        recorded = {(x["kind"], x["value"]) for x in self.rec["ads_local"] if x["in_category_ads_all"]}
        for r in self.plan.ads_local:
            if r.ev == "dlc":
                self.assertIn((r.kind, r.value), recorded, f"自有拦截 {r.value} 标为 dlc 但记录里没有上游条目")

    def test_bm7_ads_entries_are_recorded_in_the_snapshot(self):
        """自有拦截里标 bm7-snap 的，记录里要么在 blackmatrix7 的广告列表里同值出现，要么被上游同名的关键词包住
        （2026-10-13，GPT 审核 r14 的 R14-F02：afpapi.alimama.com 上游写成关键词，r14 迁入阿里妈妈时漏了它）。"""
        rec = {(x["kind"], x["value"]): x for x in self.rec["ads_local"]}
        for r in self.plan.ads_local:
            if r.ev != "bm7-snap":
                continue
            x = rec.get((r.kind, r.value))
            self.assertIsNotNone(x, f"自有拦截 {r.value} 标为 bm7-snap，但记录里没有（改动后需要重新运行核对工具）")
            self.assertTrue(x["in_bm7_AdvertisingLite"] or x.get("bm7_keyword_covers"), r.value)
        self.assertTrue(rec[("suffix", "afpapi.alimama.com")].get("bm7_keyword_covers"))

    def test_client_restricted_services_recorded(self):
        """不写进 Loon / QX 的服务，记录里要有“写进去会遮挡多少远程广告条目”的核对结果（不写进去的理由可复核）。"""
        restricted = {s.id for s in self.m.services if s.clients and not {"loon", "quantumultx"} <= set(s.clients)}
        self.assertEqual(restricted, {x["service"] for x in self.rec.get("client_restricted", [])})


if __name__ == "__main__":
    unittest.main()
