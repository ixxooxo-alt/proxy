"""策略组图标（2026-10-05 起启用，用户 2026-10-04 的要求）。图标只影响显示，不影响分流。

图片在用户自己的图标仓库里，不在本工程里；本工程只把图片地址写进 Loon（img-url）、Quantumult X（img-url）、
mihomo（icon），sing-box 没有图标字段。这里检查：
  - 每个策略组写的是它自己的那张图，地址和图标仓库公布的写法一致；
  - 已经写进配置、图还没有传到图标仓库的组可以登记在 icons.yaml 的 pending 里，地址写法相同
    （2026-10-06 的 Apple Push 这样登记过半天，当天图传到图标仓库以后挪进了 available；现在 pending 是空的）；
  - 地址可以原样放进用逗号分隔参数的一行里；
  - 关掉图标后，产物里除了图标什么都不变；
  - 组找不到图时，公开产物直接生成失败。
图片文件是否真的在图标仓库里，由 tools/check_icons.py 拿图标仓库的检出目录核对（需要那个目录，不在自动测试里）。"""
import copy
import json
import re
import unittest
from urllib.parse import unquote

from helpers import CLIENT_FILES, build, is_simple, model_and_plan, parsed, text

from generator import model as model_mod, verify

BASE = "https://raw.githubusercontent.com/ixxooxo-alt/icon/main/256px/"
# 这几个地址照抄自图标仓库自己公布的清单（icon-urls.json 的 url_256px；2026-10-04 的提交 0f50f8f 时抄的，到 10 月 5 日的 2d43eae 该文件没有变）：
# 名字里有空格、加号、间隔号、斜杠、汉字的各取一个，用来核对本工程的编码方式和它一致
PUBLISHED = {
    "OpenAI": BASE + "OpenAI.png",
    "X": BASE + "X.png",
    "Google AI": BASE + "Google%20AI.png",
    "Disney+": BASE + "Disney%2B.png",
    "其他 AI": BASE + "%E5%85%B6%E4%BB%96%20AI.png",
    "Apple Music/TV": BASE + "Apple%20Music%EF%BC%8FTV.png",
    "PayPal·美国固定": BASE + "PayPal%C2%B7%E7%BE%8E%E5%9B%BD%E5%9B%BA%E5%AE%9A.png",
    "香港·手动优先": BASE + "%E9%A6%99%E6%B8%AF%C2%B7%E6%89%8B%E5%8A%A8%E4%BC%98%E5%85%88.png",
}
WITH_ICONS = ("loon", "quantumultx", "mihomo-profile", "mihomo-core", "loon-strict", "quantumultx-strict", "stash", "stash-strict",
              # 简易版（2026-10-21）
              "loon-simple", "quantumultx-simple", "mihomo-simple-profile", "mihomo-simple-core", "loon-simple-strict",
              "quantumultx-simple-strict", "stash-simple", "stash-simple-strict")
# Loon / Quantumult X / mihomo / Stash 的策略组总数：业务组 43 个（2026-10-06 加了 Apple Push，之前是 42 个）+ 专用入口 1 个
# （PayPal·美国固定；Netflix·解锁入口 2026-10-07 取消，待决事项第 3 项）+ 地区入口 7 个 + 六个地区各 5 个模式组 30 个。
# 简易版（2026-10-21，docs/10）：业务组 43 + PayPal·美国固定 + 六个地区 + 其他地区 = 51 个；mihomo 另有藏起来的“境外DNS”，52 个。
# 增减策略组时要同时改这里
GROUPS = 81
GROUPS_SIMPLE = 51


def group_count(client: str) -> int:
    if not is_simple(client):
        return GROUPS
    return GROUPS_SIMPLE + (1 if client.startswith("mihomo") else 0)


def icons_in(client: str, source: str = None) -> dict:
    """{策略组名: 图标地址}，直接从产物文本里读（没有图标的组不出现）。"""
    out = {}
    if client.startswith(("mihomo", "stash")):
        conf = parsed(client) if source is None else __import__("yaml").safe_load(source)
        for g in conf["proxy-groups"]:
            if "icon" in g:
                out[g["name"]] = g["icon"]
        return out
    t = text(client) if source is None else source
    section, want = None, "Proxy Group" if client.startswith("loon") else "policy"
    for line in t.splitlines():
        if line.startswith("["):
            section = line.strip("[]")
            continue
        if section != want or not line.strip() or line.startswith(("#", ";")):
            continue
        if client.startswith("loon"):
            name = line.split(" = ", 1)[0]
            m = re.search(r",img-url = (\S+)$", line)
        else:
            name = line.split("=", 1)[1].split(",", 1)[0].strip()
            m = re.search(r", img-url=(\S+)$", line)
        if m:
            out[name] = m.group(1)
    return out


def group_names(client: str) -> list:
    if client.startswith(("mihomo", "stash")):
        return [g["name"] for g in parsed(client)["proxy-groups"]]
    c = parsed(client)
    return list(c["groups"] if client.startswith("loon") else c["policies"])


class Icons(unittest.TestCase):
    def test_every_group_carries_its_own_icon(self):
        m, _ = model_and_plan()
        renamed = m.icons["renamed"]
        self.assertEqual(sorted(set(WITH_ICONS)), sorted(c for c in CLIENT_FILES if not c.startswith("singbox")))
        for client in WITH_ICONS:
            names = group_names(client)
            icons = icons_in(client)
            self.assertEqual(len(names), group_count(client), client)
            self.assertEqual(sorted(icons), sorted(names), f"{client}：每个策略组都要有图标，也不能多出别的")
            for name, url in icons.items():
                self.assertTrue(url.startswith(BASE) and url.endswith(".png"), f"{client} {name}: {url}")
                file_name = unquote(url[len(BASE):-len(".png")])
                self.assertEqual(file_name, renamed.get(name, name), f"{client} {name} 写的不是它自己的图：{url}")
            # 借用别的组的图（简易版的“境外DNS”用“国外默认”的，使用者 2026-10-21 定的“图标就用旧的”）是唯一允许的重复
            borrowed = [n for n in names if renamed.get(n) in names]
            self.assertEqual(borrowed, ["境外DNS"] if client.startswith("mihomo-simple") else [], client)
            self.assertEqual(len(set(icons.values())), len(icons) - len(borrowed), f"{client}：两个组用了同一个地址")
            # 这一个不在图标仓库的地址清单（icon-urls.json）里：图是 2026-10-06 单独加的（提交 f250126），
            # 图标仓库在 README 里给的链接就是这个写法
            self.assertEqual(icons["Apple Push"], BASE + "Apple%20Push.png", client)

    def test_urls_match_what_the_icon_repository_publishes(self):
        for client in WITH_ICONS:
            icons = icons_in(client)
            for name, url in PUBLISHED.items():
                if is_simple(client) and name == "香港·手动优先":
                    continue          # 简易版没有模式组
                self.assertEqual(icons[name], url, f"{client} {name}")

    def test_urls_are_safe_inside_a_comma_separated_line(self):
        """Loon / Quantumult X 的一行用逗号分隔参数：地址里不能有逗号、空格、引号这些。"""
        for client in WITH_ICONS:
            for name, url in icons_in(client).items():
                self.assertRegex(url, r"^https://[A-Za-z0-9.-]+/[A-Za-z0-9._~%/-]+$", f"{client} {name}")
        # 每个组一行，图标参数在行尾，而且只出现一次
        for client in ("loon", "quantumultx", "loon-strict", "quantumultx-strict",
                       "loon-simple", "quantumultx-simple", "loon-simple-strict", "quantumultx-simple-strict"):
            mark = "img-url = " if client.startswith("loon") else "img-url="
            lines = [ln for ln in text(client).splitlines() if mark in ln and not ln.startswith("#")]
            self.assertEqual(len(lines), group_count(client), client)
            for ln in lines:
                self.assertEqual(ln.count("img-url"), 1, ln[:60])
                self.assertRegex(ln, r"img-url ?= ?https://\S+\.png$", ln[:60])

    def test_singbox_has_no_icon_fields(self):
        for client in ("singbox-1.14", "singbox-1.12", "singbox-simple-1.14", "singbox-simple-1.12"):
            conf = json.loads(text(client))
            keys = {k for o in conf["outbounds"] for k in o}
            self.assertFalse({k for k in keys if "icon" in k or "img" in k}, client)
            self.assertNotIn("ixxooxo-alt/icon", text(client), client)

    def test_registry_covers_exactly_the_groups(self):
        m, _ = model_and_plan()
        ic = m.icons
        self.assertTrue(ic["enabled"])
        self.assertRegex(ic["checked_commit"], r"^[0-9a-f]{40}$")
        used = {m.icon_file(n) for c in ("mihomo-core", "mihomo-simple-core") for n in group_names(c)}
        # 已经写进配置、图还没有传到图标仓库的组登记在 pending 里。现在没有：2026-10-06 加的 Apple Push 当天下午
        # 由用户传到了图标仓库（提交 f250126），已经挪进 available。以后再有这样的组，这里和 icons.yaml 一起改
        self.assertEqual(ic["pending"], [])
        self.assertIn("Apple Push", ic["available"])
        self.assertFalse(set(ic["pending"]) & set(ic["available"]))
        self.assertLessEqual(set(ic["pending"]), used)
        self.assertLessEqual(used, set(ic["available"]) | set(ic["pending"]))
        self.assertEqual(sorted(set(ic["available"]) - used), ["DIRECT", "Netflix·解锁入口", "REJECT", "无可用节点"],
                         "icons.yaml 的说明里写着：图标仓库里多出来、没有用到的只有这四张")
        self.assertEqual(len(ic["available"]), len(set(ic["available"])))

    def test_a_group_whose_icon_is_not_uploaded_yet_can_be_registered_as_pending(self):
        """图还没传到图标仓库、但地址已经定了的组：登记在 pending 里，配置照样写它的地址，产物和图在 available 里时逐字相同。
        两边都没登记才算“没有图标”（那种情况由下面 test_missing_icon… 检查）。"""
        m, plan = model_and_plan()
        moved = copy.copy(m)
        moved.icons = {**m.icons, "available": [x for x in m.icons["available"] if x != "Apple Push"], "pending": ["Apple Push"]}
        self.assertEqual(model_mod._check_icons(moved.icons), [])
        self.assertEqual(moved.icon_url("Apple Push"), BASE + "Apple%20Push.png")
        self.assertEqual(build.render_public(moved, plan), build.render_public(m, plan))
        gone = copy.copy(m)
        gone.icons = {**m.icons, "available": [x for x in m.icons["available"] if x != "Apple Push"], "pending": []}
        with self.assertRaises(model_mod.SourceError) as cm:
            build.render_public(gone, plan)
        self.assertIn("Apple Push", str(cm.exception))

    def test_switching_icons_off_changes_nothing_else(self):
        m, plan = model_and_plan()
        off = copy.copy(m)
        off.icons = {**m.icons, "enabled": False}
        files = build.render_public(off, plan)
        icon_param = {"loon": r",img-url = \S+$", "quantumultx": r", img-url=\S+$", "mihomo": r"^    icon: \S+\n",
                      "stash": r"^    icon: \S+\n"}
        strip = {CLIENT_FILES[c]: icon_param[CLIENT_FILES[c].split("/", 1)[0]] for c in WITH_ICONS}     # 完整版、简易版都算
        self.assertEqual(len(strip), 16)
        on = build.render_public(m, plan)
        for rel, pattern in strip.items():
            self.assertNotIn("ixxooxo-alt/icon", files[rel], rel)
            without = re.sub(pattern, "", on[rel], flags=re.M)
            # Loon / Quantumult X 的那一行说明图标的注释在关掉以后仍然保留，所以两边逐字相同
            self.assertEqual(without, files[rel], f"{rel}：关掉图标后，除了图标参数以外还有别的地方变了")
        for rel in ("sing-box/sing-box-1.14.json", "sing-box/sing-box-1.12.json",
                    "sing-box/sing-box-simple-1.14.json", "sing-box/sing-box-simple-1.12.json"):
            self.assertEqual(on[rel], files[rel], rel)

    def test_missing_icon_fails_the_public_build_but_not_a_private_one(self):
        m, plan = model_and_plan()
        broken = copy.copy(m)
        broken.icons = {**m.icons, "available": [x for x in m.icons["available"] if x != "OpenAI"]}
        with self.assertRaises(model_mod.SourceError) as cm:
            build.render_public(broken, plan)
        self.assertIn("OpenAI", str(cm.exception))
        self.assertIn("没有图标", str(cm.exception))
        broken.icons_strict = False          # 带本地覆盖的私密模型：不给这个组写图标，其余照常
        self.assertIsNone(broken.icon_url("OpenAI"))
        self.assertEqual(broken.icon_url("Claude"), BASE + "Claude.png")
        files = build.render_public(broken, plan)
        self.assertNotIn("OpenAI.png", files["loon/loon.conf"])
        self.assertIn("Claude.png", files["loon/loon.conf"])

    def test_bad_registry_is_rejected(self):
        good = model_and_plan()[0].icons
        check = model_mod._check_icons
        self.assertEqual(check(good), [])
        self.assertEqual(check({"enabled": False, "base_url": "乱写也没关系"}), [], "没启用时不检查其余字段")
        for change, needle in (({"base_url": "http://example.com/a/"}, "base_url"),
                               ({"base_url": "https://example.com/a"}, "base_url"),
                               ({"base_url": "https://example.com/a b/"}, "base_url"),
                               ({"base_url": "https://example.com/a,b/"}, "base_url"),
                               ({"ext": "png"}, "ext"),
                               ({"available": []}, "available"),
                               ({"available": good["available"] + ["OpenAI"]}, "重复"),
                               ({"available": [x for x in good["available"] if x != "Apple Music／TV"]}, "renamed"),
                               ({"available": good["available"] + ["a/b"]}, "斜杠"),
                               ({"pending": ["OpenAI"]}, "不该再留在 pending"),
                               ({"pending": ["a/b"]}, "斜杠"),
                               ({"pending": ["甲", "甲"]}, "重复"),
                               ({"pending": "Apple Push"}, "pending"),
                               ({"enabled": "yes"}, "enabled")):
            errors = check({**good, **change})
            self.assertTrue(any(needle in e for e in errors), f"{change} 应该被拒绝，得到 {errors}")


class CheckIconsTool(unittest.TestCase):
    """tools/check_icons.py 不连图标仓库也能核对的部分。图标核对要图标仓库的检出目录，平时的自动测试不跑它；
    2026-12-18 全套检查才查出两处没跟上：读到 Stash 换订阅用的覆写（2026-12-13 起的公开产物，没有策略组）就报错退出，
    后面一个图标都没核对；家宽版（2026-12-13 起）四份被算进完整版，报“完整版各端带图标的策略组数量不一样”。"""

    @classmethod
    def setUpClass(cls):
        import os
        import sys
        from generator.model import build_plan, load
        sys.path.insert(0, os.path.join(build.ROOT, "tools"))
        import check_icons
        cls.ci = check_icons
        cls.m = load(build.ROOT, include_local=False)
        cls.files = build.render_public(cls.m, build_plan(cls.m))

    def per_output(self):
        """读不了公开产物（以前读到覆写文件时是 KeyError）记成这项测试的断言失败，不让它在准备阶段报错。"""
        try:
            return self.ci.icons_from_outputs(self.files)
        except Exception as e:      # noqa: BLE001
            self.fail(f"图标核对读公开产物时出错：{e!r}")

    def test_reads_every_public_config_and_skips_the_override(self):
        per = self.per_output()
        configs = {r for r in self.files
                   if (r.startswith(("mihomo/", "stash/")) and r.endswith(".yaml"))
                   or (r.startswith(("loon/", "quantumultx/")) and r.endswith(".conf"))
                   or (r.startswith(("flclash/", "stash/")) and r.endswith((".js", ".stoverride")))} - {"stash/" + verify.STASH_SUB_OVERRIDE}
        self.assertIn("stash/" + verify.STASH_SUB_OVERRIDE, self.files, "公开产物里应有 Stash 换订阅用的覆写")
        self.assertEqual(set(per), configs)
        self.assertEqual([r for r, got in per.items() if not got], [], "每份配置都读到了带图标的组")

    def test_each_layout_has_the_same_number_of_icons_on_every_client(self):
        per = self.per_output()
        lay = self.ci.layouts(per)
        self.assertEqual(sorted(r for rels in lay.values() for r in rels), sorted(per), "每份配置正好属于一种版式")
        self.assertEqual(sorted(lay["家宽版"]), ["flclash/flclash-jiakuan.js", "loon/loon-jiakuan.conf", "mihomo/mihomo-jiakuan-profile.yaml",
                                                "quantumultx/quantumultx-jiakuan.conf", "stash/stash-jiakuan-2.stoverride", "stash/stash-jiakuan.stoverride",
                                                "stash/stash-jiakuan.yaml"])
        not_counted = {self.m.simple["foreign_dns_group"]}
        self.assertEqual(self.ci.count_mismatch(per, not_counted), [])
        # 少一个业务组的图标照样查得出来
        broken = {rel: dict(got) for rel, got in per.items()}
        del broken["loon/loon-jiakuan.conf"]["Claude"]
        self.assertEqual(len(self.ci.count_mismatch(broken, not_counted)), 1)


if __name__ == "__main__":
    unittest.main()
