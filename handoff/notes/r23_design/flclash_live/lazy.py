#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）：lazy 开 / 关的比较（2026-12-14）。
起因：GPT 独立写的家宽版（2026-12-14 使用者转来）所有自动组写 lazy: false；我们照完整版写 lazy: true。
进度.md“发现的事”第 2 条量过：Claude 闲着时节点挂了组不换（J1）；“不回话”的情形没验证。这里补上，并量两种写法闲着时测多少次。
实验台和改动同 race.py（本机 SOCKS5 假节点、健康检查改 http、间隔缩成 5 秒、DNS 换本机替身）。另外：
  LAZY=true ：dist 原样；LAZY=false：订阅和所有组的 lazy 改成 false；
  LAZY=claude：只有 Claude 用的“X家宽”五个故障转移组改成 false，订阅和别的组照旧（折中的写法）。
  MFT：组上的 max-failed-times（dist 是 3；GPT 写 1）。
  INTERVAL：检查间隔（秒）。要比“闲着的时间”和“发请求的时间”短得多才看得出 lazy 的差别，这里用 30 秒，
            闲 40 秒、发 45 秒；实际是 300 秒，等的时间按比例放大。
步骤：启动后什么都不用，量 2 轮闲着时的测速次数；
      Claude 闲着时把 新加坡 家宽 01 改成“不回话”（接了连接不回，像断网）或“拒绝连接”，再闲 40 秒；
      然后一个接一个发 Claude 请求（每个最多等 5 秒）45 秒，看第一个请求到哪、失败几个、多久到 新加坡 星链 01。
用法：python3 -I lazy.py <运行目录> <base_port> <true|false> <blackhole|refuse> <max-failed-times> <间隔秒>"""
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
import mh  # noqa: E402
import yaml  # noqa: E402

OUT, BASE, LAZY_ARG, MODE = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
LAZY = LAZY_ARG == "true"
MFT, INTERVAL = int(sys.argv[5]), int(sys.argv[6])
assert LAZY_ARG in ("true", "false", "claude") and MODE in ("blackhole", "refuse")
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
DDNS, SDNS = BASE + 3, BASE + 4
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
NODES = [("香港 蜂窝 01", 1, 10), ("香港 家宽 01", 2, 10), ("香港 01", 3, 10), ("香港 02", 4, 10),
         ("新加坡 星链 01", 5, 10), ("新加坡 家宽 01", 6, 10),
         ("台湾 家宽 01", 7, 10), ("台湾 01", 8, 10),
         ("日本 01", 9, 10), ("美国 家宽 01", 10, 10), ("英国 01", 11, 10)]
NAME = {f"n{i}": n for n, i, _ in NODES}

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
assert hc["interval"] == 300 and hc["lazy"] is True, hc
hc.update({"url": HURL, "interval": INTERVAL, "lazy": LAZY_ARG != "false"})
HOME_GROUPS = {"新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"}
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                    "exclude-type": pv["exclude-type"], "override": pv["override"]}}
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300 and g["lazy"] is True and g["max-failed-times"] == 3, g["name"]
        g["url"] = HURL
        g["interval"] = INTERVAL
        g["lazy"] = (g["name"] not in HOME_GROUPS) if LAZY_ARG == "claude" else LAZY
        g["max-failed-times"] = MFT
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
mh.write_yaml(os.path.join(OUT, "sub1.yaml"), {"proxies": [mh.socks_node(n, BASE, i, udp=True) for n, i, _ in NODES]})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
print("mihomo -t：", rc, out.splitlines()[-1][:120], flush=True)
if rc != 0:
    print(out[-3000:])
    sys.exit(1)

lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], OUT)
mi = mh.Mihomo(OUT, cfg, API)
report = {"lazy": LAZY_ARG, "mode": MODE, "max_failed_times": MFT, "interval_s": INTERVAL}


def probes_between(t0, t1):
    c = {}
    for e in lab.events():
        if e.get("kind") == "probe" and t0 <= e["t"] < t1:
            n = NAME.get(e["node"], e["node"])
            c[n] = c.get(n, 0) + 1
    return c


try:
    time.sleep(INTERVAL + 2)                      # 跳过启动时那一次全测
    t0 = time.time()
    time.sleep(INTERVAL * 2)
    p = probes_between(t0, time.time())
    report["闲着时每轮测速次数"] = {k: round(v / 2, 2) for k, v in sorted(p.items())}
    report["闲着时每轮合计"] = round(sum(p.values()) / 2, 1)
    print("闲着时每轮：", report["闲着时每轮合计"], json.dumps(report["闲着时每轮测速次数"], ensure_ascii=False), flush=True)
    lab.mode("n6", MODE)
    time.sleep(40)
    report["闲 40 秒后 新加坡家宽 指向"] = mi.group("新加坡家宽").get("now")
    seq, t0 = [], time.time()
    while time.time() - t0 < 45:
        s = time.time()
        r = mh.http_via_proxy(MIX, "claude.ai", BASE, timeout=5)[0]
        seq.append([round(s - t0, 1), round(time.time() - s, 1), r])
    report["请求（开始秒, 用时, 结果）"] = seq
    ok_at = next((x[0] for x in seq if x[2] == "node=n5"), None)
    report["第一个请求"] = seq[0][2]
    report["失败个数"] = sum(1 for x in seq if not x[2].startswith("node="))
    report["第一次到星链的秒数"] = ok_at
    report["直连个数"] = sum(1 for x in seq if x[2] == "node=direct")
    report["到过别的节点"] = sorted({x[2] for x in seq if x[2].startswith("node=") and x[2] not in ("node=n5", "node=n6")})
    print(json.dumps({k: v for k, v in report.items() if k != "请求（开始秒, 用时, 结果）"}, ensure_ascii=False), flush=True)
    print("前 8 个请求：", json.dumps(seq[:8], ensure_ascii=False), flush=True)
finally:
    mi.stop()
    lab.stop()
    with open(os.path.join(OUT, "lazy.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
