#!/usr/bin/env python3
"""r22 第六份送审稿的变异试跑（不是全套：全部 399 类等使用者通知再跑，见 handoff/README.md 第 21 节第 3 条）。
照 handoff/notes/r22_draft5/mutation_trial.py 改。

试跑的是：
  - 第 33 轮（GPT 审核第五份送审稿，docs/08 第 33 轮）新加的 M370–M399；
  - 跟着代码改写的 7 类：M315、M339、M353–M356、M365（要找的代码变了）；
  - 预设的那项测试这一轮改过期望的：M212、M215、M217、M232、M233、M262、M263、M272、M325、M338、M342、M343、M364、M366。
预设都是一项测试的名字：每类只跑那一项（先在没改的副本上把这些测试一起跑一遍当基线）。
“发现”的判据和 tools/check_mutations.py 完全相同（直接调它的 run_case），断言失败和报错分开报（第 33 轮 F17）。
只跑一项测试时，变异让别的测试失败也看不到——这是试跑比全套弱的地方，日志每一行都写了“只跑了 …”。

第 33 轮 F17：第五份送审稿的这个脚本找不到预设的测试、或者同名的测试不止一项时悄悄跳过，剩下的都发现就算通过。
现在先核对：要试跑的编号都在 tools/check_mutations.py 里、每一类都有预设的测试名、每个测试名正好找到一项；
有一项对不上就退出 2，一类都不跑。最后再核对跑了的编号和要试跑的编号完全一样。

用法（仓库根目录）：
  python3 -B handoff/notes/r22_draft6/mutation_trial.py targeted        上面这些类，加基线
  python3 -B handoff/notes/r22_draft6/mutation_trial.py full M370 …     跑全部测试（不另跑基线）
输出直接打印，退出码：都被发现为 0，有没被发现的为 1，编号或测试对不上为 2。
"""
import ast
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_mutations as cm  # noqa: E402

TRIAL = ([f"M{i}" for i in range(370, 400)] + ["M315", "M339", "M353", "M354", "M355", "M356", "M365"]
         + ["M212", "M215", "M217", "M232", "M233", "M262", "M263", "M272", "M325", "M338", "M342", "M343", "M364", "M366"])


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
        if not test or not test.startswith("test_"):
            problems.append(f"{i}：预设的不是测试名（{test!r}），这个脚本只能按测试名试跑")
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
    print(f"其中只靠报错发现的 {len(cm.ONLY_ERROR)} 类" + (f"：{'、'.join(cm.ONLY_ERROR)}" if cm.ONLY_ERROR else ""), flush=True)
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
