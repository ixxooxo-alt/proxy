#!/usr/bin/env python3
"""FlClash 0.9.6 自带内核（Concord）和官方 mihomo v1.19.31：订阅里的节点没写 udp 时算不算能转发 UDP，
订阅上的 override 三种写法（不写、公开稿的 override-expr、无条件 udp: true）各是什么结果（2026-12-16）。

为什么要看：0.9.6 不认 override-expr（整个订阅当成没有节点，见 probe.py），要换写法就得先知道
  - 0.9.6 上没写 udp 的 SS、VMess、VLESS、Trojan 默认能不能转发 UDP（mihomo 默认不能，所以 12-08 加了 override-expr）；
  - 无条件的 override.udp: true 在 0.9.6 上会不会像 mihomo 那样，碰到 Snell v1 / v2 节点就整份订阅读不进来。
节点都指向一个没人监听的本机端口，不发真实连接；只读控制口 /providers/proxies 里每个节点的 udp。
同 probe.py：在新的网络命名空间里跑（unshare -n），下载的程序和运行目录都在仓库以外。
用法（仓库根目录，source env.sh 以后）：FL096_CORE=<解出来的 FlClashCore> python3 -I handoff/notes/r23_design/review-6/fl096/udp_defaults.py <运行目录> <起始端口>"""
import fcntl
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE)))))
CORE = os.environ.get("FL096_CORE", "")
MIHOMO = os.environ.get("MIHOMO_BIN", "/root/proxy-vendor/bin/mihomo-linux-amd64-v1.19.31")

if os.environ.get("FL096_IN_NETNS") != "1":
    if not CORE or not os.path.isfile(CORE):
        sys.exit("请用 FL096_CORE 指向 0.9.6 安装包里的 FlClashCore")
    os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:],
               dict(os.environ, FL096_IN_NETNS="1"))

sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
import mh  # noqa: E402
import yaml  # noqa: E402


def lo_up():
    """新命名空间里的 lo 默认是关着的；用 ioctl 打开（同 probe.py）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ifr = struct.pack("16sH22x", b"lo", 0)
    flags = struct.unpack("16sH22x", fcntl.ioctl(s, 0x8913, ifr))[1]           # SIOCGIFFLAGS
    fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"lo", flags | 1))         # SIOCSIFFLAGS, IFF_UP
    s.close()


lo_up()
OUT, BASE = os.path.abspath(sys.argv[1]), int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
CLOSED = BASE + 99
UUID = "00000000-0000-4000-8000-000000000001"      # 固定的假 UUID，不连接
NODES = [
    {"name": "SS 没写 udp", "type": "ss", "server": "127.0.0.1", "port": CLOSED, "cipher": "aes-128-gcm", "password": "probe"},
    {"name": "SS 写了 udp false", "type": "ss", "server": "127.0.0.1", "port": CLOSED, "cipher": "aes-128-gcm", "password": "probe", "udp": False},
    {"name": "VMess 没写 udp", "type": "vmess", "server": "127.0.0.1", "port": CLOSED, "uuid": UUID, "alterId": 0, "cipher": "auto"},
    {"name": "VLESS 没写 udp", "type": "vless", "server": "127.0.0.1", "port": CLOSED, "uuid": UUID},
    {"name": "Trojan 没写 udp", "type": "trojan", "server": "127.0.0.1", "port": CLOSED, "password": "probe", "sni": "probe.invalid"},
    {"name": "SOCKS5 写了 udp true", "type": "socks5", "server": "127.0.0.1", "port": CLOSED, "udp": True},
    {"name": "HTTP", "type": "http", "server": "127.0.0.1", "port": CLOSED},
]
SNELL = [{"name": "Snell 没写版本", "type": "snell", "server": "127.0.0.1", "port": CLOSED, "psk": "probe"},
         {"name": "Snell v2", "type": "snell", "server": "127.0.0.1", "port": CLOSED, "psk": "probe", "version": 2}]


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def public_override():
    with open(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"), encoding="utf-8") as f:
        ov = yaml.safe_load(f)["proxy-providers"]["订阅1"]["override"]
    assert list(ov) == ["override-expr"], ov
    return ov


def one(core, override, with_snell, base):
    home = os.path.join(OUT, f"{core}-{json.dumps(override, sort_keys=True)[:20].strip('{}').replace(' ', '')}-snell{int(with_snell)}"
                        .replace('"', "").replace(":", "=").replace("/", "_"))
    os.makedirs(home, exist_ok=True)
    mh.write_yaml(os.path.join(home, "sub1.yaml"), {"proxies": NODES + (SNELL if with_snell else [])})
    pv = {"type": "file", "path": "./sub1.yaml"}
    if override is not None:
        pv["override"] = override
    conf = {"mixed-port": base + 7, "external-controller": f"127.0.0.1:{base + 8}", "allow-lan": False,
            "bind-address": "127.0.0.1", "mode": "rule", "log-level": "debug", "geo-auto-update": False,
            "find-process-mode": "off", "profile": {"store-selected": False, "store-fake-ip": False},
            "proxy-providers": {"订阅1": pv},
            "proxy-groups": [{"name": "全部", "type": "select", "use": ["订阅1"]}],
            "rules": ["MATCH,全部"]}
    cfg = os.path.join(home, "exp.yaml")
    mh.write_yaml(cfg, conf)
    cmd = [CORE, "run", "-c", cfg, "-d", home] if core == "concord" else [MIHOMO, "-d", home, "-f", cfg]
    logf = open(os.path.join(home, "core.log"), "w")
    p = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env={"HOME": home, "PATH": "/usr/bin:/bin"})
    res = {"内核": core, "订阅上的 override": override, "带 Snell v1/v2": with_snell, "实验配置 sha256": sha(cfg)}
    try:
        if not mh.wait_port(base + 8, 40):
            res["结果"] = "控制口没起来"
        else:
            time.sleep(1.5)
            import urllib.request
            with urllib.request.urlopen(f"http://127.0.0.1:{base + 8}/providers/proxies", timeout=10) as r:
                provs = json.loads(r.read().decode()).get("providers", {})
            nodes = provs.get("订阅1", {}).get("proxies", [])
            res["节点（名字: udp）"] = {x.get("name"): x.get("udp") for x in nodes}
            res["节点个数"] = len(nodes)
    finally:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        logf.close()
    with open(os.path.join(home, "core.log"), encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    res["日志里的警告和错误（去重，最多 8 条）"] = list(dict.fromkeys(
        ln[-260:] for ln in lines if "[WARN" in ln or "[ERROR" in ln or "level=warning" in ln or "level=error" in ln))[:8]
    return res


report = {"内核": {"0.9.6": sha(CORE), "mihomo v1.19.31": sha(MIHOMO)}, "结果": []}
b = BASE
for core in ("concord", "mihomo"):
    for override in (None, public_override(), {"udp": True}):
        for with_snell in (False, True):
            report["结果"].append(one(core, override, with_snell, b))
            b += 20
with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
print("写好了", os.path.join(OUT, "report.json"))
