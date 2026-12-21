"""仅用标准库、合成证据和摘要锁定的公开模板。运行时加 -I -B。"""
from dataclasses import replace
import importlib.util
import json
from pathlib import Path
import sys
import unittest

path = Path(__file__).with_name("continue_source_guard.py")
if path.is_symlink():
    raise RuntimeError("guard path")
spec = importlib.util.spec_from_file_location("continue_source_guard", path)
g = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = g
spec.loader.exec_module(g)

SAMPLE = """[Proxy]
Pad = HTTP,LOCAL_ONLY,1
[Remote Proxy]
Pool = PUBLIC_PLACEHOLDER, udp=true, enabled=true, server-dns="one,two"
[Remote Filter]
ByName = NameRegex, FilterKey = "(?i)^Pool.{1,4}$"
[Proxy Group]
Manual = select,ByName,Pad
Top = fallback,Manual,Pad,interval = 300,max-timeout = 5000
"""


class TemplateTests(unittest.TestCase):
    def test_pinned_template(self):
        d = g.structure(g.public_template())
        self.assertEqual((d["remote_declarations"], d["local_declarations"],
                          d["name_regex_filters"], d["groups_referencing_filters"]),
                         (1, 7, 39, 37))
        self.assertEqual(d["group_types"], {"select": 54, "fallback": 25})

    def test_quoted_options(self):
        self.assertEqual(len(g.split_options('A, k="x,y", b=true')), 3)

    def test_name_regex_not_source_constraint(self):
        self.assertEqual(g.structure(SAMPLE)["explicit_source_binding_count"], 0)

    def test_duplicate_declarations_not_collapsed(self):
        s = SAMPLE.replace("[Remote Filter]", "Pool = OTHER_PLACEHOLDER\n[Remote Filter]")
        d = g.structure(s)
        self.assertEqual((d["duplicate_source_labels"], d["remote_declarations"]), (1, 2))

    def test_unsupported_source_syntax_not_assumed(self):
        with self.assertRaises(ValueError):
            g.structure(SAMPLE.replace("NameRegex", "UnverifiedKind"))

    def test_unknown_member_or_source_reference_stops(self):
        for member in ("Pool", "Unresolved"):
            with self.assertRaises(ValueError):
                g.structure(SAMPLE.replace("select,ByName", "select," + member))

    def test_invalid_format_stops(self):
        for text in (SAMPLE.replace('one,two"', 'one,two'),
                     SAMPLE.replace("interval =", "unknown ="),
                     SAMPLE.replace("Manual = select", "Pad = select")):
            with self.assertRaises(ValueError):
                g.structure(text)


class EvidenceTests(unittest.TestCase):
    def setUp(self):
        self.base = g.Snapshot("E", "Group", (g.Source("Alias", 6, "Origin"),),
                               ("Sub",), True, "Sub", False, (g.Leaf("N", "node", "Origin"),),
                               True, g.Attempt("E", "Group", "N", True, True, "success"))

    def inspect(self, **kw):
        result = g.assess(replace(self.base, **kw))
        self.assertEqual(result["root_cause"], g.UNKNOWN)
        return result

    def test_verified_request_and_link(self):
        d = self.inspect()
        self.assertEqual(d["request_state"], g.OK)
        self.assertNotEqual(d["request_source_link"], g.UNKNOWN)
        self.assertEqual(d["saved_choice"], "仍在同层清单")

    def test_duplicate_not_failure(self):
        d = g.assess(g.synthetic()["duplicate_partial"])
        self.assertEqual((d["duplicate_labels"], d["zero_rows"], d["download_failures"]), (1, 1, 1))
        for k in ("request_state", "structural_state", "request_source_link", "saved_choice"):
            self.assertEqual(d[k], g.UNKNOWN)

    def test_different_labels_zero_row_can_coexist(self):
        d = self.inspect(sources=self.base.sources + (g.Source("Other", 0),))
        self.assertEqual((d["duplicate_labels"], d["zero_rows"], d["request_state"]), (0, 1, g.OK))

    def test_failed_refresh_cached_success(self):
        d = self.inspect(sources=(g.Source("Alias", 0, "Origin", True),))
        self.assertEqual((d["download_failures"], d["request_state"]), (1, g.OK))

    def test_empty_full_inventory(self):
        d = self.inspect(attempt=None, leaves=())
        self.assertEqual(d["structural_state"], g.BAD)
        self.assertEqual(d["request_state"], g.UNKNOWN)

    def test_placeholders_only(self):
        d = g.assess(g.synthetic()["verified_empty"])
        self.assertEqual(d["structural_state"], g.BAD)

    def test_incomplete_or_unknown_is_not_empty(self):
        for args in ({"leaves": (), "leaves_complete": False},
                     {"leaves": (g.Leaf("NoticeLabel", "unknown"),)}):
            d = self.inspect(attempt=None, **args)
            self.assertEqual((d["structural_state"], d["candidates"]), (g.UNKNOWN, g.UNKNOWN))

    def test_displayed_leaf_is_not_saved_direct_key(self):
        d = self.inspect(display_only=True, direct_complete=False, saved_direct_key=None,
                         leaves_complete=False, leaves=(), attempt=None)
        self.assertEqual(d["saved_choice"], g.UNKNOWN)

    def test_absence_in_partial_list_not_stale(self):
        d = self.inspect(saved_direct_key="Old", direct_complete=False)
        self.assertEqual(d["saved_choice"], g.UNKNOWN)

    def test_stale_can_coexist_with_success(self):
        d = g.assess(g.synthetic()["stale_with_working_fallback"])
        self.assertEqual((d["structural_state"], d["request_state"]), (g.BAD, g.OK))
        self.assertNotEqual(d["request_source_link"], g.UNKNOWN)

    def test_source_not_inferred_from_unique_display(self):
        d = self.inspect(leaves=(g.Leaf("N", "node"),))
        self.assertEqual((d["request_state"], d["request_source_link"]), (g.OK, g.UNKNOWN))

    def test_unverified_connections_unknown(self):
        for args in ({"epoch": "Earlier"}, {"group_key": "Other"}, {"new_connection": False},
                     {"full_chain": False}, {"verified_result": "unknown"}):
            d = self.inspect(attempt=replace(self.base.attempt, **args))
            self.assertEqual(d["request_state"], g.UNKNOWN)

    def test_failed_request_does_not_condemn_group(self):
        d = g.assess(g.synthetic()["verified_failed_request"])
        self.assertEqual((d["request_state"], d["structural_state"]), (g.BAD, g.UNKNOWN))

    def test_conflicting_or_invalid_records(self):
        for args in ({"sources": self.base.sources * 2}, {"leaves": ()},
                     {"sources": (g.Source("Alias", -1),)}, {"direct_complete": 1},
                     {"leaves": (g.Leaf("N", "node", "Missing"),)},
                     {"leaves": (g.Leaf("N", "notice"),)}, {"display_only": True},
                     {"direct_keys": ()}, {"direct_keys": ("Sub", "Sub")}):
            d = self.inspect(**args)
            self.assertEqual(d["evidence"], "冲突或不支持")
            self.assertEqual((d["request_state"], d["structural_state"]), (g.UNKNOWN, g.UNKNOWN))

    def test_display_string_is_not_a_member_list(self):
        d = self.inspect(direct_keys="Sub")
        self.assertEqual((d["saved_choice"], d["structural_state"]), (g.UNKNOWN, g.UNKNOWN))

    def test_warning_label_alone_cannot_identify_notice(self):
        d = self.inspect(leaves=(g.Leaf("Warning", "unknown"),),
                         attempt=replace(self.base.attempt, leaf_key="Warning"))
        self.assertEqual((d["request_state"], d["structural_state"]), (g.UNKNOWN, g.UNKNOWN))

    def test_no_evidence_unknown(self):
        d = g.assess(g.Snapshot("E", "Group"))
        self.assertEqual((d["candidates"], d["request_state"], d["structural_state"]),
                         (g.UNKNOWN, g.UNKNOWN, g.UNKNOWN))

    def test_no_inputs_echoed(self):
        d = self.inspect(sources=(g.Source("SyntheticNeverEcho", 8, "Origin"),))
        for marker in ("SyntheticNeverEcho", "Origin", "Sub"):
            self.assertNotIn(marker, json.dumps(d, ensure_ascii=False))


if __name__ == "__main__":
    unittest.main()
