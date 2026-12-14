#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）用官方内核 v1.19.31 实跑（2026-12-13）。只监听 127.0.0.1，不碰真实网络和节点。
用生成器写出的 dist/mihomo/mihomo-jiakuan-profile.yaml，策略组和规则原样不动，只换掉跑实验必须换的
（做法同 handoff/notes/simple_mihomo/scripts/e6_simple_dist.py，实验台也用那里的 lab.py、mh.py）：
  - 订阅换成本机文件，节点是实验台的 SOCKS5（名字见 NODES；订阅里故意不按档排；没有韩国节点，看空地区）；
  - 健康检查地址改成 http（实验台没有 TLS）；
  - 检查间隔：订阅上和组上都从 300 秒（2026-12-14 前是 480 秒）缩成 INTERVAL 秒。只为了实验快，切换的先后不变，切换要多久要按实际间隔算；
  - DNS 服务器换成本机替身，端口、控制口只开在 127.0.0.1；不记住选择（store-selected 关）；GEO 数据不自动更新。
看的东西：各组的成员和先后；默认走哪个节点；手选的节点挂了按 普通 → 家宽 → 蜂窝 → 星链 换、恢复后换回；
整个地区挂了轮到下一个地区；Claude 的家宽组全挂了连不上、不直连；没有节点的地区是“拒绝”。
用法：python3 -I handoff/notes/r23_design/flclash_live/race.py <运行目录> <base_port> [次数]
race.py：只看一件事——手选的节点（香港·手动 选 香港 02）挂了以后，“国外默认”的请求是在香港本地换，还是先跳到下一个地区（台湾），
跳过去多久回来。重复 TRIALS 次，每次挂的时刻和检查的时刻相对位置不同。"""
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
import mh  # noqa: E402
import yaml  # noqa: E402

OUT, BASE = sys.argv[1], int(sys.argv[2])
TRIALS = int(sys.argv[3]) if len(sys.argv) > 3 else 8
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
hc.update({"url": HURL, "interval": INTERVAL})
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                    "exclude-type": pv["exclude-type"], "override": pv["override"]}}
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g["url"] = HURL
        g["interval"] = INTERVAL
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
trials = []
try:
    time.sleep(4)
    mi.select("香港·手动", "香港 02")
    for k in range(TRIALS):
        # 先确认在用 香港 02（n4），持续发请求让组算“在用”（lazy）
        t = time.time()
        while time.time() - t < 30 and mh.http_via_proxy(MIX, "en.wikipedia.org", BASE, timeout=5)[0] != "node=n4":
            time.sleep(0.5)
        time.sleep(1 + (k * 0.7) % INTERVAL)        # 挂的时刻相对检查的时刻错开
        lab.mode("n4", "refuse")
        seq, t0 = [], time.time()
        while time.time() - t0 < INTERVAL * 4:
            r = mh.http_via_proxy(MIX, "en.wikipedia.org", BASE, timeout=5)[0]
            seq.append([round(time.time() - t0, 1), r])
            time.sleep(0.3)
        lab.mode("n4", "up")
        tw = [x for x in seq if x[1] == "node=n8"]
        fails = [x for x in seq if not x[1].startswith("node=")]
        direct = [x for x in seq if x[1] == "node=direct"]
        res = {"trial": k, "台湾次数": len(tw), "台湾从": tw[0][0] if tw else None, "台湾到": tw[-1][0] if tw else None,
               "失败次数": len(fails), "直连次数": len(direct), "最后": seq[-1][1], "请求数": len(seq)}
        trials.append(res)
        print(json.dumps(res, ensure_ascii=False), flush=True)
        time.sleep(INTERVAL * 2)
finally:
    mi.stop()
    lab.stop()
    with open(os.path.join(OUT, "race.json"), "w", encoding="utf-8") as f:
        json.dump(trials, f, ensure_ascii=False, indent=1)
print("跳到台湾的次数：", sum(1 for x in trials if x["台湾次数"]), "/", len(trials))
