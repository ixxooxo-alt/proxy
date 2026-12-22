#!/usr/bin/env python3
"""把 tests/ 里的测试全部跑一遍，几个进程同时跑（2026-12-22：一个进程从头跑到尾要 40 分钟）。
用法：python3 tools/run_tests.py [--jobs N]      N 缺省是 CPU 核数

一个测试文件一个进程；SPLIT 里的文件很慢，按类再拆开。每一份跑完，把它的输出（unittest -v）整段打印，最后一行是合计。
退出码：全部通过为 0；有失败、有一份没正常跑完、跑到的项数和 unittest 自己数的对不上为 1。
只想跑一部分，或者一个进程跑到底：python3 -m unittest discover -s tests [-p test_x.py] -v，结果是一样的。
"""
import argparse
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

TESTS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tests")
SPLIT = ("test_build_pipeline", "test_home")
# 有哪些测试由 unittest 自己找：每行“模块 类 项数”；导入不了的文件算一项，类写成 -
LIST = """
import collections, unittest
def each(suite):
    for t in suite:
        yield from each(t) if isinstance(t, unittest.TestSuite) else (t,)
broken = unittest.loader._FailedTest
n = collections.Counter((t._testMethodName, "-") if isinstance(t, broken) else (type(t).__module__, type(t).__qualname__)
                        for t in each(unittest.defaultTestLoader.discover(".")))
print("\\n".join(f"{m} {c} {k}" for (m, c), k in n.items()))
"""


def python(*args):
    r = subprocess.run([sys.executable, *args], cwd=TESTS, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return r.returncode, r.stdout.decode("utf-8", errors="replace")


def run_part(part):
    """跑一份（模块，或者 模块.类）。返回 (份, 退出码, 跑了几项, 输出)。"""
    code, out = python("-m", "unittest", "-v", part)
    ran = re.findall(r"^Ran (\d+) tests? in ", out, re.M)
    return part, code, int(ran[-1]) if ran else 0, out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    jobs = max(1, ap.parse_args(argv).jobs)
    start = time.time()
    code, out = python("-c", LIST)
    if code:
        print(out + "找不出有哪些测试")
        return 1
    want = {}
    for mod, cls, n in (line.split() for line in out.splitlines()):
        part = f"{mod}.{cls}" if mod in SPLIT and cls != "-" else mod
        want[part] = want.get(part, 0) + int(n)
    bad, total = [], 0
    with ThreadPoolExecutor(jobs) as pool:
        for part, code, ran, out in pool.map(run_part, sorted(want, key=lambda p: ("." not in p, p))):      # 慢的先跑
            print(f"======== {part} ========\n{out}", flush=True)
            total += ran
            if code or ran != want[part]:
                bad.append(part + ("" if ran == want[part] else f"（应有 {want[part]} 项，跑了 {ran} 项）"))
    print(f"合计：{len(want)} 份，{total} 项，{time.time() - start:.0f} 秒，"
          + ("全部通过" if want and not bad else f"没有通过：{'、'.join(bad) or '一项测试都没有'}"))
    return 1 if bad or not want else 0


if __name__ == "__main__":
    sys.exit(main())
