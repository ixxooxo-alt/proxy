"""家宽版（2026-12-13，handoff/notes/r23_design/总框架.md）：五端共用的部分——节点分档、组的结构、Copilot 并进其他 AI。
期望按使用者 2026-12-13 的原话人工写在下面，不从生成结果反推。各端的产物做出来以后，再加各端自己的检查。

档：名字里有“家宽 / 家寬”是家宽档，“蜂窝 / 蜂窩”是蜂窝档，“星链 / 星鏈”是星链档，都没有是普通档；
一个名字里有几档的词，按更贵的那档算（星链 > 蜂窝 > 家宽）。别的叫法（住宅、Starlink、只写 5G）不认。"""
import copy
import re
import unittest

from helpers import model_and_plan
from generator import groups, home
from generator.model import SourceError
from test_regions import expected as region_expected, expected_auto

# ---- 人工写的期望 ----
WORDS = {"home": ["家宽", "家寬"], "cell": ["蜂窝", "蜂窩"], "sat": ["星链", "星鏈"]}
TIER_SAMPLES = [
    ("香港 01", "normal"), ("香港 IPLC 01", "normal"), ("日本 普通 01", "normal"),
    ("香港 家宽 01", "home"), ("香港 家寬 01", "home"), ("家宽 香港 01", "home"),
    ("日本 蜂窝 01", "cell"), ("日本 蜂窩 01", "cell"), ("美国 星链 01", "sat"), ("美国 星鏈 01", "sat"),
    ("新加坡 家宽 蜂窝 01", "cell"), ("台湾 蜂窝 家宽", "cell"), ("韩国 星链 家宽", "sat"), ("美国 家宽 蜂窝 星链", "sat"),
    ("美国 蜂窝 星鏈", "sat"),
    ("日本 住宅 01", "normal"), ("美国 Starlink 01", "normal"), ("香港 5G 01", "normal"),
]
TIER_ORDER = ["normal", "home", "cell", "sat"]
REGION = {"hk": "香港", "tw": "台湾", "jp": "日本", "sg": "新加坡", "kr": "韩国", "us": "美国", "other": "其他地区"}
ORDER = ["hk", "tw", "jp", "sg", "kr", "us", "other"]                  # 统一顺序（轮到最后回到开头）
HOME_REGIONS = ["sg", "tw", "jp", "us", "kr"]                          # Claude 列表里的顺序
STANDARD = ["国外默认", "香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区", "国内直连"]
NO_DIRECT = ["国外默认", "香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
EXPECT_MEMBERS = {
    "国外默认": ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"],
    "OpenAI": ["台湾·无港", "日本·无港", "新加坡·无港", "韩国·无港", "美国·无港", "其他地区·无港", "国外默认"],
    "Claude": ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽", "其他地区·故障转移", "国外默认"],
    "Grok": NO_DIRECT, "Google AI": NO_DIRECT, "其他 AI": NO_DIRECT,
    "PayPal": ["美国家宽"],
    "广告拦截": ["REJECT", "DIRECT"], "国内直连": ["DIRECT"],
}
DEFAULT_FIRST = {"Apple AI": "国内直连", "Bilibili 港澳台": "国内直连", "Apple": "国内直连", "Apple Music/TV": "国内直连",
                 "Apple Push": "国内直连", "Hulu US": "美国", "Hulu Japan": "日本", "Abema": "日本", "DMM": "日本",
                 "日本影音": "日本", "远程控制": "日本", "Bahamut": "台湾"}
INTERVAL = 480                                                         # “8 分钟测一次吧”


def my_tier(name):
    """按上面那段说明独立算的档（不调用 generator/home.py）。"""
    t = "normal"
    for tid in ("home", "cell", "sat"):
        if any(w in name for w in WORDS[tid]):
            t = tid
    return t


def setup_model():
    m = model_and_plan()[0]
    hm = home.derive(m)
    return m, hm, groups.build_groups(hm, [], "home")


class Tiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.hm, cls.gs = setup_model()
        cls.rx = {f.label: re.compile(f.regex) for g in cls.gs for f in g.tiered}

    def test_hand_written_samples(self):
        for name, want in TIER_SAMPLES:
            self.assertEqual(my_tier(name), want, name)
            self.assertEqual(home.classify_tier(self.hm, name), want, name)

    def test_every_filter_is_there(self):
        want = {f"{r}-{t}" for r in ORDER for t in TIER_ORDER} | {f"m-{r}-{t}" for r in ORDER for t in TIER_ORDER}
        self.assertEqual(set(self.rx), want)

    def matches(self, name, manual):
        return sorted(k for k, v in self.rx.items() if k.startswith("m-") == manual and v.search(name))

    def test_region_samples_times_tier_words(self):
        """节点名样本（tests/node_names.yaml）× 每个档的词：手动层按宽的地区、自动部分按严的地区，档都对。"""
        wide, strict = region_expected(), expected_auto()
        checked = 0
        for base in wide:
            for extra in ["", " 家宽", " 家寬", " 蜂窝", " 蜂窩", " 星链", " 星鏈", " 家宽 蜂窝", " 蜂窝 星链"]:
                name = base + extra
                t = my_tier(name)
                manual_want = sorted(f"m-{r}-{t}" for r in wide[base])
                auto_regions = strict[base] or (["other"] if wide[base] == ["other"] else [])
                auto_want = sorted(f"{r}-{t}" for r in auto_regions)
                if name.endswith("·无可用节点"):           # 占位节点（2026-12-13）：家宽版的筛选一律不收
                    manual_want, auto_want = [], []
                self.assertEqual(self.matches(name, True), manual_want, name)
                self.assertEqual(self.matches(name, False), auto_want, name)
                checked += 1
        self.assertGreater(checked, 1000)


class Groups(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.hm, cls.gs = setup_model()
        cls.by = {g.name: g for g in cls.gs}

    def test_names_and_order(self):
        biz = [g.name for g in self.m.groups if g.name != "Copilot"]
        manual = [f"{REGION[r]}·手动" for r in ORDER] + [f"{REGION[r]}家宽·手动" for r in HOME_REGIONS]
        hidden = ([f"{REGION[r]}·故障转移" for r in ORDER] + [REGION[r] + "家宽" for r in HOME_REGIONS]
                  + [REGION[r] for r in ORDER] + [REGION[r] + "·无港" for r in ORDER if r != "hk"])
        self.assertEqual([g.name for g in self.gs if not g.hidden], biz + manual)
        self.assertEqual([g.name for g in self.gs if g.hidden], hidden)
        self.assertEqual(len(biz), 42)

    def test_business_members(self):
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.by[name].members, want, name)
            self.assertEqual(self.by[name].kind, "select", name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.by[name].members, [first] + [x for x in STANDARD if x != first], name)
        special = set(EXPECT_MEMBERS) | set(DEFAULT_FIRST)
        for g in self.m.groups:
            if g.name not in special and g.name != "Copilot":
                self.assertEqual(self.by[g.name].members, STANDARD, g.name)

    def test_region_pools(self):
        """地区组：先用手动层固定的节点；挂了按 普通 → 家宽 → 蜂窝 → 星链 从上往下取第一个能用的；不跨地区。"""
        for r in ORDER:
            man, pool = self.by[f"{REGION[r]}·手动"], self.by[f"{REGION[r]}·故障转移"]
            self.assertEqual((man.kind, man.members, [f.label for f in man.tiered], man.placeholder),
                             ("select", [], [f"m-{r}-{t}" for t in TIER_ORDER], REGION[r] + "·无可用节点"), r)
            self.assertEqual((pool.kind, pool.members, [f.label for f in pool.tiered], pool.interval_s),
                             ("fallback", [f"{REGION[r]}·手动"], [f"{r}-{t}" for t in TIER_ORDER], INTERVAL), r)

    def test_home_groups(self):
        """家宽组：只有家宽、蜂窝、星链；全挂了连不上（不跨地区，不换普通档）。"""
        for r in HOME_REGIONS:
            man, g = self.by[f"{REGION[r]}家宽·手动"], self.by[f"{REGION[r]}家宽"]
            self.assertEqual((man.kind, man.members, [f.label for f in man.tiered], man.placeholder),
                             ("select", [], [f"m-{r}-{t}" for t in TIER_ORDER[1:]], REGION[r] + "·无可用节点"), r)
            self.assertEqual((g.kind, g.members, [f.label for f in g.tiered], g.interval_s),
                             ("fallback", [f"{REGION[r]}家宽·手动"], [f"{r}-{t}" for t in TIER_ORDER[1:]], INTERVAL), r)

    def test_chains(self):
        """跨地区轮换：从选中的地区开始按统一顺序往下，到最后回到开头；不轮香港的那套跳过香港。"""
        for i, r in enumerate(ORDER):
            want = [REGION[x] + "·故障转移" for x in ORDER[i:] + ORDER[:i]]
            g = self.by[REGION[r]]
            self.assertEqual((g.kind, g.members, g.tiered, g.interval_s), ("fallback", want, [], INTERVAL), r)
        no_hk = [x for x in ORDER if x != "hk"]
        for i, r in enumerate(no_hk):
            want = [REGION[x] + "·故障转移" for x in no_hk[i:] + no_hk[:i]]
            g = self.by[REGION[r] + "·无港"]
            self.assertEqual((g.kind, g.members, g.interval_s), ("fallback", want, INTERVAL), r)
        self.assertNotIn("香港·无港", self.by)
        # 例：选日本，日本整个挂了轮到新加坡……最后是台湾
        self.assertEqual(self.by["日本"].members[-1], "台湾·故障转移")

    def test_auto_groups_never_go_direct(self):
        for g in self.gs:
            if g.kind != "select":
                self.assertFalse(set(g.members) & {"DIRECT", "REJECT", "国内直连"}, g.name)
                self.assertTrue(g.hidden, g.name)

    def test_copilot_goes_to_other_ai(self):
        self.assertNotIn("Copilot", self.by)
        moved = [s for s in self.hm.services if s.id in ("github_copilot", "microsoft_copilot")]
        self.assertEqual(len(moved), 2)
        for s in moved:
            self.assertEqual(s.group, "其他 AI")
            self.assertTrue(s.rules)
            self.assertEqual({r.target for r in s.rules}, {"其他 AI"})
        before = sum(len(s.rules) for s in self.m.services if s.group in ("Copilot", "其他 AI"))
        after = sum(len(s.rules) for s in self.hm.services if s.group == "其他 AI")
        self.assertEqual(before, after)
        # 其余服务、规则不动
        for a, b in zip(self.m.services, self.hm.services):
            if a.group != "Copilot":
                self.assertEqual(a, b)


class BadSettings(unittest.TestCase):
    """home.yaml 写错、或者派生出的组违反使用者定的要求，要报出来。"""

    @classmethod
    def setUpClass(cls):
        cls.m = model_and_plan()[0]

    def errs(self, change):
        h = copy.deepcopy(self.m.home)
        change(h)
        r = self.m.region_spec
        return home.check(h, [g.name for g in self.m.groups], [x.id for x in r.regions], r.other.id)

    def test_good_settings_pass(self):
        self.assertEqual(self.errs(lambda h: None), [])

    def test_bad_settings(self):
        cases = {
            "interval": lambda h: h.__setitem__("health_check_interval_s", 0),
            "word in two tiers": lambda h: h["tiers"][1]["words"].append("家宽"),
            "normal tier written": lambda h: h["tiers"].append({"id": "normal", "name": "x", "words": ["x"]}),
            "region missing": lambda h: h["region_order"].remove("kr"),
            "home region unknown": lambda h: h["home_regions"].append("xx"),
            "merge chain": lambda h: h["merge"].__setitem__("其他 AI", "Grok"),
            "unknown group": lambda h: h["groups"].__setitem__("不存在", {"default": "日本"}),
            "default not in standard": lambda h: h["groups"].__setitem__("Netflix", {"default": "英国"}),
            "both members and default": lambda h: h["groups"].__setitem__("Netflix", {"default": "日本", "members": ["日本"]}),
            "name without {r}": lambda h: h["names"].__setitem__("pool", "故障转移"),
            "extra key": lambda h: h.__setitem__("x", 1),
        }
        for label, change in cases.items():
            self.assertTrue(self.errs(change), label)

    def derive_with(self, change):
        m = copy.deepcopy(self.m)
        change(m.home)
        return home.derive(m)

    def test_user_requirements_are_enforced(self):
        cases = {
            "Claude with direct": lambda h: h["groups"]["Claude"]["members"].append("国内直连"),
            "Claude with Hong Kong": lambda h: h["groups"]["Claude"]["members"].append("香港"),
            "OpenAI with Hong Kong": lambda h: h["groups"]["OpenAI"]["members"].append("香港"),
            "PayPal with others": lambda h: h["groups"]["PayPal"]["members"].append("美国"),
            "Google AI with direct": lambda h: h["groups"]["Google AI"]["members"].append("国内直连"),
            "default group missing a region": lambda h: h["groups"]["国外默认"]["members"].remove("其他地区"),
            "business group without direct": lambda h: h["groups"].__setitem__("Netflix", {"members": ["日本"]}),
            "DIRECT instead of 国内直连": lambda h: h["groups"].__setitem__("Netflix", {"members": ["日本", "国内直连", "DIRECT"]}),
            "unknown member": lambda h: h["groups"].__setitem__("Netflix", {"members": ["火星", "国内直连"]}),
        }
        for label, change in cases.items():
            with self.assertRaises(SourceError, msg=label):
                self.derive_with(change)


# ---- Loon（第 2 步） ----
LOON = "loon/loon-jiakuan.conf"
UP = {"hk": "HK", "tw": "TW", "jp": "JP", "sg": "SG", "kr": "KR", "us": "US", "other": "OTHER"}
TIER_UP = {"normal": "NORMAL", "home": "HOME", "cell": "CELL", "sat": "SAT"}
# 档的条件，照使用者的话手写（插在地区正则的 (?i)^ 后面，前面先排除占位节点“地区名·无可用节点”）
NO_PH = "(?!.*·无可用节点$)"
COND = {"normal": "(?!.*(?:家宽|家寬|蜂窝|蜂窩|星链|星鏈))",
        "home": "(?=.*(?:家宽|家寬))(?!.*(?:蜂窝|蜂窩|星链|星鏈))",
        "cell": "(?=.*(?:蜂窝|蜂窩))(?!.*(?:星链|星鏈))",
        "sat": "(?=.*(?:星链|星鏈))"}


def loon_filter(r, t, wide):
    return f"F-{UP[r]}-{'WIDE-' if wide and r != 'other' else ''}{TIER_UP[t]}"


class Loon(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from helpers import outputs
        cls.files = outputs()
        cls.text = cls.files[LOON]
        cls.m = model_and_plan()[0]
        sec = None
        cls.sections = {}
        for line in cls.text.split("\n"):
            if line.startswith("[") and line.endswith("]"):
                sec = line[1:-1]
                cls.sections[sec] = []
            elif sec and line and not line.startswith("#"):
                cls.sections[sec].append(line)
        cls.groups = {}
        cls.order = []
        for line in cls.sections["Proxy Group"]:
            name, rest = [x.strip() for x in line.split("=", 1)]
            items = [x.strip() for x in rest.split(",")]
            cls.groups[name] = (items[0], [x for x in items[1:] if "=" not in x],
                                dict((k.strip(), v.strip()) for k, v in (x.split("=", 1) for x in items[1:] if "=" in x)))
            cls.order.append(name)
        cls.filters = {}
        for line in cls.sections["Remote Filter"]:
            name, rest = [x.strip() for x in line.split("=", 1)]
            cls.filters[name] = re.fullmatch(r'NameRegex, FilterKey = "(.*)"', rest).group(1)

    def test_filters(self):
        """52 条：六个地区 × 宽严 × 四档，加其他地区四档；正则 = 地区正则开头插上档的条件。"""
        want = {}
        strict, wide = self.m.node_regexes_strict(), self.m.node_regexes()
        for r in ORDER:
            for t in TIER_ORDER:
                for w in (False, True):
                    base = (wide if (w or r == "other") else strict)[r]
                    want[loon_filter(r, t, w)] = "(?i)^" + NO_PH + COND[t] + base[len("(?i)^"):]
        self.assertEqual(len(want), 52)
        self.assertEqual(self.filters, want)

    def test_groups_in_order_with_icons(self):
        biz = [g.name for g in self.m.groups if g.name != "Copilot"]
        self.assertEqual(self.order[:len(biz)], biz)
        self.assertEqual(len(self.order), 79)
        for name, (_, _, params) in self.groups.items():
            self.assertTrue(params.get("img-url", "").startswith("https://raw.githubusercontent.com/ixxooxo-alt/icon/main/256px/"), name)

    def test_manual_layers(self):
        """手动层：按档的宽筛选，最后是这个地区的占位节点（2026-12-13 使用者定的：不放的话空组可能被当成直连）。"""
        for r in ORDER:
            self.assertEqual(self.groups[REGION[r] + "·手动"][:2],
                             ("select", [loon_filter(r, t, True) for t in TIER_ORDER] + [REGION[r] + "·无可用节点"]), r)
        for r in HOME_REGIONS:
            self.assertEqual(self.groups[REGION[r] + "家宽·手动"][:2],
                             ("select", [loon_filter(r, t, True) for t in TIER_ORDER[1:]] + [REGION[r] + "·无可用节点"]), r)

    def test_placeholders(self):
        """七个占位节点，连本机 1 号端口；任何筛选都不挑中它们。"""
        want = [REGION[r] + "·无可用节点 = HTTP,127.0.0.1,1" for r in ORDER]
        self.assertEqual(self.sections["Proxy"], want)
        for name in (REGION[r] + "·无可用节点" for r in ORDER):
            self.assertEqual([k for k, v in self.filters.items() if re.search(v, name)], [], name)

    def pool(self, r, tiers=TIER_ORDER, manual=None):
        return [manual or REGION[r] + "·手动"] + [loon_filter(r, t, False) for t in tiers]

    def check_fallback(self, name, members):
        kind, got, params = self.groups[name]
        self.assertEqual((kind, got), ("fallback", members), name)
        self.assertEqual((params["interval"], params["max-timeout"], params["url"]),
                         ("480", "5000", "http://www.gstatic.com/generate_204"), name)

    def test_fallback_groups_are_flat(self):
        """地区组、家宽组、跨地区轮换：故障转移组，成员全部写平（总框架第五节 Loon）。"""
        for r in ORDER:
            self.check_fallback(REGION[r] + "·故障转移", self.pool(r))
        for r in HOME_REGIONS:
            self.check_fallback(REGION[r] + "家宽", self.pool(r, TIER_ORDER[1:], REGION[r] + "家宽·手动"))
        for i, r in enumerate(ORDER):
            self.check_fallback(REGION[r], sum((self.pool(x) for x in ORDER[i:] + ORDER[:i]), []))
        nh = [x for x in ORDER if x != "hk"]
        for i, r in enumerate(nh):
            self.check_fallback(REGION[r] + "·无港", sum((self.pool(x) for x in nh[i:] + nh[:i]), []))
        # 例：日本这条从日本开始，最后是台湾
        self.assertEqual(self.groups["日本"][1][:2], ["日本·手动", "F-JP-NORMAL"])
        self.assertEqual(self.groups["日本"][1][-5:], self.pool("tw"))

    def test_business_groups(self):
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.groups[name][:2], ("select", want), name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.groups[name][1], [first] + [x for x in STANDARD if x != first], name)

    def test_routing_same_as_simple(self):
        """规则和简易版一样：用例和每条产品规则的主机，在两份 Loon 配置里去向相同；只有 Copilot 的变成其他 AI。"""
        import emulate
        from helpers import load_yaml
        simple = emulate.parse_loon(self.files["loon/loon-simple.conf"])
        home_conf = emulate.parse_loon(self.text)
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"), ads_on=True)
        conns = [emulate.Conn(host=c.get("host"), ip=c.get("ip")) for c in load_yaml("cases.yaml")["cases"]]
        for s in self.m.services:
            for r in s.rules:
                if r.kind in ("domain", "suffix"):
                    conns.append(emulate.Conn(host=r.value))
        moved = 0
        for c in conns:
            a = emulate.loon_route(simple, c, fx)
            b = emulate.loon_route(home_conf, c, fx)
            if a == "Copilot":
                self.assertEqual(b, "其他 AI", c)
                moved += 1
            else:
                self.assertEqual(b, a, c)
        self.assertGreater(len(conns), 1000)
        self.assertGreater(moved, 10)


class NodeNameTool(unittest.TestCase):
    """tools/check_node_names.py --home：每个地区各档几个节点、贵档的节点列出来。"""

    def test_home_report(self):
        import contextlib
        import io
        import os
        import sys
        import tempfile
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import check_node_names
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "names.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("香港 01\n香港 家宽 01\n日本 蜂窩 02\n美国 家宽 星链\n英国 家宽\n剩余流量：1 GB\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = check_node_names.main([p, "--public", "--home"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        for line in ["  香港：普通 1，家宽 1，蜂窝 0，星链 0", "  日本：普通 0，家宽 0，蜂窝 1，星链 0",
                     "  美国：普通 0，家宽 0，蜂窝 0，星链 1", "  其他地区：普通 0，家宽 1，蜂窝 0，星链 0",
                     "  香港 · 家宽：香港 家宽 01", "  日本 · 蜂窝：日本 蜂窩 02", "  美国 · 星链：美国 家宽 星链",
                     "  其他地区 · 家宽：英国 家宽"]:
            self.assertIn(line + "\n", out)
        self.assertNotIn("剩余流量", out.split("== 家宽版")[1])


if __name__ == "__main__":
    unittest.main()
