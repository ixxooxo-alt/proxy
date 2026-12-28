#!/usr/bin/env python3
"""两个机场一起用时，FlClash 每个组里的节点先后。2026-12-25 写的时候是按编号混着排（docs/06 第 40 项 ②）；2026.12.26-2 起改回整批排：
主机场的全部在前，备用机场的全部接在后面。期望值从 verify 算，两种排法都能核对；改回以后 2026-12-28 跑过（2026.12.28-1）。

拿 dist/flclash/ 的扩展脚本，填上备用机场的链接和两个机场的名字，照 FlClash 0.9.7 的做法合成：主机场的订阅 + 脚本 + App 的设置，由它自己的内核
跑脚本、下载备用机场、排名单；再从控制口把每个组的名单取出来，和 generator/verify.py 照官方源码另写的算法（_mihomo_members）逐个比。
同一份合成好的配置也给官方 mihomo 跑一遍。另外记下：备用机场的链接关着（403）时的名单；没填链接时和旧版是不是一字不差；起来用了多久、占多少内存。
假机场：名字的样子、每个地区的数目照使用者的两个机场（主 174、备 230），名字是编的；节点都连不上，只看名单，不看上网。
没有测：真机、App 的界面（源码 lib/common/compute.dart：默认照内核给的先后显示）、真的机场。
用法（先 source env.sh）：python3 -I mixorder.py <结果目录> [旧版脚本所在的目录，用来比内存和“没填链接时一字不差”]；有一项不过就以非零退出。"""
import concurrent.futures
import http.server
import json
import os
import re
import signal
import subprocess
import sys
import threading
import time
import urllib.request

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path[:0] = [REPO, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts")]
import mh  # noqa: E402
from generator.verify import _mihomo_members  # noqa: E402

OUT = os.path.abspath(sys.argv[1])
OLD = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else None
NEW = os.path.join(REPO, "dist", "flclash")
FL97 = os.environ["FLCLASH097_CORE_BIN"]
SCRIPTS = {"家宽版": "flclash-jiakuan.js", "简易版": "flclash-simple.js"}
WEB = 18080
# 地区、国旗、代码、主机场的普通和家宽、备用机场的普通和家宽
COUNTS = [("香港", "🇭🇰", "🇭🇰", "HK", 15, 0, 8, 0), ("台湾", "🇨🇳", "🇹🇼", "TW", 4, 7, 3, 4), ("日本", "🇯🇵", "🇯🇵", "JP", 7, 5, 4, 14),
          ("新加坡", "🇸🇬", "🇸🇬", "SG", 11, 1, 3, 2), ("韩国", "🇰🇷", "🇰🇷", "KR", 0, 4, 0, 5), ("美国", "🇺🇸", "🇺🇸", "US", 9, 6, 25, 7)]
OTHER = [("德国", "🇩🇪", "DE"), ("英国", "🇬🇧", "GB"), ("法国", "🇫🇷", "FR"), ("加拿大", "🇨🇦", "CA"), ("澳大利亚", "🇦🇺", "AU"), ("印度", "🇮🇳", "IN"),
         ("巴西", "🇧🇷", "BR")]
fails = []


def airports():
    """主机场家宽接着普通的往下编、第一个带倍率；备用机场家宽单独从 01 编、列在普通的前面，另有几个没有编号的。"""
    main, backup = [], []
    for r, f1, f2, code, a, ah, b, bh in COUNTS:
        main += [f"{f1} {r} {i:02d}" + (" [0.3X]" if i == 1 else "") for i in range(1, a + 1)] + [f"{f1} {r} {i:02d} 家宽" for i in range(a + 1, a + ah + 1)]
        backup += [f"{f2} {r}家宽 {i:02d}丨2x {code}" for i in range(1, bh + 1)] + [f"{f2} {r} {i:02d}丨1x {code}" for i in range(1, b + 1)]
    backup += ["🇺🇸 美国-费城", "🇯🇵 日本-大阪", "🇭🇰 香港 IEPL"]
    for names, total, shape in ((main, 174, "{f} {r} {i:02d}"), (backup, 230, "{f} {r} {i:02d}丨1x {c}")):
        i = 1
        while len(names) < total:
            names += [shape.format(f=f, r=r, i=i, c=c) for r, f, c in OTHER][:total - len(names)]
            i += 1
    return main, backup


def node(name):
    return {"name": name, "type": "socks5", "server": "127.0.0.1", "port": 9}


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def filled(folder, edition, link):
    text = read(os.path.join(folder, SCRIPTS[edition]))
    for what, value in (("备用机场链接", link), ("备用机场名字", "备"), ("主机场名字", "主")) if link else ():
        text, n = re.subn(rf'^const {what} = ".*?";', f'const {what} = "{value}";', text, flags=re.M)
        if n != 1:
            raise RuntimeError(f"脚本里没有 {what} 那一行")
    return text


def compose(home, folder, edition, link, api):
    """FlClash 0.9.7 的合成单；返回（它的路径, 内核按它合成出来的配置）。"""
    main, _ = airports()
    write(os.path.join(home, "sub.yaml"), json.dumps({"mixed-port": 7890, "mode": "rule", "proxies": [node(x) for x in main],
                                                      "proxy-groups": [{"name": "Proxy", "type": "select", "proxies": [main[0]]}], "rules": ["MATCH,Proxy"]}, ensure_ascii=False))
    write(os.path.join(home, "script.js"), filled(folder, edition, link))
    patch = {"log-level": "warning", "mixed-port": api + 1, "port": 0, "socks-port": 0, "allow-lan": False, "mode": "rule", "geo-auto-update": False,
             "external-controller": f"127.0.0.1:{api}", "profile/store-selected": False, "tun/enable": False}
    recipe = {"compose": {"source": {"path": "sub.yaml", "inbounds": False, "system": False}, "script": "script.js", "providers": "providers",
                          "patch": [{"op": "replace", "path": "/" + k, "value": v} for k, v in patch.items()]}}
    path = os.path.join(home, "recipe.yaml")
    write(path, json.dumps(recipe, ensure_ascii=False))
    r = subprocess.run([FL97, "-t", "-c", path, "--document"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, env=env(home))
    made = json.loads(r.stdout)
    if r.returncode or "error" in made:
        raise RuntimeError(f"合成失败：{str(made)[:500]}")
    return path, yaml.safe_load(made["document"])


def env(home):
    return {"HOME": home, "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "SKIP_SAFE_PATH_CHECK": "1"}


def get(api, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{api}{path}", timeout=20) as r:
        return json.loads(r.read())


def lists(name, core, folder, edition, link, api, backup):
    """起一个内核，返回（每个组的名单, 合成好的配置里的组, 内存和用时）。"""
    home = os.path.join(OUT, name)
    os.makedirs(home, exist_ok=True)
    mh.copy_geodata(home)
    path, doc = compose(home, folder, edition, link, api)
    if core == "官方":
        doc["external-controller"] = f"127.0.0.1:{api}"
        write(os.path.join(home, "config.yaml"), json.dumps(doc, ensure_ascii=False))
        cmd = [mh.MIHOMO, "-d", home, "-f", os.path.join(home, "config.yaml")]
    else:
        cmd = [FL97, "run", "-c", path, "-d", home]
    t0 = time.time()
    with open(os.path.join(home, "core.log"), "w", encoding="utf-8") as log:
        p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env(home), cwd=home)
        try:
            if not mh.wait_port(api, 60):
                raise RuntimeError(f"{name} 的内核没起来：" + read(os.path.join(home, "core.log"))[-800:])
            want = len(backup)
            for _ in range(100):
                groups = {k: v["all"] for k, v in get(api, "/proxies")["proxies"].items() if "all" in v}
                if sum(x.endswith("·备") for x in groups.get("国外默认", [])) >= want and "国外默认" in groups:      # 接口先开、分组后建：没建好就再等
                    break
                time.sleep(0.1)
            else:
                raise RuntimeError(f"{name}：等了 10 秒，名单还不齐")
            up = time.time() - t0
            time.sleep(3)
            groups = {k: v["all"] for k, v in get(api, "/proxies")["proxies"].items() if "all" in v}
            t = time.time()
            for _ in range(20):
                get(api, "/proxies")
            asked = (time.time() - t) / 20
            status = read(f"/proc/{p.pid}/status")
            cpu = sum(map(int, read(f"/proc/{p.pid}/stat").rsplit(")", 1)[1].split()[11:13])) / os.sysconf("SC_CLK_TCK")
            use = {"到名单齐": round(up, 2), "占处理器": round(cpu, 2), "问一次名单": round(asked, 4),
                   **{k: int(re.search(k + r":\s+(\d+) kB", status).group(1)) // 1024 for k in ("VmHWM", "VmRSS")}}
        finally:
            p.send_signal(signal.SIGTERM)
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
    return groups, {g["name"]: g for g in doc["proxy-groups"]}, use


def one(job):
    name, core, folder, edition, link, api, backup = job
    groups, conf, use = lists(name, core, folder, edition, link, api, backup)
    names = [x + "·备" for x in backup]
    bad = []
    for g, c in conf.items():
        want = _mihomo_members(c, names if "use" in c else []) or ["REJECT"]
        if groups.get(g) != want:
            k = next((i for i, (a, b) in enumerate(zip(groups.get(g) or [], want)) if a != b), min(len(want), len(groups.get(g) or [])))
            bad.append((g, k, (groups.get(g) or [])[k:k + 2], want[k:k + 2]))
    return name, groups, conf, use, bad


class Web(http.server.BaseHTTPRequestHandler):
    body = b""

    def do_GET(self):
        good = self.path == "/backup.yaml"
        self.send_response(200 if good else 403)
        self.send_header("Content-Length", str(len(self.body) if good else 0))
        self.end_headers()
        if good:
            self.wfile.write(self.body)

    def log_message(self, *a):
        pass


def ok(what, good, detail=""):
    print(("  PASS " if good else "  FAIL ") + what + (f" | {detail}" if detail else ""), flush=True)
    if not good:
        fails.append(what)


def main():
    main_names, backup = airports()
    assert (len(main_names), len(backup)) == (174, 230) and len(set(main_names + backup)) == 404
    Web.body = json.dumps({"proxies": [node(x) for x in backup]}, ensure_ascii=False).encode()
    server = http.server.ThreadingHTTPServer(("127.0.0.1", WEB), Web)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    link, closed = f"http://127.0.0.1:{WEB}/backup.yaml", f"http://127.0.0.1:{WEB}/closed"
    jobs, api = [], 19100
    for edition in SCRIPTS:
        for core in ("0.9.7自带", "官方"):
            for what, folder, url, b in [("新版", NEW, link, backup), ("新版-链接关着", NEW, closed, [])] + ([("旧版", OLD, link, backup)] if OLD else []):
                jobs.append((f"{edition}-{core}-{what}", core, folder, edition, url, api, b))
                api += 2
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        done = {r[0]: r for r in pool.map(one, jobs)}
    for name, (_, groups, conf, use, bad) in done.items():
        n = sum(len(v) for k, v in groups.items() if k in conf)
        ok(f"{name}：{len(conf)} 个组、共 {n} 项，名单和先后都对得上", not bad, str(bad[:2]) if bad else str(use))
    region = ["香港", "台湾", "日本", "新加坡", "韩国", "美国"]
    for edition in SCRIPTS:
        a, b = done[f"{edition}-0.9.7自带-新版"][1], done[f"{edition}-官方-新版"][1]
        manual = [r + ("·手动" if edition == "家宽版" else "") for r in region]
        ok(f"{edition}：两个内核的名单一字不差", {k: v for k, v in a.items() if k != "GLOBAL"} == {k: v for k, v in b.items() if k != "GLOBAL"})
        print(f"  {edition} {manual[1]}：" + "、".join(a[manual[1]]))
        if OLD:
            old = done[f"{edition}-0.9.7自带-旧版"][1]
            changed = [k for k in done[f"{edition}-0.9.7自带-新版"][2] if a[k] != old[k]]
            ok(f"{edition}：和旧版比，先后变了的只有自己点节点的地区组，里面的节点一个不多一个不少",
               set(changed) <= set(manual) and all(sorted(a[k]) == sorted(old[k]) for k in changed), "、".join(changed))
            ok(f"{edition}：没点过时用的（每个组排第一的）没有变", all(a[k][0] == old[k][0] for k in a if k != "GLOBAL"))
            home = os.path.join(OUT, f"{edition}-没填链接")
            docs = [compose(home, folder, edition, "", 19098)[1] for folder in (NEW, OLD)]
            ok(f"{edition}：没填链接时，合成出来的配置和旧版一字不差", docs[0] == docs[1])
    server.shutdown()
    print("全部通过" if not fails else f"{len(fails)} 项不过：{fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
