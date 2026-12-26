"""Regression for the Mac user's revised order: all of source 1, then source 2."""
import re
import unittest

from helpers import model_and_plan
from generator import emit_loon, home, verify
from test_mix_by_number import Conf, REGIONS, HOLDER, airports


class SourceOrder(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model, plan = model_and_plan()
        cls.model = model
        cls.versions = {}
        for variant, model_plan, opts in [
            ("home", home.derived(model), {"home": True}),
            ("simple", (model, plan), {"simple": True}),
            ("simple-strict", (model, plan), {"simple": True, "strict": True}),
        ]:
            before = emit_loon.build(*model_plan, **opts)
            after = emit_loon.build(*model_plan, source_order=True, **opts)
            cls.versions[variant] = (before, after)

    def test_complete_source_blocks_in_each_region(self):
        main, backup = airports()
        for variant, (before, after) in self.versions.items():
            old, new = Conf(before), Conf(after)
            for region in REGIONS:
                name = region + ("·手动" if variant == "home" else "")
                for left, right in ((main, backup), (backup, main), (main, []), ([], [])):
                    with self.subTest(variant=variant, region=region, reversed=left is backup):
                        names = left + right
                        desired = [s for s in names if region in s]
                        seq = new.nodes(name, names)
                        self.assertEqual(seq, desired)
                        self.assertCountEqual(seq, old.nodes(name, names))
                        self.assertEqual(seq, list(dict.fromkeys(seq)))
                        self.assertTrue(all(not n.endswith(HOLDER) for n in seq))
                        self.assertIn(region + HOLDER, new.groups[name])

    def test_no_priority_leakage_to_other_groups(self):
        main, backup = airports()
        for variant, (before, after) in self.versions.items():
            old, new = Conf(before), Conf(after)
            self.assertEqual(list(old.groups), list(new.groups))
            edited = {r + ("·手动" if variant == "home" else "") for r in REGIONS}
            for name, members in old.groups.items():
                if name in edited:
                    continue
                self.assertEqual(members, new.groups[name], name)
                self.assertEqual(old.nodes(name, main + backup), new.nodes(name, main + backup))
            for section in ("General", "Host", "Proxy", "Remote Proxy", "Rule", "Remote Rule", "MITM"):
                def block(text):
                    return text.split("\n[" + section + "]\n", 1)[1].split("\n[", 1)[0]
                self.assertEqual(block(before), block(after), section)
            self.assertNotIn("同一个编号的就挨在一起", after)
            self.assertNotIn("普通节点再按编号排", after)
            self.assertNotIn("F-TW-01", after)
            self.assertIn("F-TW-01", before)

    def test_strict_placeholder_barrier_and_tier_membership(self):
        from generator.home import tier_ids, tier_filters
        hm = home.derive(self.model)
        before, after = self.versions["home"]
        old, new = Conf(before), Conf(after)
        fixtures = ["台湾 04·甲", "台湾 05 家宽·甲", "台湾 01·乙", "台湾 01 住宅·乙",
                    "台湾 02 蜂窝·乙", "台湾 03 星链·乙", "台湾 21·乙", "台湾·无可用节点",
                    "日本 01 家宽·甲", "台湾 02 → 日本", "台湾 01 解锁美国", "台湾 剩余流量 1 GB"]
        for r in hm.regions:
            group = r["name"] + "·手动"
            items = new.groups[group]
            barrier = r["name"] + HOLDER
            self.assertEqual(items.index(barrier), 1)
            self.assertEqual(items[2:], old.groups[group][old.groups[group].index(barrier) + 1:])
            previous = [re.compile(f.final_regex()) for f in tier_filters(hm, r["id"], tier_ids(hm))]
            allowed = [n for n in fixtures if any(rx.search(n) for rx in previous)]
            selected = [n for n in fixtures if new.rx[items[0]].search(n)]
            self.assertEqual(selected, allowed)
            self.assertNotIn(barrier, selected)
            self.assertCountEqual(old.nodes(group, fixtures), new.nodes(group, fixtures))

    def test_verifier_recognises_source_order_and_rejects_wrong_layout(self):
        spec = verify.simple_spec(self.model, source_order=True)
        pairs = {"loon/loon-" + ("jiakuan" if name == "home" else name) + ".conf": values
                 for name, values in self.versions.items()}
        new_files = {name: values[1] for name, values in pairs.items()}
        for filename, (before, after) in pairs.items():
            self.assertEqual(verify.check_outputs(new_files, spec=spec), [], filename)
            self.assertTrue(verify.check_outputs({**new_files, filename: before}, spec=spec), filename)
            broken = after.replace("Claude = select,", "Claude = select,DIRECT,", 1)
            self.assertTrue(verify.check_outputs({**new_files, filename: broken}, spec=spec), filename)
