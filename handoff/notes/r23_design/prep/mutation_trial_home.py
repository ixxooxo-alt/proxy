#!/usr/bin/env python3
"""2026-12-18 给家宽版加的变异类（M480–M509，《全套检查计划-2026-12-17.md》第二节第 3 项）的试跑，不是全套。
照同目录 mutation_trial.py（12-17）改，判据不变（直接调 tools/check_mutations.py 的 run_case：要断言失败才算发现，
预设的那项只有报错的列为待核）。
试跑 30 类：写盘前检查的家宽版部分（不能直连、不碰香港、PayPal 只到美国、业务契约表、说不清落地的排在占位后面、
Loon 订阅和故障转移组的占位、Copilot 组、mihomo A′ 的排除筛选和链、GetProxies 的重排、Quantumult X 订阅行拆字段和 [policy] 行、
Quantumult X 的占位和 UDP、固定的几条规则、境外DNS 的 tolerance、Stash 的 benchmark）和生成器 A′ 的三处（轮换里各档的先后、
不轮香港的排除、手动层占位的位置）。
每类只跑预设的那一项测试（先在没改的副本上把这些测试一起跑一遍当基线）。只跑一项测试时，变异让别的测试失败也看不到——
这是试跑比全套弱的地方。
先核对：要试跑的编号都在 tools/check_mutations.py 里、每一类都找得到要跑的那一项测试、每个测试名正好找到一项；
有一项对不上就退出 2，一类都不跑。最后再核对跑了的编号和要试跑的编号完全一样。
用法（仓库根目录）：
  python3 -B handoff/notes/r23_design/prep/mutation_trial_home.py targeted
输出直接打印，退出码：都被发现为 0，有没被发现的为 1，编号或测试对不上为 2。
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_mutations as cm  # noqa: E402

TRIAL = [f"M{i}" for i in range(480, 510)]
# 预设是一段文字的：跑哪一项测试（这一批没有）
HOST_TESTS = {}


def locate(test):
    """测试名 → unittest 的写法（模块.类.方法）的全部候选。预设里已经写成“模块.类.方法”的（M185），核对它确实存在。"""
    if "." in test:
        mod, cls, meth = test.split(".")
        return [h for h in locate(meth) if h == test]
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
