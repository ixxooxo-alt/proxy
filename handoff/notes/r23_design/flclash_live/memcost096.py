#!/usr/bin/env python3
"""FlClash 0.9.6 自带的内核（concord）读各版配置占多少内存、多久读完，和官方 mihomo v1.19.31 对照（2026-12-18）。
起因：minexp.py 的报告里，0.9.6 内核读家宽版实验配置时 VmHWM 约 82 万 KiB，官方 mihomo 读同一份约 16.5 万 KiB。
先手动试过（会话临时目录，没存）：最小配置约 2.2 万 KiB，完整版、简易版 6–7.5 万，家宽版 A′ 以前（2b0095f）约 27 万，
现在的家宽版约 82 万；一个组只放一段约 9 KB 的筛选正则约 2.5 万，同一段放进 50 个组约 9.9 万（一段约 1500 KiB，相同的段不合并）。
这个脚本把这些量法固定下来、可重跑。
做法（同 loadcost.py）：配置文本原样，只在最前面加 external-controller、mixed-port 两行（这几份配置都没有这两个键）；
订阅不下载：在它的 path（./proxy_providers/sub1.yaml）先放 140 个本机假节点（loadcost.fake_nodes，SOCKS5 指向 127.0.0.1 上没人听的端口）；
地理数据从 GEODATA_DIR 拷。在只开 lo 的新网络命名空间里跑（unshare -n），连不出去。
每份配置每个内核：启动后每 0.5 秒读一次控制口 /proxies（全部组的成员数之和）和 /proc/<pid>/status 的 VmRSS，到设定秒数为止；
“就绪”= YAML 里的组都读得到、类型对，且成员数之和已经等于最后一次读到的值；最后记 VmHWM。
“正则段”：组的 filter、exclude-filter 按反引号分开的段数之和（mihomo 的写法，一段一个正则）。
合成配置：只有一个订阅和 N 个 select 组，每组 filter 都是家宽版“台湾”组 filter 的第 1 段（台湾普通档，约 9 KB），量每段的代价
（2026-12-22 以前取的是“香港”组的第 5 段，同一条正则；这一天起地区组只有自己地区的 4 段）。
只说明这台 Linux 电脑上这两个内核的相对代价（单位 KiB，/proc 写的 kB 实际是 KiB）；手机（安卓的 FlClash 0.9.6）没量，
CPU 同时被别的实验占用时就绪秒会偏大。
用法（在仓库根目录，source ~/proxy-vendor/env.sh 以后，要 root）：
  python3 -I handoff/notes/r23_design/flclash_live/memcost096.py <新的空目录> [每份秒数，默认 40]
打印 JSON，也写进 <目录>/memcost.json；全部跑成（每份都就绪）退出码 0。"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, HERE)
import flcore  # noqa: E402
import mh  # noqa: E402
import yaml  # noqa: E402
from loadcost import fake_nodes  # noqa: E402

PORT = 19290
KIND = {"select": "Selector", "fallback": "Fallback", "url-test": "URLTest", "load-balance": "LoadBalance"}


def isolate():
    if os.environ.get("FL_IN_NETNS") != "1":
        flcore.core096_bin()
        env = dict(os.environ, FL_IN_NETNS="1")
        os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:], env)
    flcore.lo_up()
    ifs = flcore.interfaces()
    if ifs != ["lo"]:
        print(f"隔离没做成：网络命名空间里有 {ifs}，没有跑内核")
        sys.exit(2)
    return {"网卡": ifs}


def git_show(rev, path):
    return subprocess.run(["git", "-C", REPO, "show", f"{rev}:{path}"], capture_output=True, text=True, check=True).stdout


def synthetic(n):
    y = yaml.safe_load(open(os.path.join(REPO, "dist/mihomo/mihomo-jiakuan-profile.yaml"), encoding="utf-8"))
    part = next(g for g in y["proxy-groups"] if g["name"] == "台湾")["filter"].split("`")[0]
    cfg = {"mode": "rule", "log-level": "info",
           "proxy-providers": {"订阅1": {"type": "file", "path": "./proxy_providers/sub1.yaml",
                                        "health-check": {"enable": False, "url": "https://www.gstatic.com/generate_204", "interval": 300}}},
           "proxy-groups": [{"name": f"g{i}", "type": "select", "include-all-providers": True, "filter": part, "proxies": ["DIRECT"]}
                            for i in range(n)],
           "rules": ["MATCH,DIRECT"]}
    return yaml.safe_dump(cfg, allow_unicode=True, sort_keys=False, width=1 << 20)


def segments(y):
    n = 0
    for g in y.get("proxy-groups", []):
        for k in ("filter", "exclude-filter"):
            if g.get(k):
                n += g[k].count("`") + 1
    return n


def rss(pid, key="VmRSS"):
    try:
        with open(f"/proc/{pid}/status") as f:
            return next(int(x.split()[1]) for x in f if x.startswith(key + ":"))
    except (OSError, StopIteration):
        return None


def run_one(core, text, home, seconds):
    os.makedirs(os.path.join(home, "proxy_providers"))
    cfg = os.path.join(home, "config.yaml")
    with open(cfg, "w", encoding="utf-8") as f:
        f.write(f"external-controller: 127.0.0.1:{PORT}\nmixed-port: {PORT + 1}\n" + text)
    mh.write_yaml(os.path.join(home, "proxy_providers", "sub1.yaml"),
                  {"proxies": [mh.socks_node(n, 40000, i) for i, n in enumerate(fake_nodes())]})
    mh.copy_geodata(home)
    want = {g["name"]: KIND.get(g["type"], g["type"]) for g in yaml.safe_load(text)["proxy-groups"]}
    t0 = time.time()
    if core == "concord":
        c = flcore.Concord(home, cfg, PORT)
        pid = c.p.pid
    else:
        c = mh.Mihomo(home, cfg, PORT)
        pid = c.p.pid
    samples = []
    try:
        while time.time() - t0 < seconds:
            t = round(time.time() - t0, 2)
            groups_ok, total = False, None
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/proxies", timeout=5) as r:
                    data = json.load(r)["proxies"]
                groups_ok = all(data.get(n, {}).get("type") == k for n, k in want.items())
                total = sum(len(data[n].get("all", [])) for n in want if n in data)
            except (OSError, ValueError, KeyError):
                pass
            samples.append([t, rss(pid), groups_ok, total])
            time.sleep(0.5)
        hwm, last = rss(pid, "VmHWM"), rss(pid)
    finally:
        c.stop()
    final = samples[-1][3] if samples else None
    ready = next((s[0] for s in samples if s[2] and s[3] == final), None)
    keep = [s for i, s in enumerate(samples) if i % 10 == 0 or s is samples[-1]]
    return {"就绪秒": ready, "成员数之和": final, "VmHWM_KiB": hwm, "结束时VmRSS_KiB": last,
            "过程（秒、VmRSS KiB、组都在、成员数之和；每 5 秒一条）": keep}


def main():
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    proof = isolate()
    out = os.path.abspath(sys.argv[1])
    seconds = int(sys.argv[2]) if len(sys.argv) == 3 else 40
    os.makedirs(out)
    git = lambda *a: subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, check=True).stdout.strip()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    variants = [("家宽版（现在的 dist）", open(os.path.join(REPO, "dist/mihomo/mihomo-jiakuan-profile.yaml"), encoding="utf-8").read()),
                ("家宽版（A′ 以前，2b0095f）", git_show("2b0095f", "dist/mihomo/mihomo-jiakuan-profile.yaml")),
                ("完整版（现在的 dist）", open(os.path.join(REPO, "dist/mihomo/mihomo-profile.yaml"), encoding="utf-8").read()),
                ("简易版（现在的 dist）", open(os.path.join(REPO, "dist/mihomo/mihomo-simple-profile.yaml"), encoding="utf-8").read()),
                ("合成：1 个组 × 1 段", synthetic(1)), ("合成：10 个组 × 1 段", synthetic(10)), ("合成：50 个组 × 1 段", synthetic(50))]
    with open(flcore.core096_bin(), "rb") as f:
        c_sha = sha(f.read())
    with open(os.environ["MIHOMO_BIN"], "rb") as f:
        m_sha = sha(f.read())
    m_ver = subprocess.run([mh.MIHOMO, "-v"], capture_output=True, text=True).stdout.strip().splitlines()
    res = {"隔离": proof,
           "内核": {"concord": {"内核": "FlClashCore（FlClash 0.9.6 Linux 官方 deb 里的，concord 1a5fa60）", "sha256": c_sha,
                              "登记的 sha256": flcore.FLCLASH096_CORE_SHA256},
                  "mihomo": {"内核": m_ver[0] if m_ver else "mihomo", "sha256": m_sha}},
           "仓库": {"HEAD": git("rev-parse", "HEAD"), "工作区有改动": bool(git("status", "--porcelain"))},
           "假节点": len(fake_nodes()), "每份秒数": seconds, "结果": []}
    ok = True
    for i, (name, text) in enumerate(variants):
        y = yaml.safe_load(text)
        item = {"配置": name, "sha256": sha(text.encode()), "字节": len(text.encode()), "组": len(y["proxy-groups"]),
                "正则段": segments(y)}
        for core in ("concord", "mihomo"):
            r = run_one(core, text, os.path.join(out, f"{i + 1}-{core}"), seconds)
            item[core] = r
            ok &= r["就绪秒"] is not None
            print(name, core, r["就绪秒"], r["VmHWM_KiB"], file=sys.stderr, flush=True)
        res["结果"].append(item)
    text = json.dumps(res, ensure_ascii=False, indent=1).replace(out, "<运行目录>")
    with open(os.path.join(out, "memcost.json"), "w", encoding="utf-8") as f:
        f.write(text + "\n")
    print(text)
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
