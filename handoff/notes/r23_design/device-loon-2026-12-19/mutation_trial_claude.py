import sys, importlib.util
from concurrent.futures import ProcessPoolExecutor
import os
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
def load():
    spec = importlib.util.spec_from_file_location("cm", f"{REPO}/tools/check_mutations.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m
def one(mid):
    m = load()
    c = next(c for c in m.cases if c[0].split()[0] == mid)
    ok = m.run_case(c[0], c[1], c[2], tests=["test_home"])
    return mid, ok, list(m.ONLY_ERROR)
if __name__ == "__main__":
    ids = sys.argv[1:]
    with ProcessPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(one, ids))
    print("试跑结果：", " ".join(f"{i}={'发现' if ok else '未发现'}" for i, ok, _ in res), flush=True)
    print(f"合计 {sum(ok for _, ok, _ in res)}/{len(res)} 被发现；只有报错的：{[e for _, _, es in res for e in es]}", flush=True)
