#!/usr/bin/env python3
"""家宽版 FlClash：如果“不定时测速”会怎样（2026-12-13，官方内核 v1.19.31，只在 127.0.0.1）。
实验台、节点、DNS 替身同 live.py。和 live.py 的区别只有测速：订阅上的健康检查关掉（enable: false），
组上的间隔写成一天（写 0 会被内核当成 300 秒，见 adapter/outboundgroup/parser.go），等于不定时测。
看：手选的节点挂了换不换、多久换、换走前失败几次；它恢复了换不换回来；节点“不回话”（像断网）时怎样；中途有没有跑到台湾。
用法：python3 -I handoff/notes/r23_design/flclash_live/notest.py <运行目录> <base_port>"""
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
import mh  # noqa: E402
import yaml  # noqa: E402

OUT, BASE = sys.argv[1], int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
DDNS, SDNS = BASE + 3, BASE + 4
INTERVAL = 5
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
# (名字, 编号, 延迟 ms)。订阅里的先后故意打乱：香港先列蜂窝、家宽，再列普通
NODES = [("香港 蜂窝 01", 1, 10), ("香港 家宽 01", 2, 10), ("香港 01", 3, 10), ("香港 02", 4, 10),
         ("新加坡 星链 01", 5, 10), ("新加坡 家宽 01", 6, 10),
         ("台湾 家宽 01", 7, 10), ("台湾 01", 8, 10),
         ("日本 01", 9, 10), ("美国 家宽 01", 10, 10), ("英国 01", 11, 10)]
NID = {n: f"n{i}" for n, i, _ in NODES}
HOSTS = {"国外默认": "en.wikipedia.org", "Claude": "claude.ai", "OpenAI": "chatgpt.com", "PayPal": "www.paypal.com"}

with open(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"), encoding="utf-8") as f:
    conf = yaml.safe_load(f)
dns = conf["dns"]
FOREIGN = list(dns["nameserver"])
assert all(u.endswith("#" + DNS_GROUP) for u in FOREIGN), FOREIGN
F_STAND = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]
D_STAND = [f"tcp://127.0.0.1:{DDNS}"]
S_STAND = [f"tcp://127.0.0.1:{SDNS}"]
DOMESTIC = list(dns["direct-nameserver"])


def stand(v):
    if v == FOREIGN:
        return F_STAND
    if v == DOMESTIC:
        return D_STAND
    if v == ["system"]:
        return S_STAND
    raise RuntimeError(f"没见过的服务器列表 {v}")


dns["nameserver"] = F_STAND
dns["direct-nameserver"] = D_STAND
dns["proxy-server-nameserver"] = D_STAND
dns["default-nameserver"] = [f"127.0.0.1:{DDNS}"]
for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
    dns[key] = {k: stand(v) for k, v in dns[key].items()}
dns["listen"] = f"127.0.0.1:{DNSL}"
conf.pop("tun", None)
conf.update({"mixed-port": MIX, "allow-lan": False, "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{API}",
             "log-level": "debug", "find-process-mode": "off", "geo-auto-update": False,
             "profile": {"store-selected": False, "store-fake-ip": False}})
pv = conf["proxy-providers"]["订阅1"]
hc = dict(pv["health-check"])
assert hc["interval"] == 300 and hc["lazy"] is True, hc   # 2026-12-14 前是 480
hc.update({"url": HURL, "interval": INTERVAL, "enable": False})  # 订阅上不定时测
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                    "exclude-type": pv["exclude-type"], "override": pv["override"]}}
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g["url"] = HURL
        g["interval"] = 86400   # 组上写 0 会被当成 300（parser.go），写一天等于不定时测
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
mh.write_yaml(os.path.join(OUT, "sub1.yaml"), {"proxies": [mh.socks_node(n, BASE, i, udp=True) for n, i, _ in NODES]})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
print("mihomo -t：", rc, out.splitlines()[-1][:200])
if rc != 0:
    print(out[-3000:])
    sys.exit(1)

report = {"mihomo_t": [rc, out.splitlines()[-1][:200]], "steps": []}
fails = []


def ok(name, cond, detail):
    report["steps"].append({"step": name, "ok": bool(cond), "detail": detail})
    print(("PASS" if cond else "FAIL"), name, "|", json.dumps(detail, ensure_ascii=False)[:400], flush=True)
    if not cond:
        fails.append(name)


lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], OUT)
mi = mh.Mihomo(OUT, cfg, API)


def run(seconds, timeout=5.0):
    seq, t0 = [], time.time()
    while time.time() - t0 < seconds:
        t = time.time()
        r = mh.http_via_proxy(MIX, "en.wikipedia.org", BASE, timeout=timeout)[0]
        seq.append([round(t - t0, 1), r if r.startswith("node=") else "失败:" + r[:30], round(time.time() - t, 1)])
        time.sleep(0.5)
    return seq


def summary(seq):
    out, last = [], None
    for t, r, dur in seq:
        if r != last:
            out.append([t, r])
            last = r
    return {"请求数": len(seq), "失败数": sum(1 for x in seq if not x[1].startswith("node=")),
            "最长一次秒": max(x[2] for x in seq), "变化": out}


try:
    time.sleep(4)
    mi.select("香港·手动", "香港 02")
    r = {}
    r["0 手选 香港 02"] = summary(run(3))
    lab.mode("n4", "refuse")
    r["1 香港 02 连接被拒（像节点下线）"] = summary(run(15))
    lab.mode("n4", "up")
    r["2 香港 02 恢复以后 30 秒"] = summary(run(30))
    cur = r["2 香港 02 恢复以后 30 秒"]["变化"][-1][1].split("=")[-1]       # 这时正在用的节点
    lab.mode(cur, "blackhole")
    r[f"3 正在用的 {cur} 不回话（像断网），客户端每个请求最多等 8 秒"] = summary(run(60, timeout=8.0))
    lab.mode(cur, "up")
    r[f"4 {cur} 恢复以后 20 秒"] = summary(run(20))
    # 浏览器、App 一般同时开好几个连接：每轮同时发 4 个请求，再看“不回话”时换不换
    from concurrent.futures import ThreadPoolExecutor
    cur = r[f"4 {cur} 恢复以后 20 秒"]["变化"][-1][1].split("=")[-1]
    lab.mode(cur, "blackhole")
    seq, t0 = [], time.time()
    with ThreadPoolExecutor(4) as ex:
        while time.time() - t0 < 40:
            t = time.time()
            res = list(ex.map(lambda _: mh.http_via_proxy(MIX, "en.wikipedia.org", BASE, timeout=8.0)[0], range(4)))
            for x in res:
                seq.append([round(t - t0, 1), x if x.startswith("node=") else "失败:" + x[:30], round(time.time() - t, 1)])
            time.sleep(0.5)
    lab.mode(cur, "up")
    r[f"5 正在用的 {cur} 不回话，每轮同时发 4 个请求"] = summary(seq)
    for k, v in r.items():
        print(k, json.dumps(v, ensure_ascii=False), flush=True)
    report["notest"] = r
finally:
    mi.stop()
    lab.stop()
    with open(os.path.join(OUT, "notest.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
