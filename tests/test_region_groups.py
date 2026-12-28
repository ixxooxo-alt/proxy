"""2026-12-22 使用者定的（docs/00、docs/06）：每个地区组只放自己地区的节点，所有软件都一样；除了“国外默认”，它放全部节点。
查 Loon、Stash、FlClash（mihomo）、Quantumult X 的家宽版和简易版，直接读写出来的配置，不看生成器的模型：
节点名和它在哪个地区是手写的，一个组（和它里面的组）收哪些节点，按各端配置里的筛选在这里自己算。
筛选用 Python 的正则算；App 用的正则引擎、收不收得到节点，要在 App 上看（docs/09、docs/12）。"""
import re
import unittest

import yaml

from helpers import outputs

SEVEN = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
HOMES = ["新加坡", "台湾", "日本", "美国", "韩国"]
HOLDER = "·无可用节点"
# 节点名（手写）→ 它在哪个地区。写了两个地区的，名字说不清落地：两个地区的手动层都收，自动换的组都不收
NODES = {"香港 01": "香港", "香港 13 家宽": "香港", "台湾 01": "台湾", "台湾 08 家宽": "台湾", "台灣 家寬 03": "台湾", "台湾 蜂窝 01": "台湾",
         "台湾 住宅 02": "台湾", "US 住宅 05": "美国", "住宅 日本 02": "日本",
         "日本 01": "日本", "日本 08 家宽": "日本", "日本 星链 01": "日本", "新加坡 01": "新加坡", "新加坡 12 家宽": "新加坡",
         "韩国 02": "韩国", "韩国 01 家宽": "韩国", "美国 01": "美国", "美国 10 家宽": "美国", "美国 蜂窝 星链 02": "美国",
         "英国 01": "其他地区", "德国 家宽 01": "其他地区", "日本-美国 01 家宽": "日本、美国"}
INFO = ["剩余流量：99.5 GB", "套餐到期：2027-01-01"]
SURE = [n for n, r in NODES.items() if "、" not in r]
EXPENSIVE = re.compile("家宽|家寬|住宅|蜂窝|星链")


def section(t, name):
    return [x for x in re.search(rf"^\[{re.escape(name)}\]\n(.*?)(?=^\[|\Z)", t, re.M | re.S).group(1).splitlines()
            if x and not x.startswith("#")]


def read_loon(t):
    """{组名: (类型, [成员])}：成员是组名、写在配置里的节点名，或者 re.Pattern（一条筛选）。"""
    flt = {k.strip(): re.compile(re.search(r'FilterKey = "(.*)"$', v).group(1))
           for k, v in (x.split("=", 1) for x in section(t, "Remote Filter"))}
    out = {}
    for line in section(t, "Proxy Group"):
        name, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        out[name] = (items[0], [flt.get(x, x) for x in items[1:] if "=" not in x])
    return out


def read_qx(t):
    out = {}
    for line in section(t, "policy"):
        kind, rest = line.split("=", 1)
        items = [x.strip() for x in rest.split(",")]
        rx = [re.compile(x.split("=", 1)[1]) for x in items if x.startswith("server-tag-regex=")]
        out[items[0]] = ({"static": "select", "available": "fallback"}[kind], [x for x in items[1:] if "=" not in x] + rx)
    return out


def read_yaml(t):
    out = {}
    for g in yaml.safe_load(t)["proxy-groups"]:
        pulls = [k for k in ("include-all", "include-all-providers", "use") if g.get(k)]
        assert bool(pulls) == ("filter" in g), g["name"]            # 收订阅节点的组都有筛选，没有只写一半的
        out[g["name"]] = (g["type"], list(g.get("proxies") or []) + [re.compile(x) for x in g.get("filter", "").split("`") if x])
    return out


READ = {"loon": read_loon, "stash": read_yaml, "mihomo": read_yaml, "quantumultx": read_qx}
FILES = {"loon/loon-%s.conf": 66, "stash/stash-%s.yaml": 94, "mihomo/mihomo-%s-profile.yaml": 67, "quantumultx/quantumultx-%s.conf": 54}
# 2026-12-24 使用者定的先后：常用的组和选节点的组在最前面
FRONT = ["Claude", "OpenAI", "Google AI", "PayPal", "国外默认"]
# 圈叉的家宽版没有“X·手动”（2026-12-27 起），直接在“X”“X家宽”里点节点
PICK = {"jiakuan": [r + "家宽·手动" for r in HOMES] + [r + "·手动" for r in SEVEN],
        "simple": ["PayPal·美国固定", "香港", "日本", "韩国", "台湾", "新加坡", "美国", "其他地区"]}
SIMPLE_COUNT = {"loon": 51, "stash": 51, "mihomo": 52, "quantumultx": 51}


def nodes_of(groups, name, seen=()):
    """name 这个组（一层层展开到底）收得到的节点：NODES、INFO 里的名字，和占位节点。"""
    assert name not in seen, seen + (name,)
    got = set()
    for x in groups[name][1]:
        if isinstance(x, re.Pattern):
            got |= {n for n in list(NODES) + INFO if x.search(n)}
        elif x in groups:
            got |= nodes_of(groups, x, seen + (name,))
        else:
            got.add(x)
    return got


class OneRegionPerGroup(unittest.TestCase):
    def each(self, edition):
        files = outputs()
        return [(pat % edition, READ[pat.split("/", 1)[0]](files[pat % edition]), count) for pat, count in FILES.items()]

    def only(self, got, want, region, where):
        """got 里除了 region 自己的占位节点，正好是 want。"""
        self.assertEqual(got - {region + HOLDER}, set(want), where)

    def test_home_edition(self):
        for rel, groups, count in self.each("jiakuan"):
            with self.subTest(rel):
                self.assertEqual(len(groups), count)
                for r in SEVEN:
                    mine = [n for n in SURE if NODES[n] == r]
                    unsure = [n for n, where in NODES.items() if "、" in where and r in where.split("、")]
                    if rel.startswith("quantumultx/"):              # 圈叉只有手选的组：挂了由小脚本在同一个组里换（test_home.QuantumultXSwitch）
                        self.assertEqual(groups[r][0], "select", r)
                        self.only(nodes_of(groups, r), mine + unsure, r, r)
                        continue
                    self.assertEqual((groups[r][0], groups[r + "·手动"][0]), ("fallback", "select"), r)
                    self.assertEqual(groups[r][1][0], r + "·手动")                   # 先用使用者点的那个
                    self.only(nodes_of(groups, r + "·手动"), mine + unsure, r, r)
                    self.only(nodes_of(groups, r), mine + unsure, r, r)
                    # 自动换的部分（手动层以外）：只有名字只指向这个地区的
                    self.only(nodes_of({**groups, "": ("", groups[r][1][1:])}, ""), mine, r, r)
                for r in HOMES:
                    mine = [n for n, where in NODES.items() if r in where.split("、") and EXPENSIVE.search(n)]
                    self.only(nodes_of(groups, r + "家宽"), mine, r, r + "家宽")
                for name, (kind, _) in groups.items():                            # 别的自动换的组也都不跨地区
                    if kind == "fallback":
                        self.assertLessEqual(len({NODES[n] for n in nodes_of(groups, name) if n in SURE}), 1, name)

    def test_paypal_never_switches_by_itself(self):
        """PayPal 只有美国的家宽，用的那个挂了不自动换：连不上，等它恢复或者自己点别的，地址不会自己变（使用者 2026-12-28：“不换”，
        docs/06 第 41 项）。从 PayPal 一路往下只有手选的组；一个美国家宽都没有时只剩占位，连不上，没有直连。"""
        want = {n for n, where in NODES.items() if "美国" in where.split("、") and EXPENSIVE.search(n)}

        def below(groups, name):
            return [name] + [y for x in groups[name][1] if x in groups for y in below(groups, x)]
        for edition in ("jiakuan", "simple"):
            for rel, groups, _ in self.each(edition):
                with self.subTest(rel):
                    chain = below(groups, "PayPal")
                    self.assertEqual({groups[x][0] for x in chain}, {"select"}, chain)
                    self.only(nodes_of(groups, "PayPal"), want, "美国", chain)
                    if edition == "jiakuan":            # Claude 选“美国家宽”时照旧在美国的家宽里自动换（圈叉由小脚本换）
                        self.assertEqual(groups["美国家宽"][0], "select" if rel.startswith("quantumultx/") else "fallback")

    def test_simple_edition(self):
        for rel, groups, _ in self.each("simple"):
            with self.subTest(rel):
                for r in SEVEN:
                    self.assertEqual(groups[r][0], "select", r)
                    self.assertFalse([x for x in groups[r][1] if x in groups], r)      # 里面直接是节点，没有别的组
                    self.only(nodes_of(groups, r), [n for n, where in NODES.items() if r in where.split("、")], r, r)

    def test_common_and_pick_groups_come_first(self):
        """常用的五个组、选节点的组排在最前面，其余的网站组接在后面，一个没少（使用者 2026-12-24：只挪位置，不删组、不改名）。"""
        for edition, pick in PICK.items():
            for rel, groups, count in self.each(edition):
                with self.subTest(rel):
                    names = list(groups)
                    pick = [x.replace("·手动", "") for x in pick] if rel.startswith("quantumultx/") else pick
                    self.assertEqual(names[:len(FRONT + pick)], FRONT + pick)
                    self.assertEqual(names[len(FRONT + pick)], "Grok")
                    self.assertEqual(len(names), count if edition == "jiakuan" else SIMPLE_COUNT[rel.split("/")[0]])

    def test_foreign_default_has_every_node(self):
        """国外默认：七个地区排在前面，后面是全部节点（提示行、占位节点不直接放）；别的业务组不直接放节点，除了圈叉家宽版的 PayPal
        （圈叉没有“美国家宽·手动”，“美国家宽”会被小脚本换，所以 PayPal 的节点直接在它自己里面点）。"""
        for edition in ("jiakuan", "simple"):
            for rel, groups, _ in self.each(edition):
                with self.subTest(rel):
                    kind, mem = groups["国外默认"]
                    self.assertEqual((kind, len(mem), sorted(mem[:7])), ("select", 8, sorted(SEVEN)))
                    # mihomo 的占位节点写在顶层 proxies、只收订阅的组看不到它；筛选本身不收它的只要求家宽版
                    skip = [] if rel == "mihomo/mihomo-simple-profile.yaml" else [r + HOLDER for r in SEVEN]
                    self.assertEqual({n for n in list(NODES) + INFO + skip if mem[7].search(n)}, set(NODES))
                    direct = [name for name, (_, x) in groups.items() if any(isinstance(y, re.Pattern) for y in x)
                              and not re.fullmatch("(?:%s)(?:家宽)?(?:·手动|·.{2}档)?" % "|".join(SEVEN), name)]
                    self.assertEqual(direct, ["PayPal"] * (rel == "quantumultx/quantumultx-jiakuan.conf") + ["国外默认"]
                                     + ["PayPal·美国固定"] * (edition == "simple") + ["境外DNS"] * rel.startswith("mihomo/"))


if __name__ == "__main__":
    unittest.main()
