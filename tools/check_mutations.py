#!/usr/bin/env python3
"""变异检查：在项目副本里逐一注入与各轮改动相关的错误，确认测试能发现。

每个变异在临时目录的独立副本里进行，不改动项目本身。副本不含 dist/，这样“产物与统一源一致”那项检查不会
替语义测试把错误兜住（副本里那一项会显示为 skipped）。
用法：python3 tools/check_mutations.py [--jobs N] [M1 M2 …]   不带编号时跑全部；--jobs：同时跑几个（缺省 1，一个占一个核、约 400 MB 内存）
      python3 tools/check_mutations.py --all-tests …  每个变异都跑整套测试（测试一遍约 40 分钟；缺省只跑说得出预设那句话的测试，见 deciding_tests）
      python3 tools/check_mutations.py --check-edits  只确认每个变异的改动还能套到当前代码上（不跑测试，几秒钟）
      python3 tools/check_mutations.py --help         显示这段说明
      放到后台跑、记下开始时间和代码状态：handoff/release/run_mutations.sh
退出码：有变异没被发现、或者测试没有正常结束（超时）时为 1。超时不算“被发现”：测试卡住和测试报错是两回事。
“发现”要三样都有（2026-11-18 起）：unittest 正常跑完、汇总是 FAILED（有 failures 或 errors）、失败列表不空；
变异预设了由哪项测试或哪句断言发现时，输出里还要有它。以前只看返回值不为 0。
2026-12-12（第 34 轮 D6-14）起还要是断言失败（FAIL）：对上预设的那项只有出错（ERROR）的不算发现，列为待核。
跑变异之前先在没改动的副本上跑一遍全部测试（基线），不通过就不往下跑（退出码 1）：基线有失败时，每一类都会“看到失败”
（2026-11-18 第二份全项目复核 C9）。--skip-baseline 跳过它，只给已经确认过基线的试跑用。
认不出的参数（写错的选项、不存在的编号）为 2，什么都不跑。

有一个变异（M45，回溯失控）只跑专门针对它的那一项测试：这种错误会让别的用到正则的测试卡住而不是报错，
专门的那项测试把匹配放在子进程里并带超时，所以能正常报出来（需要等它的 5 分钟超时）。
"""
import ast, functools, glob, os, re, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

SRC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TIMEOUT = 1800          # 一个变异最多等这么多秒
CODE_END = "\ncases = [\n"   # 本文件里变异清单的开头


class _Tracked(str):
    """记下每一次没有命中的 .replace()（2026-12-06，另一个 AI 的 F-T5、GPT 复核：M46、M52 各有一处 .replace() 找的是旧代码、
    没有生效，以前只看文件整体变没变，查不出来）。.replace() 返回的仍是 _Tracked，链式调用每一处都记；re.sub 等返回普通的 str，
    之后的 .replace() 就不记了（现在的变异里没有这种写法）。
    找的旧代码以空格开头、却落在更深的缩进里的，也算没有命中（2026-12-22：M138、M352、M404 改到了别处同样的一行，要改的地方没动）。"""
    misses = None
    code_end = None     # 改的是本文件时，要在这段文字之前（变异清单以前的代码里）找到 old，见 apply_edits

    def replace(self, old, new, count=-1):
        out = _Tracked(str.replace(self, old, new, count))
        out.misses, out.code_end = self.misses, self.code_end
        if count != 0 and self.misses is not None:
            i = self.find(old)
            deeper = i > 0 and old[0] == " " == self[i - 1]
            if i < 0 or (self.code_end and i > self.find(self.code_end)) or deeper:
                self.misses.append(old)
        return out


def apply_edits(name, edits, dst):
    for rel, fn in edits:
        p = os.path.join(dst, rel)
        with open(p, encoding="utf-8") as f:
            s = f.read()
        t = _Tracked(s)
        t.misses = []
        # 改本文件的变异，要找的旧代码在下面的变异清单里也原样出现（就是那个变异自己的定义）：被测代码改了写法以后，
        # .replace() 会改到清单里那一行，看起来“命中了”，被测代码却没变（第 34 轮自查：M268、M269 从第 33 轮起就是这样）
        t.code_end = CODE_END if rel == "tools/check_mutations.py" else None
        s2 = str(fn(t))
        assert s2 != s, f"{name}: 变异没有生效 {rel}"
        assert not t.misses, f"{name}: {rel} 里有 {len(t.misses)} 处 .replace() 没有命中：{[x[:60] for x in t.misses]}"
        if rel.endswith(".py"):
            # 改完连语法都不对的，跑出来的失败和要查的那件事没关系（2026-12-22：M138 改掉缩进里的一行，程序读都读不进来）
            try:
                ast.parse(s2)
            except SyntaxError as e:
                raise AssertionError(f"{name}: {rel} 改完以后有语法错误：{e}") from None
        with open(p, "w", encoding="utf-8") as f:
            f.write(s2)


def failure_sections(out: str) -> dict:
    """unittest 输出里每一项失败（FAIL / ERROR）自己的那一段：{(方法名, 括号里的编号): 那一段的文字}。
    一段从“FAIL: 方法名 (编号)”那一行开始，到下一条“=====”分隔线、或者“-----”加“Ran N tests”的汇总为止；
    测试自己打印到标准输出的字不在任何一段里。"""
    sections = {}
    for m in re.finditer(r"^(?:FAIL|ERROR): (\w+) \(([\w.]+)\).*?(?=^={20,}$|^-{20,}\nRan \d+ tests? in |\Z)", out, re.M | re.S):
        method, ident = m.group(1), m.group(2)
        # Python 3.10 的括号里只有“模块.类”（3.11 起是“模块.类.方法”）：补上方法名，两种写法得到同一个编号
        # （2026-12-06，另一个 AI 的 F-T4：以前在 3.10 上把预设“模块.类.方法”的变异判成没发现）
        if not ident.endswith("." + method):
            ident = ident + "." + method
        key = (method, ident)
        sections[key] = sections.get(key, "") + m.group(0)
    return sections


def failure_kinds(out: str) -> dict:
    """每一项失败是断言失败（FAIL）还是测试里出了没料到的错（ERROR）：{(方法名, 编号): {"FAIL", "ERROR"} 的子集}。"""
    kinds = {}
    for m in re.finditer(r"^(FAIL|ERROR): (\w+) \(([\w.]+)\)", out, re.M):
        kind, method, ident = m.groups()
        if not ident.endswith("." + method):
            ident = ident + "." + method
        kinds.setdefault((method, ident), set()).add(kind)
    return kinds


def expected_test_and_text(expect):
    """预设的写法：测试名（前面可以带类、文件）；一句话；（测试名, 一句话）两样都要。返回（测试名, 一句话），没写的是空的。"""
    if isinstance(expect, tuple):
        return expect
    return (expect, "") if re.fullmatch(r"(?:\w+\.)*test_\w+", expect or "") else ("", expect or "")


def judge(out: str, returncode: int, expect=None):
    """这个变异算不算“发现”（2026-11-18 起的口径，GPT 审核 r22 送审稿 R22-F16 又收紧）：unittest 要正常跑完、汇总是 FAILED、
    失败项不空；变异写了预设的信息时（expected_test_and_text）——写了测试名就要有一项失败的名字和它完全相同（写了类、文件的也要相同）；
    写了一句话，就要出现在那一项（没写测试名就是某一项）失败自己的那一段（测试名、说明、断言信息）里。
    以前在全部输出里找子串：别的测试失败、某项通过的测试恰好打印了这几个字，也算发现；预设的名字是别的测试名字的开头，也算。
    返回 (发现, 失败项 [(方法名, 编号)], 预设的信息对上了, unittest 正常跑完, 怎么发现的)。
    怎么发现的（第 33 轮 F17）：对上预设信息的失败项里有断言失败（FAIL）时是“断言失败”；只有出错（ERROR）时是“报错”——
    测试本身没走到断言，可能是被测代码抛了异常，也可能是环境问题，要人工看一眼；都没有时是 None。
    第 34 轮 D6-14 起只有“断言失败”算发现：只有报错的不算（发现为假、怎么发现的是“报错”），汇总时列为待核。
    第 33 轮是单列、仍算发现；再以前两种都算“发现”、输出里也不分。"""
    finished = bool(re.search(r"^Ran \d+ tests? in ", out, re.M)) and \
        bool(re.search(r"^FAILED \((?:failures|errors)=\d+", out, re.M))
    sections = failure_sections(out)
    failing = sorted(sections)
    test, text = expected_test_and_text(expect)
    hit = [k for k, section in sections.items() if ("." + k[1]).endswith("." + test if test else "") and text in section]
    expected = bool(hit)
    looks_caught = returncode != 0 and finished and bool(failing) and expected
    kinds = failure_kinds(out)
    via = None
    if looks_caught:
        via = "断言失败" if any("FAIL" in kinds.get(k, ()) for k in hit) else "报错"
    # 一次普通的环境报错（OSError 之类）也会让预设的那项 ERROR：不能当成指定的保护起了作用（第 34 轮 D6-14）
    return via == "断言失败", failing, expected, finished, via


@functools.lru_cache(maxsize=1)
def _tests_here():
    """（{模块.类.方法: 那个测试的源码}，{模块: 整个文件}）。"""
    tests, files = {}, {}
    for p in sorted(glob.glob(os.path.join(SRC, "tests", "test_*.py"))):
        with open(p, encoding="utf-8") as f:
            text = f.read()
        mod, lines = os.path.basename(p)[:-3], text.splitlines()
        files[mod] = text
        for node in ast.parse(text).body:
            if isinstance(node, ast.ClassDef):
                for fn in node.body:
                    if isinstance(fn, ast.FunctionDef) and fn.name.startswith("test"):
                        tests[f"{mod}.{node.name}.{fn.name}"] = "\n".join(lines[fn.lineno - 1:fn.end_lineno])
    return tests, files


DATA_TESTS = {"cases.yaml": "test_routing", "node_names.yaml": "test_regions"}


def deciding_tests(expect):
    """预设的那句话由哪几项测试说得出来：缺省只跑它们（2026-12-22 起）。“发现”本来就只看预设的那一项有没有断言失败（judge），
    别的测试跑不跑不改变结论；整套测试已经要 40 分钟一遍，每个变异都跑整套，全部跑完要好几天。
      预设写了测试名（前面可以带类、文件）：就是那一项；是一句话：源码里写着它的测试；没有时，它在哪个数据文件里（例如 cases.yaml 里的
    主机），就跑逐条核对那个文件的测试（DATA_TESTS）。都找不到、或者没写预设：返回 None，跑整套。"""
    if not expect:
        return None
    tests = _tests_here()[0]
    test, text = expected_test_and_text(expect)
    if test:
        return [t for t in tests if ("." + t).endswith("." + test)] or None
    hit = [t for t, code in tests.items() if text in code]
    if hit:
        return hit
    for name, mod in DATA_TESTS.items():
        with open(os.path.join(SRC, "tests", name), encoding="utf-8") as f:
            if text in f.read():
                hit.append(mod)
    return list(dict.fromkeys(hit)) or None


ONLY_ERROR = []      # 预设的那项只有报错（ERROR）、没有断言失败的变异编号：不算发现，最后汇总时列为待核（第 34 轮 D6-14）


def copy_project(dst):
    # 不复制 .git（没有测试用到它，还慢）和私密输入 source/local.yaml（F-T5；测试本来就不该读它）
    shutil.copytree(SRC, dst, ignore=shutil.ignore_patterns("__pycache__", "dist", ".git", "local.yaml"))


def run_baseline(jobs):
    """不改代码，把全部测试跑一遍（tools/run_tests.py）。返回是不是全部通过。"""
    tmp = tempfile.mkdtemp(prefix="mut-")
    dst = os.path.join(tmp, "p")
    copy_project(dst)
    try:
        r = subprocess.run([sys.executable, os.path.join(dst, "tools", "run_tests.py"), "--jobs", str(jobs)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print(f"[{'没有通过' if r.returncode else '通过'}] 基线（不改动任何代码）：{(r.stdout.strip() or r.stderr.strip()).splitlines()[-1]}", flush=True)
    return r.returncode == 0


def run_case(name, edits, expect_in_output=None, tests=None):
    """tests：只跑这几项测试（unittest 的写法，如 test_regions.Portability.test_x，或者整个文件 test_routing）；缺省跑全部。"""
    tmp = tempfile.mkdtemp(prefix="mut-")
    dst = os.path.join(tmp, "p")
    copy_project(dst)
    try:
        apply_edits(name, edits, dst)
        if tests:
            cmd, cwd = [sys.executable, "-m", "unittest"] + list(tests), os.path.join(dst, "tests")
        else:
            cmd, cwd = [sys.executable, "-m", "unittest", "discover", "-s", "tests"], dst
        try:
            r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                               timeout=TIMEOUT)
        except subprocess.TimeoutExpired:
            print(f"[超时] {name}：{TIMEOUT} 秒内测试没有结束（不算被发现）", flush=True)
            return False
        out = r.stdout + r.stderr
        last = [l for l in out.splitlines() if l.startswith(("FAILED", "OK", "Ran "))]
        caught, failing, expected, finished, via = judge(out, r.returncode, expect_in_output)
        some = [t.split(".")[-1] for t in tests or []]
        extra = "（只跑了 " + "、".join(some[:3]) + (f" 等 {len(some)} 项" if len(some) > 3 else "") + "）" if some else ""
        if expect_in_output:
            extra += "；失败项里有预设的信息" if expected else f"；失败项里没有预设的信息（{expect_in_output}）"
        if r.returncode != 0 and not caught:
            extra += "；不算发现：" + ("测试没有正常跑完（没有 unittest 的 FAILED 汇总）" if not finished else
                                    "失败列表是空的" if not failing else
                                    "预设的那项只有报错（ERROR）、没有断言失败，待人工核对是不是环境问题" if via == "报错" else
                                    "预设的测试没有失败")
        tag = "发现" if caught else ("待核·只有报错" if via == "报错" else "未发现")
        print(f"[{tag}] {name}：{' / '.join(last) or '（没有 unittest 的汇总行）'}；"
              f"失败项 {[f'{c.split(chr(46))[-1]}.{t}' for t, c in failing]}{extra}", flush=True)
        if via == "报错":
            ONLY_ERROR.append(name.split()[0])
        return caught
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def move_apple_ai_after_apple(s):
    m = re.search(r"(  # ---------- Apple AI.*?\n)(  - id: apple_media\n)", s, re.S)
    block = m.group(1)
    s = s.replace(block, "", 1)
    i = s.index("  - id: google\n")
    return s[:i] + block + "\n" + s[i:]


def drop_service(sid):
    """从服务文件里删掉一个服务：从它的 “- id:” 行（连同紧挨着的上方注释）到下一个服务或分节注释之前。"""
    def fn(s):
        lines = s.split("\n")
        i = lines.index(f"  - id: {sid}")
        a = i
        while a > 0 and lines[a - 1].startswith("  #"):
            a -= 1
        b = i + 1
        while b < len(lines) and not lines[b].startswith(("  - id: ", "  # ")):
            b += 1
        return "\n".join(lines[:a] + lines[b:])
    return fn


def drop_loon_domain_list(s):
    return re.sub(r'    - \{url: "[^"\n]*AdvertisingLite_Domain\.list",\n(?:       .*\n)*?       source: [^\n]*\}\n', "", s, count=1)


def add_whole_ms_rule(s):
    """r8 里有过、r9 按用户决定删掉的那条：只写进 mihomo 的 DOMAIN-SUFFIX,ms → 国外默认。"""
    return s.rstrip("\n") + """

  - id: whole_ms
    group: 国外默认
    title: 变异检查用：整段 .ms
    clients: [mihomo]
    rules:
      - {suffix: ms, ev: maintainer, note: 变异检查用}
"""


def append_case_without_snapshot(s):
    return s.replace("cases:\n", "cases:\n  - {host: brand-new-host.example.org, expect: 国外默认, why: 变异检查用}\n", 1)


cases = [
    ("M1 Apple AI 服务挪到 Apple 之后（书写位置）", [("source/services/bigtech.yaml", move_apple_ai_after_apple)], "书写顺序"),
    ("M2 国内常用网站也写进 Loon / QX", [("source/services/misc.yaml", lambda s: s.replace("    clients: [mihomo, singbox, stash]\n", "", 1))], "ad.12306.cn"),
    ("M3 删掉一条 Apple AI 规则（smoot.apple.com）", [("source/services/bigtech.yaml", lambda s: re.sub(r"      - \{suffix: smoot\.apple\.com,[^\n]*\n", "", s, count=1))], "Apple AI 规则必须与上面的清单一致"),
    ("M4 从 Apple 组删掉 apple-dns.net", [("source/services/bigtech.yaml", lambda s: s.replace("      - {suffix: apple-dns.net, ev: dlc}\n", "", 1))], "apple-dns.net"),
    ("M5 Apple AI 默认又改回美国（2026-12-06 使用者定的是默认国内直连）", [("source/groups.yaml", lambda s: s.replace(
        "{name: Apple AI,  category: AI, default: 国内直连, options: [美国,", "{name: Apple AI,  category: AI, default: 美国, options: [国内直连,", 1))], ("LoonDomesticIsDirect.test_domestic_group_is_kept_for_apple", "Apple AI")),
    # M6、M9、M31：现在源校验会先拦下来（整个不生成）。连那一条校验一起关掉，才看得出后面的测试抓不抓得到（2026-12-22）
    ("M6 恢复关键词规则 siri（源校验里那一条也关掉）", [
        ("generator/model.py", lambda s: s.replace('            if r.kind == "keyword":\n                errors', '            if False:\n                errors', 1)),
        ("source/services/bigtech.yaml", lambda s: s.replace("      - {suffix: siri.com, ev: dlc,", "      - {keyword: siri, ev: apple-ai-req, note: x}\n      - {suffix: siri.com, ev: dlc,", 1))], "test_apple_ai_before_apple"),
    ("M7 sora.com 放回 OpenAI", [("source/services/ai.yaml", lambda s: s.replace("    rules:\n", "    rules:\n      - {suffix: sora.com, ev: maintainer, note: x}\n", 1))], "sora.com"),
    ("M8 Grok 组去掉 spacex.ai 登录域", [("source/services/ai.yaml", lambda s: re.sub(r"      - \{suffix: spacex\.ai,[^\n]*\n", "", s, count=1))], "accounts.spacex.ai"),
    ("M9 azure.com 放回 Microsoft（源校验里那一条也关掉）", [
        ("generator/model.py", lambda s: s.replace('            if r.kind == "suffix" and r.value in BANNED_SHARED_SUFFIXES:', '            if False:', 1)),
        ("source/services/bigtech.yaml", lambda s: s.replace("  - id: microsoft\n", "  - id: microsoft\n", 1).replace("      - {suffix: microsoft.com,", "      - {suffix: azure.com, ev: dlc}\n      - {suffix: microsoft.com,", 1))], "test_routing.RoutingCases.test_all_cases_all_clients"),
    ("M10 byteoversea.com 放回 TikTok", [("source/services/streaming.yaml", lambda s: s.replace("      - {suffix: tiktok.com,", "      - {suffix: byteoversea.com, ev: dlc}\n      - {suffix: tiktok.com,", 1))], "byteoversea"),
    # ---- 2026-09-30 审核修复（Astra r5）----
    ("M11 mihomo 去掉局域网后缀的系统 DNS（F04）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    policy = {",".join("+." + s for s in p["lan"]["domain_suffix"]): ["system"], DOTLESS_NAME: ["system"]}\n',
        '    policy = {DOTLESS_NAME: ["system"]}\n', 1))], "LanDns.test_mihomo_sends_lan_suffixes_to_system_dns_first"),
    ("M12 graph.instagram.com 放回自有拦截（F05）", [("source/adblock.yaml", lambda s: re.sub(
        r"  - \{suffix: graph\.instagram\.com, ev: meta-ig-api,[^\n]*\n", "", s, count=1).replace(
        "local_tracking:\n", "local_tracking:\n  - {suffix: graph.instagram.com, ev: dlc, note: x}\n", 1))], "graph.instagram.com"),
    ("M13 HTTP 出站又写 network 字段（F01）", [("generator/nodes.py", lambda s: s.replace(
        'NETWORK_FIELD = {"shadowsocks",', 'NETWORK_FIELD = {"http", "shadowsocks",', 1))], ("test_fields_exist_on_each_outbound_type", "network")),
    # 2026-11-18：mux 改成按布尔读（全项目复核 F02 的同一类），这一类跟着改写成同样的意思（写了 false 仍得到 mux=1）
    ("M14 v2ray-plugin 的 mux=false 又被省略（F03）", [("generator/nodes.py", lambda s: s.replace(
        '_bool_value(o["mux"], "plugin-opts.mux") else "0"))', '_bool_value(o["mux"], "plugin-opts.mux") else "1"))', 1))], "mux=0"),
    ("M15 缺密码又写成字符串 None（F12）", [("generator/nodes.py", lambda s: s.replace(
        '        ob["password"] = _req(d, used, "password")\n        problem = ss2022_key_problem(',
        '        ob["password"] = str(d.get("password"))\n        used.add("password")\n        problem = ss2022_key_problem(', 1))], "test_missing_required_fields_are_reported"),
    ("M16 节点与组同名不再改名（F02）", [("generator/nodes.py", lambda s: s.replace(
        "        if tag in taken:\n            n = 1", "        if False:\n            n = 1", 1))], "test_names_colliding_with_groups_are_renamed_and_still_filtered"),
    ("M17 私密步骤失败前先写公开产物（F07）", [("build.py", lambda s: s.replace(
        "    # ---------- 2. 私密产物", "    write_all({os.path.join(a.out, rel): text for rel, text in files.items()})\n    # ---------- 2. 私密产物", 1))], "test_private_step_failure_keeps_public_untouched"),
    ("M18 --check 又跳过 manifest（F10）", [("build.py", lambda s: s.replace(
        "            path = os.path.join(a.out, rel)\n            if not os.path.exists(path):",
        "            path = os.path.join(a.out, rel)\n            if rel == \"manifest.json\":\n                continue\n            if not os.path.exists(path):", 1))], "test_check_detects_manifest_tampering"),
    ("M19 公开产物又带上 local.yaml（F11；FlClash 脚本不认固定节点的那两道也关掉）", [("build.py", lambda s: s.replace(
        "        model = load(root, include_local=False)", "        model = load(root, include_local=True)", 1)), ("generator/emit_flclash.py", lambda s: s.replace(
        "    if f.pinned:\n        raise ValueError(", "    if False:\n        raise ValueError(", 1)), ("generator/verify.py", lambda s: s.replace(
        "        if got != want:\n            diff = next(", "        if False:\n            diff = next(", 1))], ("test_local_overlay_goes_to_private_only", "corp-secret")),
    ("M20 写盘前不再做结构检查（F09，源校验与产物检查两层都关掉）", [
        ("generator/model.py", lambda s: s.replace(
            'if e.get("target") is not None and e["target"] not in names | {"DIRECT"}:', "if False:", 1).replace(
            "        if grp.name in grp.members:", "        if False:", 1)),
        ("generator/verify.py", lambda s: s.replace(
            '    out: List[str] = []\n    for rel, text in sorted(files.items()):\n',
            '    out: List[str] = []\n    return out\n    for rel, text in sorted(files.items()):\n', 1))], "test_layout_breakage_is_caught"),
    ("M21 检查脚本又总是返回 0（F08）", [("tools/run_checks.sh", lambda s: s.replace("  exit 1\nfi", "  exit 0\nfi", 1))], "test_failure_propagates"),
    ("M22 xAI 放回其他 AI（与 Cursor 合并的决定）", [("source/services/ai.yaml", lambda s: s.replace(
        "  - id: xai\n    group: Grok", "  - id: xai\n    group: 其他 AI", 1))], ("RoutingCases.test_all_cases_all_clients", "Grok")),
    # ---- 2026-10-02 节点名称分地区 ----
    ("M23 香港不再让位", [("source/regions.yaml", lambda s: s.replace("    yields: true\n", "", 1))], ("Rules.test_yielding_region", "香港")),
    ("M24 🇨🇳 当成其他国家的国旗", [("source/regions.yaml", lambda s: s.replace(
        "  neutral_flags: [CN, EU, UN]", "  neutral_flags: [EU, UN]", 1))], ("test_users_own_airport_style", "台湾")),
    ("M25 提示行又回到“名字里任何位置出现提示词就算”（2026-10-03 审核 F02；正则和逐步判断一起改回去）", [("generator/regions.py", lambda s: s.replace(
        '            out += "(?!" + _LABEL_PREFIX + _alt(labels) + _COLON + ")"', '            out += "(?!.*" + _alt(labels) + ")"', 1).replace(
        'self._label = re.compile(_LABEL_PREFIX + "(" + "|".join(labels) + ")" + _COLON, re.I) if labels else None',
        'self._label = re.compile(".*(" + "|".join(labels) + ")", re.I) if labels else None', 1))], "全网站解锁"),
    ("M26 英文代码不再要求前后不挨字母", [("generator/regions.py", lambda s: s.replace(
        'branches.append(r"(?<![A-Za-z])" + _trie(latin, True) + r"(?![A-Za-z])")', 'branches.append(_trie(latin, True))', 1))], "RUS"),
    ("M27 不再处理中转词", [("source/regions.yaml", lambda s: re.sub(
        r"  transit_after: \[[^\]]*\]", "  transit_after: []", s, count=1))], "Rules.test_transit_positions"),
    ("M28 国旗不按成对对齐", [("generator/regions.py", lambda s: s.replace(
        'return f"(?!(?!{_RI}))" + self.before + f"(?<!{_RI})" + self.run_after + f"(?:{_RI}{_RI})*"',
        'return f"(?!(?!{_RI}))" + self.before + self.run_after', 1))], "🇨🇳🇺🇸"),
    ("M29 各地区的手动组都用了日本的正则", [("generator/groups.py", lambda s: s.replace(
        'nf = NodeFilter(label=r["id"], regex=node_rx[r["id"]])', 'nf = NodeFilter(label=r["id"], regex=node_rx["jp"])', 1))], "test_regions.GeneratedConfigs.test_singbox_groups_nodes_at_build_time"),
    ("M30 词表里删掉“达拉斯”", [("source/regions.yaml", lambda s: s.replace("达拉斯, ", "", 1))], ("HandWrittenExpectations.test_composed_regex", "达拉斯")),
    ("M31 正则里用回肯定前瞻（含等号；生成时那道核对也关掉）", [("generator/regions.py", lambda s: s.replace(
        'return "(?!)" if x is None else "(?!(?!.*" + x + "))"', 'return "(?!)" if x is None else "(?=.*" + x + ")"', 1).replace(
        "        if bad in rx:\n            raise ValueError(", "        if False:\n            raise ValueError(", 1))],
     "test_regions.Portability.test_no_character_with_special_meaning"),
    ("M32 其他国家的国名不再压过地区词", [("generator/regions.py", lambda s: s.replace(
        'by_text_loose = neg_e(region_flag, other_name) + "(?:"', 'by_text_loose = neg_e(region_flag) + "(?:"', 1))], ("Rules.test_other_country_wins_over_region_words", "英国")),
    ("M33 mihomo 的别名指错地区", [("generator/emit_mihomo.py", lambda s: s.replace(
        'self.name = {rx: "flt-" + labels[rx] for rx, n in count.items() if n > 1}',
        'self.name = {rx: "flt-x" for rx, n in count.items() if n > 1}', 1))], "test_groups_are_the_mihomo_groups"),
    ("M34 via 不再要求单独成词（Monrovia、Bolivia 里的 via 也算）", [("generator/regions.py", lambda s: s.replace(
        "            if _ASCII_LETTERS.match(b):\n                latin_before.append(lit(b))",
        "            if False:\n                latin_before.append(lit(b))", 1))], "Monrovia"),
    ("M35 提示词里删掉“过滤掉”", [("source/regions.yaml", lambda s: s.replace(
        "工单, 工單,\n            过滤掉, 過濾掉]", "工单, 工單]", 1))], "过滤掉"),
    # ---- 2026-10-04 GPT 审核（r7）之后 ----
    ("M36 去掉 Qwen 国际版的显式规则（F01：又只剩一句说明）", [("source/services/ai.yaml", drop_service("qwen_intl"))], "chat.qwen.ai"),
    ("M37 加回 mihomo 上整段 .ms 的规则（2026-10-04 用户决定删掉、跟随上游）", [("source/services/bigtech.yaml", add_whole_ms_rule)], ("RealRoutes.test_followed_upstream_behaviour_is_real_and_uncorrected", "whole_ms")),
    ("M38 sing-box 的 DNS 不再先看产品规则（F01 的 DNS 部分）", [("generator/emit_singbox.py", lambda s: s.replace(
        "            *product_dns,\n", "", 1))], ("SingboxDns.test_dns_cases_with_sample_sets", "chat.qwen.ai")),
    ("M39 Loon 又只订阅 AdvertisingLite.list（漏掉三万多条域名所在的 _Domain.list）", [
        ("source/adblock.yaml", drop_loon_domain_list)], "test_loon_ad_list_has_its_domain_part"),
    # 2026-12-12 起 js.stripe.com 的去向是 Claude（待决第 25 项 ②），跟着改写（编号不变）
    ("M40 排除项的去向写错（js.stripe.com 的 to 写成 OpenAI）", [("source/services/ai.yaml", lambda s: s.replace(
        "{host: js.stripe.com, ev: openai-net, to: Claude,", "{host: js.stripe.com, ev: openai-net, to: OpenAI,", 1))], ("RealRoutes.test_expectations_hold_with_real_sets", "js.stripe.com")),
    ("M41 去掉“解锁”这类词（F03：解锁说明里的地名又算落地）", [("source/regions.yaml", lambda s: s.replace(
        "  unlock: [解锁, 解鎖, unlock]", "  unlock: []", 1))], "Rules.test_unlock_clause"),
    ("M42 六个地区的国名不再压过别国的城市词（F05）", [("generator/regions.py", lambda s: s.replace(
        'other_text = "(?:" + pos_e(other_name) + "|" + pos_e(other_city) + neg_e(region_name) + ")"',
        'other_text = "(?:" + pos_e(other_name) + "|" + pos_e(other_city) + ")"', 1).replace(
        'by_text_loose = neg_e(region_flag, other_name) + "(?:" + neg_e(other_city) + "|" + pos_e(region_name) + ")"',
        'by_text_loose = neg_e(region_flag, other_name) + neg_e(other_city)', 1))], "奥克兰"),
    ("M43 自动 / 故障转移 / 负载均衡用回宽的那条筛选（F04）", [("generator/groups.py", lambda s: s.replace(
        'nf_auto = NodeFilter(label=r["id"] + AUTO_SUFFIX, regex=node_rx_strict[r["id"]])',
        'nf_auto = NodeFilter(label=r["id"] + AUTO_SUFFIX, regex=node_rx[r["id"]])', 1))], "test_manual_first_semantics"),
    ("M44 严的那条不再排除别的地区的有效词（“日本-美国 01”进两个自动组）", [("generator/regions.py", lambda s: s.replace(
        "            only = pos_e(self.eff([r.id])) + neg_e(self.eff(rivals))     # 它有有效的词，对手都没有",
        "            only = pos_e(self.eff([r.id]))", 1))], "日本-美国 01"),
    ("M45 “跳过解锁说明”的两个分支能匹配同一个字符（回溯失控）", [("generator/regions.py", lambda s: s.replace(
        'self.pre = ("(?:(?!" + self.marker + ").|"', 'self.pre = ("(?:[^解]|(?!" + self.marker + ").|"', 1))], "回溯失控",
     ["test_regions.Portability.test_long_names_do_not_blow_up"]),
    ("M46 香港对别的地区的城市词也无条件让位（F05：“香港 01 纽约时报”进美国的自动组）", [("generator/regions.py", lambda s: s.replace(
        '                text_l = (seen + by_text_loose + "(?:" + neg_e(self.eff(rivals)) + "|"\n'
        '                          + pos_e(self.eff([r.id], "core")) + neg_e(self.eff(rivals, "core")) + ")")',
        '                text_l = seen + by_text_loose + neg_e(self.eff(rivals))', 1).replace(
        "                if yielders:\n                    only +=", "                if False:\n                    only +=", 1).replace(
        "            if yielder is not None and yielder.id in eff_core and not any(r.id in eff_core for r in winners):",
        "            if False:", 1))], "纽约时报"),
    ("M47 解锁说明不认竖线和右括号（一直管到名字结尾）", [("generator/regions.py", lambda s: s.replace(
        '_CLAUSE_REST = "[^" + _PIPES + _OPEN + _CLOSE + "]*[" + _PIPES + _CLOSE + "]"', '_CLAUSE_REST = "(?!)"', 1))], "【解锁美国】日本 01"),
    ("M48 提示行的“词 + 冒号”不再要求前面没有数字和竖线", [("generator/regions.py", lambda s: s.replace(
        '_LABEL_PREFIX = "[^0-9０-９|｜丨]*"', '_LABEL_PREFIX = ".*"', 1))], "官网：abc.com"),
    ("M49 写盘前不再检查规则集与 DNS 服务器的引用", [("generator/verify.py", lambda s: s.replace(
        '    for where, rules in (("路由规则", route.get("rules", [])), ("DNS 规则", dns.get("rules", []))):',
        '    for where, rules in ():', 1))], "不存在的规则集"),
    ("M50 加了路由用例但没有重新生成真实数据快照", [("tests/cases.yaml", append_case_without_snapshot)], ("SnapshotCoverage.test_every_needed_host_and_ip_is_recorded", "重新运行")),
    ("M51 Loon 的“手动优先”兜底成员用回宽的筛选", [("generator/groups.py", lambda s: s.replace(
        "                    backup_nodes=nf_auto,", "                    backup_nodes=nf,", 1))], "test_manual_first_semantics"),
    ("M52 把单个字的“港”当成国名一级（“关西空港 大阪 01”变成说不清）", [("source/regions.yaml", lambda s: s.replace(
        "      words: [香港]\n", "      words: [香港, 港]\n", 1).replace(
        "    patterns:\n      - '(?<!香)港(?![日韩韓美台臺新坡德英法欧歐])'\n", "", 1))], ("HandWrittenExpectations.test_composed_regex", "关西空港")),
    ("M53 sing-box 的 DNS 把走代理组的域名交给国内 DNS", [("generator/emit_singbox.py", lambda s: s.replace(
        'product_dns.append({**match, "query_type": ["A", "AAAA"], "server": "dns-fakeip"})',
        'product_dns.append({**match, "query_type": ["A", "AAAA"], "server": "dns-cn"})', 1))], "dns-fakeip"),
    # ---- 2026-10-05 GPT 审核（r9）之后：F01、F02，以及这一版接入的图标 ----
    ("M54 严的那条又接受“名字里只提到它一个地区”（审核 r9 F01：解锁 / 中转位置上的地名又能进自动组）", [
        ("generator/regions.py", lambda s: s.replace(
            "            text_s = mine + by_text_strict + only\n",
            '            text_s = mine + by_text_strict + "(?:" + only + "|" + neg(self.txt(others if not r.yields else rivals)) + ")"\n',
            1))], "日本中转 01"),
    ("M55 逐步判断里，不在落地位置的地名又能进自动组（审核 r9 F01 的另一套实现）", [("generator/regions.py", lambda s: s.replace(
        "        auto = list(groups) if len(groups) == 1 and not clash and not unplaced else []",
        "        auto = list(groups) if len(groups) == 1 and not clash else []", 1))], "日本中转 01"),
    ("M56 sing-box：节点服务器是局域网名字时不再指定系统 DNS（审核 r9 F02）", [("generator/emit_singbox.py", lambda s: s.replace(
        '            if is_lan_name(server, lan_names):\n',
        "            if False:\n", 1))], ("LanDns.test_singbox_dial_time_resolution_of_lan_names", "gateway.lan")),
    ("M57 sing-box：去掉“局域网后缀先用系统 DNS 解析”的路由规则（审核 r9 F02 的另一半）", [("generator/emit_singbox.py", lambda s: s.replace(
        '        {"domain_suffix": list(p["lan"]["domain_suffix"]), "action": "resolve", "server": LOCAL_DNS_TAG},\n', "", 1))], "test_singbox_unmatched_names_ask_only_dns_foreign"),
    ("M58 sing-box：不带点的主机名不算局域网里的名字", [("generator/emit_singbox.py", lambda s: s.replace(
        '    if "." not in h:\n        return True\n', "", 1))], ("LanDns.test_singbox_dial_time_resolution_of_lan_names", "homeproxy")),
    ("M59 sing-box：默认解析器改成经代理的 DNS（公网域名节点的解析策略被连带改掉）", [("generator/emit_singbox.py", lambda s: s.replace(
        '        "default_domain_resolver": "dns-cn",', '        "default_domain_resolver": "dns-foreign",', 1))], "默认解析器"),
    ("M60 图标地址不做百分号编码（名字里的空格、汉字原样写进配置行）", [("generator/model.py", lambda s: s.replace(
        '        return ic["base_url"] + urllib.parse.quote(file_name + ic.get("ext", ".png"), safe="")',
        '        return ic["base_url"] + file_name + ic.get("ext", ".png")', 1))], "test_urls_are_safe_inside_a_comma_separated_line"),
    ("M61 图标张冠李戴（没有改名登记的组都指向同一张图）", [("generator/model.py", lambda s: s.replace(
        '        return (ic.get("renamed") or {}).get(group_name) or group_name',
        '        return (ic.get("renamed") or {}).get(group_name) or "OpenAI"', 1))], "不是它自己的图"),
    ("M62 策略组找不到图标时不报错（公开配置悄悄少一个图标）", [("generator/model.py", lambda s: s.replace(
        "            if self.icons_strict:\n                raise SourceError(", "            if False:\n                raise SourceError(", 1))],
     "test_missing_icon_fails_the_public_build_but_not_a_private_one"),
    ("M63 地名和中转词之间只认空格（“香港-中转-01”又进了自动类的组）", [("generator/regions.py", lambda s: s.replace(
        '_JOIN = r"[\\s_·・.\\x2F—–-]*"', '_JOIN = r"\\s*"', 1))], "香港-中转-01"),
    ("M64 .gitignore 不再忽略带订阅的私密产物目录", [(".gitignore", lambda s: s.replace("dist/private/\n", "", 1))],
     "dist/private/"),
    # ---- 2026-10-05 交付前自查：同一类问题（不在落地位置的地名 / 国旗进了自动类的组）里补上的几处 ----
    ("M65 国旗又不看后面接的是什么（“🇯🇵中转 01”“IEPL 01 🇺🇸解锁”又进自动类的组；正则这一套）", [("generator/regions.py", lambda s: s.replace(
        'return f"(?!(?!{_RI}))" + self.before + f"(?<!{_RI})" + self.run_after + f"(?:{_RI}{_RI})*"',
        'return f"(?!(?!{_RI}))" + self.before + f"(?<!{_RI})(?:{_RI}{_RI})*"', 1))], "🇯🇵中转 01"),
    ("M66 国旗又不看后面接的是什么（逐步判断这一套）", [("generator/regions.py", lambda s: s.replace(
        "                        or (self._after is not None and bool(self._after.match(name, j)))\n"
        "                        or (self._same_token is not None and bool(self._same_token.match(name, i))))\n",
        "                        )\n", 1))], "🇯🇵中转 01"),
    ("M67 不在落地位置的国旗又不算“提到了这个地区”（“🇯🇵中转 01”掉进其他地区，日本的手动组里选不到）", [("generator/regions.py", lambda s: s.replace(
        "            seen = pos(_alt([self.txt([r.id]), self.aflag([r.id])]))\n", "            seen = mine\n", 1).replace(
        "        nothing = neg(_alt([self.txt(ids), self.aflag(ids)]))\n", "        nothing = neg(self.txt(ids))\n", 1).replace(
        "            groups = [r.id for r in s.regions if r.id in txt or r.id in seen_flags]\n",
        "            groups = [r.id for r in s.regions if r.id in txt]\n", 1))], "🇯🇵中转 01"),
    ("M68 “其他地区”那条不排除带地区国旗的名字（“🇯🇵中转 01”同时进日本和其他地区）", [("generator/regions.py", lambda s: s.replace(
        "        nothing = neg(_alt([self.txt(ids), self.aflag(ids)]))\n", "        nothing = neg(self.txt(ids))\n", 1))], "🇯🇵中转 01"),
    ("M69 via / 经 后面、“解锁”前面又只认空格（“via-HK-01”“日本-解锁-01”又进自动类的组）", [("generator/regions.py", lambda s: s.replace(
        '_GAP = r"[\\s_-]"', '_GAP = r"\\s"', 1))], ("HandWrittenExpectations.test_composed_strict_regex", "via-HK-01")),
    # 2026-11-18：“港”那条片段的排除条件加了台臺新坡德英法欧歐（第二份全项目复核 C5），这一类跟着改写，意思不变
    ("M70 单个字的“港”在更长的词里又单独算（“经香港 01”“港日中转 01”又进香港的自动组）", [("source/regions.yaml", lambda s: s.replace(
        "      - '(?<!香)港(?![日韩韓美台臺新坡德英法欧歐])'\n", "      - '港'\n", 1))], "经香港 01"),
    # ---- 2026-10-05 GPT 审核 r10（R10-F01 与对摘要的建议）----
    ("M71 mihomo：去掉节点服务器的解析策略（审核 r10 R10-F01：服务器是 gateway.lan 的节点又去问国内的公共 DNS）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "proxy-server-nameserver-policy": node_server_dns_policy(p["lan"]["domain_suffix"]),\n', "", 1))], "LanDns.test_mihomo_node_servers_in_the_lan_use_system_dns"),
    ("M72 mihomo：节点服务器的解析策略里去掉不带点的名字（服务器是 homeproxy 的节点，两个内核的做法又不一样）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        DOTLESS_NAME: ["system"],\n', "", 1))], "homeproxy"),
    ("M73 mihomo：清空 proxy-server-nameserver（respect-rules 和节点的解析策略都要求它不为空，内核会拒绝加载）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "proxy-server-nameserver": list(dns["node_server_dns"]),\n', '        "proxy-server-nameserver": [],\n', 1))], ("LanDns.test_lan_suffix_list_also_drives_node_server_resolution", "不能为空")),
    ("M74 sing-box：直连出站指定用境外 DNS 解析（审核 r10 举的例子：规则段与 DNS 段的摘要看不到这个改动）", [("generator/emit_singbox.py", lambda s: s.replace(
        '    outbounds.append({"type": "direct", "tag": DIRECT_TAG})\n',
        '    outbounds.append({"type": "direct", "tag": DIRECT_TAG, "domain_resolver": "dns-foreign"})\n', 1))], "拨号核对用的配置变了"),
    ("M75 拨号记录的摘要又只算规则段和 DNS 段（出站改了、拨号记录过期也不提示）", [("tools/real_data.py", lambda s: s.replace(
        '        part = {"dns": base["dns"], "route": base["route"], "outbounds": outbounds}\n',
        '        part = {"dns": base["dns"], "route": base["route"]}\n', 1))], "dial_digest"),
    # ---- 2026-10-06 r12：Loon / Quantumult X 严格版、“国外的连接名字不让国内 DNS 看到”的核对、Apple Push ----
    ("M76 Loon 严格版：GEOIP,CN 又没有 no-resolve（没被接住的域名又要在本机解析）", [("generator/emit_loon.py", lambda s: s.replace(
        '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)},no-resolve")\n', '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)}")\n', 1))],
     ("LoonStrict.test_every_ip_rule_carries_no_resolve", "no-resolve")),
    ("M77 Loon 严格版：没有订阅国内域名清单（国内网站全部走代理）", [("generator/emit_loon.py", lambda s: s.replace(
        '        for x in m.strict["domestic_lists"]["loon"]:\n', '        for x in []:\n', 1))], "StrictBehaviour.test_ads_still_win_over_the_domestic_lists"),
    ("M78 Loon 严格版：国内域名清单排到广告集合前面（清单里的域名下的广告主机拦不到）", [("generator/emit_loon.py", lambda s: s.replace(
        """            L.append(f"{url}, policy={loon_target(DOMESTIC_GROUP)}, tag={x['tag']}, enabled=true")\n""",
        """            L.insert(L.index("[Remote Rule]") + 1, f"{url}, policy={loon_target(DOMESTIC_GROUP)}, tag={x['tag']}, enabled=true")\n""",
        1))], "LoonStrict.test_remote_rules_order"),
    ("M79 Loon 严格版：订阅的是混着关键词和 IP 规则的 ChinaMax.list，不是只含域名的那一份", [("source/strict.yaml", lambda s: s.replace(
        "rule/Loon/ChinaMax/ChinaMax_Domain.list", "rule/Loon/ChinaMax/ChinaMax.list", 1))], ("LoonStrict.test_remote_rules_order", "ChinaMax")),
    ("M80 Quantumult X 严格版：没有域名兜底", [("generator/emit_qx.py", lambda s: s.replace(
        """        L.append(f"{strict_mod.own_url(m, fb['own'])}, tag={fb['tag']}, force-policy=国外默认, update-interval=86400, "\n"""
        """                 "opt-parser=false, enabled=true")\n""", "", 1))], "QuantumultXStrict.test_fallback_is_the_last_remote_resource"),
    ("M81 Quantumult X 严格版：域名兜底不是最后一条（排到了国内域名清单前面，国内网站全部走代理）", [("generator/emit_qx.py", lambda s: s.replace(
        """        L.append(f"{strict_mod.own_url(m, fb['own'])}, tag={fb['tag']}, force-policy=国外默认, update-interval=86400, "\n"""
        """                 "opt-parser=false, enabled=true")\n""",
        """        L.insert(len(L) - 3, f"{strict_mod.own_url(m, fb['own'])}, tag={fb['tag']}, force-policy=国外默认, """
        """update-interval=86400, opt-parser=false, enabled=true")\n""", 1))], "QuantumultXStrict.test_fallback_is_the_last_remote_resource"),
    ("M82 Quantumult X 严格版：域名兜底交给了“国内直连”", [("generator/emit_qx.py", lambda s: s.replace(
        "tag={fb['tag']}, force-policy=国外默认, update-interval=86400", "tag={fb['tag']}, force-policy=国内直连, update-interval=86400", 1))], ("QuantumultXStrict.test_fallback_is_the_last_remote_resource", "国外默认")),
    ("M83 域名兜底文件里的关键词不是“.”（只接住含 com 的域名）", [("generator/strict.py", lambda s: s.replace(
        'FALLBACK_KEYWORD = "."', 'FALLBACK_KEYWORD = "com"', 1))], "HOST-KEYWORD"),
    ("M84 Loon：“要真实地址的名单”不固定直连（time.apple.com 又跟着 Apple 组；2026-10-07 起标准版、严格版都有这一段）", [("generator/emit_loon.py", lambda s: s.replace(
        "    emit(plan.real_ip_direct_for(\"loon\"), by_service=False)\n", "", 1))], ("RoutingCases.test_all_cases_all_clients", "time.apple.com")),
    ("M85 Quantumult X：“要真实地址的名单”不固定直连（同上）", [("generator/emit_qx.py", lambda s: s.replace(
        "    emit(plan.real_ip_direct_for(\"quantumultx\"), by_service=False)\n", "", 1))], ("RoutingCases.test_all_cases_all_clients", "time.apple.com")),
    ("M86 自有清单不去掉已被本地规则覆盖的条目（qwen.ai 又出现在国内清单里）", [("generator/strict.py", lambda s: s.replace(
        "    kept_s = [x for x in suffix if not covered(x, False)]\n", "    kept_s = list(suffix)\n", 1))], ("StrictBehaviour.test_local_product_rules_win_over_the_domestic_lists", "qwen.ai")),
    ("M87 标准版被牵连：Loon 标准版的 GEOIP,CN 也带上了 no-resolve（标准版不再靠解析认国内网站）", [("generator/emit_loon.py", lambda s: s.replace(
        '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)}")\n', '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)},no-resolve")\n', 1))],
     "unknown-cn.example"),
    ("M88 标准版被牵连：Quantumult X 标准版也带上了国内清单和域名兜底", [("generator/emit_qx.py", lambda s: s.replace(
        '    if strict:\n        L.append("# 6 国内域名清单（严格版）：排在广告集合之后；本地的产品规则仍然优先于它")\n',
        '    if True:\n        L.append("# 6 国内域名清单（严格版）：排在广告集合之后；本地的产品规则仍然优先于它")\n', 1))], "StrictOutputs.test_standard_configs_do_not_use_any_strict_part"),
    ("M89 国内域名清单的数据文件被手改：加了一条已被别的后缀覆盖的条目（读规则源时的那一道也关掉）", [("source/data/cn-domains.txt", lambda s: s.replace(
        "\n.baidu.com\n", "\n.baidu.com\n.tieba.baidu.com\n", 1)), ("generator/model.py", lambda s: s.replace(
        "    if redundant:\n", "    if False:\n", 1))], "test_data_file_has_no_redundant_or_malformed_entries"),
    ("M90 国内域名清单的数据文件里没有整段 .cn（读规则源时的那一道也关掉）", [("source/data/cn-domains.txt", lambda s: s.replace("\n.cn\n", "\n", 1)),
        ("generator/model.py", lambda s: s.replace('    if "cn" not in sset:\n', "    if False:\n", 1))],
     ("StrictBehaviour.test_domestic_lists_cover_the_supplementary_rules_other_clients_get", "12306.cn → 国外默认")),
    ("M91 mihomo：默认的 DNS 换成国内的（没被域名规则接住的域名改问国内 DNS；官方内核的记录过期）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "nameserver": foreign,\n', '        "nameserver": list(dns["domestic_doh"]),\n', 1))], ("RealRoutes.test_recorded_official_runs_used_the_current_rules", "重新运行")),
    ("M92 sing-box：路由里的 resolve 动作改用国内 DNS（没被域名规则接住的域名改问国内 DNS）", [("generator/emit_singbox.py", lambda s: s.replace(
        '    rules.append({"action": "resolve", "server": "dns-foreign"})', '    rules.append({"action": "resolve", "server": "dns-cn"})', 1))], ("RealRoutes.test_recorded_official_runs_used_the_current_rules", "重新运行")),
    ("M93 “境外 DNS 不应答”那一遍不再包含没被接住的域名（那一遍等于什么也没证明）", [("tools/real_data.py", lambda s: s.replace(
        'SILENT_KINDS = ("proxied", "unlisted")', 'SILENT_KINDS = ("proxied",)', 1))], ("DnsLeakChecks.test_silent_foreign_dns_changes_nothing", "重新运行")),
    # M94 r12–r14 是“把 sing-box 那一类已知的不一致从清单里拿掉”。2026-10-07 那一类处理掉了（待决事项 15、14），清单是空的，
    # 改成反方向：登记一类已经没有主机的不一致（处理掉的类别忘了从登记里删）
    ("M94 逐条扫描：登记了一类已经没有主机的不一致（处理掉的类别没从清单里删）", [("tests/cases.yaml", lambda s: s.replace(
        "  singbox: []\n", "  singbox:\n    - {kind: real_ip, why: \"已经处理掉的一类，待决事项 15\"}\n", 1))], "已知类别"),
    ("M95 去掉 Apple Push 的规则（推送又跟着 Apple 组）", [("source/services/bigtech.yaml", drop_service("apple_push"))], ("RoutingCases.test_all_cases_all_clients", "Apple Push")),
    ("M96 Apple Push 的默认出口改成国外默认（需求是默认直连，需要时手动切）", [("source/groups.yaml", lambda s: s.replace(
        "  - {name: Apple Push,     category: 大厂, default: 国内直连, options: [国外默认, 香港,",
        "  - {name: Apple Push,     category: 大厂, default: 国外默认, options: [国内直连, 香港,", 1))], ("Structure.test_defaults", "Apple Push")),
    ("M97 图标登记里漏了 Apple Push（组加了，图没有登记；生成时的那一道也关掉）", [("source/icons.yaml", lambda s: s.replace(
        '"Apple Music／TV", "Apple Push", "Bahamut"', '"Apple Music／TV", "Bahamut"', 1)), ("generator/model.py", lambda s: s.replace(
        "            if self.icons_strict:\n                raise SourceError(", "            if False:\n                raise SourceError(", 1))],
     ("Icons.test_registry_covers_exactly_the_groups", "Apple Push")),
    ("M98 上游的 Loon 广告集合里有一条 IP 规则不带 no-resolve（改的是快照里的记录：Loon 严格版会为它在本机解析）",
     [("tests/data/real_sets.json", lambda s: s.replace('"ip_resolving": 0', '"ip_resolving": 1', 1))], "StrictWithRealSets.test_upstream_lists_have_no_ip_rule_that_would_make_loon_strict_resolve"),
    ("M99 sing-box：境外 DNS（dns-foreign）不再经“国外默认”发出（从本机直接连境外 DoH）", [("generator/emit_singbox.py", lambda s: s.replace(
        '"server": host_of(dns["foreign_doh"][0]), "detour": via}', '"server": host_of(dns["foreign_doh"][0])}', 1))], "test_singbox_unmatched_names_ask_only_dns_foreign"),
    ("M100 核对工具又只读 A 记录、按“没有 A 记录”判空应答（AAAA 拿到地址、HTTPS 拿到记录也记成 empty）", [("tools/check_real_routes.py", lambda s: s.replace(
        "            elif rtype == 28:\n                ips.append(socket.inet_ntop(socket.AF_INET6, data[i:i + 16]))\n", "", 1).replace(
        "    if rcode == 0 and count == 0:\n", "    if rcode == 0 and not ips:\n", 1))], "不是空应答"),
    # 2026-10-07（r14，GPT 审核 r13）
    ("M101 核对工具又只在名字的第一个字节看压缩指针（“标签 + 指针”的合法名字读错，CNAME + A 的应答记成读不懂）",
     [("tools/check_real_routes.py", lambda s: s.replace(
         "            i = _skip_name(data, i)\n",
         "            if data[i] & 0xC0:\n                i += 2\n            else:\n                while data[i]:\n"
         "                    i += data[i] + 1\n                i += 1\n", 1))], "CNAME + A 的正常应答要读出地址和记录数"),
    ("M102 mihomo：nameserver-policy 里又没有“走代理组的产品域名 → 境外 DNS”那一层（r13 的样子：UDP、WireGuard 时这类名字交给国内 DNS）",
     # 2026-11-18：这一段改成同去向的重复跳过、不同去向才报错（第三份全项目复核 F03），这一类跟着改写，意思不变
     [("generator/emit_mihomo.py", lambda s: s.replace(
         "    for pattern, to_foreign in product_dns_policy(m, plan):\n        want = foreign if to_foreign else domestic_layer\n"
         "        if pattern in policy:\n            if policy[pattern] is want:\n"
         "                continue           # 同一个名字两边都说交给国内 DNS（例如 local.yaml 的直连规则和要真实地址的名单同值）\n"
         "            raise ValueError(f\"nameserver-policy 里 {pattern} 写了两次、去向不同：要真实地址的名单和产品规则冲突了\")\n"
         "        policy[pattern] = want\n",
         "", 1))], "默认走代理"),
    ("M103 mihomo：产品域名那一层把默认直连的组（Apple 那几个）也交给境外 DNS（直连时会拿境外 DNS 的结果；生成时的那一道也关掉）",
     [("generator/emit_mihomo.py", lambda s: s.replace(
         "    is_direct = {id(r): r.target in direct for r in rules}\n",
         '    is_direct = {id(r): r.target == "国内直连" for r in rules}\n', 1).replace(
         "            if policy[pattern] is want:\n", "            if True:\n", 1))], "test_mihomo_product_names_go_to_the_foreign_dns"),
    ("M104 核对工具查 nameserver-policy 时按“第一条命中”而不是 mihomo 的域名树（更宽的写法挡住更具体的）",
     [("tools/dns_route_consistency.py", lambda s: s.replace(
         "    def _search(self, node: dict, parts: List[str]):\n        if not parts:\n",
         '    def _search(self, node: dict, parts: List[str]):\n        if parts and node.get("") is not None:\n'
         '            return node[""].get(None)\n        if not parts:\n', 1))], "b.a.com"),
    # ---- 2026-10-07：用户把待决事项一次定下来以后（第 5、7、8、14、15、19 项；docs/06）----
    ("M105 sing-box：“要真实地址的名单”不固定直连（time.windows.com 又跟着 Microsoft 组；待决事项 15）",
     [("generator/emit_singbox.py", lambda s: s.replace(
         "    rules += _chunk(plan.real_ip_direct_for(\"singbox\"), target_map)    # 要真实地址的名单：DNS 规则交给 dns-cn，连接也固定直连（待决事项第 15 项）\n",
         "", 1))], "time.windows.com"),
    ("M106 mihomo：“要真实地址的名单”不固定直连（待决事项 15）", [("generator/emit_mihomo.py", lambda s: s.replace(
        "    emit(plan.real_ip_direct_for(\"mihomo\"), by_service=False)\n", "", 1))], ("RoutingCases.test_all_cases_all_clients", "time.windows.com")),
    ("M107 mihomo：要真实地址的名单路由直连了，DNS 却没写明交给国内（又落到默认的境外 DNS；待决事项 15）",
     # 2026-11-18：改成按整份名单写（第三份全项目复核 F01），这一类跟着改写，意思不变
     [("generator/emit_mihomo.py", lambda s: s.replace(
         "    for x in dns[\"real_ip\"]:\n        if \"suffix\" in x and x[\"suffix\"] in lan_sfx:\n            continue\n"
         "        policy[(\"+.\" + x[\"suffix\"]) if \"suffix\" in x else x[\"domain\"]] = domestic_layer\n",
         "", 1))], "test_mihomo_product_names_go_to_the_foreign_dns"),
    ("M108 mihomo：不带点的名字又交给国内的公共 DNS（nameserver-policy 里没有 *；待决事项 14）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    policy = {",".join("+." + s for s in p["lan"]["domain_suffix"]): ["system"], DOTLESS_NAME: ["system"]}\n',
        '    policy = {",".join("+." + s for s in p["lan"]["domain_suffix"]): ["system"]}\n', 1))], "test_mihomo_sends_lan_suffixes_to_system_dns_first"),
    ("M109 mihomo：private 集合又和 cn 合在一起交给国内 DNS（待决事项 14）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    policy["geosite:private"] = ["system"]\n    policy["geosite:cn"] = list(dns["domestic_doh"])\n',
        '    policy["geosite:cn,private"] = list(dns["domestic_doh"])\n', 1))], "geosite:private"),
    ("M110 Quantumult X 严格版没有订阅上游大清单的副本（待决事项 19）", [("source/strict.yaml", lambda s: s.replace(
        "      - {own: quantumultx/rules/cn-domains-max.list, tag: 国内域名-ChinaMax}\n", "", 1))], "test_both_use_the_larger_upstream_list"),
    ("M111 上游大清单副本的数据文件被手改（少了一条，文件头的条数对不上）", [("source/data/cn-domains-max.txt", lambda s: s.replace(
        "\n.0.zone\n", "\n", 1))], "test_max_copy_is_the_upstream_list_minus_locally_covered_entries"),
    ("M112 去掉友盟的直连规则（Loon / QX 上友盟又被上游的关键词 umeng 整个拦掉；待决事项 7）",
     [("source/services/misc.yaml", drop_service("umeng"))], "msg.umeng.com"),
    ("M113 友盟上游标了 @ads 的子域漏了一条（aaid.umeng.com 不再被拦；待决事项 7）", [("source/adblock.yaml", lambda s: s.replace(
        "  - {suffix: aaid.umeng.com, ev: dlc, note: 友盟统计 / 跟踪（上游标为 @ads）}\n", "", 1))], "aaid.umeng.com"),
    ("M114 Bilibili 港澳台的默认出口又改回台湾（待决事项 5）", [("source/groups.yaml", lambda s: s.replace(
        "default: DIRECT, options: [台湾, 香港, 国外默认,", "default: 台湾, options: [DIRECT, 香港, 国外默认,", 1))], ("Structure.test_defaults", "Bilibili 港澳台")),
    ("M115 Apple AI 又整段收了 ls.apple.com（Apple 地图 / 定位又走美国；待决事项 8）", [("source/services/bigtech.yaml", lambda s: s.replace(
        "      - {suffix: mask-h2.icloud.com,", "      - {suffix: ls.apple.com, ev: apple-ai-req, note: x}\n      - {suffix: mask-h2.icloud.com,", 1))],
     "gsp-ssl.ls.apple.com"),
    ("M116 版本对比报告里只换了先后的条目又不写改了什么（只剩一个空的“改动 X：”）", [("tools/compare_versions.py", lambda s: s.replace(
        "    if not gone and not come and ta != tb:\n", "    if False:\n", 1))], "顺序改了"),
    ("M117 docs/04 里 Quantumult X 大清单副本那一行又按自有清单的数据算条数", [("generator/audit.py", lambda s: s.replace(
        "strict_mod.max_entries(m, plan) if is_max else ", "", 1))], "test_rule_list_doc_counts_each_own_list_from_its_own_data"),
    ("M118 “国内直连”又能切到国外默认（待决事项 17：固定直连；读规则源时的那一道也关掉）", [("source/groups.yaml", lambda s: s.replace(
        "  - {name: 国内直连, category: 基础, default: DIRECT, options: [],", "  - {name: 国内直连, category: 基础, default: DIRECT, options: [国外默认],", 1)),
        ("generator/model.py", lambda s: s.replace('        if not dom or dom[0].members != ["DIRECT"]:\n', "        if False:\n", 1))],
     ("Structure.test_domestic_direct_is_fixed", "国内直连")),
    ("M119 阿里妈妈又漏了上游写成关键词的 afpapi.alimama.com（GPT 审核 r14 的 R14-F02）", [("source/adblock.yaml", lambda s: s.replace(
        "  - {suffix: afpapi.alimama.com, ev: bm7-snap,", "  # - {suffix: afpapi.alimama.com, ev: bm7-snap,", 1))],
     ("RoutingCases.test_all_cases_all_clients", "afpapi.alimama.com")),
    ("M120 核对工具的域名树又先去掉两头的空白、不检查写法（比内核宽；GPT 审核 r14 的建议 S02）", [("tools/dns_route_consistency.py", lambda s: s.replace(
        "            parts = valid_and_split(pattern)\n", "            parts = pattern.strip().lower().split(\".\")\n", 1))], "test_domain_trie_checks_patterns_like_mihomo"),
    ("M121 大清单副本的文件头又不写本项目改了什么、哪天改的（GPL-2.0 第 2 条 a 款；GPT 审核 r14 的建议 S03）", [("generator/strict.py", lambda s: s.replace(
        "        f\"GPL-2.0 原文：{GPL2_URL}\"]\n", "        \"\"]\n", 1))], "test_max_copy_says_what_was_changed_and_when"),
    ("M122 出站核对认不回节点收到的地址（SOCKS 走 UDP 时节点收到的 IP 全记成没收到；GPT 审核 r14 的建议 S01）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        h = addr if kind == \"domain\" else answers.host_of.get(addr) if kind == \"ip\" else None\n",
        "        h = addr if kind == \"domain\" else None\n", 1))], "Socks5RecorderTool.test_records_names_and_addresses"),
    ("M123 SOCKS5 接收端又不看客户端提供的方法，一律选“不要认证”（GPT 审核 r15 的 R15-F01）", [("tools/check_real_routes.py", lambda s: s.replace(
        "            if 0 not in methods:\n", "            if False:\n", 1))], "test_refuses_what_rfc1928_says_to_refuse"),
    ("M124 SOCKS5 接收端又收分了片的 UDP 包（FRAG 不是 0 也记成节点收到了；R15-F01）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        if data[2] != 0:\n", "        if False:\n", 1))], "test_refuses_what_rfc1928_says_to_refuse"),
    ("M125 控制连接断了以后 UDP 关联还在，接着收包（R15-F01）", [("tools/check_real_routes.py", lambda s: s.replace(
        "                        if not c.recv(4096):\n                            return", "                        if not c.recv(4096):\n                            pass", 1))],
     "test_refuses_what_rfc1928_says_to_refuse"),
    ("M126 认主机时又不分 TCP / UDP 的记录（GPT 审核 r15 的建议）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        if t != transport:\n            continue\n", "", 1))], "test_records_names_and_addresses"),
    ("M127 大清单副本的内容变了，“最后一次改动”的日期和校验值没跟着改（GPT 审核 r15 的建议）", [("generator/strict.py", lambda s: s.replace(
        "这个文件里共 {len(suffix) + len(full)} 条。", "这个文件里一共 {len(suffix) + len(full)} 条。", 1))], "MAX_LIST_CONTENT_SHA256"),
    ("M128 读内核日志又不关文件（r15 测试日志里那条 ResourceWarning）", [("tools/check_real_routes.py", lambda s: s.replace(
        "    with open(logp, encoding=\"utf-8\", errors=\"replace\") as f:\n        text = f.read()\n",
        "    text = open(logp, encoding=\"utf-8\", errors=\"replace\").read()\n", 1))], "ResourceWarning"),
    # ---- Stash（2026-10-13，r16）----
    ("M129 Stash 严格版的 GEOIP,CN 又不带 no-resolve（没被域名规则接住的域名又要在本机解析）", [("generator/emit_stash.py", lambda s: s.replace(
        '        add("GEOIP,CN,国内直连,no-resolve")\n', '        add("GEOIP,CN,国内直连")\n', 1))], "StashStructure.test_strict_resolves_nothing_for_rule_matching"),
    ("M130 Stash 的占位节点连得上（端口改成 Stash 自己的代理端口）", [("generator/emit_stash.py", lambda s: s.replace(
        "PLACEHOLDER_PORT = 1\n", "PLACEHOLDER_PORT = 7890\n", 1))], "test_one_placeholder_per_region_that_cannot_connect"),
    ("M131 Stash 没有占位节点（某个地区一个节点都没有时组是空的，Stash 当作直连）", [("generator/emit_stash.py", lambda s: s.replace(
        'm.hc["timeout_ms"] // 1000} for name in names]', 'm.hc["timeout_ms"] // 1000} for name in []]', 1))], ("StashPlaceholders.test_one_placeholder_per_region_that_cannot_connect", "无可用节点")),   # 2026-12-17 按家宽版以后的写法改（ph_names），12-22 改成现在的 _placeholder_nodes
    ("M132 Stash 严格版的国内域名清单排到 GEOSITE,geolocation-!cn 前面（境外集合里的域名也被它接走）", [("generator/emit_stash.py", lambda s: s.replace(
        '    add("GEOSITE,geolocation-!cn,国外默认")\n    if strict:\n        for x in m.strict["domestic_lists"]["stash"]:\n'
        '            add(f"RULE-SET,{x[\'tag\']},国内直连")\n',
        '    if strict:\n        for x in m.strict["domestic_lists"]["stash"]:\n            add(f"RULE-SET,{x[\'tag\']},国内直连")\n'
        '    add("GEOSITE,geolocation-!cn,国外默认")\n', 1))], "test_stash.StashStructure.test_generated_outputs_pass_the_structure_check"),
    ("M133 Stash 的 nameserver 换成境外 DNS（直连的连接拿境外 DNS 的结果，国内网站可能变慢）", [("generator/emit_stash.py", lambda s: s.replace(
        '        "nameserver": list(dns["domestic_doh"]),\n', '        "nameserver": list(dns["foreign_doh"]),\n', 1))], "test_dns_block"),
    ("M134 Stash 的局域网后缀不交给系统 DNS", [("generator/emit_stash.py", lambda s: s.replace(
        '        "nameserver-policy": {"+." + s: "system" for s in lan},\n', '        "nameserver-policy": {"+.lan": "system"},\n', 1))],
     "test_stash_uses_system_dns_for_lan_suffixes"),
    ("M135 国内常用网站的补充规则又不写进 Stash（和 mihomo 的规则不再逐条相同）", [("source/services/misc.yaml", lambda s: s.replace(
        "    clients: [mihomo, singbox, stash]\n", "    clients: [mihomo, singbox]\n", 1))], "test_standard_rules_are_the_mihomo_rules"),
    ("M136 模拟器不认 Stash 的 RULE-SET（严格版的国内域名清单在测试里等于没有）", [("tests/emulate.py", lambda s: s.replace(
        '            if c.host and fx.remote_host_hit(rp["url"], c.host):\n                return target\n            continue\n',
        '            continue\n', 1))], "only-in-chinamax-sample"),
    ("M137 Stash 的 PayPal 固定节点没带占位节点（那个节点被删掉以后组是空的；生成时的那一道也关掉）", [("generator/emit_stash.py", lambda s: s.replace(
        '        return "^(?:" + lit(nf.pinned) + "|" + lit(ph) + ")$"\n', '        return nf.final_regex()\n', 1).replace(
        "        check_placeholders(m, groups)\n", "", 1))],
     "StashPlaceholders.test_pinned_paypal_node_keeps_its_placeholder"),
    ("M138 生成 Stash 配置时不核对占位节点", [("generator/emit_stash.py", lambda s: s.replace(
        "        check_placeholders(m, groups)\n", "", 1))], "test_build_refuses_a_broken_stash_config"),
    ("M139 结构检查不看筛选能不能选中占位节点", [("generator/verify.py", lambda s: s.replace(
        "            elif len(hit) != 1:\n", "            elif False:\n", 1))], "test_missing_placeholder"),
    ("M140 Stash 的 DNS 段里 +. 开头的写法又不加引号（和文档的例子不一样）", [("generator/emit_stash.py", lambda s: s.replace(
        '    style = "\'" if data.startswith(("+", "*", "rule-set:", "${")) else None\n', "    style = None\n", 1))], "test_wildcard_keys_are_quoted_like_the_docs"),
    ("M141 模拟器不记 Stash 为了判断 IP 规则在本机解析过（严格版“不在本机解析”的检查失灵）", [("tests/emulate.py", lambda s: s.replace(
        '                if trace is not None:\n                    trace["resolved"] = True\n', "", 1))], "标准版里没被域名规则接住的域名应该要先解析"),
    # ---- GPT 审核 r16（2026-10-14，r17）----
    ("M142 Stash 的筛选又不排除内置策略的名字（“其他地区”又会收进 DIRECT；R16-F01；生成时的那一道也关掉）", [("generator/emit_stash.py", lambda s: s.replace(
        "    return exclude_builtins(nf.final_regex())\n", "    return nf.final_regex()\n", 1).replace(
        "        if builtin:\n            raise ValueError(", "        if False:\n            raise ValueError(", 1))], ("StashStructure.test_generated_outputs_pass_the_structure_check", "内置策略")),
    ("M143 生成 Stash 配置时不核对筛选会不会选中内置策略（R16-F01）", [("generator/emit_stash.py", lambda s: s.replace(
        "        if builtin:\n            raise ValueError(", "        if False:\n            raise ValueError(", 1))],
     "test_build_refuses_a_filter_that_picks_a_builtin_policy"),
    ("M144 结构检查不看筛选会不会选中内置策略（R16-F01）", [("generator/verify.py", lambda s: s.replace(
        "            if builtin:\n                problems.append(", "            if False:\n                problems.append(", 1))],
     "test_filter_that_picks_a_builtin_policy"),
    ("M145 Stash 筛选排除内置策略排得太宽（名字以 DIRECT 等开头的节点也不选了）", [("generator/emit_stash.py", lambda s: s.replace(
        '"|".join(BUILTIN_POLICIES) + ")$)"', '"|".join(BUILTIN_POLICIES) + "))"', 1))], "test_prefix_changes_nothing_for_node_names"),
    ("M146 SOCKS5 接收端又不记地址类型不认识的请求（R16-F02）", [("tools/check_real_routes.py", lambda s: s.replace(
        '                self._bad("请求里的地址类型不认识", str(atyp))\n', "", 1))], "test_records_every_request_it_refuses"),
    ("M147 SOCKS5 接收端又不记只发了一部分就断开的握手、请求（R16-F02）", [("tools/check_real_routes.py", lambda s: s.replace(
        "            if got[0]:\n", "            if False:\n", 1))], "test_records_every_request_it_refuses"),
    ("M148 SOCKS5 接收端又不记不支持的命令（R16-F02）", [("tools/check_real_routes.py", lambda s: s.replace(
        '                self._bad("不支持的命令（这里只认 CONNECT、UDP ASSOCIATE）", str(cmd))\n', "", 1))],
     "test_records_every_request_it_refuses"),
    ("M149 SOCKS5 接收端把一个字节都没发的连接也记成不合规（正常的核对也会报错）", [("tools/check_real_routes.py", lambda s: s.replace(
        "            if got[0]:\n", "            if True:\n", 1))], "test_records_every_request_it_refuses"),
    ("M150 DNS 替身又把读不懂的查询直接丢掉（R16-F02 之后自查的同类问题）", [("tools/check_real_routes.py", lambda s: s.replace(
        "                self.unparsed.append(data[:64].hex())\n", "                pass\n", 1))], "test_dns_stub_keeps_queries_it_cannot_read"),
    ("M151 关 DNS 替身时收到过读不懂的查询也不报错", [("tools/check_real_routes.py", lambda s: s.replace(
        "    if bad:\n        raise RuntimeError(\"DNS 替身", "    if False:\n        raise RuntimeError(\"DNS 替身", 1))],
     "test_dns_stub_keeps_queries_it_cannot_read"),
    ("M152 有一处出站核对直接关 DNS 替身（不经 close_stubs，读不懂的查询不报错）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        close_stubs([stub])\n", "        stub.close()\n", 1))], "test_every_dns_stub_is_closed_through_close_stubs"),
    ("M153 出站核对的报错分支读内核日志又不关文件（和 r15 那条 ResourceWarning 同一类）", [("tools/check_real_routes.py", lambda s: s.replace(
        '    with open(logp, encoding="utf-8", errors="replace") as f:\n        return f.read()[-n:]\n',
        '    return open(logp, encoding="utf-8", errors="replace").read()[-n:]\n', 1))], "test_code_closes_the_files_it_opens"),
    ("M154 版本对比报告又认不出 Stash 带前缀的筛选（写成“未知的正则”）", [("tools/compare_versions.py", lambda s: s.replace(
        '            ("Stash宽 ", _stash_variant(new_loose)), ("Stash严 ", _stash_variant(new_strict)),\n', "", 1))],
     "test_stash_filters_get_their_own_label"),
    # 2026-10-15（r18，GPT 审核 r17 的 R17-F01：停下时没等接收线程处理完就汇总）
    ("M155 DNS 替身停下时又不等接收线程（只关 socket 就返回，r17 的样子）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        self._dns_stop_event.set()\n        if self.is_alive():\n            self.join(timeout)\n        if self.is_alive():\n            return False\n",
        "        self._dns_stop_event.set()\n", 1))], "test_close_stubs_waits_for_a_query_already_received"),
    ("M156 close_stubs 不管替身有没有停下（接收线程没结束也当没问题）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        if not st.stop(timeout):\n", "        if not st.stop(timeout) and False:\n", 1))],
     "test_close_stubs_reports_a_receiver_that_does_not_finish"),
    ("M157 有一处核对（sing-box 拨号）在替身停下以前就汇总", [("tools/check_real_routes.py", lambda s: s.replace(
        "        close_stubs(stubs.values())                    # 内核停了：替身把已经收到的处理完、线程结束，再汇总（R17-F01）\n        out = {}\n",
        "        out = {}\n", 1))], "test_every_dns_stub_is_closed_through_close_stubs"),
    ("M158 测试节点停下时又不等处理连接的线程，一律说停好了", [("tools/check_real_routes.py", lambda s: s.replace(
        "        for t in threads:\n            t.join(max(0.0, end - time.monotonic()))\n        return not any(t.is_alive() for t in threads)\n",
        "        return True\n", 1))], "test_recorder_stop_waits_for_a_request_already_received"),
    ("M159 有一处出站核对（mihomo）在测试节点停下以前就汇总", [("tools/check_real_routes.py", lambda s: s.replace(
        "        if recorder and not recorder.stop():\n"
        "            raise RuntimeError(f\"测试节点没有停下（{transport}），收到的请求可能没有记全，这一项的结果不记\")\n", "", 1))],
     "test_every_dns_stub_is_closed_through_close_stubs"),
    ("M160 测试节点又把超时记成“不完整”（GPT 审核 r17 的建议：两种分开记）", [("tools/check_real_routes.py", lambda s: s.replace(
        ", timed_out=True) from None\n", ") from None\n", 1))], "test_recorder_tells_a_timeout_from_a_cut_off"),
    ("M161 测试节点停下时丢掉 UDP 口里已经到了、还没读的包", [("tools/check_real_routes.py", lambda s: s.replace(
        "                if self._closing.is_set():\n                    # stop()", "                if self._closing.is_set():\n                    return\n                    # stop()", 1))],
     "test_recorder_stop_keeps_udp_packets_already_received"),
    ("M162 DNS 替身一停下就不收了（socket 里已经排着的查询不处理）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        self.sock.settimeout(STUB_POLL)\n        while True:\n", "        self.sock.settimeout(STUB_POLL)\n        while not self._dns_stop_event.is_set():\n", 1))],
     "test_close_stubs_waits_for_a_query_already_received"),
    # 2026-10-15（r19 送审稿，GPT 审核 r18 的 R18-F01–F03）
    ("M163 DNS 替身的停止标记又叫 _stop（盖住 Python 3.12 及以前 Thread 自己的 _stop 方法）", [("tools/check_real_routes.py",
        lambda s: s.replace("self._dns_stop_event", "self._stop"))], "test_threads_do_not_shadow_thread_internals"),
    ("M164 测试节点停下时又不看控制连接（断开以后才到的 UDP 包也记下）", [("tools/check_real_routes.py", lambda s: s.replace(
        "                    while not self._control_closed(c):\n", "                    while True:\n", 1))],
     "test_recorder_stop_ignores_udp_packets_after_the_control_connection_closed"),
    ("M165 sing-box 的查询和连接又放在同一遍里", [("tools/check_real_routes.py", lambda s: s.replace(
        "    if targets and dns_cases:\n        _, dns_got = _singbox_run(", "    if False:\n        _, dns_got = _singbox_run(", 1))],
     "test_singbox_probe_runs_queries_and_connections_separately"),
    ("M166 不应答的那一遍以外，拿到 fake-ip 的查询也只记收到它的替身", [("tools/check_real_routes.py", lambda s: s.replace(
        "    if hold and asked:\n        return \"+\".join(asked)\n", "    if asked:\n        return \"+\".join(asked)\n", 1))],
     "test_dns_attribution_uses_name_and_type_after_stubs_stop"),
    # 2026-10-17（GPT 审核 r19 送审稿的 R19-F01、R19-S01）
    ("M167 停下时清 UDP 队列又只在开头看一次控制连接（清到一半断开以后的包也记下）", [("tools/check_real_routes.py", lambda s: s.replace(
        "                    while not self._control_closed(c):\n                        if not select.select([u], [], [], 0)[0]:\n",
        "                    if self._control_closed(c):\n                        return\n                    while True:\n"
        "                        if not select.select([u], [], [], 0)[0]:\n", 1))],
     "test_recorder_stop_ignores_udp_packets_after_the_control_connection_closes_mid_drain"),
    ("M168 查询用例的去向只看名字、不看类型（审核报告里那一处改法）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        asked = [k for k, v in stubs.items() if key in v.seen]\n",
        "        asked = [k for k, v in stubs.items() if any(q == key[0] for q, qt in v.seen)]\n", 1))],
     "test_dns_attribution_uses_the_real_stubs_after_they_stop"),
    ("M169 替身没停下也认查询的去向", [("tools/check_real_routes.py", lambda s: s.replace(
        "    if not all(st.stopped for st in stubs.values()):\n", "    if False:\n", 1))],
     "test_dns_attribution_uses_the_real_stubs_after_they_stop"),
    ("M170 sing-box 在替身停下以前就认查询的去向", [("tools/check_real_routes.py", lambda s: s.replace(
        "        close_stubs(stubs.values())                    # 内核停了：替身把已经收到的处理完、线程结束，再汇总（R17-F01）\n        dns_got = _attribute_dns(dns_cases, answers, stubs, fake_net, hold)\n",
        "        dns_got = _attribute_dns(dns_cases, answers, stubs, fake_net, hold)\n        close_stubs(stubs.values())                    # 内核停了：替身把已经收到的处理完、线程结束，再汇总（R17-F01）\n", 1))],
     "test_every_dns_stub_is_closed_through_close_stubs"),
    # ---- 简易版（2026-10-21，docs/10）----
    ("M171 简易版的地区组用了严的筛选（只收名字只指向本地区的，人来选的组应该用宽的）", [("generator/groups.py", lambda s: s.replace(
        '            nodes=NodeFilter(label=r["id"], regex=node_rx[r["id"]]),\n            comment="手选：',
        '            nodes=NodeFilter(label=r["id"], regex=node_rx_strict[r["id"]]),\n            comment="手选：', 1))],
     "test_region_groups_list_the_nodes_of_their_own_region"),
    ("M172 简易版的国外默认漏了全部节点（只剩七个地区）", [("generator/groups.py", lambda s: s.replace(
        '        if role == "foreign_default":\n            spec.nodes = NodeFilter(label=ALL_LABEL, regex=m.short_rx.any)\n',
        '        if False:\n            spec.nodes = NodeFilter(label=ALL_LABEL, regex=m.short_rx.any)\n', 1))],
     "test_foreign_default"),
    ("M173 全部节点那条正则不再排除提示行常用词（剩余流量这类会混进国外默认）", [("generator/regions.py", lambda s: s.replace(
        "        weak = self.weak()\n        if weak is not None:\n            sign = _alt([self.txt(s.ids + [s.other.id]), self.any_flag()])",
        "        weak = self.weak()\n        if False:\n            sign = _alt([self.txt(s.ids + [s.other.id]), self.any_flag()])", 1))],
     "test_info_lines_and_placeholders"),
    ("M174 境外DNS 用宽的筛选（说不清落地的节点也进来）", [("generator/groups.py", lambda s: s.replace(
        '                             any_of=tuple(node_rx_strict[r["id"]] for r in m.regions)),',
        '                             any_of=tuple(node_rx[r["id"]] for r in m.regions)),', 1))],
     "test_foreign_dns_group"),
    ("M175 境外DNS 也收其他地区的节点（可能有回国节点）", [("generator/groups.py", lambda s: s.replace(
        '                             any_of=tuple(node_rx_strict[r["id"]] for r in m.regions)),',
        '                             any_of=tuple(node_rx_strict[r["id"]] for r in m.regions) + (node_rx[m.other_region["id"]],)),', 1))],
     "test_foreign_dns_group"),
    ("M176 mihomo 简易版的境外 DNS 地址不写 #境外DNS（又跟着国外默认走）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '([u + "#" + dns_group for u in foreign] if dns_group else foreign)', 'foreign', 1))],
     "test_mihomo_unmatched_names_ask_only_the_foreign_doh"),
    ("M177 mihomo 简易版没有把 GEO 数据的下载交给境外DNS", [("generator/emit_mihomo.py", lambda s: s.replace(
        "    if dns_group:\n        # 内核按规则下载 GEO 数据", "    if False:\n        # 内核按规则下载 GEO 数据", 1))],
     "SameAsFullOutsideGroups.test_mihomo"),
    ("M178 mihomo 简易版订阅上的检查间隔仍是完整版的 300 秒", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    return m.simple["health_check_interval_s"] if simple else m.hc["interval_s"]\n', '    return m.hc["interval_s"]\n', 1))],
     "test_mihomo_provider_health_check_matches_groups"),
    ("M179 境外DNS 不藏起来", [("generator/groups.py", lambda s: s.replace(
        '            name=sp["foreign_dns_group"], kind="url-test", role="foreign_dns", hidden=True,',
        '            name=sp["foreign_dns_group"], kind="url-test", role="foreign_dns", hidden=False,', 1))],
     "test_foreign_dns_group"),
    ("M180 mihomo 的境外DNS 不写 max-failed-times（几个连接接连失败也不马上重测）", [("generator/emit_mihomo.py", lambda s: s.replace(
        "    elif g.max_failed_times:\n", "    elif False:\n", 1))],
     "test_foreign_dns_group"),
    ("M181 sing-box 简易版的境外 DNS 和规则集下载仍经国外默认", [("generator/emit_singbox.py", lambda s: s.replace(
        '    via = m.simple["foreign_dns_group"] if simple else "国外默认"     # 境外 DNS 和规则集下载走的出站\n',
        '    via = "国外默认"\n', 1))],
     "test_singbox_unmatched_names_ask_only_dns_foreign"),
    ("M182 sing-box 的 idle_timeout 照旧 30 分钟（检查间隔 1 小时时内核起不来）", [("generator/emit_singbox.py", lambda s: s.replace(
        '    return "30m" if interval_s <= 1800 else f"{interval_s}s"\n', '    return "30m"\n', 1))],
     # r21 起简易版“境外DNS”是 600 秒（idle_timeout 本来就是 30 分钟），这个变异只在直接查换算的那项测试上看得出来（r21 的“未见预期信息”）
     "test_duration_parser"),
    ("M183 sing-box 的国外默认在没有节点时也塞一个占位出站", [("generator/emit_singbox.py", lambda s: s.replace(
        "            members += pick(g.nodes, allow_empty=bool(members))\n", "            members += pick(g.nodes)\n", 1))],
     "test_foreign_default"),
    ("M184 Stash 的国外默认不排除占位节点，生成时的核对也去掉", [("generator/emit_stash.py", lambda s: s.replace(
        "    if nf.label == ALL_LABEL:\n        return exclude_builtins(exclude_placeholders(m, nf.final_regex()))\n",
        "    if nf.label == ALL_LABEL:\n        return exclude_builtins(nf.final_regex())\n", 1).replace(
        "        if g.members:\n            if hit:\n", "        if g.members:\n            if False:\n", 1))],
     "test_generated_outputs_pass_the_structure_check"),
    ("M185 Quantumult X 把 server-tag-regex 写在写明的成员前面", [("generator/emit_qx.py", lambda s: s.replace(
        # 2026-12-17 按家宽版以后的写法改：中间多了家宽版那两行；2026-12-22 又多了简易版占位那两行，照留
        '            parts.append(g.placeholder)\n        if g.nodes is not None:\n'
        '            parts.append(f"server-tag-regex={_regex(g.nodes, simple, g.placeholder)}")\n',
        '            parts.append(g.placeholder)\n        if g.nodes is not None:\n'
        '            parts.insert(0, f"server-tag-regex={_regex(g.nodes, simple, g.placeholder)}")\n', 1))],
     "test_simple.Verifier.test_generated_outputs_pass"),      # 写完整编号：test_strict 里有同名的方法（R22-F16）
    ("M186 Loon 的国外默认漏了 F-ALL（有写明的成员时不再接筛选）", [("generator/emit_loon.py", lambda s: s.replace(
        # 2026-12-17 按家宽版以后的写法改：这几行挪进了“不是家宽版”那一支，多缩进一层
        "            if g.nodes is not None:\n                members.append(_filter_name(g.nodes))\n",
        "            if g.nodes is not None and not g.members:\n                members.append(_filter_name(g.nodes))\n", 1))],
     "test_foreign_default"),
    ("M187 写盘前检查又悄悄跳过新文件名（以前按完整文件名认）", [("generator/verify.py", lambda s: s.replace(
        "    m = CONFIG_NAME.match(base)\n    if not m:\n        return None\n",
        '    m = CONFIG_NAME.match(base)\n    if not m or "-simple" in base:\n        return None\n', 1).replace(
        '            if base.endswith(CONFIG_SUFFIXES) and base != "manifest.json":\n', "            if False:\n", 1))],
     "test_simple_files_are_not_skipped"),
    ("M188 写盘前检查不管 DNS 地址后面的 #组名 是不是真有这个组（mihomo 会把它当网卡名）", [("generator/verify.py", lambda s: s.replace(
        '            if "=" not in part and part not in known | {"RULES"}:\n', "            if False:\n", 1))],
     "test_layout_breakage_is_caught"),
    ("M189 写盘前检查不管 sing-box 的检查间隔超过 idle_timeout", [("generator/verify.py", lambda s: s.replace(
        "            elif iv > idle:\n", "            elif False:\n", 1))],
     "test_layout_breakage_is_caught"),
    ("M190 漏生成一份简易版（Stash 简易版的严格版）", [("build.py", lambda s: s.replace(
        '    "stash/stash-simple-strict.yaml": lambda m, p: emit_stash.build(m, p, strict=True, simple=True),\n', "", 1))],
     "test_every_full_output_has_a_simple_one"),
    ("M191 测试按简易版自己的名字查期望（简易版的严格版用了标准版的期望）", [("tests/helpers.py", lambda s: s.replace(
        "    if full_of(client) in pc:\n        return pc[full_of(client)]\n", "", 1))],
     "test_family_and_expectation_lookup"),
    ("M192 简易版的检查间隔不再要求不少于 60 秒", [("generator/model.py", lambda s: s.replace(
        'isinstance(iv, bool) or iv < 60):', 'isinstance(iv, bool) or iv < 0):', 1))],
     "test_bad_values_are_rejected"),
    ("M193 简易版的文件头不写“简易版”", [("generator/emit_loon.py", lambda s: s.replace(
        '    if simple:\n        L += simple_header(m, "loon-strict.conf" if strict else "loon.conf")\n', "", 1))],
     "test_simple_header"),
    ("M194 写盘前检查不再核对国外默认的七个地区", [("generator/verify.py", lambda s: s.replace(
        '    elif fd["kind"] != "select" or sorted(fd["members"]) != sorted(regions) or not fd["nodes"]:\n',
        '    elif fd["kind"] != "select":\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M195 简易版的节点转换只避开完整版的组名（节点叫“境外DNS”时简易版 sing-box 重名）", [("generator/emit_singbox.py", lambda s: s.replace(
        '    groups = build_groups(m, MODES, "simple", foreign_dns=True) if simple else build_groups(m, MODES)\n',
        "    groups = build_groups(m, MODES)\n", 1))],
     "test_reserved_tags_per_layout"),
    # 2026-12-22 改到 Loon 上：mihomo 的生成器碰到这种组直接报错，测试只会“出错”、不是断言失败，不算发现
    ("M196 简易版的地区组嵌套了组（不再只按节点筛选；Loon）", [("generator/emit_loon.py", lambda s: s.replace(
        '            if simple and g.placeholder:\n',
        '            if simple and g.role == "region_simple":\n                members.append("PayPal·美国固定")\n'
        '            if simple and g.placeholder:\n', 1))],
     "test_region_groups_list_the_nodes_of_their_own_region"),
    # ---- 2026-10-23：处理 GPT 对简易版送审稿的审核（R20-F01、R20-F02，docs/08 第 17 轮）----
    ("M197 完整版的节点转换也避开简易版的组名（送审稿的写法：节点叫“境外DNS”时完整版改名，R20-F02）", [("generator/emit_singbox.py", lambda s: s.replace(
        '    groups = build_groups(m, MODES, "simple", foreign_dns=True) if simple else build_groups(m, MODES)\n',
        '    groups = build_groups(m, MODES) + build_groups(m, MODES, "simple", foreign_dns=True)\n', 1))],
     "test_full_version_keeps_r19_names"),
    ("M198 build.py 的简易版沿用完整版转换好的节点（不另转换）", [("build.py", lambda s: s.replace(
        "            s_converted, _, s_renamed = nodeconv.convert(proxies, emit_singbox.reserved_tags(pmodel, simple=True))\n",
        "            s_converted, s_renamed = converted, renamed\n", 1))],
     "test_full_version_keeps_r19_names"),
    ("M199 节点转换报告不写简易版不同的地方", [("build.py", lambda s: s.replace(
        "            lines += emit_singbox.simple_conversion_notes(", "            _ = emit_singbox.simple_conversion_notes(", 1))],
     "简易版（sing-box-simple-*.json）和完整版不同的地方"),
    ("M200 简易版的“境外DNS”没有节点时报告不提", [("generator/emit_singbox.py", lambda s: s.replace(
        '    if ob.get(dns_group, {}).get("outbounds") == [PLACEHOLDER_TAG]:\n', "    if False:\n", 1))],
     "test_report_says_when_the_foreign_dns_group_is_empty"),
    ("M201 Stash 简易版的组不写 interval（R20-F01：Stash 默认每 600 秒测一次；2026-10-31 起定的是每小时）", [("generator/emit_stash.py", lambda s: s.replace(
        '        d["interval"] = m.simple["stash_group_interval_s"]\n', "        pass\n", 1))],
     "interval: 3600"),
    ("M202 写盘前检查不再核对 Stash 简易版组上的 interval", [("generator/verify.py", lambda s: s.replace(
        '            if not isinstance(iv, int) or isinstance(iv, bool) or iv != spec["stash_interval_s"]:\n', "            if False:\n", 1))],
     "test_layout_breakage_is_caught"),
    # ---- 2026-10-31：使用者定的第 23 项 ③ 和 Stash 的测速（docs/00 最后一节）----
    ("M203 Stash 完整版的选择组又不写 interval（按默认每 600 秒测速；使用者定的是不测）", [("generator/emit_stash.py", lambda s: s.replace(
        '    elif g.kind == "select":\n        d["interval"] = hc["stash_select_interval_s"]\n', "", 1))],
     "test_stash_group_intervals"),
    ("M204 写盘前检查不再核对 Stash 完整版选择组的 interval", [("generator/verify.py", lambda s: s.replace(
        '            if g.get("type") == "select" and not (ok_int and iv < 0):\n', "            if False:\n", 1))],
     "test_select_group_that_benchmarks"),
    ("M205 Stash 完整版的自动类组也关掉定时测速（同一地区里就不会自动换节点）", [("generator/emit_stash.py", lambda s: s.replace(
        '        d["interval"] = hc["interval_s"]\n', '        d["interval"] = hc["stash_select_interval_s"]\n', 1))],
     "test_groups_are_the_mihomo_groups"),
    ("M206 写盘前检查不再核对 Stash 完整版自动类组的 interval", [("generator/verify.py", lambda s: s.replace(
        '            if g.get("type") in ("url-test", "fallback", "load-balance") and not (ok_int and iv > 0):\n', "            if False:\n", 1))],
     "test_auto_group_without_benchmark"),
    ("M207 sing-box 简易版的“境外DNS”仍用 mihomo 的 1 小时（第 23 项定的是 10 分钟）", [("generator/emit_singbox.py", lambda s: s.replace(
        '            iv = m.simple["singbox_foreign_dns_interval_s"] if g.role == "foreign_dns" else (g.interval_s or hc["interval_s"])\n',
        '            iv = g.interval_s or hc["interval_s"]\n', 1))],
     "test_foreign_dns_group"),
    ("M208 写盘前检查不再核对 sing-box 简易版“境外DNS”的间隔", [("generator/verify.py", lambda s: s.replace(
        '            if o["tag"] == dns_group and _duration_s(o.get("interval") or "") != spec["singbox_dns_interval_s"]:\n',
        "            if False:\n", 1))],
     "test_layout_breakage_is_caught"),
    ("M209 规则源不再校验 Stash 组上的间隔（写成 0、小数、布尔值也接受）", [("generator/model.py", lambda s: s.replace(
        "    if not isinstance(iv, int) or isinstance(iv, bool) or 0 <= iv < 60:\n", "    if False:\n", 1))],
     "test_bad_values_are_rejected"),
    # ---- 2026-10-31：处理 GPT 对 r21 送审稿的审核（建议：规则源这一层也只收负数，docs/08 第 19 轮）----
    ("M210 规则源又接受 Stash 完整版选择组的正数间隔（要等写盘前检查才报）", [("generator/model.py", lambda s: s.replace(
        "        if not isinstance(iv, int) or isinstance(iv, bool) or iv >= 0:\n", "        if not isinstance(iv, int) or isinstance(iv, bool) or iv == 0:\n", 1))],
     "test_select_interval_in_the_source_must_be_negative"),
    # 2026-11-18 全项目复核（docs/08 第 21 轮）F01–F04、F08、F09：每一处改动各改回去一次
    ("M211 Trojan 又照订阅里的 tls: false 关掉 TLS（F01）", [("generator/nodes.py", lambda s: s.replace(
        '        ob["tls"] = _forced_tls(d, used, notes, "Trojan")\n',
        '        ob["tls"] = _tls(d, used, sni_key="sni", default_enabled=True)\n', 1))],
     "test_tls_only_protocols_keep_tls_whatever_the_subscription_says"),
    ("M212 写盘前检查不再核对只能走 TLS 的节点开没开 TLS（F01）", [("generator/verify.py", lambda s: s.replace(
        '    if t in ("trojan", "hysteria2", "tuic", "anytls") and not', '    if False and t in ("trojan", "hysteria2", "tuic", "anytls") and not', 1))],
     "test_detects_node_outbounds_that_lose_tls_or_cannot_start"),
    ("M213 布尔字段又按 Python 的真假读（带引号的 \"false\" 当成开，F02 的同一类）", [("generator/nodes.py", lambda s: s.replace(
        "    if isinstance(v, int):\n        return v != 0\n", "    if isinstance(v, int):\n        return v != 0\n    return bool(v)\n", 1))],
     "test_boolean_fields_must_really_be_booleans"),
    ("M214 skip-cert-verify 又按 Python 的真假读（\"false\" 反而跳过证书校验，F02）", [("generator/nodes.py", lambda s: s.replace(
        '    insecure = _bool(d, used, "skip-cert-verify", False)\n', '    insecure = bool(_take(d, used, "skip-cert-verify", False))\n', 1))],
     "test_boolean_fields_must_really_be_booleans"),
    ("M215 写盘前检查不再核对 tls.insecure 的写法（F02）", [("generator/verify.py", lambda s: s.replace(
        '    if isinstance(tls, dict) and "insecure" in tls and tls["insecure"] is not True:',
        '    if False and isinstance(tls, dict) and "insecure" in tls and tls["insecure"] is not True:', 1))],
     "test_detects_node_outbounds_that_lose_tls_or_cannot_start"),
    ("M216 packet-encoding 的 packet 又原样写给 sing-box（F03）", [("generator/nodes.py", lambda s: s.replace(
        'PACKET_ENCODING = {"packetaddr": "packetaddr", "packet": "packetaddr", "xudp": "xudp"}',
        'PACKET_ENCODING = {"packetaddr": "packetaddr", "packet": "packet", "xudp": "xudp"}', 1))],
     "test_packet_encoding_values"),
    ("M217 写盘前检查不再核对 packet_encoding（F03）", [("generator/verify.py", lambda s: s.replace(
        '    if t in ("vmess", "vless") and o.get("packet_encoding", "") not in', '    if False and t in ("vmess", "vless") and o.get("packet_encoding", "") not in', 1))],
     "test_detects_node_outbounds_that_lose_tls_or_cannot_start"),
    ("M218 Copilot 网页实时连接的 7 个主机又不收（F04）", [("source/services/ai.yaml", lambda s: re.sub(
        r"      - \{domain: production-copilot-host[^\n]*\n", "", s))],
     "production-copilot-host.webpubsub.azure.com"),
    ("M219 Copilot 收了整个 webpubsub.azure.com 后缀（官方说不要放行整个后缀，F04）", [("source/services/ai.yaml", lambda s: s.replace(
        "      - {domain: production-copilot-host.webpubsub.azure.com, ev: ghcopilot-net}\n",
        "      - {suffix: webpubsub.azure.com, ev: ghcopilot-net}\n", 1))],
     "example-tenant.webpubsub.azure.com"),
    ("M220 私密目录里不是这一次生成的文件又不登记（F08）", [("build.py", lambda s: s.replace(
        "    if not os.path.isdir(pdir):\n        return {}\n", "    if True:\n        return {}\n", 1))],
     "test_files_not_refreshed_are_listed_and_kept"),
    ("M221 私密目录里有旧文件时终端不再提示（F08）", [("build.py", lambda s: s.replace(
        "    if not_refreshed:\n        print(f\"注意：", "    if False:\n        print(f\"注意：", 1))],
     "test_no_private_inputs_this_time"),
    ("M222 临时文件又等写完才登记（写到一半出错时留下半成品，F09）", [("build.py", lambda s: s.replace(
        '            staged.append((path, tmp))     # 先登记再写：写到一半出错（例如磁盘写满）时这个半成品也会被删掉（全项目复核 F09）\n',
        '', 1).replace(
        '                f.write(text)\n    except Exception:\n',
        '                f.write(text)\n            staged.append((path, tmp))\n    except Exception:\n', 1))],
     "test_failure_in_the_middle_of_a_write_leaves_no_temp_file"),
    ("M223 .gitignore 又只认点开头的临时文件名（F09）", [(".gitignore", lambda s: s.replace(
        "*.new-*\n*.bak-*\n", ".new-*\n.bak-*\n", 1))],
     "test_git_really_ignores_them"),
    # 第 32 轮 R06 起提示在逐个节点的 try 里先格式化好（hints），try 外面再并进报告
    ("M224 只能走 TLS 的节点写了 tls: false 时报告里不再提（F01）", [("generator/nodes.py", lambda s: s.replace(
        "        report += hints\n", "", 1))],
     "test_tls_only_protocols_keep_tls_whatever_the_subscription_says"),
    # 2026-11-18 F03 的同一类自查、第二份复核（C1、C2、C3、C5、C7、C9）、第三份复核（F01–F06）、使用者给的 Claude 域名
    ("M225 原样写给 sing-box 的取值又不核对（加密方式、flow、指纹……）", [("generator/nodes.py", lambda s: s.replace(
        "def _enum(v, allowed: set, key: str):\n", "def _enum(v, allowed: set, key: str):\n    return v\n", 1))],
     "test_values_singbox_does_not_accept_are_skipped"),
    ("M226 client-fingerprint 写 none 又原样写成 uTLS 指纹", [("generator/nodes.py", lambda s: s.replace(
        '    if cf in (None, "", "none"):\n', '    if cf in (None, ""):\n', 1))],
     "test_values_singbox_does_not_accept_are_skipped"),
    ("M227 Reality 没有指纹也照样转换（sing-box 建出站报错）", [("generator/nodes.py", lambda s: s.replace(
        "    if reality and not cf:\n", "    if False and reality and not cf:\n", 1))],
     "test_reality_needs_a_fingerprint_a_public_key_and_a_hex_short_id"),
    ("M228 写盘前检查不再核对 sing-box 不认的取值", [("generator/verify.py", lambda s: s.replace(
        "        if value is not None and value not in allowed:\n", "        if False and value is not None and value not in allowed:\n", 1))],
     "test_detects_values_singbox_does_not_accept"),
    ("M229 Reality 的 short-id 留空又写成 \"None\"（第二份复核 C2）", [("generator/nodes.py", lambda s: s.replace(
        '        sid = "" if sid is None else _text(sid, "reality-opts.short-id")\n', '        sid = str(sid)\n', 1))],
     "test_reality_needs_a_fingerprint_a_public_key_and_a_hex_short_id"),
    ("M230 Hysteria2 的 ports 又只按逗号分（单个端口、斜杠都转错，第二份复核 C2）", [("generator/nodes.py", lambda s: s.replace(
        '    items = [x.strip() for x in re.split(r"[,/]", text) if x.strip()]\n', '    return [x.strip().replace("-", ":") for x in text.split(",")]\n', 1))],
     "test_hysteria2_ports_and_hop_interval_like_mihomo"),
    ("M231 不管什么出站都写 multiplex（第二份复核 C2）", [("generator/nodes.py", lambda s: s.replace(
        '        if ob["type"] not in MULTIPLEX_TYPES:\n', '        if False and ob["type"] not in MULTIPLEX_TYPES:\n', 1))],
     "test_multiplex_only_where_singbox_has_it"),
    ("M232 订阅又按 PyYAML 的 YAML 1.1 读法解析（第二份复核 C3）", [("generator/nodes.py", lambda s: s.replace(
        "    loader = SubscriptionLoader(text)\n",
        "    loader = SubscriptionLoader(text)\n    loader.yaml_implicit_resolvers = yaml.SafeLoader.yaml_implicit_resolvers\n", 1))],
     "test_subscription_is_parsed_like_mihomo"),
    ("M233 文字字段遇到小数、日期也照样写成文字（第二份复核 C3）", [("generator/nodes.py", lambda s: s.replace(
        "    if isinstance(v, int) and not isinstance(v, bool):\n", "    if not isinstance(v, bool):\n", 1))],
     "test_subscription_is_parsed_like_mihomo"),
    ("M234 Loon 的 ip-mode 又写成 ipv4-only（第二份复核 C1）", [("generator/emit_loon.py", lambda s: s.replace(
        '"ip-mode = " + ("dual" if dns["ipv6_answers"] else "v4-only"),', '"ip-mode = " + ("dual" if dns["ipv6_answers"] else "ipv4-only"),', 1))],
     "test_detects_loon_values_and_deprecated_parameters"),
    ("M235 写盘前检查不再核对 Loon 的取值和已弃用参数（第二份复核 C1、C7）", [("generator/verify.py", lambda s: s.replace(
        "        if key in LOON_ENUMS and value not in LOON_ENUMS[key]:\n", "        if False:\n", 1).replace(
        "        if key in LOON_DEPRECATED:\n", "        if False:\n", 1))],
     "test_detects_loon_values_and_deprecated_parameters"),
    ("M236 mihomo 又只按路由去重以后的名单写国内 DNS（联网检测域名落到境外 DNS，第三份复核 F01）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        if "suffix" in x and x["suffix"] in lan_sfx:\n            continue\n',
        '        if "suffix" in x and x["suffix"] in lan_sfx or (("suffix" if "suffix" in x else "domain"), x.get("suffix") or x.get("domain")) in {(r.kind, r.value) for r in plan.lan}:\n            continue\n', 1))],
     "test_every_real_ip_name_goes_to_domestic_dns_on_mihomo"),
    ("M237 mihomo 的 DNS 分层又不看固定直连的服务（第三份复核 F03）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    fixed_direct = [r for r in plan.lan_for("mihomo") if r.service != "lan" and r.target == "DIRECT"]', '    fixed_direct = []  #', 1))],
     "test_local_direct_rule_under_a_proxied_product_uses_domestic_dns"),
    ("M238 sing-box 又不开 reverse_mapping（第三份复核 F04）", [("generator/emit_singbox.py", lambda s: s.replace(
        '        "reverse_mapping": True,\n', '', 1))],
     "test_singbox_maps_real_addresses_back_to_names"),
    ("M239 规则源又不拦和要真实地址的名单冲突的规则（第三份复核 F03）", [("generator/model.py", lambda s: s.replace(
        "            if (r.kind, r.value) in real_keys:\n", "            if False:\n", 1))],
     "test_rules_clashing_with_the_real_ip_list_are_rejected"),
    ("M240 “港台 / 港新”又不是香港的词（港台中转进香港自动组，第二份复核 C5）", [("source/regions.yaml", lambda s: s.replace(
        "            港台, 港臺, 港新]\n", "            ]\n", 1))],
     "港台中转 01"),
    ("M241 单个字的“港”又只排除日韩美（第二份复核 C5）", [("source/regions.yaml", lambda s: s.replace(
        "'(?<!香)港(?![日韩韓美台臺新坡德英法欧歐])'", "'(?<!香)港(?![日韩韓美])'", 1))],
     "test_single_character_hk_word_is_not_counted_inside_a_longer_word"),
    ("M242 繁体“臺中”又是普通的词（“港臺中繼”“多平臺中轉”当成台湾）", [("source/regions.yaml", lambda s: s.replace(
        "    words: [台北, 臺北, 新北, 台南, 臺南,", "    words: [台北, 臺北, 新北, 臺中, 台南, 臺南,", 1).replace(
        "      - '臺中(?![转轉继繼])'", "", 1))], "test_regions.HandWrittenExpectations.test_composed_regex"),
    ("M243 使用者给的 Claude 域名又不收", [("source/services/ai.yaml", lambda s: re.sub(
        r"      - \{suffix: [a-z.]+, ev: owner-claude-domains\}\n", "", s))],
     "claude.dev"),
    ("M244 Max 又漏了 discomax.com（第二份复核 C4）", [("source/services/streaming.yaml", lambda s: re.sub(
        r"      - \{suffix: discomax\.com[^\n]*\n", "", s))],
     "discomax.com"),
    ("M245 Cursor 的新登录域名 spacexsi.com 又不收（第三份复核 F02）", [("source/services/ai.yaml", lambda s: re.sub(
        r"      - \{suffix: spacexsi\.com[^\n]*\n", "", s))],
     "accounts.spacexsi.com"),
    ("M246 SOCKS5 接收端拒绝以后又直接关（发 RST，第二份复核 C9、第三份 F05）", [("tools/check_real_routes.py", lambda s: s.replace(
        "        finally:\n            _close_gently(c)\n", "        finally:\n            c.close()\n", 1))],
     "test_refusal_ends_with_fin_not_rst"),
    ("M247 read_remote 又只认 os.sep（第三份复核 F06）", [("tools/real_data.py", lambda s: s.replace(
        '    if path.endswith(".txt") and "/Clash/" in path.replace("\\\\", "/"):', '    if path.endswith(".txt") and os.sep + "Clash" + os.sep in path:', 1))],
     "test_read_remote_recognises_clash_lists_with_either_slash"),
    ("M248 写盘前检查不再核对 multiplex 写在哪种出站上（第二份复核 C2）", [("generator/verify.py", lambda s: s.replace(
        '    if "multiplex" in o and t not in nodes.MULTIPLEX_TYPES', '    if False and "multiplex" in o and t not in nodes.MULTIPLEX_TYPES', 1))],
     "test_detects_values_singbox_does_not_accept"),
    # ---- 2026-11-19：r22 送审稿的两份审核（GPT 的 R22-F05–F16，另一个 AI 的 F01–F03；docs/08 第 24、25 轮）。
    # 验包、打包脚本（R22-F01–F03）的改动由 handoff/release/selftest_package.py 管，不在这里
    ("M249 SS2022 的密钥又不核对（R22-F07；写盘前检查里同一个判据也关掉）", [("generator/nodes.py", lambda s: s.replace(
        '        problem = ss2022_key_problem(ob["method"], ob["password"])', '        problem = None', 1)), ("generator/verify.py", lambda s: s.replace(
        '        why = nodes.ss2022_key_problem(o.get("method"), o.get("password"))', '        why = None', 1))],
     "test_ss2022_keys_are_checked_like_singbox"),
    ("M250 写盘前检查不再核对 SS2022 的密钥（R22-F07）", [("generator/verify.py", lambda s: s.replace(
        '        why = nodes.ss2022_key_problem(o.get("method"), o.get("password"))', '        why = None', 1))],
     "test_ss2022_keys_are_checked_like_singbox"),
    ("M251 VMess 的 cipher 又不先转小写（R22-F08）", [("generator/nodes.py", lambda s: s.replace(
        '_text(cipher, "cipher").lower()', '_text(cipher, "cipher")', 1))],
     "test_values_are_normalized_like_mihomo_before_the_whitelist"),
    ("M252 VLESS 的 flow 又不按 mihomo 只取前 16 个字符（R22-F08）", [("generator/nodes.py", lambda s: s.replace(
        '            elif raw[:16] != b"xtls-rprx-vision":', '            elif raw != b"xtls-rprx-vision":', 1))],
     "test_values_are_normalized_like_mihomo_before_the_whitelist"),
    ("M253 不加引号写成数字的指纹又不先转成文字（R22-F08）", [("generator/nodes.py", lambda s: s.replace(
        '        cf = _text(cf, "client-fingerprint")', '        cf = cf', 1))],
     "test_values_are_normalized_like_mihomo_before_the_whitelist"),
    ("M254 VMess 的 auto 加 TLS 又照写 auto（sing-box 改成 zero，R22-F09）", [("generator/nodes.py", lambda s: s.replace(
        '            if ob["security"] == "auto":\n                # sing-box 1.14.1', '            if False:\n                # sing-box 1.14.1', 1))],
     "test_vmess_auto_with_tls_gets_an_explicit_cipher"),
    ("M255 写盘前检查不再核对 VMess 的 auto 加 TLS（R22-F09）", [("generator/verify.py", lambda s: s.replace(
        '    if t == "vmess" and o.get("security", "auto") == "auto"', '    if False and t == "vmess"', 1))],
     "test_vmess_auto_with_tls_gets_an_explicit_cipher"),
    ("M256 TUIC、Hysteria2 又写 uTLS 指纹（QUIC 上一连就报错，R22-F10）", [("generator/nodes.py", lambda s: s.replace(
        '    if quic:\n        # TUIC、Hysteria2 走 QUIC', '    if False:\n        # TUIC、Hysteria2 走 QUIC', 1))],
     "test_quic_protocols_do_not_get_utls"),
    ("M257 写盘前检查不再核对 QUIC 出站上的 uTLS（R22-F10）", [("generator/verify.py", lambda s: s.replace(
        '    if t in ("tuic", "hysteria2") and isinstance(utls, dict)', '    if False and isinstance(utls, dict)', 1))],
     "test_quic_protocols_do_not_get_utls"),
    ("M258 五个旧版 Chrome 指纹不再在报告里说明（R22-F11）", [("generator/nodes.py", lambda s: s.replace(
        '        if cf in UTLS_SINGBOX_CHROME_ALIASES and notes is not None:', '        if False:', 1))],
     "test_legacy_chrome_fingerprints_are_kept_with_a_note"),
    ("M259 整数字段又把 true / false 当成数字（port: true 成了 1，R22-F14）", [("generator/nodes.py", lambda s: s.replace(
        '    if isinstance(v, bool):\n        raise Unsupported(f"{key} 应该是数字', '    if False:\n        raise Unsupported(f"{key} 应该是数字', 1))],
     "test_integer_fields_are_read_like_go"),
    ("M260 带引号的端口又按十进制读（\"0100\" 成了 100，R22-F14）", [("generator/nodes.py", lambda s: s.replace(
        '        n = _go_parse_int(v)\n', '        n = int(v, 10) if re.fullmatch(r"[0-9]+", v) else _go_parse_int(v)\n', 1))],
     "test_integer_fields_are_read_like_go"),
    ("M261 Hysteria2 不加引号的 password: 0 又被当成缺密码（另一个 AI 的 F03）", [("generator/nodes.py", lambda s: s.replace(
        '        pw = _take(d, used, "password")\n        if pw is None or pw == "":\n            pw = _take(d, used, "auth")\n',
        '        pw = _take(d, used, "password") or _take(d, used, "auth")\n', 1))],
     "test_integer_fields_are_read_like_go"),
    ("M262 超过 64 位的整数又留成整数（mihomo 读成小数，R22-F12）", [("generator/nodes.py", lambda s: s.replace(
        '        if n > limit:\n            return None\n', '        if False:\n            return None\n', 1))],
     "test_scalars_are_resolved_like_go_yaml"),
    ("M263 不存在的日期（2026-02-30）又读成日期（R22-F12）", [("generator/nodes.py", lambda s: s.replace(
        '            return datetime.date(y, mo, day)\n', '            return datetime.date(y, mo, min(day, 28))\n', 1))],
     "test_scalars_are_resolved_like_go_yaml"),
    ("M264 同一张表里重复的键又不查（悄悄用后一个值，R22-F13）", [("generator/nodes.py", lambda s: s.replace(
        '                    found.append((key_node.value, seen[key_node.value], line))', '                    pass', 1))],
     "test_duplicate_keys_reject_the_subscription"),
    ("M265 只写给一个客户端的固定直连又写给全部客户端（R22-F05）", [("generator/model.py", lambda s: s.replace(
        '        return [r for r in self.lan if self.emitted_to(r, family)]', '        return list(self.lan)', 1))],
     "test_local_direct_rule_for_one_client_stays_on_that_client"),
    ("M266 固定直连整个盖住更具体的规则时不再报错（R22-F06）", [("generator/model.py", lambda s: s.replace(
        '                if hit:\n                    errors.append(f"[{s.id}] 的 {r.kind},{r.value} 交给 {s.group}，却整个落在',
        '                if False:\n                    errors.append(f"[{s.id}] 的 {r.kind},{r.value} 交给 {s.group}，却整个落在', 1))],
     "test_fixed_direct_rule_hiding_a_more_specific_rule_is_rejected"),
    ("M267 “港英 / 港德”又在完整的香港地名里命中（香港英皇道成了其他地区，R22-F15）", [("source/regions.yaml", lambda s: s.replace(
        "    - '(?<!香)港[德英法欧歐]'", "    - '港[德英法欧歐]'", 1))],
     "test_composed_regex"),
    ("M268 变异检查的预设文字又在全部输出里找（R22-F16）", [("tools/check_mutations.py", lambda s: s.replace(
        ' and text in section]\n', ' and text in out]\n', 1))],
     "test_expected_text_must_be_in_a_failure_of_its_own"),
    ("M269 变异检查的预设测试名又按开头匹配（R22-F16）", [("tools/check_mutations.py", lambda s: s.replace(
        '("." + k[1]).endswith("." + test if test else "")', '"." + test in "." + k[1]', 1))],
     "test_expected_test_name_must_match_exactly"),
    # 2026-11-19 交第二份送审稿前自查：重复键只在 mihomo 查的地方查、合并展开之前查；日期只认 0–9
    ("M270 重复键又查整份订阅（proxy-groups、不认识的键里的重复也整份不转换）", [("generator/nodes.py", lambda s: s.replace(
        '        top(root)\n        eff = effective_proxies(root, set())\n        if eff is not None:\n            walk(eff)\n',
        '        walk(root)\n', 1))],
     "test_duplicate_keys_are_checked_where_mihomo_checks_them"),
    ("M271 重复键又在构造以后查（合并展开以后，盖掉继承来的键被当成重复）", [("generator/nodes.py", lambda s: s.replace(
        '        dups = duplicate_keys(root)\n', '        loader.construct_document(root)\n        dups = duplicate_keys(root)\n', 1))],
     "test_duplicate_keys_are_checked_where_mihomo_checks_them"),
    ("M272 日期又认全角数字（Python 的 \\d，Go 只认 0–9）", [("generator/nodes.py", lambda s: s.replace(
        '    if not re.match(r"[0-9]{4}-", s):', '    if not re.match(r"\\d{4}-", s):', 1).replace(
        're.compile(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})()()()()"))', 're.compile(r"(\\d{4})-(\\d{1,2})-(\\d{1,2})()()()()"))', 1))],
     "test_scalars_are_resolved_like_go_yaml"),
    # ---- 2026-12-06：GPT 审核 r22 第二份送审稿（A01–A10）、另一个 AI 的 F-T / F-N、使用者定的节点 DNS 和 Apple 两组 ----
    ("M273 udp-over-tcp-version 写 256 这种值又照抄（整份 SFA 配置启动不了，A01）", [("generator/nodes.py", lambda s: s.replace(
        '        if v not in (0, 1, 2):\n', '        if False:\n', 1))],
     "test_uot_version_like_mihomo"),
    ("M274 udp-over-tcp-version 没写时又填 2（mihomo 用的是 1，A01）", [("generator/nodes.py", lambda s: s.replace(
        '"version": v or 1}', '"version": v or 2}', 1))],
     "test_uot_version_like_mihomo"),
    ("M275 Hysteria2 带宽写成小数又直接 int()（无穷大抛 OverflowError，A02）", [("generator/nodes.py", lambda s: s.replace(
        '    if isinstance(v, float):\n        notes.append(f"{key} 写成了小数',
        '    if isinstance(v, float):\n        return int(v)\n    if False:\n        notes.append(f"{key} 写成了小数', 1))],
     "test_bad_values_skip_one_node_not_the_whole_config"),
    ("M276 单个节点的意外异常又漏过去（整份 SFA 配置都不生成，A02）", [("generator/nodes.py", lambda s: s.replace(
        '        except Exception as e:       # noqa: BLE001\n', '        except ZeroDivisionError as e:       # noqa: BLE001\n', 1))],
     "test_unexpected_error_skips_one_node"),
    ("M277 转完的出站又不做最后的类型检查（漏网的小数、日期写盘时整份出错，A02；写盘前检查里的那一道也关掉）", [("generator/nodes.py", lambda s: s.replace(
        '    _plain_json(ob, "出站")\n', '', 1)), ("generator/verify.py", lambda s: s.replace(
        "            nodes._plain_json(o, f\"节点 {o.get('tag')}\")\n", "            pass\n", 1))],
     "test_final_type_check_is_applied_to_every_node"),
    ("M278 列表字段写成单个文字又包成一项（mihomo 建不起这个节点，A03）", [("generator/nodes.py", lambda s: s.replace(
        '    if not isinstance(v, list):\n        raise Unsupported(f"{key} 要写成列表',
        '    if not isinstance(v, list):\n        v = [v]\n    if False:\n        raise Unsupported(f"{key} 要写成列表', 1))],
     "test_list_fields_must_be_lists"),
    ("M279 VLESS 的 flow 又按字符数算长度（mihomo 数的是 UTF-8 字节，A03）", [("generator/nodes.py", lambda s: s.replace(
        '            if len(raw) < 16:\n', '            if len(flow) < 16:\n', 1))],
     "test_vless_flow_length_in_utf8_bytes"),
    ("M280 要真实地址的名单又按五个客户端合起来去重（只写给 mihomo 的直连带走了别端的固定直连，A04）", [("generator/model.py", lambda s: s.replace(
        '        have = {r.key for r in self.lan_for(family)}\n', '        have = {r.key for r in self.lan}\n', 1))],
     "test_direct_service_for_one_client_does_not_drop_the_real_ip_rule_elsewhere"),
    ("M281 校验的固定直连又漏了局域网后缀（foo.localhost 交给国外默认被放行，A04）", [("generator/model.py", lambda s: s.replace(
        '    out = [("suffix", str(x).lower(), every, "局域网后缀（project.yaml 的 lan）") for x in lan["domain_suffix"]]\n',
        '    out = []\n', 1))],
     "test_lan_suffix_and_ip_ranges_count_as_fixed_direct"),
    ("M282 校验的固定直连又漏了局域网 IP 段（A04）", [("generator/model.py", lambda s: s.replace(
        '    out += [("ip4", c, every, "局域网 IPv4（project.yaml 的 lan）") for c in lan["ipv4"]]\n', '', 1))],
     "test_lan_suffix_and_ip_ranges_count_as_fixed_direct"),
    ("M283 校验的固定直连又漏了 DIRECT 服务自己的 IP 段（A04）", [("generator/model.py", lambda s: s.replace(
        'for s in m.services if s.group == "DIRECT" for r in s.rules if r.kind in ("domain", "suffix", "ip4", "ip6")]',
        'for s in m.services if s.group == "DIRECT" for r in s.rules if r.kind in ("domain", "suffix")]', 1))],
     "test_lan_suffix_and_ip_ranges_count_as_fixed_direct"),
    ("M284 校验的固定直连又不按客户端分（写给不同客户端的两条也报矛盾，A04）", [("generator/model.py", lambda s: s.replace(
        '    out += [(r.kind, r.value, set(s.clients or ALL_CLIENTS), f"[{s.id}]")',
        '    out += [(r.kind, r.value, every, f"[{s.id}]")', 1))],
     "test_lan_suffix_and_ip_ranges_count_as_fixed_direct"),
    ("M285 其他国家最外层的正则片段又算城市一级（“港德 日本 01”进了日本组，A05）", [("generator/regions.py", lambda s: s.replace(
        '[(re.compile(p, re.I), p in w.core_patterns) for p in w.patterns]', '[(re.compile(p, re.I), False) for p in w.patterns]', 1))],
     "test_step_by_step_classifier"),
    ("M286 其他国家最外层的正则片段又不进国名一级的那一组正则（各端的筛选里“港德 日本”进日本组，A05）", [("generator/regions.py", lambda s: s.replace(
        '            return self.core_words, self.core_latin, self.core_patterns\n', '            return self.core_words, self.core_latin, []\n', 1))],
     "test_composed_regex"),
    ("M287 验包脚本又用 realpath -m（macOS 上工作目录成了空字符串，A06）", [("handoff/release/verify_package.sh", lambda s: s.replace(
        """W="$(python3 -I -X utf8 -c 'import os, sys; print(os.path.realpath(os.path.expanduser(sys.argv[1])))' "$W")" || exit 2""",
        'W="$(realpath -m "$W")" || exit 2', 1))],
     "test_no_gnu_or_bash4_only_features"),
    ("M288 脚本里变量后面又紧跟中文（Bash 3.2 把半个汉字算进变量名，A07）", [("tools/run_checks.sh", lambda s: s.replace(
        'failed+=("${name}（退出码 ${rc}，日志 ${log}）")', 'failed+=("$name（退出码 $rc，日志 $log）")', 1))],
     "test_braced"),
    ("M289 私密目录又跟着 umask（同一台机器的其他账户能读到带订阅的配置，A08）", [("build.py", lambda s: s.replace(
        '        os.chmod(pdir, os.stat(pdir).st_mode & 0o700)\n', '        pass\n', 1).replace(
        '                mode = 0o600 & (os.stat(path).st_mode if os.path.exists(path) else 0o600)\n', '                mode = 0o666\n', 1))],
     "test_private_dir_and_files_are_owner_only"),
    ("M290 services 目录里没登记的文件又不报（改了摘要却不进模型，A09）", [("generator/model.py", lambda s: s.replace(
        '    if extra:\n        schema_errors.append(f"source/services 里有没登记的文件', '    if False:\n        schema_errors.append(f"source/services 里有没登记的文件', 1))],
     "test_unregistered_service_file_rejected"),
    ("M291 Python 3.10 的失败行又不补方法名（预设“模块.类.方法”的变异判成没发现，F-T4）", [("tools/check_mutations.py", lambda s: s.replace(
        '        if not ident.endswith("." + method):\n            ident = ident + "." + method\n', '', 1))],
     "test_python_310_failure_lines"),
    ("M292 变异的 .replace() 没命中又不报（F-T5）", [("tools/check_mutations.py", lambda s: s.replace(
        '        assert not t.misses, f"', '        assert True or not t.misses, f"', 1))],
     "test_every_replace_must_hit"),
    # 节点服务器域名只用一组普通 DNS（2026-12-06 使用者定的）
    ("M293 Stash 又不写 proxy-server-nameserver（节点域名交给访问目标用的加密 DNS）", [("generator/emit_stash.py", lambda s: s.replace(
        '        "proxy-server-nameserver": list(dns["node_server_dns"]),\n', '', 1))],
     "test_mihomo_and_stash"),
    # 2026-12-21 改写（第三轮真机 L-DNS-01）：Loon 订阅行改成不写 server-dns，以前这一类是“又不带”
    ("M294 Loon 的订阅行又写上 server-dns（盖掉机场订阅自带的 DNS，查不到也不往下退）", [("generator/emit_loon.py", lambda s: s.replace(
        'vmess-aead=true, enabled={on}")', 'vmess-aead=true, enabled={on}, server-dns=\\"223.5.5.5,119.29.29.29\\"")', 1))],
     "test_loon_subscription_lines"),
    ("M295 sing-box 的节点又不指定 dns-node（节点域名交给默认解析器 dns-cn 的加密 DNS）", [("generator/emit_singbox.py", lambda s: s.replace(
        '                n = {**n, "domain_resolver": NODE_DNS_TAG}\n', '                pass\n', 1))],
     "test_singbox_dial_time_resolution_of_lan_names"),
    # Apple AI 默认“国内直连”、Apple Push 显示“国内直连”（2026-12-06 使用者定的）
    ("M296 首选“国内直连”的组又不算默认直连（Apple AI 的域名又进境外 DNS 那一层）", [("generator/model.py", lambda s: s.replace(
        '        return self.default in DIRECT_LIKE\n', '        return self.default == "DIRECT"\n', 1))],
     "test_mihomo_product_names_go_to_the_foreign_dns"),
    ("M297 “国内直连”被别的组当成员时又不查它是不是只有 DIRECT", [("generator/model.py", lambda s: s.replace(
        '        if not dom or dom[0].members != ["DIRECT"]:\n', '        if not dom:\n', 1))],
     "test_domestic_group_as_member_must_stay_direct_only"),
    # Stash 简易版的“国外默认”：use 引用订阅，不开 include-all（GPT 在 5.0.0 上看到七个地区都不见了）
    ("M298 Stash 简易版的“国外默认”又写 proxies + include-all", [("generator/emit_stash.py", lambda s: s.replace(
        '        if g.members:\n            # 既有写明的成员', '        if False:\n            # 既有写明的成员', 1))],
     ("StashStructure.test_generated_outputs_pass_the_structure_check", "写明了成员又开了 include-all")),
    ("M299 写盘前检查又放过“写明了成员又开 include-all”的 Stash 组", [("generator/verify.py", lambda s: s.replace(
        '                if g.get("include-all"):\n                    problems.append(f"组 {g[\'name\']} 写明了成员又开了 include-all',
        '                if False:\n                    problems.append(f"组 {g[\'name\']} 写明了成员又开了 include-all', 1))],
     "test_foreign_default_with_include_all_again"),
    # ---- 2026-12-06：版本对比工具给上一版的简易版筛选起名（第二份送审稿的对比报告里写成“未知的正则”）----
    ("M300 版本对比又不给上一版的简易版筛选起名", [("tools/compare_versions.py", lambda s: s.replace(
        '    return [("上一版" + k, {"": v}) for k, v in (old_simple or {}).items()]',
        '    return []', 1))],
     "test_old_simple_filters_get_their_own_label"),
    ("M301 版本对比又不从上一版工程里算简易版筛选", [("tools/compare_versions.py", lambda s: s.replace(
        'if hasattr(m, "node_regex_any"):', 'if False:', 1))],
     "test_old_rules_returns_the_old_simple_filters"),
    ("M302 run_checks.sh 去掉 ICU 那一项以后又直接展开可能是空的数组", [("tools/run_checks.sh", lambda s: s.replace(
        '    failed=(${failed[@]+"${failed[@]}"})', '    failed=("${failed[@]}")', 1))],
     "test_no_gnu_or_bash4_only_features"),
    # ---- 2026-12-07：第 28 轮审核（r22 第三份送审稿的简易版审核，docs/08 第 28 轮）。验包脚本整体的好包、坏包仍由 selftest_package.py 管
    # M303–M305 是 2026-12-07 为“订阅上 override.udp + 最后 MATCH,REJECT”加的；2026-12-08 使用者选了逐条守卫 + override-expr 白名单，
    # 跟着新写法改写（编号不变），新写法另加 M328–M337。2026-12-16 使用者选了“乙”（订阅上不写 override：FlClash v0.9.6
    # 读到 override-expr 时整个订阅没有节点），M303、M331、M333、M334 再跟着改写（编号不变），另加 M478、M479
    ("M303 mihomo 的订阅又写回 override-expr（FlClash v0.9.6 整个订阅没有节点）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "exclude-type": MIHOMO_EXCLUDE_TYPES,\n',
        '        "exclude-type": MIHOMO_EXCLUDE_TYPES,\n        "override": {"override-expr": [\'(select((.type == "ss" or .type == "vmess" or .type == "vless" or .type == "trojan") '
        'and (has("udp") | not)) | .udp) = true\']},\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M304 mihomo 的规则最后又不兜 MATCH,REJECT（UDP 都不能转发时内核用 DIRECT）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    lines.append("  - " + _scalar("MATCH,REJECT"))\n', '', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M305 写盘前检查又不核对 mihomo 的 UDP 写法", [("generator/verify.py", lambda s: s.replace(
        '    problems += _check_mihomo_udp(c)\n', '', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M306 --singbox-sub-url 又不在联网以前查是不是一个链接（第一部分第 2 条）", [("build.py", lambda s: s.replace(
        '        why = nodeconv.single_url_problem(a.singbox_sub_url)\n        if why:', '        why = ""\n        if why:', 1))],
     "test_singbox_sub_url_takes_exactly_one_link_before_any_network"),
    ("M307 一个链接的判断又放过几个连在一起的", [("generator/nodes.py", lambda s: s.replace(
        '    if url.count("://") > 1:', '    if False:', 1))],
     "test_singbox_sub_url_takes_exactly_one_link_before_any_network"),
    ("M308 生成私密产物失败时又显示异常原文（YAML 报错带出那一行订阅，第一部分第 3 条）", [("build.py", lambda s: s.replace(
        '        print(f"生成私密产物失败：{_safe_reason(e)}", file=sys.stderr)', '        print(f"生成私密产物失败：{type(e).__name__}: {e}", file=sys.stderr)', 1))],
     "test_errors_do_not_echo_subscription_text"),
    ("M309 验包的凭据扫描又显示扫中的整行", [("handoff/release/verify_package.sh", lambda s: s.replace(
        """printf '%s\\n' "$out" | cut -d: -f1,2 | head -10""", 'echo "$out" | head -10', 1))],
     "test_scan_hits_show_file_and_line_only"),
    ("M310 只生成公开产物时又不收紧旧的私密文件", [("build.py", lambda s: s.replace(
        '        _tighten_private(pdir)\n', '', 1))],
     "test_old_private_files_tightened_on_public_only_build"),
    ("M311 和局域网完全相同的范围交给代理又不报（第二部分）", [("generator/model.py", lambda s: s.replace(
        '((fk, fv) == (r.kind, r.value) and not where.startswith("局域网"))', '(fk, fv) == (r.kind, r.value)', 1))],
     "test_same_range_as_lan_is_rejected"),
    ("M312 广告例外的去向又按五个客户端合起来推导（只给 mihomo 的规则改了别的客户端）", [("generator/model.py", lambda s: s.replace(
        '        return self.exceptions_by_family[family]\n', '        return self.exceptions\n', 1))],
     "test_ad_exception_target_per_client"),
    ("M313 services 子目录里的文件又不报", [("generator/model.py", lambda s: s.replace(
        '                   for dp, _, fns in os.walk(sdir) for fn in fns\n', '                   for dp, fns in [(sdir, os.listdir(sdir))] for fn in fns\n', 1))],
     "test_nested_service_files_are_rejected"),
    ("M314 source 这一层多出来的 YAML 又不报（自查）", [("generator/model.py", lambda s: s.replace(
        '    if top:\n        schema_errors.append(f"source 里有没登记的文件', '    if False:\n        schema_errors.append(f"source 里有没登记的文件', 1))],
     "test_nested_service_files_are_rejected"),
    ("M315 转换器又不逐个节点跑写盘前检查（一个坏节点拖累整批，第一部分第 4 条）", [("generator/nodes.py", lambda s: s.replace(
        '            bad = node_problems(dict(ob, tag=f"第 {i} 项"))\n', '            bad = []\n', 1))],
     "test_node_that_fails_the_write_check_is_skipped_alone"),
    ("M316 转换器又不查 TUIC 的 uuid", [("generator/nodes.py", lambda s: s.replace(
        '        why = uuid_problem(ob["uuid"])\n        if why:', '        why = ""\n        if why:', 1))],
     "test_tuic_uuid_forms_like_singbox"),
    ("M317 写盘前检查又不查 TUIC 的 uuid", [("generator/verify.py", lambda s: s.replace(
        '        why = nodes.uuid_problem(o.get("uuid"))\n', '        why = ""\n', 1))],
     "test_tuic_uuid_forms_like_singbox"),
    ("M318 uuid 的判断又不认 urn:uuid: 开头的", [("generator/nodes.py", lambda s: s.replace(
        '    if v.startswith("urn:uuid:"):\n        v = v[9:]\n    elif', '    if', 1))],
     "test_tuic_uuid_forms_like_singbox"),
    ("M319 转换器又不查时长的上限", [("generator/nodes.py", lambda s: s.replace(
        '    if abs(n) * _DURATION_NS[unit] > INT64_MAX_NS:\n        raise Unsupported(f"{key}={n} 太大', '    if False:\n        raise Unsupported(f"{key}={n} 太大', 1))],
     "test_durations_beyond_go_range_are_skipped"),
    ("M320 写盘前检查又不查时长", [("generator/verify.py", lambda s: s.replace(
        '    for field in ("hop_interval", "heartbeat", "idle_session_check_interval", "idle_session_timeout"):\n        if field in o:',
        '    for field in ():\n        if field in o:', 1))],
     "test_durations_beyond_go_range_are_skipped"),
    ("M321 http 伪装加 TLS 又照转（sing-box 那边是 HTTP/2，第二部分）", [("generator/nodes.py", lambda s: s.replace(
        '    if d.get("network") == "http" and isinstance(ob.get("tls"), dict) and ob["tls"].get("enabled"):',
        '    if False:', 1))],
     "test_http_with_tls_is_skipped"),
    ("M322 VMess、VLESS 的 ws 加 TLS 又不拿 Host 补 SNI", [("generator/nodes.py", lambda s: s.replace(
        '        if host and not tls.get("server_name"):', '        if False:', 1))],
     "test_ws_sni_and_host_filled_like_mihomo"),
    ("M323 Trojan 的 ws 又不拿 SNI 补 Host", [("generator/nodes.py", lambda s: s.replace(
        '        if not host and sni and sni != ob.get("server"):', '        if False:', 1))],
     "test_ws_sni_and_host_filled_like_mihomo"),
    ("M324 SS 的 UoT 版本又只在开着时查", [("generator/nodes.py", lambda s: s.replace(
        '        if v not in (0, 1, 2):\n', '        if uot and v not in (0, 1, 2):\n', 1))],
     "test_uot_version_checked_even_when_off"),
    ("M325 http 伪装的空 Host 列表又照抄（写盘前检查不收，整份生成失败）", [("generator/nodes.py", lambda s: s.replace(
        '                if host:\n                    t["host"] = host\n', '                t["host"] = host\n', 1))],
     "test_node_that_fails_the_write_check_is_skipped_alone"),
    # 第 32 轮 R06 起两份报告共用 generator/regions.py 的 shown_name（以前是 nodes.py 自己的 _shown），变异改到那里
    ("M326 报告里的节点名又不转义（换行、改变文字方向的字符原样显示）", [("generator/regions.py", lambda s: s.replace(
        '    if not UNSAFE_SHOWN.search(name):\n        return name\n', '    return name\n', 1))],
     "test_unsafe_names_are_escaped_in_the_report"),
    ("M327 写盘前检查的说明里又写出 TUIC 的 uuid（登录凭据）", [("generator/verify.py", lambda s: s.replace(
        '的 uuid 不是合格的 UUID（{why}）：', '的 uuid 是 {o.get(\'uuid\')!r}，不是合格的 UUID（{why}）：', 1))],
     "test_tuic_uuid_forms_like_singbox"),
    # 2026-12-08 使用者选的 mihomo UDP 写法（docs/00、docs/08 第 29 轮）；M328–M331 是 GPT 回答问题包时提的四种反例
    ("M328 mihomo 的 GEOSITE 那几条后面又不跟 UDP 守卫（少一条守卫）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    rule("GEOSITE,geolocation-!cn,国外默认")\n', '    lines.append("  - " + _scalar("GEOSITE,geolocation-!cn,国外默认"))\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M329 UDP 守卫的条件又丢了 no-resolve（和前一条不同；UDP 走到这里会在本机解析域名）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    cond = ",".join(parts[:2] + (["no-resolve"] if no_resolve else []))\n', '    cond = ",".join(parts[:2])\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M330 UDP 守卫又写成 OR（TCP 也被拒绝，后面的 UDP 全被拒绝）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    return f"AND,((NETWORK,UDP),({cond})),REJECT"\n', '    return f"OR,((NETWORK,UDP),({cond})),REJECT"\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M331 mihomo 的订阅又写回无条件的 override.udp（有 Snell v1 / v2 节点时整份订阅读不进来）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "exclude-type": MIHOMO_EXCLUDE_TYPES,\n', '        "exclude-type": MIHOMO_EXCLUDE_TYPES,\n        "override": {"udp": True},\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M332 写盘前检查又不查规则后面的 UDP 守卫（只查订阅和最后两条）", [("generator/verify.py", lambda s: s.replace(
        '    while i < len(rules):\n', '    while False and i < len(rules):\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M333 写盘前检查又只拦订阅上的 override-expr（无条件的 udp、别的键都放过）", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(pv, dict) or "override" in pv:\n',
        '        if not isinstance(pv, dict) or "override-expr" in (pv.get("override") or {}):\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M334 写盘前检查又放过只写了无条件 udp 的订阅 override（有 Snell v1 / v2 节点时整份订阅读不进来）", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(pv, dict) or "override" in pv:\n',
        '        if not isinstance(pv, dict) or set(pv.get("override") or {}) - {"udp"}:\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M335 交给 DIRECT 的规则后面也加 UDP 守卫（直连能转发 UDP，守卫多余；写盘前检查当成孤立的守卫）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    return parts[0] != "MATCH" and parts[-1] not in UDP_SAFE_TARGETS\n', '    return parts[0] != "MATCH" and parts[-1] != "REJECT"\n', 1).replace(
        '    if len(parts) != 3 or parts[0] in ("MATCH", "AND", "OR", "NOT", "SUB-RULE") or parts[2] in UDP_SAFE_TARGETS:\n',
        '    if len(parts) != 3 or parts[0] in ("MATCH", "AND", "OR", "NOT", "SUB-RULE") or parts[2] == "REJECT":\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    # 第 32 轮 R03 起 classify 先核对守卫对应的组，变异改成整段不认守卫
    ("M336 连接记录分析又把被守卫拒绝的 UDP 算成“与统一源不一致”", [("tools/check_connections.py", lambda s: s.replace(
        '    if is_udp_rejected(rec):\n        if rec.rule == "Match":', '    if False:\n        if rec.rule == "Match":', 1))],
     "test_udp_rejected_by_guard_is_its_own_category"),
    ("M337 版本对比又把一千多条 UDP 守卫逐条列出", [("tools/compare_versions.py", lambda s: s.replace(
        '            out["规则（rules）"] = _mihomo_rule_units(v)\n', '            out["规则（rules）"] = [(None, r) for r in v]\n', 1))],
     "test_mihomo_udp_guards_are_one_item"),
    # 2026-12-08：对比另一个 AI 的重写版查出、使用者说“十处小修改，你就做吧”的那几处（第 6 处是第 28 轮就改了的，已有变异）
    ("M338 地区片段写成“A|B”时又只按 A 的第一个字符做快速判断（“TPE|福尔摩沙”漏掉“福尔摩沙 01”）", [("generator/regions.py", lambda s: s.replace(
        '    if "|" in p:\n        return None\n    rest = p[_LEADING_LOOKBEHINDS', '    rest = p[_LEADING_LOOKBEHINDS', 1))],
     "test_alternation_in_a_pattern_does_not_hide_nodes"),
    ("M339 地区片段能匹配空字符串时又不拦（节点分类停不下来）", [("generator/regions.py", lambda s: s.replace(
        '        if lo == 0 or any(', '        if False and any(', 1))],
     "test_pattern_that_matches_the_empty_string"),
    ("M340 服务清单文件的顶层键拼错时又不报（整个文件的服务悄悄不见）", [("generator/model.py", lambda s: s.replace(
        '        if not isinstance(data, dict) or not isinstance(data.get("services"), list):\n',
        '        if not isinstance(data, dict):\n', 1))],
     "test_service_file_top_level_must_be_services"),
    ("M341 服务清单文件顶层多写别的键时又不报", [("generator/model.py", lambda s: s.replace(
        '            schema_errors += _unknown(f"source/services/{fn} 顶层", data, {"services"})\n', '            pass\n', 1))],
     "test_service_file_top_level_must_be_services"),
    ("M342 Trojan 的 network: h2 / http 又照写成 sing-box 的传输（mihomo 实际忽略它们）", [("generator/nodes.py", lambda s: s.replace(
        '        if not _trojan_ignored_network(d, used, notes):\n', '        if not (False and _trojan_ignored_network(d, used, notes)):\n', 1))],
     "test_trojan_h2_and_http_are_plain_trojan_like_mihomo"),
    ("M343 Trojan 只把 h2 当成没写，network: http 又写成 sing-box 的 HTTP 传输", [("generator/nodes.py", lambda s: s.replace(
        'TROJAN_IGNORED_NETWORKS = ("h2", "http")\n', 'TROJAN_IGNORED_NETWORKS = ("h2",)\n', 1))],
     "test_trojan_h2_and_http_are_plain_trojan_like_mihomo"),
    ("M344 VMess / VLESS 的 h2 没开 TLS 时又照转（mihomo 是 h2c，sing-box 是 HTTP/1.1）", [("generator/nodes.py", lambda s: s.replace(
        '        _h2_without_tls(d, ob)\n', ''))],
     "test_vmess_and_vless_h2_without_tls_are_skipped"),
    ("M345 h2 的跳过条件写反（开了 TLS 的反而跳过）", [("generator/nodes.py", lambda s: s.replace(
        '    if d.get("network") == "h2" and not (isinstance(ob.get("tls"), dict)', '    if d.get("network") == "h2" and (isinstance(ob.get("tls"), dict)', 1))],
     "test_vmess_and_vless_h2_without_tls_are_skipped"),
    ("M346 TUIC 心跳间隔写 0 时又不按 10 秒", [("generator/nodes.py", lambda s: s.replace(
        '            if n <= 0:\n', '            if n < 0:\n', 1))],
     "test_tuic_heartbeat_zero_or_negative_is_ten_seconds"),
    ("M347 TUIC 心跳间隔是负数时又原样写给 sing-box", [("generator/nodes.py", lambda s: s.replace(
        '                n = 10000\n', '                pass\n', 1))],
     "test_tuic_heartbeat_zero_or_negative_is_ten_seconds"),
    ("M348 打包又直接往最终的名字里写（中途出错留下缺文件的包、旧包也没了）", [("handoff/release/pack.py", lambda s: s.replace(
        '    tmp = f"{out}.part-{os.getpid()}"\n', '    tmp = out\n', 1).replace(
        '        if os.path.exists(tmp):\n            os.remove(tmp)\n', '        pass\n', 1))],
     "test_failed_pack_keeps_old_zip_and_leaves_no_part_file"),
    ("M349 打包出错时又不删临时文件", [("handoff/release/pack.py", lambda s: s.replace(
        '        if os.path.exists(tmp):\n            os.remove(tmp)\n', '        pass\n', 1))],
     "test_failed_pack_keeps_old_zip_and_leaves_no_part_file"),
    ("M350 写盘前检查又放过只引用了部分订阅的 Stash“国外默认”", [("generator/verify.py", lambda s: s.replace(
        '            if missing:\n', '            if False and missing:\n', 1))],
     "test_foreign_default_uses_every_subscription"),
    ("M351 Stash 简易版的“国外默认”只引用第一个订阅", [("generator/emit_stash.py", lambda s: s.replace(
        '    return {"use": list(providers)}\n', '    return {"use": list(providers)[:1]}\n', 1))],
     "test_foreign_default_uses_every_subscription"),
    ("M352 --singbox-nodes 和 --singbox-sub-url 同时给时又悄悄只用节点文件", [("build.py", lambda s: s.replace(
        '\n    if a.singbox_nodes is not None and a.singbox_sub_url is not None:\n', '\n    if False:\n', 1))],
     "test_singbox_nodes_and_sub_url_are_exclusive"),
    # 2026-12-11 GPT 审核第四份送审稿（docs/08 第 32 轮）属实、改了的
    ("M353 连接记录分析又不核对守卫是不是它该进的组那一条（别的组的守卫拒绝也算按设计）", [("tools/check_connections.py", lambda s: s.replace(
        '        if expected is not None and expected not in groups:\n            return "udp_wrong_stage"\n', '', 1))],
     "test_guard_is_checked_against_the_rule_it_follows"),
    ("M354 连接记录分析又按主机和规则只判第一条（TCP、UDP 换个先后，退出码就变）", [("tools/check_connections.py", lambda s: s.replace(
        '        key = (r.host, r.sniff_host, r.net, r.kind, r.rule, r.payload, r.group, cat, rel, ev)\n',
        '        key = (r.host, r.rule, r.payload, r.group)\n', 1))],
     "test_same_records_in_any_order_give_the_same_result"),
    ("M355 连接记录分析又只看组名（Claude[DIRECT]、国外默认[DIRECT] 也算符合）", [("tools/check_connections.py", lambda s: s.replace(
        '    if facts is not None and rec.node == "DIRECT" and rec.group not in facts.direct_default and rec.group != "DIRECT":\n',
        '    if False and facts is not None:\n', 1))],
     "test_direct_at_the_end_is_not_passed_on_the_group_name"),
    ("M356 连接记录分析又不看网络（TCP 记录命中 Match,REJECT 也算 UDP 按设计拒绝）", [("tools/check_connections.py", lambda s: s.replace(
        '    if rec.kind != "conn" or rec.group != "REJECT" or rec.node != "REJECT" or rec.net != "UDP":\n',
        '    if rec.kind != "conn" or rec.group != "REJECT" or rec.node != "REJECT":\n', 1))],
     "test_guard_is_checked_against_the_rule_it_follows"),
    ("M357 订阅里的重复键又把键名原样显示（键名也是订阅原文）", [("generator/nodes.py", lambda s: s.replace(
        '    return f" {key}" if isinstance(key, str) and key in _SHOWABLE_KEYS else', '    return f" {key}" if True else', 1))],
     "test_duplicate_key_names_are_not_echoed"),
    ("M358 名字不是文字时又先格式化名字（以日期为键的表抛 TypeError，整批停下）", [("generator/nodes.py", lambda s: s.replace(
        '        if not isinstance(name, str):\n            # 第 32 轮 R06', '        if False:\n            # 第 32 轮 R06', 1))],
     "test_name_that_is_not_text_skips_only_that_node"),
    ("M359 名字里有换行的节点又照收（逐步分类和筛选正则分到的地区不一样）", [("generator/nodes.py", lambda s: s.replace(
        '        if _LINE_BREAKS.search(name):\n', '        if False:\n', 1))],
     "test_names_with_line_breaks_are_skipped"),
    ("M360 节点分组报告又显示原名（换行把一行拆成两行）", [("generator/regions.py", lambda s: s.replace(
        '        sn = shown_name(n)', '        sn = n', 1))],
     "test_region_report_escapes_names"),
    ("M361 sing-box 的 int 字段又不查范围（2^63 照抄，官方 sing-box 读配置就报错）", [("generator/nodes.py", lambda s: s.replace(
        '    if not SINGBOX_INT_MIN <= v <= SINGBOX_INT_MAX:\n', '    if False:\n', 1))],
     "test_go_int_fields_are_bounded"),
    ("M362 写盘前检查又不查 sing-box 的 int 字段的范围（转换器以外的来源漏过）", [("generator/verify.py", lambda s: s.replace(
        '        why = nodes.singbox_int_problem(value) if value is not None else None\n', '        why = None\n', 1))],
     "test_go_int_fields_are_bounded"),
    ("M363 Hysteria2 的带宽又只查 64 位（2^31 照抄）", [("generator/nodes.py", lambda s: s.replace(
        '                    why = singbox_int_problem(mbps)\n', '                    why = None\n', 1))],
     "test_go_int_fields_are_bounded"),
    ("M364 地区片段开头的字符类后面跟 ? 时又按字符类做快速判断（“[新旧]?宝岛”漏掉“宝岛 01”）", [("generator/regions.py", lambda s: s.replace(
        ' and rest[end + 1:end + 2] not in ("?", "*", "{"):', ':', 1))],
     "test_optional_first_character_does_not_hide_nodes"),
    ("M365 地区片段又只拿几个名字试空命中（“(?<!^)(?<![^中])”漏过）", [("generator/regions.py", lambda s: s.replace(
        '        if lo == 0 or any(', '        if any(', 1))],
     "test_pattern_empty_only_in_some_contexts"),
    ("M366 节点分类又把空命中算成找到了词", [("generator/regions.py", lambda s: s.replace(
        '                if m.end() > m.start():\n                    spans.add', '                if True:\n                    spans.add', 1))],
     "test_pattern_empty_only_in_some_contexts"),
    ("M367 写盘前检查又只排除 MATCH,REJECT / DIRECT（MATCH,PASS、别的组也放过）", [("generator/verify.py", lambda s: s.replace(
        'or kinds[-2] != ["MATCH", "国外默认"]:', 'or kinds[-2][1:] in (["REJECT"], ["DIRECT"]):', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M368 规则清单的广告例外又只写不分端的那个去向", [("generator/audit.py", lambda s: s.replace(
        '        if len(set(per.values())) == 1 and None not in per.values():\n', '        if True:\n', 1))],
     "test_ad_exception_target_per_client"),
    ("M369 订阅链接写成 - 时又当成链接本身（不读输入）", [("build.py", lambda s: s.replace(
        '    if "-" in a.sub_url or a.singbox_sub_url == "-":\n', '    if False:\n', 1))],
     "test_links_can_be_pasted_after_start"),
    # ---------- 第 33 轮（GPT 审核第五份送审稿，docs/08 第 33 轮）----------
    ("M370 连接记录分析又不认带空格的来源（mihomo 写的“地址(进程, uid=N)”整行读不出来）", [("tools/check_connections.py", lambda s: s.replace(
        r'LOG_RE = re.compile(r"\[(TCP|UDP)\] (.+?) --> ', r'LOG_RE = re.compile(r"\[(TCP|UDP)\] (\S+) --> ', 1))],
     "test_source_detail_with_spaces_is_read"),
    ("M371 连接记录分析有读不出来的行时又照样退出 0", [("tools/check_connections.py", lambda s: s.replace(
        '    if any(cats.get(k) for k in UNSURE) or (result.get("stats") or {}).get("unparsed"):\n',
        '    if any(cats.get(k) for k in UNSURE):\n', 1))],
     "test_unreadable_candidate_lines_are_counted"),
    ("M372 连接记录分析又不读拨号失败的行", [("tools/check_connections.py", lambda s: s.replace(
        '    m = DIAL_RE.search(line)\n', '    m = None\n', 1))],
     "test_dial_errors_are_checked_but_not_forwarded"),
    ("M373 连接记录分析又先看最后是 DIRECT、后比组（Google[DIRECT] 归到“选中的是直连”）", [("tools/check_connections.py", lambda s: s.replace(
        '    ads_remote = rec.rule == "GeoSite" and rec.payload.lower() == "category-ads-all"\n',
        '    if facts is not None and rec.node == "DIRECT" and rec.group not in facts.direct_default and rec.group != "DIRECT":\n'
        '        return "direct_selected"\n'
        '    ads_remote = rec.rule == "GeoSite" and rec.payload.lower() == "category-ads-all"\n', 1))],
     "test_group_is_checked_before_direct_and_reject"),
    ("M374 连接记录分析又不核对规则条件对不对得上主机", [("tools/check_connections.py", lambda s: s.replace(
        '    if record_condition(rec, rec.rule, rec.payload) is False:\n        if rec.has_sniff:',
        '    if False:\n        if rec.has_sniff:', 1))],
     "test_rule_condition_must_match_the_host"),
    ("M375 连接记录分析又拿连接的主机、不拿嗅探到的名字核对规则", [("tools/check_connections.py", lambda s: s.replace(
        '        return self.sniff_host or self.host\n', '        return self.host\n', 1))],
     "test_sniff_host_is_what_rules_match"),
    ("M376 连接记录分析又不照内核把 GeoIP / 域名规则的内容转成小写", [("tools/check_connections.py", lambda s: s.replace(
        '    if kind in _LOWER_TYPES:\n        return payload.lower()\n', '    if False:\n        return payload.lower()\n', 1))],
     "test_payload_case_follows_the_kernel"),
    ("M377 第 0c 节的分步判定又把证据不足当成符合", [("tools/check_connections.py", lambda s: s.replace(
        '    if unclear or weak or not good or stats.get("unparsed"):\n', '    if False:\n', 1))],
     "test_step_modes"),
    ("M378 连接记录报告文件又谁都能读", [("tools/check_connections.py", lambda s: s.replace(
        '    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)\n',
        '    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o644)\n', 1).replace(
        '        os.fchmod(fd, 0o600)', '        os.fchmod(fd, 0o644)', 1))],
     "test_report_file_is_private"),
    ("M379 SFA 节点转换又不查写不成 UTF-8 的字（孤立代理码位一路带到写盘）", [("generator/nodes.py", lambda s: s.replace(
        '        where = unencodable(d)\n        if where:\n', '        where = None\n        if where:\n', 1))],
     "test_unencodable_text_skips_only_that_node"),
    ("M380 写盘前又不先查写不成 UTF-8 的字（算私密清单摘要时整次退出）", [("build.py", lambda s: s.replace(
        '    if bad_enc:     # 算私密清单的摘要以前先查', '    if False:     # 算私密清单的摘要以前先查', 1))],
     "test_last_guard_stops_before_writing"),
    ("M381 转换报告又写出“像短词”的值（错放进 network 的密码也写）", [("generator/nodes.py", lambda s: s.replace(
        '        if isinstance(v, str) and (v.lower() in _SHOWABLE_VALUES\n', '        if isinstance(v, str) and (True\n', 1))],
     "test_report_does_not_echo_values"),
    ("M382 转换报告又写出不认识的键名", [("generator/nodes.py", lambda s: s.replace(
        '        if isinstance(k, str) and k in _KNOWN_KEYS:     # 第 33 轮 F10', '        if isinstance(k, str):     # 第 33 轮 F10', 1))],
     "test_report_does_not_echo_values"),
    ("M383 转换器没料到的错又把错误信息原样写进报告（常带着值）", [("generator/nodes.py", lambda s: s.replace(
        '字段缺失或格式错误（{type(e).__name__}，详情不显示：可能带着订阅里的值）")', '字段缺失或格式错误（{e}）")', 1))],
     "test_report_does_not_echo_values"),
    ("M384 可以发给别人的那段又带着节点名字", [("generator/nodes.py", lambda s: s.replace(
        '            share.append(f"第 {i} 项（{_type_shown(d)}）：跳过：{_shown(str(e))}")',
        '            share.append(f"第 {i} 项 {shown}（{_type_shown(d)}）：跳过：{_shown(str(e))}")', 1))],
     "test_report_does_not_echo_values"),
    ("M385 订阅里 direct 这类不是代理节点的条目又报成缺字段", [("generator/nodes.py", lambda s: s.replace(
        '    if isinstance(t, str) and t.lower() in MIHOMO_NON_PROXY_TYPES:\n', '    if False:\n', 1))],
     "test_non_proxy_types_are_named"),
    ("M386 节点分组报告又把有换行的名字算进分组", [("build.py", lambda s: s.replace(
        '            names = [n for n in names if n not in odd]\n', '            names = list(names)\n', 1))],
     "test_region_report_skips_odd_names_and_lists_non_proxy_types"),
    ("M387 节点分组报告又不列出不是代理节点的条目", [("build.py", lambda s: s.replace(
        '            if special:\n', '            if False:\n', 1))],
     "test_region_report_skips_odd_names_and_lists_non_proxy_types"),
    ("M388 环境变量 SUB_URLS 和 --sub-url 又悄悄合在一起", [("build.py", lambda s: s.replace(
        '    if a.sub_url and os.environ.get("SUB_URLS", "").strip():\n', '    if False:\n', 1))],
     "test_sub_urls_env_and_option_are_not_merged"),
    ("M389 关不掉回显时又照样读订阅链接（粘贴的链接显示在屏幕上）", [("build.py", lambda s: s.replace(
        '            warnings.simplefilter("error", getpass.GetPassWarning)\n',
        '            warnings.simplefilter("ignore", getpass.GetPassWarning)\n', 1))],
     "test_link_not_read_when_echo_cannot_be_turned_off"),
    ("M390 写盘前检查又不查 server_port", [("generator/verify.py", lambda s: s.replace(
        '    if t not in ("selector", "urltest", "direct", "block") and "server_port" in o:\n', '    if False:\n', 1))],
     "test_second_check_ports_and_bools"),
    ("M391 写盘前检查又把 max_early_data: true 当成 1", [("generator/verify.py", lambda s: s.replace(
        'isinstance(tr["max_early_data"], int) and not isinstance(tr["max_early_data"], bool)',
        'isinstance(tr["max_early_data"], int)', 1))],
     "test_second_check_ports_and_bools"),
    ("M392 写盘前检查又把 udp_over_tcp.version: true 当成 1", [("generator/verify.py", lambda s: s.replace(
        '(isinstance(uot.get("version", 2), bool) or uot.get("version", 2) not in (1, 2))',
        'uot.get("version", 2) not in (1, 2)', 1))],
     "test_second_check_ports_and_bools"),
    ("M393 地区片段又收长度不固定的写法（“宝岛市?”分类和筛选分得不一样）", [("generator/regions.py", lambda s: s.replace(
        '        elif lo != hi:\n', '        elif False:\n', 1))],
     "test_variable_width_patterns_are_rejected"),
    ("M394 地区片段开头的字符类又原样拼进快速判断（“[宝-]岛”的连字符成了范围）", [("generator/regions.py", lambda s: s.replace(
        '            if body and all(c.isalnum() or ord(c) > 0x7F for c in body):\n'
        '                return "".join(_cls(c) for c in body)\n'
        '            return None\n', '            return body\n', 1))],
     "test_character_class_first_char_is_kept_literal"),
    ("M395 变异检查又不分断言失败和报错", [("tools/check_mutations.py", lambda s: s.replace(
        '        via = "断言失败" if any("FAIL" in kinds.get(k, ()) for k in hit) else "报错"\n', '        via = "断言失败"\n', 1))],
     "test_assertion_failures_and_errors_are_told_apart"),
    ("M396 写不成 UTF-8 的字所在的位置又写出不认识的键名", [("generator/nodes.py", lambda s: s.replace(
        '            ks = _key_label(k) if isinstance(k, str) and not bad(k) else',
        '            ks = k if isinstance(k, str) and not bad(k) else', 1))],
     "test_unencodable_text_skips_only_that_node"),
    ("M397 节点分组报告又不说 mihomo 会整份读不进这份订阅", [("build.py", lambda s: s.replace(
        '            if broken:\n', '            if False:\n', 1))],
     "test_unencodable_node_does_not_stop_the_build"),
    ("M398 写盘前检查又把 alpn 这类列表原样写进结果", [("generator/verify.py", lambda s: s.replace(
        '应该是非空的文字列表（现在是{nodes._desc(value)}）', '应该是非空的文字列表：{value!r}', 1))],
     "test_second_check_ports_and_bools"),
    ("M399 报告里显示名字时又不转义写不成 UTF-8 的字", [("generator/regions.py", lambda s: s.replace(
        '\\u2066-\\u2069\\ud800-\\udfff]")', '\\u2066-\\u2069]")', 1))],
     "test_unencodable_text_skips_only_that_node"),
    # 第 34 轮（2026-12-12，GPT 审核第六份送审稿 D6-01–D6-05、D6-07、D6-14）
    ("M400 第 0c 节的分步判定又不把最后是 DIRECT 当反例（国内直连[DIRECT] 也算符合本步）", [("tools/check_connections.py", lambda s: s.replace(
        '    if cat in BAD or cat == "direct_selected" or "DIRECT" in (r.node, r.group):\n        return "fail"\n',
        '    if cat in BAD or cat == "direct_selected":\n        return "fail"\n', 1))],
     "test_step_direct_is_never_a_pass"),
    ("M401 第 0c 节的分步判定又把只有拨号失败当成正证据", [("tools/check_connections.py", lambda s: s.replace(
        '    if cat == "dial_failed":\n        return "neutral"\n', '    if cat == "dial_failed":\n        return "good"\n', 1))],
     "test_step_dial_errors_alone_do_not_pass"),
    ("M402 分步判定又不把证据放进分桶的依据（只见组名的记录借另一条的节点，换个先后结论就变）", [("tools/check_connections.py", lambda s: s.replace(
        '        key = (r.host, r.sniff_host, r.net, r.kind, r.rule, r.payload, r.group, cat, rel, ev)\n',
        '        key = (r.host, r.sniff_host, r.net, r.kind, r.rule, r.payload, r.group, cat)\n', 1))],
     "test_step_verdict_does_not_depend_on_order_or_borrowed_nodes"),
    ("M403 分步判定又是任一个名字对上就算这一步的（借别的网站的记录通关）", [("tools/check_connections.py", lambda s: s.replace(
        '    return "in" if by_rule and (by_host or _is_ip(r.host)) else "unclear"\n', '    return "in"\n', 1))],
     "test_step_records_must_belong_to_the_step_and_rule_must_exist"),
    ("M404 连接记录分析又不核对规则在不在这一版配置里（Match → Claude 也算符合）", [("tools/check_connections.py", lambda s: s.replace(
        '\n    if facts is not None and not facts.has_rule(rec):\n', '\n    if False:\n', 1))],
     "test_step_records_must_belong_to_the_step_and_rule_must_exist"),
    ("M405 目标写成“[”开头、没有右括号的行又让工具抛异常", [("tools/check_connections.py", lambda s: s.replace(
        '        return dst[1:dst.index("]")].lower() if "]" in dst else ""\n', '        return dst[1:dst.index("]")].lower()\n', 1))],
     "test_bad_lines_and_snapshot_addresses"),
    ("M406 连接快照又丢掉目标地址（IP 段规则核对不了）", [("tools/check_connections.py", lambda s: s.replace(
        # 第九份送审稿给这一行后面加了 chain，原来的写法套不上了（2026-12-13 自查发现），跟着改写
        '                          dst_ip=str(md.get("destinationIP") or "").lower(),\n', '                          dst_ip="",\n', 1))],
     "test_bad_lines_and_snapshot_addresses"),
    ("M407 连接记录报告又写完才收紧权限（写到一半出错时留着原来的宽权限）", [("tools/check_connections.py", lambda s: s.replace(
        '        os.fchmod(fd, 0o600)\n    with os.fdopen(fd, "w", encoding="utf-8") as f:\n        f.write(text)\n',
        '        pass\n    with os.fdopen(fd, "w", encoding="utf-8") as f:\n        f.write(text)\n    os.chmod(path, 0o600)\n', 1))],
     "test_report_permissions_are_tightened_before_writing"),
    ("M408 变异检查又把只有报错（ERROR）算成发现", [("tools/check_mutations.py", lambda s: s.replace(
        '    return via == "断言失败", failing, expected, finished, via\n', '    return via is not None, failing, expected, finished, via\n', 1))],
     "test_assertion_failures_and_errors_are_told_apart"),
    ("M409 分步判定又把只见组名的兜底记录当成正证据", [("tools/check_connections.py", lambda s: s.replace(
        # 第九份送审稿（第 36 轮 D8-05）把这一句改成两行，原来的写法套不上了（2026-12-13 自查发现），跟着改写
        '    if cat in ("ok", "fallback_foreign") and r.node and r.node not in (r.group, "REJECT", "REJECT-DROP") \\\n'
        '            and (facts is None or r.node not in getattr(facts, "groups", ())):\n',
        '    if cat in ("ok", "fallback_foreign"):\n', 1))],
     "test_step_modes"),
    ("M410 分步判定又不要求规则条件核对得上（IP 段规则、只有名字也算正证据）", [("tools/check_connections.py", lambda s: s.replace(
        '        if cat == "fallback_foreign" or record_condition(r, r.rule, r.payload) is True:\n', '        if True:\n', 1))],
     "test_step_records_must_belong_to_the_step_and_rule_must_exist"),
    ("M411 改本文件的变异又只要求 .replace() 在文件里某处命中（改到变异清单里自己那一行也算生效）", [("tools/check_mutations.py", lambda s: s.replace(
        "if i < 0 or (self.code_end and i > self.find(self.code_end)) or deeper:\n", "if i < 0 or deeper:\n", 1))],
     "test_replace_in_this_file_must_hit_the_code"),
    # 2026-12-12 使用者定的几件事（docs/00 最后一节；待决第 30 项 ②、第 27 项 ②、第 25 项 ②）
    ("M412 mihomo 的订阅又不写 exclude-type（名字像地区的 direct 条目进地区组，选到它就直连）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        "exclude-type": MIHOMO_EXCLUDE_TYPES,\n', '', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M413 exclude-type 又漏掉 rematch（写坏的 rematch 条目让整个订阅读不进来）", [("generator/emit_mihomo.py", lambda s: s.replace(
        'MIHOMO_EXCLUDE_TYPES = "direct|dns|reject|rematch"\n', 'MIHOMO_EXCLUDE_TYPES = "direct|dns|reject"\n', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M414 写盘前检查又不查订阅上的 exclude-type", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n',
        '        if False:\n', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M415 写盘前检查又只看写没写 exclude-type、不看写了哪几种", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n',
        '        if not isinstance(et, str):\n', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M416 写盘前检查又按大小写、先后逐字比 exclude-type（mihomo 认的写法也拦）", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n',
        '        if et != MIHOMO_EXCLUDE_TYPES:\n', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M417 Stash 的 dns 段又不写 ipv6: false（没写时 Stash 按网络自己决定，可能给 App 返回 IPv6 地址）", [("generator/emit_stash.py", lambda s: s.replace(
        '        "ipv6": bool(dns["ipv6_answers"]),\n', '', 1).replace('ON_AIRPORT_DNS = ("follow-rule", "ipv6", ', 'ON_AIRPORT_DNS = ("follow-rule", ', 1))],
     "test_stash_dns_does_not_answer_ipv6"),
    ("M418 写盘前检查又不查 Stash 的 dns.ipv6", [("generator/verify.py", lambda s: s.replace(
        '    if (c.get("dns") or {}).get("ipv6") is not False:\n', '    if False:\n', 1))],
     "test_stash_dns_does_not_answer_ipv6"),
    ("M419 写盘前检查又放过 Stash 的顶层 ipv6（写 false 时只有 IPv6 入口的节点连不上）", [("generator/verify.py", lambda s: s.replace(
        '    if "ipv6" in c:\n        problems.append("不写顶层 ipv6', '    if False:\n        problems.append("不写顶层 ipv6', 1))],
     "test_stash_dns_does_not_answer_ipv6"),
    ("M420 节点分组报告又说 Clash 系的地区组会收进 direct 条目（写了 exclude-type 以后不对了）", [("build.py", lambda s: s.replace(
        '"。Clash 系（mihomo）的订阅上写了 exclude-type，这几种条目不进任何组（docs/06 第 30 项，2026-12-12 定的）；"',
        '"。Clash 系（mihomo）的地区组只按名字筛，名字像地区的这种条目会进地区组；"', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    ("M421 Claude 组又不收 Intercom 整家（客服窗口 widget.intercom.io 走国外默认）", [("source/services/ai.yaml", lambda s: s.replace(
        "      - {suffix: intercom.io, ev: intercom-csp,", "      - {domain: api-iam.intercom.io, ev: intercom-csp,", 1))],
     "widget.intercom.io"),
    ("M422 Claude 组又不收 Stripe 整家（付款页脚本 js.stripe.com 走国外默认）", [("source/services/ai.yaml", lambda s: s.replace(
        "      - {suffix: stripe.com, ev: stripe-domains,", "      - {domain: r.stripe.com, ev: stripe-domains,", 1))],
     ("RoutingCases.test_all_cases_all_clients", "js.stripe.com")),
    ("M423 Claude 组又不收 Sift 的 sift.com（网页片段的脚本 cdn.sift.com 走国外默认）", [("source/services/ai.yaml", lambda s: s.replace(
        "      - {suffix: sift.com, ev: sift-js,", "      - {domain: api.sift.com, ev: sift-js,", 1))],
     "cdn.sift.com"),
    ("M424 Claude 组又不收 Intercom 的备用域名 intercom-chat.com", [("source/services/ai.yaml", lambda s: s.replace(
        "      - {suffix: intercom-chat.com, ev: intercom-csp,", "      - {domain: intercom-chat.com, ev: intercom-csp,", 1))],
     "nexus.intercom-chat.com"),
    ("M425 写盘前检查又去掉 exclude-type 每一项前后的空格再比（mihomo 不去空格，“direct| dns”排除不掉 dns）", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n',
        '        if not isinstance(et, str) or sorted(x.strip().lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n', 1))],
     "test_mihomo_providers_exclude_non_proxy_types"),
    # ---- 2026-12-12 使用者定了第 24 项 ②：Loon 的规则里国内的去向直接写 DIRECT，不指向“国内直连”组 ----
    ("M426 Loon 的规则又全部交给“国内直连”组（切换配置的那一刻组没加载，Loon 改用第一个节点）", [("generator/emit_loon.py", lambda s: s.replace(
        '    return "DIRECT" if target == DOMESTIC_GROUP else target\n', '    return target\n', 1))],
     "test_no_loon_rule_points_at_the_domestic_group"),
    ("M427 Loon 标准版的 GEOIP,CN 兜底又交给“国内直连”组", [("generator/emit_loon.py", lambda s: s.replace(
        '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)}")\n', '        L.append("GEOIP,CN,国内直连")\n', 1))],
     "test_no_loon_rule_points_at_the_domestic_group"),
    ("M428 Loon 严格版的 GEOIP,CN 兜底又交给“国内直连”组", [("generator/emit_loon.py", lambda s: s.replace(
        '        L.append(f"GEOIP,CN,{loon_target(DOMESTIC_GROUP)},no-resolve")\n', '        L.append("GEOIP,CN,国内直连,no-resolve")\n', 1))],
     "test_no_loon_rule_points_at_the_domestic_group"),
    ("M429 Loon 严格版的国内域名清单又交给“国内直连”组", [("generator/emit_loon.py", lambda s: s.replace(
        """            L.append(f"{url}, policy={loon_target(DOMESTIC_GROUP)}, tag={x['tag']}, enabled=true")\n""",
        """            L.append(f"{url}, policy=国内直连, tag={x['tag']}, enabled=true")\n""", 1))],
     "test_no_loon_rule_points_at_the_domestic_group"),
    ("M430 写盘前检查又不查 Loon 本地规则交给“国内直连”组", [("generator/verify.py", lambda s: s.replace(
        "        if target == DOMESTIC_GROUP:\n", "        if False:\n", 1))],
     "test_verifier_rejects_rules_on_the_domestic_group"),
    ("M431 写盘前检查又不查 Loon 远程规则交给“国内直连”组", [("generator/verify.py", lambda s: s.replace(
        "        elif m.group(1).strip() == DOMESTIC_GROUP:\n", "        elif False:\n", 1))],
     "test_verifier_rejects_rules_on_the_domestic_group"),
    ("M432 写盘前检查又按“国内直连”找 Loon 严格版的国内域名清单（改成 DIRECT 以后找不到，正常的严格版也被拦下）", [("generator/verify.py", lambda s: s.replace(
        '        problems += _check_domestic_after_ads(remote, " [Remote Rule] ", domestic="DIRECT")\n',
        '        problems += _check_domestic_after_ads(remote, " [Remote Rule] ")\n', 1))],
     "test_loon_breakages_are_caught"),    # ---- 第九份送审稿（2026-12-13）：使用者定的 Stash 组级排除直连类型（②）、Stash 覆写参数；GPT 对第八份送审稿的 D8-03、D8-14 ----
    ("M433 Stash 简易版又不在组上写 exclude-type（名字像地区的 direct 条目进地区组，选到它就直连）", [("generator/emit_stash.py", lambda s: s.replace(
        '            d["exclude-type"] = STASH_EXCLUDE_TYPE\n', '', 1))],
     "test_stash_simple_groups_exclude_direct_type"),
    ("M434 写盘前检查又不查 Stash 简易版组上的 exclude-type", [("generator/verify.py", lambda s: s.replace(
        '            if pulls:\n', '            if False:\n', 1))],
     "test_stash_simple_groups_exclude_direct_type"),
    ("M435 写盘前检查又不分大小写以外还逐字比 Stash 的 exclude-type（文档说不分大小写，DIRECT 也该认）", [("generator/verify.py", lambda s: s.replace(
        '                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(\n'
        '                        x.lower() for x in STASH_EXCLUDE_TYPE.split("|")):\n',
        '                if et != STASH_EXCLUDE_TYPE:\n', 1))],
     "test_stash_simple_groups_exclude_direct_type"),
    ("M436 写盘前检查又不查 Stash 简易版的订阅是不是空的", [("generator/verify.py", lambda s: s.replace(
        '        if not providers:\n            problems.append("简易版没有订阅', '        if False:\n            problems.append("简易版没有订阅', 1))],
     "test_stash_simple_groups_exclude_direct_type"),
    ("M437 Stash 覆写引用参数的那一行又不加引号", [("generator/emit_stash.py", lambda s: s.replace(
        """"    url: '${args." + SUB_OVERRIDE_ARG + "}'", ""]""", """"    url: ${args." + SUB_OVERRIDE_ARG + "}", ""]""", 1))],
     "test_stash_subscription_override"),
    ("M438 Stash 覆写的订阅参数又不是必填（没填也能启用，订阅1 的 url 变成空的）", [("generator/emit_stash.py", lambda s: s.replace(
        '                "required": True,\n', '                "required": False,\n', 1))],
     "test_stash_subscription_override"),
    ("M439 写盘前检查又不查公开覆写里的网址", [("generator/verify.py", lambda s: s.replace(
        '    if "://" in text:\n', '    if False:\n', 1))],
     "test_stash_subscription_override"),
    ("M440 写盘前检查又悄悄跳过 .stoverride", [("generator/verify.py", lambda s: s.replace(
        '        if base.endswith(".stoverride"):\n', '        if False:\n', 1))],
     "test_stash_subscription_override"),
    ("M441 不再生成 Stash 换订阅用的覆写", [("build.py", lambda s: s.replace(
        '    "stash/stash-simple-subscription.stoverride": lambda m, p: emit_stash.build_sub_override(m),\n', '', 1))],
     "test_public_outputs"),
    ("M442 写盘前检查又不查 Loon“国内直连”组的成员", [("generator/verify.py", lambda s: s.replace(
        '            if items != ["select", "DIRECT"]:\n', '            if False:\n', 1))],
     "test_loon_domestic_targets_checked_before_writing"),
    ("M443 写盘前检查又不查 Loon 的 GEOIP,CN 交给谁", [("generator/verify.py", lambda s: s.replace(
        '    if len(geoip) != 1 or geoip[0][2] != "DIRECT":\n', '    if False:\n', 1))],
     "test_loon_domestic_targets_checked_before_writing"),
    ("M444 写盘前检查又不查 Loon 严格版远程规则的去向", [("generator/verify.py", lambda s: s.replace(
        '            if e["policy"] not in ("广告拦截", "DIRECT"):\n', '            if False:\n', 1))],
     "test_loon_domestic_targets_checked_before_writing"),
    ("M445 写盘前检查又不核对 Loon 严格版的国内清单是哪几条、什么顺序", [("generator/verify.py", lambda s: s.replace(
        '        if want is not None and got != want:\n', '        if False:\n', 1))],
     "test_loon_domestic_targets_checked_before_writing"),
    ("M446 生成时又不把规则源的国内清单交给写盘前检查（检查拿不到就跳过）", [("generator/verify.py", lambda s: s.replace(
        '            "domestic": domestic}\n', '}\n', 1))],
     "test_loon_domestic_targets_checked_before_writing"),
    ("M447 写盘前检查又不查 mihomo 简易版的订阅是不是空的", [("generator/verify.py", lambda s: s.replace(
        '        if not c.get("proxy-providers"):\n', '        if False:\n', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M448 写盘前检查又不查 PayPal·美国固定的筛选", [("generator/verify.py", lambda s: s.replace(
        '        problems += _check_paypal_fixed({g["name"]: g.get("filter") for g in c.get("proxy-groups", [])}, spec)\n', '', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M449 PayPal·美国固定的检查又只看有没有筛选、不看收的是不是美国家宽", [("generator/verify.py", lambda s: s.replace(
        '    if miss or extra:\n', '    if False:\n', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M450 写盘前检查又不查默认走代理的域名交给哪个 DNS", [("generator/verify.py", lambda s: s.replace(
        '        problems += _check_mihomo_proxy_dns(c, dns_group)\n', '', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M451 DNS 的检查又只看有没有这一条、不看交给谁", [("generator/verify.py", lambda s: s.replace(
        '        elif [str(x) for x in (pol[pattern] if isinstance(pol[pattern], list) else [pol[pattern]])] != foreign:\n',
        '        elif False:\n', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M452 DNS 的检查又不看是不是写在 geosite 前面", [("generator/verify.py", lambda s: s.replace(
        '        elif keys.index(pattern) > first_geo:\n', '        elif False:\n', 1))],
     "test_mihomo_simple_checks_before_writing"),
    ("M453 DNS 的检查又把默认直连的组也当成走代理（Apple 等默认直连的域名被要求交给境外 DNS，正常的配置也被拦下）", [("generator/verify.py", lambda s: s.replace(
        '        return lands(mem[0], seen + (name,)) if mem else "节点"\n', '        return "节点"\n', 1))],
     "test_mihomo_simple_checks_before_writing"),    ("M454 连接记录工具的第 2 步又按“交给 Claude 组”认（Stripe 付款的 UDP 能替 Claude 签符合本步）", [("tools/check_connections.py", lambda s: s.replace(
        '            return h == STEP2_SITE or h.endswith("." + STEP2_SITE)\n', '            return exp.target(h) == "Claude"\n', 1))],
     "test_step2_only_claude_ai_and_full_chain"),
    ("M455 连接记录工具又读不出组名带空格的拨号失败记录", [("tools/check_connections.py", lambda s: s.replace(
        'DIAL_HEAD_RE = re.compile(r"^(.+?)(?:', 'DIAL_HEAD_RE = re.compile(r"^(\\S+)(?:', 1))],
     "test_step2_only_claude_ai_and_full_chain"),
    ("M456 连接记录工具又把最后是 REJECT-DROP 的算成转发", [("tools/check_connections.py", lambda s: s.replace(
        'r.node not in (r.group, "REJECT", "REJECT-DROP")', 'r.node not in (r.group, "REJECT")', 1))],
     "test_step2_only_claude_ai_and_full_chain"),
    ("M457 连接记录工具又把链的最后一项是组名的算成转发", [("tools/check_connections.py", lambda s: s.replace(
        '            and (facts is None or r.node not in getattr(facts, "groups", ())):\n', '            and True:\n', 1))],
     "test_step2_only_claude_ai_and_full_chain"),
    ("M458 连接记录工具又只留连接链的头尾", [("tools/check_connections.py", lambda s: s.replace(
        '                          chain=tuple(str(x) for x in reversed(chains))))\n', '                          chain=()))\n', 1))],
     "test_step2_only_claude_ai_and_full_chain"),
    ("M459 连接记录报告又不分可以外发的摘要和本机细节", [("tools/check_connections.py", lambda s: s.replace(
        '    L += share_summary(result, m)\n', '', 1))],
     "test_report_summary_has_no_hosts_or_nodes"),
    ("M460 连接记录工具又让人把整份报告发回来", [("tools/check_connections.py", lambda s: s.replace(
        '把开头的摘要发回来排查（细节留在本机）。', '把这份报告发回来排查。', 1))],
     "test_report_summary_has_no_hosts_or_nodes"),
    # 使用者 2026-12-13（docs/00）：Claude 组必须没有 DIRECT、没有香港（交出第九份送审稿的审核提示词以后加的）
    ("M461 读规则源时又不查 Claude 组有没有 DIRECT、香港、国外默认、其他地区", [("generator/model.py", lambda s: s.replace(
        '        if grp.name == "Claude":\n', '        if False:\n', 1))],
     "test_fixed_members_of_claude_openai_paypal"),
    ("M462 写盘前检查又不查简易版 Claude、OpenAI、PayPal 组有哪几项、什么先后", [("generator/verify.py", lambda s: s.replace(
        '        if g["members"] != want:\n', '        if False:\n', 1))],
     "test_fixed_members_of_claude_openai_paypal"),
    ("M463 写盘前检查又不查 Claude、OpenAI、PayPal 组直接收订阅节点（会收进香港节点）", [("generator/verify.py", lambda s: s.replace(
        '        if g["nodes"]:\n            problems.append(f"{name} 组不该直接收', '        if False:\n            problems.append(f"{name} 组不该直接收', 1))],
     "test_fixed_members_of_claude_openai_paypal"),
    ("M464 读规则源时又放过 Claude 组里的“国内直连”（选它就是直连）", [("generator/model.py", lambda s: s.replace(
        '            bad = [x for x in grp.members if x not in no_hk]\n',
        '            bad = [x for x in grp.members if x not in no_hk and x != "国内直连"]\n', 1))],
     "test_fixed_members_of_claude_openai_paypal"),
    # ---- 2026-12-13 使用者选的待决第 31 项 ②：FlClash（mihomo 简易版）直接用订阅的组在组上也写 exclude-type ----
    ("M465 mihomo 简易版又不在组上写 exclude-type（FlClash“自定义配置”导入丢了订阅那一层时，direct 条目进地区组）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '            d["exclude-type"] = MIHOMO_GROUP_EXCLUDE_TYPES   # 见 MIHOMO_GROUP_EXCLUDE_TYPES 的说明\n', '', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M466 mihomo 组上的 exclude-type 又只排除 direct", [("generator/emit_mihomo.py", lambda s: s.replace(
        'MIHOMO_GROUP_EXCLUDE_TYPES = MIHOMO_EXCLUDE_TYPES\n', 'MIHOMO_GROUP_EXCLUDE_TYPES = "direct"\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M467 生成 mihomo 策略组时又不分简易版和完整版（简易版组上没写 exclude-type）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        d = _group_dict(m, g, simple or home)\n', '        d = _group_dict(m, g)\n', 1))],   # 2026-12-17 按家宽版以后的写法改（simple or home）
     "test_mihomo_simple_groups_exclude_type"),
    ("M468 冻结的 mihomo 完整版也在组上写 exclude-type", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        if simple:\n            bad = [x for x in (g.members or []) if x.upper() in ("DIRECT", "REJECT")]\n',
        '        if True:\n            bad = [x for x in (g.members or []) if x.upper() in ("DIRECT", "REJECT")]\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M469 生成器又不拦写明了 DIRECT、REJECT 的拉订阅组（组上排除会把这两个选项也排掉）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '            if bad:\n                raise ValueError(f"mihomo 简易版：', '            if False:\n                raise ValueError(f"mihomo 简易版：', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M470 生成器又只拦写明的 DIRECT、不拦 REJECT", [("generator/emit_mihomo.py", lambda s: s.replace(
        '            bad = [x for x in (g.members or []) if x.upper() in ("DIRECT", "REJECT")]\n',
        '            bad = [x for x in (g.members or []) if x.upper() == "DIRECT"]\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M471 写盘前检查又不查 mihomo 简易版组上的 exclude-type", [("generator/verify.py", lambda s: s.replace(
        '                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写',
        '                if False:\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M472 写盘前检查又去掉 mihomo 组上 exclude-type 每一项前后的空格再比（mihomo 不去空格，“direct| dns”排除不掉 dns）", [("generator/verify.py", lambda s: s.replace(
        '                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写',
        '                if not isinstance(et, str) or sorted(x.strip().lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M473 写盘前检查又按大小写、先后逐字比 mihomo 组上的 exclude-type（mihomo 认的写法也拦）", [("generator/verify.py", lambda s: s.replace(
        '                if not isinstance(et, str) or sorted(x.lower() for x in et.split("|")) != sorted(MIHOMO_EXCLUDE_TYPES.split("|")):\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写',
        '                if et != MIHOMO_EXCLUDE_TYPES:\n'
        '                    problems.append(f"组 {g[\'name\']} 直接用订阅，应该在组上也写', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M474 写盘前检查又放过不直接用订阅、却写了 exclude-type 的 mihomo 组", [("generator/verify.py", lambda s: s.replace(
        '            elif et is not None:\n                problems.append(f"组 {g[\'name\']} 不直接用订阅，不该写 exclude-type（写明的 DIRECT、REJECT',
        '            elif False:\n                problems.append(f"组 {g[\'name\']} 不直接用订阅，不该写 exclude-type（写明的 DIRECT、REJECT', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M475 写盘前检查又放过写明了 DIRECT、REJECT 又写了 exclude-type 的 mihomo 组", [("generator/verify.py", lambda s: s.replace(
        '            if listed and et is not None:\n', '            if False:\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M476 写盘前检查又只认 include-all-providers 算拉订阅（include-all、include-all-proxies、use 拉了也不查）", [("generator/verify.py", lambda s: s.replace(
        '            pulls = bool(g.get("include-all") or g.get("include-all-providers") or g.get("include-all-proxies") or g.get("use"))\n',
        '            pulls = bool(g.get("include-all-providers"))\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    ("M477 写盘前检查又只查写明的 DIRECT、不查 REJECT", [("generator/verify.py", lambda s: s.replace(
        '            listed = [x for x in (g.get("proxies") or []) if str(x).upper() in ("DIRECT", "REJECT")]\n',
        '            listed = [x for x in (g.get("proxies") or []) if str(x).upper() == "DIRECT"]\n', 1))],
     "test_mihomo_simple_groups_exclude_type"),
    # ---- 2026-12-16：使用者选了“乙”，mihomo 的订阅上不写 override（M303、M331、M333、M334 也跟着改写了）
    ("M478 写盘前检查又不查 mihomo 订阅上的 override", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(pv, dict) or "override" in pv:\n', '        if not isinstance(pv, dict):\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    ("M479 写盘前检查又放过空的订阅 override（override: {}）", [("generator/verify.py", lambda s: s.replace(
        '        if not isinstance(pv, dict) or "override" in pv:\n', '        if not isinstance(pv, dict) or pv.get("override"):\n', 1))],
     "test_mihomo_udp_never_falls_through_to_direct"),
    # ---- 2026-12-18：家宽版到这时还没有变异类（全套检查计划第二节第 3 项）。写盘前检查的家宽版部分、业务契约表、mihomo 的轮换；
    # 加的时候查到 PayPal 只到美国、说不清落地的排在占位后面、Loon 没有订阅、Loon 故障转移组最后是占位、Copilot 组这几条以前没有测试碰到，
    # 补了 tests/test_home.py 的 test_route_guards_loon；没有等号的行那两条检查本身抛异常时以前测试是“报错”，改成断言失败
    ("M480 写盘前检查又不查家宽版不能直连的业务组（Claude、OpenAI、PayPal 等）一路往下碰不碰得到直连", [("generator/verify.py", lambda s: s.replace(
        '    for name in HOME_NO_DIRECT + (fd,):\n', '    for name in (fd,):\n', 1))],
     "test_verify_catches_breakage"),
    ("M481 写盘前检查又不查家宽版自动换的组碰不碰得到直连、拒绝", [("generator/verify.py", lambda s: s.replace(
        '            hit = reach([name]) & bad_direct\n            if hit:\n                problems.append(f"家宽版自动换的组 {name} 碰得到',
        '            hit = set()\n            if hit:\n                problems.append(f"家宽版自动换的组 {name} 碰得到', 1))],
     "test_verify_catches_breakage"),
    ("M482 写盘前检查又放过 Claude、OpenAI 碰得到香港的节点", [("generator/verify.py", lambda s: s.replace(
        '        if name == hs["claude"] and regions & {hs["no_hk"], hs["other"]}:\n', '        if False:\n', 1).replace(
        '        if name == hs["openai"] and hs["no_hk"] in regions:\n', '        if False:\n', 1))],   # 12-19 起两条分开写
     "test_verify_catches_breakage"),
    ("M483 写盘前检查又放过 PayPal 碰得到美国以外的节点", [("generator/verify.py", lambda s: s.replace(
        '        if name == hs["paypal"] and regions != {hs["us"]}:\n', '        if False:\n', 1))],
     "test_route_guards_loon"),
    ("M484 写盘前检查又不按写死的表查 Claude、PayPal、OpenAI、国外默认、Grok 等组的成员", [("generator/verify.py", lambda s: s.replace(
        '        if name in graph and graph[name] != want:\n            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者定的，docs/06），',
        '        if False:\n            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者定的，docs/06），', 1))],
     "test_business_order_is_fixed"),
    ("M485 写盘前检查又不查其余业务组的成员和第一次导入默认选哪个", [("generator/verify.py", lambda s: s.replace(
        '        if graph[name] != want:\n            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者 2026-12-13 定的"\n',
        '        if False:\n            problems.append(f"家宽版 {name} 的成员应是 {want}（使用者 2026-12-13 定的"\n', 1))],
     "test_business_order_is_fixed"),
    ("M486 写盘前检查又放过家宽版里的 Copilot 组（应并进其他 AI）", [("generator/verify.py", lambda s: s.replace(
        '        if name in graph:\n            problems.append(f"家宽版不该有 {name} 组',
        '        if False:\n            problems.append(f"家宽版不该有 {name} 组', 1))],
     "test_route_guards_loon"),
    ("M487 写盘前检查又放过自动换的组直接用名字说不清落地的节点", [("generator/verify.py", lambda s: s.replace(
        '        if kinds.get(name) != "select":\n            problems.append(f"家宽版自动换的组 {name} 直接用了',
        '        if False:\n            problems.append(f"家宽版自动换的组 {name} 直接用了', 1))],
     "test_verify_catches_breakage"),
    ("M488 写盘前检查又放过名字说不清落地的节点排在占位前面（没点过时会用上它们）", [("generator/verify.py", lambda s: s.replace(
        '        if ph is None or ph > unsure[0]:\n', '        if False:\n', 1))],
     "test_route_guards_loon"),
    ("M489 写盘前检查又放过手动层占位前面混进别的（不是名字只指向这个地区的节点）", [("generator/verify.py", lambda s: s.replace(
        '        elif any(x not in labels or x.startswith(("u-", "m-", "ph-")) for x in mem[:ph]):\n', '        elif False:\n', 1))],
     "test_route_guards_loon"),
    ("M490 写盘前检查又放过 Loon 家宽版没有订阅", [("generator/verify.py", lambda s: s.replace(
        '    if not s.get("Remote Proxy"):\n        # 审核第 1 轮 F02', '    if False:\n        # 审核第 1 轮 F02', 1))],
     "test_route_guards_loon"),
    ("M491 写盘前检查又放过 Loon 家宽版故障转移组最后不是占位（Loon 忽略组里的手动层时会是空组）", [("generator/verify.py", lambda s: s.replace(
        '            if not graph[name] or graph[name][-1] not in local:\n', '            if False:\n', 1))],
     "test_route_guards_loon"),
    # M493、M494、M507、M508（轮换的写法）、M543、M556（“X·故障转移”）：这些组 2026-12-22 起不再有，变异一起删了
    ("M492 写盘前检查又放过 mihomo 家宽版的组写排除筛选（会去掉写明的成员）", [("generator/verify.py", lambda s: s.replace(
        'MIHOMO_HOME_FILTER_KEYS = {"include-all-providers", "filter", "empty-fallback", "exclude-type"}\n',
        'MIHOMO_HOME_FILTER_KEYS = {"include-all-providers", "filter", "exclude-filter", "empty-fallback", "exclude-type"}\n', 1))],
     "test_mihomo_group_keys"),
    ("M495 写盘前检查又按“组自己写的成员排在前面”算 mihomo 的先后（不照 GetProxies 整体按筛选重排）", [("generator/verify.py", lambda s: s.replace(
        '    if not own or len(parts) < 2:\n        return own + labels\n', '    if True:\n        return own + labels\n', 1))],
     "test_originals_pass"),
    ("M496 写盘前检查又放过 Quantumult X 家宽版订阅行里重复的键", [("generator/verify.py", lambda s: s.replace(
        '        if dup:\n            problems.append(f"{where} 有重复的键', '        if False:\n            problems.append(f"{where} 有重复的键', 1))],
     "test_verify_catches_breakage"),
    ("M497 写盘前检查又只看 Quantumult X 家宽版订阅的 enabled、opt-parser 里有没有 true 这几个字", [("generator/verify.py", lambda s: s.replace(
        '            if d.get(k) not in want:\n', '            if not any(x in str(d.get(k)) for x in want):\n', 1))],
     "test_verify_catches_breakage"),
    ("M498 写盘前检查又不查 Quantumult X 家宽版订阅行的第一段是不是链接", [("generator/verify.py", lambda s: s.replace(
        '        if not re.fullmatch(r"https?://\\S+", url):\n', '        if False:\n', 1))],
     "test_verify_catches_breakage"),
    ("M499 写盘前检查又放过 Quantumult X 家宽版订阅行里没有等号的一段", [("generator/verify.py", lambda s: s.replace(
        '        if any("=" not in x for x in fields):\n', '        if False:\n', 1))],
     "test_verify_catches_breakage"),
    ("M500 写盘前检查又在 Quantumult X 家宽版 [policy] 没有等号的行上直接抛异常（不按行报）", [("generator/verify.py", lambda s: s.replace(
        '        if "=" not in line:\n            problems.append(f"家宽版 [policy] 第 {i} 行不是',
        '        if False:\n            problems.append(f"家宽版 [policy] 第 {i} 行不是', 1))],
     "test_verify_catches_breakage"),
    ("M501 写盘前检查又在 Quantumult X [policy] 没有等号的行上直接抛异常（完整版、简易版的检查）", [("generator/verify.py", lambda s: s.replace(
        '        if "=" not in line:\n            problems.append(f"[policy] 第 {i} 行不是',
        '        if False:\n            problems.append(f"[policy] 第 {i} 行不是', 1))],
     "test_qx_policy_line_without_equals_is_reported"),
    ("M502 写盘前检查又放过 Quantumult X 家宽版的 available（按名字挑不到节点时可能直连）", [("generator/verify.py", lambda s: s.replace(
        '        if kind != "static":\n            problems.append(f"家宽版 {name} 是 {kind}',
        '        if False:\n            problems.append(f"家宽版 {name} 是 {kind}', 1))],
     "test_home.QuantumultX.test_verify_catches_breakage"),
    ("M503 写盘前检查又不查 Quantumult X 家宽版的 fallback_udp_policy", [("generator/verify.py", lambda s: s.replace(
        '        if gen.get("fallback_udp_policy") != "reject":\n', '        if False:\n', 1))],
     "test_verify_catches_breakage"),
    ("M504 写盘前检查又不查 Quantumult X 家宽版 claude.ai、anthropic.com、paypal.com 交给谁", [("generator/verify.py", lambda s: s.replace(
        '        if missing:\n            problems.append(f"家宽版缺少这几条规则（或改交给了别的组）：{missing}")\n        return problems\n',
        '        if False:\n            problems.append(f"家宽版缺少这几条规则（或改交给了别的组）：{missing}")\n        return problems\n', 1))],
     "test_verify_catches_breakage"),
    ("M505 写盘前检查又不查 mihomo 家宽版境外DNS 的 tolerance", [("generator/verify.py", lambda s: s.replace(
        '            if g.get("type") == "url-test" and g.get("tolerance") != HOME_TEST["tolerance_ms"]:\n', '            if False:\n', 1))],
     "test_mihomo_dns_group_tolerance"),
    ("M506 写盘前检查又不查 Stash 占位节点、订阅的 benchmark-url、benchmark-timeout", [("generator/verify.py", lambda s: s.replace(
        '            if have != want_bm:\n', '            if False:\n', 1))],
     "test_stash_benchmark"),
    ("M509 生成器又把 mihomo 手动层的占位排到名字说不清落地的节点后面", [("generator/home.py", lambda s: s.replace(
        'tiered=list(g.tiered) + [ph] + list(g.after_placeholder),', 'tiered=list(g.tiered) + list(g.after_placeholder) + [ph],', 1))],
     "test_home.Mihomo.test_manual_layers"),
    # 2026-12-18 定稿后全套检查查出的两个检查工具没跟上（要下载的数据，平时的自动测试不跑它们；补了离线测试）
    ("M510 真实数据路由核对又不按各端写法换期望（Loon 的国内规则写 DIRECT，报 40 处不一致）", [("tools/check_real_routes.py", lambda s: s.replace(
        '    return as_written(client, probe["expect"][client if client in rd.STRICT_KEYS else fam])\n',
        '    return probe["expect"][client if client in rd.STRICT_KEYS else fam]\n', 1))],
     "test_same_expectation_as_the_tests"),
    ("M511 图标核对又去读 Stash 换订阅用的覆写（没有策略组，报错退出）", [("tools/check_icons.py", lambda s: s.replace(
        'yaml.safe_load(text).get("proxy-groups")', 'yaml.safe_load(text)["proxy-groups"]', 1))],
     "test_reads_every_public_config_and_skips_the_override"),
    ("M512 图标核对又把家宽版算进完整版（数量对不上）", [("tools/check_icons.py", lambda s: s.replace(
        '    return {"完整版": [r for r in per_output if "-simple" not in r and "-jiakuan" not in r],',
        '    return {"完整版": [r for r in per_output if "-simple" not in r],', 1))],
     "test_each_layout_has_the_same_number_of_icons_on_every_client"),
    ("M513 官方程序检查又不把家宽版交给 mihomo -t", [("tools/check_official.py", lambda s: s.replace(
        '                "mihomo/mihomo-simple-core.yaml", "mihomo/mihomo-simple-profile.yaml",\n                "mihomo/mihomo-jiakuan-profile.yaml")',
        '                "mihomo/mihomo-simple-core.yaml", "mihomo/mihomo-simple-profile.yaml")', 1))],
     "test_official_and_field_checks_cover_every_mihomo_output"),
    ("M514 字段名对照上游源码又不查家宽版", [("tools/verify_with_upstream_source.py", lambda s: s.replace(
        '                "mihomo/mihomo-simple-profile.yaml", "mihomo/mihomo-simple-core.yaml",\n                "mihomo/mihomo-jiakuan-profile.yaml")',
        '                "mihomo/mihomo-simple-profile.yaml", "mihomo/mihomo-simple-core.yaml")', 1))],
     "test_official_and_field_checks_cover_every_mihomo_output"),
    # 2026-12-19 使用者定第 35 项 ①（docs/06）：家宽版 Claude 组去掉国外默认，每一项只在一个地区里换、碰不到香港
    ("M515 读规则源时又允许家宽版 Claude 组有国外默认", [("generator/home.py", lambda s: s.replace(
        '    if "Claude" in by and not set(by["Claude"]) <= homes:\n',
        '    if "Claude" in by and not set(by["Claude"]) <= homes | {"国外默认"}:\n', 1))],
     "test_user_requirements_are_enforced"),
    ("M516 写盘前检查又把家宽版 Claude、OpenAI 组里直接写的国外默认当例外（它里面有香港的节点）", [("generator/verify.py", lambda s: s.replace(
        'for x in reach(graph[name])} - {None}\n', 'for x in reach([y for y in graph[name] if y != "国外默认"])} - {None}\n', 1))],
     "test_claude_stays_in_one_region"),
    ("M517 写盘前检查又不查家宽版 Claude 每一项只在一个地区里换", [("generator/verify.py", lambda s: s.replace(
        '        if len(regions) != 1:\n            problems.append(f"家宽版 {hs[\'claude\']} 的选项',
        '        if False:\n            problems.append(f"家宽版 {hs[\'claude\']} 的选项', 1))],
     "test_claude_stays_in_one_region"),
    ("M518 规则源和读规则源的检查又一起把国外默认放回家宽版 Claude 组", [
        ("source/home.yaml", lambda s: s.replace(
            '      members: [新加坡家宽, 台湾家宽, 日本家宽, 美国家宽, 韩国家宽]\n',
            '      members: [新加坡家宽, 台湾家宽, 日本家宽, 美国家宽, 韩国家宽, 国外默认]\n', 1)),
        ("generator/home.py", lambda s: s.replace(
            '    if "Claude" in by and not set(by["Claude"]) <= homes:\n',
            '    if "Claude" in by and not set(by["Claude"]) <= homes | {"国外默认"}:\n', 1))],
     "test_business_members"),
    ("M519 写盘前检查的家宽版 Claude 成员名单又写回国外默认", [("generator/verify.py", lambda s: s.replace(
        '    "Claude": ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"],',
        '    "Claude": ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽", "国外默认"],', 1))],
     "test_claude_stays_in_one_region"),
    # 2026-12-21 第三轮真机（docs/08）：Loon 占位订阅默认停用（J17）、写盘前检查订阅行（L-DNS-01、J17、D06）、Loon 家宽文件头的实测三件事
    ("M520 Loon 占位订阅又默认启用（另外加了订阅时，每次回到前台都去下载不存在的网址）", [("generator/emit_loon.py", lambda s: s.replace(
        '        on = "true" if sub_urls else "false"\n', '        on = "true"\n', 1))],
     "test_loon_subscription_lines"),
    ("M521 写盘前检查又不查 Loon 订阅行的 server-dns", [("generator/verify.py", lambda s: s.replace(
        '        if "server-dns" in keys:\n', '        if False:\n', 1))],
     "test_loon_pre_write_check_catches_subscription_lines"),
    ("M522 写盘前检查又不查 Loon 占位订阅、真订阅开没开", [("generator/verify.py", lambda s: s.replace(
        '            want = "false" if LOON_SUB_PLACEHOLDER_HOST in url else "true"\n', '            want = values["enabled"]\n', 1))],
     "test_loon_pre_write_check_catches_subscription_lines"),
    ("M523 写盘前检查又不查 Loon 订阅重名", [("generator/verify.py", lambda s: s.replace(
        '    if dup:\n        problems.append(f"Loon 订阅重名', '    if False:\n        problems.append(f"Loon 订阅重名', 1))],
     "test_loon_pre_write_check_catches_subscription_lines"),
    ("M524 写盘前检查又不查 Loon 订阅行 enabled 写了几次", [("generator/verify.py", lambda s: s.replace(
        '        if keys.count("enabled") != 1:\n', '        if keys.count("enabled") == 0:\n', 1))],
     "test_loon_pre_write_check_catches_subscription_lines"),
    ("M525 Loon 家宽版文件头又不写真机看到的三件事", [("generator/home.py", lambda s: s.replace(
        '    ] + (LOON_DEVICE_HEAD if client == "loon" else []) + [\n', '    ] + [] + [\n', 1))],
     "test_loon_header_has_the_device_notes"),
    ("M526 Loon 订阅那一段又不提醒关掉托管导入的“全覆盖更新”", [("generator/emit_loon.py", lambda s: s.replace(
        '        L.append("# 用链接导入、勾了“托管”的：先在这份配置的“更新策略”里关掉“全覆盖更新”，', '        L.append("# ', 1))],
     "test_loon_subscription_lines"),
    # ---- 2026-12-22 使用者定的“Claude 组是第一目标”（docs/06）：Loon 和各端共用的 ----
    ("M527 Loon 又不拦程序自己直连的 53 端口", [("generator/emit_loon.py", lambda s: s.replace(
        '    L.append(f"DEST-PORT,{m.plain_dns_port},REJECT")\n', '', 1))],
     "LoonFrontRules.test_position"),
    ("M528 Loon 拦 53 端口的规则写到局域网前面（路由器上的 DNS 也被拦）", [("generator/emit_loon.py", lambda s: s.replace(
        '    emit(plan.lan_for("loon"))\n', '    L.append("DEST-PORT,53,REJECT")\n    emit(plan.lan_for("loon"))\n', 1).replace(
        '    L.append(f"DEST-PORT,{m.plain_dns_port},REJECT")\n', '', 1))],
     "LoonFrontRules.test_what_they_catch"),
    ("M529 Loon 又不写 Claude 程序的规则", [("generator/emit_loon.py", lambda s: s.replace(
        '    for kind, value, target in m.process_rules("loon"):\n', '    for kind, value, target in []:\n', 1))],
     "LoonFrontRules.test_position"),
    ("M530 Claude Code 只认正好叫 claude 的（npm 装的叫 claude.exe，漏掉）", [("source/project.yaml", lambda s: s.replace(
        '      - {type: PROCESS-NAME, value: "claude*", note:', '      - {type: PROCESS-NAME, value: "claude", note:', 1))],
     "LoonFrontRules.test_what_they_catch"),
    ("M531 Claude 的程序交给了“国外默认”（默认走香港）", [("source/project.yaml", lambda s: s.replace(
        '  process_group: Claude\n', '  process_group: 国外默认\n', 1))],
     "LoonFrontRules.test_what_they_catch"),
    ("M532 写盘前检查又不查 Loon 拦 53 端口、按程序分流的几条", [("generator/verify.py", lambda s: s.replace(
        '    problems = _front_problems([[x.strip() for x in line.split(",")] for line in s.get("Rule", [])],\n'
        '                               LOON_FRONT_RULES, LOON_FRONT_TYPES, "[Rule]")\n', '    problems = []\n', 1))],
     "LoonFrontRules.test_checked_before_writing"),
    ("M533 写盘前检查又不查这几条挨不挨在一起", [("generator/verify.py", lambda s: s.replace(
        '    if got != list(range(got[0], got[0] + len(want))):\n', '    if False:\n', 1))],
     "LoonFrontRules.test_checked_before_writing"),
    ("M534 写盘前检查又不查局域网是不是排在拦 53 端口前面", [("generator/verify.py", lambda s: s.replace(
        '    miss = [c for c in LAN_BEFORE_PORT if not any(len(r) > 1 and r[1] == c for r in before)]\n', '    miss = []\n', 1))],
     "LoonFrontRules.test_checked_before_writing"),
    ("M535 写盘前检查又放过拦 53 端口前面混进的别的去向", [("generator/verify.py", lambda s: s.replace(
        '    bad = [",".join(r) for r in before if len(r) < 3 or r[2] != "DIRECT"]\n', '    bad = []\n', 1))],
     "LoonFrontRules.test_checked_before_writing"),
    ("M536 Loon 简易版的地区组又没有占位节点（没有节点时是空组）", [("generator/emit_loon.py", lambda s: s.replace(
        '            if simple and g.placeholder:\n', '            if False:\n', 1))],
     "LoonSimplePlaceholders.test_groups_end_with_their_own"),
    ("M537 Loon 简易版的筛选又会收占位节点", [("generator/emit_loon.py", lambda s: s.replace(
        '_filter_regex(nf, no_placeholder=simple)', '_filter_regex(nf)', 1))],
     "LoonSimplePlaceholders.test_no_filter_picks_them"),
    ("M538 Loon 简易版的占位节点排到真节点前面（没点过就连不上）", [("generator/emit_loon.py", lambda s: s.replace(
        '                members.append(g.placeholder)\n', '                members.insert(0, g.placeholder)\n', 1))],
     "LoonSimplePlaceholders.test_groups_end_with_their_own"),
    ("M539 写盘前检查又不查简易版哪些组有占位节点、是不是本地区的", [("generator/verify.py", lambda s: s.replace(
        '        if hold != ([want[name]] if name in want else []):\n', '        if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M540 写盘前检查又不查简易版的筛选会不会收占位节点", [("generator/verify.py", lambda s: s.replace(
        '        elif hit:\n            problems.append(f"简易版的筛选',
        '        elif False:\n            problems.append(f"简易版的筛选', 1))],
     "test_layout_breakage_is_caught"),
    ("M541 写盘前检查又不查简易版 写明的组、节点筛选、占位节点 的先后", [("generator/verify.py", lambda s: s.replace(
        '            if rank != sorted(rank):\n', '            if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M542 写盘前检查又不查占位节点连的是不是本机 1 号端口", [("generator/verify.py", lambda s: s.replace(
        '            if v.strip() != "HTTP," + spec["placeholder_server"]:\n', '            if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M544 写盘前检查又不查家宽版有没有没人用的组", [("generator/verify.py", lambda s: s.replace(
        '    extra = [g for g, kind in kinds.items() if kind != "select" and g not in used and g != dns_group]\n', '    extra = []\n', 1))],
     "test_route_guards_loon"),
    ("M545 Claude 组的默认改成了台湾", [("source/groups.yaml", lambda s: s.replace(
        '{name: Claude,    category: AI, default: 新加坡, options: [台湾, ', '{name: Claude,    category: AI, default: 台湾, options: [新加坡, ', 1))],
     "ClaudeOptions.test_every_client"),
    ("M546 读规则源时又不查进程规则的表达式有没有空白、逗号", [("generator/model.py", lambda s: s.replace(
        ' or re.search(r"[\\s,()\\"\'`]", x["value"]):\n', ':\n', 1))],
     "FrontRulesSource.test_bad_settings"),
    ("M547 读规则源时又不查 Claude 程序交给的是不是已有的组", [("generator/model.py", lambda s: s.replace(
        '    if m.project["front_rules"]["process_group"] not in names:\n', '    if False:\n', 1))],
     "FrontRulesSource.test_bad_settings"),
    ("M548 版本对比又认不出多排除占位的那几条筛选", [("tools/compare_versions.py", lambda s: s.replace(
        '        if text2.startswith(extra):\n', '        if False:\n', 1))],
     "test_placeholder_condition_keeps_the_label"),
    ("M549 图标核对又把只有 mihomo 才有的“X·故障转移”算进数量", [("tools/check_icons.py", lambda s: s.replace(
        '        return name not in not_counted and not (', '        return not (', 1))],
     "test_each_layout_has_the_same_number_of_icons_on_every_client"),
    ("M550 Loon 又不写 ipv6-vif（Mac 上直接连 IPv6 地址的不进 Loon）", [("generator/emit_loon.py", lambda s: s.replace(
        '        "ipv6-vif = auto",\n', '', 1))],
     "LoonIPv6.test_written_and_checked"),
    ("M551 写盘前检查又不查 Loon 的 ipv6-vif", [("generator/verify.py", lambda s: s.replace(
        '    if [v for k, v in general if k == "ipv6-vif"] not in (["auto"], ["always"]):\n', '    if False:\n', 1))],
     "LoonIPv6.test_written_and_checked"),
    # Stash（同一天，第二步）
    ("M552 Stash 又不拦 App 自己直连的 53 端口", [("generator/emit_stash.py", lambda s: s.replace(
        '    add(f"DST-PORT,{m.plain_dns_port},REJECT")\n', '', 1))],
     "StashFrontRules.test_position"),
    ("M553 Stash 拦 53 端口的规则写到局域网前面（路由器上的 DNS 也被拦）", [("generator/emit_stash.py", lambda s: s.replace(
        '    add(f"DST-PORT,{m.plain_dns_port},REJECT")\n', '', 1).replace(
        '    emit(plan.lan_for("stash"))\n', '    add("DST-PORT,53,REJECT")\n    emit(plan.lan_for("stash"))\n', 1))],
     "StashFrontRules.test_what_it_catches"),
    ("M554 写盘前检查又不查 Stash 拦 53 端口的那一条", [("generator/verify.py", lambda s: s.replace(
        '    problems += _front_problems([[x.strip() for x in r.split(",")] for r in rules], STASH_FRONT_RULES, STASH_FRONT_TYPES, "rules")\n',
        '', 1))],
     "StashFrontRules.test_checked_before_writing"),
    ("M555 写盘前检查又放过 Stash 自己的 DNS 查询也走规则（会被拦 53 端口的规则拒绝，节点连不上）", [("generator/verify.py", lambda s: s.replace(
        '    if (c.get("dns") or {}).get("follow-rule") is not False:\n', '    if False:\n', 1))],
     "StashFrontRules.test_checked_before_writing"),
    ("M557 写盘前检查又不查 Stash 家宽版有没有没人用的组", [("generator/verify.py", lambda s: s.replace(
        '    return problems + _unused_group_problems(graph, kinds) + _home_route_problems(graph, kinds, hs, set(st["filters"].values()))\n',
        '    return problems + _home_route_problems(graph, kinds, hs, set(st["filters"].values()))\n', 1))],
     "UnusedHomeGroups.test_checked_before_writing"),
    # ---- FlClash（mihomo），2026-12-22 ----
    ("M559 mihomo 又不拦程序自己直连的 53 端口", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    rule(f"DST-PORT,{m.plain_dns_port},REJECT")\n', '', 1))],
     "MihomoFrontRules.test_position"),
    ("M560 mihomo 又不把 Claude 的程序整个交给 Claude 组", [("generator/emit_mihomo.py", lambda s: s.replace(
        '    for kind, value, target in m.process_rules("mihomo"):\n        rule(f"{kind},{value},{target}")\n', '', 1))],
     "MihomoFrontRules.test_what_they_catch"),
    ("M561 写盘前检查又不查 mihomo 拦 53 端口、按程序分流的几条", [("generator/verify.py", lambda s: s.replace(
        '                                MIHOMO_FRONT_RULES, MIHOMO_FRONT_TYPES, "rules")\n',
        '                                MIHOMO_FRONT_RULES, MIHOMO_FRONT_TYPES, "rules")[:0]\n', 1))],
     "MihomoFrontRules.test_checked_before_writing"),
    ("M562 写盘前检查又放过 mihomo 不查是哪个程序（按程序分流的规则都不起作用）", [("generator/verify.py", lambda s: s.replace(
        '    if c.get("find-process-mode") not in ("strict", "always"):\n', '    if False:\n', 1))],
     "MihomoFrontRules.test_checked_before_writing"),
    ("M563 mihomo 客户端托管版又不写严格路由（Windows 上系统会同时问别的网卡的 DNS）", [("generator/emit_mihomo.py", lambda s: s.replace(
        '        head["tun"] = {"strict-route": True}\n', '        pass\n', 1))],
     "MihomoFrontRules.test_strict_route"),
    ("M564 写盘前检查又不查 mihomo 的严格路由", [("generator/verify.py", lambda s: s.replace(
        '    if tun.get("strict-route") is not True:\n', '    if False:\n', 1))],
     "MihomoFrontRules.test_checked_before_writing"),
    ("M565 写盘前检查又放过客户端托管版在 tun 里写别的（和 App 自己定的打架）", [("generator/verify.py", lambda s: s.replace(
        '    if "mixed-port" not in c and set(tun) != {"strict-route"}:\n', '    if False:\n', 1))],
     "MihomoFrontRules.test_checked_before_writing"),
    ("M566 读规则源时又放过会匹配任何程序的进程正则", [("generator/model.py", lambda s: s.replace(
        '                    if empty: ', '                    if False: ', 1))],
     "FrontRulesSource.test_bad_settings"),
    ("M567 连接记录分析又把按程序进 Claude 组的算成和统一源不一致", [("tools/check_connections.py", lambda s: s.replace(
        '    if rec.rule == "DstPort" or rec.rule in BY_PROCESS:\n', '    if False:\n', 1))],
     "test_rules_by_process_and_port"),
    ("M568 连接记录分析又把按程序进 Claude 组、最后却直连的算成符合", [("tools/check_connections.py", lambda s: s.replace(
        '        return {"DIRECT": "direct_unexpected", "REJECT": "group_reject"}.get(rec.node, "by_process")\n',
        '        return "by_process"\n', 1))],
     "test_rules_by_process_and_port"),
    # 2026-12-22 Quantumult X 简易版的占位节点（写法同 Loon 简易版的 M536–M542）
    ("M569 Quantumult X 简易版的地区组又没有占位节点（没有节点时是空组）", [("generator/emit_qx.py", lambda s: s.replace(
        '        if (home or simple) and g.placeholder:\n', '        if home and g.placeholder:\n', 1))],
     "test_region_groups_list_the_nodes_of_their_own_region"),
    ("M570 Quantumult X 简易版的筛选又会收占位节点", [("generator/emit_qx.py", lambda s: s.replace(
        '_regex(g.nodes, simple, g.placeholder)', '_regex(g.nodes)', 1))],
     "test_simple.GroupStructure.test_foreign_default"),
    ("M571 Quantumult X 简易版组里写了占位，[server_local] 却没有这几个节点", [("generator/emit_qx.py", lambda s: s.replace(
        '    if home or simple:\n        # 占位节点', '    if home:\n        # 占位节点', 1))],
     "SameAsFullOutsideGroups.test_loon_and_quantumultx"),
    ("M572 写盘前检查又不查 Quantumult X 的占位节点连的是不是本机 1 号端口、转不转发 UDP", [("generator/verify.py", lambda s: s.replace(
        '        if v != f"http={host}:{port}, fast-open=false, udp-relay=false, tag={k}":\n', '        if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M573 写盘前检查又放过 [server_local] 里同名的两行", [("generator/verify.py", lambda s: s.replace(
        '        if tag in local:\n', '        if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M574 写盘前检查又放过没有订阅的 Quantumult X 简易版", [("generator/verify.py", lambda s: s.replace(
        'problems = [] if lines else [f"{edition}没有订阅', 'problems = [] if True else [f"{edition}没有订阅', 1))],
     "test_layout_breakage_is_caught"),
    # 同一天：Quantumult X 的筛选另外收自己写明的那个占位（官方没写混写时认哪一样）
    ("M575 Quantumult X 简易版的筛选又不收自己的占位", [("generator/emit_qx.py", lambda s: s.replace(
        '        if holder:\n', '        if False:\n', 1))],
     "test_region_groups_list_the_nodes_of_their_own_region"),
    ("M576 Quantumult X 家宽版的筛选又不收自己的占位", [("generator/home.py", lambda s: s.replace(
        'regex=keep_placeholder(f.final_regex(), man.placeholder)', 'regex=f.final_regex()', 1))],
     "test_home.QuantumultX.test_placeholders"),
    ("M577 写盘前检查又不查 Quantumult X 简易版的筛选收不收自己的占位", [("generator/verify.py", lambda s: s.replace(
        '            if hit != [want[name]]:\n', '            if False:\n', 1))],
     "test_layout_breakage_is_caught"),
    ("M578 写盘前检查又不查 Quantumult X 家宽版的筛选收了哪几个占位", [("generator/verify.py", lambda s: s.replace(
        '            if hit is not None and hit != own:\n', '            if False:\n', 1))],
     "test_home.QuantumultX.test_verify_catches_breakage"),
    ("M579 版本对比又认不出另外收一个占位的筛选", [("tools/compare_versions.py", lambda s: s.replace(
        '        if sep and own.startswith(', '        if False and own.startswith(', 1))],
     "test_placeholder_condition_keeps_the_label"),
    ("M580 Quantumult X 简易版固定了 PayPal 节点时又不收占位", [("generator/emit_qx.py", lambda s: s.replace(
        '    if simple and nf.pinned:\n        rx = f"^(?:{lit(nf.pinned)}|{lit(holder)})$"\n    elif simple:\n',
        '    if simple and not nf.pinned:\n', 1))],
     "QuantumultXPinnedNode.test_pinned_paypal_node_keeps_its_placeholder"),
    # ---- 2026-12-22 下午、晚上：每个地区组只放自己地区的节点、国外默认放全部节点、OpenAI 没有香港、PayPal 固定美国家宽（docs/06“最终诉求”）----
    ('M581 家宽版的地区组又混进别的地区的节点', [('generator/home.py', lambda s: s.replace(
        '            members=[n.of("manual", r)], tiered=tier_filters(hm, r, tids),\n', '            members=[n.of("manual", r)], tiered=[f for x in [r] + [y for y in order if y != r] for f in tier_filters(hm, x, tids)],\n', 1))],
     'test_region_groups.OneRegionPerGroup.test_home_edition'),
    ('M582 家宽版的“国外默认”又只有七个地区、没有全部节点', [('generator/home.py', lambda s: s.replace(
        'NO_PLACEHOLDER)) if foreign else None)\n', 'NO_PLACEHOLDER)) if False else None)\n', 1))],
     'test_region_groups.OneRegionPerGroup.test_foreign_default_has_every_node'),
    ('M583 家宽版的“国外默认”又把占位节点也收进来（点了连不上；生成 Stash 时那道核对也关掉）', [('generator/home.py', lambda s: s.replace(
        'with_condition(hm.short_rx.any, NO_PLACEHOLDER)', 'hm.short_rx.any', 1)),
        ('generator/emit_stash.py', lambda s: s.replace('        if hit != want:\n            raise ValueError(f"Stash 家宽版：组 {g.name} 的筛选',
                                                        '        if False:\n            raise ValueError(f"Stash 家宽版：组 {g.name} 的筛选', 1))],
     'test_region_groups.OneRegionPerGroup.test_foreign_default_has_every_node'),
    ('M584 PayPal 的固定入口又收全部美国节点', [('generator/groups.py', lambda s: s.replace(
        '            (m.short_rx.loose if placeholder else m.node_regexes())[rid], any_home_condition(m)),\n',
        '            (m.short_rx.loose if placeholder else m.node_regexes())[rid], NO_PLACEHOLDER),\n', 1).replace(
        '    from .home import any_home_condition, placeholder_name, with_condition\n',
        '    from .home import NO_PLACEHOLDER, any_home_condition, placeholder_name, with_condition\n', 1))],
     'test_paypal_entry_takes_only_us_residential_nodes'),
    ('M585 写盘前检查又不查 PayPal 的固定入口收哪些节点', [('generator/verify.py', lambda s: s.replace(
        '    if miss or extra:\n        return [f"{name} 的筛选应该只收美国的家宽', '    if False:\n        return [f"{name} 的筛选应该只收美国的家宽', 1))],
     'test_paypal_entry_takes_only_us_residential_nodes'),
    ('M586 读规则源时又放过 OpenAI 组里的香港、国外默认、直连', [('generator/model.py', lambda s: s.replace(
        '            bad = [x for x in grp.members if x not in no_hk | {m.other_region["name"]}]\n', '            bad = []\n', 1))],
     'test_fixed_members_of_claude_openai_paypal'),
    ('M587 读规则源时又放过 PayPal 的别的选项', [('generator/model.py', lambda s: s.replace(
        '        if grp.name == "PayPal" and grp.members != sorted(special_names):\n', '        if False:\n', 1))],
     'test_fixed_members_of_claude_openai_paypal'),
    ('M588 写盘前检查又不查简易版 OpenAI 组的成员', [('generator/verify.py', lambda s: s.replace(
        '            (OPENAI_GROUP, OPENAI_REGIONS, "组里不放香港节点，所以也没有国外默认；没有直连"),\n', '', 1))],
     'test_fixed_members_of_claude_openai_paypal'),
    ('M589 写盘前检查又放过直接收订阅节点的 Claude、OpenAI、PayPal 组（会收进香港节点）', [('generator/verify.py', lambda s: s.replace(
        '        if g["nodes"]:\n            problems.append(f"{name} 组不该直接收订阅节点', '        if False:\n            problems.append(f"{name} 组不该直接收订阅节点', 1))],
     'test_fixed_members_of_claude_openai_paypal'),
    ('M590 写盘前检查又放过家宽版的 OpenAI 碰得到香港', [('generator/verify.py', lambda s: s.replace(
        '        if name == hs["openai"] and hs["no_hk"] in regions:\n', '        if False:\n', 1))],
     'test_route_guards_loon'),
    # ---- Loon，2026-12-22 下午、晚上 ----
    ('M591 Loon 又只接管发往四个地址的 53 端口查询', [('generator/emit_loon.py', lambda s: s.replace(
        '        "hijack-dns = *:53",\n', '        "hijack-dns = 8.8.8.8:53,8.8.4.4:53,1.1.1.1:53,1.0.0.1:53",\n', 1))],
     'test_dns_queries_of_apps_are_taken_over'),
    ('M592 Loon 又在 [MITM] 里写空的 hostname（Mac 上命令行切换配置被拒绝）', [('generator/emit_loon.py', lambda s: s.replace(
        '"[MITM]", "skip-server-cert-verify = false"', '"[MITM]", "skip-server-cert-verify = false", "hostname = "', 1))],
     'test_no_empty_hostname'),
    ('M593 广告名单又拦支付宝、淘宝自己的接口', [('source/adblock.yaml', lambda s: s.replace(
        '  - {suffix: amdc.alipay.com, target: 国内直连,', '  - {suffix: amdc2.alipay.com, target: 国内直连,', 1))],
     'test_all_cases_all_clients'),
    # ---- FlClash 的扩展脚本（flclash_script.js、emit_flclash.py）和它的写盘前检查，2026-12-22 ----
    ('M594 FlClash 脚本：一个节点都没有的组又是空的（内核拒绝整份配置）', [('generator/flclash_script.js', lambda s: s.replace(
        'proxies: members.length ? members : ["REJECT"] };', 'proxies: members };', 1))],
     'test_flclash.Groups.test_every_member_exists'),
    ('M595 FlClash 脚本：一个节点都没有的组又改走直连', [('generator/flclash_script.js', lambda s: s.replace(
        'proxies: members.length ? members : ["REJECT"] };', 'proxies: members.length ? members : ["DIRECT"] };', 1))],
     'test_flclash.Groups.test_claude_openai_paypal'),
    ('M596 FlClash 脚本：备用机场筛空的组又不写拒绝（内核当成直连）', [('generator/flclash_script.js', lambda s: s.replace(
        ', filter: backupFilter(wants), "empty-fallback": "REJECT" };', ', filter: backupFilter(wants) };', 1))],
     'test_flclash.TwoAirports.test_provider'),
    ('M597 FlClash 脚本：备用机场的节点名又不加后缀', [('generator/flclash_script.js', lambda s: s.replace(
        ', url: link, override: { "additional-suffix": mark(备用机场名字) } } };', ', url: link } };', 1))],
     'test_flclash.TwoAirports.test_the_names_you_typed'),
    ('M598 FlClash 脚本：填了主机场的名字也不加', [('generator/flclash_script.js', lambda s: s.replace(
        '  const suffix = mark(主机场名字);\n', '  const suffix = "";\n', 1))],
     'test_flclash.TwoAirports.test_the_names_you_typed'),
    ('M599 FlClash 脚本：节点写在另外的订阅里的机场又不报错（一个节点都没有）', [('generator/flclash_script.js', lambda s: s.replace(
        '  if (!nodes.some((p) => !NOT_NODES.includes(lower(p.type))) && ', '  if (false && ', 1))],
     'test_nodes_in_providers_is_an_error'),
    ('M600 FlClash 脚本：机场到期时又报错（国内的网站也一起打不开）', [('generator/flclash_script.js', lambda s: s.replace(
        ' && Object.keys(dict(source["proxy-providers"])).length) {\n', ') {\n', 1))],
     'test_flclash.Airports.test_no_nodes'),
    ('M601 FlClash 脚本：节点和我们的组重名时又不改名（内核拒绝整份配置）', [('generator/flclash_script.js', lambda s: s.replace(
        '    if (ours.has(name)) {\n', '    if (false) {\n', 1))],
     'test_node_named_like_a_group'),
    ('M602 FlClash 脚本：节点改了名，写着它的前置代理又不跟着改', [('generator/flclash_script.js', lambda s: s.replace(
        '  nodes = nodes.map((p) => (renamed.has(p["dialer-proxy"]) ? { ...p, "dialer-proxy": renamed.get(p["dialer-proxy"]) } : p));\n', '', 1))],
     'test_node_named_like_a_group'),
    ('M603 FlClash 脚本：前置代理写的是机场的组的节点又留着（内核拒绝整份配置）', [('generator/flclash_script.js', lambda s: s.replace(
        '    if (kept.length === nodes.length) return kept;\n', '    return nodes;\n', 1))],
     'test_node_through_an_airport_group'),
    ('M604 FlClash 脚本：直连、拒绝这类条目又进组（国外默认里混进直连）', [('generator/flclash_script.js', lambda s: s.replace(
        '  const info = nodes.filter((p) => !NOT_NODES.includes(lower(p.type))).map((p) => {\n', '  const info = nodes.map((p) => {\n', 1))],
     'test_flclash.Airports.test_entries_that_are_not_nodes'),
    ('M605 FlClash 脚本：机场的规则集、对外开的入口又留着', [('generator/flclash_script.js', lambda s: s.replace(
        '  for (const key of DROPPED) delete out[key];\n', '', 1))],
     'test_airport_groups_rules_and_ports_are_gone'),
    ('M606 FlClash 脚本：又不补“是 UDP 就拒绝”的规则', [('generator/flclash_script.js', lambda s: s.replace(
        '  return [rule, `AND,((NETWORK,UDP),(', '  return [rule]; return [`AND,((NETWORK,UDP),(', 1))],
     'test_flclash.SameAsYaml.test_same'),
    ('M607 FlClash 脚本：机场写了 DNS、没打开，也照用', [('generator/flclash_script.js', lambda s: s.replace(
        '  if (theirs.enable === true && (', '  if ((', 1))],
     'test_flclash.Airports.test_no_dns_section'),
    ('M608 FlClash 脚本：机场自己问自己的那个端口又对局域网开着', [('generator/flclash_script.js', lambda s: s.replace(
        '    dns.listen = "127.0.0.1:" + port;\n', '    dns.listen = "0.0.0.0:" + port;\n', 1))],
     'test_alias_through_its_own_listener'),
    ('M609 FlClash 脚本：节点别名的查询又不写明直连（会绕回节点自己）', [('generator/flclash_script.js', lambda s: s.replace(
        'serversOf(name).map(direct)]));\n', 'serversOf(name)]));\n', 1))],
     'test_alias_through_its_own_listener'),
    ('M610 FlClash 脚本：节点的域名又不进“给真实地址”的名单', [('generator/flclash_script.js', lambda s: s.replace(
        '    dns["fake-ip-filter"] = [...dns["fake-ip-filter"], ...all];\n', '', 1))],
     'test_alias_through_its_own_listener'),
    ('M611 FlClash 脚本：机场的 hosts 又整份留着（可以把 Claude 的网址指到别处）', [('generator/flclash_script.js', lambda s: s.replace(
        '.filter(([key]) => used.includes(lower(key))));\n', ');\n', 1))],
     'test_claude_never_asks_the_airport'),
    ('M612 FlClash 脚本：机场给网站指定的 DNS 又搬进来（Claude 的网址去问机场写的）', [('generator/flclash_script.js', lambda s: s.replace(
        '    dns["nameserver-policy"] = { ...exact, ...dns["nameserver-policy"] };\n', '    dns["nameserver-policy"] = { ...exact, ...dns["nameserver-policy"], ...dict(theirs["nameserver-policy"]) };\n', 1))],
     'test_claude_never_asks_the_airport'),
    ('M613 FlClash 脚本：两个机场时又不写明主机场的节点问谁', [('generator/flclash_script.js', lambda s: s.replace(
        '  if (link) {\n    const theirPolicy', '  if (false) {\n    const theirPolicy', 1))],
     'test_flclash.TwoAirports.test_node_dns'),
    ('M614 FlClash 脚本：自动换的组又收备用机场里说不清落地的节点', [('generator/flclash_script.js', lambda s: s.replace(
        '(sure ? only : wide).slice(1);', 'wide.slice(1);', 1))],
     'test_flclash.TwoAirports.test_same_groups_as_the_main_airport'),
    ('M615 FlClash 脚本：家宽组又收备用机场的普通节点', [('generator/flclash_script.js', lambda s: s.replace(
        '(home ? `(?=.*(?:${words}))` : "")', '""', 1))],
     'test_flclash.TwoAirports.test_same_groups_as_the_main_airport'),
    ('M616 FlClash 脚本：正则里的 \\- 又原样写出来（JavaScript 的 u 模式里不合法，脚本整个跑不起来）', [('generator/emit_flclash.py', lambda s: s.replace(
        '            out.append("-" if pair == "\\\\-" and not in_class else pair)\n', '            out.append(pair)\n', 1))],
     'test_flclash.SameAsYaml.test_same'),
    ('M617 FlClash 公开的脚本里备用机场的名字又空着（两个机场的节点分不清）', [('generator/emit_flclash.py', lambda s: s.replace(
        '名字 = "备用"; // 加在备用机场', '名字 = ""; // 加在备用机场', 1))],
     'test_flclash.Verifier.test_clean'),
    ('M618 写盘前检查又不查公开的脚本里带没带链接', [('generator/verify.py', lambda s: s.replace(
        '        if len(re.findall(rf"^const {name} = {value};", text, re.M)) != 1 or text.count(f"const {name} = ") != 1:\n', '        if False:\n', 1))],
     'test_flclash.Verifier.test_catches'),
    ('M619 写盘前检查又不比扩展脚本和 YAML 的规则、DNS', [('generator/verify.py', lambda s: s.replace(
        '        if got != want:\n            problems.append(f"脚本的{what}和同一版的 YAML 不同")\n', '        if False:\n            problems.append(f"脚本的{what}和同一版的 YAML 不同")\n', 1))],
     'test_flclash.Verifier.test_catches'),
    ('M620 写盘前检查又不比扩展脚本每个组挑出来的节点', [('generator/verify.py', lambda s: s.replace(
        '        if got != want:\n            diff = next(', '        if False:\n            diff = next(', 1))],
     'test_flclash.Verifier.test_catches'),
    ('M621 写盘前检查又跳过扩展脚本', [('generator/verify.py', lambda s: s.replace(
        '                out += [f"{rel}：{p}" for p in check_flclash(text, twin)]\n', '                pass\n', 1))],
     'test_flclash.Verifier.test_wired_into_check_outputs'),
    # ---- Stash 盖在机场配置上的覆写（emit_stash.build_on_airport、stash_rename.js）和它的写盘前检查，2026-12-22 ----
    ('M622 Stash 覆写的规则又没写“整个换掉”（插在机场的前面，机场的规则还在后面）', [('generator/emit_stash.py', lambda s: s.replace(
        '    out += ["", "rules: #!replace"] + rules + [""]\n', '    out += ["", "rules:"] + rules + [""]\n', 1))],
     'test_stash.OnAirport.test_verify_catches'),
    ('M623 Stash 覆写又不给归 Claude 的网址指定国外 DNS', [('generator/emit_stash.py', lambda s: s.replace(
        '    dns["nameserver-policy"] = {**dns["nameserver-policy"], **claude_dns(m, rules)}\n', '', 1))],
     'test_claude_names_never_go_to_the_airport_dns'),
    ('M624 Stash 覆写又把机场查节点用的 DNS 换掉（节点大部分连不上）', [('generator/emit_stash.py', lambda s: s.replace(
        'ON_AIRPORT_DNS = ("follow-rule", ', 'ON_AIRPORT_DNS = ("nameserver", "follow-rule", ', 1))],
     'test_nodes_dns_and_hosts_of_the_airport_survive'),
    ('M625 Stash 两个机场：备用机场节点的域名又不单独指定用哪个 DNS 查', [('generator/emit_stash.py', lambda s: s.replace(
        '        dns["nameserver-policy"]["rule-set:" + DOMAINS_SET] = f"${{args.{BACKUP_DNS_ARG}}}"\n', '', 1))],
     'test_the_domains_of_the_nodes'),
    ('M626 Stash 两个机场：备用机场没下载下来时又回空的节点表（Stash 当成直连）', [('generator/stash_rename.js', lambda s: s.replace(
        '    status: nodes ? 200 : 502,\n', '    status: 200,\n', 1))],
     'test_a_broken_link_is_an_error_not_an_empty_list'),
    ('M627 Stash 两个机场：机场回的不是 200 也照收', [('generator/stash_rename.js', lambda s: s.replace(
        'const failed = error || response.status !== 200;', 'const failed = error;', 1))],
     'test_refused_by_the_airport'),
    ('M628 Stash 两个机场：交给 Stash 的又不只是节点（机场自己的 hosts、dns 也带上了）', [('generator/stash_rename.js', lambda s: s.replace(
        'section(renameNodes(text, "·" + name.trim()), "proxies")', 'renameNodes(text, "·" + name.trim())', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M629 Stash 两个机场：节点里面别的 name（例如请求头里的）也被改了', [('generator/clash_text.js', lambda s: s.replace(
        '      found[key] = braces();\n', '      found[key] = braces(spots);\n', 1))],
     'test_stash.TwoAirports.test_names'),
    ('M630 Stash 两个机场：备用机场的节点名又不加后缀', [('generator/clash_text.js', lambda s: s.replace(
        '{ name: name + suffix }', '{ name }', 1))],
     'test_stash.TwoAirports.test_names'),
    ('M631 写盘前检查又放过覆写里多写的几项（会改到机场的配置）', [('generator/verify.py', lambda s: s.replace(
        '    if not isinstance(c, dict) or list(c) != keys:\n', '    if not isinstance(c, dict):\n', 1))],
     'test_stash.OnAirport.test_verify_catches'),
    ('M632 写盘前检查又不查覆写的 dns 只写了哪几项（会盖掉机场的 DNS 服务器）', [('generator/verify.py', lambda s: s.replace(
        '    if list(c["dns"]) != STASH_ON_AIRPORT_DNS:\n', '    if False:\n', 1))],
     'test_stash.OnAirport.test_verify_catches'),
    ('M633 写盘前检查又不查两个机场的那几段（参数、假地址、改名的脚本）', [('generator/verify.py', lambda s: s.replace(
        '    problems = _check_two_airports(c) if two else []\n', '    problems = []\n', 1))],
     'test_stash.TwoAirports.test_verify_catches'),
    # ---- Loon、Quantumult X 给节点名加后缀的解析器（backup.py、backup_parser.js），2026-12-22 晚上 ----
    ('M634 解析器又把机场给节点用的 [Host] 也改了（节点连不上）', [('generator/backup_parser.js', lambda s: s.replace(
        '    if (head || part !== "proxy" || ', '    if (head || ', 1))],
     'test_loon_sections'),
    ('M635 解析器又不解开整份 Base64 的订阅', [('generator/backup_parser.js', lambda s: s.replace(
        'const plain = /^[\\w+/=\\s-]+$/.test(all) ? ', 'const plain = false ? ', 1))],
     'test_backup.Parser.test_links'),
    ('M636 解析器又不改 vmess 链接里的名字', [('generator/backup_parser.js', lambda s: s.replace(
        '  if (/^vmess$/i.test(scheme) && ', '  if (false && ', 1))],
     'test_backup.Parser.test_links'),
    ('M637 解析器又不改 ssr 链接里的名字', [('generator/backup_parser.js', lambda s: s.replace(
        '  if (/^ssr$/i.test(scheme)) {', '  if (false) {', 1))],
     'test_backup.Parser.test_links'),
    ('M638 解析器在 Quantumult X 里又连规则、重写的订阅一起改', [('generator/backup_parser.js', lambda s: s.replace(
        ': !/^(?:filter|rewrite)/i.test($resource.type || "");', ': true;', 1))],
     'test_backup.Parser.test_quantumult_x'),
    ('M639 解析器碰到认不出来的一行又整份失败', [('generator/backup_parser.js', lambda s: s.replace(
        '    return attempt(() => rename(line.trim()), line);\n', '    return rename(line.trim());\n', 1))],
     'test_what_it_does_not_know_stays'),
    ('M640 Loon 的解析器插件又写最低版本（Mac 版另有一套版本号，可能装不了）', [('generator/backup.py', lambda s: s.replace(
        '        "#!type=parser",\n', '        "#!type=parser",\n        "#!loon_version=3.5.0(960)",\n', 1))],
     'test_backup.Files.test_loon'),
    ('M641 写盘前检查又不查解析器联不联网', [('generator/verify.py', lambda s: s.replace(
        '        bad = [x for x in ("http://", "https://", "fetch", ', '        bad = [x for x in [] and ("http://", "https://", "fetch", ', 1))],
     'test_backup.Files.test_verify_catches'),
    ('M642 写盘前检查又跳过解析器和两个插件', [('generator/verify.py', lambda s: s.replace(
        '            out += [f"{rel}：{p}" for p in check_backup(rel, text)]\n', '', 1))],
     'test_backup.Files.test_verify_catches'),
    # ---- 版本对比，2026-12-22 晚上 ----
    ('M643 版本对比又把两条不同的、没起名的正则写成一样的（改了也看不出来）', [('tools/compare_versions.py', lambda s: s.replace(
        ' {hashlib.sha256(text.encode(\'utf-8\')).hexdigest()[:6]}>"', '>"', 1))],
     'test_unnamed_filters_that_differ_do_not_look_the_same'),
    ('M644 版本对比又不提上一版有、这一版没有了的脚本和覆写', [('tools/compare_versions.py', lambda s: s.replace(
        'rels = sorted((set(old) | set(new)) - ', 'rels = sorted(set(new) - ', 1))],
     'test_files_not_compared_item_by_item_are_listed'),
    # ---- Stash 覆写：机场给 Claude 的网址写过国内 DNS，2026-12-22 夜里 ----
    ('M645 Stash 覆写给 Claude 的网址指定的国外 DNS 又没写“整个换掉”（机场写的国内 DNS 接在后面）', [('generator/emit_stash.py', lambda s: s.replace(
        'r"\\1 #!replace", _y({"dns"', 'r"\\1", _y({"dns"', 1))],
     'test_claude_names_never_go_to_the_airport_dns'),
    ('M646 写盘前检查又不看覆写里哪些地方写了“整个换掉”', [('generator/verify.py', lambda s: s.replace(
        '    if marked != [f"    {name}: #!replace" for name in claude] + STASH_REPLACED:\n', '    if False:\n', 1))],
     'test_stash.OnAirport.test_verify_catches'),
    ("M647 变异的改动落在更深的缩进里（别处同样的一行）又算命中（M352、M404 就这样改错了地方）", [("tools/check_mutations.py", lambda s: s.replace(
        "            deeper = i > 0 and old[0] == ", "            deeper = False and old[0] == ", 1))],
     "test_every_replace_must_hit"),
    ("M648 变异改完以后有语法错误又不报（M138 就这样，测试连程序都读不进来）", [("tools/check_mutations.py", lambda s: s.replace(
        '        if rel.endswith(".py"):\n', "        if False:\n", 1))],
     "test_every_replace_must_hit"),
    # 2026-12-24：使用者定的“住宅”、排序，和第 39 轮（两份真机报告）的修改
    ('M649 “住宅”又不算家宽', [('source/home.yaml', lambda s: s.replace(
        'words: [家宽, 家寬, 住宅]', 'words: [家宽, 家寬]', 1))],
     'test_home.Tiers.test_hand_written_samples'),
    ('M650 常用的几个组又不排在最前', [('generator/model.py', lambda s: s.replace(
        'return [self.group(x) for x in self.front], [g for g in self.groups if g.name not in self.front]', 'return [], list(self.groups)', 1))],
     'test_order_counts_and_business_groups'),
    ('M651 groups.yaml 的 front 写了没有的组、写重了又不报', [('generator/model.py', lambda s: s.replace(
        '    if len(set(m.front)) != len(m.front) or not set(m.front) <= names:\n', '    if False:\n', 1))],
     'test_front_groups_must_exist_once'),
    ('M652 版本对比又看不出“挪了位置又改了内容”的组', [('tools/compare_versions.py', lambda s: s.replace(
        '        same_name = {k for k, _ in added} & set(rk)', '        same_name = set()', 1))],
     'test_moved_group_whose_content_also_changed_is_reported'),
    ('M653 Loon、圈叉的脚本又不把 Clash 格式换成它们自己的写法（导入 0 个节点）', [('generator/backup_parser.js', lambda s: s.replace(
        'const clash = fresh ? fromClash(text) : "";', 'const clash = "";', 1))],
     'test_clash_becomes_their_own_format'),
    ('M654 Loon、圈叉的改名脚本又不去掉开头的 BOM', [('generator/backup_parser.js', lambda s: s.replace(
        '.replace(/^\\uFEFF/, "")', '', 1))],
     'test_clash_text_of_every_style'),
    ('M655 Stash 两个机场：又不去掉开头的 BOM', [('generator/stash_rename.js', lambda s: s.replace(
        '.replace(/^\\uFEFF/, "")', '', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M656 Stash 两个机场：备用机场的 hosts 别名又不用', [('generator/clash_text.js', lambda s: s.replace(
        'const to = typeof server === "string" && aliasOf(server.toLowerCase());', 'const to = "";', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M657 Stash 两个机场：换成别名以后又不补握手用的名字', [('generator/clash_text.js', lambda s: s.replace(
        '{ sni: server, servername: Host }', '{}', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M658 Stash 两个机场：节点自己写了 sni 的又被多写一个', [('generator/clash_text.js', lambda s: s.replace(
        '...(sni || servername ? {} : ', '...(false ? {} : ', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M659 Stash 两个机场：没填 DNS 又照样换成别名（哪个 DNS 都查不到）', [('generator/stash_rename.js', lambda s: s.replace(
        '    return dns.trim() === usual ? "" : to;\n', '    return to;\n', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M660 Stash 两个机场：机场换了 DNS，提醒里又不是该填的那个地址', [('generator/stash_rename.js', lambda s: s.replace(
        'if (!own.length || own.some((x) => host(x) === host(dns))) return to;', 'if (!own.length || own.some((x) => host(x) === host(dns)) || dns.trim() !== usual) return to;', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M661 写盘前检查又不比脚本认的默认值和参数的默认值', [('generator/verify.py', lambda s: s.replace(
        '    elif f\'const usual = "{args.get("backup_dns", {}).get("default")}";\' not in scripts[hook["name"]]["payload"]:\n', '    elif False:\n', 1))],
     'test_stash.TwoAirports.test_verify_catches'),
    ('M662 写盘前检查又不查备用机场 DNS 的默认值', [('generator/verify.py', lambda s: s.replace(
        '        if c["arguments"].get("backup_dns", {}).get("default") != y["dns"]["proxy-server-nameserver"][0]:\n', '        if False:\n', 1))],
     'test_stash.TwoAirports.test_verify_catches'),
    ('M663 FlClash 两个机场：填的备用机场 DNS 又不用', [('generator/flclash_script.js', lambda s: s.replace(
        'typed.length ? typed : ', '', 1))],
     'test_the_backup_airports_own_hosts_and_dns'),
    ('M664 FlClash 两个机场：备用机场的别名又没交给它的 DNS（只修好一半）', [('generator/flclash_script.js', lambda s: s.replace(
        'withAliases(entries, backupHosts)', 'entries', 1))],
     'test_the_backup_airports_own_hosts_and_dns'),
    ('M665 FlClash 两个机场：填的 hosts 又没写进配置', [('generator/flclash_script.js', lambda s: s.replace(
        'hosts: { ...backupHosts, ...hosts }', 'hosts', 1))],
     'test_the_backup_airports_own_hosts_and_dns'),
    ('M666 FlClash 两个机场：备用机场的域名又不先问内核自己（换不成别名）', [('generator/flclash_script.js', lambda s: s.replace(
        '      for (const name of entries) dns["proxy-server-nameserver-policy"][name] = [dns.listen];\n', '', 1))],
     'test_the_backup_airports_own_hosts_and_dns'),
    ('M667 读 hosts 又把注释里的也算上', [('generator/clash_text.js', lambda s: s.replace(
        'const rows = text.replace(/#.*/g, "").matchAll', 'const rows = text.matchAll', 1))],
     'test_the_backup_airports_own_hosts_and_dns'),
    ('M668 读机场的 DNS 又只认写明这个域名的，不认写它上一级的', [('generator/clash_text.js', lambda s: s.replace(
        '[...labels.slice(0, -1).map(', '[...labels.slice(0, 1).map(', 1))],
     'test_first_time'),
    ('M669 填脚本的网页又不把旧脚本里填过的搬过来', [('generator/flclash_fill.html', lambda s: s.replace(
        '.exec(text) || [])[2] || ""])', '.exec("") || [])[2] || ""])', 1))],
     'test_new_version'),
    ('M670 填脚本的网页又把机场的 hosts 整段搬进来', [('generator/clash_text.js', lambda s: s.replace(
        'Object.entries(all).filter(([name]) => servers.includes(name))', 'Object.entries(all)', 1))],
     'test_first_time'),
    ('M671 填脚本的网页又不管名字里带地区名、家宽', [('generator/flclash_fill.html', lambda s: s.replace(
        '  return bad ? "名字', '  return false ? "名字', 1))],
     'test_says_what_is_wrong'),
    ('M672 写盘前检查又不查网页有没有写明禁止联网', [('generator/verify.py', lambda s: s.replace(
        'script-src \'unsafe-inline\'; style-src \'unsafe-inline\'">""") != 1:\n', 'script-src \'unsafe-inline\'; style-src \'unsafe-inline\'">""") > 1:\n', 1))],
     'test_cannot_send_anything'),
    ('M673 写盘前检查又不查网页里有没有联网、保存的代码', [('generator/verify.py', lambda s: s.replace(
        '"eval(", "import(") if x in text]\n    if bad:\n        problems.append(f"网页只该', '"eval(", "import(") if x in text]\n    if False:\n        problems.append(f"网页只该', 1))],
     'test_cannot_send_anything'),
    ('M674 写盘前检查又不比网页认的几行和脚本开头的', [('generator/verify.py', lambda s: s.replace(
        '    if not scripts or any(', '    if False and any(', 1))],
     'test_cannot_send_anything'),
    ('M675 FlClash 又不认 Windows 桌面版自己下载的程序', [('source/project.yaml', lambda s: s.replace(
        '      - {type: PROCESS-PATH-REGEX, value: \'\\\\Packages\\\\Claude_\', note: "同上，它自己下载的程序放在用户目录的这个文件夹里（2026-12-24，docs/08 第 39 轮）"}\n', '', 1))],
     'test_claude_first.MihomoFrontRules.test_position'),
    ('M676 Stash 又不写按程序分流的规则（Mac 版）', [('generator/emit_stash.py', lambda s: s.replace(
        '    for kind, value, group in process:\n        add(f"{kind},{value},{group}")\n', '', 1))],
     'test_claude_first.StashFrontRules.test_position'),
    ('M677 Stash 归 Claude 的网址又只写带通配的（机场写了不带通配的就盖不住）', [('generator/emit_stash.py', lambda s: s.replace(
        'for name in ([f"+.{x.group(2)}"] if x.group(1) else []) + [x.group(2)]}', 'for name in ([f"+.{x.group(2)}"] if x.group(1) else [x.group(2)])}', 1))],
     'test_claude_names_never_go_to_the_airport_dns'),
    ('M678 mihomo 又给“国内直连”“广告拦截”的规则跟上不会触发的 UDP 拒绝', [('generator/emit_mihomo.py', lambda s: s.replace(
        'UDP_SAFE_TARGETS = BUILTIN_TARGETS + ("国内直连", "广告拦截")', 'UDP_SAFE_TARGETS = BUILTIN_TARGETS + ()', 1))],
     'test_mihomo_udp_never_falls_through_to_direct'),
    ('M679 写盘前检查把有节点的组也当成没有节点的（“国内直连”里加了节点看不出来）', [('generator/verify.py', lambda s: s.replace(
        'set(g["proxies"]) <= _MIHOMO_BUILTIN_OUT\n', 'set(g["proxies"]) & _MIHOMO_BUILTIN_OUT\n', 1))],
     'test_mihomo_udp_never_falls_through_to_direct'),
    ('M680 FlClash 脚本又给“国内直连”“广告拦截”的规则跟上不会触发的 UDP 拒绝', [('generator/flclash_script.js', lambda s: s.replace(
        '[...BUILTIN, "国内直连", "广告拦截"].includes(', 'BUILTIN.includes(', 1))],
     'test_flclash.SameAsYaml.test_same'),
    ('M681 查出口用的国外网站又走直连（让人误以为漏了）', [('source/services/misc.yaml', lambda s: s.replace(
        '      - {suffix: browserleaks.com, ev: maintainer, note: 真机测试里打开过，走了直连}\n', '', 1))],
     'test_real_data.RealRoutes.test_expectations_hold_with_real_sets'),
    ('M682 Stash 两个机场：备用机场用的就是普通 DNS 时，又让人去填同一个地址（填了也没用，别名一直不换）', [('generator/stash_rename.js', lambda s: s.replace(
        'if (!own.length || own.some((x) => host(x) === host(dns))) return to;', 'if (!own.length) return to;', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M683 Stash 两个机场：域名的清单里又没有别名（填好 DNS、更新了节点还是连不上，要再等清单更新）', [('generator/stash_rename.js', lambda s: s.replace(
        '[x, hosts[x] || ""]', '[x]', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M684 填脚本的网页：换了备用机场，上一家的 DNS、hosts 又留在格子里', [('generator/flclash_fill.html', lambda s: s.replace(
        '{ at(name).value = value; }', '{ if (value) at(name).value = value; }', 1))],
     'test_page_for_another_backup_airport'),
    ('M685 Stash 两个机场：换了备用机场，DNS 还填着上一家的，又不提醒', [('generator/stash_rename.js', lambda s: s.replace(
        'host(dns) === usual || theirDns.includes(dns.trim()) ? dns.trim() : usual;', 'dns.trim();', 1))],
     'test_another_backup_airport'),
    ('M686 Stash 两个机场：自己从机场的配置里抄来填上的 DNS，又天天让人改回默认的', [('generator/stash_rename.js', lambda s: s.replace(
        'host(dns) === usual || theirDns.includes(dns.trim()) ? dns.trim() : usual;', 'host(dns) === usual ? dns.trim() : usual;', 1))],
     'test_another_backup_airport'),
    # ---- Stash 两个机场：链接平时关着，下载成功的留一份（代码审核 S2），2026-12-24 ----
    ('M687 Stash 两个机场：机场的链接关着时，又不用上次下载成功的', [('generator/stash_rename.js', lambda s: s.replace(
        'if (has.used) return reply(has.used);', 'if (has.used) return reply();', 1))],
     'test_the_last_good_download_is_kept'),
    ('M688 Stash 两个机场：换了备用机场的链接，还拿上一家存着的节点来用', [('generator/stash_rename.js', lambda s: s.replace(
        'return last.link === link ? last : { link };', 'return last;', 1))],
     'test_what_is_kept_belongs_to_the_link'),
    ('M689 Stash 两个机场：没下载成功也去存，把上次好的那份盖掉', [('generator/stash_rename.js', lambda s: s.replace(
        '    if (renameNodes(fresh, "")) return reply(keep(fresh));', '    if (keep(fresh) && renameNodes(fresh, "")) return reply(fresh);', 1))],
     'test_the_last_good_download_is_kept'),
    ('M690 Stash 两个机场：只存了节点，没存机场自己的 hosts、DNS（用存着的那份时节点连不上）', [('generator/stash_rename.js', lambda s: s.replace(
        '["proxies", "hosts", "dns"].map(', '["proxies"].map(', 1))],
     'test_the_airports_own_hosts_and_dns'),
    ('M691 Stash 两个机场：存不进去的时候，下载到的节点也不要了', [('generator/stash_rename.js', lambda s: s.replace(
        '    console.log("备用机场的节点没存下来：" + e);', '    throw e;', 1))],
     'test_what_is_kept_belongs_to_the_link'),
    ('M692 Stash 两个机场：又不写节点存在哪里（重新打开 Stash 时链接关着就没有节点）', [('generator/emit_stash.py', lambda s: s.replace(
        '"path": "./providers/backup-airport.yaml", ', '', 1))],
     'test_stash.TwoAirports.test_verify_catches'),
    ('M693 写盘前检查又不管备用机场的节点存在哪里', [('generator/verify.py', lambda s: s.replace(
        ' or sub["path"] != "./providers/backup-airport.yaml"', '', 1))],
     'test_stash.TwoAirports.test_verify_catches'),
    # ---- 备用机场给节点写了几个 DNS 的都带上，2026-12-26 ----
    ("M712 读机场的 DNS 又只带头一个（机场自己的配置是几个一起问）", [("generator/clash_text.js", lambda s: s.replace(
        ".map(([, server]) => server);", ".map(([, server]) => server).slice(0, 1);", 1))],
     "test_what_it_reads_from_the_airport"),
    ("M713 FlClash 两个机场：填了几个 DNS，又只用头一个", [("generator/flclash_script.js", lambda s: s.replace(
        ".filter(Boolean).map(plain);", ".filter(Boolean).map(plain).slice(0, 1);", 1))],
     "test_only_one_of_them_filled"),
    ("M714 FlClash 两个机场：机场写在 DNS 后面的组名又留着（组已经换掉了，内核找不到）", [("generator/flclash_script.js", lambda s: s.replace(
        ".filter(Boolean).map(plain);", ".filter(Boolean);", 1))],
     "test_only_one_of_them_filled"),
    ("M715 Stash 两个机场：默认的 223.5.5.5 和机场写的是同一台、只是写法不同，又让人去改", [("generator/stash_rename.js", lambda s: s.replace(
        "own.some((x) => host(x) === host(dns))", "own.includes(dns.trim())", 1))],
     "test_the_airports_own_hosts_and_dns"),
    ("M716 Stash 两个机场：填的是机场写的第二个 DNS，又让人改成头一个", [("generator/stash_rename.js", lambda s: s.replace(
        "own.some((x) => host(x) === host(dns))", "host(own[0]) === host(dns)", 1))],
     "test_the_airports_own_hosts_and_dns"),
    ("M717 Stash 两个机场：填的和默认的是同一台，又让人改回默认的写法", [("generator/stash_rename.js", lambda s: s.replace(
        "host(dns) === usual || theirDns.includes(", "theirDns.includes(", 1))],
     "test_another_backup_airport"),
    ("M718 读 [a, b] 这样写的 DNS，又在 IPv6 地址的方括号那里断开", [("generator/clash_text.js", lambda s: s.replace(
        r"""(?:\"[^\"\\n]*\"|'[^'\\n]*'|[^\\]\"'])*""", r"""[^\\]]*""", 1))],
     "test_what_it_reads_from_the_airport"),
    ("M719 机场的 nameserver 空着，又把下一行的键当成 DNS", [("generator/clash_text.js", lambda s: s.replace(
        r"|[ \\t]*[^\\s,", r"|\\s*[^\\s,", 1))],
     "test_what_it_reads_from_the_airport"),
    ("M720 机场的 DNS 后面跟着的组名里有空格，又整个带过去（脚本按空格分，会多出一个假的，内核不收，什么网都上不了）", [("generator/clash_text.js", lambda s: s.replace(
        r"""([^\s"',]+)/gm""", r"""([^"',\n]+)/gm""", 1))],
     "test_what_it_reads_from_the_airport"),
    # ---- Loon Mac 2026.12.25-1 中午那份报告（787ad44）：整批排、不加两遍、机场自己的别名和 DNS 补回来，2026-12-26 晚上 ----
    ("M721 Loon 家宽版的“X·手动”又按档分开排（两个机场一段一段地交错）", [("generator/home.py", lambda s: s.replace(
        'return [one_list(g) if g.role == "home_region_manual" else g for g in groups]', "return groups", 1))],
     "test_home.Loon.test_manual_layers"),
    ("M722 Loon 的改名脚本：改好的一份又交回来时，名字又加了第二遍", [("generator/backup_parser.js", lambda s: s.replace(
        " && !given.includes(DONE)", "", 1))],
     "test_backup.Parser.test_never_twice"),
    ("M723 Loon 的改名脚本：密码里带着“, tag=”时，后缀又加进密码里", [("generator/backup_parser.js", lambda s: s.replace(
        "inLoon ? /^[^=]*[^=\\s](?=\\s*=\\s*[a-z][\\w-]*\\s*,)/i : ", "!/,\\s*tag\\s*=/i.test(line) ? /^[^=]*[^=\\s](?=\\s*=\\s*[a-z][\\w-]*\\s*,)/i : ", 1))],
     "test_only_the_name_before_the_equals_sign"),
    ("M724 Loon：机场自己给节点写的别名、DNS 又丢了（备用机场的韩国节点全连不上）", [("generator/backup_parser.js", lambda s: s.replace(
        "attempt(() => loonSections(forNodes(theirs)), null)", '""', 1))],
     "test_backup.Parser.test_the_airports_own_hosts_and_dns"),
    ("M725 Loon：机场的链接关着时，又不用上次抄到的别名和 DNS", [("generator/backup_parser.js", lambda s: s.replace(
        'return add(attempt(() => $persistentStore.read(key), "") || "");', 'return add("");', 1))],
     "test_backup.Parser.test_the_airports_own_hosts_and_dns"),
    ("M726 Loon：订阅自己带着 [DNS]、[Host] 的，又去下载第二次", [("generator/backup_parser.js", lambda s: s.replace(
        "  if (/^\\s*\\[(?:dns|host)\\]/im.test(nodes)) return finish(nodes);\n", "", 1))],
     "test_backup.Parser.test_the_airports_own_hosts_and_dns"),
    ("M727 Loon：机场的 DNS 后面跟着的组名又带过去（Loon 里没有那个组）", [("generator/backup_parser.js", lambda s: s.replace(
        "x.replace(/^udp:\\/\\/|#.*/g, \"\")", "x.replace(/^udp:\\/\\//g, \"\")", 1))],
     "test_backup.Parser.test_the_airports_own_hosts_and_dns"),
    ("M728 Loon：发的是 Clash 格式时，里面写着的别名和 DNS 又丢了", [("generator/backup_parser.js", lambda s: s.replace(
        "$done(loonSections(forNodes(text)) + clash + ", "$done(clash + ", 1))],
     "test_clash_brings_its_own_hosts_and_dns"),
    ("M729 整张节点表写在一行里的又认不出（Stash 的备用机场一个节点都没有）", [("generator/clash_text.js", lambda s: s.replace(
        "  if (line) {", "  if (false) {", 1))],
     "test_stash.TwoAirports.test_names"),
    ("M730 写盘前检查又不管 Loon 的改名脚本下载什么、验不验证书", [("generator/verify.py", lambda s: s.replace(
        '        if code.count("$httpClient") != 1 or ', '        if False and ', 1))],
     "test_backup.Files.test_verify_catches"),
    ("M731 Loon：第一次导入、还没有节点时，照分流走不通就算了，不再直连试一次", [("generator/backup_parser.js", lambda s: s.replace(
        'ask([{}, { node: "DIRECT" }]);', "ask([{}]);", 1))],
     "test_backup.Parser.test_the_airports_own_hosts_and_dns"),
    # ---- Loon、Quantumult X：Clash 格式换成它们自己的写法；按位置读节点，2026-12-27 ----
    ('M732 读 Clash 节点：一个读不懂，又整份失败', [('generator/clash_text.js', lambda s: s.replace(
        '    return { where: {} };\n', '    throw e;\n', 1))],
     'test_what_cannot_be_written'),
    ('M733 读 Clash 节点：注释里的“name:”又当成名字', [('generator/clash_text.js', lambda s: s.replace(
        'take(/(?:[ \\t\\n]+|#.*)*/y);\n    return at - ', 'take(/[ \\t\\n]*/y);\n    return at - ', 1))],
     'test_stash.TwoAirports.test_names'),
    ('M734 读 Clash 节点：80 列折行断成两行的名字，换行又留在名字里', [('generator/clash_text.js', lambda s: s.replace(
        'const joined = (x) => x.replace(/[ \\t]*\\n[ \\t]*/g, " ");', 'const joined = (x) => x;', 1))],
     'test_stash.TwoAirports.test_names'),
    ('M735 读 Clash 节点：双引号里的 \\U 写法（表情）又不认', [('generator/clash_text.js', lambda s: s.replace(
        '|U(.{8})', '|U(.{99})', 1))],
     'test_clash_text_of_every_style'),
    ('M736 换写法：没写 sni 的又不补服务器的域名（握手用错名字，连不上）', [('generator/backup_parser.js', lambda s: s.replace(
        '(/[a-z]/i.test(server) && !server.includes(":") ? server : "")', '""', 1))],
     'test_clash_becomes_their_own_format'),
    ('M737 换写法：vmess、vless 走 ws 又不用 Host 当握手的名字', [('generator/backup_parser.js', lambda s: s.replace(
        '(isV && net === "ws" && host) || ', '', 1))],
     'test_clash_becomes_their_own_format'),
    ('M738 换写法：圈叉的节点又不写明要验证书（它不写就是不验）', [('generator/backup_parser.js', lambda s: s.replace(
        '["tls-verification", !n.reality && String(!n.skip)]', '["tls-verification", n.skip && "false"]', 1))],
     'test_clash_becomes_their_own_format'),
    ('M739 换写法：机场写的 TLS 指纹又不带给 Loon', [('generator/backup_parser.js', lambda s: s.replace(
        '["tls-profile", n.looks]', '["tls-profile", ""]', 1))],
     'test_clash_becomes_their_own_format'),
    ('M740 换写法：少了某一项就连不上的节点又照样写出去', [('generator/backup_parser.js', lambda s: s.replace(
        '  if (odd) no(odd);\n', '', 1))],
     'test_what_cannot_be_written'),
    ('M741 换写法：99999 这样的端口又照样写出去', [('generator/backup_parser.js', lambda s: s.replace(
        ' || port < 1 || port > 65535) no(', ') no(', 1))],
     'test_what_cannot_be_written'),
    ('M742 换写法：不成样子的用户编号又照样写出去', [('generator/backup_parser.js', lambda s: s.replace(
        '  if (isV && !/^[', '  if (false && !/^[', 1))],
     'test_what_cannot_be_written'),
    ('M743 换写法：少了几个节点、为什么，又不写在末尾', [('generator/backup_parser.js', lambda s: s.replace(
        'say("写不出来、没有带过来的节点", missing), ', '', 1))],
     'test_what_cannot_be_written'),
    ('M744 换写法：哪几项没带过去又不写明', [('generator/backup_parser.js', lambda s: s.replace(
        ', say("没有带过来的项", ignored)]', ']', 1))],
     'test_what_cannot_be_written'),
    ('M745 换写法：圈叉的值里有逗号，又照样写出去（后面的全错位）', [('generator/backup_parser.js', lambda s: s.replace(
        '  if (options.some(([key, x]) => key !== "port-hopping" && /[,\\n]/.test(x))) throw new Error("值里有逗号");\n', '', 1))],
     'test_clash_becomes_their_own_format'),
    ('M746 换写法：Loon 的值里有引号，又照样写出去', [('generator/backup_parser.js', lambda s: s.replace(
        '    if (/["\\n]/.test(x)) throw new Error("值里有引号");\n', '', 1))],
     'test_what_cannot_be_written'),
    ('M747 换写法：名字里的等号、逗号又留着（那一行就断了）', [('generator/backup_parser.js', lambda s: s.replace(
        '.replace(/[=,"\\r\\n]/g, " ")', '', 1))],
     'test_names_that_would_break_the_line'),
    ('M748 没填机场名字时，Clash 格式又原样交回去', [('generator/backup_parser.js', lambda s: s.replace(
        'const fresh = isNodes && ', 'const fresh = isNodes && airport && ', 1))],
     'test_clash_brings_its_own_hosts_and_dns'),
    # ---- 2026-12-27：家宽版、简易版换成短筛选（iPhone 上的 Stash 家宽版内存不够、起不来，docs/08 第 44 轮）----
    ('M749 短筛选：自动换的组又不管名字里有没有香港', [('generator/regions.py', lambda s: s.replace(
        "strict = f\"(?!{self.has(foreign + '|' + self.names(rivals) + hk)})\" + mine", "strict = f\"(?!{self.has(foreign + '|' + self.names(rivals))})\" + mine", 1))],
     'test_hong_kong_nodes_stay_out_of_the_other_regions'),
    ('M750 短筛选：手动的组又收“香港 + 编号”的节点', [('generator/regions.py', lambda s: s.replace(
        "        return strict, f\"(?:(?!{self.has(foreign + numbered)}){mine}|{self.only(rid)})\"", "        return strict, f\"(?:(?!{self.has(foreign)}){mine}|{self.only(rid)})\"", 1))],
     'test_regions.ShortFilters.test_samples'),
    ('M751 短筛选：“解锁美国”里的美国又算数', [('generator/regions.py', lambda s: s.replace(
        '        self.until = f"[^{self.mark}]*"\n', '        self.until = ".*"\n', 1))],
     'test_regions.ShortFilters.test_samples'),
    ('M752 短筛选：一串国旗又看第一面', [('generator/regions.py', lambda s: s.replace(
        'return f"(?<!{_RI})(?:{_RI}{_RI})*(?!{ok}){_RI}{_RI}(?!{_RI})"', 'return f"(?<!{_RI})(?!{ok}){_RI}{_RI}"', 1))],
     'test_regions.ShortFilters.test_samples'),
    ('M753 短筛选：国外默认又收进提示行', [('generator/regions.py', lambda s: s.replace(
        'out.any = wrap_any(self.s, self.info + f"(?:{no_info}|', 'out.any = wrap_any(self.s, f"(?:{no_info}|', 1))],
     'test_foreign_default_takes_every_node'),
    ('M754 家宽版又用回长的筛选', [('generator/home.py', lambda s: s.replace(
        '    base = m.short_rx.strict.get(rid) or m.short_rx.loose[rid]\n', '    base = m.node_regexes_strict().get(rid) or m.node_regexes()[rid]\n', 1))],
     'test_home.Loon.test_filters'),
    ('M755 简易版又用回长的筛选', [('generator/groups.py', lambda s: s.replace(
        '    node_rx = m.short_rx.loose\n', '    node_rx = m.node_regexes()\n', 1))],
     'test_region_groups_list_the_nodes_of_their_own_region'),
    ('M756 FlClash 的脚本又用回长的筛选（和 YAML 分得不一样）', [('generator/emit_flclash.py', lambda s: s.replace(
        '    wide, sure = m.short_rx.loose, m.short_rx.strict\n', '    wide, sure = m.node_regexes(), m.node_regexes_strict()\n', 1))],
     'test_flclash.SameAsYaml.test_same'),
    ('M757 写盘前检查又不管筛选合计多长', [('generator/verify.py', lambda s: s.replace(
        '    if phone and sum(sizes) > MAX_FILTERS:\n', '    if False:\n', 1))],
     'test_filter_size_limit'),
    ('M758 写盘前检查又不管一条筛选多长', [('generator/verify.py', lambda s: s.replace(
        ' if sizes and max(sizes) > MAX_FILTER else []\n', ' if False else []\n', 1))],
     'test_filter_size_limit'),
    ('M759 写盘前检查：YAML 里引用锚点的那些组又不算进合计', [('generator/verify.py', lambda s: s.replace(
        '(named.get(name, "") if mark == "*" else rest)', '("" if mark == "*" else rest)', 1))],
     'test_filter_size_limit'),
    ('M760 节点报告又不写短筛选分得不一样的名字', [('generator/regions.py', lambda s: s.replace(
        '        if (ours, sure) != (by_rx, by_strict):\n', '        if False:\n', 1))],
     'test_short_filters_are_reported'),
    # 2026-12-27：iPhone 上圈叉家宽版整份导不进去（available 又写成员又写筛选），改成只有手选的组、另用小脚本换节点
    ('M761 圈叉家宽版又用自动换的 available（按名字挑不到节点时可能直连）', [('generator/emit_qx.py', lambda s: s.replace(
        '        kind = KIND_MAP[g.kind]\n', '        kind = "available" if g.role in ("home_home", "home_pool") else KIND_MAP[g.kind]\n', 1))],
     'test_only_static'),
    ('M762 写盘前检查又不查圈叉家宽版自动换节点的那一行', [('generator/verify.py', lambda s: s.replace(
        '    if s.get("task_local", []) != [qx["task"]]:\n', '    if False:\n', 1))],
     'test_home.QuantumultX.test_verify_catches_breakage'),
    # 2026-12-27：iPhone 上备用机场拒绝小脚本（403），一直 0 个节点
    ('M763 Stash 两个机场：机场拒绝小脚本，又不让 Stash 自己去下载（备用机场一个节点都没有）', [('generator/stash_rename.js', lambda s: s.replace(
        '    if (wantsDomains || !failed) return reply();\n', '    return reply();\n', 1))],
     'test_refused_by_the_airport'),
    ('M764 Stash 两个机场：照分流的线路下不来，又不直连再试一次', [('generator/stash_rename.js', lambda s: s.replace(
        'else ask(["", "DIRECT"]);', 'else ask([""]);', 1))],
     'test_refused_by_the_airport'),
    ('M765 Stash 两个机场：下载下来的是空的节点表，也让 Stash 自己去下载（空的当成直连）', [('generator/stash_rename.js', lambda s: s.replace(
        'if (wantsDomains || !failed) return', 'if (wantsDomains) return', 1))],
     'test_a_broken_link_is_an_error_not_an_empty_list'),
    ('M766 Stash 两个机场：日志里又带出订阅链接、地址、密钥', [('generator/stash_rename.js', lambda s: s.replace(
        r'.replace(/\S*[\w-]\.[\w-]\S*|[\da-f]*:[\da-f]*:[\da-f:]*|[\w-]{16,}/gi, "…")', '', 1))],
     'test_refused_by_the_airport'),
    ('M767 Stash 两个机场：要的是域名的清单，也回真的链接（清单变成整份订阅）', [('generator/stash_rename.js', lambda s: s.replace(
        'if (wantsDomains || !failed) return', 'if (!failed) return', 1))],
     'test_a_broken_link_is_an_error_not_an_empty_list'),
    # 圈叉家宽版自动换节点的小脚本（2026-12-27）
    ('M768 圈叉家宽版又没有自动换节点的那一行', [('generator/emit_qx.py', lambda s: s.replace(
        '    L += ["", "[rewrite_local]", "", "[task_local]"]\n    if home:\n', '    L += ["", "[rewrite_local]", "", "[task_local]"]\n    if False:\n', 1))],
     'test_switch_task'),
    ('M769 圈叉的小脚本：一次没测通就换', [('generator/qx_switch.js', lambda s: s.replace('firstAlive([...first, ...rest])', 'firstAlive(rest)', 1))],
     'test_one_failure_is_not_enough'),
    ('M770 圈叉的小脚本：你点的恢复了不换回来', [('generator/qx_switch.js', lambda s: s.replace(
        'const yours = last && last.now === now ? last.yours : now;', 'const yours = now;', 1))],
     'test_same_region_and_back'),
    ('M771 圈叉的小脚本：换过以后，你自己又点了别的不算', [('generator/qx_switch.js', lambda s: s.replace(
        'last && last.now === now ? last.yours : now', 'last ? last.yours : now', 1))],
     'test_new_click_wins'),
    ('M772 圈叉的小脚本：不按 普通 → 家宽 → 蜂窝 → 星链 换', [('generator/qx_switch.js', lambda s: s.replace(
        '.sort((a, b) => tier(a) - tier(b))', '', 1))],
     'test_first_run_picks_a_node_everywhere'),
    ('M773 圈叉的小脚本：名字说不清落地的也自动用', [('generator/qx_switch.js', lambda s: s.replace(
        'nodes.filter((x) => region.test(x))', '[...nodes]', 1))],
     'test_first_run_picks_a_node_everywhere'),
    ('M774 圈叉的小脚本：占位也当节点', [('generator/qx_switch.js', lambda s: s.replace('candidates.filter(isNode)', 'candidates', 1))],
     'test_first_run_picks_a_node_everywhere'),
    ('M775 圈叉的小脚本：没有用到的组也一直测', [('generator/qx_switch.js', lambda s: s.replace(
        ' || (isNode(now) && !used.includes(group))', '', 1))],
     'test_groups_nobody_uses'),
    ('M776 圈叉的小脚本：手机没有网也照样测、照样换', [('generator/qx_switch.js', lambda s: s.replace(
        '  await $task.fetch({ url: ONLINE, opts: { policy: "direct" } });\n', '', 1))],
     'test_offline_and_refusals'),
    ('M777 圈叉的小脚本：一个组出错，后面的组都不测了', [('generator/qx_switch.js', lambda s: s.replace(
        '      console.log(e.message);\n', '      throw e;\n', 1))],
     'test_offline_and_refusals'),
    ('M778 圈叉的小脚本连“国外默认”也管（会换到别的地区）', [('generator/emit_qx.py', lambda s: s.replace(
        'build_groups(hm, MODES, "home")) if g.placeholder]', 'build_groups(hm, MODES, "home")) if g.nodes]', 1))],
     'test_home.QuantumultXSwitch.test_verify_catches_breakage'),
    ('M779 写盘前检查又不查圈叉的小脚本管哪几个组', [('generator/verify.py', lambda s: s.replace(
        '    if groups != want or not want:\n', '    if False:\n', 1))],
     'test_home.QuantumultXSwitch.test_verify_catches_breakage'),
    ('M780 写盘前检查又不查圈叉的小脚本连哪里', [('generator/verify.py', lambda s: s.replace(
        """code.count("$task") != 1 or '{ url: ONLINE, opts: { policy: "direct" } }' not in code:""", 'False:', 1).replace(
        """    if re.findall(r"https?://[^\\s\\"'`]+", code) != online or False:""", '    if False:', 1))],
     'test_home.QuantumultXSwitch.test_verify_catches_breakage'),
    ('M781 写盘前检查又放过家宽版没有自动换节点的小脚本', [('generator/verify.py', lambda s: s.replace(
        '这次没有生成自动换节点的小脚本', '（没有小脚本）', 1))],
     'test_home.QuantumultXSwitch.test_verify_catches_breakage'),
    # 同一天：圈叉简易版、家宽版写好两条订阅
    ('M782 圈叉的备用机场那条占位订阅又是开着的', [('generator/emit_qx.py', lambda s: s.replace(
        'i > 0, bool(urls) or i == 0)', 'i > 0, True)', 1))],
     'test_home.QuantumultX.test_two_subscriptions'),
    ('M783 圈叉的主机场又要靠解析器（刚导入时下载不到，一个节点都没有）', [('generator/emit_qx.py', lambda s: s.replace(
        'i > 0, bool(urls) or i == 0)', 'True, bool(urls) or i == 0)', 1))],
     'test_home.QuantumultX.test_two_subscriptions'),
    ('M784 圈叉的配置里又没有写解析器的地址', [('generator/emit_qx.py', lambda s: s.replace(
        '*([f"resource_parser_url={backup.parser_url(m)}"] if home or simple else []),', '', 1))],
     'test_home.QuantumultX.test_two_subscriptions'),
    ('M785 写盘前检查又不看圈叉的解析器是不是我们的', [('generator/verify.py', lambda s: s.replace(
        '!= [f"resource_parser_url={parser}"]:', '== []:', 1))],
     'test_verify_catches_breakage'),
    ('M786 写盘前检查又放过圈叉的主机场经过解析器', [('generator/verify.py', lambda s: s.replace(
        '("false",) if i == 1 else ("true",)', '("false", "true")', 1))],
     'test_verify_catches_breakage'),
    ('M787 圈叉家宽版又写出没有官方例子的写法（自动选的组里写明的成员和筛选混在一行）', [('generator/emit_qx.py', lambda s: s.replace(
        '        kind = KIND_MAP[g.kind]\n', '        kind = "available" if home and g.nodes else KIND_MAP[g.kind]\n', 1))],
     'test_forms.Forms.test_every_form_has_a_source'),
    ('M788 圈叉的解析脚本：$done 后面又有别的语句（圈叉拿的是最后一句的值）', [('generator/backup_parser.js', lambda s: s.replace(
        'else addHosts(made);\n', 'else addHosts(made);\nairport;\n', 1))],
     'test_backup.Parser.test_quantumult_x'),
    ('M789 圈叉的小脚本：一个能用的都没有时，日志里什么都不写', [('generator/qx_switch.js', lambda s: s.replace(
        '  if (!good) console.log(`${group}：没有换，这个组的 ${nodes.length} 个节点一个都不通`);\n', '', 1))],
     'test_home.QuantumultXSwitch.test_whole_region_down'),
    # 2026-12-27 iPhone：Stash 拿不到的每分钟再来取一次，小脚本次次都去问机场
    ('M790 Stash 两个机场：机场一直拒绝，取节点又每分钟去问它', [('generator/stash_rename.js', lambda s: s.replace(
        'const resting = refused >= 10 && ', 'const resting = false && ', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M791 Stash 两个机场：机场拒绝过，取域名又每分钟去问它', [('generator/stash_rename.js', lambda s: s.replace(
        'if (wantsDomains ? used || refused : resting) {', 'if (wantsDomains ? used : resting) {', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M792 Stash 两个机场：机场拒绝过十次以后，再也不自己去问', [('generator/stash_rename.js', lambda s: s.replace(
        'now - at < 6 * 3600e3 && ', '', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M793 Stash 两个机场：取域名也算“刚来取过节点”（Stash 自己来的当成人点的，又不停地问）', [('generator/stash_rename.js', lambda s: s.replace(
        '  if (!wantsDomains) save({ ...stored(), seen: now });\n', '  save({ ...stored(), seen: now });\n', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M794 Stash 两个机场：没连上也算拒绝（手机没网的那几分钟，把去问的机会用完了）', [('generator/stash_rename.js', lambda s: s.replace(
        '    if (answered || !error) save({', '    save({', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M795 Stash 两个机场：歇着的时候，你点“更新”也不去问（打开了链接也更新不了）', [('generator/stash_rename.js', lambda s: s.replace(
        ' && now - seen > 30e3;', ';', 1))],
     'test_a_tap_on_update_always_asks'),
    ('M796 Stash 两个机场：两个一起来取，被拒绝的把另一个刚存好的盖掉', [('generator/stash_rename.js', lambda s: s.replace(
        'const has = stored();', 'const has = { link, used };', 1))],
     'test_two_requests_at_once'),
    ('M797 Stash 两个机场：链接填错了（机场回的不是节点），又每分钟去问它', [('generator/stash_rename.js', lambda s: s.replace(
        '    if (answered || !error) save({', '    if (failed && (answered || !error)) save({', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    ('M798 Stash 两个机场：走代理被机场拒绝、直连又连不上的，当作没连上，照旧每分钟去问', [('generator/stash_rename.js', lambda s: s.replace(
        'ask(others, !error)', 'ask(others)', 1))],
     'test_a_refusal_is_not_asked_again_every_minute'),
    # 2026-12-28 Loon Mac、iPhone：换新版时使用者装的小插件没了，改成写在配置里
    ('M799 Loon 的配置里又不带小插件（换一次新版，使用者装的就没一次）', [('generator/emit_loon.py', lambda s: s.replace(
        '          *(backup.loon_plugins(m) if home or simple else []),\n', '', 1))],
     'test_backup.Files.test_loon_configs_bring_the_plugins'),
    ('M800 Loon 自带的小插件换了标签（订阅认不出以前选的）', [('generator/backup.py', lambda s: s.replace(
        'tag=机场{which}的名字,pin=false', 'tag=机场{which},pin=false', 1))],
     'test_backup.Files.test_loon_configs_bring_the_plugins'),
    ('M801 Loon 备用机场的小插件没有默认的名字（没填就分不清是哪个机场的）', [('generator/backup.py', lambda s: s.replace(
        '"二": "备用"}', '"二": ""}', 1))],
     'test_backup.Files.test_loon'),
    ('M802 写盘前检查又不看 Loon 自带的小插件', [('generator/verify.py', lambda s: s.replace(
        '    if len(got) != len(want) or not all(map(re.fullmatch, want, got)):\n', '    if False:\n', 1))],
     'test_backup.Files.test_verify_catches'),
    # 2026-12-28 使用者定的“不换”（docs/06 第 41 项）：家宽版的 PayPal 固定用点的那个美国家宽
    ('M803 家宽版的 PayPal 又用会自动换的“美国家宽”（节点挂了地址自己变）', [
        ('source/home.yaml', lambda s: s.replace('      members: [美国家宽·手动]\n', '      members: [美国家宽]\n', 1)),
        ('generator/home.py', lambda s: s.replace('by["PayPal"] != [n.of("home_manual", "us")]:', 'by["PayPal"] != [n.of("home", "us")]:', 1)),
        ('generator/verify.py', lambda s: s.replace('    "PayPal": ["美国家宽·手动"],', '    "PayPal": ["美国家宽"],', 1).replace(
            'HOME_PAYPAL_QX = ["美国·无可用节点", "m-us-anyhome"]', 'HOME_PAYPAL_QX = ["美国家宽"]', 1).replace(
            '        if name == hs["paypal"] and auto:\n', '        if False:\n', 1))],
     'test_region_groups.OneRegionPerGroup.test_paypal_never_switches_by_itself'),
    ('M804 读规则源时又放过家宽版 PayPal 里会自动换的组', [('generator/home.py', lambda s: s.replace(
        '    if "PayPal" in by and by["PayPal"] != [n.of("home_manual", "us")]:\n', '    if False:\n', 1))],
     'test_home.BadSettings.test_user_requirements_are_enforced'),
    ('M805 写盘前检查又不看家宽版的 PayPal 碰不碰得到自动换的组', [('generator/verify.py', lambda s: s.replace(
        '        if name == hs["paypal"] and auto:\n', '        if False:\n', 1))],
     'test_home.VerifyRound2.test_route_guards_loon'),
    ('M806 圈叉家宽版的 PayPal 又用小脚本会换的“美国家宽”', [
        ('generator/home.py', lambda s: s.replace(
            'members=[], comment=g.comment.replace(f"“{g.members[0]}”里", "这个组里"), **nodes(manual[g.members[0]]))',
            'members=[n.of("home", "us")])', 1)),
        ('generator/verify.py', lambda s: s.replace(
            'HOME_PAYPAL_QX = ["美国·无可用节点", "m-us-anyhome"]', 'HOME_PAYPAL_QX = ["美国家宽"]', 1))],
     'test_home.QuantumultX.test_paypal_has_its_own_nodes'),
    ('M807 圈叉的小脚本：PayPal 里点的节点挂了又换成别的', [('generator/qx_switch.js', lambda s: s.replace(
        '!used.includes(group)', '!used.includes(group) && group !== "PayPal"', 1))],
     'test_paypal_stays_where_you_put_it'),
    ('M808 圈叉的小脚本：没点过的 PayPal 不先挑好一个（更新完就打不开，要自己点）', [
        ('generator/emit_qx.py', lambda s: s.replace(
            'build_groups(hm, MODES, "home")) if g.placeholder]', 'build_groups(hm, MODES, "home")) if g.placeholder and g.region]', 1)),
        ('generator/verify.py', lambda s: s.replace(
            '    problems = []\n    if groups != want or not want:\n', '    want.pop("PayPal")\n    problems = []\n    if groups != want or not want:\n', 1))],
     'test_first_run_picks_a_node_everywhere'),
    ('M809 写盘前检查又不看圈叉的小脚本给每个组写的是哪个地区', [('generator/verify.py', lambda s: s.replace(
        '    if groups != want or not want:\n', '    if list(groups) != list(want) or not want:\n', 1))],
     'test_home.QuantumultXSwitch.test_verify_catches_breakage'),
    ('M810 写盘前检查又不看圈叉家宽版的 PayPal 放的是什么', [('generator/verify.py', lambda s: s.replace(
        '{**HOME_FIXED_MEMBERS, "PayPal": HOME_PAYPAL_QX})', '{k: v for k, v in HOME_FIXED_MEMBERS.items() if k != "PayPal"})', 1))],
     'test_home.QuantumultX.test_verify_catches_breakage'),
]


def main(argv):
    known = [c[0].split()[0] for c in cases]
    if "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    argv, jobs = list(argv), 1
    if "--jobs" in argv:
        k = argv.index("--jobs")
        if not re.fullmatch(r"[1-9]\d?", "".join(argv[k + 1:k + 2])):
            print("--jobs 后面要写同时跑几个（1–99）", file=sys.stderr)
            return 2
        jobs = int(argv[k + 1])
        del argv[k:k + 2]
    unknown = [x for x in argv if x not in ("--check-edits", "--skip-baseline", "--all-tests") and x not in known]
    if unknown:
        # 认不出的参数不能当成“没有参数”：那样会把全部变异跑一遍
        print(f"认不出的参数：{'、'.join(unknown)}。能用的是 --jobs、--all-tests、--check-edits、--skip-baseline、--help，"
              f"或者变异的编号（{known[0]} … {known[-1]}）。", file=sys.stderr)
        return 2
    if "--check-edits" in argv:
        tmp = tempfile.mkdtemp(prefix="mut-")
        try:
            bad = 0
            for c in cases:
                dst = os.path.join(tmp, c[0].split()[0])
                for rel in {rel for rel, _ in c[1]}:                  # 只要被改的那几个文件（2026-12-22 以前每类复制整个项目）
                    os.makedirs(os.path.dirname(os.path.join(dst, rel)), exist_ok=True)
                    shutil.copyfile(os.path.join(SRC, rel), os.path.join(dst, rel))
                try:
                    apply_edits(c[0], c[1], dst)
                except (AssertionError, ValueError, AttributeError) as e:
                    bad += 1
                    print(f"[套不上] {c[0]}：{e}")
                shutil.rmtree(dst, ignore_errors=True)
            print(f"{len(cases) - bad}/{len(cases)} 个变异的改动能套到当前代码上")
            return 1 if bad else 0
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    only = [x for x in argv if not x.startswith("--")]
    # 先在没改动的副本上跑一遍：基线就有测试失败的话，后面每一类都会看到失败，结果不可信（2026-11-18 第二份全项目复核 C9：
    # 它在 Windows 上碰到的就是这样）。--skip-baseline 跳过这一步，只给已经确认过基线的试跑用
    if "--skip-baseline" not in argv and not run_baseline(jobs):
        print("基线没有通过：先修好测试再跑变异检查", flush=True)
        return 1

    def one(case):
        name, edits, expect, tests = (*case, None, None)[:4]
        return run_case(name, edits, expect, tests or (None if "--all-tests" in argv else deciding_tests(expect)))
    with ThreadPoolExecutor(jobs) as pool:
        res = list(pool.map(one, [c for c in cases if not only or c[0].split()[0] in only]))
    print(f"合计 {sum(res)}/{len(res)} 被发现", flush=True)
    # 第 33 轮 F17 单列、第 34 轮 D6-14 起不算发现：预设的那项只有报错的，列为待核（要人工看是不是环境问题）
    print(f"没算发现、只有报错的（待核）{len(ONLY_ERROR)} 类" + (f"：{'、'.join(ONLY_ERROR)}" if ONLY_ERROR else ""), flush=True)
    return 0 if res and all(res) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
