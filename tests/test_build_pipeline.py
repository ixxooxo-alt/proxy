"""生成流程的可靠性（2026-09-30 审核 F07 / F09 / F10 / F11）：
失败时不改动现有产物；写盘前拦住结构错误；--check 校验 manifest；local.yaml 只进私密产物。"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import tempfile
import unittest
from unittest import mock

import yaml

from helpers import ROOT, build, model_and_plan, outputs, simple_spec
from generator import verify


def _tree(d):
    out = {}
    for dirpath, _, names in os.walk(d):
        for n in names:
            p = os.path.join(dirpath, n)
            with open(p, encoding="utf-8") as f:
                out[os.path.relpath(p, d)] = f.read()
    return out


class TempRoot:
    """复制一份 source/ 到临时目录，便于改坏或加 local.yaml 后调用 build.main(root=...)。"""

    def __init__(self):
        self.dir = tempfile.mkdtemp()
        shutil.copytree(os.path.join(ROOT, "source"), os.path.join(self.dir, "source"))
        self.out = os.path.join(self.dir, "out")

    def edit_yaml(self, rel, fn):
        p = os.path.join(self.dir, "source", rel)
        with open(p, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        fn(data)
        with open(p, "w", encoding="utf-8") as f:
            yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)

    def write(self, rel, text):
        with open(os.path.join(self.dir, "source", rel), "w", encoding="utf-8") as f:
            f.write(text)

    def build(self, *args):
        return build.main(["--out", self.out, *args], root=self.dir)

    def close(self):
        shutil.rmtree(self.dir)


class Transaction(unittest.TestCase):
    """F07：全部成功才替换。"""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        for n in ("a.txt", "b.txt"):
            with open(os.path.join(self.d, n), "w", encoding="utf-8") as f:
                f.write("OLD")

    def tearDown(self):
        shutil.rmtree(self.d)

    def writes(self):
        return {os.path.join(self.d, n): "NEW" for n in ("a.txt", "b.txt", "sub/c.txt")}

    def assert_untouched(self):
        self.assertEqual(_tree(self.d), {"a.txt": "OLD", "b.txt": "OLD"})

    def test_failure_while_replacing_rolls_back(self):
        real = os.replace
        calls = {"n": 0}

        def flaky(src, dst):
            if ".new-" in src:
                calls["n"] += 1
                if calls["n"] == 2:
                    raise OSError("模拟：第二个文件替换失败")
            return real(src, dst)
        with mock.patch("os.replace", side_effect=flaky):
            with self.assertRaises(OSError):
                build.write_all(self.writes())
        self.assert_untouched()

    def test_failure_while_staging_leaves_everything(self):
        real_open = open
        calls = {"n": 0}

        def flaky_open(path, *a, **k):
            if ".new-" in str(path):
                calls["n"] += 1
                if calls["n"] == 3:
                    raise OSError("模拟：磁盘写满")
            return real_open(path, *a, **k)
        with mock.patch("builtins.open", side_effect=flaky_open):
            with self.assertRaises(OSError):
                build.write_all(self.writes())
        self.assert_untouched()

    def test_failure_in_the_middle_of_a_write_leaves_no_temp_file(self):
        """全项目复核 F09：临时文件已经建好、写到一半出错（例如磁盘写满）。以前它要等写完才登记，出错时没人删，留在目录里。"""
        real_open = open
        calls = {"n": 0}

        class HalfWritten:
            def __init__(self, f):
                self.f = f

            def __enter__(self):
                return self

            def __exit__(self, *exc):
                self.f.close()
                return False

            def write(self, text):
                self.f.write(text[:1])
                self.f.flush()
                raise OSError("模拟：写到一半磁盘写满")

        def flaky_open(path, *a, **k):
            f = real_open(path, *a, **k)
            if ".new-" in str(path):
                calls["n"] += 1
                if calls["n"] == 2:
                    return HalfWritten(f)
            return f
        with mock.patch("builtins.open", side_effect=flaky_open):
            with self.assertRaises(OSError):
                build.write_all(self.writes())
        self.assertEqual(calls["n"], 2, "第二个文件写到一半出错")
        self.assert_untouched()

    def test_success_replaces_all(self):
        build.write_all(self.writes())
        self.assertEqual(_tree(self.d), {"a.txt": "NEW", "b.txt": "NEW", os.path.join("sub", "c.txt"): "NEW"})


class PipelineFailures(unittest.TestCase):
    def setUp(self):
        self.t = TempRoot()
        self.assertEqual(self.t.build(), 0)
        self.before = _tree(self.t.out)

    def tearDown(self):
        self.t.close()

    def assert_unchanged(self):
        self.assertEqual(_tree(self.t.out), self.before)

    def test_private_step_failure_keeps_public_untouched(self):
        """节点文件读不到：以前公开产物已经被换成新版，私密产物还是旧的（F07）。"""
        self.t.edit_yaml("project.yaml", lambda d: d["project"].update(source_version="9999.01.01-1"))
        rc = self.t.build("--singbox-nodes", os.path.join(self.t.dir, "不存在.yaml"))
        self.assertEqual(rc, 3)
        self.assert_unchanged()

    def test_structural_errors_rejected_before_writing(self):
        """F09 复现的三种输入，以及拼错的字段、重复的键，都要在写盘前失败。"""
        cases = [
            ("adblock.yaml", lambda d: d["exceptions"].append(
                {"suffix": "example-unknown.org", "target": "不存在的组", "ev": "maintainer", "why": "x"})),
            ("groups.yaml", lambda d: [g["options"].append("国外默认") for g in d["groups"] if g["name"] == "国外默认"]),
            ("adblock.yaml", lambda d: d["local_ads"].append({"suffix": "https://ads.example.com/x", "ev": "maintainer"})),
            ("adblock.yaml", lambda d: d["local_ads"].append({"sufix": "ads.example.com", "ev": "maintainer"})),
            # Stash 完整版选择组上的 interval（2026-10-31）：漏写、写成 0（Stash 只认负数为“不测”）
            ("project.yaml", lambda d: d["health_check"].pop("stash_select_interval_s")),
            ("project.yaml", lambda d: d["health_check"].update(stash_select_interval_s=0)),
            # 正数也不收：完整版的选择组只能不测（和写盘前检查一致，GPT 审核 r21 送审稿的建议）
            ("project.yaml", lambda d: d["health_check"].update(stash_select_interval_s=600)),
        ]
        for rel, fn in cases:
            p = os.path.join(self.t.dir, "source", rel)
            with open(p, encoding="utf-8") as f:
                orig = f.read()
            self.t.edit_yaml(rel, fn)
            self.assertEqual(self.t.build(), 2, rel)
            self.assert_unchanged()
            self.t.write(rel, orig)
        # 重复键：PyYAML 默认让后一个悄悄覆盖前一个
        p = os.path.join(self.t.dir, "source", "groups.yaml")
        with open(p, encoding="utf-8") as f:
            orig = f.read()
        self.t.write("groups.yaml", orig.replace("groups:\n", "groups:\n", 1) + "\ngroups: []\n")
        self.assertEqual(self.t.build(), 2)
        self.assert_unchanged()


class ManifestCheck(unittest.TestCase):
    """F10：--check 也核对 manifest；摘要包含 build.py、不含 local.yaml。"""

    def test_check_detects_manifest_tampering(self):
        t = TempRoot()
        try:
            self.assertEqual(t.build(), 0)
            self.assertEqual(t.build("--check"), 0)
            mp = os.path.join(t.out, "manifest.json")
            with open(mp, encoding="utf-8") as f:
                data = json.load(f)
            data["source_version"] = "0000"
            data["outputs"] = {}
            with open(mp, "w", encoding="utf-8") as f:
                json.dump(data, f)
            self.assertEqual(t.build("--check"), 1)
            os.remove(os.path.join(t.out, "loon", "loon.conf"))
            self.assertEqual(t.build("--check"), 1)
        finally:
            t.close()

    def test_digest_covers_build_py_but_not_local_yaml(self):
        rels = [r for r, _ in build._source_files()]
        self.assertIn("build.py", rels)
        self.assertNotIn("source/local.yaml", rels)


class StalePrivateFiles(unittest.TestCase):
    """全项目复核 F08：同一个输出目录先带节点生成、再只带订阅生成，上一次的 sing-box 配置和两份报告还在 private/ 里，
    却不在新的清单里。不删（可能是你自己放的），在私密清单的 not_refreshed 和终端上标出来，写明来源。"""
    NODES = os.path.join(ROOT, "tests", "node_samples.yaml")
    SUB = "https://sub.example.invalid/fake"
    STALE = {"sing-box-1.14.json", "sing-box-1.12.json", "sing-box-simple-1.14.json", "sing-box-simple-1.12.json",
             "sing-box-节点转换报告.txt", "节点分组报告.txt"}

    def setUp(self):
        self.out = tempfile.mkdtemp()
        self.pdir = os.path.join(self.out, "private")

    def tearDown(self):
        shutil.rmtree(self.out)

    def run_build(self, *args):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            self.assertEqual(build.main(["--out", self.out, *args]), 0)
        return buf.getvalue()

    def manifest(self):
        with open(os.path.join(self.pdir, "manifest.json"), encoding="utf-8") as f:
            return json.load(f)

    def files(self):
        out = {}
        for n in os.listdir(self.pdir):
            with open(os.path.join(self.pdir, n), "rb") as f:
                out[n] = f.read()
        return out

    def test_files_not_refreshed_are_listed_and_kept(self):
        out = self.run_build("--sub-url", self.SUB, "--singbox-nodes", self.NODES)
        self.assertNotIn("不是这一次生成的", out)
        first = self.manifest()
        self.assertEqual(first["not_refreshed"], {})
        self.assertTrue(self.STALE <= set(first["outputs"]))
        before = self.files()
        # 第二次只给订阅：sing-box 的四份和两份报告不会重新生成
        out = self.run_build("--sub-url", self.SUB)
        man = self.manifest()
        self.assertEqual(set(man["not_refreshed"]), self.STALE)
        self.assertFalse(set(man["outputs"]) & self.STALE, "新清单的 outputs 只列这一次生成的")
        after = self.files()
        for n in self.STALE:
            self.assertEqual(after[n], before[n], f"{n} 不删、不改")
            item = man["not_refreshed"][n]
            self.assertEqual(item["sha256"], hashlib.sha256(before[n]).hexdigest())
            self.assertIn(f"以前生成的（当时的统一源 {first['source_version']}、生成器 {first['generator_version']}）",
                          item["origin"])
            self.assertRegex(item["modified"], r"^\d{4}-\d\d-\d\d \d\d:\d\d$")
        self.assertIn(f"还有 {len(self.STALE)} 个文件不是这一次生成的", out)
        for n in self.STALE:
            self.assertIn(n, out)
        second = man
        # 第三次还是只给订阅：来源沿用上一次清单里记的；另放一个自己的文件、改一个旧文件
        with open(os.path.join(self.pdir, "我的笔记.txt"), "w", encoding="utf-8") as f:
            f.write("x\n")
        with open(os.path.join(self.pdir, "节点分组报告.txt"), "a", encoding="utf-8") as f:
            f.write("改过\n")
        self.run_build("--sub-url", self.SUB)
        man = self.manifest()
        self.assertEqual(set(man["not_refreshed"]), self.STALE | {"我的笔记.txt"})
        self.assertEqual(man["not_refreshed"]["sing-box-1.14.json"], second["not_refreshed"]["sing-box-1.14.json"])
        self.assertIn("自己放的", man["not_refreshed"]["我的笔记.txt"]["origin"])
        self.assertEqual(man["not_refreshed"]["节点分组报告.txt"]["origin"], "上一次的私密清单里有它，之后又被改过",
                         "改过的文件不能说成是生成的")
        self.assertTrue(os.path.exists(os.path.join(self.pdir, "我的笔记.txt")))
        # 再带上节点：都刷新了，只剩自己放的那个
        self.run_build("--sub-url", self.SUB, "--singbox-nodes", self.NODES)
        self.assertEqual(set(self.manifest()["not_refreshed"]), {"我的笔记.txt"})

    def test_no_private_inputs_this_time(self):
        """这一次什么私密输入都没给：不写私密清单（旧的照旧留着），终端照样提示整个目录都不是这一次的。"""
        self.run_build("--singbox-nodes", self.NODES)
        before = self.files()
        out = self.run_build()
        self.assertEqual(self.files(), before)
        self.assertIn(f"还有 {len(before)} 个文件不是这一次生成的", out)
        self.assertNotIn("not_refreshed 一项", out, "这一次没有写私密清单，不能叫人去看它")


class PrivateOutputsOfThisRound(unittest.TestCase):
    """GPT 审核 r22 第二份送审稿（2026-12-06）A08、A02：私密目录和文件只给自己；生成失败时说清楚私密目录里的是旧文件。"""
    NODES = os.path.join(ROOT, "tests", "node_samples.yaml")

    def setUp(self):
        self.out = tempfile.mkdtemp()
        self.pdir = os.path.join(self.out, "private")

    def tearDown(self):
        shutil.rmtree(self.out)

    @unittest.skipIf(os.name == "nt", "Windows 的权限靠 ACL，不看这几位")
    def test_private_dir_and_files_are_owner_only(self):
        old = os.umask(0o022)                      # 常见的 umask：以前私密目录 0755、文件 0644
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(build.main(["--out", self.out, "--singbox-nodes", self.NODES]), 0)
        finally:
            os.umask(old)
        self.assertEqual(os.stat(self.pdir).st_mode & 0o777, 0o700)
        names = os.listdir(self.pdir)
        self.assertIn("sing-box-1.14.json", names)
        for n in names:
            self.assertEqual(os.stat(os.path.join(self.pdir, n)).st_mode & 0o777, 0o600, n)
        pub = os.path.join(self.out, "mihomo", "mihomo-profile.yaml")
        self.assertEqual(os.stat(pub).st_mode & 0o777, 0o644, "公开产物照常")

    def test_failure_says_old_private_files_are_stale(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(build.main(["--out", self.out, "--singbox-nodes", self.NODES]), 0)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            self.assertEqual(build.main(["--out", self.out, "--singbox-nodes", os.path.join(self.out, "不存在.yaml")]), 3)
        self.assertIn("还是以前生成的，这一次没有更新", err.getvalue())


class DnsLayersForFixedDirect(unittest.TestCase):
    """第三份全项目复核 F01、F03、F04：要真实地址的名单在 mihomo 上全交给国内 DNS；local.yaml 里写在走代理的产品下面的直连规则，
    mihomo、sing-box 的 DNS 都交给国内；sing-box 开 reverse_mapping；和要真实地址的名单冲突的规则在读规则源时就报错。"""

    def test_every_real_ip_name_goes_to_domestic_dns_on_mihomo(self):
        import yaml as _yaml
        from helpers import model_and_plan
        m = model_and_plan()[0]
        lan = set(m.project["lan"]["domain_suffix"])
        want = [("+." + x["suffix"]) if "suffix" in x else x["domain"] for x in m.project["dns"]["real_ip"]
                if not ("suffix" in x and x["suffix"] in lan)]
        self.assertTrue({"+.msftconnecttest.com", "+.msftncsi.com", "captive.apple.com"} <= set(want))
        for name in ("mihomo/mihomo-core.yaml", "mihomo/mihomo-profile.yaml", "mihomo/mihomo-simple-core.yaml",
                     "mihomo/mihomo-simple-profile.yaml"):
            dns = _yaml.safe_load(outputs()[name])["dns"]
            domestic = dns["nameserver-policy"]["geosite:cn"]
            for w in want:
                self.assertEqual(dns["nameserver-policy"].get(w), domestic, f"{name}：{w} 要交给国内 DNS（以前落到境外 DNS）")

    def test_singbox_maps_real_addresses_back_to_names(self):
        for v in ("sing-box/sing-box-1.14.json", "sing-box/sing-box-1.12.json", "sing-box/sing-box-simple-1.14.json",
                  "sing-box/sing-box-simple-1.12.json"):
            self.assertIs(json.loads(outputs()[v])["dns"].get("reverse_mapping"), True, v)

    def test_local_direct_rule_under_a_proxied_product_uses_domestic_dns(self):
        t = TempRoot()
        try:
            t.write("local.yaml", "extra_services:\n  - id: my_mirror\n    group: DIRECT\n    title: 自己的镜像\n"
                                  "    rules:\n      - {suffix: cn-mirror.github.com, ev: my-note}\n"
                                  "      - {suffix: corp.example.com, ev: my-note}\n"
                                  "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(t.build("--singbox-nodes", os.path.join(ROOT, "tests", "node_samples.yaml")), 0)
            with open(os.path.join(t.out, "private", "mihomo-profile.yaml"), encoding="utf-8") as f:
                pol = yaml.safe_load(f)["dns"]["nameserver-policy"]
            self.assertEqual(pol.get("+.cn-mirror.github.com"), pol["geosite:cn"], "github.com 走代理，下面的直连规则要交给国内 DNS")
            self.assertNotIn("+.corp.example.com", pol, "没被走代理的规则盖住的，照旧不写（和国内直连的规则一样）")
            with open(os.path.join(t.out, "private", "sing-box-1.14.json"), encoding="utf-8") as f:
                rules = json.load(f)["dns"]["rules"]
            hit = [i for i, r in enumerate(rules) if "cn-mirror.github.com" in (r.get("domain_suffix") or [])]
            proxied = [i for i, r in enumerate(rules) if r.get("rule_set") == "product-proxied"]
            self.assertTrue(hit and rules[hit[0]]["server"] == "dns-cn" and hit[0] < proxied[0], rules[:8])
        finally:
            t.close()

    def test_local_direct_rule_for_one_client_stays_on_that_client(self):
        """GPT 审核 r22 送审稿 R22-F05：只写给 Loon 的本地直连规则，别的客户端的路由和 DNS 里都不能有（以前五个客户端都写了，
        mihomo、sing-box 的 DNS 也交给了国内）。"""
        t = TempRoot()
        try:
            t.write("local.yaml", "extra_services:\n  - id: loon_only\n    group: DIRECT\n    title: 只给 Loon\n    clients: [loon]\n"
                                  "    rules:\n      - {suffix: cn-mirror.github.com, ev: my-note}\n"
                                  "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n")
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(t.build("--singbox-nodes", os.path.join(ROOT, "tests", "node_samples.yaml")), 0)

            def read(n):
                with open(os.path.join(t.out, "private", n), encoding="utf-8") as f:
                    return f.read()
            self.assertIn("DOMAIN-SUFFIX,cn-mirror.github.com,DIRECT", read("loon.conf"))
            for n in ("quantumultx.conf", "mihomo-profile.yaml", "stash.yaml", "sing-box-1.14.json"):
                self.assertNotIn("cn-mirror.github.com", read(n), n)
        finally:
            t.close()

    def test_fixed_direct_rule_hiding_a_more_specific_rule_is_rejected(self):
        """R22-F06：固定直连整个盖住一条更具体、去向不同的规则时，路由上直连先命中、DNS 却按更具体的那条走；读规则源时就报错。
        两条写给不同客户端时不算矛盾。"""
        ev = "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n"
        corp = ("  - id: my_corp\n    group: DIRECT\n    title: 公司\n{c1}    rules:\n      - {{suffix: corp.example.com, ev: my-note}}\n"
                "  - id: my_www\n    group: 国外默认\n    title: 公司官网\n{c2}    rules:\n      - {{domain: www.corp.example.com, ev: my-note}}\n")
        for local, needle in (
                ("extra_services:\n" + corp.format(c1="", c2=""), "整个落在 [my_corp] 固定直连的 suffix,corp.example.com 里"),
                ("extra_services:\n  - id: my_ntp\n    group: 国外默认\n    title: 测试\n"
                 "    rules:\n      - {domain: cn.pool.ntp.org, ev: my-note}\n", "整个落在 要真实地址的名单")):
            t = TempRoot()
            try:
                t.write("local.yaml", local + ev)
                err = io.StringIO()
                with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                    self.assertEqual(t.build(), 2)
                self.assertIn(needle, err.getvalue())
            finally:
                t.close()
        t = TempRoot()
        try:
            t.write("local.yaml", "extra_services:\n" + corp.format(c1="    clients: [loon]\n", c2="    clients: [mihomo]\n") + ev)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(t.build(), 0)
        finally:
            t.close()

    def test_rules_clashing_with_the_real_ip_list_are_rejected(self):
        t = TempRoot()
        try:
            t.write("local.yaml", "extra_services:\n  - id: my_time\n    group: 国外默认\n    title: 测试\n"
                                  "    rules:\n      - {domain: time.windows.com, ev: my-note}\n"
                                  "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n")
            err = io.StringIO()
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.assertEqual(t.build(), 2)
            self.assertIn("在要真实地址的名单", err.getvalue())
        finally:
            t.close()


class FixedDirectPerClient(unittest.TestCase):
    """GPT 审核 r22 第二份送审稿 A04（2026-12-06）：固定直连按客户端算，校验和路由用同一份清单（model.fixed_direct_entries）。"""
    EV = "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n"

    def build(self, local):
        t = TempRoot()
        self.addCleanup(t.close)
        t.write("local.yaml", local + self.EV)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = t.build("--singbox-nodes", os.path.join(ROOT, "tests", "node_samples.yaml"))
        return t, rc, err.getvalue()

    def test_direct_service_for_one_client_does_not_drop_the_real_ip_rule_elsewhere(self):
        """只写给 mihomo 的直连服务带着名单里的 time.windows.com：以前五个客户端合起来去重，别的四个客户端的固定直连里也没了它，
        落到 Microsoft 组（本机先用国内 DNS 解析，连接走代理）。"""
        t, rc, err = self.build("extra_services:\n  - id: my_time\n    group: DIRECT\n    title: 对时\n    clients: [mihomo]\n"
                                "    rules:\n      - {domain: time.windows.com, ev: my-note}\n")
        self.assertEqual(rc, 0, err)

        def read(n):
            with open(os.path.join(t.out, "private", n), encoding="utf-8") as f:
                return f.read()
        for n, line in (("loon.conf", "DOMAIN,time.windows.com,DIRECT"), ("quantumultx.conf", "host, time.windows.com, direct"),
                        ("stash.yaml", "- DOMAIN,time.windows.com,DIRECT"), ("mihomo-profile.yaml", "- DOMAIN,time.windows.com,DIRECT")):
            self.assertEqual(read(n).count(line), 1, n)
        sb = json.loads(read("sing-box-1.14.json"))
        hits = [r for r in sb["route"]["rules"] if "time.windows.com" in (r.get("domain") or [])]
        self.assertEqual([r.get("outbound") for r in hits], ["DIRECT"], hits)
        from generator.model import build_plan, load
        m = load(t.dir)
        plan = build_plan(m)
        for fam in ("mihomo", "singbox", "loon", "quantumultx", "stash"):
            self.assertEqual(plan.intended_target("time.windows.com", fam), "DIRECT", fam)

    def test_lan_suffix_and_ip_ranges_count_as_fixed_direct(self):
        """以前校验漏了局域网后缀、局域网 IP 段和 DIRECT 服务自己的 IP 段：“foo.localhost 交给国外默认”
        “DIRECT 的 10.0.0.0/8 盖住另一个服务的 10.1.0.0/16”都放行，路由上永远先直连。"""
        cases = [
            ("extra_services:\n  - id: my_local\n    group: 国外默认\n    title: 测试\n"
             "    rules:\n      - {suffix: foo.localhost, ev: my-note}\n", "局域网后缀"),
            ("extra_services:\n  - id: my_lan_ip\n    group: 国外默认\n    title: 测试\n"
             "    rules:\n      - {ip4: 192.168.10.0/24, ev: my-note}\n", "局域网 IPv4"),
            ("extra_services:\n  - id: my_lan6\n    group: 国外默认\n    title: 测试\n"
             "    rules:\n      - {ip6: 'fe80::/64', ev: my-note}\n", "局域网 IPv6"),
            ("extra_services:\n  - id: my_corp_net\n    group: DIRECT\n    title: 公司网段\n"
             "    rules:\n      - {ip4: 198.51.100.0/24, ev: my-note}\n"
             "  - id: my_proxy_net\n    group: 国外默认\n    title: 测试\n"
             "    rules:\n      - {ip4: 198.51.100.128/25, ev: my-note}\n", "[my_corp_net] 固定直连的 ip4,198.51.100.0/24"),
        ]
        for local, needle in cases:
            t, rc, err = self.build(local)
            self.assertEqual(rc, 2, (needle, err))
            self.assertIn(needle, err)
        # 宽的走代理、里面划出窄的直连：合法；两条写给不同客户端：不算矛盾
        for local in ("extra_services:\n  - id: my_corp_net\n    group: DIRECT\n    title: 公司网段\n"
                      "    rules:\n      - {ip4: 198.51.100.128/25, ev: my-note}\n"
                      "  - id: my_proxy_net\n    group: 国外默认\n    title: 测试\n"
                      "    rules:\n      - {ip4: 198.51.100.0/24, ev: my-note}\n",
                      "extra_services:\n  - id: my_corp_net\n    group: DIRECT\n    title: 公司网段\n    clients: [loon]\n"
                      "    rules:\n      - {ip4: 198.51.100.0/24, ev: my-note}\n"
                      "  - id: my_proxy_net\n    group: 国外默认\n    title: 测试\n    clients: [mihomo]\n"
                      "    rules:\n      - {ip4: 198.51.100.128/25, ev: my-note}\n"):
            t, rc, err = self.build(local)
            self.assertEqual(rc, 0, err)


class LocalOnlyInPrivate(unittest.TestCase):
    """F11：local.yaml 里的公司域名、固定节点名只出现在 dist/private/。"""

    def test_local_overlay_goes_to_private_only(self):
        t = TempRoot()
        try:
            t.write("local.yaml", yaml.safe_dump({
                "special_entries": {"paypal_fixed": {"pinned_node_name": "美国 我的固定节点 07"}},
                "extra_services": [{"id": "my_company", "group": "DIRECT", "title": "公司内网",
                                    "rules": [{"suffix": "corp-secret.example.com", "ev": "my-note"}]}],
                "evidence": {"my-note": {"kind": "maintainer", "note": "测试"}},
            }, allow_unicode=True))
            self.assertEqual(t.build(), 0)
            tree = _tree(t.out)
            public = {k: v for k, v in tree.items() if not k.startswith("private" + os.sep)}
            private = {k: v for k, v in tree.items() if k.startswith("private" + os.sep)}
            for k, v in public.items():
                self.assertNotIn("corp-secret.example.com", v, k)
                self.assertNotIn("我的固定节点", v, k)
            joined = "\n".join(private.values())
            self.assertIn("corp-secret.example.com", joined)
            self.assertIn("我的固定节点", joined)
            pm = json.loads(private[os.path.join("private", "manifest.json")])
            self.assertTrue(pm["local_yaml_sha256"])
            self.assertEqual(t.build("--check"), 0, "公开产物不受 local.yaml 影响，--check 仍然一致")
        finally:
            t.close()


class Verifier(unittest.TestCase):
    """verify 模块本身能发现引用错误、自引用和重名。"""

    def test_qx_policy_line_without_equals_is_reported(self):
        """家宽版审核第 6 轮 F06（2026-12-18，和家宽版检查同一类）：[policy] 里没有等号的行以前直接抛异常，现在按行报，后面的行照查。"""
        try:
            probs = verify.check_qx("[policy]\n坏掉的一行\nstatic=A, B\n\n[filter_local]\nfinal, A\n")
        except Exception as e:
            self.fail(f"检查本身出错 {e!r}，没有按行报")
        self.assertIn("[policy] 第 1 行不是“类型=组名, …”：坏掉的一行", probs)
        self.assertIn("策略 A 引用了不存在的 B", probs)

    def test_detects_broken_references(self):
        bad_mihomo = yaml.safe_dump({
            "proxy-groups": [{"name": "A", "type": "select", "proxies": ["A", "不存在"]},
                             {"name": "B", "type": "select", "proxies": ["C"]},
                             {"name": "C", "type": "select", "proxies": ["B"]}],
            "rules": ["DOMAIN,x.example.com,不存在的组", "MATCH,A"]}, allow_unicode=True)
        probs = verify.check_mihomo(bad_mihomo)
        text = "\n".join(probs)
        for needle in ("不存在", "引用了自己", "循环", "不存在的组"):
            self.assertIn(needle, text)
        bad_sb = json.dumps({"outbounds": [{"type": "direct", "tag": "X"}, {"type": "direct", "tag": "X"},
                                           {"type": "selector", "tag": "S", "outbounds": ["Y"]}],
                             "route": {"rules": [{"outbound": "Z"}], "final": "S"}})
        text = "\n".join(verify.check_singbox(bad_sb))
        for needle in ("重名", "Y", "Z"):
            self.assertIn(needle, text)

    def test_detects_broken_rule_set_and_dns_references(self):
        """规则集、DNS 服务器的引用也在写盘前检查（DNS 上的产品规则引用内联规则集 product-proxied）。"""
        bad = json.dumps({
            "outbounds": [{"type": "direct", "tag": "D"}],
            "dns": {"servers": [{"type": "local", "tag": "dns-a"}],
                    "rules": [{"rule_set": "没有这个集合", "server": "dns-a"}, {"domain": ["x.example"], "server": "没有这个服务器"}],
                    "final": "也没有这个"},
            "route": {"rules": [{"rule_set": ["geosite-x", "另一个没有的"], "outbound": "D"}],
                      "rule_set": [{"type": "inline", "tag": "geosite-x", "rules": []},
                                   {"type": "inline", "tag": "geosite-x", "rules": []}], "final": "D"}})
        text = "\n".join(verify.check_singbox(bad))
        for needle in ("规则集标签重名", "DNS 规则引用了不存在的规则集 没有这个集合", "路由规则引用了不存在的规则集 另一个没有的",
                       "DNS 规则指向不存在的服务器 没有这个服务器", "dns.final 指向不存在的服务器 也没有这个"):
            self.assertIn(needle, text)
        self.assertNotIn("不存在的规则集 geosite-x", text)
        self.assertEqual(verify.check_outputs(outputs(), spec=simple_spec()), [], "当前产物本身不应有任何结构问题")

    def test_detects_broken_dial_resolver_references(self):
        """拨号解析用到的 DNS 服务器（审核 r9 的 F02 之后新用到的字段）：路由规则的 resolve 动作、出站的 domain_resolver、
        route.default_domain_resolver 指向不存在的服务器时，写盘前就拒绝。"""
        bad = json.dumps({
            "outbounds": [{"type": "direct", "tag": "D"},
                          {"type": "socks", "tag": "节点甲", "server": "gateway.lan", "server_port": 1080, "domain_resolver": "没有的甲"},
                          {"type": "socks", "tag": "节点乙", "server": "b.lan", "server_port": 1080, "domain_resolver": {"server": "没有的乙"}},
                          {"type": "socks", "tag": "节点丙", "server": "c.lan", "server_port": 1080, "domain_resolver": "dns-a"}],
            "dns": {"servers": [{"type": "local", "tag": "dns-a"}], "rules": [], "final": "dns-a"},
            "route": {"rules": [{"domain_suffix": ["lan"], "action": "resolve", "server": "没有的丁"},
                                {"action": "resolve", "server": "dns-a"}, {"action": "resolve"}],
                      "rule_set": [], "final": "D", "default_domain_resolver": "没有的戊"}})
        text = "\n".join(verify.check_singbox(bad))
        for needle in ("出站 节点甲 的 domain_resolver 指向不存在的 DNS 服务器 没有的甲",
                       "出站 节点乙 的 domain_resolver 指向不存在的 DNS 服务器 没有的乙",
                       "路由规则的 resolve 动作指向不存在的 DNS 服务器 没有的丁",
                       "route.default_domain_resolver 指向不存在的 DNS 服务器 没有的戊"):
            self.assertIn(needle, text)
        self.assertNotIn("节点丙", text)
        self.assertEqual(text.count("resolve 动作"), 1, "指向存在的服务器、或者没写服务器的 resolve 不算问题")

    def test_detects_node_outbounds_that_lose_tls_or_cannot_start(self):
        """全项目复核（2026-11-18）F01–F03 的最后一道：转换器再出错，写盘前也要拦住——只能走 TLS 的协议没开 TLS（F01）、
        tls.insecure 写了却不是 true（F02：只在订阅要求跳过证书校验时写）、packet_encoding 不是 sing-box 认的值（F03）。"""
        def probs(*obs):
            conf = {"outbounds": [{"type": "direct", "tag": "D"}, *obs], "route": {"rules": [], "final": "D"}}
            return "\n".join(verify.check_singbox(json.dumps(conf)))

        base = {"tag": "n", "server": "x.example.net", "server_port": 443}
        UUID = "b831381d-6324-4d53-ad4f-8cda48b30811"     # 写盘前检查 2026-12-07 起也查 uuid 的写法（sing-box 读不出来就启动不了）
        for t, extra in (("trojan", {"password": "p"}), ("hysteria2", {"password": "p"}),
                         ("tuic", {"uuid": UUID, "password": "p"}), ("anytls", {"password": "p"})):
            self.assertIn("节点 n（" + t + "）没有开 TLS", probs({"type": t, **base, **extra}))
            self.assertIn("没有开 TLS", probs({"type": t, **base, **extra, "tls": {"enabled": False}}))
            self.assertEqual(probs({"type": t, **base, **extra, "tls": {"enabled": True}}), "")
        for t in ("vmess", "vless", "http"):
            self.assertEqual(probs({"type": t, **base, "uuid": UUID} if t != "http" else {"type": t, **base}), "", f"{t} 可以不加密")
        for t in ("vmess", "vless"):
            # 第 33 轮 F10：值只在固定词表里时才显示（packet 在，foo 不在、只说是几个字符的文字）
            self.assertIn('节点 n 的 packet_encoding 是 "packet"', probs({"type": t, **base, "uuid": UUID, "packet_encoding": "packet"}))
            got = probs({"type": t, **base, "uuid": UUID, "packet_encoding": "foo"})
            self.assertIn("节点 n 的 packet_encoding 是 3 个字符的文字", got)
            self.assertNotIn("foo", got)
            for v in ("packetaddr", "xudp", ""):
                self.assertEqual(probs({"type": t, **base, "uuid": UUID, "packet_encoding": v}), "", (t, v))
        for v in (False, "true", 1):
            self.assertIn("节点 n 的 tls.insecure 是", probs({"type": "http", **base, "tls": {"enabled": True, "insecure": v}}))
        self.assertEqual(probs({"type": "http", **base, "tls": {"enabled": True, "insecure": True}}), "")

    def test_detects_values_singbox_does_not_accept(self):
        """F03 的同一类和第二份复核 C2：转换器再漏了，写盘前也拦住 sing-box 不认的取值、Reality 不带 uTLS、
        不该有的 multiplex、单个数字的端口段、写错的 Reality 公钥 / short_id。"""
        def probs(*obs):
            conf = {"outbounds": [{"type": "direct", "tag": "D"}, *obs], "route": {"rules": [], "final": "D"}}
            return "\n".join(verify.check_singbox(json.dumps(conf)))

        base = {"tag": "n", "server": "x.example.net", "server_port": 443}
        UUID = "b831381d-6324-4d53-ad4f-8cda48b30811"     # 写盘前检查 2026-12-07 起也查 uuid 的写法（sing-box 读不出来就启动不了）
        tls = {"enabled": True}
        pk = "AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA"
        for ob, needle in (({"type": "shadowsocks", "method": "aes-128-ccm", "password": "p"}, "节点 n 的 method 是"),
                           ({"type": "vmess", "uuid": UUID, "security": "aes-128-ctr"}, "节点 n 的 security 是"),
                           ({"type": "vless", "uuid": UUID, "flow": "xtls-rprx-direct"}, "节点 n 的 flow 是"),
                           ({"type": "tuic", "uuid": UUID, "password": "p", "congestion_control": "newreno", "tls": tls},
                            "节点 n 的 congestion_control 是"),
                           ({"type": "trojan", "password": "p", "tls": {**tls, "utls": {"enabled": True, "fingerprint": "none"}}},
                            "节点 n 的 tls.utls.fingerprint 是"),
                           ({"type": "vmess", "uuid": UUID, "multiplex": {"enabled": True, "protocol": "mplex"}},
                            "节点 n 的 multiplex.protocol 是"),
                           ({"type": "vless", "uuid": UUID, "tls": {**tls, "reality": {"enabled": True, "public_key": pk, "short_id": ""}}},
                            "用了 Reality 却没有 uTLS"),
                           ({"type": "socks", "multiplex": {"enabled": True, "protocol": "h2mux"}}, "写了 multiplex"),
                           ({"type": "hysteria2", "password": "p", "tls": tls, "server_ports": ["443", "20000:30000"]},
                            "server_ports 每一项都要写成 a:b"),
                           ({"type": "vless", "uuid": UUID, "tls": {**tls, "utls": {"enabled": True, "fingerprint": "chrome"},
                                                                    "reality": {"enabled": True, "public_key": pk, "short_id": "None"}}},
                            "Reality 公钥或 short_id 写法不对")):
            self.assertIn(needle, probs({**base, **ob}), ob)
        for ob in ({"type": "shadowsocks", "method": "none", "password": "p"},
                   {"type": "vmess", "uuid": UUID, "security": "zero", "multiplex": {"enabled": False, "protocol": "mplex"}},
                   {"type": "vless", "uuid": UUID, "flow": "", "tls": {**tls, "utls": {"enabled": True, "fingerprint": "chrome"},
                                                                       "reality": {"enabled": True, "public_key": pk, "short_id": "ab"}}},
                   {"type": "hysteria2", "password": "p", "tls": tls, "server_ports": ["443:443", "20000:30000"]},
                   {"type": "tuic", "uuid": UUID, "password": "p", "tls": tls}):
            self.assertEqual(probs({**base, **ob}), "", ob)

    def test_detects_loon_values_and_deprecated_parameters(self):
        """第二份复核 C1、C7：Loon 的 ip-mode 以前写成官方取值里没有的 ipv4-only，dns-reject-mode 写成 LoopbackIP，
        还写着已弃用的 switch-node-after-failure-times（官方“通用配置”页，2026-11-18 读取）。"""
        def probs(general):
            # 规则写成合格的最小样子（2026-12-13 起写盘前检查也查“正好有一条 GEOIP,CN 交给 DIRECT”，第 36 轮 D8-03；2026-12-22 起也查
            # 局域网后面拦 53 端口、按程序分流的几条），只看 [General] 的问题
            rules = [f"IP-CIDR,{x},DIRECT,no-resolve" for x in verify.LAN_BEFORE_PORT] + verify.LOON_FRONT_RULES
            return "\n".join(p for p in verify.check_loon(
                "\n".join(["[General]", *general, "[Proxy Group]", "Claude = select,DIRECT", "[Rule]", *rules, "GEOIP,CN,DIRECT", "FINAL,DIRECT", ""])))
        self.assertIn("ip-mode = ipv4-only 不是 Loon 认的取值", probs(["ip-mode = ipv4-only"]))
        self.assertIn("dns-reject-mode = LoopbackIP 不是 Loon 认的取值", probs(["dns-reject-mode = LoopbackIP"]))
        for key in ("switch-node-after-failure-times = 3", "ipv6 = false", "force-http-engine-hosts = a.example.com",
                    "skip-first-packet = true"):
            self.assertIn("已弃用的参数", probs([key]), key)
        self.assertEqual(probs(["ip-mode = v4-only", "ipv6-vif = auto", "dns-reject-mode = LOOPBACKIP", "udp-fallback-mode = REJECT"]), "")
        for name in ("loon/loon.conf", "loon/loon-strict.conf", "loon/loon-simple.conf", "loon/loon-simple-strict.conf"):
            general = [x for x in verify._sections(outputs()[name])["General"] if "=" in x]
            self.assertIn("ip-mode = v4-only", general, name)
            self.assertIn("dns-reject-mode = LOOPBACKIP", general, name)
            self.assertFalse([x for x in general if x.split("=")[0].strip() in verify.LOON_DEPRECATED], name)

    def test_detects_mihomo_dns_settings_the_core_would_refuse(self):
        """审核 r10 的 R10-F01 之后用到 proxy-server-nameserver-policy。mihomo 对它和 respect-rules 都有同一个要求：
        proxy-server-nameserver 不能为空，否则拒绝加载（v1.19.31 config/config.go 的 parseDNS；用官方内核试过，三种写法都被拒绝）。
        写盘前就拦住。当前生成的配置两项都开着、服务器不为空，所以没有问题。"""
        def problems(dns):
            # 规则写成合格的最小样子（2026-12-07 起写盘前检查也查最后的 MATCH,国外默认 + MATCH,REJECT；2026-12-22 起也查
            # 局域网后面拦 53 端口、按程序分流的几条，和它们要的 find-process-mode、严格路由），只看 DNS 的问题
            front = [f"IP-CIDR,{x},DIRECT,no-resolve" for x in verify.LAN_BEFORE_PORT]
            for rule in verify.MIHOMO_FRONT_RULES:
                front.append(rule)
                if rule.endswith(",Claude"):                       # 交给代理组的，后面都跟一条 UDP 拒绝
                    front.append(f"AND,((NETWORK,UDP),({rule[:-len(',Claude')]})),REJECT")
            conf = {"dns": dns, "find-process-mode": "strict", "tun": {"strict-route": True},
                    "proxy-groups": [{"name": "国外默认", "type": "select", "proxies": ["DIRECT"]}, {"name": "Claude", "type": "select", "proxies": ["国外默认"]}],
                    "rules": front + ["MATCH,国外默认", "MATCH,REJECT"]}
            return "\n".join(verify.check_mihomo(yaml.safe_dump(conf, allow_unicode=True)))

        servers = ["https://223.5.5.5/dns-query"]
        policy = {"+.lan": ["system"], "*": ["system"]}
        self.assertEqual(problems({"respect-rules": True, "proxy-server-nameserver": servers,
                                   "proxy-server-nameserver-policy": policy}), "")
        self.assertIn("respect-rules 打开时 dns.proxy-server-nameserver 不能为空",
                      problems({"respect-rules": True, "proxy-server-nameserver": []}))
        self.assertIn("写了 dns.proxy-server-nameserver-policy 时 dns.proxy-server-nameserver 不能为空",
                      problems({"proxy-server-nameserver-policy": policy}))
        both = problems({"respect-rules": True, "proxy-server-nameserver-policy": policy})
        self.assertEqual(both.count("不能为空"), 2)
        self.assertEqual(problems({"respect-rules": False}), "", "两项都没开时，不写 proxy-server-nameserver 不算问题")
        self.assertIn("dns.proxy-server-nameserver-policy 的 * 没有写 DNS 服务器",
                      problems({"proxy-server-nameserver": servers, "proxy-server-nameserver-policy": {"*": []}}))
        for client in ("mihomo/mihomo-core.yaml", "mihomo/mihomo-profile.yaml"):
            dns = yaml.safe_load(outputs()[client])["dns"]
            self.assertTrue(dns["respect-rules"] and dns["proxy-server-nameserver"] and dns["proxy-server-nameserver-policy"], client)
            self.assertEqual(verify.check_mihomo(outputs()[client]), [], client)


class Review28SimpleDraft3(unittest.TestCase):
    """第 28 轮审核（r22 第三份送审稿的简易版审核，docs/08 第 28 轮）：同范围冲突、跨端的广告例外、嵌套的服务文件、
    SFA 只收一个订阅、出错时不显示订阅原文、每次生成都收紧私密目录。"""
    EV = "evidence:\n  my-note: {kind: maintainer, note: 测试用}\n"

    def build(self, local=None, *args, setup=None):
        t = TempRoot()
        self.addCleanup(t.close)
        if local is not None:
            t.write("local.yaml", local + self.EV)
        if setup:
            setup(t)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = t.build(*args)
        return t, rc, err.getvalue()

    def test_same_range_as_lan_is_rejected(self):
        """和局域网完全相同的后缀、IPv4 段、IPv6 段交给代理：以前“完全相同的跳过”（DIRECT 服务、要真实地址的名单另有地方报），
        局域网的哪儿都不报，校验放行，路由却先直连。更窄的一直能拦住。"""
        for rule, needle in (("{suffix: localhost, ev: my-note}", "suffix,localhost"),
                             ("{ip4: 10.0.0.0/8, ev: my-note}", "ip4,10.0.0.0/8"),
                             ("{ip6: 'fe80::/10', ev: my-note}", "ip6,fe80::/10")):
            t, rc, err = self.build("extra_services:\n  - id: my_same\n    group: 国外默认\n    title: 测试\n"
                                    f"    rules:\n      - {rule}\n")
            self.assertEqual(rc, 2, (rule, err))
            self.assertIn(f"[my_same] 的 {needle} 交给 国外默认，却整个落在 局域网", err)
        # DIRECT 服务里完全相同的一条照旧由“规则重复”报（不重复报两遍）
        t, rc, err = self.build("extra_services:\n  - id: my_corp\n    group: DIRECT\n    title: 公司\n"
                                "    rules:\n      - {ip4: 198.51.100.0/24, ev: my-note}\n"
                                "  - id: my_proxy\n    group: 国外默认\n    title: 测试\n"
                                "    rules:\n      - {ip4: 198.51.100.0/24, ev: my-note}\n")
        self.assertEqual(rc, 2, err)
        self.assertIn("规则重复 ip4,198.51.100.0/24", err)
        self.assertNotIn("整个落在 [my_corp]", err)

    def test_ad_exception_target_per_client(self):
        """只写给 mihomo 的服务带着比产品规则更具体的一条（s.youtube.com 给国外默认）：以前五个客户端合起来推导，
        另外四个客户端的广告例外 s.youtube.com 也改去了国外默认；现在每个客户端只看自己写出的产品规则。"""
        t, rc, err = self.build("extra_services:\n  - id: my_yt\n    group: 国外默认\n    title: 测试\n    clients: [mihomo]\n"
                                "    rules:\n      - {domain: s.youtube.com, ev: my-note}\n",
                                "--singbox-nodes", os.path.join(ROOT, "tests", "node_samples.yaml"))
        self.assertEqual(rc, 0, err)
        from generator.model import build_plan, load
        plan = build_plan(load(t.dir))
        want = {"mihomo": "国外默认", "singbox": "YouTube", "loon": "YouTube", "quantumultx": "YouTube", "stash": "YouTube"}
        for fam, target in want.items():
            self.assertEqual([r.target for r in plan.exceptions_for(fam) if r.value == "s.youtube.com"], [target], fam)
            self.assertEqual(plan.intended_target("s.youtube.com", fam), target, fam)

        def read(n):
            with open(os.path.join(t.out, "private", n), encoding="utf-8") as f:
                return f.read()
        self.assertIn("DOMAIN,s.youtube.com,YouTube\n", read("loon.conf"))
        self.assertIn("host, s.youtube.com, YouTube\n", read("quantumultx.conf"))
        self.assertIn("- DOMAIN,s.youtube.com,YouTube\n", read("stash.yaml"))
        self.assertIn("- DOMAIN,s.youtube.com,国外默认\n", read("mihomo-profile.yaml"))
        sb = json.loads(read("sing-box-1.14.json"))
        hits = [r.get("outbound") for r in sb["route"]["rules"] if "s.youtube.com" in (r.get("domain") or [])]
        self.assertEqual(hits[:1], ["YouTube"], hits)
        # 第 32 轮 R11：规则清单（docs/04）里的例外说明以前读不分端的那份，只写出一个去向；现在五端不同时逐端列出
        from generator.audit import render_audit
        line = [x for x in render_audit(load(t.dir), plan).splitlines() if x.startswith("- `s.youtube.com`")]
        self.assertEqual(len(line), 1, line)
        self.assertIn("mihomo **国外默认**；sing-box **YouTube**；Loon **YouTube**；Quantumult X **YouTube**；Stash **YouTube**", line[0])
        same = [x for x in render_audit(load(t.dir), plan).splitlines() if x.startswith("- `") and "（精确域名）→ **" in x]
        self.assertTrue(same, "五端相同的例外照旧只写一个去向")

    def test_nested_service_files_are_rejected(self):
        """services 的子目录里的 YAML 改摘要、不进模型：以前只看 services 这一层，不报。source 这一层多出来的 YAML 同样报。"""
        def nested(t):
            os.makedirs(os.path.join(t.dir, "source", "services", "extra"))
            t.write("services/extra/x.yaml", "services: []\n")
        t, rc, err = self.build(setup=nested)
        self.assertEqual(rc, 2, err)
        self.assertIn("extra/x.yaml", err)
        t, rc, err = self.build(setup=lambda t: t.write("more.yaml", "x: 1\n"))
        self.assertEqual(rc, 2, err)
        self.assertIn("more.yaml", err)

    def test_service_file_top_level_must_be_services(self):
        """10 处小修改第 3 处（2026-12-08，对比另一个 AI 的重写版时发现）：服务清单文件的顶层键拼错（servcies）时，以前整个文件的
        服务悄悄不见、不报；顶层多写别的键也不报。现在两种都报，什么都不写。"""
        def edit(fn):
            def setup(t):
                p = os.path.join(t.dir, "source", "services", "misc.yaml")
                with open(p, encoding="utf-8") as f:
                    text = f.read()
                t.write("services/misc.yaml", fn(text))
            return setup
        t, rc, err = self.build(setup=edit(lambda s: re.sub(r"^services:", "servcies:", s, count=1, flags=re.M)))
        self.assertEqual(rc, 2, err)
        self.assertIn("source/services/misc.yaml：顶层应该是 services", err)
        self.assertFalse(os.path.exists(t.out), "什么都没写")
        t, rc, err = self.build(setup=edit(lambda s: s + "\nnotes: x\n"))
        self.assertEqual(rc, 2, err)
        self.assertIn("source/services/misc.yaml 顶层：未知字段 ['notes']", err)
        t, rc, err = self.build(setup=edit(lambda s: "[]\n"))
        self.assertEqual(rc, 2, err)
        self.assertIn("source/services/misc.yaml：顶层应该是 services", err)

    def test_singbox_sub_url_takes_exactly_one_link_before_any_network(self):
        """README 以前教人把 SUB_URLS（可能有几个机场）整个交给 --singbox-sub-url：几个链接连在一起会整串发给第一家。
        现在联网以前就拒绝，也不显示链接。"""
        a = "https://a.example.invalid/sub?token=AAAASECRET1"
        b = "https://b.example.invalid/sub?token=BBBBSECRET2"
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("不该联网")) as net:
            for bad in (f"{a},{b}", f"{a} {b}", f"{a}\n{b}", f"{a}{b}", "ftp://a.example.invalid/x", "a.example.invalid/sub"):
                t, rc, err = self.build(None, "--singbox-sub-url", bad)
                self.assertEqual(rc, 2, (bad, err))
                self.assertIn("只能给一个", err)
                self.assertNotIn("SECRET", err)
                self.assertFalse(os.path.exists(t.out), "什么都没写")
            self.assertEqual(net.call_count, 0)

    def test_links_can_be_pasted_after_start(self):
        """第 32 轮 R05：链接写在命令里时，运行期间本机别的程序能从进程列表看到；Windows 以前教的 Read-Host 会把粘贴的链接显示在屏幕上。
        现在 --sub-url、--singbox-sub-url 可以写成 -，运行以后再读（终端里不显示输入；不是终端时一行一个，--sub-url 的在前）。
        读到的链接照常检查（不止一个时联网以前就拒绝），出错时不显示链接；没读到时退出 2，什么都不写。"""
        a = "https://a.example.invalid/sub?token=AAAASECRET1"
        b = "https://b.example.invalid/sub?token=BBBBSECRET2"
        with open(os.path.join(ROOT, "tests", "node_samples.yaml"), encoding="utf-8") as f:
            nodes_yaml = f.read()
        fetched = []

        def fake_fetch(url):
            fetched.append(url)
            return nodes_yaml
        with mock.patch("generator.nodes.fetch_subscription", side_effect=fake_fetch), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("不该联网")):
            # 两个都写 -：先读 --sub-url 的（逗号分开的两个）、再读 --singbox-sub-url 的
            with mock.patch("sys.stdin", io.StringIO(f"{a}, {b}\n{a}\n")):
                t, rc, err = self.build(None, "--sub-url", "-", "--singbox-sub-url", "-")
            self.assertEqual(rc, 0, err)
            self.assertEqual(fetched, [a])
            with open(os.path.join(t.out, "private", "loon.conf"), encoding="utf-8") as f:
                text = f.read()
            self.assertIn("AAAASECRET1", text)
            self.assertIn("BBBBSECRET2", text)
            self.assertTrue(os.path.exists(os.path.join(t.out, "private", "sing-box-1.14.json")))
            self.assertNotIn("SECRET", err)
            # 读到的给 SFA 的不止一个链接：联网以前就拒绝，不显示链接
            with mock.patch("sys.stdin", io.StringIO(f"{a},{b}\n")):
                t, rc, err = self.build(None, "--singbox-sub-url", "-")
            self.assertEqual(rc, 2, err)
            self.assertIn("只能给一个", err)
            self.assertNotIn("SECRET", err)
            self.assertFalse(os.path.exists(t.out), "什么都没写")
            # 没读到（空行、没有输入）
            for stdin, args in (("\n", ("--sub-url", "-")), ("", ("--singbox-sub-url", "-")), ("\n", ("--singbox-sub-url", "-"))):
                with mock.patch("sys.stdin", io.StringIO(stdin)):
                    t, rc, err = self.build(None, *args)
                self.assertEqual(rc, 2, (stdin, args, err))
                self.assertIn("没有读到订阅链接", err)
                self.assertFalse(os.path.exists(t.out), "什么都没写")
        self.assertEqual(fetched, [a])

    def test_singbox_nodes_and_sub_url_are_exclusive(self):
        """10 处小修改第 10 处（2026-12-08，对比另一个 AI 的重写版时发现）：--singbox-nodes 和 --singbox-sub-url 都是 sing-box 节点的
        来源，以前两个都给时悄悄只用节点文件、不管链接。现在联网以前就报错退出 2，什么都不写，也不显示链接。"""
        url = "https://a.example.invalid/sub?token=AAAASECRET1"
        with mock.patch("urllib.request.urlopen", side_effect=AssertionError("不该联网")) as net:
            t, rc, err = self.build(None, "--singbox-nodes", os.path.join(ROOT, "tests", "node_samples.yaml"),
                                    "--singbox-sub-url", url)
            self.assertEqual(net.call_count, 0)
        self.assertEqual(rc, 2, err)
        self.assertIn("只能给一个", err)
        self.assertIn("--singbox-nodes", err)
        self.assertNotIn("SECRET", err)
        self.assertFalse(os.path.exists(t.out), "什么都没写")

    def test_errors_do_not_echo_subscription_text(self):
        """订阅 / 节点文件解析失败、下载失败时，只显示位置和类型，不显示原文（以前整个异常打到终端：YAML 报错带出那一行订阅）。"""
        secret = "pw-SECRET-12345"

        def bad_yaml(t):
            with open(os.path.join(t.dir, "nodes.yaml"), "w", encoding="utf-8") as f:
                f.write(f"proxies:\n  - {{name: a, type: ss, password: {secret}, server: [\n")
        t = TempRoot()
        self.addCleanup(t.close)
        bad_yaml(t)
        err = io.StringIO()
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
            rc = t.build("--singbox-nodes", os.path.join(t.dir, "nodes.yaml"))
        self.assertEqual(rc, 3, err.getvalue())
        self.assertNotIn(secret, err.getvalue())
        self.assertRegex(err.getvalue(), r"不是合格的 YAML（第 \d+ 行第 \d+ 列附近）")
        url = "https://a.example.invalid/sub?token=" + secret
        for exc in (ValueError("unknown url type: " + url), OSError("cannot reach " + url)):
            err = io.StringIO()
            with mock.patch("urllib.request.urlopen", side_effect=exc), \
                    contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(err):
                self.assertEqual(t.build("--singbox-sub-url", url), 3)
            self.assertNotIn(secret, err.getvalue(), exc)
            self.assertIn(type(exc).__name__, err.getvalue())

    @unittest.skipIf(os.name == "nt", "Windows 的权限靠 ACL，不看这几位")
    def test_old_private_files_tightened_on_public_only_build(self):
        """只重新生成公开产物时，以前留下的 0755 / 0644 私密目录、文件也收紧（以前只在这一次要写私密产物时收紧）。"""
        def old_private(t):
            pdir = os.path.join(t.out, "private", "sub")
            os.makedirs(pdir)
            for p in (os.path.join(t.out, "private", "loon.conf"), os.path.join(pdir, "x.txt")):
                with open(p, "w", encoding="utf-8") as f:
                    f.write("x\n")
                os.chmod(p, 0o644)
            os.chmod(pdir, 0o755)
            os.chmod(os.path.join(t.out, "private"), 0o755)
        t, rc, err = self.build(setup=old_private)
        self.assertEqual(rc, 0, err)
        pdir = os.path.join(t.out, "private")
        self.assertEqual(os.stat(pdir).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(os.path.join(pdir, "sub")).st_mode & 0o777, 0o700)
        self.assertEqual(os.stat(os.path.join(pdir, "loon.conf")).st_mode & 0o777, 0o600)
        self.assertEqual(os.stat(os.path.join(pdir, "sub", "x.txt")).st_mode & 0o777, 0o600)

    def test_mihomo_udp_never_falls_through_to_direct(self):
        """第 28 轮审核第一部分第 1 条：mihomo 上选中的节点不支持 UDP 时，UDP 跳过这条规则往下找（v1.19.31 tunnel.go 的 match），
        换到别的组的出口，一条都没有就直连。2026-12-08 使用者选的写法（docs/00、docs/08 第 29 轮）：
          - 交给代理组的每条规则后面紧跟 AND,((NETWORK,UDP),(同样的条件)),REJECT；最后 MATCH,国外默认 再接 MATCH,REJECT；
          - 订阅上不写 override（2026-12-16 使用者选的“乙”）：override-expr 让 FlClash v0.9.6 整个订阅没有节点
            （handoff/notes/r23_design/review-6/fl096/），无条件的 override.udp 在有 Snell v1 / v2 节点时整份订阅读不进来。
            2026-12-08 到 12-16 写的是 override-expr（只给没写 udp 的 SS / VMess / VLESS / Trojan 补 udp: true）。
        写盘前检查拦住：少一条守卫、守卫的条件和前一条不同、AND 换成 OR（GPT 回答问题包时提的反例），
        订阅上又写了 override（无条件的 udp、override-expr、空的、别的键都算）。
        官方 mihomo 的实测：handoff/notes/r22_draft4/udp_design/udp_dist_probe.py（日志 handoff/notes/r22_draft4/logs/udp-dist-probe.log）。"""
        expr = ('(select((.type == "ss" or .type == "vmess" or .type == "vless" or .type == "trojan") '
                'and (has("udp") | not)) | .udp) = true')
        builtin = {"DIRECT", "REJECT", "REJECT-DROP"}
        no_nodes = {"国内直连": ["DIRECT"], "广告拦截": ["REJECT", "DIRECT"]}      # 选项都能转发 UDP，后面不跟（2026-12-24）
        for n in ("mihomo-core.yaml", "mihomo-profile.yaml", "mihomo-simple-core.yaml", "mihomo-simple-profile.yaml", "mihomo-jiakuan-profile.yaml"):
            # 这次生成的产物（不读 dist/：变异检查的副本里没有 dist/，读到的也可能是旧的）
            text = outputs()["mihomo/" + n]
            c = yaml.safe_load(text)
            rules = c["rules"]
            self.assertEqual(rules[-2:], ["MATCH,国外默认", "MATCH,REJECT"], n)
            self.assertTrue(c["proxy-providers"], n)
            self.assertTrue(all("override" not in p for p in c["proxy-providers"].values()), n)
            self.assertNotIn("override:", text, n)
            self.assertNotIn("override-expr", text, n)
            # 这里自己按字面重算一遍：交给代理组的规则后面紧跟守卫，别的地方没有守卫
            plain = [r for r in rules if not r.startswith("AND,")]
            self.assertEqual({g["name"]: g["proxies"] for g in c["proxy-groups"] if g["name"] in no_nodes}, no_nodes, n)
            want = []
            for r in plain:
                want.append(r)
                parts = r.split(",")
                nr = parts[-1] == "no-resolve"
                core = parts[:-1] if nr else parts
                if core[0] != "MATCH" and core[-1] not in builtin | set(no_nodes):
                    want.append("AND,((NETWORK,UDP),(" + ",".join(core[:2] + (["no-resolve"] if nr else [])) + ")),REJECT")
            self.assertEqual(rules, want, n)
            self.assertGreater(len(rules) - len(plain), 800, n)
            self.assertIn("AND,((NETWORK,UDP),(DOMAIN-SUFFIX,claude.ai)),REJECT", rules, n)
            self.assertIn("AND,((NETWORK,UDP),(IP-CIDR,91.108.4.0/22,no-resolve)),REJECT", rules, n)
            self.assertEqual(verify.check_mihomo(text), [], n)
            # 反例：最后少了 MATCH,REJECT
            self.assertIn("MATCH,REJECT", " ".join(verify.check_mihomo(text.replace("  - MATCH,REJECT\n", ""))), n)
            # 反例（第 32 轮 R09）：倒数第二条换成别的出口。以前只排除 REJECT、DIRECT，PASS、COMPATIBLE、别的组都放过
            self.assertEqual(text.count("  - MATCH,国外默认\n"), 1, n)
            for other in ("PASS", "COMPATIBLE", "REJECT-DROP", "Google", "国内直连"):
                self.assertIn("规则最后应该是 MATCH,国外默认", " ".join(verify.check_mihomo(
                    text.replace("  - MATCH,国外默认\n", f"  - MATCH,{other}\n"))), (n, other))
            # 反例：“国内直连”里多了一个会用节点的选项，交给它的规则后面就要跟守卫了
            direct = "  - name: 国内直连\n    type: select\n    proxies: [DIRECT"
            self.assertEqual(text.count(direct), 1, n)
            self.assertIn("后面应该紧跟", " ".join(verify.check_mihomo(text.replace(direct, direct + ", 国外默认"))), n)
            # 反例 1：少一条守卫
            g = "  - AND,((NETWORK,UDP),(DOMAIN-SUFFIX,claude.ai)),REJECT\n"
            self.assertEqual(text.count(g), 1, n)
            self.assertIn("后面应该紧跟", " ".join(verify.check_mihomo(text.replace(g, ""))), n)
            # 反例 2：守卫的条件和前一条不同
            self.assertTrue(verify.check_mihomo(text.replace(g, g.replace("claude.ai)", "claude.com)"))), n)
            # 反例 3：AND 换成 OR（TCP 也会被拒绝）
            self.assertTrue(verify.check_mihomo(text.replace(g, g.replace("AND,", "OR,"))), n)
            # 反例 4：订阅上又写了 override（无条件的 udp、12-08 到 12-16 的 override-expr、空的、别的键）
            et = "    path: ./proxy_providers/sub1.yaml\n"
            self.assertEqual(text.count(et), 1, n)
            for ov in ("    override:\n      udp: true\n",
                       "    override:\n      override-expr: ['" + expr + "']\n",
                       "    override: {}\n",
                       "    override:\n      skip-cert-verify: true\n"):
                bad = text.replace(et, et + ov)
                self.assertIn("override", yaml.safe_load(bad)["proxy-providers"]["订阅1"], (n, ov))
                self.assertIn("不能写 override", " ".join(verify.check_mihomo(bad)), (n, ov))
        # 带订阅的私密产物：每个订阅都带上
        t = TempRoot()
        self.addCleanup(t.close)
        with contextlib.redirect_stdout(io.StringIO()), mock.patch.dict(os.environ, {"SUB_URLS": ""}):
            self.assertEqual(t.build("--sub-url", "https://a.example.invalid/s", "--sub-url", "https://b.example.invalid/s"), 0)
        with open(os.path.join(t.out, "private", "mihomo-simple-profile.yaml"), encoding="utf-8") as f:
            c = yaml.safe_load(f)
        self.assertEqual(len(c["proxy-providers"]), 2)
        self.assertTrue(all("override" not in p for p in c["proxy-providers"].values()))
        self.assertEqual(c["rules"][-1], "MATCH,REJECT")
        self.assertIn("AND,((NETWORK,UDP),(DOMAIN-SUFFIX,claude.ai)),REJECT", c["rules"])


class Review33Draft5Build(unittest.TestCase):
    """第 33 轮（GPT 审核第五份送审稿，docs/08 第 33 轮）：从命令行到写出的文件整条核对。
    F09 写不成 UTF-8 的字符不再让整次生成退出；F10 转换报告另有一段不带名字的；
    F11 SUB_URLS 和 --sub-url 不合并、关不掉回显时不读链接、节点分组报告不算有换行的名字、列出不是代理节点的条目。"""
    SECRET = "https://a.example.invalid/sub?token=AAAASECRET1"

    def run_build(self, *args, nodes=None):
        t = TempRoot()
        self.addCleanup(t.close)
        extra = []
        if nodes is not None:
            path = os.path.join(t.dir, "nodes.yaml")
            with open(path, "w", encoding="utf-8") as f:
                f.write(nodes)
            extra = ["--singbox-nodes", path]
        out, err = io.StringIO(), io.StringIO()
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                rc = t.build(*extra, *args)
        except Exception as e:      # noqa: BLE001  抛出来就是没处理好（以前 F09 就是这样整次退出），算断言失败
            self.fail(f"build.py 抛了 {type(e).__name__}，没有正常退出")
        return t, rc, out.getvalue() + err.getvalue()

    def private(self, t):
        pdir = os.path.join(t.out, "private")
        out = {}
        for n in sorted(os.listdir(pdir)):
            with open(os.path.join(pdir, n), encoding="utf-8") as f:
                out[n] = f.read()
        return out

    def test_unencodable_node_does_not_stop_the_build(self):
        """F09：以前名字或用户名里有 "\\ud800" 这种转义时，算私密清单的摘要报 UnicodeEncodeError，整次生成退出、
        一个私密文件也没写（审核方复现：退出码 1，0 个私密文件）。现在只跳过那一项，其余照常。"""
        nodes = "\n".join(["proxies:",
                           "  - {name: 香港 01, type: trojan, server: g.example.net, port: 443, password: p}",
                           '  - {name: "日本 \\ud800", type: trojan, server: g.example.net, port: 443, password: p}',
                           '  - {name: 美国 01, type: socks5, server: g.example.net, port: 1080, username: "\\udc00", password: p}', ""])
        t, rc, log = self.run_build(nodes=nodes)
        self.assertEqual(rc, 0, log)
        files = self.private(t)
        self.assertEqual(len(files), 8, sorted(files))
        rep = files["sing-box-节点转换报告.txt"]
        self.assertIn("共 3 个节点，转换 1 个", rep)
        self.assertIn("跳过第 2 项：字段 name 里有写不成 UTF-8 的字符", rep)
        self.assertIn("跳过第 3 项：字段 username 里有写不成 UTF-8 的字符", rep)
        cfg = json.loads(files["sing-box-1.14.json"])
        self.assertEqual([o["tag"] for o in cfg["outbounds"] if o.get("server")], ["香港 01"])
        grp = files["节点分组报告.txt"]
        self.assertIn("写不成 UTF-8 的字符的 1 个条目没有算进下面的分组", grp)     # 名字写不出来的那个
        # 用户名写不出来的那个名字正常、照样算进分组；但 mihomo 读这份订阅整份报错，开头要说
        self.assertIn("订阅里有 2 个条目带着写不成 UTF-8 的字符（第 2 项、第 3 项）：Clash 系客户端（mihomo）读这份订阅会整份报错", grp)
        self.assertIn("美国 01 → 美国", grp)
        manifest = json.loads(files["manifest.json"])
        self.assertEqual(set(manifest["outputs"]), set(files) - {"manifest.json", "请勿分享.txt"})

    def test_last_guard_stops_before_writing(self):
        """F09 的最后一道：转换器以外的地方带进写不成 UTF-8 的字（这里直接改转换结果模拟），写盘前查出来，只报文件名、什么都不写。"""
        from generator import nodes as nodeconv
        real = nodeconv.convert

        def leaky(*a, **k):
            out, report, renamed = real(*a, **k)
            return out, report + ["x\udc80"], renamed
        with mock.patch.object(nodeconv, "convert", leaky):
            t, rc, log = self.run_build(nodes="proxies:\n  - {name: a, type: trojan, server: g.example.net, port: 443, password: p}\n")
        self.assertEqual(rc, 2, log)
        self.assertIn("写不成 UTF-8 的字符", log)
        self.assertIn("sing-box-节点转换报告.txt", log)
        self.assertFalse(os.path.exists(t.out), "什么都没写")

    def test_shareable_part_has_no_names(self):
        """F10：转换报告上面那部分带着节点名字（给自己看）；最后一段不带名字，要发给别人看时只发这一段。"""
        nodes = "\n".join(["proxies:",
                           "  - {name: 香港 01, type: trojan, server: g.example.net, port: 443, password: p}",
                           "  - {name: 我家专线 MARKER, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: [MARKER-PW]}",
                           "  - {name: 香港 02, type: trojan, server: g.example.net, port: 443, password: p, network: h2}", ""])
        t, rc, log = self.run_build(nodes=nodes)
        self.assertEqual(rc, 0, log)
        rep = self.private(t)["sing-box-节点转换报告.txt"]
        self.assertNotIn("MARKER-PW", rep)
        head, share = rep.split("==== 以下这段可以整段发给别人看", 1)
        self.assertIn("我家专线 MARKER", head)
        self.assertNotIn("MARKER", share)
        self.assertNotIn("香港", share)
        self.assertIn("第 2 项（ss）：跳过：", share)
        self.assertIn("第 3 项（trojan）：提示：", share)
        self.assertNotIn("MARKER", log, "终端上也没有")

    def test_sub_urls_env_and_option_are_not_merged(self):
        """F11：以前环境变量 SUB_URLS 和 --sub-url 给的订阅悄悄合在一起（环境变量可能是很久以前 export 的）。
        现在两种都有时联网以前就退出 2，什么都不写，也不显示两边的链接。"""
        with mock.patch.dict(os.environ, {"SUB_URLS": "https://b.example.invalid/sub?token=BBBBSECRET2"}), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("不该联网")) as net:
            t, rc, log = self.run_build("--sub-url", self.SECRET)
        self.assertEqual(net.call_count, 0)
        self.assertEqual(rc, 2, log)
        self.assertIn("只能用一种，没有合并", log)
        self.assertNotIn("SECRET", log)
        self.assertFalse(os.path.exists(t.out), "什么都没写")

    def test_link_not_read_when_echo_cannot_be_turned_off(self):
        """F11：getpass 关不掉回显时只发警告、照常读，粘贴的链接显示在屏幕上。现在把那个警告当成错误：不读，退出 2。"""
        import getpass
        import warnings

        class Tty(io.StringIO):
            def isatty(self):
                return True

        def echoing(prompt=""):
            warnings.warn("Can not control echo on the terminal.", getpass.GetPassWarning)
            return self.SECRET
        with mock.patch("sys.stdin", Tty("")), mock.patch("getpass.getpass", echoing), \
                mock.patch("urllib.request.urlopen", side_effect=AssertionError("不该联网")):
            t, rc, log = self.run_build("--sub-url", "-")
        self.assertEqual(rc, 2, log)
        self.assertIn("关不掉输入回显", log)
        self.assertNotIn("SECRET", log)
        self.assertFalse(os.path.exists(t.out), "什么都没写")

    def test_region_report_skips_odd_names_and_lists_non_proxy_types(self):
        """F11：名字有换行的条目 SFA 不收，以前却在节点分组报告里算进香港组。F07：mihomo 认 direct 这类不是代理节点的类型，
        地区组只按名字筛，名字像地区的 direct 条目会进地区组（docs/06 待决第 30 项）；报告开头列出来。"""
        nodes = "\n".join(["proxies:",
                           '  - {name: "香港\\n01", type: trojan, server: g.example.net, port: 443, password: p}',
                           "  - {name: 香港 02, type: direct}",
                           "  - {name: 香港 03, type: trojan, server: g.example.net, port: 443, password: p}", ""])
        t, rc, log = self.run_build(nodes=nodes)
        self.assertEqual(rc, 0, log)
        files = self.private(t)
        rep = files["节点分组报告.txt"]
        self.assertIn("是“订阅里的候选”", rep)
        self.assertIn("名字里有换行、或者有写不成 UTF-8 的字符的 1 个条目没有算进下面的分组", rep)
        self.assertIn("订阅里有 1 个条目的类型不是代理节点：第 2 项（direct）", rep)
        self.assertNotIn("香港\n01", rep)
        self.assertIn("节点 2 个。", rep)              # 香港 02（direct）、香港 03；有换行的那个不算
        conv = files["sing-box-节点转换报告.txt"]
        self.assertIn("跳过 香港 02（direct）：类型是 direct，不是代理节点", conv)


class Decisions1212Build(unittest.TestCase):
    """使用者 2026-12-12 定的几件事（docs/00 最后一节、docs/06“2026-12-12 你定下的事项”）。"""

    def test_mihomo_providers_exclude_non_proxy_types(self):
        """待决第 30 项 ②：mihomo 的订阅上写 exclude-type: "direct|dns|reject|rematch"。
        订阅里这几种不是代理节点的条目，地区组只按名字筛时会进组（名字像“香港 01”的 direct 条目，选到它就是直连）；
        写坏的 rematch 条目会让整个订阅读不进来。exclude-type 在解析前按类型排除（v1.19.31 adapter/provider/provider.go）。
        官方内核实测见 handoff/notes/r22_draft7/mihomo_sub_probe.py。Stash 的远程代理集文档没有这个字段，订阅上不写；
        2026-12-13 起 Stash 简易版改在组上写（test_stash_simple_groups_exclude_direct_type）。"""
        for n in ("mihomo-core.yaml", "mihomo-profile.yaml", "mihomo-simple-core.yaml", "mihomo-simple-profile.yaml"):
            text = outputs()["mihomo/" + n]
            c = yaml.safe_load(text)
            self.assertTrue(c["proxy-providers"], n)
            for name, pv in c["proxy-providers"].items():
                self.assertEqual(pv.get("exclude-type"), "direct|dns|reject|rematch", (n, name))
            self.assertEqual(verify.check_mihomo(text), [], n)
            line = '    exclude-type: direct|dns|reject|rematch\n'
            # 只数订阅那一段：2026-12-13 起简易版的组上也写同一行（待决第 31 项 ②，组上的由别的测试管）
            block = re.split(r"\n(?=\S)", text.split("\nproxy-providers:\n", 1)[1], maxsplit=1)[0] + "\n"
            self.assertEqual(block.count(line), len(c["proxy-providers"]), n)
            # 反例：去掉、少一种、换成别的
            # 带空格的：mihomo 按 | 拆开以后不去空格，“ dns”和 dns 对不上，排除不掉
            for bad in ("", '    exclude-type: direct|dns|reject\n', '    exclude-type: direct\n', '    exclude-type: http\n',
                        '    exclude-type: direct| dns|reject|rematch\n'):
                self.assertIn("exclude-type", " ".join(verify.check_mihomo(text.replace(line, bad))), (n, bad))
            # 写成大写、换个先后，mihomo 一样认（strings.EqualFold，按 | 拆开逐个比），检查也不拦
            self.assertEqual(verify.check_mihomo(text.replace(line, '    exclude-type: REMATCH|Reject|dns|DIRECT\n')), [], n)
        for n in ("stash.yaml", "stash-strict.yaml"):          # Stash 完整版随冻结不写
            self.assertNotIn("exclude-type", yaml.safe_dump(yaml.safe_load(outputs()["stash/" + n])), n)      # 文件头的说明里提到它
        for n in ("stash-simple.yaml", "stash-simple-strict.yaml"):  # 简易版写在组上，订阅上不写
            self.assertTrue(all("exclude-type" not in pv for pv in yaml.safe_load(outputs()["stash/" + n])["proxy-providers"].values()), n)
        # 带订阅的私密产物：每个订阅都带上；节点分组报告说清 Clash 系已经排除、Stash 没有核对
        t = TempRoot()
        self.addCleanup(t.close)
        nodes = os.path.join(t.dir, "nodes.yaml")
        with open(nodes, "w", encoding="utf-8") as f:
            f.write("proxies:\n  - {name: 香港 01, type: direct}\n"
                    "  - {name: 香港 02, type: trojan, server: g.example.net, port: 443, password: p}\n")
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()), \
                mock.patch.dict(os.environ, {"SUB_URLS": ""}):
            self.assertEqual(t.build("--sub-url", "https://a.example.invalid/s", "--sub-url", "https://b.example.invalid/s",
                                     "--singbox-nodes", nodes), 0)
        pdir = os.path.join(t.out, "private")
        for n in ("mihomo-simple-profile.yaml", "mihomo-profile.yaml"):
            with open(os.path.join(pdir, n), encoding="utf-8") as f:
                c = yaml.safe_load(f)
            self.assertEqual(len(c["proxy-providers"]), 2, n)
            self.assertTrue(all(p.get("exclude-type") == "direct|dns|reject|rematch" for p in c["proxy-providers"].values()), n)
        with open(os.path.join(pdir, "节点分组报告.txt"), encoding="utf-8") as f:
            rep = f.read()
        self.assertIn("订阅里有 1 个条目的类型不是代理节点：第 1 项（direct）", rep)
        self.assertIn("Clash 系（mihomo）的订阅上写了 exclude-type，这几种条目不进任何组", rep)
        self.assertIn("Stash", rep)

    def test_stash_simple_groups_exclude_direct_type(self):
        """使用者 2026-12-13 选 ②（docs/00）：Stash 简易版里直接用订阅的组（国外默认、七个地区、PayPal·美国固定）写组级
        exclude-type: Direct；写明了 DIRECT 的业务组不写（组级排除对写明的成员也生效）。文档“策略组”标 5.1+ Beta，协议名是推断。"""
        spec = simple_spec()
        for n in ("stash-simple.yaml", "stash-simple-strict.yaml"):
            text = outputs()["stash/" + n]
            c = yaml.safe_load(text)
            pulls = [g["name"] for g in c["proxy-groups"] if g.get("include-all") or g.get("use")]
            self.assertEqual(len(pulls), 9, n)              # 国外默认 + 七个地区 + PayPal·美国固定
            for g in c["proxy-groups"]:
                self.assertEqual(g.get("exclude-type"), "Direct" if g["name"] in pulls else None, (n, g["name"]))
            self.assertEqual(verify.check_stash(text, simple=True) + verify.check_simple("stash", text, spec), [], n)
            line = "    exclude-type: Direct\n"
            self.assertEqual(text.count(line), 9, n)
            # 反例：少写一个、写成别的类型、写到有 DIRECT 的组上；大小写不同照样认
            probs = verify.check_simple("stash", text.replace(line, "", 1), spec)
            self.assertTrue(any("exclude-type" in p for p in probs), (n, probs))
            probs = verify.check_simple("stash", text.replace(line, "    exclude-type: Http\n", 1), spec)
            self.assertTrue(any("exclude-type" in p for p in probs), (n, probs))
            self.assertEqual(verify.check_simple("stash", text.replace(line, "    exclude-type: DIRECT\n"), spec), [], n)
            c2 = yaml.safe_load(text)
            # Claude（12-13 起）、OpenAI（12-22 起）没有 DIRECT 了（使用者定的），用还写明了 DIRECT 的 Grok 组
            next(g for g in c2["proxy-groups"] if g["name"] == "Grok")["exclude-type"] = "Direct"
            probs = verify.check_simple("stash", yaml.safe_dump(c2, allow_unicode=True, sort_keys=False), spec)
            self.assertTrue(any("Grok" in p and "写明了 DIRECT" in p for p in probs), (n, probs))
            # 订阅没了也要报（以前遍历空表等于没查，第 36 轮 D8-14 的同一类）
            c3 = yaml.safe_load(text)
            c3["proxy-providers"] = {}
            probs = verify.check_simple("stash", yaml.safe_dump(c3, allow_unicode=True, sort_keys=False), spec)
            self.assertTrue(any("没有订阅" in p for p in probs), (n, probs))

    def test_stash_subscription_override(self):
        """使用者 2026-12-13 定的 Stash“覆写参数”：公开的覆写里没有订阅，只声明一个必填参数 sub_url，
        把“订阅1”的 url 换成 '${args.sub_url}'（文档“覆写文件”的“覆写参数”，5.0+）。"""
        rel = "stash/stash-simple-subscription.stoverride"
        text = outputs()[rel]
        c = yaml.safe_load(text)
        self.assertEqual(c["arguments-version"], 1)
        self.assertEqual(list(c["arguments"]), ["sub_url"])
        self.assertEqual(c["arguments"]["sub_url"]["type"], "input")
        self.assertIs(c["arguments"]["sub_url"]["required"], True)
        self.assertEqual(c["proxy-providers"], {"订阅1": {"url": "${args.sub_url}"}})
        self.assertNotIn("://", text)
        self.assertIn("    url: '${args.sub_url}'\n", text)
        for n in ("stash-simple.yaml", "stash-simple-strict.yaml"):
            self.assertIn("订阅1", yaml.safe_load(outputs()["stash/" + n])["proxy-providers"], n)
        sims = {"stash/" + n: outputs()["stash/" + n] for n in ("stash-simple.yaml", "stash-simple-strict.yaml")}
        self.assertEqual(verify.check_stash_override(text, sims), [])
        self.assertEqual(verify.check_outputs({rel: text, **sims}, None, simple_spec()), [])
        for bad in (text.replace("'${args.sub_url}'", "https://sub.example.invalid/s"),      # 写死了链接
                    text.replace("'${args.sub_url}'", "${args.sub_url}"),                    # 没加引号
                    text.replace("required: true", "required: false"),
                    text.replace("proxy-providers:\n  订阅1:", "proxy-providers:\n  订阅2:"),
                    text + "rules:\n- MATCH,DIRECT\n",                                         # 顺手改了别的
                    text + "# 订阅 https://sub.example.invalid/s\n"):                           # 注释里带了链接也不行（公开文件）
            self.assertNotEqual(verify.check_stash_override(bad, sims), [], bad[-120:])
        # 配置里没有“订阅1”时，覆写会另加一个订阅
        renamed = {k: v.replace("  订阅1:", "  订阅9:").replace("- 订阅1", "- 订阅9") for k, v in sims.items()}
        self.assertTrue(any("订阅1" in p for p in verify.check_stash_override(text, renamed)))
        # 认不出的覆写文件名算错，不悄悄跳过
        self.assertTrue(verify.check_outputs({"stash/x.stoverride": text, **sims}, None, simple_spec()))

    def test_loon_domestic_targets_checked_before_writing(self):
        """第 36 轮 D8-03：Loon 写盘前的检查以前只看国内的去向“找得到、不是国内直连组”。现在查：GEOIP,CN 正好一条、交给 DIRECT；
        “国内直连”组正好是 select,DIRECT；严格版的远程规则只交给“广告拦截”或 DIRECT，交给 DIRECT 的正好是规则源那几条、按那个顺序。"""
        m = model_and_plan()[0]
        files = outputs()
        own = verify.own_files(m, files)
        for n in ("loon.conf", "loon-strict.conf", "loon-simple.conf", "loon-simple-strict.conf"):
            text = files["loon/" + n]
            strict = "strict" in n

            def check(t):
                return verify.check_loon(t, strict=strict, own=own, simple="-simple" in n)
            self.assertEqual(check(text), [], n)
            geo = "GEOIP,CN,DIRECT,no-resolve" if strict else "GEOIP,CN,DIRECT"
            self.assertIn(geo + "\n", text, n)
            for bad in (text.replace(geo + "\n", geo.replace("DIRECT", "国外默认") + "\n", 1),
                        text.replace(geo + "\n", "", 1),
                        text.replace("国内直连 = select,DIRECT,", "国内直连 = select,国外默认,", 1)):
                self.assertNotEqual(check(bad), [], n)
            if strict:
                cm = re.search(r"^.*ChinaMax_Domain\.list.*\n", text, re.M).group(0)
                for bad in (text.replace(cm, cm.replace("policy=DIRECT", "policy=国外默认"), 1),
                            text.replace(cm, "", 1)):
                    self.assertNotEqual(check(bad), [], n)
                # 广告集合交给了别的组（不是“广告拦截”）也报
                ad = "AdvertisingLite.list, policy=广告拦截"
                self.assertIn(ad, text, n)
                self.assertNotEqual(check(text.replace(ad, "AdvertisingLite.list, policy=国外默认", 1)), [], n)
                # 两条国内清单换了先后也报
                own_line = re.search(r"^.*cn-domains\.list.*\n", text, re.M).group(0)
                swapped = text.replace(cm, "@@", 1).replace(own_line, cm, 1).replace("@@", own_line, 1)
                self.assertNotEqual(check(swapped), [], n)

    def test_mihomo_simple_checks_before_writing(self):
        """第 36 轮 D8-14：mihomo 简易版写盘前，以前删掉整个 proxy-providers、删掉 PayPal·美国固定的筛选、删掉或改坏
        +.stripe.com 的 DNS 指向都是 0 个错误。现在逐条拦。"""
        spec = simple_spec()
        for n in ("mihomo-simple-profile.yaml", "mihomo-simple-core.yaml"):
            orig = yaml.safe_load(outputs()["mihomo/" + n])

            def errs(change):
                c = yaml.safe_load(yaml.safe_dump(orig, allow_unicode=True, sort_keys=False))
                change(c)
                return verify.check_simple("mihomo", yaml.safe_dump(c, allow_unicode=True, sort_keys=False), spec)

            self.assertEqual(errs(lambda c: None), [], n)
            self.assertTrue(any("没有订阅" in p for p in errs(lambda c: c.pop("proxy-providers"))), n)

            def group(c, name):
                return next(g for g in c["proxy-groups"] if g["name"] == name)
            self.assertTrue(any("PayPal" in p for p in errs(lambda c: group(c, "PayPal·美国固定").pop("filter"))), n)
            self.assertTrue(any("PayPal" in p for p in errs(
                lambda c: group(c, "PayPal·美国固定").update(filter=group(c, "香港")["filter"]))), n)
            self.assertTrue(any("+.stripe.com" in p for p in errs(lambda c: c["dns"]["nameserver-policy"].pop("+.stripe.com"))), n)
            self.assertTrue(any("+.stripe.com" in p for p in errs(
                lambda c: c["dns"]["nameserver-policy"].update({"+.stripe.com": list(c["dns"]["direct-nameserver"])}))), n)

            def move_after_geosite(c):
                pol = c["dns"]["nameserver-policy"]
                pol["+.stripe.com"] = pol.pop("+.stripe.com")
            self.assertTrue(any("geosite" in p for p in errs(move_after_geosite)), n)
            # 每一条交给默认走代理的组的域名都查了（不是只查 stripe）：Claude 组的 28 个后缀，删哪个都报
            claude = [r.split(",")[1] for r in orig["rules"] if r.startswith("DOMAIN-SUFFIX,") and r.endswith(",Claude")]
            self.assertGreaterEqual(len(claude), 28, n)
            for sfx in claude:
                self.assertTrue(errs(lambda c, k="+." + sfx: c["dns"]["nameserver-policy"].pop(k)), (n, sfx))

    def test_stash_dns_does_not_answer_ipv6(self):
        """待决第 27 项 ②：Stash 写 dns.ipv6: false（文档“内置 DNS 服务”的“IPv6 解析”：没写时按网络自己决定，只有 false 起作用；
        dns.ipv6 只管回答 App，Stash 连节点仍可用 IPv6）。顶层 ipv6 不写（写 false 会让只有 IPv6 入口的节点连不上）。"""
        for n in ("stash.yaml", "stash-strict.yaml", "stash-simple.yaml", "stash-simple-strict.yaml"):
            text = outputs()["stash/" + n]
            c = yaml.safe_load(text)
            # 用 .get：dns 段没写 ipv6 时要报成断言失败，不是“取不到键”的报错（定稿以后的定向试跑里 M417 只报错，按这里的规矩不算发现）
            self.assertIs(c["dns"].get("ipv6"), False, n)
            self.assertNotIn("ipv6", c, n)
            strict, simple = "strict" in n, "simple" in n
            self.assertEqual(verify.check_stash(text, strict=strict, simple=simple), [], n)
            line = "  ipv6: false\n"
            self.assertEqual(text.count(line), 1, n)
            for bad in ("", "  ipv6: true\n"):
                self.assertIn("ipv6: false", " ".join(verify.check_stash(text.replace(line, bad), strict=strict, simple=simple)), (n, bad))
            self.assertIn("顶层 ipv6", " ".join(verify.check_stash("ipv6: false\n" + text, strict=strict, simple=simple)), n)

    def test_fixed_members_of_claude_openai_paypal(self):
        """使用者 2026-12-13、12-22 定的三个组（docs/00）：Claude 正好五个地区、默认新加坡，没有直连、香港、国外默认、其他地区；
        OpenAI 的组里不放香港节点（所以也没有里面有全部节点的国外默认），没有直连；PayPal 固定美国家宽，只有那一个入口。
        别的 AI 组不变。五端的配置里都查；规则源里加回去，读规则源时就报错；简易版的配置里加回去、换先后、少一个、
        或让这几个组直接收订阅节点，写盘前报错。"""
        from generator.model import SourceError, load
        files = outputs()
        want = {"Claude": ["新加坡", "台湾", "日本", "美国", "韩国"],
                "OpenAI": ["日本", "韩国", "台湾", "新加坡", "美国", "其他地区"],
                "PayPal": ["PayPal·美国固定"]}

        def members(rel, text, name):
            if rel.endswith(".yaml") and "proxy-groups" in text:
                return next(g for g in yaml.safe_load(text)["proxy-groups"] if g["name"] == name)["proxies"]
            if rel.endswith(".json") and "outbounds" in text:
                return next(o for o in json.loads(text)["outbounds"] if o.get("tag") == name)["outbounds"]
            if rel.startswith("loon/") and rel.endswith(".conf"):
                line = next(x for x in text.splitlines() if x.startswith(f"{name} = select,"))
                return [x for x in line.split("=", 1)[1].split(",")[1:] if "=" not in x]
            if rel.startswith("quantumultx/") and rel.endswith(".conf"):
                line = next(x for x in text.splitlines() if x.startswith(f"static={name},"))
                return [x.strip() for x in line.split(",")[1:] if "=" not in x]
            return None

        seen = 0
        for rel, text in sorted(files.items()):
            if "-jiakuan" in rel:
                continue            # 家宽版（2026-12-13）的这几个组是另一套，在 tests/test_home.py 里查
            if members(rel, text, "Claude") is None:
                continue
            seen += 1
            for name, w in want.items():
                self.assertEqual(members(rel, text, name), w, (rel, name))
        self.assertEqual(seen, 20)
        # 别的 AI 组照旧
        mh = yaml.safe_load(files["mihomo/mihomo-simple-profile.yaml"])
        for name in ("Google AI", "Grok", "Copilot", "其他 AI"):
            mem = next(g for g in mh["proxy-groups"] if g["name"] == name)["proxies"]
            self.assertIn("DIRECT", mem, name)
            self.assertIn("香港", mem, name)
        # 写盘前：三个 App 的简易版里加回去
        spec = simple_spec()
        for rel, fam in (("mihomo/mihomo-simple-profile.yaml", "mihomo"), ("stash/stash-simple.yaml", "stash"),
                         ("stash/stash-simple-strict.yaml", "stash")):
            c = yaml.safe_load(files[rel])
            self.assertEqual(verify.check_simple(fam, files[rel], spec), [], rel)
            for name, w in want.items():
                g = next(x for x in c["proxy-groups"] if x["name"] == name)
                bads = [w + [x] for x in ("DIRECT", "香港", "国内直连", "国外默认")] + [w[1:] + w[:1]] * (len(w) > 1) + [w[:-1]]
                for bad in bads:
                    g["proxies"] = bad
                    probs = verify.check_simple(fam, yaml.safe_dump(c, allow_unicode=True, sort_keys=False), spec)
                    self.assertTrue(any(f"{name} 组的成员应正好是" in p for p in probs), (rel, name, bad, probs))
                g["proxies"] = list(w)
                pull = "include-all-providers" if fam == "mihomo" else "include-all"
                g[pull], g["filter"] = True, ".*"
                probs = verify.check_simple(fam, yaml.safe_dump(c, allow_unicode=True, sort_keys=False), spec)
                self.assertTrue(any(f"{name} 组不该直接收订阅节点" in p for p in probs), (rel, name, probs))
                del g[pull], g["filter"]
        # Loon、Quantumult X 是一行一行的写法
        for rel, fam, line, bad in (("loon/loon-simple.conf", "loon", "{n} = select,{m},", ("DIRECT", "香港", "国外默认")),
                                    ("loon/loon-simple-strict.conf", "loon", "{n} = select,{m},", ("DIRECT", "香港", "国外默认")),
                                    ("quantumultx/quantumultx-simple.conf", "qx", "static={n}, {m},", ("direct", "香港", "国外默认")),
                                    ("quantumultx/quantumultx-simple-strict.conf", "qx", "static={n}, {m},", ("direct", "香港", "国外默认"))):
            text = files[rel]
            for name, w in want.items():
                head = line.format(n=name, m=w[0])
                self.assertEqual(text.count(head), 1, (rel, head))
                for extra in bad:
                    probs = verify.check_simple(fam, text.replace(head, head + extra + ",", 1), spec)
                    self.assertTrue(any(f"{name} 组的成员应正好是" in p for p in probs), (rel, name, extra, probs))
        for rel in ("loon/loon-simple.conf", "loon/loon-simple-strict.conf"):
            text = files[rel]
            # 订阅整段删掉也要报（家宽版审核第 1 轮 F02 的同一类，2026-12-14）
            self.assertFalse(any("没有订阅" in p for p in verify.check_simple("loon", text, spec)), rel)
            a = text.index("[Remote Proxy]\n") + len("[Remote Proxy]\n")
            b = text.index("\n[", a)
            empty = text[:a] + "\n".join(x for x in text[a:b].split("\n") if x.startswith("#")) + text[b:]
            self.assertNotEqual(empty, text, rel)
            probs = verify.check_simple("loon", empty, spec)
            self.assertTrue(any("没有订阅" in p for p in probs), (rel, probs))
        # 读规则源时：加回去、改回 standard、首选改成 DIRECT，都报错
        add = lambda x: (lambda g: g["options"].append(x))                                                   # noqa: E731
        cases = [("Claude", "Claude 组不能有", [add(x) for x in ("DIRECT", "香港", "国内直连", "国外默认", "其他地区")]
                  + [lambda g: g.update(options="standard"), lambda g: g.update(default="DIRECT", options=["日本"] + g["options"])]),
                 ("OpenAI", "OpenAI 组不能有", [add(x) for x in ("DIRECT", "香港", "国内直连", "国外默认")]
                  + [lambda g: g.update(options="standard")]),
                 ("PayPal", "PayPal 组只能有", [add(x) for x in ("DIRECT", "美国", "国外默认")]
                  + [lambda g: g.update(default="美国")])]
        for name, msg, changes in cases:
            for change in changes:
                d = tempfile.mkdtemp()
                try:
                    shutil.copytree(os.path.join(ROOT, "source"), os.path.join(d, "source"))
                    p = os.path.join(d, "source", "groups.yaml")
                    with open(p, encoding="utf-8") as f:
                        data = yaml.safe_load(f)
                    change(next(g for g in data["groups"] if g["name"] == name))
                    with open(p, "w", encoding="utf-8") as f:
                        yaml.safe_dump(data, f, allow_unicode=True, sort_keys=False)
                    with self.assertRaises(SourceError) as cm:
                        load(d, include_local=False)
                    self.assertIn(msg, str(cm.exception))
                finally:
                    shutil.rmtree(d)

    def test_paypal_entry_takes_only_us_residential_nodes(self):
        """使用者 2026-12-22：“PayPal 固定美国家宽，美国家宽里面的节点让我选”。四个 App 的简易版、完整版：入口的筛选收美国的家宽、
        蜂窝、星链（简体繁体都认），不收普通的美国节点、别的地区的家宽、提示行；写盘前的检查拿掉筛选、换回全部美国的那条都报错。"""
        import re as _re
        files = outputs()
        spec = simple_spec()
        takes = ("美国 11 家宽", "美國 家寬 02", "US 蜂窝 1", "🇺🇸 星链 01", "美国家宽-01", "US 住宅 02")
        leaves = ("美国 01", "US 02", "日本 08 家宽", "香港 13 家宽", "新加坡 12 家宽", "美国→日本 家宽", "套餐到期 美国家宽", "家宽")
        name = "PayPal·美国固定"

        def entry(rel, text, group):
            if rel.endswith(".yaml"):
                return next(g for g in yaml.safe_load(text)["proxy-groups"] if g["name"] == group)["filter"]
            if rel.startswith("loon/"):
                line = next(x for x in text.splitlines() if x.startswith(f"{group} = "))
                flt = [x for x in line.split(",") if x.startswith("F-")]
                if group == name:
                    self.assertEqual(len(flt), 1, line)
                # 简易版的地区组 2026-12-25 起按编号拆成二十一条：取最后一条（其余的，普通节点、家宽都收）
                return next(x for x in text.splitlines() if x.startswith(f"{flt[-1]} = NameRegex")).split('"')[1]
            line = next(x for x in text.splitlines() if x.startswith(f"static={group},"))
            return next(x for x in line.split(", ") if x.startswith("server-tag-regex=")).split("=", 1)[1]

        for rel in ("loon/loon.conf", "loon/loon-simple.conf", "quantumultx/quantumultx.conf", "quantumultx/quantumultx-simple.conf",
                    "stash/stash.yaml", "stash/stash-simple.yaml", "mihomo/mihomo-profile.yaml", "mihomo/mihomo-simple-profile.yaml"):
            text = files[rel]
            rx = _re.compile(entry(rel, text, name))
            for x in takes:
                self.assertTrue(rx.search(x), (rel, x))
            for x in leaves:
                self.assertFalse(rx.search(x), (rel, x))
        for rel, fam in (("loon/loon-simple.conf", "loon"), ("quantumultx/quantumultx-simple.conf", "qx"),
                         ("stash/stash-simple.yaml", "stash"), ("mihomo/mihomo-simple-profile.yaml", "mihomo")):
            text = files[rel]
            self.assertEqual(verify.check_simple(fam, text, spec), [], rel)
            wide = text.replace(entry(rel, text, name), entry(rel, text, "美国"))
            self.assertNotEqual(wide, text, rel)
            probs = verify.check_simple(fam, wide, spec)
            self.assertTrue(any("只收美国的家宽" in p for p in probs), (rel, probs[:3]))
        c = yaml.safe_load(files["mihomo/mihomo-simple-profile.yaml"])
        del next(g for g in c["proxy-groups"] if g["name"] == name)["filter"]
        probs = verify.check_simple("mihomo", yaml.safe_dump(c, allow_unicode=True, sort_keys=False), spec)
        self.assertTrue(any("没有节点筛选" in p for p in probs), probs[:3])

    def test_mihomo_simple_groups_exclude_type(self):
        """使用者 2026-12-13 选的待决第 31 项 ②（docs/00）：FlClash（mihomo 简易版）直接用订阅的 10 个组在组上也写
        exclude-type: direct|dns|reject|rematch（FlClash“自定义配置”入口会丢订阅上那一层，组上这一层它保留）；
        别的组不写，冻结的完整版不写。组上这一层对写明的成员也生效，所以写明 DIRECT、REJECT 的组不能写。"""
        import dataclasses
        from generator import emit_mihomo
        from generator.groups import build_groups
        spec = simple_spec()
        want = ["国外默认", "PayPal·美国固定", "香港", "日本", "韩国", "台湾", "新加坡", "美国", "其他地区", "境外DNS"]
        value = "direct|dns|reject|rematch"
        line = f"    exclude-type: {value}\n"
        for n in ("mihomo-simple-profile.yaml", "mihomo-simple-core.yaml"):
            text = outputs()["mihomo/" + n]
            c = yaml.safe_load(text)
            self.assertCountEqual([g["name"] for g in c["proxy-groups"] if g.get("include-all-providers")], want, n)
            for g in c["proxy-groups"]:
                self.assertEqual(g.get("exclude-type"), value if g["name"] in want else None, (n, g["name"]))
            self.assertEqual(verify.check_simple("mihomo", text, spec), [], n)
            pg = text.index("\nproxy-groups:\n")
            head, tail = text[:pg], text[pg:]
            self.assertEqual(tail.count(line), 10, n)
            # 反例：少写一个、少一种类型、加了空格（mihomo 不去空格，dns 就排除不掉）；大小写不同照样认
            for bad in (tail.replace(line, "", 1), tail.replace(line, "    exclude-type: direct|dns|reject\n", 1),
                        tail.replace(line, "    exclude-type: direct| dns|reject|rematch\n", 1)):
                probs = verify.check_simple("mihomo", head + bad, spec)
                self.assertTrue(any("直接用订阅，应该在组上也写 exclude-type" in p for p in probs), (n, probs))
            self.assertEqual(verify.check_simple(
                "mihomo", head + tail.replace(line, "    exclude-type: DIRECT|Dns|REJECT|Rematch\n"), spec), [], n)
            # 不直接用订阅的组写了（Grok 还写明了 DIRECT）；拉订阅的组写明了 DIRECT
            c2 = yaml.safe_load(text)
            next(g for g in c2["proxy-groups"] if g["name"] == "Grok")["exclude-type"] = value
            probs = verify.check_simple("mihomo", yaml.safe_dump(c2, allow_unicode=True, sort_keys=False), spec)
            self.assertTrue(any("Grok 不直接用订阅" in p for p in probs), (n, probs))
            self.assertTrue(any("Grok 写明了" in p for p in probs), (n, probs))
            for extra in ("DIRECT", "REJECT"):
                c3 = yaml.safe_load(text)
                next(g for g in c3["proxy-groups"] if g["name"] == "国外默认")["proxies"].append(extra)
                probs = verify.check_simple("mihomo", yaml.safe_dump(c3, allow_unicode=True, sort_keys=False), spec)
                self.assertTrue(any("国外默认 写明了" in p and extra in p for p in probs), (n, extra, probs))
            # 用别的写法拉订阅、却没写
            for key in ("include-all", "include-all-proxies", "use"):
                c4 = yaml.safe_load(text)
                g = next(g for g in c4["proxy-groups"] if g["name"] == "OpenAI")
                g[key] = list(c4["proxy-providers"]) if key == "use" else True
                probs = verify.check_simple("mihomo", yaml.safe_dump(c4, allow_unicode=True, sort_keys=False), spec)
                self.assertTrue(any("组 OpenAI 直接用订阅" in p for p in probs), (n, key, probs))
        # 冻结的完整版不写
        for n in ("mihomo-profile.yaml", "mihomo-core.yaml"):
            c = yaml.safe_load(outputs()["mihomo/" + n])
            self.assertEqual([g["name"] for g in c["proxy-groups"] if "exclude-type" in g], [], n)
        # 生成器：拉订阅的组写明了 DIRECT、REJECT 时直接报错，不写出
        m = model_and_plan()[0]
        g = next(x for x in build_groups(m, emit_mihomo.MODES, "simple", foreign_dns=True) if x.name == "国外默认")
        self.assertEqual(emit_mihomo._group_dict(m, g, True).get("exclude-type"), value)
        self.assertNotIn("exclude-type", emit_mihomo._group_dict(m, g, False))
        for extra in ("DIRECT", "REJECT", "direct"):
            with self.assertRaises(ValueError) as cm:
                emit_mihomo._group_dict(m, dataclasses.replace(g, members=list(g.members) + [extra]), True)
            self.assertIn("又要按类型排除", str(cm.exception))


class RunChecksToolCoverage(unittest.TestCase):
    """run_checks.sh 里要下载官方程序、上游源码才跑的两个工具：交给 mihomo -t 的、对照上游源码字段名的，
    正好是公开产物里的全部 mihomo 配置。2026-12-18 定稿后全套检查查出：家宽版（2026-12-13 起）两个工具都漏了；
    平时的自动测试不跑这两个工具，没发现。"""

    def test_official_and_field_checks_cover_every_mihomo_output(self):
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_official
        import verify_with_upstream_source as vus
        want = sorted(r for r in build.PUBLIC_OUTPUTS if r.startswith("mihomo/") and r.endswith(".yaml"))
        self.assertIn("mihomo/mihomo-jiakuan-profile.yaml", want)
        self.assertEqual(sorted(check_official.MIHOMO_FILES), want, "tools/check_official.py 交给 mihomo -t 的")
        self.assertEqual(sorted(vus.MIHOMO_FILES), want, "tools/verify_with_upstream_source.py 对照字段名的")
        self.assertEqual(sorted(check_official.FLCLASH_FILES), sorted(r for r in build.PUBLIC_OUTPUTS if r.startswith("flclash/") and r.endswith(".js")), "FlClash 的扩展脚本")


if __name__ == "__main__":
    unittest.main()
