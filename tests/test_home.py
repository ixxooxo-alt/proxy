"""家宽版（2026-12-13，handoff/notes/r23_design/总框架.md）：五端共用的部分——节点分档、组的结构、Copilot 并进其他 AI。
期望按使用者 2026-12-13 的原话人工写在下面，不从生成结果反推。各端的产物做出来以后，再加各端自己的检查。

档：名字里有“家宽 / 家寬 / 住宅”是家宽档，“蜂窝 / 蜂窩”是蜂窝档，“星链 / 星鏈”是星链档，都没有是普通档；
一个名字里有几档的词，按更贵的那档算（星链 > 蜂窝 > 家宽）。“住宅”从 2026-12-24 起算家宽（使用者定的）；别的叫法（Residential、Starlink、只写 5G）不认。"""
import copy
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest

from helpers import model_and_plan
from generator import emit_qx, groups, home
from generator.model import SourceError
from test_regions import expected_short

# ---- 人工写的期望 ----
WORDS = {"home": ["家宽", "家寬", "住宅"], "cell": ["蜂窝", "蜂窩"], "sat": ["星链", "星鏈"]}
TIER_SAMPLES = [
    ("香港 01", "normal"), ("香港 IPLC 01", "normal"), ("日本 普通 01", "normal"),
    ("香港 家宽 01", "home"), ("香港 家寬 01", "home"), ("香港 住宅 01", "home"), ("美国 01 原生住宅", "home"), ("家宽 香港 01", "home"),
    ("日本 蜂窝 01", "cell"), ("日本 蜂窩 01", "cell"), ("美国 星链 01", "sat"), ("美国 星鏈 01", "sat"),
    ("新加坡 家宽 蜂窝 01", "cell"), ("台湾 蜂窝 家宽", "cell"), ("韩国 星链 家宽", "sat"), ("美国 家宽 蜂窝 星链", "sat"),
    ("美国 蜂窝 星鏈", "sat"),
    ("日本 住宅 01", "home"), ("韩国 住宅 蜂窝 01", "cell"), ("日本 Residential 01", "normal"), ("美国 Starlink 01", "normal"), ("香港 5G 01", "normal"),
]
TIER_ORDER = ["normal", "home", "cell", "sat"]
REGION = {"hk": "香港", "tw": "台湾", "jp": "日本", "sg": "新加坡", "kr": "韩国", "us": "美国", "other": "其他地区"}
ORDER = ["hk", "tw", "jp", "sg", "kr", "us", "other"]                  # 地区的统一先后（国外默认列表的先后）
HOME_REGIONS = ["sg", "tw", "jp", "us", "kr"]                          # Claude 列表里的顺序
STANDARD = ["国外默认", "香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区", "国内直连"]
NO_DIRECT = ["国外默认", "香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
EXPECT_MEMBERS = {
    "国外默认": ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"],          # 后面另接全部节点（12-22 使用者定的）
    "OpenAI": ["台湾", "日本", "新加坡", "韩国", "美国", "其他地区"],                     # 组里不放香港节点（12-22）：国外默认里有全部节点，也去掉
    "Claude": ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"],   # 12-19 去掉国外默认，12-22 去掉其他地区、定下先后（docs/06）
    "Grok": NO_DIRECT, "Google AI": NO_DIRECT, "其他 AI": NO_DIRECT,
    "PayPal": ["美国家宽·手动"],                                   # 用的那个挂了不自动换（12-28 使用者定的：“不换”）；圈叉的节点直接在 PayPal 里
    "广告拦截": ["REJECT", "DIRECT"], "国内直连": ["DIRECT"],
}
DEFAULT_FIRST = {"Apple AI": "国内直连", "Bilibili 港澳台": "国内直连", "Apple": "国内直连", "Apple Music/TV": "国内直连",
                 "Apple Push": "国内直连", "Hulu US": "美国", "Hulu Japan": "日本", "Abema": "日本", "DMM": "日本",
                 "日本影音": "日本", "远程控制": "日本", "Bahamut": "台湾"}
INTERVAL = 300                                                         # “改成 5 分钟试一下吧”（12-13 先定的是“8 分钟测一次吧”）
# 42 个业务组的名字和先后，手写（家宽版审核第 3 轮 §3.4：以前其余 21 个组名取自模型，测试名单也从同一个模型筛，
# 只核总数 42；现在逐个对名字，增、删、换、写错一个都会报出来）
BUSINESS = ["国外默认", "OpenAI", "Claude", "Grok", "Google AI", "Apple AI", "其他 AI",
            "YouTube", "Netflix", "Disney+", "Max", "Prime Video", "Hulu US", "Hulu Japan", "Abema", "DMM", "日本影音",
            "Spotify", "TikTok", "Twitch", "Bilibili 港澳台", "Bahamut", "其他流媒体",
            "Telegram", "X", "Meta 社交", "WhatsApp", "LINE", "Discord", "Reddit", "LinkedIn",
            "Apple", "Apple Music/TV", "Apple Push", "Google", "Microsoft", "GitHub", "开发下载", "远程控制",
            "PayPal", "广告拦截", "国内直连"]
# 界面上的先后（2026-12-24 使用者定的：常用的组和选节点的组挪到最前面）：这五个，Claude、PayPal 用的家宽手动层，地区手动层，再是其余的业务组
FRONT = ["Claude", "OpenAI", "Google AI", "PayPal", "国外默认"]
MANUAL = [REGION[r] + "家宽·手动" for r in HOME_REGIONS] + [REGION[r] + "·手动" for r in ORDER]
VISIBLE = FRONT + MANUAL + [x for x in BUSINESS if x not in FRONT]
PH_ORDER = HOME_REGIONS + ["hk", "other"]                              # 占位节点按第一次用到的先后写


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


def problems_of(files, rel, spec):
    """写盘前检查对 rel 这一份报的问题。只交给它这一份和对应的简易版：check_outputs 查一份家宽版只看这两份
    （generator/verify.py），把三十份都交给它、每个用例重查一遍要多花几分钟（2026-12-22 对过，报的一字不差）。
    圈叉家宽版的配置和自动换节点的小脚本互相对着查，一起交。"""
    from generator import verify
    need = {rel, rel.replace("-jiakuan", "-simple")} | ({QX, QX.replace("-jiakuan", "-simple"), QX_SWITCH} if rel in (QX, QX_SWITCH) else set())
    return [x for x in verify.check_outputs({r: files[r] for r in need if r in files}, None, spec) if x.startswith(rel)]


class Tiers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m, cls.hm, cls.gs = setup_model()
        cls.rx = {f.label: re.compile(f.regex) for g in cls.gs for f in list(g.tiered) + list(g.after_placeholder)}
        cls.all_rx = [(g.name, re.compile(g.nodes.regex)) for g in cls.gs if g.nodes is not None]

    def test_hand_written_samples(self):
        for name, want in TIER_SAMPLES:
            self.assertEqual(my_tier(name), want, name)
            self.assertEqual(home.classify_tier(self.hm, name), want, name)

    def test_every_filter_is_there(self):
        # 2026-12-14（审核第 1 轮 F01）起：按档的只有严的一套（手动层和地区组共用）；名字说不清落地的另有一条
        # （u-地区-all；家宽手动层 u-地区-home），排在手动层的占位后面。其他地区宽严相同，没有这一条
        want = ({f"{r}-{t}" for r in ORDER for t in TIER_ORDER} | {f"u-{r}-all" for r in ORDER if r != "other"}
                | {f"u-{r}-home" for r in HOME_REGIONS})
        self.assertEqual(set(self.rx), want)

    def test_all_nodes_filter(self):
        """全部节点那一条（2026-12-22 使用者定的）：只有国外默认有；提示行和占位节点不收，别的都收（说不清落地的也收）。"""
        self.assertEqual([name for name, _ in self.all_rx], ["国外默认"])
        rx = self.all_rx[0][1]
        for name in ("香港 01", "台湾 05 家宽", "英国 01", "香港-台湾 中继 家宽", "美国 星链 01", "Test Node"):
            self.assertTrue(rx.search(name), name)
        for name in ("剩余流量：99.5 GB", "套餐到期：2027-01-01") + tuple(v + "·无可用节点" for v in REGION.values()):
            self.assertFalse(rx.search(name), name)

    def matches(self, name, unsure):
        return sorted(k for k, v in self.rx.items() if k.startswith("u-") == unsure and v.search(name))

    def test_region_samples_times_tier_words(self):
        """节点名样本（tests/node_names.yaml）× 每个档的词：按档的按严的地区；说不清落地的（宽有严无）只进 u- 那条，
        家宽手动层那条另要名字带家宽、蜂窝、星链；两者合起来正好是宽的地区（手动层能选到的和以前一样多）。"""
        wide, strict = expected_short()
        checked = 0
        for base in wide:
            for extra in ["", " 家宽", " 家寬", " 住宅", " 蜂窝", " 蜂窩", " 星链", " 星鏈", " 家宽 蜂窝", " 蜂窝 星链"]:
                name = base + extra
                t = my_tier(name)
                auto_regions = strict[base] + (["other"] if "other" in wide[base] else [])       # 其他地区只有一条，宽严不分
                auto_want = sorted(f"{r}-{t}" for r in auto_regions)
                unsure_regions = [r for r in wide[base] if r not in auto_regions]
                unsure_want = sorted([f"u-{r}-all" for r in unsure_regions]
                                     + [f"u-{r}-home" for r in unsure_regions if r in HOME_REGIONS and t != "normal"])
                if name.endswith("·无可用节点"):           # 占位节点（2026-12-13）：家宽版的筛选一律不收
                    unsure_want, auto_want = [], []
                self.assertEqual(self.matches(name, True), unsure_want, name)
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
        hidden = [REGION[r] for r in ORDER] + [REGION[r] + "家宽" for r in HOME_REGIONS]
        self.assertEqual([g.name for g in self.gs if not g.hidden], VISIBLE)
        self.assertEqual([g.name for g in self.gs if g.hidden], hidden)
        self.assertEqual(len(biz), 42)
        self.assertEqual(biz, BUSINESS)

    def test_business_members(self):
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.by[name].members, want, name)
            self.assertEqual(self.by[name].kind, "select", name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.by[name].members, [first] + [x for x in STANDARD if x != first], name)
        special = set(EXPECT_MEMBERS) | set(DEFAULT_FIRST)
        for name in BUSINESS:                       # 第 3 轮 §3.4：按手写的名单走，不按模型里的组
            if name not in special:
                self.assertEqual(self.by[name].members, STANDARD, name)

    def test_region_groups(self):
        """地区组：先用手动层固定的节点；挂了按 普通 → 家宽 → 蜂窝 → 星链 从上往下取第一个能用的；不跨地区
        （2026-12-22 使用者定的：每个地区组只放自己地区的节点，所有软件都一样）。"""
        for r in ORDER:
            man, pool = self.by[f"{REGION[r]}·手动"], self.by[REGION[r]]
            # 手动层（2026-12-14 起）：严的按档 → 占位 → 说不清落地的（没点过时不会用上它们）
            self.assertEqual((man.kind, man.members, [f.label for f in man.tiered], man.placeholder,
                              [f.label for f in man.after_placeholder]),
                             ("select", [], [f"{r}-{t}" for t in TIER_ORDER], REGION[r] + "·无可用节点",
                              [] if r == "other" else [f"u-{r}-all"]), r)
            self.assertEqual((pool.kind, pool.members, [f.label for f in pool.tiered], pool.interval_s),
                             ("fallback", [f"{REGION[r]}·手动"], [f"{r}-{t}" for t in TIER_ORDER], INTERVAL), r)

    def test_home_groups(self):
        """家宽组：只有家宽、蜂窝、星链；全挂了连不上（不跨地区，不换普通档）。"""
        for r in HOME_REGIONS:
            man, g = self.by[f"{REGION[r]}家宽·手动"], self.by[f"{REGION[r]}家宽"]
            self.assertEqual((man.kind, man.members, [f.label for f in man.tiered], man.placeholder,
                              [f.label for f in man.after_placeholder]),
                             ("select", [], [f"{r}-{t}" for t in TIER_ORDER[1:]], REGION[r] + "·无可用节点", [f"u-{r}-home"]), r)
            self.assertEqual((g.kind, g.members, [f.label for f in g.tiered], g.interval_s),
                             ("fallback", [f"{REGION[r]}家宽·手动"], [f"{r}-{t}" for t in TIER_ORDER[1:]], INTERVAL), r)

    def test_foreign_default_has_all_nodes(self):
        """国外默认（2026-12-22 使用者定的，同简易版）：七个地区组，后面接全部节点；别的业务组不直接放节点。"""
        g = self.by["国外默认"]
        self.assertEqual((g.kind, g.members, g.nodes.label), ("select", [REGION[r] for r in ORDER], "all"))
        self.assertEqual([x.name for x in self.gs if x.nodes is not None], ["国外默认"])
        for x in self.gs:
            if not x.hidden and not x.name.endswith("·手动"):
                self.assertEqual((x.tiered, x.placeholder, x.after_placeholder), ([], "", []), x.name)

    def test_nothing_crosses_regions(self):
        """自动换的组里没有别的组，只有自己的手动层：从一个地区换到另一个地区的组不再有（2026-12-22）。"""
        for g in self.gs:
            if g.kind != "select":
                self.assertEqual(g.members, [g.name + "·手动"], g.name)
                self.assertEqual({f.label.rsplit("-", 1)[0] for f in g.tiered}, {g.region}, g.name)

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
            # 2026-12-19 使用者（docs/06 第 35 项 ①）：国外默认里有香港和全部节点，Claude 不能有它
            "Claude with foreign default": lambda h: h["groups"]["Claude"]["members"].append("国外默认"),
            "Claude with a region group": lambda h: h["groups"]["Claude"]["members"].append("台湾"),
            "OpenAI with Hong Kong": lambda h: h["groups"]["OpenAI"]["members"].append("香港"),
            # 2026-12-22 使用者：OpenAI 的组里不放香港节点；国外默认后面接着全部节点，香港的也在里面
            "OpenAI with foreign default": lambda h: h["groups"]["OpenAI"]["members"].append("国外默认"),
            "PayPal with others": lambda h: h["groups"]["PayPal"]["members"].append("美国"),
            # 2026-12-28 使用者：“不换”——“美国家宽”会自动换
            "PayPal that switches by itself": lambda h: h["groups"]["PayPal"].__setitem__("members", ["美国家宽"]),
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
# 档的条件，照使用者的话手写（插在地区正则的 (?i)^ 后面，前面先排除占位节点“地区名·无可用节点”）。
# “名字里有”写成双重否定 (?!(?!…))，不用 (?=…)：项目给各端定的正则写法不许有等号（审核第 1 轮 F07，2026-12-14）
NO_PH = "(?!.*·无可用节点$)"
COND = {"normal": "(?!.*(?:家宽|家寬|住宅|蜂窝|蜂窩|星链|星鏈))",
        "home": "(?!(?!.*(?:家宽|家寬|住宅)))(?!.*(?:蜂窝|蜂窩|星链|星鏈))",
        "cell": "(?!(?!.*(?:蜂窝|蜂窩)))(?!.*(?:星链|星鏈))",
        "sat": "(?!(?!.*(?:星链|星鏈)))"}
ANY_HOME = "(?!(?!.*(?:家宽|家寬|住宅|蜂窝|蜂窩|星链|星鏈)))"


def all_rx(m):
    """国外默认用的全部节点（2026-12-22）：简易版同一条，开头排除占位节点。"""
    return "(?i)^" + NO_PH + m.short_rx.any[len("(?i)^"):]


def loon_filter(r, t):
    return f"F-{UP[r]}-{TIER_UP[t]}"


def loon_unsure(r, home_only=False):
    """名字说不清落地的（宽有严无）：手动层排在占位节点后面，只供手选（审核第 1 轮 F01，2026-12-14）。"""
    return f"F-{UP[r]}-UNSURE" + ("-HOME" if home_only else "")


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
        """47 条：七个地区 × 四档（名字只指向这个地区的；其他地区宽严相同），加不分档的七条（X·手动 用，2026-12-26 起）、六个地区说不清落地的、
        五个家宽地区说不清落地的家宽类、国外默认用的全部节点（F-ALL，2026-12-22 起）。
        正则 = 地区正则开头插上档的条件；说不清落地的 = 宽的地区正则开头插上“严的不成立”。都没有等号（F07）。"""
        want = {}
        strict, wide = self.m.short_rx.strict, self.m.short_rx.loose
        for r in ORDER:
            base = (wide if r == "other" else strict)[r]
            for t in TIER_ORDER:
                want[loon_filter(r, t)] = "(?i)^" + NO_PH + COND[t] + base[len("(?i)^"):]
            want[f"F-{UP[r]}-LIST"] = "(?i)^" + NO_PH + base[len("(?i)^"):]
            if r != "other":
                tail = "(?!" + strict[r][len("(?i)^"):] + ")" + wide[r][len("(?i)^"):]
                want[loon_unsure(r)] = "(?i)^" + NO_PH + tail
                if r in HOME_REGIONS:
                    want[loon_unsure(r, True)] = "(?i)^" + NO_PH + ANY_HOME + tail
        want["F-ALL"] = all_rx(self.m)
        self.assertEqual(len(want), 47)
        self.assertEqual(self.filters, want)
        for name, rx in self.filters.items():
            self.assertNotIn("=", rx, name)

    def test_groups_in_order_with_icons(self):
        self.assertEqual(self.order, VISIBLE + [REGION[r] for r in ORDER] + [REGION[r] + "家宽" for r in HOME_REGIONS])
        self.assertEqual(len(self.order), 66)       # 2026-12-22 起地区组只有自己地区的节点，没有“X·无港”
        for name, (_, _, params) in self.groups.items():
            self.assertTrue(params.get("img-url", "").startswith("https://raw.githubusercontent.com/ixxooxo-alt/icon/main/256px/"), name)

    def test_manual_layers(self):
        """手动层（2026-12-14 审核第 1 轮 F01 起）：名字只指向这个地区的，再是这个地区的占位节点，最后是名字说不清落地的。
        没点过时用排第一的：只有说不清落地的节点时，排第一的是占位（连不上），不会被自动用上（2026-10-04 使用者定：只进手动组）。
        X·手动 里名字只指向这个地区的只写一条筛选（2026-12-26 使用者在 Mac 上提的：一个机场整批列完再列下一个；分档写几条，两个机场就
        一段一段地交错）；X家宽·手动 仍按档。"""
        for r in ORDER:
            self.assertEqual(self.groups[REGION[r] + "·手动"][:2],
                             ("select", [f"F-{UP[r]}-LIST", REGION[r] + "·无可用节点"] + ([] if r == "other" else [loon_unsure(r)])), r)
        for r in HOME_REGIONS:
            self.assertEqual(self.groups[REGION[r] + "家宽·手动"][:2],
                             ("select", [loon_filter(r, t) for t in TIER_ORDER[1:]] + [REGION[r] + "·无可用节点", loon_unsure(r, True)]), r)

    def test_placeholders(self):
        """七个占位节点，连本机 1 号端口；任何筛选都不挑中它们。"""
        want = [REGION[r] + "·无可用节点 = HTTP,127.0.0.1,1" for r in PH_ORDER]
        self.assertEqual(self.sections["Proxy"], want)
        for name in (REGION[r] + "·无可用节点" for r in ORDER):
            self.assertEqual([k for k, v in self.filters.items() if re.search(v, name)], [], name)

    def pool(self, r, tiers=TIER_ORDER, manual=None):
        return [manual or REGION[r] + "·手动"] + [loon_filter(r, t) for t in tiers]

    def check_fallback(self, name, members):
        kind, got, params = self.groups[name]
        self.assertEqual((kind, got), ("fallback", members), name)
        self.assertEqual((params["interval"], params["max-timeout"], params["url"]),
                         (str(INTERVAL), "5000", "http://www.gstatic.com/generate_204"), name)

    def test_fallback_groups(self):
        """地区组、家宽组：故障转移组，先是自己的手动层，再是本地区按档的筛选（别的地区的一项都没有，2026-12-22 使用者定的）；
        最后再放一个本地区的占位节点（审核第 1 轮 F06，2026-12-14：Loon 若忽略组里的 X·手动、筛选又都空，组里还剩它，不是空组）。"""
        ph = {r: REGION[r] + "·无可用节点" for r in ORDER}
        for r in HOME_REGIONS:
            self.check_fallback(REGION[r] + "家宽", self.pool(r, TIER_ORDER[1:], REGION[r] + "家宽·手动") + [ph[r]])
        for r in ORDER:
            self.check_fallback(REGION[r], self.pool(r) + [ph[r]])
        # 例（使用者 12-22 看的就是这一组）：台湾组里只有台湾的
        self.assertEqual(self.groups["台湾"][1], ["台湾·手动", "F-TW-NORMAL", "F-TW-HOME", "F-TW-CELL", "F-TW-SAT", "台湾·无可用节点"])
        for name, (kind, mem, _) in self.groups.items():
            if kind == "fallback":
                self.assertFalse([x for x in mem if "UNSURE" in x], name)     # 说不清落地的不进自动换的组

    def test_business_groups(self):
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.groups[name][:2], ("select", want + (["F-ALL"] if name == "国外默认" else [])), name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.groups[name][1], [first] + [x for x in STANDARD if x != first], name)
        self.assertEqual([name for name, (_, mem, _) in self.groups.items() if "F-ALL" in mem], ["国外默认"])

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


# ---- Stash（第 3 步） ----
STASH = "stash/stash-jiakuan.yaml"
BUILTIN = "(?!(?:DIRECT|REJECT|REJECT-DROP)$)"
TIER_NAME = {"normal": "普通", "home": "家宽", "cell": "蜂窝", "sat": "星链"}
ICON = "https://raw.githubusercontent.com/ixxooxo-alt/icon/main/256px/"


def stash_filter(base, r, cond):
    """照总框架第五节 2 手写：(?i)^ + 不选内置策略 +（本地区的占位节点 | 不收占位 + 档的条件 + 地区正则的其余部分）。"""
    return "(?i)^" + BUILTIN + "(?:" + REGION[r] + "·无可用节点$|" + NO_PH + cond + base[len("(?i)^"):] + ")"


def tier_pool(r, t):
    return f"{REGION[r]}·{TIER_NAME[t]}档"


class LoonDeviceNotes(unittest.TestCase):
    """第三轮真机（2026-12-20、21 iPhone，docs/08）看到的三件事写进 Loon 家宽版文件头：手动层再点一个能用的，地区组要等下一次检查
    （或对地区组点测速）才跟回来；换组不断旧连接（disconnect-on-policy-change = false，第 34 项 ①）；碰到占位节点要等约 10–50 秒。
    只写进 Loon 的文件头（别的端没测）；不逐字比对，只查这几件事都在、在文件头里。"""

    def test_loon_header_has_the_device_notes(self):
        from helpers import outputs
        files = outputs()
        head = files[LOON].split("\n[General]\n", 1)[0]
        for words in ("不会马上跟回来", "下一次检查", "点一下测速", "disconnect-on-policy-change = false", "关掉 VPN 再打开",
                      "10–50 秒"):
            self.assertIn(words, head, words)
        self.assertIn("disconnect-on-policy-change = false", files[LOON].split("\n[General]\n", 1)[1].split("\n[", 1)[0])
        for other in ("stash/stash-jiakuan.yaml", "mihomo/mihomo-jiakuan-profile.yaml", "quantumultx/quantumultx-jiakuan.conf"):
            self.assertNotIn("点一下测速", files[other], other)


class Stash(unittest.TestCase):
    """组套组：X·手动、X家宽·手动是选择组（一条宽筛选）；每个地区每档一个藏起来的故障转移小组（一条严筛选）；
    地区组 = [X·手动, 自己地区的四个小组]，家宽组 = [X家宽·手动, 家宽、蜂窝、星链小组]；没有跨地区的组（2026-12-22 起）。
    国外默认写明七个地区组，再用 use 引用订阅接全部节点（同简易版）。
    每个筛选组用 include-all + filter，另外选中本地区的占位节点（Stash 文档：空组当直连）。手动层只一条宽筛选，
    按文档占位排在订阅的节点前面。"""

    @classmethod
    def setUpClass(cls):
        import yaml
        from helpers import outputs
        cls.files = outputs()
        cls.text = cls.files[STASH]
        cls.conf = yaml.safe_load(cls.text)
        cls.m = model_and_plan()[0]
        cls.groups = {g["name"]: g for g in cls.conf["proxy-groups"]}
        cls.order = [g["name"] for g in cls.conf["proxy-groups"]]
        cls.wide, cls.strict = cls.m.short_rx.loose, cls.m.short_rx.strict

    def test_placeholders(self):
        want = [{"name": REGION[r] + "·无可用节点", "type": "http", "server": "127.0.0.1", "port": 1,
                 "benchmark-url": "http://www.gstatic.com/generate_204", "benchmark-timeout": 5} for r in PH_ORDER]
        self.assertEqual(self.conf["proxies"], want)

    def check_filter_group(self, name, kind, rx, hidden, r):
        g = dict(self.groups[name])
        icon = g.pop("icon", None)
        want = {"name": name, "type": kind, "include-all": True, "filter": rx, "exclude-type": "Direct"}
        if hidden:
            want.update({"hidden": True, "interval": INTERVAL, "lazy": True})
        else:
            want["interval"] = 3600
        self.assertEqual(g, want, name)
        # 各档小组藏起来，不配图标；手动层有自己的图
        self.assertEqual(icon is None, hidden, name)
        holders = [p["name"] for p in self.conf["proxies"]]
        self.assertEqual([h for h in holders if re.search(rx, h)], [REGION[r] + "·无可用节点"], name)

    def test_filter_groups(self):
        for r in ORDER:
            self.check_filter_group(REGION[r] + "·手动", "select", stash_filter(self.wide[r], r, ""), False, r)
            for t in TIER_ORDER:
                base = self.strict.get(r) or self.wide[r]
                self.check_filter_group(tier_pool(r, t), "fallback", stash_filter(base, r, COND[t]), True, r)
        for r in HOME_REGIONS:
            self.check_filter_group(REGION[r] + "家宽·手动", "select", stash_filter(self.wide[r], r, ANY_HOME), False, r)

    def test_samples_land_in_their_tier(self):
        """“地区名 + 档的词 + 01”只进本地区的手动层和它那一档的小组（家宽、蜂窝、星链的还进家宽手动层）；占位节点只进本地区的。"""
        words = {"normal": "", "home": "家宽", "cell": "蜂窩", "sat": "星链"}
        sample_region = dict(REGION, other="英国")
        flt = {n: g["filter"] for n, g in self.groups.items() if "filter" in g and n != "国外默认"}
        for r in ORDER:
            for t in TIER_ORDER:
                name = f"{sample_region[r]} {words[t]} 01".replace("  ", " ")
                want = {REGION[r] + "·手动", tier_pool(r, t)}
                if t != "normal" and r in HOME_REGIONS:
                    want.add(REGION[r] + "家宽·手动")
                self.assertEqual({n for n, rx in flt.items() if re.search(rx, name)}, want, name)

    def check_fallback(self, name, members):
        g = dict(self.groups[name])
        self.assertTrue(g.pop("icon").startswith(ICON), name)
        self.assertEqual(g, {"name": name, "type": "fallback", "hidden": True, "proxies": members,
                             "interval": INTERVAL, "lazy": True}, name)

    def test_nested_groups(self):
        for r in HOME_REGIONS:
            self.check_fallback(REGION[r] + "家宽", [REGION[r] + "家宽·手动"] + [tier_pool(r, t) for t in TIER_ORDER[1:]])
        for r in ORDER:
            self.check_fallback(REGION[r], [REGION[r] + "·手动"] + [tier_pool(r, t) for t in TIER_ORDER])

    def test_foreign_default(self):
        """国外默认（2026-12-22 使用者定的，同简易版）：写明七个地区组，节点用 use 引用订阅再按 filter 筛（不用 include-all：
        GPT 在 5.0.0 上看到 proxies + include-all 丢了写明的成员）；不收占位节点、内置策略。"""
        g = dict(self.groups["国外默认"])
        self.assertTrue(g.pop("icon").startswith(ICON))
        rx = "(?i)^" + BUILTIN + all_rx(self.m)[len("(?i)^"):]
        self.assertEqual(g, {"name": "国外默认", "type": "select", "proxies": EXPECT_MEMBERS["国外默认"], "use": ["订阅1"],
                             "filter": rx, "exclude-type": "Direct", "interval": 3600})
        for name in ("DIRECT", "reject", "剩余流量：99.5 GB") + tuple(p["name"] for p in self.conf["proxies"]):
            self.assertFalse(re.search(rx, name), name)
        self.assertEqual([x["name"] for x in self.conf["proxy-groups"] if "use" in x], ["国外默认"])

    def test_order_counts_and_business_groups(self):
        pools = [tier_pool(r, t) for r in ORDER for t in TIER_ORDER]
        auto = [REGION[r] for r in ORDER] + [REGION[r] + "家宽" for r in HOME_REGIONS]
        self.assertEqual(self.order, VISIBLE + pools + auto)
        self.assertEqual((len(self.order), len(VISIBLE), len(pools) + len(auto)), (94, 54, 40))
        for name in BUSINESS[1:]:                   # 国外默认在 test_foreign_default 里查
            g = dict(self.groups[name])
            self.assertTrue(g.pop("icon").startswith(ICON), name)
            self.assertEqual((g["type"], g["interval"], set(g) - {"name", "type", "proxies", "interval"}), ("select", 3600, set()), name)
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.groups[name]["proxies"], want, name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.groups[name]["proxies"], [first] + [x for x in STANDARD if x != first], name)

    def test_routing_same_as_simple(self):
        """规则和 Stash 简易版一样：用例和每条产品规则的主机去向相同；只有 Copilot 的变成其他 AI。"""
        import emulate
        from helpers import load_yaml
        simple = emulate.parse_stash(self.files["stash/stash-simple.yaml"])
        home_conf = emulate.parse_stash(self.text)
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"), ads_on=True)
        conns = [emulate.Conn(host=c.get("host"), ip=c.get("ip")) for c in load_yaml("cases.yaml")["cases"]]
        for s in self.m.services:
            for r in s.rules:
                if r.kind in ("domain", "suffix"):
                    conns.append(emulate.Conn(host=r.value))
        moved = 0
        for c in conns:
            a = emulate.stash_route(simple, c, fx)
            b = emulate.stash_route(home_conf, c, fx)
            if a == "Copilot":
                self.assertEqual(b, "其他 AI", c)
                moved += 1
            else:
                self.assertEqual(b, a, c)
        self.assertGreater(len(conns), 1000)
        self.assertGreater(moved, 10)

    def test_same_as_simple_outside_groups(self):
        """除了 proxy-groups、Copilot 的规则和占位节点的先后（家宽版按统一的地区顺序写，test_placeholders 查），其余部分和简易版逐项相同。"""
        import yaml
        simple = yaml.safe_load(self.files["stash/stash-simple.yaml"])
        for k in set(simple) | set(self.conf):
            if k in ("proxy-groups", "rules"):
                continue
            if k == "proxies":
                self.assertEqual(sorted(self.conf[k], key=str), sorted(simple[k], key=str))
                continue
            self.assertEqual(self.conf.get(k), simple.get(k), k)
        self.assertEqual([x.replace(",Copilot", ",其他 AI") for x in simple["rules"]], self.conf["rules"])


# ---- FlClash（mihomo，第 4 步） ----
MIHOMO = "mihomo/mihomo-jiakuan-profile.yaml"
MIHOMO_EXCLUDE = "direct|dns|reject|rematch"
AUTO = {"url": "https://www.gstatic.com/generate_204", "expected-status": "204", "interval": INTERVAL, "timeout": 5000,
        "lazy": True, "hidden": True}


def tier_rx(base, t):
    return "(?i)^" + NO_PH + COND[t] + base[len("(?i)^"):]


def ph_rx(r):
    """占位节点自己的那条筛选：照字面整名匹配（名字里没有正则的特殊字符）。"""
    return "^" + REGION[r] + "·无可用节点$"


def unsure_rx(strict, wide, r, home_only=False):
    """说不清落地的：宽的地区正则成立、严的不成立；家宽手动层只收名字带家宽、蜂窝、星链的。"""
    return ("(?i)^" + NO_PH + (ANY_HOME if home_only else "") + "(?!" + strict[r][len("(?i)^"):] + ")"
            + wide[r][len("(?i)^"):])


class Mihomo(unittest.TestCase):
    """手动层（2026-12-14 审核第 1 轮 F01 起）：选择组，写明的成员只有这个地区的占位节点；筛选（反引号连成一条）
    = 严的按档 → 占位节点自己的整名 → 说不清落地的，mihomo 按筛选的先后重排后，占位排在严的节点后面、说不清落地的前面；
    地区组 = [X·手动] + 自己地区的严筛选按档排，家宽组 = [X家宽·手动] + 家宽、蜂窝、星链；没有跨地区的组（2026-12-22 起）；
    国外默认写明七个地区组，后面用一条筛选接全部节点（同简易版）；
    按名字筛节点的组写 empty-fallback: REJECT（筛空了拒绝）；
    占位节点只写在手动层（地区组、家宽组不写）；另有藏起来的“境外DNS”。
    订阅上的健康检查 5 分钟（组上写的测试地址和订阅的相同，不另起测速任务）。"""

    @classmethod
    def setUpClass(cls):
        import yaml
        from helpers import outputs
        cls.files = outputs()
        cls.text = cls.files[MIHOMO]
        cls.conf = yaml.safe_load(cls.text)
        cls.simple = yaml.safe_load(cls.files["mihomo/mihomo-simple-profile.yaml"])
        cls.m = model_and_plan()[0]
        cls.groups = {g["name"]: g for g in cls.conf["proxy-groups"]}
        cls.order = [g["name"] for g in cls.conf["proxy-groups"]]
        cls.wide, cls.strict = cls.m.short_rx.loose, cls.m.short_rx.strict

    def check(self, name, want):
        g = dict(self.groups[name])
        self.assertTrue(g.pop("icon").startswith(ICON), name)
        self.assertEqual(g, want, name)

    def filter_group(self, name, kind, rxs, proxies=None):
        want = {"name": name, "type": kind}
        if proxies:
            want["proxies"] = proxies
        want.update({"include-all-providers": True, "filter": "`".join(rxs)})
        want.update({"empty-fallback": "REJECT", "exclude-type": MIHOMO_EXCLUDE})
        if kind == "fallback":
            want.update(AUTO)
            want["max-failed-times"] = 3
            want["hidden"] = want.pop("hidden")
        self.check(name, want)

    def test_header_migration_and_exceptions(self):
        """审核第 4 轮 D08、D01，第 5 轮 E03（2026-12-15）：文件头要写清楚从简易版换过来为什么要新建配置、实验里看到的例外
        （启动、恢复时手选的暂时被跳过）。2026-12-22 起没有跨地区的组：不能再留着“轮到下一个地区”的旧话。"""
        head = self.text.split("\nproxy-groups:")[0]
        for phrase in ("新建一个配置导入", "可能被带过来", "这个组直接排着的", "名字说不清落地的", "例外", "刚启动时",
                       "不会自动换到别的地区", "内存"):
            self.assertIn(phrase, head, phrase)
        for phrase in ("最长约 5 分钟", "轮到下一个地区", "再下一个地区", "跨地区轮换", "约 4.4 MB"):
            self.assertNotIn(phrase, head, phrase)
        self.assertNotIn("无港", self.text)
        self.assertNotIn("轮换", self.text)

    def test_providers(self):
        """订阅和简易版一样，只是健康检查 5 分钟一次（组上写的间隔不起作用，订阅上的就是自动组实际的检查间隔）。"""
        want = {k: dict(v) for k, v in self.simple["proxy-providers"].items()}
        for v in want.values():
            v["health-check"] = dict(v["health-check"], interval=INTERVAL)
        self.assertEqual(self.conf["proxy-providers"], want)
        self.assertEqual(self.conf["proxy-providers"]["订阅1"]["health-check"]["lazy"], True)
        # 2026-12-16 使用者选的“乙”：订阅上不写 override（override-expr 让 FlClash v0.9.6 整个订阅没有节点）
        self.assertTrue(all("override" not in v for v in self.conf["proxy-providers"].values()))
        self.assertNotIn("override-expr", self.text)
        self.assertNotIn("    override:", self.text)

    def test_manual_layers(self):
        """没点过时用重排后的第一个：有名字只指向这个地区的节点就是它，没有就是占位（连不上），
        不会是名字说不清落地的（2026-10-04 使用者定：它们只供手选）。"""
        for r in ORDER:
            base = self.strict.get(r) or self.wide[r]
            rxs = [tier_rx(base, t) for t in TIER_ORDER] + [ph_rx(r)]
            if r != "other":
                rxs.append(unsure_rx(self.strict, self.wide, r))
            self.filter_group(REGION[r] + "·手动", "select", rxs, [REGION[r] + "·无可用节点"])
        for r in HOME_REGIONS:
            rxs = [tier_rx(self.strict[r], t) for t in TIER_ORDER[1:]] + [ph_rx(r), unsure_rx(self.strict, self.wide, r, True)]
            self.filter_group(REGION[r] + "家宽·手动", "select", rxs, [REGION[r] + "·无可用节点"])

    def test_placeholders(self):
        """七个占位节点写在顶层 proxies，连本机 1 号端口；只有手动层写明了它（没有组用 include-all / include-all-proxies / use
        把顶层节点整个拉进来），家宽版自己的分档筛选也都不挑中它（NO_PH；“境外DNS”照抄简易版，只收订阅，看不到它）。"""
        self.assertEqual(self.conf["proxies"], [{"name": REGION[r] + "·无可用节点", "type": "http", "server": "127.0.0.1", "port": 1}
                                                for r in PH_ORDER])
        holders = {REGION[r] + "·无可用节点" for r in ORDER}
        for g in self.conf["proxy-groups"]:
            self.assertFalse({"include-all", "include-all-proxies", "use"} & set(g), g["name"])
            if set(g.get("proxies", [])) & holders:
                self.assertTrue(g["name"].endswith("·手动"), g["name"])
            if g["name"] == "境外DNS":
                continue
            for f in g.get("filter", "").split("`"):
                if f and not f.startswith("^"):
                    for r in ORDER:
                        self.assertFalse(re.search(f, REGION[r] + "·无可用节点"), (g["name"], r))

    def test_region_and_home_groups(self):
        for r in ORDER:
            base = self.strict.get(r) or self.wide[r]
            self.filter_group(REGION[r], "fallback", [tier_rx(base, t) for t in TIER_ORDER], [REGION[r] + "·手动"])
        for r in HOME_REGIONS:
            self.filter_group(REGION[r] + "家宽", "fallback", [tier_rx(self.strict[r], t) for t in TIER_ORDER[1:]],
                              [REGION[r] + "家宽·手动"])
        self.assertFalse([g["name"] for g in self.conf["proxy-groups"] if "exclude-filter" in g])
        self.assertNotIn("filter: &", self.text)          # 没有两个组用同一串筛选，不写锚点

    def test_foreign_default(self):
        """国外默认（2026-12-22 使用者定的，同简易版）：写明七个地区组，后面用一条筛选接全部节点。"""
        self.filter_group("国外默认", "select", [all_rx(self.m)], EXPECT_MEMBERS["国外默认"])

    def test_filters_stay_small(self):
        """按名字筛节点的正则每一段都很长（一段约 1 万字，里面有一百多个前后断言）。FlClash 0.9.6 自带的内核每一段都单独编译、
        一直占着内存（2026-12-22 量的：485 段约 861 MB、141 段约 272 MB，handoff/notes/r23_design/claude-first-2026-12-22/）。
        这里守住段数和文件大小。"""
        segments = sum(len(g["filter"].split("`")) for g in self.conf["proxy-groups"] if "filter" in g)
        self.assertEqual(segments, 116)
        self.assertLess(len(self.text.encode()), 1_800_000)

    def test_order_with_sample_nodes(self):
        """照 mihomo v1.19.31 GetProxies（groupbase.go）在测试里自己排一遍，用一批人工写的节点名、打乱先后：
        每个地区组按筛选重排以后 = X·手动 → 自己地区的普通、家宽、蜂窝、星链（各档里按订阅的先后），没有别的地区的节点；
        国外默认 = 七个地区组 → 订阅里的全部节点（按订阅的先后；提示行和占位节点不在里面）。"""
        word = {"normal": "", "home": " 家宽", "cell": " 蜂窝", "sat": " 星链"}
        place = dict(REGION, other="德国")
        nodes = [f"{place[r]}{word[t]} {i:02d}" for i in (1, 2) for t in TIER_ORDER for r in ORDER]
        nodes += ["美国 IPLC 03", "香港·无可用节点", "剩余流量：10 GB"]
        nodes = nodes[::3] + nodes[1::3] + nodes[2::3]          # 打乱：不按地区、不按档
        real = [n for n in nodes if "·" not in n and "流量" not in n]
        mine = {r: [n for n in real if n.startswith(place[r])] for r in ORDER}

        def get_proxies(g):
            own = list(g.get("proxies", []))
            regs = [re.compile(x) for x in g["filter"].split("`")]
            sub, seen = [], set()
            for rg in regs:                                      # 订阅这个来源：按筛选的先后取
                for n in nodes:
                    if rg.search(n) and n not in seen:
                        seen.add(n)
                        sub.append(n)
            allp = own + sub                                     # 组自己写的成员是另一个来源（不过筛选）
            if own and len(regs) > 1:                            # 两个以上来源、两条以上筛选：整体按筛选重排
                out, seen = [], set()
                for rg in regs:
                    for n in allp:
                        if rg.search(n) and n not in seen:
                            seen.add(n)
                            out.append(n)
                allp = out + [n for n in allp if n not in seen]
            return allp

        for r in ORDER:
            tiers = [[n for n in mine[r] if my_tier(n) == t] for t in TIER_ORDER]
            self.assertEqual(get_proxies(self.groups[REGION[r]]), [REGION[r] + "·手动"] + sum(tiers, []), r)
        self.assertEqual({r: len(v) for r, v in mine.items()}, {r: 8 + (r == "us") for r in ORDER})
        self.assertEqual(get_proxies(self.groups["国外默认"]), [REGION[r] for r in ORDER] + real)

    def test_foreign_dns_group(self):
        """“境外DNS”和简易版的一样（六个地区严筛选的并集，自动测速），只是检查间隔 5 分钟。"""
        s = {g["name"]: g for g in self.simple["proxy-groups"]}["境外DNS"]
        self.assertEqual(self.groups["境外DNS"], dict(s, interval=INTERVAL))
        self.assertEqual(self.order[-1], "境外DNS")

    def test_order_counts_and_business_groups(self):
        auto = [REGION[r] for r in ORDER] + [REGION[r] + "家宽" for r in HOME_REGIONS]
        self.assertEqual(self.order, VISIBLE + auto + ["境外DNS"])
        self.assertEqual((len(self.order), sum(1 for g in self.conf["proxy-groups"] if not g.get("hidden"))), (67, 54))
        for name in BUSINESS[1:]:                   # 国外默认在 test_foreign_default 里查
            g = dict(self.groups[name])
            self.assertTrue(g.pop("icon").startswith(ICON), name)
            self.assertEqual(set(g), {"name", "type", "proxies"}, name)
            self.assertEqual(g["type"], "select", name)
        for name, want in EXPECT_MEMBERS.items():
            self.assertEqual(self.groups[name]["proxies"], want, name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.groups[name]["proxies"], [first] + [x for x in STANDARD if x != first], name)

    def test_routing_same_as_simple(self):
        import emulate
        from helpers import load_yaml
        simple = emulate.parse_mihomo(self.files["mihomo/mihomo-simple-profile.yaml"])
        home_conf = emulate.parse_mihomo(self.text)
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"), ads_on=True)
        conns = [emulate.Conn(host=c.get("host"), ip=c.get("ip")) for c in load_yaml("cases.yaml")["cases"]]
        for s in self.m.services:
            for r in s.rules:
                if r.kind in ("domain", "suffix"):
                    conns.append(emulate.Conn(host=r.value))
        moved = 0
        for c in conns:
            a = emulate.mihomo_route(simple, c, fx)
            b = emulate.mihomo_route(home_conf, c, fx)
            if a == "Copilot":
                self.assertEqual(b, "其他 AI", c)
                moved += 1
            else:
                self.assertEqual(b, a, c)
        self.assertGreater(len(conns), 1000)
        self.assertGreater(moved, 10)

    def test_same_as_simple_outside_groups(self):
        """除了 proxy-groups、订阅的检查间隔（test_providers 查）和 Copilot 的规则，其余和简易版逐项相同（DNS 也经“境外DNS”）。"""
        for k in set(self.simple) | set(self.conf):
            if k in ("proxy-groups", "rules", "proxy-providers", "proxies"):
                continue
            self.assertEqual(self.conf.get(k), self.simple.get(k), k)
        self.assertEqual([x.replace(",Copilot", ",其他 AI") for x in self.simple["rules"]], self.conf["rules"])
        self.assertNotIn("proxies", self.simple)

    def test_own_members_match_first_filter(self):
        """mihomo 按筛选的先后把成员整体重排（组自己写的也算，哪条都不匹配的按原来的先后排到最后；v1.19.31 groupbase.go 的 GetProxies）：
        地区组、家宽组写明的手动层要被第一条筛选选中，才仍排在最前；
        手动层写明的占位节点第一个选中它的要是它自己那条整名筛选，才排在严的节点后面、说不清落地的前面；
        国外默认只有一条筛选，不重排，写明的七个地区组照写的先后排在节点前面。"""
        auto = manual = 0
        for name, g in self.groups.items():
            if g.get("proxies") and "filter" in g:
                rx = g["filter"].split("`")
                first = g["proxies"][0]
                hits = [i for i, f in enumerate(rx) if re.search(f, first)]
                if name == "国外默认":
                    self.assertEqual(len(rx), 1)
                    continue
                self.assertEqual(g["proxies"], [first], name)
                if name.endswith("·手动"):
                    self.assertTrue(first.endswith("·无可用节点"), name)
                    self.assertEqual(hits, [rx.index("^" + first + "$")], name)
                    self.assertGreater(hits[0], 0, name)
                    manual += 1
                else:
                    self.assertEqual(first, name + "·手动")
                    self.assertEqual(hits[:1], [0], (name, first))
                    auto += 1
        self.assertEqual((auto, manual), (12, 12))


# ---- Quantumult X（第 5 步，2026-12-15） ----
QX = "quantumultx/quantumultx-jiakuan.conf"
QX_SWITCH = "quantumultx/quantumultx-jiakuan.js"


def qx_sections(text):
    sec, out = None, {}
    for line in text.split("\n"):
        if line.startswith("[") and line.endswith("]"):
            sec = line[1:-1]
            out[sec] = []
        elif sec and line and not line.startswith("#"):
            out[sec].append(line)
    return out


def qx_groups(text):
    """圈叉一份配置的策略组：{组名: (类型, [写明的成员], {参数: 值})}，和组名的先后。"""
    groups, order = {}, []
    for line in qx_sections(text)["policy"]:
        kind, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        groups[items[0]] = (kind, [x for x in items[1:] if "=" not in x],
                            dict((k.strip(), v.strip()) for k, v in (x.split("=", 1) for x in items[1:] if "=" in x)))
        order.append(items[0])
    return groups, order


class QuantumultX(unittest.TestCase):
    """2026-12-27 重写：只有手选（static）的组。七个地区组、五个家宽组直接放节点（没有“X·手动”），写明本地区的占位节点（[server_local]，
    连本机 1 号端口、不转发 UDP），再写一条宽筛选，筛选也收这个占位，别的地区的不收——和简易版在 iPhone 上试过的写法一样：
    一个节点都没有时连不上、没有直连。节点挂了由 [task_local] 的小脚本换（QuantumultXSwitch）。
    以前自动换的组用 available：又写成员又写筛选导不进去；只写筛选的，挑不到节点时可能直连。
    国外默认写明七个地区组，再用一条筛选接全部节点（同简易版，不收占位）。"""

    @classmethod
    def setUpClass(cls):
        from helpers import outputs
        cls.files = outputs()
        cls.text = cls.files[QX]
        cls.sections = qx_sections(cls.text)
        cls.m = model_and_plan()[0]
        cls.groups, cls.order = qx_groups(cls.text)
        cls.wide = cls.m.short_rx.loose

    def ph(self, r):
        return REGION[r] + "·无可用节点"

    def test_placeholders(self):
        """七个占位节点，写法照官方 sample.conf 的 http 节点；每条筛选正好收自己写明的那一个（国外默认的一个都不收）。"""
        want = [f"http=127.0.0.1:1, fast-open=false, udp-relay=false, tag={self.ph(r)}" for r in PH_ORDER]
        self.assertEqual(self.sections["server_local"], want)
        for name, (_, mem, params) in self.groups.items():
            if "server-tag-regex" in params:
                own = [x for x in mem if x.endswith("·无可用节点")]
                self.assertEqual([self.ph(r) for r in ORDER if re.search(params["server-tag-regex"], self.ph(r))], own, name)

    def test_two_subscriptions(self):
        """两个机场的订阅都写好了（2026-12-27）：主机场那条开着、不经过解析器（解析器在 GitHub 上，刚导入时下载不到，不能让它也靠这个）；
        备用机场那条是停用的，填上链接再打开，经过解析器，节点名后面加上它的标签。解析器的地址写在 [general]。冻结的完整版不变。"""
        tail = "update-interval=86400, opt-parser="
        holder = "https://REPLACE-ME.invalid/请替换为"
        for rel in (QX, QX.replace("jiakuan", "simple")):
            s = qx_sections(self.files[rel])
            self.assertEqual(s["server_remote"], [f"{holder}你的订阅链接, tag=主机场, {tail}false, enabled=true",
                                                  f"{holder}备用机场的订阅链接, tag=备用, {tail}true, enabled=false"], rel)
            self.assertEqual([x for x in s["general"] if "parser" in x], [
                "resource_parser_url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/main/dist/backup/backup-parser.js"], rel)
        old = qx_sections(self.files["quantumultx/quantumultx.conf"])
        self.assertEqual((old["server_remote"], [x for x in old["general"] if "parser" in x]),
                         ([f"{holder}你的订阅链接, tag=订阅1, {tail}true, enabled=true"], []))
        # 生成私密稿时给了链接的：第一个是主机场，后面的都开着
        self.assertEqual([x for x in emit_qx.subscriptions(["https://a.example/1", "https://b.example/2", "https://c.example/3"]) if x[0] != "#"], [
            f"https://a.example/1, tag=主机场, {tail}false, enabled=true", f"https://b.example/2, tag=备用, {tail}true, enabled=true",
            f"https://c.example/3, tag=备用2, {tail}true, enabled=true"])

    def test_only_static(self):
        """一个 available 都没有：它按名字挑节点时，挑不到就可能直连（官方频道 1.0.10 的教程），Claude 会漏。"""
        self.assertEqual({kind for kind, _, _ in self.groups.values()}, {"static"})

    def test_region_and_home_groups(self):
        simple, _ = qx_groups(self.files["quantumultx/quantumultx-simple.conf"])
        for names, cond, regions in ((REGION, "", ORDER), ({r: REGION[r] + "家宽" for r in HOME_REGIONS}, ANY_HOME, HOME_REGIONS)):
            for r in regions:
                name = names[r]
                kind, mem, params = self.groups[name]
                rx = "(?i)^(?:" + self.ph(r) + "$|" + NO_PH + cond + self.wide[r][len("(?i)^"):] + ")"
                self.assertEqual((kind, mem, params["server-tag-regex"]), ("static", [self.ph(r)], rx), name)
                self.assertEqual(set(params), {"server-tag-regex", "img-url"}, name)
                self.assertTrue(params["img-url"].startswith(ICON), name)
                line = next(x for x in self.sections["policy"] if x.split(",", 1)[0] == "static=" + name)
                self.assertLess(line.index(self.ph(r)), line.index("server-tag-regex="), name)     # 写明的占位在筛选前面
                if not cond:
                    self.assertEqual(self.groups[name], simple[name], name + "：和在手机上试过的简易版一字不差")

    def test_samples_land_in_their_groups(self):
        """“地区名 + 档的词 + 01”只进本地区的组（家宽、蜂窝、星链的还进这个地区的家宽组）。"""
        words = {"normal": "", "home": "家宽", "cell": "蜂窩", "sat": "星链"}
        sample_region = dict(REGION, other="英国")
        flt = {n: p["server-tag-regex"] for n, (_, _, p) in self.groups.items() if "server-tag-regex" in p and n != "国外默认"}
        for r in ORDER:
            for t in TIER_ORDER:
                name = f"{sample_region[r]} {words[t]} 01".replace("  ", " ")
                want = {REGION[r]} | ({REGION[r] + "家宽"} if t != "normal" and r in HOME_REGIONS else set())
                want |= {"PayPal"} if t != "normal" and r == "us" else set()
                self.assertEqual({n for n, rx in flt.items() if re.search(rx, name)}, want, name)

    def test_foreign_default(self):
        """国外默认（2026-12-22 使用者定的，同简易版）：static，写明七个地区组，再用一条筛选接全部节点。"""
        kind, mem, params = self.groups["国外默认"]
        self.assertEqual((kind, mem, params["server-tag-regex"]), ("static", EXPECT_MEMBERS["国外默认"], all_rx(self.m)))
        self.assertEqual(set(params), {"server-tag-regex", "img-url"})
        line = next(x for x in self.sections["policy"] if x.startswith("static=国外默认,"))
        self.assertLess(line.index("其他地区"), line.index("server-tag-regex="))

    def test_order_counts_and_business_groups(self):
        """先后：常用的五个，五个家宽组，七个地区组，其余的业务组。"""
        self.assertEqual(self.order, [x.replace("·手动", "") for x in VISIBLE])
        self.assertEqual((len(self.order), len(BUSINESS)), (54, 42))
        builtin = {"DIRECT": "direct", "REJECT": "reject"}
        for name in BUSINESS[1:]:                   # 国外默认在 test_foreign_default 里查，PayPal 在 test_paypal_has_its_own_nodes
            kind, mem, params = self.groups[name]
            self.assertEqual((kind, set(params)), ("static", {"img-url"} | ({"server-tag-regex"} if name == "PayPal" else set())), name)
            self.assertTrue(params["img-url"].startswith(ICON), name)
        for name, want in EXPECT_MEMBERS.items():
            if name != "PayPal":
                self.assertEqual([x for x in self.groups[name][1]], [builtin.get(x, x) for x in want], name)
        for name, first in DEFAULT_FIRST.items():
            self.assertEqual(self.groups[name][1], [first] + [x for x in STANDARD if x != first], name)

    def test_paypal_has_its_own_nodes(self):
        """PayPal 用的节点挂了不换（使用者 2026-12-28）。圈叉的“美国家宽”会被小脚本换，也没有“美国家宽·手动”，所以 PayPal 组自己放
        美国的家宽、蜂窝、星链，在里面点；写法和“美国家宽”一字不差，只有图标不同。"""
        kind, mem, params = self.groups["PayPal"]
        self.assertEqual((kind, mem, params.get("server-tag-regex")),
                         ("static", [self.ph("us")], self.groups["美国家宽"][2]["server-tag-regex"]))
        self.assertEqual(params["img-url"], ICON + "PayPal.png")

    def test_switch_task(self):
        """家宽版才有自动换节点的那一行：每 5 分钟跑一次，脚本就是这次生成的那个；简易版全手动，没有。"""
        self.assertEqual(self.sections["task_local"], [
            f"*/{INTERVAL // 60} * * * * {self.m.strict['publish_base']}{QX_SWITCH}, tag=自动换节点, enabled=true"])
        self.assertIn(QX_SWITCH, self.files)
        for rel, text in self.files.items():
            if rel.startswith("quantumultx/") and rel.endswith(".conf") and rel != QX:
                self.assertEqual(qx_sections(text)["task_local"], [], rel)

    def test_routing_same_as_simple(self):
        """规则和 Quantumult X 简易版一样：用例和每条产品规则的主机去向相同；只有 Copilot 的变成其他 AI。"""
        import emulate
        from helpers import load_yaml
        simple = emulate.parse_qx(self.files["quantumultx/quantumultx-simple.conf"])
        home_conf = emulate.parse_qx(self.text)
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"), ads_on=True)
        conns = [emulate.Conn(host=c.get("host"), ip=c.get("ip")) for c in load_yaml("cases.yaml")["cases"]]
        for s in self.m.services:
            for r in s.rules:
                if r.kind in ("domain", "suffix"):
                    conns.append(emulate.Conn(host=r.value))
        moved = 0
        for c in conns:
            a = emulate.qx_route(simple, c, fx)
            b = emulate.qx_route(home_conf, c, fx)
            if a == "Copilot":
                self.assertEqual(b, "其他 AI", c)
                moved += 1
            else:
                self.assertEqual(b, a, c)
        self.assertGreater(len(conns), 1000)
        self.assertGreater(moved, 10)

    def test_same_as_simple_outside_groups(self):
        """除了 [policy]、[task_local]（test_switch_task）和 Copilot 的规则，其余部分和简易版逐行相同（注释不算）。[server_local] 的
        七个占位节点 2026-12-22 起两版一样，只有先后不同。"""
        simple = qx_sections(self.files["quantumultx/quantumultx-simple.conf"])
        self.assertEqual(sorted(simple["server_local"]), sorted(self.sections["server_local"]))
        self.assertEqual(len(simple["server_local"]), 7)
        for k in set(simple) | set(self.sections):
            if k in ("policy", "task_local", "server_local", "filter_local"):
                continue
            self.assertEqual(self.sections.get(k), simple.get(k), k)
        self.assertEqual([re.sub(r", Copilot$", ", 其他 AI", x) for x in simple["filter_local"]], self.sections["filter_local"])
        self.assertIn("fallback_udp_policy=reject", self.sections["general"])

    def test_header_says_what_is_unverified(self):
        """文件头写明：小脚本还没在手机上跑过、没在运行就是不会自动换；为什么不用 available；在手机上看到过什么。"""
        head = self.text.split("[general]")[0]
        for phrase in ("还没在手机上跑过", "没在运行的时候就是不会自动换", "闹钟（计划任务）点亮", "一个都没挑到时走直连", "网页打不开、没有直连", "占位节点不要点", "每 5 分钟测一次"):
            self.assertIn(phrase, head, phrase)
        self.assertNotIn("·手动", self.text)        # 圈叉没有“X·手动”这样的组
        self.assertNotIn("档组", self.text)

    def test_verify_catches_breakage(self):
        """写盘前检查（generator/verify.py 的 check_home_qx 等）：只在内存里改，每种改法都要报，
        而且要报出这种改法对应的那一条（审核第 5 轮 E04.3：以前只看报没报，别的检查碰巧报了也算过）。"""
        from helpers import simple_spec
        spec = simple_spec()
        t = self.text
        rx = self.groups["香港"][2]["server-tag-regex"]

        def probs(text):
            return problems_of({**self.files, QX: text}, QX, spec)
        self.assertEqual(probs(t), [])
        bad = {
            "PayPal 加 direct": (t.replace("static=PayPal, 美国·无可用节点,", "static=PayPal, 美国·无可用节点, direct,"),
                "PayPal 碰得到直连"),
            "PayPal 又用小脚本会换的美国家宽": (re.sub("static=PayPal, .*?, img-url", "static=PayPal, 美国家宽, img-url", t),
                "家宽版 PayPal 的成员应是 ['美国·无可用节点', 'm-us-anyhome']（使用者定的，docs/06），实际 ['美国家宽']"),
            "地区组里加 direct": (t.replace("static=台湾, 台湾·无可用节点,", "static=台湾, direct, 台湾·无可用节点,"),
                "家宽版 台湾 应为 select：台湾·无可用节点,m-tw-all，实际 select：DIRECT,台湾·无可用节点,m-tw-all"),
            "Claude 加香港": (t.replace("static=Claude, 新加坡家宽,", "static=Claude, 香港, 新加坡家宽,"),
                "家宽版 Claude 碰得到 hk 的节点"),
            "家宽组改成 available": (t.replace("static=新加坡家宽,", "available=新加坡家宽,"),
                "新加坡家宽 是 available：只该有 static"),
            "家宽组去掉占位": (t.replace("static=新加坡家宽, 新加坡·无可用节点, ", "static=新加坡家宽, "),
                "新加坡家宽 的筛选收的占位节点应该正好是自己写明的 []，实际 ['新加坡·无可用节点']"),
            "占位写在筛选后面": (t.replace(f"static=香港, 香港·无可用节点, server-tag-regex={rx},",
                                  f"static=香港, server-tag-regex={rx}, 香港·无可用节点,"),
                "香港：写明的成员要写在参数前面"),
            "筛选不收自己的占位": (t.replace("static=香港, 香港·无可用节点, server-tag-regex=(?i)^(?:香港·无可用节点$|",
                                    "static=香港, 香港·无可用节点, server-tag-regex=(?i)^(?:香港·没有这个$|"),
                "香港 的筛选收的占位节点应该正好是自己写明的 ['香港·无可用节点']，实际 []"),
            "筛选收了别的地区的占位": (t.replace("static=香港, 香港·无可用节点, server-tag-regex=(?i)^(?:香港·无可用节点$|",
                                      "static=香港, 香港·无可用节点, server-tag-regex=(?i)^(?:台湾·无可用节点$|"),
                "香港 的筛选收的占位节点应该正好是自己写明的 ['香港·无可用节点']，实际 ['台湾·无可用节点']"),
            "台湾家宽用了整个台湾的筛选": (t.replace(self.groups["台湾家宽"][2]["server-tag-regex"], self.groups["台湾"][2]["server-tag-regex"]),
                "家宽版 台湾家宽 应为 select：台湾·无可用节点,m-tw-anyhome"),
            "手选的组加间隔": (t.replace("static=日本家宽, 日本·无可用节点,", "static=日本家宽, check-interval=300, 日本·无可用节点,"),
                "日本家宽 写了不该有的参数 ['check-interval']"),
            "没有自动换节点": (re.sub(r"\n\*/5 [^\n]+", "", t), "[task_local] 应该正好是自动换节点的一行"),
            "自动换节点指到别的脚本": (t.replace("quantumultx-jiakuan.js", "other.js"), "[task_local] 应该正好是自动换节点的一行"),
            "占位转发 UDP": (t.replace("udp-relay=false, tag=日本·无可用节点", "udp-relay=true, tag=日本·无可用节点"),
                "占位节点 日本·无可用节点 应连本机 1 号端口"),
            "占位连别的端口": (t.replace("http=127.0.0.1:1, fast-open=false, udp-relay=false, tag=香港",
                                 "http=127.0.0.1:8080, fast-open=false, udp-relay=false, tag=香港"),
                "占位节点 香港·无可用节点 应连本机 1 号端口"),
            "UDP 兜底改直连": (t.replace("fallback_udp_policy=reject", "fallback_udp_policy=direct"),
                "fallback_udp_policy 应为 reject"),
            "claude.ai 改交国外默认": (t.replace("host-suffix, claude.ai, Claude", "host-suffix, claude.ai, 国外默认"),
                "缺少这几条规则（或改交给了别的组）：['host-suffix,claude.ai,Claude']"),
            "DNS 改了": (t.replace("server=223.5.5.5\n", "server=8.8.8.8\n"),
                "[dns] 和简易版不同"),
            "订阅删掉": (re.sub(r"(?m)^https://REPLACE-ME.*\n", "", t),
                "家宽版没有订阅（[server_remote] 是空的）"),
            "国外默认改成 url-latency-benchmark": (t.replace("static=国外默认,", "url-latency-benchmark=国外默认,"),
                "国外默认 是 url-latency-benchmark：只该有 static"),
        }
        # 审核第 5 轮 E04.1：同一个占位写两行（前一行写坏）、[server_local] 多一行，以前按 tag 存字典查不出来
        first = [x for x in t.split("\n") if x.startswith("http=127.0.0.1:1,")][0]
        bad["同一个占位写两行，前一行是坏的"] = (
            t.replace(first + "\n", first.replace("http=127.0.0.1:1,", "http=192.0.2.1:443,") + "\n" + first + "\n", 1),
            f"[server_local] 里 {REGION[PH_ORDER[0]]}·无可用节点 写了不止一行")
        bad["[server_local] 多一行"] = (
            t.replace(first + "\n", first + "\nhttp=127.0.0.1:1, fast-open=false, udp-relay=false, tag=多余\n", 1),
            "[server_local] 应该正好 7 行")
        # 审核第 5 轮 E04.2：订阅行关掉、重名（只查写法）
        sub, sub2 = [x for x in t.split("\n") if x.startswith("https://REPLACE-ME.invalid/")]
        bad["订阅关掉"] = (t.replace(sub, sub.replace("enabled=true", "enabled=false")), "家宽版订阅 主机场 应写 enabled=true（实际 'false'）")
        bad["主机场也靠解析器"] = (t.replace(sub, sub.replace("opt-parser=false", "opt-parser=true")), "家宽版订阅 主机场 应写 opt-parser=false")
        bad["备用机场不经过解析器"] = (t.replace(sub2, sub2.replace("opt-parser=true", "opt-parser=false")), "家宽版订阅 备用 应写 opt-parser=true")
        bad["解析器换成别人的"] = (t.replace("proxy/main/dist/backup/", "other/main/"), "resource_parser_url 应该正好一行")
        bad["没有写解析器"] = (re.sub(r"(?m)^resource_parser_url=.*\n", "", t), "resource_parser_url 应该正好一行")
        bad["订阅重名"] = (t.replace(sub2, sub2.replace("tag=备用", "tag=主机场")), "[server_remote] 的订阅重名")
        # 审核第 6 轮 F06（2026-12-18）：拆字段查；以前同一行里出现过“enabled=true”就算写了
        bad["订阅 enabled 写两次，后一个是 false"] = (t.replace(sub, sub + ", enabled=false"),
                                               "家宽版 [server_remote] 第 1 行 有重复的键 ['enabled']")
        bad["订阅 enabled 的值不是 true"] = (t.replace(sub, sub.replace("enabled=true", "enabled=truex")),
                                       "家宽版订阅 主机场 应写 enabled=true（实际 'truex'）")
        bad["订阅行多一段没有等号"] = (t.replace(sub, sub + ", 多余"), "家宽版 [server_remote] 第 1 行 有一段不是“键=值”")
        bad["订阅行第一段不是链接"] = (t.replace(sub, "tag=订阅0, " + sub.split(", ", 1)[1]),
                                "家宽版 [server_remote] 第 1 行 的第一段不是 http(s) 链接")
        bad["订阅行没有 tag"] = (t.replace(sub, sub.replace(", tag=主机场", "")), "家宽版 [server_remote] 第 1 行 没有 tag")
        pol = t.index("[policy]\n") + len("[policy]\n")
        bad["[policy] 有一行没有等号"] = (t[:pol] + "坏掉的一行\n" + t[pol:], "家宽版 [policy] 第 1 行不是“类型=组名, …”：坏掉的一行")
        for label, (text, expect) in bad.items():
            self.assertNotEqual(text, t, label)
            try:
                got = probs(text)
            except Exception as e:      # 检查本身抛异常也算没报（审核第 6 轮 F06：以前没有等号的行直接抛异常、整次生成停下）
                self.fail(f"{label}：检查本身出错 {e!r}，没有按行报")
            self.assertTrue(any(expect in x for x in got), f"{label}：没报“{expect}”，报的是 {got}")


@unittest.skipUnless(shutil.which("node"), "没有 node")
class QuantumultXSwitch(unittest.TestCase):
    """圈叉自动换节点的小脚本：用 node 真跑，圈叉这边照官方 mcp-script-manual.md 演（tests/qx_switch_run.js）。组和成员从生成的配置里读：
    写明的在前，后面是名字过了筛选的节点。你点的先用；挂了在同一个组里按 普通 → 家宽 → 蜂窝 → 星链 换；恢复了换回来；全挂了不动。"""
    NODES = ["香港 01", "香港 02", "台湾中转 00", "台湾 01 星链", "台湾 02 蜂窝", "台湾 03 家宽", "台湾 04 住宅", "台湾 05", "日本 01 家宽",
             "新加坡 01", "新加坡 02 家宽", "新加坡→香港 03 家宽", "美国 01", "美国 02 星链", "美国 03 家宽", "韩国 01", "英国 01"]
    NONE = "韩国家宽：没有换，这个组的 0 个节点一个都不通"          # 上面的名单里没有韩国家宽：每次都这样写一行

    @classmethod
    def setUpClass(cls):
        from helpers import outputs
        cls.files = outputs()
        cls.config, _ = qx_groups(cls.files[QX])

    def members(self, nodes=None):
        return {name: mem + [x for x in nodes or self.NODES if "server-tag-regex" in p and re.search(p["server-tag-regex"], x)]
                for name, (_, mem, p) in self.config.items()}

    def play(self, *runs, nodes=None):
        """一次一次地跑，返回每次的结果。每次都查：测的、换成的都是这个组自己的真节点；Claude、PayPal 最后落在自己的地区。"""
        groups = self.members(nodes)
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "switch.js")
            with open(path, "w", encoding="utf-8") as f:
                f.write(self.files[QX_SWITCH])
            r = subprocess.run([shutil.which("node"), os.path.join(os.path.dirname(os.path.abspath(__file__)), "qx_switch_run.js"), path],
                               input=json.dumps({"groups": groups, "picks": {g: m[0] for g, m in groups.items()}, "runs": runs}),
                               capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        out = json.loads(r.stdout)
        for got in out:
            for name in [x for some in got["tested"] for x in some] + [x for _, x in got["set"]]:
                self.assertFalse(name.endswith("·无可用节点"), name)
            self.assertLessEqual({g for g, _ in got["set"]}, {g for g, (_, _, p) in self.config.items() if "server-tag-regex" in p} - {"国外默认"})
            for start, region in (("Claude", got["picks"]["Claude"][:-2]), ("PayPal", "美国")):
                at = start
                while at in groups:
                    at = got["picks"][at]
                self.assertTrue(at.startswith(region), f"{start} 落在 {at}")
        return out

    def test_first_run_picks_a_node_everywhere(self):
        """刚导入：每个组都停在占位上，各挑一个能用的（按档，不按列表的先后；名字说不清落地的不用）；没有节点的组不动。"""
        got = self.play({"dead": ["香港 01"]})[0]
        self.assertEqual(dict(got["set"]), {
            "PayPal": "美国 03 家宽", "新加坡家宽": "新加坡 02 家宽", "台湾家宽": "台湾 03 家宽", "日本家宽": "日本 01 家宽", "美国家宽": "美国 03 家宽", "香港": "香港 02",
            "台湾": "台湾 05", "日本": "日本 01 家宽", "新加坡": "新加坡 01", "韩国": "韩国 01", "美国": "美国 01", "其他地区": "英国 01"})
        self.assertEqual(got["picks"]["韩国家宽"], "韩国·无可用节点")
        self.assertEqual([x for x in got["said"] if "→" not in x], [self.NONE])
        self.assertEqual([(x["url"], x["opts"]) for x in got["asked"]],
                         [("http://connectivitycheck.platform.hicloud.com/generate_204", {"policy": "direct"})])

    def test_quiet_when_everything_works(self):
        """都好好的：什么都不改，只测正在用的组各自那一个节点；日志里只提那个没有节点的组。"""
        got = self.play({}, {})[1]
        self.assertEqual((got["set"], got["said"]), ([], [self.NONE]))
        self.assertEqual(sorted(x for some in got["tested"] for x in some),
                         ["台湾 05", "新加坡 02 家宽", "日本 01 家宽", "美国 01", "香港 01"])        # PayPal 用的不测，“美国家宽”没有组用到

    def test_paypal_stays_where_you_put_it(self):
        """PayPal 里点的节点挂了：不换、也不去测它，连不上，等它恢复（使用者 2026-12-28：“不换”）；同一个节点在“美国家宽”里照旧换走、
        恢复了换回来。没点过的只挑好一次，以后挂了也不换。自己点别的就用别的。"""
        two = self.NODES + ["美国 04 家宽"]
        mine = {"PayPal": "美国 02 星链", "Claude": "美国家宽", "美国家宽": "美国 02 星链"}
        down, still, back = self.play({"click": mine, "dead": ["美国 02 星链"]}, {"dead": ["美国 02 星链"]}, {}, nodes=two)
        self.assertEqual(dict(down["set"])["美国家宽"], "美国 03 家宽")
        self.assertEqual(back["set"], [["美国家宽", "美国 02 星链"]])
        for got in (down, still, back):
            self.assertEqual(got["picks"]["PayPal"], "美国 02 星链")
            self.assertFalse([x for x in got["said"] if x.startswith("PayPal")])
        first, dead, clicked = self.play({}, {"dead": ["美国 03 家宽"]}, {"click": {"PayPal": "美国 04 家宽"}, "dead": ["美国 03 家宽"]}, nodes=two)
        self.assertEqual([x["picks"]["PayPal"] for x in (first, dead, clicked)], ["美国 03 家宽", "美国 03 家宽", "美国 04 家宽"])
        self.assertNotIn("美国 03 家宽", [x for some in dead["tested"] for x in some])      # 只有 PayPal 用着它：不测，省电

    def test_same_region_and_back(self):
        """你点的蜂窝挂了：换成同一个组里排在最前的家宽；那个也挂了再往下换；你点的恢复了就换回来。"""
        mine = {"Claude": "台湾家宽", "台湾家宽": "台湾 02 蜂窝"}
        first, second, third, back = self.play({"click": mine, "dead": ["台湾 02 蜂窝"]}, {"dead": ["台湾 02 蜂窝", "台湾 03 家宽"]},
                                               {"dead": ["台湾 02 蜂窝"]}, {})
        self.assertIn(["台湾家宽", "台湾 03 家宽"], first["set"])
        self.assertIn("台湾家宽：台湾 02 蜂窝 → 台湾 03 家宽", first["said"])
        self.assertEqual(second["set"], [["台湾家宽", "台湾 04 住宅"]])
        self.assertEqual(third["set"], [], "现在这个还能用，不来回换")
        self.assertEqual(back["set"], [["台湾家宽", "台湾 02 蜂窝"]])

    def test_whole_region_down(self):
        """整个地区都挂了：什么都不改，还停在你点的那个上（连不上），不去别的地区、不直连；恢复了接着用你点的。"""
        home = [x for x in self.NODES if x.startswith("台湾")]
        down, back = self.play({"click": {"Claude": "台湾家宽", "台湾家宽": "台湾 02 蜂窝"}, "dead": home}, {})
        self.assertNotIn("台湾家宽", dict(down["set"]))
        self.assertIn("台湾家宽：没有换，这个组的 4 个节点一个都不通", down["said"])
        self.assertEqual((back["picks"]["台湾家宽"], down["picks"]["台湾家宽"]), ("台湾 02 蜂窝", "台湾 02 蜂窝"))

    def test_one_failure_is_not_enough(self):
        """一次没测通不换：你点的那个再测一次，通了就接着用。"""
        got = self.play({"click": {"Claude": "台湾家宽", "台湾家宽": "台湾 02 蜂窝"}, "flaky": ["台湾 02 蜂窝"]})[0]
        self.assertNotIn("台湾家宽", dict(got["set"]))

    def test_new_click_wins(self):
        """换过以后你自己又点了别的：以新点的为准，不再换回更早点的那个。"""
        got = self.play({"click": {"Claude": "台湾家宽", "台湾家宽": "台湾 02 蜂窝"}, "dead": ["台湾 02 蜂窝"]},
                        {"click": {"台湾家宽": "台湾 04 住宅"}}, {})
        self.assertEqual([x["picks"]["台湾家宽"] for x in got], ["台湾 03 家宽", "台湾 04 住宅", "台湾 04 住宅"])

    def test_unsure_names_only_when_clicked(self):
        """名字说不清落地的：小脚本不挑它，你自己点了照用；它挂了换成说得清的。"""
        kept, moved = self.play({"click": {"台湾": "台湾中转 00"}}, {"dead": ["台湾中转 00"]})
        self.assertNotIn("台湾", dict(kept["set"]))
        self.assertEqual(dict(moved["set"])["台湾"], "台湾 05")

    def test_groups_nobody_uses(self):
        """没有用到的组，节点挂了也不测（省电）；用上了再管。"""
        first, idle, used = self.play({}, {"dead": ["韩国 01"]}, {"click": {"YouTube": "韩国"}, "dead": ["韩国 01"]})
        self.assertEqual(first["picks"]["韩国"], "韩国 01")
        self.assertNotIn("韩国 01", [x for some in idle["tested"] for x in some])
        self.assertIn("韩国 01", [x for some in used["tested"] for x in some])

    def test_ten_at_a_time(self):
        nodes = [f"香港 {i:02}" for i in range(1, 31)]
        got = self.play({"dead": nodes[:23]}, nodes=nodes)[0]
        self.assertEqual(got["set"], [["香港", "香港 24"]])
        self.assertEqual([len(x) for x in got["tested"]], [10, 10, 10])

    def test_offline_and_refusals(self):
        """手机没有网：节点一个都不测、一个都不换。圈叉不答应改：写进日志，别的组照样测。"""
        offline, refused, shut = self.play({"offline": True}, {"refuse": ["set_policy_state"]}, {"refuse": ["get_policy_state"]})
        self.assertEqual((offline["set"], offline["tested"], offline["said"]), ([], [], ["这次没有测：没有网"]))
        self.assertEqual(refused["set"], [])
        self.assertEqual([x for x in refused["said"] if x != self.NONE], ["set_policy_state：不答应"] * 12)
        self.assertEqual((shut["tested"], shut["said"]), ([], ["这次没有测：get_policy_state：不答应"]))

    def test_verify_catches_breakage(self):
        """写盘前检查：每种改法都要报出对应的那一条。"""
        from helpers import simple_spec
        t = self.files[QX_SWITCH]
        self.assertEqual(problems_of(self.files, QX_SWITCH, simple_spec()), [])
        for label, a, b, want in (
                ("多管一个组", 'GROUPS = {"PayPal": "美国", ', 'GROUPS = {"国外默认": "香港", "PayPal": "美国", ', "小脚本管的组应该正好是"),
                ("组的地区写错", '"台湾家宽": "台湾"', '"台湾家宽": "香港"', "小脚本管的组应该正好是"),
                ("去别的网址", 'ONLINE = "http://connectivitycheck.platform.hicloud.com', 'ONLINE = "http://example.net', "只该连一个网址"),
                ("不直接连", 'policy: "direct"', 'policy: "国外默认"', "只该连一个网址"),
                ("另外联网", "async function run() {", 'async function run() {\n  $httpClient.get("x");', "出现了 ['$httpClient']"),
                ("改别的", 'ask("get_policy_state")', 'ask("set_running_mode")', "小脚本只该看组和选择"),
                ("不交还", ".then(() => $done())", "", "一处 $done()")):
            self.assertEqual(t.count(a), 1, label)
            got = problems_of({**self.files, QX_SWITCH: t.replace(a, b)}, QX_SWITCH, simple_spec())
            self.assertTrue(any(want in x for x in got), f"{label}：{got}")
        gone = {k: v for k, v in self.files.items() if k != QX_SWITCH}
        self.assertTrue(any("没有生成自动换节点的小脚本" in x for x in problems_of(gone, QX, simple_spec())))


class VerifyRound2(unittest.TestCase):
    """家宽版审核第 2 轮（2026-12-14）：写盘前检查以前放过的几种改法，只在内存里改。
    B06：Stash 占位节点、订阅的 benchmark-url、benchmark-timeout（一侧改、家宽版和简易版两侧同改都要报）；FlClash 境外DNS 的 tolerance。
    B10：业务组的成员和先后按使用者定的写死核对：模型里把 Grok 的前两项对调，生成和核对都用这个模型，以前三端都是 0 错。"""

    @classmethod
    def setUpClass(cls):
        from helpers import outputs, simple_spec
        cls.files = dict(outputs())
        cls.spec = simple_spec()

    def probs(self, files, rel, spec=None):
        return problems_of(files, rel, spec or self.spec)

    def changed(self, rel, change):
        import yaml
        c = yaml.safe_load(self.files[rel])
        change(c)
        return yaml.safe_dump(c, allow_unicode=True, sort_keys=False)

    def test_originals_pass(self):
        for rel in ("stash/stash-jiakuan.yaml", "stash/stash-simple.yaml", "mihomo/mihomo-jiakuan-profile.yaml",
                    "quantumultx/quantumultx-jiakuan.conf"):
            self.assertEqual(self.probs(self.files, rel), [], rel)

    def test_stash_benchmark(self):
        S, SS = "stash/stash-jiakuan.yaml", "stash/stash-simple.yaml"

        def ph_url(c):
            c["proxies"][0]["benchmark-url"] = "http://cp.cloudflare.com/generate_204"

        def ph_timeout(c):
            c["proxies"][0]["benchmark-timeout"] += 1

        def prov_timeout(c):
            for v in c["proxy-providers"].values():
                v["benchmark-timeout"] += 1
        for label, change in (("占位测速地址", ph_url), ("占位超时", ph_timeout), ("订阅超时", prov_timeout)):
            f = dict(self.files)
            f[S] = self.changed(S, change)
            self.assertTrue(any("benchmark" in x for x in self.probs(f, S)), label)
        f = dict(self.files)
        f[S], f[SS] = self.changed(S, prov_timeout), self.changed(SS, prov_timeout)
        for rel in (S, SS):
            self.assertTrue(any("benchmark" in x for x in self.probs(f, rel)), ("两侧同改", rel))

    def test_mihomo_dns_group_tolerance(self):
        H = "mihomo/mihomo-jiakuan-profile.yaml"

        def tol(c):
            for g in c["proxy-groups"]:
                if g.get("type") == "url-test":
                    g["tolerance"] += 1
        f = dict(self.files)
        f[H] = self.changed(H, tol)
        self.assertTrue(any("tolerance" in x for x in self.probs(f, H)))

    def test_mihomo_group_keys(self):
        """FlClash 家宽版的组多写一个会改掉成员的键（exclude-filter、include-all、use），写盘前要报（审核第 1 轮 F03）。"""
        H = "mihomo/mihomo-jiakuan-profile.yaml"
        for key, value in (("exclude-filter", "台湾"), ("include-all", True), ("use", ["订阅1"])):
            def put(c, key=key, value=value):
                next(g for g in c["proxy-groups"] if g["name"] == "台湾")[key] = value
            got = self.probs({**self.files, H: self.changed(H, put)}, H)
            self.assertTrue(any(f"家宽版 台湾 写了不该有的键 ['{key}']" in x for x in got), (key, got[:4]))

    def test_region_groups_only_own_region(self):
        """使用者 2026-12-22 定的：每个地区组只放自己地区的节点，所有软件都一样；除了国外默认，它在七个地区后面放全部节点（docs/06）。
        四端各改坏几处，写盘前检查都要报出对应的那一条（只在内存里改；yaml 写回时内容不变）。"""
        def grp(c, name):
            return next(g for g in c["proxy-groups"] if g["name"] == name)

        def member(name, x):
            return lambda c: grp(c, name)["proxies"].append(x)

        def other_filter(name, src):
            return lambda c: grp(c, name).__setitem__("filter", grp(c, src)["filter"])

        def no_nodes(c):
            g = grp(c, "国外默认")
            for k in set(g) - {"name", "type", "proxies", "icon", "interval"}:
                del g[k]

        def drop_manual(c):                             # 不先用手动层里点的
            del grp(c, "台湾")["proxies"][0]
        own = "家宽版 台湾 碰得到 {} 的节点：这个组只能有自己地区的"
        fd = "家宽版 国外默认 的成员应是"
        loon, qx = self.files[LOON], self.files[QX]
        ST, MI = "stash/stash-jiakuan.yaml", "mihomo/mihomo-jiakuan-profile.yaml"
        qx_all = next(x for x in qx.split("\n") if x.startswith("static=国外默认,"))
        cases = [
            (LOON, loon.replace("台湾 = fallback,台湾·手动,", "台湾 = fallback,台湾·手动,日本·手动,"), own.format("jp")),
            (LOON, loon.replace("台湾 = fallback,台湾·手动,F-TW-NORMAL,", "台湾 = fallback,台湾·手动,F-TW-NORMAL,F-HK-NORMAL,"), own.format("hk")),
            (LOON, loon.replace("台湾家宽 = fallback,台湾家宽·手动,", "台湾家宽 = fallback,台湾家宽·手动,F-US-HOME,"),
             "家宽版 台湾家宽 碰得到 us 的节点：这个组只能有自己地区的"),
            (LOON, loon.replace("台湾·手动 = select,", "台湾·手动 = select,F-ALL,"), "家宽版 台湾·手动 碰得到 all 的节点：这个组只能有自己地区的"),
            (LOON, loon.replace(",美国,其他地区,F-ALL,img-url", ",美国,其他地区,img-url"), fd),
            (LOON, loon.replace("国外默认 = select,香港,", "国外默认 = select,F-ALL,香港,").replace(",其他地区,F-ALL,img-url", ",其他地区,img-url"), fd),
            (LOON, loon.replace("Netflix = select,国外默认,", "Netflix = select,国外默认,F-ALL,"), "家宽版 Netflix 的成员应是"),
            (QX, qx.replace("static=台湾, 台湾·无可用节点,", "static=台湾, 日本·无可用节点,"), own.format("jp")),
            (QX, qx.replace("static=台湾, 台湾·无可用节点,", "static=台湾, 台湾·无可用节点, 香港,"), own.format("hk")),
            (QX, qx.replace(qx_all, re.sub(r", server-tag-regex=.*(, img-url=)", r"\1", qx_all)), fd),
            (ST, self.changed(ST, member("台湾", "日本·手动")), own.format("jp")),
            (ST, self.changed(ST, member("台湾", "香港·普通档")), own.format("hk")),
            (ST, self.changed(ST, no_nodes), fd),
            (ST, self.changed(ST, drop_manual), "家宽版 台湾 应为 fallback"),
            (MI, self.changed(MI, member("台湾", "日本")), own.format("jp")),
            (MI, self.changed(MI, other_filter("台湾", "香港")), own.format("hk")),
            (MI, self.changed(MI, no_nodes), fd),
            (MI, self.changed(MI, drop_manual), "家宽版 台湾 应为 fallback"),
        ]
        for i, (rel, text, expect) in enumerate(cases):
            self.assertNotEqual(text, self.files[rel], (i, rel, expect))
            got = self.probs({**self.files, rel: text}, rel)
            self.assertTrue(any(expect in x for x in got), f"第 {i} 种（{rel}）：没报“{expect}”，报的是 {got[:4]}")

    def test_business_order_is_fixed(self):
        import build
        from generator import verify
        from generator.model import build_plan
        m = copy.deepcopy(model_and_plan()[0])
        mem = m.home["groups"]["Grok"]["members"]
        self.assertEqual(mem[:2], ["国外默认", "香港"])
        mem[0], mem[1] = mem[1], mem[0]
        f = build.render_public(m, build_plan(m))
        sp = verify.simple_spec(m)
        for rel in HOME_FILES_HERE:
            self.assertTrue(any("Grok 的成员应是" in x for x in self.probs(f, rel, sp)), rel)
        # 默认选别的那几个组：模型里把 Hulu US 的默认改成日本，四端都要报
        m = copy.deepcopy(model_and_plan()[0])
        m.home["groups"]["Hulu US"]["default"] = "日本"
        f = build.render_public(m, build_plan(m))
        sp = verify.simple_spec(m)
        for rel in HOME_FILES_HERE:
            self.assertTrue(any("Hulu US 的成员应是" in x for x in self.probs(f, rel, sp)), rel)


    def test_route_guards_loon(self):
        """2026-12-18 给家宽版加变异类时查到：写盘前检查里这几条以前没有测试碰到（改坏了也没人知道）。只在内存里改 Loon 家宽版，
        每种改法都要报出对应的那一条。"""
        t = self.files[LOON]
        pp = next(x for x in t.split("\n") if x.startswith("PayPal = select,"))
        oa = next(x for x in t.split("\n") if x.startswith("OpenAI = select,"))
        sub = next(x for x in t.split("\n") if x.startswith("订阅1 = "))
        sgh = next(x for x in t.split("\n") if x.startswith("新加坡家宽 = fallback,"))
        ad = next(x for x in t.split("\n") if x.startswith("Claude = select,"))
        bad = {
            "PayPal 加日本家宽": (t.replace(pp, pp.replace("select,美国家宽·手动,", "select,美国家宽·手动,日本家宽·手动,")),
                             "家宽版 PayPal 只能碰到美国的节点"),
            "PayPal 又用会自动换的美国家宽": (t.replace(pp, pp.replace("select,美国家宽·手动,", "select,美国家宽,")),
                                  "家宽版 PayPal 碰得到自动换的组 ['美国家宽']"),
            "OpenAI 加回国外默认": (t.replace(oa, oa.replace(",其他地区,", ",其他地区,国外默认,")),
                              "家宽版 OpenAI 碰得到hk的节点"),
            "说不清落地的排到占位前面": (t.replace("F-KR-LIST,韩国·无可用节点,F-KR-UNSURE,", "F-KR-LIST,F-KR-UNSURE,韩国·无可用节点,"),
                               "家宽版 韩国·手动：名字说不清落地的节点要排在占位节点后面"),
            "占位前面混进别的组": (t.replace("F-KR-LIST,韩国·无可用节点,F-KR-UNSURE,", "F-KR-LIST,香港·手动,韩国·无可用节点,F-KR-UNSURE,"),
                             "家宽版 韩国·手动：占位节点前面只能是名字只指向这个地区的节点"),
            "订阅删掉": (t.replace(sub + "\n", ""), "家宽版没有订阅（[Remote Proxy] 是空的）"),
            "故障转移组最后不是占位": (t.replace(sgh, sgh.replace(",新加坡·无可用节点,url = ", ",url = ")),
                              "家宽版 新加坡家宽 的最后一个应是占位节点"),
            "又写出没有组用到的": (t.replace(sgh, sgh + "\n" + sgh.replace("新加坡家宽 = ", "新加坡·故障转移 = ", 1)),
                           "家宽版的 新加坡·故障转移 没有任何组用到"),
            "Claude 两项对调": (t.replace(ad, ad.replace("新加坡家宽,台湾家宽", "台湾家宽,新加坡家宽")),
                            "家宽版 Claude 的成员应是"),
            "多一个 Copilot 组": (t.replace(pp, pp + "\nCopilot = select,国外默认"), "家宽版不该有 Copilot 组"),
        }
        for label, (text, expect) in bad.items():
            self.assertNotEqual(text, t, label)
            f = dict(self.files)
            f[LOON] = text
            got = self.probs(f, LOON)
            self.assertTrue(any(expect in x for x in got), f"{label}：没报“{expect}”，报的是 {got[:4]}")


    def test_claude_stays_in_one_region(self):
        """使用者 2026-12-13、12-19、12-22（docs/06）：Claude 选哪一项就只在那一个地区里换，全挂了连不上，不到香港、不到其他地区、不跨地区。
        四端各在 Claude 组里加回“国外默认”（里面有香港和全部节点）、加回只有其他地区节点的组，或者把韩国家宽换成香港，
        都要报：成员不对、碰得到香港或其他地区、某一项往下碰得到不止一个地区——三条各自要报出来
        （只靠成员名单那一条的话，名单写错时就漏了）。"""
        old5 = ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"]

        def edits(rel, t, extra, replace_last):
            new = old5[:-1] + [extra] if replace_last else old5 + [extra]
            if rel.startswith("loon/"):
                a, b = "Claude = select," + ",".join(old5) + ",", "Claude = select," + ",".join(new) + ","
            elif rel.startswith("quantumultx/"):
                a, b = "static=Claude, " + ", ".join(old5) + ",", "static=Claude, " + ", ".join(new) + ","
            else:
                a, b = "proxies: [" + ", ".join(old5) + "]", "proxies: [" + ", ".join(new) + "]"
            self.assertEqual(t.count(a), 1, rel)
            return t.replace(a, b)

        for rel in HOME_FILES_HERE:
            t = self.files[rel]
            self.assertEqual(self.probs(self.files, rel), [], rel)
            for label, extra, replace_last, expects in (
                    ("加回国外默认", "国外默认", False,
                     ("家宽版 Claude 的成员应是", "家宽版 Claude 碰得到 hk、other 的节点", "家宽版 Claude 的选项 国外默认 往下碰得到")),
                    ("加回其他地区", "其他地区·手动", False,
                     ("家宽版 Claude 的成员应是", "家宽版 Claude 碰得到 other 的节点")),
                    ("韩国家宽换成香港", "香港", True,
                     ("家宽版 Claude 的成员应是", "家宽版 Claude 碰得到 hk 的节点"))):
                f = dict(self.files)
                f[rel] = edits(rel, t, extra, replace_last)
                got = self.probs(f, rel)
                for e in expects:
                    self.assertTrue(any(e in x for x in got), f"{rel} {label}：没报“{e}”，报的是 {got[:5]}")


HOME_FILES_HERE = ("loon/loon-jiakuan.conf", "stash/stash-jiakuan.yaml", "mihomo/mihomo-jiakuan-profile.yaml",
                   "quantumultx/quantumultx-jiakuan.conf")


class Registered(unittest.TestCase):
    def test_home_outputs_are_registered(self):
        """build.py 写出的家宽版公开产物（文件名带 -jiakuan）和 tests/helpers.py 的 HOME_FILES 是同一批（test_strict 按它数公开产物）。"""
        from helpers import HOME_FILES, outputs
        self.assertEqual(sorted(x for x in outputs() if "-jiakuan" in x), sorted(HOME_FILES))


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

    def test_manual_layer_defaults(self):
        """手动层没点过时用哪个（2026-12-14，借独立稿“只供手选的节点不能排第一”）：按档不按订阅先后；
        一个严的都没有时是占位；说不清落地的只列在占位后面。"""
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
                f.write("韩国中转 家宽\n美国中转 家宽\n美国 星链 01\n美国 家宽 01\n香港 家宽 01\n香港 01\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = check_node_names.main([p, "--public", "--home"])
        out = buf.getvalue()
        self.assertEqual(rc, 0)
        for line in ["  香港·手动：香港 01",
                     "  韩国·手动：韩国·无可用节点（占位，连不上）；排在占位后面、只有你点了才用的 1 个：韩国中转 家宽",
                     "  韩国家宽·手动：韩国·无可用节点（占位，连不上）；排在占位后面、只有你点了才用的 1 个：韩国中转 家宽",
                     "  美国·手动：美国 家宽 01；排在占位后面、只有你点了才用的 1 个：美国中转 家宽",
                     "  美国家宽·手动：美国 家宽 01；排在占位后面、只有你点了才用的 1 个：美国中转 家宽",
                     "  台湾·手动：台湾·无可用节点（占位，连不上）"]:
            self.assertIn(line + "\n", out)


    def _run_clash(self, text: str):
        import contextlib
        import io
        import os
        import sys
        import tempfile
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import check_node_names
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "sub.yaml")
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_node_names.main(["--clash", p, "--public", "--home"])
        return rc, out.getvalue(), err.getvalue()

    def test_clash_input_excludes_non_proxy_types(self):
        """家宽版审核第 2 轮 B01：类型是 direct 的条目（FlClash 的配置按类型排除）不能报成默认；
        先排除、再去重：同名的直连条目在前，后面那个真节点仍是候选。只有名字和类型，没有地址、凭据。"""
        rc, out, _ = self._run_clash(
            "proxies:\n"
            "  - {name: 美国 家宽 01, type: direct}\n"
            "  - {name: 美国 家宽 02, type: http}\n"
            "  - {name: 香港 01, type: DIRECT}\n"
            "  - {name: 香港 01, type: ss}\n"
            "  - {name: 日本 01, type: reject}\n"
            "  - {name: 日本 02}\n")
        self.assertEqual(rc, 0)
        self.assertIn("  美国家宽·手动：美国 家宽 02\n", out)
        self.assertIn("  美国·手动：美国 家宽 02\n", out)
        self.assertIn("  香港·手动：香港 01\n", out)
        self.assertIn("  日本·手动：日本·无可用节点（占位，连不上）\n", out)
        self.assertIn("== 订阅里按类型排除的条目 4 个", out)
        for line in ["  美国 家宽 01（类型 direct）", "  香港 01（类型 DIRECT）", "  日本 01（类型 reject）",
                     "  日本 02（类型 （没写类型））"]:
            self.assertIn(line + "\n", out)
        self.assertIn("按名字和 FlClash 的类型排除推算", out)
        self.assertNotIn("美国 家宽 01", out.split("== 家宽版")[1])

    def test_plain_names_say_guess(self):
        """纯名字输入没有类型信息：标题写“只按名字推测”（B01）。"""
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
                f.write("美国 家宽 01\n")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                check_node_names.main([p, "--public", "--home"])
        self.assertIn("只按名字推测", buf.getvalue())
        self.assertNotIn("按类型排除的条目", buf.getvalue())

    def test_bad_input_does_not_echo_text(self):
        """家宽版审核第 2 轮 X3：订阅不是合格的 YAML 时只报行列和错误类型，不把出错那一行（可能带密码）显示出来。
        用的是虚构的标记文字。"""
        marker = "abc123secretMARK"
        for text in (f"proxies:\n  - {{name: 香港 01, type: ss, password: {marker}\n  - [\n",
                     f"proxies:\n  - name: 香港 01\n    password: {marker}\n   bad: [\n",
                     f"proxies: {marker}\n"):
            rc, out, err = self._run_clash(text)
            self.assertEqual(rc, 2, text)
            self.assertNotIn(marker, out + err, text)
            self.assertIn("读不了输入：", err, text)
        rc, out, err = self._run_clash(f"proxies:\n  - {{name: 香港 01, type: ss, password: {marker}\n  - [\n")
        self.assertRegex(err, r"不是合格的 YAML（第 \d+ 行第 \d+ 列附近）")

    def test_all_excluded_still_lists_reasons(self):
        """家宽版审核第 3 轮 C06：订阅里的条目全被按类型排除时，以前只说“没有读到任何节点名”；现在把排除的原因列出来，退出码仍是 2。"""
        rc, out, err = self._run_clash("proxies:\n  - {name: 美国 家宽 01, type: direct}\n  - {name: 香港 01, type: Reject}\n")
        self.assertEqual(rc, 2)
        self.assertIn("== 订阅里按类型排除的条目 2 个", out)
        self.assertIn("  香港 01（类型 Reject）\n", out)
        self.assertIn("没有读到任何能进组的节点名", err)

    def test_non_text_names_are_skipped(self):
        """第 3 轮 C06：没加引号的纯数字名 YAML 读成整数，mihomo 订阅解析略过名称不是文字的条目（provider.go）；
        以前工具用 str() 转成文字算作候选。现在略过、单独计数；加了引号的照常算。"""
        rc, out, _ = self._run_clash("proxies:\n  - {name: 123, type: ss}\n  - {name: \"456\", type: ss}\n"
                                     "  - {name: 香港 01, type: ss}\n")
        self.assertEqual(rc, 0)
        self.assertIn("== 订阅里名称不是文字的条目 1 个", out)
        self.assertIn("  香港·手动：香港 01\n", out)
        self.assertIn("  其他地区·手动：456\n", out)          # 加了引号的纯数字名是文字，照常算
        self.assertNotIn("123", out.split("== 家宽版")[1])

    def test_every_entry_is_accounted_for(self):
        """审核第 4 轮 D09：空值、没写名称、空名称、非文字名称、按类型排除、重名，每一种都有去处（候选、排除或按名称略过的个数），
        不再悄悄丢掉；只写个数，不列这些条目的原文。"""
        rc, out, _ = self._run_clash("proxies:\n  - null\n  - {type: ss}\n  - {name: '', type: ss}\n  - {name: 123, type: ss}\n"
                                     "  - {name: true, type: ss}\n  - {name: a-direct, type: direct}\n"
                                     "  - {name: 香港 01, type: ss}\n  - {name: 香港 01, type: ss}\n")
        self.assertEqual(rc, 0)
        self.assertIn("== 订阅里名称不是文字的条目 2 个", out)
        self.assertIn("== 订阅里按类型排除的条目 1 个", out)
        self.assertIn("== 另外按名称略过的（只写个数，不算进下面的统计）：不是一个条目（空值等） 1 个，没写名称或名称为空 2 个，"
                      "重名（只算第一个） 1 个 ==", out)
        self.assertIn("  香港·手动：香港 01\n", out)

    def _main_with(self, patch_name, exc, extra=()):
        import contextlib
        import io
        import os
        import sys
        import tempfile
        from unittest import mock
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
        import check_node_names
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "names.txt")
            with open(p, "w", encoding="utf-8") as f:
                f.write("香港 01\n")
            out, err = io.StringIO(), io.StringIO()
            target = check_node_names if patch_name == "load" else check_node_names.regions
            ctx = mock.patch.object(target, patch_name, side_effect=exc) if patch_name else contextlib.nullcontext()
            with ctx, contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = check_node_names.main([p, "--public", "--home", *[x.replace("<d>", d) for x in extra]])
        return rc, out.getvalue(), err.getvalue()

    def test_later_stages_do_not_echo_exceptions(self):
        """第 3 轮 C07：以前只有读输入那一步只报位置；读统一源（SourceError 原样打印、别的 YAML 异常直接抛出）、生成报告、
        写报告文件出错时仍可能把异常原文打出来（统一源的报错可能带上 local.yaml 里的内容）。用虚构的标记文字。"""
        import yaml
        from generator.model import SourceError
        marker = "abc123secretMARK"
        cases = [("load", SourceError(f"local.yaml 里 {marker} 重复"), "读不了统一源：统一源检查没通过"),
                 ("load", yaml.YAMLError(f"bad {marker}"), "读不了统一源："),
                 ("load", ValueError(marker), "读不了统一源：ValueError"),
                 ("render_report", RuntimeError(marker), "生成报告时出错：RuntimeError")]
        for name, exc, want in cases:
            rc, out, err = self._main_with(name, exc)
            self.assertEqual(rc, 2, name)
            self.assertNotIn(marker, out + err, name)
            self.assertIn(want, err, name)
        rc, out, err = self._main_with(None, None, ["--out", "<d>"])     # 报告文件的路径是个目录：写不了
        self.assertEqual(rc, 2)
        self.assertIn("写报告文件时出错：IsADirectoryError", err)

if __name__ == "__main__":
    unittest.main()
