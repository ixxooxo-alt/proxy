"""tools/compare_versions.py：上一版与当前版的对比工具。
它只出报告、不参与生成，但报告是交给审核方看“这一版到底改了什么”的依据，所以拆分和比较的逻辑也要有检查。"""
import collections
import contextlib
import io
import os
import sys
import tempfile
import unittest
from unittest import mock

from helpers import ROOT

sys.path.insert(0, os.path.join(ROOT, "tools"))
import compare_versions as cv  # noqa: E402

LOON_OLD = """# 注释
[General]
ipv6 = false
[Remote Filter]
F-HK = NameRegex, FilterKey = "OLD-HK"
[Proxy Group]
香港·手动 = select,F-HK
香港·自动 = url-test,F-HK,url = http://x/,interval = 300
[Rule]
DOMAIN-SUFFIX,a.example,甲
DOMAIN-SUFFIX,b.example,乙
FINAL,甲
"""
LOON_NEW = """[General]
ipv6 = false
[Remote Filter]
F-HK = NameRegex, FilterKey = "NEW-HK"
F-HK-AUTO = NameRegex, FilterKey = "NEW-HK-STRICT"
[Proxy Group]
香港·手动 = select,F-HK
香港·自动 = url-test,F-HK-AUTO,url = http://x/,interval = 300
[Rule]
DOMAIN-SUFFIX,a.example,甲
DOMAIN-SUFFIX,c.example,丙
DOMAIN-SUFFIX,b.example,乙
FINAL,甲
"""


class Units(unittest.TestCase):
    def setUp(self):
        self.labels = cv.Labels([("上一版 ", {"hk": "OLD-HK"}), ("宽 ", {"hk": "NEW-HK"}), ("严 ", {"hk": "NEW-HK-STRICT"})])

    def diff(self, old, new, rel="loon/loon.conf"):
        rows, same = cv.diff_units(cv.units_of(old, rel, self.labels), cv.units_of(new, rel, self.labels))
        return {sec: (added, removed, changed, order_ok) for sec, added, removed, changed, order_ok in rows}, same

    def test_loon_sections_are_compared_item_by_item(self):
        rows, same = self.diff(LOON_OLD, LOON_NEW)
        self.assertEqual(same, ["General（1 条）"])
        added, removed, changed, order_ok = rows["Remote Filter"]
        self.assertEqual(added, ['F-HK-AUTO = NameRegex, FilterKey = "<筛选：严 hk>"'])
        self.assertEqual((removed, order_ok), ([], True))
        self.assertEqual([(k, a, b) for k, a, b in changed],
                         [("F-HK", 'F-HK = NameRegex, FilterKey = "<筛选：上一版 hk>"', 'F-HK = NameRegex, FilterKey = "<筛选：宽 hk>"')])
        added, removed, changed, order_ok = rows["Proxy Group"]
        self.assertEqual((added, removed, [k for k, _, _ in changed]), ([], [], ["香港·自动"]))
        self.assertIn("去掉 `F-HK`；加上 `F-HK-AUTO`", cv._token_diff(changed[0][1], changed[0][2]))
        added, removed, changed, order_ok = rows["Rule"]
        self.assertEqual((added, removed, changed, order_ok), (["DOMAIN-SUFFIX,c.example,丙"], [], [], True))

    def test_reordering_of_kept_rules_is_reported(self):
        swapped = LOON_OLD.replace("DOMAIN-SUFFIX,a.example,甲\nDOMAIN-SUFFIX,b.example,乙\n",
                                   "DOMAIN-SUFFIX,b.example,乙\nDOMAIN-SUFFIX,a.example,甲\n")
        rows, _ = self.diff(LOON_OLD, swapped)
        self.assertEqual(rows["Rule"], ([], [], [], False), "两条规则换了先后：没有新增和删除，但顺序变了")

    def test_moved_group_whose_content_also_changed_is_reported(self):
        """策略组换了位置、内容又改了：以前先后只比内容没改的条目，Stash 简易版 51 个组全改过，挪了位置也报“顺序不变”（2026-12-24 查到）。"""
        old, new = ("甲 = select,F-HK\n", "乙 = select,F-HK\n"), ("乙 = select,F-HK,DIRECT\n", "甲 = select,F-HK,DIRECT\n")
        for rows, ok in ((new, False), (new[::-1], True)):
            got = self.diff("[Proxy Group]\n" + "".join(old), "[Proxy Group]\n" + "".join(rows))[0]["Proxy Group"]
            self.assertEqual((sorted(k for k, _, _ in got[2]), got[3]), (["乙", "甲"], ok))

    def test_change_that_only_reorders_an_item_says_so(self):
        """策略组只换了成员的先后（2026-10-07 的 Bilibili 港澳台：默认出口从台湾改成 DIRECT）：以前报告里只有一个空的“改动 X：”。"""
        old = "B 组 = select,台湾,香港,国外默认,DIRECT,img-url = https://x.example/b.png"
        new = "B 组 = select,DIRECT,台湾,香港,国外默认,img-url = https://x.example/b.png"
        self.assertEqual(cv._token_diff(old, new), "顺序改了：原来 `台湾，香港，国外默认，DIRECT`，现在 `DIRECT，台湾，香港，国外默认`")
        self.assertEqual(cv._token_diff(old, old.replace("香港", "日本")), "去掉 `香港`；加上 `日本`")

    def test_identical_text_has_no_rows(self):
        rows, same = self.diff(LOON_OLD, LOON_OLD)
        self.assertEqual(rows, {})
        self.assertEqual(len(same), 4)

    def test_comment_only_difference_is_stated_not_hidden(self):
        """两版只差注释（例如开头的版本号）：各分段逐条相同，但文件不同。报告要把有差别的行列出来，
        不能只写“没有变化”，也不能写成“和另一个产物的差异一模一样”（r8 → r9 的 Loon / Quantumult X 就是这种情况）。"""
        newer = LOON_OLD.replace("# 注释\n", "# 注释 第二版\n")
        self.assertEqual(self.diff(LOON_OLD, newer)[0], {})
        self.assertEqual(cv.raw_line_diff(LOON_OLD, newer), [("删除", "# 注释"), ("新增", "# 注释 第二版")])
        seen = {}
        first = "\n".join(cv.output_diff_lines(LOON_OLD, newer, "loon/loon.conf", self.labels, seen))
        second = "\n".join(cv.output_diff_lines(LOON_OLD, newer, "quantumultx/quantumultx.conf", self.labels, seen))
        for text in (first, second):
            self.assertIn("各分段的条目完全相同", text)
            self.assertIn("- 删除一行：`# 注释`", text)
            self.assertIn("- 新增一行：`# 注释 第二版`", text)
            self.assertNotIn("一模一样", text)
        self.assertEqual(seen, {}, "没有分段差异时不参与“和另一个产物一模一样”的合并")
        self.assertEqual(cv.output_diff_lines(LOON_OLD, LOON_OLD, "loon/loon.conf", self.labels, seen), ["逐字节相同。", ""])

    def test_identical_differences_are_listed_once(self):
        """同一个客户端的两份产物差异一模一样时，第二份只写“和第一份一样”，不重复列。"""
        seen = {}
        a = cv.output_diff_lines(LOON_OLD, LOON_NEW, "loon/loon.conf", self.labels, seen)
        b = cv.output_diff_lines(LOON_OLD, LOON_NEW, "loon/loon.conf", self.labels, seen)
        self.assertIn("- 新增：`DOMAIN-SUFFIX,c.example,丙`", a)
        self.assertTrue(any("一模一样（Remote Filter、Proxy Group、Rule）" in x for x in b), b)
        self.assertNotIn("- 新增：`DOMAIN-SUFFIX,c.example,丙`", b)

    def test_same_kind_of_change_on_many_items_is_listed_once(self):
        """很多条目改法相同、只是各自的地址不同（给每个策略组加上它自己的图标地址）：合并成一条，
        免得把别的改动淹没；改法不同的那一条仍然单独列出。"""
        names = ["甲", "乙", "丙", "丁", "戊", "己"]
        old = "[Proxy Group]\n" + "".join(f"{n} = select,DIRECT\n" for n in names) + "庚 = select,DIRECT\n"
        new = ("[Proxy Group]\n" + "".join(f"{n} = select,DIRECT,img-url = https://img.example/{i}.png\n" for i, n in enumerate(names))
               + "庚 = select,REJECT\n")
        lines = cv.output_diff_lines(old, new, "loon/loon.conf", self.labels, {})
        text = "\n".join(lines)
        self.assertIn("改动 7 条", text)
        self.assertIn("- 改动 6 条（`甲`、`乙`、`丙` 等，改法相同）：加上 `img-url = <各自的地址>`", lines)
        self.assertIn("- 改动 `庚`：去掉 `DIRECT`；加上 `REJECT`", lines)
        self.assertNotIn("img.example/3.png", text)
        # 不到合并的条数时逐条列出，地址原样保留
        few = cv.collapse_changes([(n, f"{n} = select,DIRECT", f"{n} = select,DIRECT,img-url = https://img.example/{n}.png")
                                   for n in names[:cv.COLLAPSE_AT - 1]])
        self.assertEqual(len(few), cv.COLLAPSE_AT - 1)
        self.assertIn("https://img.example/甲.png", few[0][1])

    def test_same_change_in_every_region_is_listed_once(self):
        """每个地区的组都做了同一种改动、只是各自的地区（和各自的地址）不同：合并成一条，并写明“各自的地区”。
        一种改动一条：换成宽的那条的、换成严的那条的分开列。"""
        regions = ["hk", "jp", "kr", "tw", "sg", "us"]
        labels = cv.Labels([("上一版 ", {r: f"OLD-{r}" for r in regions}), ("宽 ", {r: f"LOOSE-{r}" for r in regions}),
                            ("严 ", {r: f"STRICT-{r}" for r in regions})])
        old = "[policy]\n" + "".join(f"static={r}-手动, server-tag-regex=OLD-{r}\nurl-latency-benchmark={r}-自动, server-tag-regex=OLD-{r}\n"
                                     for r in regions)
        new = "[policy]\n" + "".join(f"static={r}-手动, server-tag-regex=LOOSE-{r}, img-url=https://img.example/{r}-m.png\n"
                                     f"url-latency-benchmark={r}-自动, server-tag-regex=STRICT-{r}, img-url=https://img.example/{r}-a.png\n"
                                     for r in regions)
        lines = cv.output_diff_lines(old, new, "quantumultx/quantumultx.conf", labels, {})
        merged = [x for x in lines if x.startswith("- 改动 6 条")]
        self.assertEqual(len(merged), 2, lines)
        for text, tier in ((merged[0], "宽"), (merged[1], "严")):
            for piece in ("去掉 `server-tag-regex=<筛选：上一版 各自的地区>`", f"server-tag-regex=<筛选：{tier} 各自的地区>", "img-url=<各自的地址>"):
                self.assertIn(piece, text)
        self.assertIn("`static=hk-手动`", merged[0])
        self.assertIn("`url-latency-benchmark=hk-自动`", merged[1])
        # Loon 的策略组引用的是筛选的名字（F-HK、F-HK-AUTO），同样按“各自的地区”合并
        ids = ["HK", "JP", "KR", "TW", "SG", "US"]
        old = "[Proxy Group]\n" + "".join(f"{i}自动 = url-test,F-{i},interval = 300\n" for i in ids)
        new = "[Proxy Group]\n" + "".join(f"{i}自动 = url-test,F-{i}-AUTO,interval = 300\n" for i in ids)
        lines = cv.output_diff_lines(old, new, "loon/loon.conf", labels, {})
        self.assertIn("- 改动 6 条（`HK自动`、`JP自动`、`KR自动` 等，改法相同）：去掉 `F-<各自的地区>`；加上 `F-<各自的地区>-AUTO`", lines)
        # 2026-12-25 起手动组把普通节点按编号拆开（F-HK-01、F-HK-REST）
        new = "[Proxy Group]\n" + "".join(f"{i}自动 = url-test,F-{i}-01,F-{i}-REST,interval = 300\n" for i in ids)
        self.assertIn("- 改动 6 条（`HK自动`、`JP自动`、`KR自动` 等，改法相同）：去掉 `F-<各自的地区>`；加上 `F-<各自的地区>-01，F-<各自的地区>-REST`",
                      cv.output_diff_lines(old, new, "loon/loon.conf", labels, {}))
        self.assertNotIn("img.example", "\n".join(lines))

    def test_mihomo_udp_guards_are_one_item(self):
        """2026-12-08 起 mihomo 每条交给代理组的规则后面紧跟一条 UDP 守卫，一千多条：报告里合成一项（几条、是不是都对得上），
        规则本身照常逐条比。上一版没有守卫时，报告里只多这一项，不是一千多条“加上”。"""
        old = "rules:\n  - DOMAIN-SUFFIX,a.example,甲\n  - DOMAIN,b.example,DIRECT\n  - MATCH,甲\n"
        new = ("rules:\n  - DOMAIN-SUFFIX,a.example,甲\n  - AND,((NETWORK,UDP),(DOMAIN-SUFFIX,a.example)),REJECT\n"
               "  - DOMAIN,b.example,DIRECT\n  - IP-CIDR,10.1.0.0/16,甲,no-resolve\n"
               "  - AND,((NETWORK,UDP),(IP-CIDR,10.1.0.0/16,no-resolve)),REJECT\n  - MATCH,甲\n  - MATCH,REJECT\n")
        rows, _ = self.diff(old, new, "mihomo/mihomo-core.yaml")
        added, removed, changed, order_ok = rows["规则（rules）"]
        self.assertEqual(added, ["IP-CIDR,10.1.0.0/16,甲,no-resolve", "MATCH,REJECT",
                                 "<UDP 守卫 AND,((NETWORK,UDP),(条件)),REJECT：2 条，都紧跟在条件相同的规则后面>"])
        self.assertEqual((removed, changed, order_ok), ([], [], True))
        # 有一条和前一条对不上（条件丢了 no-resolve）：这一项写出来
        odd = new.replace("(IP-CIDR,10.1.0.0/16,no-resolve)", "(IP-CIDR,10.1.0.0/16)")
        rows, _ = self.diff(new, odd, "mihomo/mihomo-core.yaml")
        self.assertEqual([(k, b) for k, _, b in rows["规则（rules）"][2]],
                         [("UDP 守卫", "<UDP 守卫 AND,((NETWORK,UDP),(条件)),REJECT：2 条，其中 1 条和前一条规则的条件对不上>")])

    def test_singbox_units(self):
        old = '{"dns": {"servers": [{"tag": "a"}], "rules": [{"rule_set": "x", "server": "a"}], "final": "a"},' \
              ' "route": {"rules": [{"domain_suffix": ["a.example", "b.example"], "outbound": "甲"}], "rule_set": [], "final": "甲"},' \
              ' "outbounds": [{"type": "direct", "tag": "甲"}]}'
        new = '{"dns": {"servers": [{"tag": "a"}], "rules": [{"domain": ["q.example"], "server": "a"}, {"rule_set": "x", "server": "a"}], "final": "a"},' \
              ' "route": {"rules": [{"domain_suffix": ["a.example", "b.example", "c.example"], "outbound": "甲"}],' \
              ' "rule_set": [{"type": "inline", "tag": "p", "rules": [{"domain_suffix": ["m.example", "n.example"]}]}], "final": "甲"},' \
              ' "outbounds": [{"type": "direct", "tag": "甲"}]}'
        rows, same = self.diff(old, new, "sing-box/sing-box-1.14.json")
        self.assertEqual(rows["DNS 规则（dns.rules）"][0], ['{"domain": ["q.example"], "server": "a"}'])
        self.assertTrue(rows["DNS 规则（dns.rules）"][3])
        added, removed, changed, _ = rows["路由规则（route.rules）"]
        self.assertEqual((added, removed, len(changed)), ([], [], 1), "只多了一个域名的规则算同一条的改动")
        self.assertEqual(cv._token_diff(changed[0][1], changed[0][2]), '加上 `"c.example"`')
        self.assertEqual(rows["规则集（route.rule_set）"][0], ['{"type": "inline", "tag": "p", "rules": "<domain_suffix 2 条>"}'])
        self.assertIn("出站与策略组（outbounds）（1 条）", same)

    def test_kinds_of_mismatch(self):
        self.assertIsNone(cv.kind(["hk"], ["hk"]))
        self.assertIn("哪个组都没进", cv.kind(["hk"], []))
        self.assertIn("提示行没排除", cv.kind([], ["hk"]))
        self.assertIn("不该进自动类组", cv.kind([], ["jp", "us"], auto=True))
        # 自动类组该进没进，可能是被当成说不清落地，也可能是被当成提示行：说法里不能只认定其中一种
        self.assertIn("说不清落地，或被当成提示行", cv.kind(["us"], [], auto=True))
        self.assertEqual(cv.kind(["hk"], ["hk", "us"]), "多进了别的地区")
        self.assertEqual(cv.kind(["us"], ["other"]), "没认出来，掉进其他地区")


class AgainstItself(unittest.TestCase):
    def test_stash_filters_get_their_own_label(self):
        """Stash 写进配置的筛选是同一条正则开头多一段排除内置策略名（r17 起）：报告里写成 <筛选：Stash宽 hk>，不是“未知的正则”
        （r17 出版本时第一次跑版本对比查出来的）。旧版本的正则不是 (?i)^ 开头的，跳过、不报错。"""
        from generator.emit_stash import exclude_builtins
        loose, strict, old_strict = "(?i)^" + "x" * 500, "(?i)^" + "y" * 500, "(?i)^" + "w" * 500
        labels = cv.Labels(cv.label_sets({"hk": loose}, {"hk": old_strict}, {"hk": loose}, {"hk": strict}))
        # 两版宽的那条相同：加了前缀的是这一版写进 Stash 的，不能标成“上一版”（r16 的 Stash 没有前缀）
        self.assertEqual(labels.sub(exclude_builtins(loose)), "<筛选：Stash宽 hk>")
        self.assertEqual(labels.sub(exclude_builtins(strict)), "<筛选：Stash严 hk>")
        self.assertEqual(labels.sub(exclude_builtins(old_strict)), "<筛选：上一版Stash严 hk>")
        self.assertEqual(labels.sub(loose), "<筛选：上一版 hk>")
        self.assertRegex(labels.sub("(?i)^" + "z" * 500), r"^<筛选：未知的正则 [0-9a-f]{6}>$")
        self.assertEqual(cv._stash_variant({"hk": "^old-without-icase"}), {})

    def test_unnamed_filters_that_differ_do_not_look_the_same(self):
        """没有起名的长正则（家宽版的都没有）：内容不同，标记就不同——以前都写成“未知的正则”，改了也看不出来（2026-12-22）。"""
        labels = cv.Labels([])
        a, b = labels.sub("甲" * 401), labels.sub("甲" * 400 + "乙")
        self.assertRegex(a, r"^<筛选：未知的正则 [0-9a-f]{6}>$")
        self.assertNotEqual(a, b)
        self.assertEqual(a, labels.sub("甲" * 401))
        self.assertEqual(labels.sub("短的"), "短的")

    def test_files_not_compared_item_by_item_are_listed(self):
        """扩展脚本、覆写这类文件不逐条比，但要列出来：新增的、没有了的、改了的、一样的（2026-12-22）。"""
        same = {"flclash/flclash-jiakuan.js": "a", "loon/loon.conf": "b", "private/secret.conf": "x"}
        dist = {"old": {**same, "stash/stash-simple.stoverride": "一行", "old/gone.txt": "x"},
                "new": {**same, "stash/stash-simple.stoverride": "一行\n两行", "flclash/flclash-simple.js": "新的"}}
        with tempfile.TemporaryDirectory() as tmp:
            for side, files in dist.items():
                for rel, body in files.items():
                    path = os.path.join(tmp, side, "dist", rel)
                    os.makedirs(os.path.dirname(path), exist_ok=True)
                    with open(path, "w", encoding="utf-8") as f:
                        f.write(body)
            with mock.patch.object(cv, "ROOT", os.path.join(tmp, "new")):
                text = "\n".join(cv.other_files_lines(os.path.join(tmp, "old"), "甲"))
        self.assertIn("- `old/gone.txt`：甲 有，这一版没有了。", text)
        self.assertIn("- `flclash/flclash-simple.js`：甲 没有，这一版新增，6 字节。", text)
        self.assertIn("- `stash/stash-simple.stoverride`：改了，6 → 13 字节。", text)
        self.assertIn("- `flclash/flclash-jiakuan.js`：逐字节相同。", text)
        self.assertNotIn("secret", text)
        self.assertNotIn("loon/loon.conf", text)

    def test_old_simple_filters_get_their_own_label(self):
        """上一版自己的简易版筛选也起名（r22 送审稿的版本对比报告里，r21b 简易版的几条写成了“未知的正则”：工具只给这一版的起名，
        “港”的正则一变就对不上）。两版相同时标成这一版的。"""
        new_any, old_any = "(?i)^" + "n" * 500, "(?i)^" + "o" * 500
        labels = cv.Labels([("全部节点", {"": new_any})] + cv.old_simple_label_sets({"全部节点": old_any, "Stash全部节点": new_any}))
        self.assertEqual(labels.sub(old_any), "<筛选：上一版全部节点>")
        self.assertEqual(labels.sub(new_any), "<筛选：全部节点>")
        self.assertEqual(cv.old_simple_label_sets(None), [])

    def test_placeholder_condition_keeps_the_label(self):
        """Loon、Quantumult X 简易版的筛选（2026-12-22 起）只比原来多一段“不收占位”，Quantumult X 的地区组再单独收自己的那一个：
        标记照旧、后面注明，不写成“未知的正则”，也不和原来的混成一样。"""
        from generator.home import NO_PLACEHOLDER, keep_placeholder, with_condition
        loose = "(?i)^" + "x" * 500
        labels = cv.Labels([("宽 ", {"hk": loose})])
        self.assertEqual(labels.sub(with_condition(loose, NO_PLACEHOLDER)), "<筛选：宽 hk，不收占位>")
        self.assertEqual(labels.sub(loose), "<筛选：宽 hk>")
        self.assertEqual(labels.sub(keep_placeholder(with_condition(loose, NO_PLACEHOLDER), "香港·无可用节点")),
                         "<筛选：宽 hk，占位只收 香港·无可用节点>")
        self.assertRegex(labels.sub(with_condition("(?i)^" + "z" * 500, NO_PLACEHOLDER)), r"^<筛选：未知的正则 [0-9a-f]{6}>$")

    def test_old_rules_returns_the_old_simple_filters(self):
        """拿这个工程自己当“上一版”：old_rules 算出来的简易版筛选，和这一版 simple_label_sets 的一样。"""
        _loose, _strict, _version, simple = cv.old_rules(cv.ROOT)
        m = cv.load(cv.ROOT, include_local=False)
        self.assertEqual({k: v[""] for k, v in cv.simple_label_sets(m)}, simple)

    def test_comparing_the_project_with_itself_reports_no_change(self):
        """拿当前工程当“上一版”：节点分组没有任何名字变化；有 dist/ 时二十四份配置（完整版十份：标准版七份、严格版三份，Stash 的两份是 r16 加的；
        2026-10-21 起另有简易版十份，2026-12-22 起另有家宽版四份）和没有逐条比的那些文件都逐字节相同，
        严格版一节照常列出它和标准版的差别，自有远程规则文件和“上一版”一模一样。
        顺带核对 --out：结果写到指定的文件，缺省的那份（docs/evidence/与上一版的对比.md）不动。"""
        default = os.path.join(ROOT, cv.OUT)

        def default_bytes():
            if not os.path.exists(default):
                return None
            with open(default, "rb") as f:
                return f.read()

        before = default_bytes()
        with tempfile.TemporaryDirectory() as d:
            target = os.path.join(d, "对比.md")
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = cv.main(["--old", ROOT, "--old-label", "甲", "--new-label", "乙", "--write", "--out", target])
            with open(target, encoding="utf-8") as f:
                out = f.read()
        self.assertEqual(rc, 0)
        self.assertIn("已写入", buf.getvalue())
        self.assertTrue(out.startswith("# 版本对比：甲 → 乙\n"))
        self.assertIn(" --write --out ", out.splitlines()[2])
        self.assertEqual(default_bytes(), before, "--out 指到别处时不该改动缺省的那份")
        self.assertIn("### 手动组的归属变了（0 个）", out)
        self.assertIn("只是自动 / 故障转移 / 负载均衡的成员变了（0 个）", out)
        self.assertRegex(out, r"\| 乙 \| (\d+) \| 0 \| \1 \| 0 \|")
        if os.path.exists(os.path.join(ROOT, "dist", "loon", "loon.conf")):
            others = sorted(set(cv._dist_files(ROOT)) - set(cv.OUTPUTS) - set(cv.OWN_RULE_FILES))
            self.assertIn("flclash/flclash-jiakuan.js", others)
            self.assertEqual(out.count("逐字节相同。"), 24 + len(others))
            self.assertEqual(len(cv.OUTPUTS), 24)
            # 第七节（2026-10-21）：同一版的简易版对照完整版，十对都列出，而且确实有差别（策略组不同）
            self.assertIn("## 七、简易版：乙 的简易版相对同一版的完整版", out)
            self.assertEqual(len(cv.SIMPLE_PAIRS), 10)
            for simple_rel, full_rel in cv.SIMPLE_PAIRS:
                self.assertIn(f"### `{simple_rel}` 对照 `{full_rel}`", out)
            self.assertNotIn("<筛选：未知的正则", out)
            # 和自己比：没有任何顺序变化。第七节（简易版对照完整版）里 Loon 的 [Remote Filter] 每条都多排除占位节点的名字
            # （2026-12-22 起），两份 Loon 简易版各列出两条改动（其他地区、PayPal 固定入口），六个地区的 2026-12-25 起换成按编号拆开的，
            # 新增的只列前 MAX_ITEMS 条；Quantumult X 的写在 [policy] 里
            simple_part = out.split("## 七、", 1)[1]
            # 策略组的先后两种布局不同（2026-12-24 起简易版把常用的组和选节点的组排在最前面）：十对都报
            self.assertNotIn("顺序变了", out.split("## 七、", 1)[0])
            moved = collections.Counter(x.split("**")[1] for x in simple_part.splitlines() if "顺序变了" in x)
            self.assertEqual(moved, {"Proxy Group": 2, "policy": 2, "策略组（proxy-groups）": 4, "出站与策略组（outbounds）": 2})
            for simple_rel, full_rel in cv.SIMPLE_PAIRS:
                part = simple_part.split(f"### `{simple_rel}` 对照 `{full_rel}`", 1)[1].split("\n### ", 1)[0]
                # Loon 每条都多排除占位（新增的、改动的）；Quantumult X 的正则直接写在组里：“国外默认”一条，
                # 六个地区、其他地区、PayPal 固定入口八条另外收自己的占位
                app = simple_rel.split("/")[0]
                self.assertEqual((part.count("，不收占位>"), part.count("，占位只收 ")),
                                 {"loon": (cv.MAX_ITEMS + 2, 0), "quantumultx": (1, 8)}.get(app, (0, 0)), simple_rel)
                self.assertEqual("- 新增：`F-HK-01 = NameRegex, FilterKey = \"<筛选：按编号 hk-01，不收占位>\"`" in part, app == "loon", simple_rel)
            self.assertIn("## 六、严格版：乙 的严格版相对同一版的标准版", out)
            self.assertIn("### `loon/loon-strict.conf` 对照 `loon/loon.conf`", out)
            self.assertIn("### `stash/stash-strict.yaml` 对照 `stash/stash.yaml`", out)
            self.assertIn("GEOIP,CN,国内直连,no-resolve", out)
            self.assertIn("domain-fallback.list", out)
            self.assertEqual(out.count("和 甲 的一模一样。"), len(cv.OWN_RULE_FILES))      # 2026-10-07 起是 4 个
            self.assertNotIn("严格版没有起作用", out)


class StrictSection(unittest.TestCase):
    def test_rule_file_stats(self):
        text = "# 注释\nDOMAIN-SUFFIX,a.example\nDOMAIN-SUFFIX,b.example\nDOMAIN,c.example\n"
        self.assertEqual(cv._rule_file_stats(text), f"{len(text.encode('utf-8')):,} 字节，规则 3 条（DOMAIN 1、DOMAIN-SUFFIX 2）")

    def test_missing_strict_output_in_old_version_is_reported_as_new(self):
        """上一版没有严格版时（r11 及更早），第五节写明“这一版新增”，不是含糊的“缺文件”。"""
        if not os.path.exists(os.path.join(ROOT, "dist", "loon", "loon-strict.conf")):
            self.skipTest("尚未生成 dist/")
        with tempfile.TemporaryDirectory() as old:
            L = []
            labels = cv.Labels([])
            cv.outputs_section(L, old, labels, "甲", "乙")
            text = "\n".join(L)
            self.assertEqual(text.count("是这一版新增的严格版"), 2)
            self.assertEqual(text.count("缺文件，没有比。"), 6, "上一版目录是空的：六份标准版都没法比")
            self.assertEqual(text.count("Stash 的配置是 2026-10-13 新增的"), 2, "Stash 的两份写明是这一版新增的")
            # 简易版（2026-10-21）：十份都写明是这一版新增的，Stash 的两份不能被说成“Stash 是 2026-10-13 新增的”
            self.assertEqual(text.count("是这一版新增的简易版"), 10)
            self.assertEqual(text.count("是这一版新增的家宽版"), 4)
            L = []
            cv.strict_section(L, old, labels, "甲", "乙")
            self.assertEqual("\n".join(L).count("甲 没有这个文件。"), len(cv.OWN_RULE_FILES))


if __name__ == "__main__":
    unittest.main()
