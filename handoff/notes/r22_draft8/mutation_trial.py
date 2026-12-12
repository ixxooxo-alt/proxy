#!/usr/bin/env python3
"""r22 第八份送审稿的变异试跑（不是全套：全部 432 类等代码定下来再跑，2026-12-12 使用者：“代码定下来再跑”，docs/00 最后几节）。
照 handoff/notes/r22_draft7/mutation_trial.py 改，判据不变（直接调 tools/check_mutations.py 的 run_case：要断言失败才算发现，
预设的那项只有报错的列为待核）。

这一稿按使用者 12-12 的决定改了生成器、写盘前检查和规则（docs/08 第 35 轮），试跑 32 类：
  - 新加的 M412–M425（exclude-type、Stash 的 dns.ipv6、节点分组报告的说法、Claude 组收三家）；
  - 跟着改写的 M40（js.stripe.com 的去向从国外默认改成 Claude）；
  - 改到的代码上原有的 6 类：M133（Stash 的 DNS 段，它预设的测试这一稿改了）、M331–M333（mihomo 订阅那一段和写盘前检查的同一个循环）、
    M386、M387（节点分组报告里说 direct 这类条目的那一句）；
  - 第 24 项 ②（Loon 的国内去向直接写 DIRECT，同一天后来定的）新加的 M426–M432，和改到的那几行上原有的 4 类：
    M76、M78、M87（套在 GEOIP,CN 和国内域名清单那几行上，跟着改写）、M77（预设的文字从“国内直连”改成“国内域名清单”）。
预设是测试名的，只跑那一项；预设是一段文字的 M40、M421–M424、M76–M78、M87，按下面 HOST_TESTS 写死跑哪一项测试，
输出里还要有那段文字（cases.yaml 的这些主机由 test_routing 的 test_all_cases_all_clients 核对；M40 的去向断言由
test_real_data 用官方内核结果的快照核对；M76–M78 由 test_strict 里各自那一项核对）。先在没改的副本上把这些测试一起跑一遍当基线。
只跑一项测试时，变异让别的测试失败也看不到——这是试跑比全套弱的地方，日志每一行都写了“只跑了 …”。

先核对：要试跑的编号都在 tools/check_mutations.py 里、每一类都找得到要跑的那一项测试、每个测试名正好找到一项；
有一项对不上就退出 2，一类都不跑。最后再核对跑了的编号和要试跑的编号完全一样（第 33 轮 F17）。

用法（仓库根目录）：
  python3 -B handoff/notes/r22_draft8/mutation_trial.py targeted        上面这些类，加基线
  python3 -B handoff/notes/r22_draft8/mutation_trial.py full M412 …     跑全部测试（不另跑基线）
输出直接打印，退出码：都被发现为 0，有没被发现的为 1，编号或测试对不上为 2。
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_mutations as cm  # noqa: E402

TRIAL = ([f"M{i}" for i in range(412, 426)] + ["M40", "M133", "M331", "M332", "M333", "M386", "M387"]
         + [f"M{i}" for i in range(426, 433)] + ["M76", "M77", "M78", "M87"])
# 预设是一段文字（主机名）的：跑哪一项测试（输出里仍要有那段文字）
HOST_TESTS = {"M40": "test_expectations_hold_with_real_sets", "M421": "test_all_cases_all_clients",
              "M422": "test_all_cases_all_clients", "M423": "test_all_cases_all_clients", "M424": "test_all_cases_all_clients",
              # 第 24 项 ② 改到的那几行上原有的类：预设的是一段文字
              "M76": "test_every_ip_rule_carries_no_resolve", "M77": "test_no_loon_rule_points_at_the_domestic_group",
              "M78": "test_ads_still_win_over_the_domestic_lists", "M87": "test_all_cases_all_clients"}


def locate(test):
    """测试名 → unittest 的写法（模块.类.方法）的全部候选。"""
    hits = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "tests"))):
        if fn.startswith("test_") and fn.endswith(".py"):
            with open(os.path.join(ROOT, "tests", fn), encoding="utf-8") as f:
                tree = ast.parse(f.read())
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    hits += [f"{fn[:-3]}.{node.name}.{f.name}" for f in node.body
                             if isinstance(f, ast.FunctionDef) and f.name == test]
    return hits


def plan():
    """要试跑的每一类 → (变异, 唯一的那项测试)。对不上的列出来，返回 (计划, 问题)。"""
    by_id = {c[0].split()[0]: c for c in cm.cases}
    chosen, problems = [], []
    if len(set(TRIAL)) != len(TRIAL):
        problems.append("要试跑的编号有重复")
    for i in TRIAL:
        c = by_id.get(i)
        if c is None:
            problems.append(f"{i}：tools/check_mutations.py 里没有这个编号")
            continue
        test = c[2] if len(c) > 2 else None
        if not test:
            problems.append(f"{i}：没有预设由什么发现")
            continue
        if not test.startswith("test_"):
            if i not in HOST_TESTS:
                problems.append(f"{i}：预设的是一段文字（{test!r}），HOST_TESTS 里没写跑哪一项测试")
                continue
            test = HOST_TESTS[i]
        elif i in HOST_TESTS:
            problems.append(f"{i}：预设的已经是测试名，不该再写进 HOST_TESTS")
            continue
        hits = locate(test)
        if len(hits) != 1:
            problems.append(f"{i}：预设的测试 {test} 找到 {len(hits)} 项（要正好 1 项）：{hits}")
            continue
        chosen.append((c, hits[0]))
    return chosen, problems


def main(argv):
    mode, ids = (argv[0] if argv else ""), argv[1:]
    by_id = {c[0].split()[0]: c for c in cm.cases}
    if mode == "targeted":
        chosen, problems = plan()
        if problems:
            print("要试跑的编号、测试对不上，一类都不跑：\n  " + "\n  ".join(problems), flush=True)
            return 2
        print(f"要试跑 {len(TRIAL)} 类，都找到了预设的那一项测试；每类只跑那一项", flush=True)
        if not cm.run_case("基线（不改动任何代码，跑这些预设的测试）", [], tests=sorted({w for _, w in chosen}), baseline=True):
            return 1
        ran = []
        results = []
        for c, where in chosen:
            results.append(cm.run_case(c[0], c[1], c[2], tests=[where]))
            ran.append(c[0].split()[0])
        if sorted(ran) != sorted(TRIAL):
            print(f"跑了的编号和要试跑的不一样：少了 {sorted(set(TRIAL) - set(ran))}，多了 {sorted(set(ran) - set(TRIAL))}", flush=True)
            return 2
    elif mode == "full" and ids:
        unknown = [i for i in ids if i not in by_id]
        if unknown:
            print(f"认不出的编号：{unknown}", file=sys.stderr)
            return 2
        results = [cm.run_case(by_id[i][0], by_id[i][1], by_id[i][2] if len(by_id[i]) > 2 else None) for i in ids]
    else:
        print(__doc__, file=sys.stderr)
        return 2
    print(f"合计 {sum(results)}/{len(results)} 被发现", flush=True)
    print(f"没算发现、只有报错的（待核）{len(cm.ONLY_ERROR)} 类" + (f"：{'、'.join(cm.ONLY_ERROR)}" if cm.ONLY_ERROR else ""),
          flush=True)
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
