"""2026-12-21 试跑这一轮新加、改写的变异：M294、M520–M526。
每类只跑预设那项测试所在的测试文件（不是全部测试）；“发现”的判据和 tools/check_mutations.py 相同。
用法（仓库根目录）：python3 handoff/notes/r23_design/device-loon-2026-12-21/mutation_trial.py M294 M520 …"""
import sys, os, importlib.util
from concurrent.futures import ProcessPoolExecutor
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../.."))
MODULE = {"M525": "test_home"}  # 其余都在 test_dns_lan


def load():
    spec = importlib.util.spec_from_file_location("cm", f"{REPO}/tools/check_mutations.py")
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


def one(mid):
    m = load()
    c = next(c for c in m.cases if c[0].split()[0] == mid)
    ok = m.run_case(c[0], c[1], c[2], tests=[MODULE.get(mid, "test_dns_lan")])
    return mid, ok, list(m.ONLY_ERROR)


if __name__ == "__main__":
    ids = sys.argv[1:]
    with ProcessPoolExecutor(max_workers=3) as ex:
        res = list(ex.map(one, ids))
    print("试跑结果：", " ".join(f"{i}={'发现' if ok else '未发现'}" for i, ok, _ in res), flush=True)
    print(f"合计 {sum(ok for _, ok, _ in res)}/{len(res)} 被发现；只有报错的：{[e for _, _, es in res for e in es]}", flush=True)
