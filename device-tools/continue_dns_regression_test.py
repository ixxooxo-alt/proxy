"""用 python3 -I -B device-tools/continue_dns_regression_test.py 运行，无写入。"""
import importlib.util
import json
from pathlib import Path
import unittest

path = Path(__file__).with_name("continue_dns_regression.py")
if path.is_symlink():
    raise RuntimeError("unsupported path")
spec = importlib.util.spec_from_file_location("continue_dns_regression", path)
d = importlib.util.module_from_spec(spec)
spec.loader.exec_module(d)


class Patches(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.old = d.baseline()
        cls.fix = d.read_pinned(d.FIX)
        cls.guard = d.read_pinned(d.GUARD)
        cls.patch = d.read_pinned(d.FIX_PATCH)
        cls.optional = d.read_pinned(d.GUARD_PATCH)
        cls.nets = d.verify_guard(cls.fix, cls.guard, cls.optional)

    def test_lock(self):
        with self.assertRaises(ValueError):
            d.checked((self.old + " ").encode(), d.BASE)

    def test_unknown_filename_before_io(self):
        with self.assertRaises(ValueError):
            d.read_pinned("not_allowed")

    def test_dist_round_trip(self):
        self.assertTrue(d.apply_dist(self.old, self.patch) == self.fix)
        self.assertTrue(d.apply_dist(self.fix, self.patch, True) == self.old)

    def test_only_effective_change(self):
        r = d.verify_node(self.old, self.fix, self.patch)
        self.assertEqual(r["effective_lines"], [51])
        self.assertEqual(r["changed_lines"], [8, 50, 51])

    def test_wrong_context(self):
        with self.assertRaises(ValueError):
            d.apply_dist(self.old.replace("[Remote Proxy]\n", "[Other]\n"), self.patch)

    def test_shift_patch(self):
        with self.assertRaises(ValueError):
            d.apply_dist(self.old, self.patch.replace("@@ -49,4", "@@ -48,4"))

    def test_no_undisclosed_effective_change(self):
        for bad in (self.fix.replace("enabled=true", "enabled=false", 1),
                    self.fix.replace("udp=true", "udp=false", 1), self.fix + "\n", self.old):
            with self.assertRaises(ValueError):
                d.verify_node(self.old, bad, self.patch)

    def test_patch_branch_disagreement(self):
        with self.assertRaises(ValueError):
            d.verify_node(self.old, self.fix, self.patch.replace("if not home else None",
                                                               "if home else None"))

    def test_manifest_disagreement(self):
        with self.assertRaises(ValueError):
            d.verify_node(self.old, self.fix, self.patch.replace(d.PINS[d.FIX], "0" * 64))

    def test_guard_single_line(self):
        self.assertEqual(len(self.nets), 13)
        self.assertTrue(self.guard.replace(d.RULE + "\n", "") == self.fix)

    def test_wrong_guard(self):
        for marker in ("DEST-PORT,853,REJECT", "DEST-PORT,53,DIRECT", d.RULE + "\n" + d.RULE,
                       d.RULE + " ", ""):
            with self.assertRaises(ValueError):
                d.verify_guard(self.fix, self.guard.replace(d.RULE, marker), self.optional)

    def test_wrong_location_even_if_reversible(self):
        for index in (247, 254, 263, 273, 275, 276):
            lines = self.fix.splitlines(keepends=True)
            lines.insert(index, d.RULE + "\n")
            bad = "".join(lines)
            self.assertTrue(bad.replace(d.RULE + "\n", "") == self.fix)
            with self.assertRaises(ValueError):
                d.verify_guard(self.fix, bad, self.optional)

    def test_guard_with_other_mutation(self):
        with self.assertRaises(ValueError):
            d.verify_guard(self.fix, self.guard.replace("interval = 300", "interval = 60", 1),
                           self.optional)

    def test_guard_emitter_or_verifier_disagreement(self):
        for old, new in (("deny_external_plain_dns: bool = False", "deny_external_plain_dns: bool = True"),
                         ("emit(plan.lan_for", "emit(plan.other_for"),
                         ('+    before = "DOMAIN,', '+    before = "OTHER,'),
                         ('L.append("' + d.RULE, 'L.append("other')):
            with self.assertRaises(ValueError):
                d.verify_guard(self.fix, self.guard, self.optional.replace(old, new))

    def test_exception_scope_and_protocol_model(self):
        rows = d.model(self.nets)["conditional_model_only"]
        self.assertEqual([(r["family"], r["protocol"], r["earlier_exceptions"]) for r in rows],
                         [(4, "TCP", 9), (4, "UDP", 9), (6, "TCP", 4), (6, "UDP", 4)])

    def test_declared_ranges_endpoints_only_static(self):
        for net in self.nets:
            for address in (net.network_address, net.broadcast_address):
                for proto in ("TCP", "UDP"):
                    self.assertEqual(d.predicted(self.nets, address, 53, proto), "EARLIER_DIRECT")

    def test_undeclared_address_and_other_ports(self):
        for proto in ("TCP", "UDP"):
            a = d.ip_address(0xc0000201)
            self.assertEqual(d.predicted(self.nets, a, 53, proto), "PORT_REJECT")
            for port in (52, 54, 443, 853, 5353):
                self.assertEqual(d.predicted(self.nets, a, port, proto), "CONTINUE")


class Records(unittest.TestCase):
    def setUp(self):
        self.record = {"id": 7, "policy": "REJECT", "explain": {"policy": "REJECT"},
                       "rule": ["DEST-PORT", "REJECT"]}
        self.item = {"query": "none", "records": [self.record], "exit": 9,
                     "no_result": "timeout", "replies": []}

    def test_complete_rejection(self):
        self.assertEqual(d.classify(self.item), "explicit_reject_no_answer")

    def test_timeout_alone_insufficient(self):
        for fields in ({"records": []}, {"exit": 0}, {"records": [self.record] * 2},
                       {"no_result": "unknown"}, {"query": "error"}, {"replies": ["routable"]}):
            self.assertEqual(d.classify({**self.item, **fields}), "unknown")

    def test_missing_rejection_evidence(self):
        for changes in ({"rule": ["REJECT"]}, {"policy": "DIRECT"}, {"explain": {}}, {"id": None}):
            self.assertEqual(d.classify({**self.item, "records": [{**self.record, **changes}]}),
                             "unknown")

    def test_direct_requires_reply_and_evidence(self):
        direct = {"id": 8, "policy": "DIRECT", "explain": {"policy": "DIRECT"}}
        item = {"query": "none", "records": [direct], "exit": 0, "replies": ["routable"]}
        self.assertEqual(d.classify(item), "direct_answer")
        self.assertEqual(d.classify({**item, "replies": []}), "unknown")

    def test_historical_trials(self):
        results = d.node_trials()
        self.assertEqual([(v["node_success"], v["trace_expected"]) for v in results.values()],
                         [(0, 0), (12, 9)])

    def test_reversal_and_cached_controls(self):
        result = d.guard_trials()
        self.assertEqual([v["explicit_reject_no_answer"] for v in result["runs"]], [0, 0, 4, 0, 4])
        self.assertEqual([v["direct_answer_domestic"] for v in result["runs"]], [2, 2, 0, 2, 0])
        self.assertEqual(result["cached_doh_answers"], 27)
        self.assertEqual(result["built_in_during_on_off_on"], 27)
        self.assertFalse(result["lan_dns_proven"])
        self.assertFalse(result["protocol_or_family_proven"])

    def test_no_addresses_or_raw_links(self):
        text = json.dumps(d.report(), ensure_ascii=False)
        self.assertNotRegex(text, r"://|/Users/|(?:\d{1,3}\.){3}\d{1,3}|(?i:token=|password=)")


if __name__ == "__main__":
    unittest.main()
