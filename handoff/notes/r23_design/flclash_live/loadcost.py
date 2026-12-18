#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）配置的加载代价：读进去要多久、占多少内存（2026-12-16，审核第 5 轮 5.1 A′ 以后）。
起因：A′ 把 13 条轮换都展开（每个地区组后面排上这个地区的各档节点），文件从约 1.7 MB 变成约 4.4 MB；
GPT 说只算了文本大小和排序，手机上的速度、内存不能按比例推，要量。这里在电脑上量官方内核 v1.19.31（MIHOMO_BIN）。
做法：配置原样（dist 里的文件，或者用 git 从某个提交取出的旧版），只用命令行参数 -ext-ctl 开一个本机控制口读状态；
订阅不下载：在它的 path（./proxy_providers/sub1.yaml）先放一份本机假节点（SOCKS5 指向 127.0.0.1，不会真连），
文件是新的，内核直接用它、不去更新；地理数据从 GEODATA_DIR 拷。在只开 lo 的新网络命名空间里跑（unshare -n），连不出去。
量的是：从启动到控制口 /proxies 能读到全部组的秒数（“就绪”），就绪 2 秒后读 /proc/<pid>/status 的 VmRSS；
再从控制口读几条轮换的成员先后，核对和预期一致（只核对新版）。
只说明电脑上官方内核的相对代价；手机、FlClash App、订阅更新时的重新筛选都没量。FlClash 自带内核读这份配置见 core_checks.py read。
用法（在仓库根目录，source ~/proxy-vendor/env.sh 以后，要 root）：
  python3 -I handoff/notes/r23_design/flclash_live/loadcost.py <新的空目录> <旧版提交> [次数]
打印 JSON；全部跑成、新版读回的先后符合预期，退出码 0。
2026-12-18（家宽版审核第 6 轮 F07 ③）：
  - “就绪”以前是“读到的组数 ≥ YAML 里的组数”，内核自己加的 GLOBAL 也算进去；现在要 YAML 里的每个组名都读得到、类型对得上；
  - 以前只有最后一次新版核对轮换先后；现在每一次（新版、旧版）都核对组名，每一次新版都核对 4 条轮换，规则条数和 YAML 一样，
    并记下控制口报的内核版本；
  - 以前旧版只记了 "提交": "HEAD"；现在记成具体的提交号，两版文本和内核都记 sha256，也记跑的时候仓库的提交、工作区干不干净；
  - 内存：/proc 的 VmRSS 单位写的是 kB，实际是 KiB（审核第 6 轮更正），字段名改成“内存KiB”。"""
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
import mh  # noqa: E402
import yaml  # noqa: E402

PROFILE = "dist/mihomo/mihomo-jiakuan-profile.yaml"
PORT = 19190
REGIONS = {"香港": "hk", "台湾": "tw", "日本": "jp", "新加坡": "sg", "韩国": "kr", "美国": "us", "德国": "other"}
WORDS = ["", " 家宽", " 蜂窝", " 星链"]


def fake_nodes():
    """140 个：7 个地区 × 4 档 × 5 个，名字按地区、档交错排（订阅里本来就不按档排）。"""
    return [f"{r}{w} {i:02d}" for i in range(1, 6) for w in WORDS for r in REGIONS]


def run_once(cfg_text, home):
    os.makedirs(os.path.join(home, "proxy_providers"))
    with open(os.path.join(home, "config.yaml"), "w", encoding="utf-8") as f:
        f.write(cfg_text)
    mh.write_yaml(os.path.join(home, "proxy_providers", "sub1.yaml"),
                  {"proxies": [mh.socks_node(n, 40000, i) for i, n in enumerate(fake_nodes())]})
    mh.copy_geodata(home)
    y = yaml.safe_load(cfg_text)
    kind = {"select": "Selector", "fallback": "Fallback", "url-test": "URLTest", "load-balance": "LoadBalance"}
    want = {g["name"]: kind.get(g["type"], g["type"]) for g in y["proxy-groups"]}
    t0 = time.time()
    p = subprocess.Popen([os.environ["MIHOMO_BIN"], "-d", home, "-f", os.path.join(home, "config.yaml"),
                          "-ext-ctl", f"127.0.0.1:{PORT}"], stdout=open(os.path.join(home, "mihomo.log"), "wb"),
                         stderr=subprocess.STDOUT)
    ready, data = None, None
    try:
        while time.time() - t0 < 60 and p.poll() is None:
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/proxies", timeout=2) as r:
                    data = json.load(r)["proxies"]
                if all(data.get(n, {}).get("type") == t for n, t in want.items()):
                    ready = time.time() - t0
                    break
            except OSError:
                pass
            time.sleep(0.02)
        rss, extra = None, {}
        if ready is not None:
            time.sleep(2)
            with open(f"/proc/{p.pid}/status") as f:
                rss = next(int(x.split()[1]) for x in f if x.startswith("VmRSS:"))
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/proxies", timeout=5) as r:
                data = json.load(r)["proxies"]
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/rules", timeout=5) as r:
                extra["规则条数"] = len(json.load(r)["rules"])
            with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/version", timeout=5) as r:
                extra["内核报的版本"] = json.load(r)
            extra["规则条数和 YAML 一样"] = extra["规则条数"] == len(y["rules"])
            extra["组名和类型都对"] = all(data.get(n, {}).get("type") == t for n, t in want.items())
    finally:
        p.terminate()
        p.wait(10)
    return ready, rss, data, extra


def expected_chain(start, no_hk):
    order = list(REGIONS)
    seq = order[order.index(start):] + order[:order.index(start)]
    out = []
    for r in seq:
        if no_hk and r == "香港":
            continue
        out.append(("其他地区" if r == "德国" else r) + "·故障转移")
        out += [f"{r}{w} {i:02d}" for w in WORDS for i in range(1, 6)]
    return out


def main():
    if len(sys.argv) not in (3, 4):
        sys.exit(__doc__)
    if os.environ.get("LOADCOST_INNER") != "1":
        env = dict(os.environ, LOADCOST_INNER="1")
        sys.exit(subprocess.run(["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]], env=env).returncode)
    import core_checks
    core_checks.lo_up()
    isolated, proof = core_checks.isolation_proof()
    out, old_rev = os.path.abspath(sys.argv[1]), sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) == 4 else 3
    if os.path.exists(out) or not isolated:
        print(json.dumps({"错误": "目录已存在或没隔离好", "隔离": proof}, ensure_ascii=False))
        sys.exit(2)
    os.makedirs(out)
    with open(os.path.join(REPO, PROFILE), encoding="utf-8") as f:
        new = f.read()
    old = subprocess.run(["git", "-C", REPO, "show", f"{old_rev}:{PROFILE}"], capture_output=True, text=True, check=True).stdout
    git = lambda *a: subprocess.run(["git", "-C", REPO, *a], capture_output=True, text=True, check=True).stdout.strip()
    sha = lambda b: hashlib.sha256(b).hexdigest()
    with open(os.environ["MIHOMO_BIN"], "rb") as f:
        core_sha = sha(f.read())
    res = {"隔离": proof, "内核": {"sha256": core_sha}, "假节点": len(fake_nodes()),
           "仓库": {"HEAD": git("rev-parse", "HEAD"), "工作区有改动": bool(git("status", "--porcelain"))},
           "旧版": {"提交": git("rev-parse", old_rev), "sha256": sha(old.encode()), "字节": len(old.encode()),
                  "就绪秒": [], "内存KiB": [], "每次": []},
           "新版": {"文件": PROFILE, "sha256": sha(new.encode()), "字节": len(new.encode()), "就绪秒": [], "内存KiB": [], "每次": []}}
    ok = True
    for i in range(n):
        for key, text in (("旧版", old), ("新版", new)):
            ready, rss, data, extra = run_once(text, os.path.join(out, f"{key}-{i + 1}"))
            res[key]["就绪秒"].append(None if ready is None else round(ready, 2))
            res[key]["内存KiB"].append(rss)
            ok &= ready is not None and extra.get("组名和类型都对", False) and extra.get("规则条数和 YAML 一样", False)
            if key == "新版" and data:
                extra["读回的轮换先后符合预期"] = {}
                for name, start, no_hk in (("香港", "香港", False), ("台湾", "台湾", False), ("台湾·无港", "台湾", True),
                                           ("其他地区·无港", "德国", True)):
                    extra["读回的轮换先后符合预期"][name] = data.get(name, {}).get("all") == expected_chain(start, no_hk)
                ok &= all(extra["读回的轮换先后符合预期"].values())
            elif key == "新版":
                ok = False
            res[key]["每次"].append(extra)
    print(json.dumps(res, ensure_ascii=False, indent=1))
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
