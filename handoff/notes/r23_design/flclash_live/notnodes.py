#!/usr/bin/env python3
"""机场的节点表里混进了不是节点的条目（direct、dns、reject、rematch），名字又像“新加坡 91 家宽”：会不会进我们的组。进了、点到 direct 那种就是直连。
docs/02“组上也写一层”从 2026-12-13 起记着“官方内核实测没做，放到最后跑测试时一起做”；2026-12-28 跑全量时补上，照现在的做法试（扩展脚本、覆写）。

主机场、备用机场各有 7 个普通节点和 4 个这种条目。每份配置起一次内核，从控制口把每个组的名单取出来看：
  FlClash 的扩展脚本（家宽版、简易版，两个机场）：四种都不能进任何一个组。FlClash 0.9.7 自己的内核、官方 mihomo 各一遍；
  Stash 的覆写（四份）：只看 direct（另外三种 Stash 的文档里没有）。借官方 mihomo，它按同一个字段名、同样不分大小写去筛；Stash 自己没有试过；
  mihomo 简易版（.yaml）：去掉订阅上那一层，只留组上的（FlClash 的“自定义配置”入口会丢掉订阅上那一层）。
每一种都另跑一遍把那一层拿掉的，要看得到它们进组：不然“没进组”说明不了什么。
没有测：App；机场真的这样发的有没有（没见过）。Loon、圈叉不读这种格式，由我们的小脚本换写法，认得的七种节点以外的都不写出去（tests/test_backup.py）。
用法（先 source env.sh）：python3 -I notnodes.py <结果目录>；有一项不过就以非零退出。"""
import concurrent.futures
import http.server
import json
import os
import re
import sys
import threading

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mixorder as mx  # noqa: E402  起内核、取名单、照 FlClash 合成，都用它的
sys.path.insert(0, os.path.join(mx.REPO, "tests"))
from test_stash import marks, merge  # noqa: E402

FAKE = {"direct": {}, "dns": {}, "reject": {}, "rematch": {"target-rematch-name": "x"}}
fails = []


def airport(first):
    """7 个地区各一个普通节点（香港、德国以外是家宽），加 4 个不是节点的条目。"""
    rows = [{"name": f"{r} {first + i:02d}" + ("" if r in ("香港", "德国") else " 家宽"), "type": "socks5", "server": "127.0.0.1", "port": 9}
            for i, r in enumerate(["香港", "台湾", "日本", "新加坡", "韩国", "美国", "德国"])]
    return rows + [{"name": f"新加坡 {90 + first // 10 * 4 + i} 家宽", "type": t, **more} for i, (t, more) in enumerate(FAKE.items())]


def ok(what, good, detail=""):
    print(("  PASS " if good else "  FAIL ") + what + (f" | {detail}" if detail else ""), flush=True)
    if not good:
        fails.append(what)


def groups_of(name, conf, good, api, core):
    """用这份配置起一个内核，等 good 里的节点都进了组，返回每个组的名单。"""
    home = os.path.join(mx.OUT, name)
    os.makedirs(home, exist_ok=True)
    mx.mh.copy_geodata(home)
    conf = {**conf, "external-controller": f"127.0.0.1:{api}", "mixed-port": api + 1, "allow-lan": False, "log-level": "warning", "tun": {"enable": False},
            "profile": {"store-selected": False}, "dns": {**(conf.get("dns") or {}), "listen": ""}}
    for k in ("port", "socks-port", "secret", "external-ui"):
        conf.pop(k, None)
    path = os.path.join(home, "config.yaml")
    mx.write(path, json.dumps(conf, ensure_ascii=False))
    if core == "官方":
        cmd = [mx.mh.MIHOMO, "-d", home, "-f", path]
    else:
        mx.write(os.path.join(home, "recipe.yaml"), json.dumps({"compose": {"source": {"path": "config.yaml", "inbounds": True, "system": True}, "providers": "providers", "patch": []}}))
        cmd = [mx.FL97, "run", "-c", os.path.join(home, "recipe.yaml"), "-d", home]
    with open(os.path.join(home, "core.log"), "w", encoding="utf-8") as log:
        p = mx.subprocess.Popen(cmd, stdin=mx.subprocess.DEVNULL, stdout=log, stderr=mx.subprocess.STDOUT, env=mx.env(home), cwd=home)
        try:
            if not mx.mh.wait_port(api, 30):
                raise RuntimeError(f"{name} 的内核没起来：" + mx.read(os.path.join(home, "core.log"))[-600:])
            wanted = {g["name"] for g in conf["proxy-groups"]}
            for _ in range(80):
                seen = mx.get(api, "/proxies")["proxies"]
                if wanted <= set(seen) and all(any(x in seen[g]["all"] for g in wanted) for x in good):
                    break
                mx.time.sleep(0.1)
            else:
                raise RuntimeError(f"{name}：等了 8 秒，好节点还没有都进组")
        finally:
            p.terminate()
            p.wait(10)
    return {g: seen[g]["all"] for g in wanted}


MAIN, BACKUP = airport(1), airport(11)


def one(job):
    what, conf, good, bad, want_in, api, core = job
    groups = groups_of(re.sub(r"[^\w.-]+", "-", what), conf, good, api, core)
    got = {g: sorted(set(v) & bad) for g, v in groups.items() if set(v) & bad}
    return what, len(groups), got, want_in


def main():
    files = {"/sub2.yaml": json.dumps({"proxies": BACKUP}, ensure_ascii=False), "/renamed.yaml": json.dumps({"proxies": [{**p, "name": p["name"] + "·备"} for p in BACKUP]}, ensure_ascii=False),
             "/domains.txt": "+.second-airport.example\n"}

    class Web(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = files.get(self.path, "").encode()
            self.send_response(200 if body else 404)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    web = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Web)
    threading.Thread(target=web.serve_forever, daemon=True).start()
    here = f"http://127.0.0.1:{web.server_port}"
    names = {t: [p["name"] for p in MAIN + BACKUP if p["type"] == t] for t in (*FAKE, "socks5")}
    jobs, api = [], 19300

    def add(what, conf, good, bad, want_in=None, core="官方"):
        nonlocal api
        jobs.append((what, json.loads(json.dumps(conf, ensure_ascii=False)), good, bad, want_in, api, core))
        api += 2

    # FlClash 的扩展脚本：先用 App 的内核合成出配置，再各起一遍
    for edition, script in mx.SCRIPTS.items():
        home = os.path.join(mx.OUT, f"合成-{edition}")
        mx.write(os.path.join(home, "sub.yaml"), json.dumps({"mode": "rule", "proxies": MAIN, "proxy-groups": [{"name": "Proxy", "type": "select", "proxies": [MAIN[0]["name"]]}],
                                                             "rules": ["MATCH,Proxy"]}, ensure_ascii=False))
        mx.write(os.path.join(home, "script.js"), mx.filled(mx.NEW, edition, here + "/sub2.yaml"))
        mx.write(os.path.join(home, "recipe.yaml"), json.dumps({"compose": {"source": {"path": "sub.yaml", "inbounds": False, "system": False}, "script": "script.js",
                                                                            "providers": "providers", "patch": []}}))
        r = mx.subprocess.run([mx.FL97, "-t", "-c", os.path.join(home, "recipe.yaml"), "--document"], stdin=mx.subprocess.DEVNULL, capture_output=True, text=True, timeout=60,
                              env=mx.env(home))
        conf = yaml.safe_load(json.loads(r.stdout)["document"])
        bad = {n + s for t in FAKE for n in names[t] for s in ("", "·主", "·备")}
        good = [p["name"] + s for ps, s in ((MAIN, "·主"), (BACKUP, "·备")) for p in ps if p["type"] == "socks5"]
        add(f"FlClash {edition}，0.9.7 自带的内核", conf, good, bad, core="0.9.7自带")
        add(f"FlClash {edition}，官方 mihomo", conf, good, bad)
        for p in conf["proxy-providers"].values():
            p.pop("exclude-type")
        add(f"对照：FlClash {edition}，拿掉备用机场那一层", conf, good, bad, "新加坡" + ("家宽·手动" if edition == "家宽版" else ""))
    # Stash 的覆写
    for name in ("stash-jiakuan", "stash-jiakuan-2", "stash-simple", "stash-simple-2"):
        text = mx.read(os.path.join(mx.REPO, "dist", "stash", name + ".stoverride")).replace("${args.backup_dns}", "223.5.5.5")
        conf = merge({"mode": "rule", "dns": {"enable": True, "nameserver": ["223.5.5.5"]}, "proxies": [p for p in MAIN if p["type"] in ("socks5", "direct")],
                      "proxy-groups": [], "rules": ["MATCH,DIRECT"]}, yaml.safe_load(text), marks(text))
        conf = {k: v for k, v in conf.items() if k not in ("name", "desc", "arguments", "arguments-version", "http", "script-providers")}
        conf["dns"]["default-nameserver"] = ["223.5.5.5"]
        for g in conf["proxy-groups"]:
            if g["type"] != "select":
                g["url"] = "http://www.gstatic.com/generate_204"
        for p in (conf.get("proxy-providers") or {}).values():
            p.update({"type": "http", "proxy": "DIRECT", "url": here + "/renamed.yaml"})
        for p in (conf.get("rule-providers") or {}).values():
            p.update({"type": "http", "proxy": "DIRECT", "url": here + "/domains.txt"})
        good = [p["name"] for p in MAIN if p["type"] == "socks5"] + ([p["name"] + "·备" for p in BACKUP if p["type"] == "socks5"] if name.endswith("-2") else [])
        bad = {n + s for n in names["direct"] for s in ("", "·备")}
        add(name, conf, good, bad)
        for g in conf["proxy-groups"]:
            g.pop("exclude-type", None)
        add(f"对照：{name}，拿掉组上那一层", conf, good, bad, "新加坡" + ("家宽·手动" if "jiakuan" in name else ""))
    # mihomo 简易版，只留组上那一层
    conf = yaml.safe_load(mx.read(os.path.join(mx.REPO, "dist", "mihomo", "mihomo-simple-profile.yaml")))
    for p in conf["proxy-providers"].values():
        p.pop("exclude-type")
        p.update({"type": "http", "proxy": "DIRECT", "url": here + "/sub2.yaml"})
    good, bad = [p["name"] for p in BACKUP if p["type"] == "socks5"], {n for t in FAKE for n in names[t]}
    add("mihomo 简易版，去掉订阅上那一层、只留组上的", conf, good, bad)
    for g in conf["proxy-groups"]:
        g.pop("exclude-type", None)
    add("对照：mihomo 简易版，两层都拿掉", conf, good, bad, "新加坡")
    with concurrent.futures.ThreadPoolExecutor(3) as pool:
        for (what, n, got, want_in), job in zip(pool.map(one, jobs), jobs):
            if want_in:
                ok(f"{what}：看得到它们进组（所以别处的“没有”是真的没有）", want_in in got, "、".join(sorted(got)))
            else:
                ok(f"{what}：{n} 个组里都没有这种条目，{len(job[2])} 个普通节点都在", not got, str(got)[:200] if got else "")
    web.shutdown()
    print("全部通过" if not fails else f"{len(fails)} 项不过：{fails}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
