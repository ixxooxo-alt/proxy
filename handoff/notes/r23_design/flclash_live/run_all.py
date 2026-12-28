#!/usr/bin/env python3
"""把这个文件夹里还在用的内核实验一次跑完：全量测试的第二部分（第一部分是 tools/run_checks.sh；两个不要同时跑，这里有些判据看时间）。
每一项一份 .txt，最后打印一张表。全部用编的机场、节点、DNS；过了不等于在 App 上过了。这 31 种假机场情形的意思见 nodedns.py 开头。

用法（先 source 检查环境的 env.sh；要能开隔离的网络，小网页那一项要 node、playwright 和 Chromium）：
  python3 -I run_all.py <结果目录> [只跑名字里带这几个字的，空格隔开]
有一项不过就以非零退出。2026-12-28 在 4 个处理器上约 8 分钟。"""
import concurrent.futures
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
FL97, OFFICIAL = "flclash097", "mihomo"
SCRIPT, OVER = {"家宽": "扩展脚本家宽版", "简易": "扩展脚本简易版"}, {"家宽": "Stash覆写家宽版", "简易": "Stash覆写简易版"}


def worlds():
    """(名字, 内核, 环境变量)：FlClash 的扩展脚本用它 0.9.7 自己的内核，Stash 的覆写借官方 mihomo，两边再各换另一个内核跑一遍两个机场的。"""
    both, two = {"KINDS": ",".join(SCRIPT.values())}, {"SECOND": "1"}
    for e in SCRIPT:
        k = {"KINDS": SCRIPT[e]}
        yield f"FlClash-两个-{e}", FL97, {**two, **k}
        yield f"FlClash-两个-{e}-mihomo", OFFICIAL, {**two, **k}
        yield f"FlClash-头一个不答-{e}", FL97, {**two, "TWODNS": "头一个不答", **k}
        yield f"FlClash-空备用-{e}", FL97, {**two, "MAIN": "空", **k}
        yield f"FlClash-过期-{e}", FL97, {"SECOND": "过期", **k}
        k = {"STASH": "1", "KINDS": OVER[e]}
        yield f"Stash-两个-{e}", OFFICIAL, {**two, **k}
        yield f"Stash-两个-{e}-fl97", FL97, {**two, **k}
        yield f"Stash-默认DNS-{e}", OFFICIAL, {**two, "FILLED": "0", "TWODNS": "公共的也行", **k}
        yield f"Stash-过期-{e}", OFFICIAL, {"SECOND": "过期", **k}
    yield "一个机场-FlClash", FL97, {"KINDS": "机场原配置," + both["KINDS"]}
    yield "一个机场-FlClash-mihomo", OFFICIAL, both
    yield "一个机场-Stash", OFFICIAL, {"STASH": "1"}
    for style in ("自己的DNS", "按域名指定", "写死地址", "没写DNS"):
        yield f"换机场-{style}-FlClash", FL97, {"AIRPORT": style, **both}
        yield f"换机场-{style}-Stash", OFFICIAL, {"AIRPORT": style, "STASH": "1"}
    yield "机场指国内DNS-FlClash", FL97, {"LEAKY": "1", **both}
    yield "机场指国内DNS-Stash", OFFICIAL, {"LEAKY": "1", "STASH": "1"}


def main():
    out, only = os.path.abspath(sys.argv[1]), sys.argv[2:]
    os.makedirs(out, exist_ok=True)
    base = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    fl97, official = base["FLCLASH097_CORE_BIN"], base["MIHOMO_BIN"]
    py = [sys.executable, "-I"]

    def job(name, cmd, env=None):
        return name, cmd, env or {}

    def script(name, file, *args, env=None):
        return job(name, [*py, os.path.join(HERE, file), *args], env)

    def work(name):
        return os.path.join(out, "运行-" + name)

    rounds = [(3, [script(n, "nodedns.py", work(n), fl97, env={**e, "CORE": c}) for n, c, e in worlds()]),
              (2, [script("断线切换-FlClash097内核", "live.py", work("断线切换-FlClash097内核"), "21000", env={"SCRIPT": "1", "CORE": "concord097"}),
                   script("断线切换-官方mihomo", "live.py", work("断线切换-官方mihomo"), "23000", env={"SCRIPT": "1", "CORE": "mihomo"})]),
              (3, [script("两个机场的先后", "mixorder.py", work("两个机场的先后")),
                   script("混进直连条目", "notnodes.py", work("混进直连条目")),
                   script("机场文件的写法", "yamltypes.py", work("机场文件的写法")),
                   script("读机场的DNS", "dnsread.py", "4000"),
                   script("链接关着-FlClash097内核", "closedlink.py", fl97, work("链接关着-FlClash097内核"), "25000"),
                   script("链接关着-官方mihomo", "closedlink.py", official, work("链接关着-官方mihomo"), "26000"),
                   job("小网页-浏览器", ["node", os.path.join(HERE, "fill_page.js"), REPO]),
                   job("复核脚本", [*py, os.path.join(REPO, "handoff", "notes", "r23_design", "review-2026-12-22", "fuhe.py"), REPO])])]

    def run(j):
        name, cmd, env = j
        t = time.time()
        path = os.path.join(out, name + ".txt")
        with open(path, "w", encoding="utf-8") as f:
            try:
                rc = subprocess.run(cmd, cwd=REPO, env={**base, **env}, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=900).returncode
            except subprocess.TimeoutExpired:
                rc = "超时"
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
        return name, rc, len(re.findall(r"^\s*PASS\b", text, re.M)), len(re.findall(r"^\s*FAIL\b", text, re.M)), time.time() - t

    bad, t0, count = [], time.time(), 0
    for workers, jobs in rounds:
        jobs = [j for j in jobs if not only or any(w in j[0] for w in only)]
        with concurrent.futures.ThreadPoolExecutor(workers) as pool:
            for name, rc, p, f, used in pool.map(run, jobs):
                count += 1
                print(f"{'过  ' if rc == 0 else '没过'} {name}：退出码 {rc}" + (f"，PASS {p}，FAIL {f}" if p + f else "") + f"，{used:.0f} 秒", flush=True)
                bad += [name] if rc != 0 else []
    print(f"{count} 项，{time.time() - t0:.0f} 秒：" + ("全部通过。" if count and not bad else f"{len(bad)} 项没过：{'、'.join(bad)}" if count else "没有这个名字的"))
    return 1 if bad or not count else 0


if __name__ == "__main__":
    sys.exit(main())
