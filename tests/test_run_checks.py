"""tools/run_checks.sh 必须把失败传出来（审核 F08：以前测试失败时脚本仍返回 0）。
在临时副本里放一个只含一条测试的 tests/ 目录，分别让它通过和失败，看脚本的退出码。
另外：变异检查工具遇到认不出的参数时什么都不跑（2026-10-05：写错一个选项曾经让它把全部变异跑了起来）。"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from helpers import ROOT

PASSING = "import unittest\n\nclass T(unittest.TestCase):\n    def test_ok(self):\n        self.assertTrue(True)\n"
FAILING = "import unittest\n\nclass T(unittest.TestCase):\n    def test_fail(self):\n        self.assertTrue(False)\n"
# 这些环境变量会让脚本多跑可选的步骤（官方内核、上游源码、图标仓库……）；临时副本里没有那些工具，所以先去掉
SCRUB = ("MIHOMO_BIN", "SINGBOX_BIN", "SINGBOX112_BIN", "GEODATA_DIR", "MIHOMO_SRC", "SINGBOX_SRC", "DLC_SRC", "BM7_SRC",
         "SRS_DIR", "ICON_REPO", "FLCLASH097_CORE_BIN")


@unittest.skipUnless(shutil.which("bash"), "需要 bash")
class RunChecksExitCode(unittest.TestCase):
    def run_with(self, test_source):
        d = tempfile.mkdtemp()
        try:
            for name in ("source", "generator"):
                shutil.copytree(os.path.join(ROOT, name), os.path.join(d, name),
                                ignore=shutil.ignore_patterns("__pycache__"))
            shutil.copy(os.path.join(ROOT, "build.py"), d)
            os.makedirs(os.path.join(d, "tools"))
            for name in ("run_checks.sh", "run_tests.py"):
                shutil.copy(os.path.join(ROOT, "tools", name), os.path.join(d, "tools"))
            os.makedirs(os.path.join(d, "tests"))
            with open(os.path.join(d, "tests", "test_only.py"), "w", encoding="utf-8") as f:
                f.write(test_source)
            env = {k: v for k, v in os.environ.items() if k not in SCRUB}
            env["PYTHON"] = sys.executable        # 跑测试的同一个解释器（Windows 的虚拟环境里常常没有 python3）
            # 按字节收，再按 UTF-8 解、坏字节换成 U+FFFD：以前用 text=True，脚本的报错里有不完整的 UTF-8 时（macOS 的 Bash 3.2
            # 把 $name（ 读成变量名带半个汉字，GPT 审核 r22 第二份送审稿 A07），这里先抛 UnicodeDecodeError，看不到脚本本身的失败
            r = subprocess.run(["bash", os.path.join(d, "tools", "run_checks.sh")], cwd=d, env=env,
                               capture_output=True, timeout=300)
            out = (r.stdout + r.stderr).decode("utf-8", errors="replace")
            self.assertNotIn("\ufffd", out, f"脚本的输出里有不完整的 UTF-8（原始字节：{(r.stdout + r.stderr)[-400:]!r}）")
            with open(os.path.join(d, "docs", "evidence", "tests.log"), encoding="utf-8") as f:
                log = f.read()
            return r.returncode, out, log
        finally:
            shutil.rmtree(d)

    def test_failure_propagates(self):
        code, out, log = self.run_with(FAILING)
        self.assertNotEqual(code, 0, out)
        self.assertIn("退出码：1", log)
        self.assertIn("自动测试", out)

    def test_success_returns_zero(self):
        code, out, log = self.run_with(PASSING)
        self.assertEqual(code, 0, out)
        self.assertIn("退出码：0", log)


class RunTests(unittest.TestCase):
    """tools/run_tests.py：几个进程同时跑，结果要和一个进程从头跑到尾一样；有一份没跑、没跑完都不能算通过。"""
    def run_with(self, **files):
        with tempfile.TemporaryDirectory() as d:
            for name in ("tools", "tests"):
                os.makedirs(os.path.join(d, name))
            shutil.copy(os.path.join(ROOT, "tools", "run_tests.py"), os.path.join(d, "tools"))
            for name, text in files.items():
                with open(os.path.join(d, "tests", name + ".py"), "w", encoding="utf-8") as f:
                    f.write(text)
            r = subprocess.run([sys.executable, os.path.join(d, "tools", "run_tests.py"), "--jobs", "2"], capture_output=True, timeout=120)
            return r.returncode, r.stdout.decode("utf-8").splitlines()

    def test_all_pass(self):
        two = PASSING + "\n\nclass U(T):\n    pass\n"                    # 继承来的测试也要数到
        code, out = self.run_with(test_a=PASSING, test_home=two)
        self.assertEqual((code, re.sub(r"\d+ 秒", "N 秒", out[-1])), (0, "合计：3 份，3 项，N 秒，全部通过"))
        self.assertEqual([x for x in out if x.startswith("=")], [f"======== {x} ========" for x in ("test_home.T", "test_home.U", "test_a")])

    def test_problems_are_named(self):
        for text, why in ((FAILING, "test_b"), ("import no_such_module\n", "test_b"),
                          (PASSING.replace("self.assertTrue(True)", "import atexit, os; atexit.register(os._exit, 3)"), "test_b"),
                          (PASSING.replace("self.assertTrue(True)", "import os; os._exit(0)"), "test_b（应有 1 项，跑了 0 项）")):
            code, out = self.run_with(test_a=PASSING, test_b=text)
            self.assertEqual((code, out[-1].split("，", 3)[-1]), (1, "没有通过：" + why), text)
        self.assertEqual(self.run_with()[0], 1)


class ShellVariablesBeforeNonAscii(unittest.TestCase):
    def test_braced(self):
        """所有 .sh 里，变量后面紧跟中文标点、汉字时要写成 ${名字}（2026-12-06，GPT 审核 r22 第二份送审稿 A07）：macOS 自带的
        Bash 3.2 会把后面那个字的头一个字节算进变量名，set -u 下报“未绑定的变量”，报错里还带着半个汉字。"""
        bad = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [x for x in dirnames if x not in (".git", "__pycache__", "dist")]
            for fn in filenames:
                if fn.endswith(".sh"):
                    path = os.path.join(dirpath, fn)
                    with open(path, encoding="utf-8") as f:
                        for i, line in enumerate(f, 1):
                            if re.search(r"\$[A-Za-z_][A-Za-z0-9_]*[^\x00-\x7f]", line):
                                bad.append(f"{os.path.relpath(path, ROOT)}:{i}")
        self.assertEqual(bad, [])


class PortableShell(unittest.TestCase):
    def test_no_gnu_or_bash4_only_features(self):
        """.sh 在 macOS 自带的 Bash 3.2 和 BSD 工具上也要能跑（2026-12-06，GPT 审核 r22 第二份送审稿 A06 和同一类）：
        不用 realpath -m（macOS 的 realpath 不认 -m，验包脚本的工作目录因此成了空字符串）、mapfile / readarray、
        ${数组[-1]}（Bash 4 起才有）；删掉一项以后重新装数组时直接写 =("${数组[@]}")——删完可能是空的，Bash 3.2 在 set -u 下
        展开空数组报“未绑定的变量”（要写成 ${数组[@]+"${数组[@]}"}；run_checks.sh 去掉 ICU 那一项时就是这样）。注释行不算。
        setup_env.sh 例外：它开头先查系统，不是 Linux x86_64 就退出，后面才用 realpath -m。"""
        pat = re.compile(r"realpath\s+-m|\bmapfile\b|\breadarray\b|\$\{[A-Za-z_][A-Za-z0-9_]*\[-[0-9]+\]\}"
                         r'|=\("\$\{[A-Za-z_][A-Za-z0-9_]*\[@\]\}"\)')
        bad = []
        for dirpath, dirnames, filenames in os.walk(ROOT):
            dirnames[:] = [x for x in dirnames if x not in (".git", "__pycache__", "dist")]
            for fn in filenames:
                path = os.path.join(dirpath, fn)
                if not fn.endswith(".sh") or os.path.relpath(path, ROOT) == os.path.join("handoff", "setup_env.sh"):
                    continue
                with open(path, encoding="utf-8") as f:
                    for i, line in enumerate(f, 1):
                        if not line.lstrip().startswith("#") and pat.search(line):
                            bad.append(f"{os.path.relpath(path, ROOT)}:{i}")
        self.assertEqual(bad, [])


class OptionalStepsAreListed(unittest.TestCase):
    def test_every_optional_variable_is_scrubbed_here(self):
        """脚本里每个“给了才跑”的环境变量都要列在 SCRUB 里：漏了的话，带着那个变量跑全套检查时，
        上面两项测试的临时副本会去跑一个副本里没有的工具，然后莫名其妙地失败。"""
        with open(os.path.join(ROOT, "tools", "run_checks.sh"), encoding="utf-8") as f:
            script = f.read()
        gates = set(re.findall(r'\[ -n "\$\{([A-Z0-9_]+):-\}" \]', script))
        origins = {v for v in gates if v.endswith("_ORIGIN")}        # 只是写进日志的说明文字，不决定跑不跑
        self.assertIn("ICON_REPO", gates)
        self.assertEqual(sorted(gates - origins - set(SCRUB)), [])


class MutationToolArguments(unittest.TestCase):
    def run_tool(self, *args):
        return subprocess.run([sys.executable, os.path.join(ROOT, "tools", "check_mutations.py"), *args],
                              capture_output=True, text=True, encoding="utf-8", timeout=60)

    def test_unknown_arguments_run_nothing(self):
        for args, words in ((["--hlep"], "认不出的参数"), (["M999"], "认不出的参数"), (["M1", "--all"], "认不出的参数"),
                            (["M1", "--jobs"], "--jobs"), (["M1", "--jobs", "0"], "--jobs"), (["--jobs", "M1"], "--jobs")):
            r = self.run_tool(*args)
            self.assertEqual(r.returncode, 2, args)
            self.assertIn(words, r.stderr, args)
            self.assertEqual(r.stdout, "", f"{args}：不该开始跑任何变异")
        r = self.run_tool("--help")
        self.assertEqual(r.returncode, 0)
        self.assertIn("--check-edits", r.stdout)
        self.assertNotIn("[发现]", r.stdout)


class MutationJudge(unittest.TestCase):
    """GPT 审核 r22 送审稿 R22-F16：“发现”要看失败项自己。以前在全部输出里找预设的字：别的测试失败、通过的测试恰好打印了
    这几个字也算；预设的测试名是另一个测试名的开头也算。"""

    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_mutations_for_test", os.path.join(ROOT, "tools", "check_mutations.py"))
        cls.mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.mod)

    @staticmethod
    def output(failures, printed=""):
        sep = "=" * 70
        body = "".join(f"{sep}\nFAIL: {m} ({c})\n{'-' * 70}\nTraceback (most recent call last):\nAssertionError: {msg}\n\n"
                       for m, c, msg in failures)
        return printed + body + "-" * 70 + "\nRan 9 tests in 1.000s\n\nFAILED (failures=%d)\n" % len(failures)

    def test_expected_text_must_be_in_a_failure_of_its_own(self):
        out = self.output([("test_other", "test_x.X.test_other", "数量不对")], printed="国外默认\n")
        self.assertFalse(self.mod.judge(out, 1, "国外默认")[0], "预设的字只出现在通过的测试打印的内容里")
        out = self.output([("test_fallback", "test_strict.S.test_fallback", "兜底应交给 国外默认")])
        self.assertTrue(self.mod.judge(out, 1, "国外默认")[0])

    def test_expected_test_name_must_match_exactly(self):
        out = self.output([("test_generated_outputs_pass_the_structure_check",
                            "test_stash.S.test_generated_outputs_pass_the_structure_check", "x")])
        self.assertFalse(self.mod.judge(out, 1, "test_generated_outputs_pass")[0], "只是名字开头相同")
        out = self.output([("test_generated_outputs_pass", "test_simple.Verifier.test_generated_outputs_pass", "x")])
        self.assertTrue(self.mod.judge(out, 1, "test_generated_outputs_pass")[0])
        self.assertTrue(self.mod.judge(out, 1, "test_simple.Verifier.test_generated_outputs_pass")[0])
        self.assertFalse(self.mod.judge(out, 1, "test_strict.StrictOutputs.test_generated_outputs_pass")[0])

    def test_expected_test_and_text_together(self):
        """预设写成（测试名, 一句话）：那一项失败，而且它自己的那一段里有这句话。"""
        out = self.output([("test_a", "test_x.X.test_a", "Claude 组里有香港"), ("test_b", "test_x.X.test_b", "数量不对")])
        self.assertTrue(self.mod.judge(out, 1, ("test_a", "香港"))[0])
        self.assertTrue(self.mod.judge(out, 1, ("X.test_a", "香港"))[0])
        self.assertFalse(self.mod.judge(out, 1, ("test_b", "香港"))[0], "这句话在别的失败项里")
        self.assertFalse(self.mod.judge(out, 1, ("test_c", "香港"))[0])
        me = "test_run_checks.MutationJudge.test_expected_test_and_text_together"
        self.assertEqual(self.mod.deciding_tests((me.split(".")[-1], "香港")), [me])

    def test_only_the_tests_that_can_tell(self):
        """缺省只跑说得出预设那句话的测试（2026-12-22：整套一遍要 40 分钟）。每一类的预设都要找得到对应的测试：
        找不到的会跑整套；写成“类.方法”“模块.类.方法”而没有那一项的，是预设写错了、或者测试改了名字。"""
        tell = self.mod.deciding_tests
        me = "test_run_checks.MutationJudge.test_only_the_tests_that_can_tell"
        self.assertEqual([tell(x) for x in (me, me.split(".", 1)[1], "test_only_the_tests_that_can_tell")], [[me]] * 3)
        self.assertEqual(tell("accounts.spacex" + ".ai"), ["test_routing"])                   # 只写在 cases.yaml 里的主机（在这里也不能连着写）
        self.assertIsNone(tell(None))
        self.assertIsNone(tell("test_no_" + "such_test"))
        whole = [c[0].split()[0] for c in self.mod.cases if len(c) < 4 and tell(c[2]) is None]
        self.assertEqual(whole, [])

    def test_every_replace_must_hit(self):
        """一个变异里每一处 .replace() 都要命中（另一个 AI 的 F-T5：M46、M52 各有一处找的是旧代码，整体有改动就算“生效”）。"""
        import tempfile
        d = tempfile.mkdtemp()
        try:
            with open(os.path.join(d, "a.txt"), "w", encoding="utf-8") as f:
                f.write("alpha beta\n")
            self.mod.apply_edits("ok", [("a.txt", lambda s: s.replace("alpha", "A", 1).replace("beta", "B", 1))], d)
            with self.assertRaises(AssertionError) as cm:
                self.mod.apply_edits("half", [("a.txt", lambda s: s.replace("A", "a", 1).replace("gamma", "G", 1))], d)
            self.assertIn("1 处 .replace() 没有命中", str(cm.exception))
            # 找的那一行落在更深的缩进里，是别处同样的一行（2026-12-22：M352、M404 就改错了地方，要改的没动）
            with open(os.path.join(d, "c.txt"), "w", encoding="utf-8") as f:
                f.write("        if x:\n    if x:\n")
            with self.assertRaises(AssertionError) as cm:
                self.mod.apply_edits("deeper", [("c.txt", lambda s: s.replace("    if x:\n", "    if y:\n", 1))], d)
            self.assertIn("1 处 .replace() 没有命中", str(cm.exception))
            self.mod.apply_edits("exact", [("c.txt", lambda s: s.replace("\n    if x:\n", "\n    if y:\n", 1))], d)
            # 改完连语法都不对的不算（2026-12-22：M138 就是这样，测试连程序都读不进来，以前几轮看不出来）
            with open(os.path.join(d, "b.py"), "w", encoding="utf-8") as f:
                f.write("if x:\n    a()\n    b()\n")
            with self.assertRaises(AssertionError) as cm:
                self.mod.apply_edits("syntax", [("b.py", lambda s: s.replace("if x:\n", "", 1))], d)
            self.assertIn("语法错误", str(cm.exception))
            self.mod.apply_edits("syntax ok", [("b.py", lambda s: s.replace("\n    b()", "", 1))], d)
        finally:
            shutil.rmtree(d)

    def test_replace_in_this_file_must_hit_the_code(self):
        """改 tools/check_mutations.py 的变异，旧代码只在变异清单里出现（就是变异自己的定义）时，算没有命中。
        第 34 轮自查：第 33 轮改写了判定函数，M268、M269 找的旧代码已经不在了，.replace() 改到的是清单里它们自己那一行，
        “每一处都命中”照样成立，被测代码却没变，试跑判成没发现。"""
        import tempfile
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "tools"))
            body = "x = 1\n\ncases = [\n    ('M1', 'x = 2'),\n]\n"
            for rel in ("tools/check_mutations.py", "tools/other.py"):
                with open(os.path.join(d, rel), "w", encoding="utf-8") as f:
                    f.write(body)
            self.mod.apply_edits("code", [("tools/check_mutations.py", lambda s: s.replace("x = 1", "x = 9", 1))], d)
            with self.assertRaises(AssertionError) as cm:
                self.mod.apply_edits("self", [("tools/check_mutations.py", lambda s: s.replace("x = 2", "x = 3", 1))], d)
            self.assertIn("1 处 .replace() 没有命中", str(cm.exception))
            # 别的文件不受这条限制：清单的写法只在本文件里有意义
            self.mod.apply_edits("other", [("tools/other.py", lambda s: s.replace("x = 2", "x = 3", 1))], d)
        finally:
            shutil.rmtree(d)

    def test_python_310_failure_lines(self):
        """Python 3.10 的失败行括号里只有“模块.类”（3.11 起是“模块.类.方法”）。以前预设“模块.类.方法”的变异（M177、M185）
        在 3.10 上判成没发现（另一个 AI 的 F-T4，2026-12-06 改）。"""
        out = self.output([("test_generated_outputs_pass", "test_simple.Verifier", "x")])
        self.assertTrue(self.mod.judge(out, 1, "test_simple.Verifier.test_generated_outputs_pass")[0])
        self.assertTrue(self.mod.judge(out, 1, "test_generated_outputs_pass")[0])
        self.assertFalse(self.mod.judge(out, 1, "test_strict.StrictOutputs.test_generated_outputs_pass")[0])
        self.assertEqual(list(self.mod.failure_sections(out)),
                         [("test_generated_outputs_pass", "test_simple.Verifier.test_generated_outputs_pass")])

    def test_assertion_failures_and_errors_are_told_apart(self):
        """第 33 轮 F17：对上预设信息的那项是断言失败（FAIL）还是出错（ERROR）分开报。第 34 轮 D6-14 起只有出错的不算发现，
        列为待核、要人工看（一次普通的环境报错也会让预设的那项 ERROR）。"""
        sep = "=" * 70
        out = (f"{sep}\nERROR: test_a (test_x.X.test_a)\n{'-' * 70}\nTraceback (most recent call last):\nKeyError: 'k'\n\n"
               f"{sep}\nFAIL: test_b (test_x.X.test_b)\n{'-' * 70}\nTraceback (most recent call last):\nAssertionError: 数量不对\n\n"
               + "-" * 70 + "\nRan 9 tests in 1.000s\n\nFAILED (failures=1, errors=1)\n")
        self.assertEqual(self.mod.judge(out, 1, "test_a")[4], "报错")
        self.assertEqual(self.mod.judge(out, 1, "test_b")[4], "断言失败")
        self.assertEqual(self.mod.judge(out, 1, "数量不对")[4], "断言失败")
        self.assertEqual(self.mod.judge(out, 1, None)[4], "断言失败", "没有预设时有一项断言失败就算")
        self.assertIsNone(self.mod.judge(out, 1, "test_c")[4])
        # 第 34 轮 D6-14：只有报错的不算发现（待核）；以前算发现、单独列出
        self.assertFalse(self.mod.judge(out, 1, "test_a")[0], "只有报错不算发现（待核）")
        self.assertTrue(self.mod.judge(out, 1, "test_b")[0])
        self.assertEqual(self.mod.failure_kinds(out), {("test_a", "test_x.X.test_a"): {"ERROR"}, ("test_b", "test_x.X.test_b"): {"FAIL"}})

    def test_unfinished_or_empty_runs_are_not_caught(self):
        self.assertFalse(self.mod.judge("Traceback (most recent call last):\nImportError: x\n", 1, None)[0])
        self.assertFalse(self.mod.judge("-" * 70 + "\nRan 9 tests in 1.000s\n\nOK\n", 0, None)[0])


@unittest.skipUnless(shutil.which("git"), "需要 git")
class PackIsAtomic(unittest.TestCase):
    def test_failed_pack_keeps_old_zip_and_leaves_no_part_file(self):
        """10 处小修改第 8 处（2026-12-08，对比另一个 AI 的重写版时发现）：handoff/release/pack.py 以前先删掉同名的旧包、再直接往
        最终的名字里写，中途出错就留下一个看起来正常、其实缺文件的包。现在先写同一目录的临时文件，写完再一步换上。
        在临时 Git 仓库里打包：写到第二个文件时让读取出错——旧包原样还在、临时文件删掉了；不出错时新包换上、也没有临时文件。"""
        import importlib.util
        spec = importlib.util.spec_from_file_location("pack_under_test", os.path.join(ROOT, "handoff", "release", "pack.py"))
        pack = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(pack)
        repo, outdir = tempfile.mkdtemp(), tempfile.mkdtemp()
        try:
            for rel in pack.MUST:
                os.makedirs(os.path.dirname(os.path.join(repo, rel)) or repo, exist_ok=True)
                with open(os.path.join(repo, rel), "w", encoding="utf-8") as f:
                    f.write("# 测试\n")              # 不能写文件名：.gitignore 里写上自己的名字就把自己忽略了
            g = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]
            subprocess.run(["git", "init", "-q", repo], check=True, capture_output=True)
            subprocess.run(g + ["add", "-A"], check=True, capture_output=True)
            subprocess.run(g + ["commit", "-q", "-m", "x"], check=True, capture_output=True)
            out = os.path.join(outdir, "pkg.zip")
            with open(out, "wb") as f:
                f.write(b"OLD")
            real_blob, calls = pack.blob, []

            def failing_blob(root, obj):
                calls.append(obj)
                if len(calls) == 2:
                    raise OSError("模拟写到一半出错")
                return real_blob(root, obj)
            pack.blob = failing_blob
            try:
                with self.assertRaises(OSError), contextlib.redirect_stdout(io.StringIO()):
                    pack.main([out, "--root", repo])
            finally:
                pack.blob = real_blob
            with open(out, "rb") as f:
                self.assertEqual(f.read(), b"OLD", "出错时旧包要原样留着")
            self.assertEqual(sorted(os.listdir(outdir)), ["pkg.zip"], "临时文件要删掉")
            with contextlib.redirect_stdout(io.StringIO()):
                pack.main([out, "--root", repo])
            self.assertEqual(sorted(os.listdir(outdir)), ["pkg.zip"])
            with zipfile.ZipFile(out) as z:
                self.assertIn("proxy-rules/README.md", z.namelist())
        finally:
            shutil.rmtree(repo)
            shutil.rmtree(outdir)


class VerifyPackageScan(unittest.TestCase):
    def test_scan_hits_show_file_and_line_only(self):
        """第 28 轮审核第一部分第 3 条：验包的凭据扫描以前把扫中的整行打出来——扫中的可能就是凭据，打到终端、日志里又泄露一次。
        现在只列“文件:行号”。从 verify_package.sh 里取出 fail、scan 两个函数，在临时目录里单独跑（整个验包脚本的好包、坏包由
        handoff/release/selftest_package.py 管）。"""
        with open(os.path.join(ROOT, "handoff", "release", "verify_package.sh"), encoding="utf-8") as f:
            text = f.read()
        fail = re.search(r"^fail\(\) \{.*\}$", text, re.M).group(0)
        scan = re.search(r"^scan\(\) \{.*?^\}$", text, re.M | re.S).group(0)
        secret = "gh" + "p_" + "Z9y8X7w6" * 5
        d = tempfile.mkdtemp()
        try:
            os.makedirs(os.path.join(d, "proxy-rules", "docs"))
            with open(os.path.join(d, "proxy-rules", "docs", "x.md"), "w", encoding="utf-8") as f:
                f.write(f"第一行\ntoken {secret}\n")
            script = (f"set -u\nFAILED=()\n{fail}\n{scan}\ncd {d!r} || exit 2\n"
                      "scan \"令牌\" '' -rIn -E 'gh[pousr]_[A-Za-z0-9]{20,}' proxy-rules\n"
                      "scan \"没有命中\" '' -rIn -E 'NOTHING-MATCHES-[0-9]{40}' proxy-rules\n"
                      'echo "失败数 ${#FAILED[@]}"\n')
            p = subprocess.run(["bash", "-c", script], capture_output=True, text=True, timeout=60)
        finally:
            shutil.rmtree(d)
        self.assertNotIn(secret, p.stdout + p.stderr)
        self.assertIn("proxy-rules/docs/x.md:2\n", p.stdout)
        self.assertIn("不通过：扫描有命中：令牌", p.stdout)
        self.assertIn("失败数 1", p.stdout, "没有命中的那一项不算失败")


if __name__ == "__main__":
    unittest.main()
