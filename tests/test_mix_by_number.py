"""Loon：两个机场的普通节点按编号挨在一起（使用者 2026-12-25 定的，docs/06 第 39 项 ②）。
“台湾·手动”里是 台湾 01（主）、台湾 01（备）、台湾 02（主）……；家宽节点、自动换的组、其他地区、国外默认不混。
家宽版改六个“X·手动”，简易版（标准版、严格版）改六个地区组；完整版和别的软件一个字不改。

这里按 Loon 的写法把组展开：成员一个一个来，筛选选中的节点按订阅里的先后排。展开以后的先后和 App 里是不是一样，
要在真机上看（真机提示词里有这一项）。"""
import copy
import os
import random
import re
import sys
import unittest

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from generator import emit_loon, home, regions, verify          # noqa: E402
from helpers import model_and_plan, outputs, simple_spec        # noqa: E402

REGIONS = ("香港", "日本", "韩国", "台湾", "新加坡", "美国")
HOME = "loon/loon-jiakuan.conf"
SIMPLE = ("loon/loon-simple.conf", "loon/loon-simple-strict.conf")
FULL = ("loon/loon.conf", "loon/loon-strict.conf")
HOLDER = "·无可用节点"
CODE = {"香港": "HK", "日本": "JP", "韩国": "KR", "台湾": "TW", "新加坡": "SG", "美国": "US"}
NUMBERED = re.compile(r"F-(?:HK|JP|KR|TW|SG|US)-(?:\d\d|REST)")


def airports():
    """两个机场，名字的样子照使用者的（机场名、节点是编的）：主机场台湾用 🇨🇳、家宽接着普通的往下编、第一个带倍率；
    备用机场家宽单独从 01 编、名字后面带倍率和代码。主机场排在上面（后加的订阅排最前，真机上看到的）。"""
    flags = {"香港": "🇭🇰", "台湾": "🇨🇳", "日本": "🇯🇵", "新加坡": "🇸🇬", "韩国": "🇰🇷", "美国": "🇺🇸"}
    main, backup = [], []
    for r, normal, residential in (("香港", 4, 0), ("台湾", 4, 2), ("日本", 3, 1), ("新加坡", 5, 1), ("韩国", 0, 2), ("美国", 2, 2)):
        main += [f"{flags[r]} {r} {i:02d}" + (" [0.3X]" if i == 1 else "") + "·主" for i in range(1, normal + 1)]
        main += [f"{flags[r]} {r} {i:02d} 家宽·主" for i in range(normal + 1, normal + residential + 1)]
    main += ["🇩🇪 德国 01·主", "🇩🇪 德国 02·主"]
    flags["台湾"] = "🇹🇼"
    for r, normal, residential in (("香港", 2, 0), ("台湾", 3, 2), ("日本", 4, 2), ("新加坡", 1, 1), ("韩国", 0, 2), ("美国", 4, 1)):
        backup += [f"{flags[r]} {r}家宽 {i:02d}丨2x {CODE[r]}·备" for i in range(1, residential + 1)]
        backup += [f"{flags[r]} {r} {i:02d}丨1x {CODE[r]}·备" for i in range(1, normal + 1)]
    backup += ["🇺🇸 美国-费城·备", "🇬🇧 英国 01丨1x UK·备"]
    return main, backup


# 手写的期望（不是照生成器的写法算的）
WANT_NORMAL = {
    "香港": ["🇭🇰 香港 01 [0.3X]·主", "🇭🇰 香港 01丨1x HK·备", "🇭🇰 香港 02·主", "🇭🇰 香港 02丨1x HK·备", "🇭🇰 香港 03·主", "🇭🇰 香港 04·主"],
    "台湾": ["🇨🇳 台湾 01 [0.3X]·主", "🇹🇼 台湾 01丨1x TW·备", "🇨🇳 台湾 02·主", "🇹🇼 台湾 02丨1x TW·备", "🇨🇳 台湾 03·主",
           "🇹🇼 台湾 03丨1x TW·备", "🇨🇳 台湾 04·主"],
    "日本": ["🇯🇵 日本 01 [0.3X]·主", "🇯🇵 日本 01丨1x JP·备", "🇯🇵 日本 02·主", "🇯🇵 日本 02丨1x JP·备", "🇯🇵 日本 03·主",
           "🇯🇵 日本 03丨1x JP·备", "🇯🇵 日本 04丨1x JP·备"],
    "新加坡": ["🇸🇬 新加坡 01 [0.3X]·主", "🇸🇬 新加坡 01丨1x SG·备", "🇸🇬 新加坡 02·主", "🇸🇬 新加坡 03·主", "🇸🇬 新加坡 04·主", "🇸🇬 新加坡 05·主"],
    "韩国": [],
    "美国": ["🇺🇸 美国 01 [0.3X]·主", "🇺🇸 美国 01丨1x US·备", "🇺🇸 美国 02·主", "🇺🇸 美国 02丨1x US·备", "🇺🇸 美国 03丨1x US·备",
           "🇺🇸 美国 04丨1x US·备", "🇺🇸 美国-费城·备"],
}
WANT_HOME = {
    "香港": [],
    "台湾": ["🇨🇳 台湾 05 家宽·主", "🇨🇳 台湾 06 家宽·主", "🇹🇼 台湾家宽 01丨2x TW·备", "🇹🇼 台湾家宽 02丨2x TW·备"],
    "日本": ["🇯🇵 日本 04 家宽·主", "🇯🇵 日本家宽 01丨2x JP·备", "🇯🇵 日本家宽 02丨2x JP·备"],
    "新加坡": ["🇸🇬 新加坡 06 家宽·主", "🇸🇬 新加坡家宽 01丨2x SG·备"],
    "韩国": ["🇰🇷 韩国 01 家宽·主", "🇰🇷 韩国 02 家宽·主", "🇰🇷 韩国家宽 01丨2x KR·备", "🇰🇷 韩国家宽 02丨2x KR·备"],
    "美国": ["🇺🇸 美国 03 家宽·主", "🇺🇸 美国 04 家宽·主", "🇺🇸 美国家宽 01丨2x US·备"],
}


class Conf:
    """读一份 Loon 配置里的筛选和策略组，按订阅里的先后展开。"""

    def __init__(self, text):
        self.filters = dict(re.findall(r'^(\S+) = NameRegex, FilterKey = "(.+)"$', text, re.M))
        body = text.split("\n[Proxy Group]\n", 1)[1].split("\n[", 1)[0]
        self.groups = {}
        for line in body.splitlines():
            if line and not line.startswith("#"):
                name, rest = line.split(" = ", 1)
                self.groups[name] = [x for x in rest.split(",")[1:] if "=" not in x]
        self.rx = {k: re.compile(v) for k, v in self.filters.items()}

    def nodes(self, group, names):
        """这个组直接列着的节点（不往下展开别的组），带重复。"""
        out = []
        for x in self.groups[group]:
            if x in self.rx:
                out += [n for n in names if self.rx[x].search(n)]
        return out


def conf(rel):
    return Conf(outputs()[rel])


class Order(unittest.TestCase):
    def test_home_manual_groups_alternate(self):
        """家宽版：X·手动 先是普通节点按编号挨着排，没有编号的在它们后面，再是家宽（不混，主机场的在前）。"""
        c = conf(HOME)
        main, backup = airports()
        for r in REGIONS:
            with self.subTest(r):
                self.assertEqual(c.nodes(r + "·手动", main + backup), WANT_NORMAL[r] + WANT_HOME[r])

    def test_simple_region_groups_alternate(self):
        """简易版：六个地区组先是普通节点按编号挨着排，其余的（没有编号的、家宽的）按订阅里的先后跟在后面。"""
        main, backup = airports()
        both = main + backup
        for rel in SIMPLE:
            c = conf(rel)
            for r in REGIONS:
                with self.subTest(rel=rel, region=r):
                    numbered = [x for x in WANT_NORMAL[r] if "费城" not in x]
                    rest = [x for x in both if x in WANT_NORMAL[r] + WANT_HOME[r] and x not in numbered]
                    self.assertEqual(c.nodes(r, both), numbered + rest)

    def test_backup_on_top(self):
        """备用机场排在上面时，每个编号先是备用机场的。"""
        c = conf(HOME)
        main, backup = airports()
        self.assertEqual(c.nodes("台湾·手动", backup + main)[:4],
                         ["🇹🇼 台湾 01丨1x TW·备", "🇨🇳 台湾 01 [0.3X]·主", "🇹🇼 台湾 02丨1x TW·备", "🇨🇳 台湾 02·主"])

    def test_one_airport_keeps_its_order(self):
        """只有一个机场、节点按编号排的：先后和以前一样，排第一的（没点过时用的）还是它的 01。"""
        c = conf(HOME)
        main, _ = airports()
        for r in REGIONS:
            mine = [x for x in main if r in x]
            self.assertEqual(c.nodes(r + "·手动", main), [x for x in mine if "家宽" not in x] + [x for x in mine if "家宽" in x], r)

    def test_other_groups_are_not_mixed(self):
        """自动换的组、家宽的手动组、其他地区、国外默认、PayPal 固定组不混：只用原来的筛选，先主机场、后备用机场。
        备用机场的家宽从 01 开始编，混了的话 Claude、PayPal 没点过时用的就换成备用机场的了。"""
        main, backup = airports()
        both = main + backup
        for rel in (HOME,) + SIMPLE:
            c = conf(rel)
            mixed = [r + "·手动" for r in REGIONS] if rel == HOME else REGIONS
            for g, mem in c.groups.items():
                hit = [x for x in mem if NUMBERED.fullmatch(x)]
                self.assertEqual(bool(hit), g in mixed, (rel, g))
        c = conf(HOME)
        for r in ("台湾", "日本", "新加坡", "韩国", "美国"):
            self.assertEqual(c.nodes(r + "家宽·手动", both), WANT_HOME[r], r)
            self.assertEqual(c.nodes(r + "家宽", both), WANT_HOME[r], r)
        self.assertEqual(c.nodes("台湾", both)[:5], ["🇨🇳 台湾 01 [0.3X]·主", "🇨🇳 台湾 02·主", "🇨🇳 台湾 03·主", "🇨🇳 台湾 04·主",
                                                   "🇹🇼 台湾 01丨1x TW·备"])
        self.assertEqual(c.nodes("国外默认", both), both)

    def test_only_these_three_files(self):
        """完整版、别的软件的产物里没有这些筛选。"""
        for rel, text in outputs().items():
            has = bool(NUMBERED.search(text))
            self.assertEqual(has, rel in (HOME,) + SIMPLE, rel)


# 名字 → 归到哪个编号（None：不认，留在后面那条里）
SHAPES = {
    "日本": [("日本 01", 1), ("日本01", 1), ("日本-01", 1), ("日本_1", 1), ("日本 | 001", 1), ("🇯🇵 日本 1", 1), ("🇯🇵日本 07", 7),
           ("JP 03", 3), ("jp-03", 3), ("Japan 20", 20), ("🇯🇵 JPN 10·奶昔", 10), ("🇨🇳 日本 12 (1.5x)", 12), ("日本 05 0.5倍", 5),
           ("🇯🇵 日本 06 IEPL 专线", 6), ("🇯🇵 日本 06 东京", 6), ("日本 08丨2x JP·备", 8),
           ("日本 21", None), ("日本 100", None), ("日本 0101", None), ("日本 0", None), ("日本", None), ("日本 A1", None),
           ("日本 1.5x 01", None), ("日本 2x", None), ("日本 3倍", None), ("🇯🇵 日本 4K 01", None), ("🇯🇵 日本 5G 02", None),
           ("沪日 01", None), ("东京 01", None), ("🇯🇵 东京 01", None), ("IEPL 日本 01", None),
           ("日本 06 IEPL 专线", None), ("日本 06 香港", None), ("🇯🇵 日本 01 家宽", None), ("日本 01 住宅·主", None),
           ("🇯🇵 日本 01 解锁美国", None), ("🇯🇵 日本 01 → 美国", None), ("🇯🇵 日本 01 🇺🇸", None), ("🇺🇸 日本 01", None),
           ("日本 01 剩余流量：1 GB", None), ("日本·无可用节点", None)],
    "美国": [("US 01", 1), ("USA 02", 2), ("United States 03", 3), ("united_states-04", 4), ("🇺🇲 美国 05", 5), ("美國 06", 6),
           ("美国 01 US", 1), ("港美 01", None), ("Los Angeles 01", None), ("🇺🇸 美国-费城", None), ("AUS 01", None)],
    "香港": [("香港 01", 1), ("HK01", 1), ("Hong Kong 02", 2), ("🇭🇰 HKG 03", 3), ("香港→日本 01", None), ("香港中转 01", None)],
    "台湾": [("🇨🇳 台湾 01 [0.3X]·主", 1), ("🇹🇼 台湾 01丨1x TW·备", 1), ("臺灣 02", 2), ("🇹🇼 台灣 03", 3), ("深台 01", None),
           ("🇹🇼 台湾家宽 01丨2x TW·备", None)],
    "新加坡": [("新加坡 01", 1), ("狮城 02", 2), ("SG 03", 3), ("Singapore 4", 4), ("港坡 01", None), ("沪新 01", None)],
    "韩国": [("韩国 01", 1), ("韓國 02", 2), ("KR 03", 3), ("🇰🇷 Korea 04", 4), ("沪韩 01", None)],
}


class Shapes(unittest.TestCase):
    def test_which_names_have_a_number(self):
        c = conf(HOME)
        for r, cases in SHAPES.items():
            rows = [(int(k[-2:]), c.rx[k]) for k in c.groups[r + "·手动"] if re.fullmatch(r"F-[A-Z]{2}-\d\d", k)]
            self.assertEqual([n for n, _ in rows], list(range(1, 21)), r)
            for name, want in cases:
                with self.subTest(name):
                    self.assertEqual([n for n, rx in rows if rx.search(name)], [want] if want else [])

    def test_same_numbers_in_both_editions(self):
        """两版的编号筛选一字不差；简易版的开头照旧多排除占位的名字，排不排除结果一样。"""
        a, b = conf(HOME), conf(SIMPLE[0])
        for r in REGIONS:
            for n in range(1, 21):
                k = f"F-{CODE[r]}-{n:02d}"
                self.assertEqual(b.filters[k], "(?i)^(?!.*·无可用节点$)" + a.filters[k][len("(?i)^"):], k)
                self.assertFalse(a.rx[k].search(r + HOLDER))


def random_names(count, seed):
    """拼一批名字：国旗、地名（六个地区的国名和别的国家的、城市）、编号、各种尾巴、使用者会填的后缀。"""
    spec = model_and_plan()[0].region_spec
    rnd = random.Random(seed)
    core = [(r, w) for r in spec.regions for w in r.core_words + r.core_latin]
    other = [w for r in spec.regions + [spec.other] for tier in ("core", "rest") for w in sum(r.vocab(tier)[:2], [])]
    flags = [regions.flag(x) for r in spec.regions for x in r.flags] + [regions.flag(x) for x in spec.neutral_flags + ["DE", "GB", "IN"]]
    seps = ["", " ", "-", "_", " | ", "|", "  ", "·"]
    numbers = ["", "1", "01", "001", "2", "02", "9", "10", "010", "19", "20", "21", "101", "0", "1.5x", "2x", "3倍", "A1", "①", "0101", "1-1", "4K 01"]
    tails = ["", "", " [0.3X]", "丨1x TW", "[2x]", " (1.5x)", " 家宽", "住宅", " IEPL", " 专线", "中转", " → 日本", "->东京", " 解锁美国",
             " | 解锁 Netflix", " 香港中转", " 剩余流量：10GB", " 日本", "🇯🇵", " 🇺🇸", " 🇨🇳", " Tokyo", " 0.5倍", " 纽约时报", " via HK",
             " 蜂窝", " 星链", " 官网：a.com", " unlock", " TW", " 沪日", " | 台湾", " ✨"]
    out = []
    for _ in range(count):
        fl = rnd.choice(flags) if rnd.random() < .8 else ""
        if rnd.random() < .85:
            r, w = rnd.choice(core)
            if fl and rnd.random() < .6:
                fl = rnd.choice([regions.flag(x) for x in r.flags + ["CN"]])
        else:
            w = rnd.choice(other)
        w = (rnd.choice(["家宽", "IEPL", "沪", "via "]) if rnd.random() < .1 else "") + w
        out.append(fl + rnd.choice(seps) + w + rnd.choice(seps) + rnd.choice(numbers) + rnd.choice(tails)
                   + (rnd.choice(tails) if rnd.random() < .3 else "") + rnd.choice(["", "·主", "·备用机场", "·A", "·奶昔", "·B2"]))
    return list(dict.fromkeys(out))


class NothingLost(unittest.TestCase):
    """拆开以后每个组收到的节点和以前一样多、一样是那些，一个不重、一个不漏。"""

    @classmethod
    def setUpClass(cls):
        import check_icu
        cls.names = random_names(12000, 20261225) + check_icu.sample_names()[0][::3] + sum(airports(), [])
        cls.names = list(dict.fromkeys(cls.names))

    def test_home(self):
        c = conf(HOME)
        m = model_and_plan()[0]
        strict, wide = m.node_regexes_strict(), m.node_regexes()
        hits = 0
        for r in REGIONS:
            rid = CODE[r].lower()
            got = c.nodes(r + "·手动", self.names)
            self.assertEqual(len(got), len(set(got)), r + "·手动 有节点出现两次")
            a, b = re.compile(strict[rid]), re.compile(wide[rid])
            self.assertEqual(set(got), {x for x in self.names if (a.search(x) or b.search(x)) and not x.endswith(HOLDER)}, r)
            normal = re.compile(c.filters[f"F-{CODE[r]}-NORMAL"])
            for k in c.groups[r + "·手动"]:
                if NUMBERED.fullmatch(k):
                    mine = [x for x in self.names if c.rx[k].search(x)]
                    hits += len(mine) if not k.endswith("REST") else 0
                    self.assertEqual([x for x in mine if not normal.search(x)], [], k + " 收了普通档以外的")
        self.assertGreater(hits, 400)               # 真的拿有编号的名字比过，不是空转

    def test_simple(self):
        m = model_and_plan()[0]
        wide = m.node_regexes()
        for rel in SIMPLE:
            c = conf(rel)
            for r in REGIONS:
                got = c.nodes(r, self.names)
                self.assertEqual(len(got), len(set(got)), f"{rel} {r} 有节点出现两次")
                rx = re.compile(wide[CODE[r].lower()])
                self.assertEqual(set(got), {x for x in self.names if rx.search(x) and not x.endswith(HOLDER)}, (rel, r))

    def test_assigned_names_stay_where_they_were_put(self):
        """在 source/local.yaml 里指定了归属的名字：在指定的那个地区里正好一次，不进名字上写的那个地区；指定 none 的哪个组都不进。"""
        m, plan = model_and_plan()
        with open(os.path.join(ROOT, "source", "regions.yaml"), encoding="utf-8") as f:
            spec, errors = regions.parse(yaml.safe_load(f), {"assign": [{"name": "香港 01", "region": "jp"}, {"name": "日本 02", "region": "none"}]})
        self.assertEqual(errors, [])
        m = copy.deepcopy(m)
        m.region_spec, m._node_rx, m._node_rx_any = spec, None, None
        names = ["香港 01", "香港 02", "日本 01", "日本 02"]
        for text, tail in ((emit_loon.build(*home.derived(m), home=True), "·手动"), (emit_loon.build(m, plan, simple=True), "")):
            c = Conf(text)
            self.assertEqual(c.nodes("日本" + tail, names), ["日本 01", "香港 01"])
            self.assertEqual(c.nodes("香港" + tail, names), ["香港 02"])


class WrittenRight(unittest.TestCase):
    """写盘前的检查：编号的先后、漏掉一条、没有收“其余的”、写错正则、拿去给别的组用，都要报。"""

    def probs(self, rel, text):
        if text != outputs()[rel]:
            return verify.check_home_loon(text, simple_spec()["home"]) if rel == HOME else verify.check_simple("loon", text, simple_spec())
        self.fail("没改到")

    def test_breakage_is_caught(self):
        for rel, group in ((HOME, "台湾·手动"), (SIMPLE[0], "台湾"), (SIMPLE[1], "台湾")):
            text = outputs()[rel]
            head = f"\n{group} = select,"
            for what, old, new in (
                    ("两个编号对调", head + "F-TW-01,F-TW-02,", head + "F-TW-02,F-TW-01,"),
                    ("少了一个编号", head + "F-TW-01,", head),
                    ("少了其余的", ",F-TW-20,F-TW-REST,", ",F-TW-20,"),
                    ("其余的排到最前", head, head + "F-TW-REST,"),
                    ("同一条写两遍", ",F-TW-20,F-TW-REST,", ",F-TW-20,F-TW-20,F-TW-REST,"),
                    ("拿了别的地区的", ",F-TW-20,F-TW-REST,", ",F-TW-20,F-JP-REST,")):
                with self.subTest(rel=rel, what=what):
                    got = self.probs(rel, text.replace(old, new, 1))
                    self.assertTrue(any(group in x for x in got), (rel, what, got[:3]))
            for what, old, new in (
                    ("编号的正则改了", "\nF-TW-05 = NameRegex, FilterKey = \"(?i)^", "\nF-TW-05 = NameRegex, FilterKey = \"(?i)^(?!香港)"),
                    ("其余的没排除有编号的", "\nF-TW-REST = NameRegex, FilterKey = \"(?i)^", "\nF-TW-REST = NameRegex, FilterKey = \"(?i)^(?!香港)")):
                with self.subTest(rel=rel, what=what):
                    got = self.probs(rel, text.replace(old, new, 1))
                    self.assertTrue(any("F-TW-" in x for x in got), (rel, what, got[:3]))

    def test_written_filters_stay_short(self):
        """Loon 要把每条筛选都编一遍，编号的有 120 条：每条不到 700 字节，合起来不到原来全部筛选的六分之一。"""
        c = conf(HOME)
        short = [v for k, v in c.filters.items() if re.fullmatch(r"F-[A-Z]{2}-\d\d", k)]
        self.assertEqual(len(short), 120)
        self.assertLess(max(len(x.encode()) for x in short), 700)
        rest = sum(len(v.encode()) for k, v in c.filters.items() if not NUMBERED.fullmatch(k))
        self.assertLess(sum(len(x.encode()) for x in short), rest / 6)


if __name__ == "__main__":
    unittest.main()
