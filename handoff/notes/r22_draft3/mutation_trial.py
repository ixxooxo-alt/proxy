#!/usr/bin/env python3
"""r22 第三份送审稿的变异试跑（不是全套：全部 302 类等使用者通知再跑，见 handoff/README.md 第 21 节第 3 条）。

试跑的是这一轮新加的 M273–M302，和跟着代码改写的 M46、M52、M84、M85、M105、M106、M222、M252、M266、M270。
预设是一项测试的名字时只跑那一项（先在没改的副本上把这些测试一起跑一遍当基线）；预设是一段文字的，要看哪项测试的
输出里有它，只能跑全部测试。“发现”的判据和 tools/check_mutations.py 完全相同（直接调它的 run_case）。
只跑一项测试时，变异让别的测试失败也看不到——这是试跑比全套弱的地方，日志每一行都写了“只跑了 …”。

用法（仓库根目录）：
  python3 -B handoff/notes/r22_draft3/mutation_trial.py targeted        预设是测试名的 34 类，加基线
  python3 -B handoff/notes/r22_draft3/mutation_trial.py full M46 M52    预设是文字的，跑全部测试（不另跑基线）
输出直接打印，退出码：都被发现为 0，有没被发现的为 1。
"""
import ast, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import check_mutations as cm  # noqa: E402

TRIAL = ["M46", "M52", "M84", "M85", "M105", "M106", "M222", "M252", "M266", "M270"] + [f"M{i}" for i in range(273, 303)]


def locate(test):
    """测试名 → unittest 的写法（模块.类.方法）；找不到、或者同名的不止一项时返回 None。"""
    hits = []
    for fn in sorted(os.listdir(os.path.join(ROOT, "tests"))):
        if fn.startswith("test_") and fn.endswith(".py"):
            tree = ast.parse(open(os.path.join(ROOT, "tests", fn), encoding="utf-8").read())
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    hits += [f"{fn[:-3]}.{node.name}.{f.name}" for f in node.body
                             if isinstance(f, ast.FunctionDef) and f.name == test]
    return hits[0] if len(hits) == 1 else None


def main(argv):
    mode, ids = (argv[0] if argv else ""), argv[1:]
    by_id = {c[0].split()[0]: c for c in cm.cases}
    if mode == "targeted":
        chosen = []
        for i in TRIAL:
            c = by_id[i]
            where = locate(c[2]) if len(c) > 2 and c[2] else None
            if where:
                chosen.append((c, where))
        print(f"预设是测试名的 {len(chosen)} 类，每类只跑预设的那一项测试", flush=True)
        if not cm.run_case("基线（不改动任何代码，跑这些预设的测试）", [], tests=sorted({w for _, w in chosen}), baseline=True):
            return 1
        results = [cm.run_case(c[0], c[1], c[2], tests=[where]) for c, where in chosen]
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
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
