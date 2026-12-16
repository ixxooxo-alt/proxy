#!/usr/bin/env python3
"""使用者 2026-12-16 选“乙”（mihomo 订阅上不写 override）以后，用 FlClash 0.9.6 自带内核（Concord）和官方 mihomo v1.19.31
复验新生成的公开稿。照 handoff/notes/r23_design/review-6/fl096/probe.py 改（函数原样搬过来；那个脚本是改之前的记录，不动它）。

只在一个新的网络命名空间里跑（unshare -n，里面只有 127.0.0.1），连不到外网，也碰不到这台机器原来的网络。
下载的安装包、解出来的程序、运行目录都在仓库以外；这个脚本只读仓库里的 dist/ 和实验台（simple_mihomo/scripts 的 lab.py、mh.py）。

做三件事：
  1. 先核对五份公开的 mihomo 配置的订阅上都没有 override；
  2. 检查模式（FlClashCore -t -c <文件>，桌面和 --android 各一遍）读五份原样；
  3. 运行模式，家宽版、简易版两份 profile 各跑：0.9.6、官方 mihomo × 节点能 / 不能转发 UDP（完整版的 DNS 不走“境外DNS”组，
     实验台的替换套不上，只做 1、2），
     实验配置的做法同 probe.py（订阅换成实验台的本机 SOCKS5 节点、DNS 换本机替身、健康检查换 http 并缩成 5 秒），
     订阅上照公开稿原样（不写 override）；看订阅里的节点、各组成员和先后、几类请求到了哪里、UDP 到了哪里，
     再对照两个内核的组（节点能转发 UDP 那一次）。
用法（仓库根目录，source env.sh 以后）：FL096_CORE=<解出来的 FlClashCore> python3 -I handoff/notes/r23_design/yi/recheck.py <运行目录> <起始端口>
起始端口请选 32768 以下（同 live.py 的说明）。结果写在 <运行目录>/report.json。"""
import fcntl
import hashlib
import json
import os
import socket
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
CORE = os.environ.get("FL096_CORE", "")

if os.environ.get("FL096_IN_NETNS") != "1":
    if not CORE or not os.path.isfile(CORE):
        sys.exit("请用 FL096_CORE 指向 0.9.6 安装包里的 FlClashCore")
    env = dict(os.environ, FL096_IN_NETNS="1")
    os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:], env)

sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
import mh  # noqa: E402
import yaml  # noqa: E402


def lo_up():
    """新命名空间里的 lo 默认是关着的；用 ioctl 打开（这台机器上没有 ip 命令）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    ifr = struct.pack("16sH22x", b"lo", 0)
    flags = struct.unpack("16sH22x", fcntl.ioctl(s, 0x8913, ifr))[1]           # SIOCGIFFLAGS
    fcntl.ioctl(s, 0x8914, struct.pack("16sH22x", b"lo", flags | 1))         # SIOCSIFFLAGS, IFF_UP
    s.close()


def netns_facts():
    with open("/proc/net/dev") as f:
        ifs = [ln.split(":")[0].strip() for ln in f.readlines()[2:]]
    return {"网卡": ifs}


lo_up()
OUT, BASE = os.path.abspath(sys.argv[1]), int(sys.argv[2])
os.makedirs(os.path.join(OUT, "home-check"), exist_ok=True)
INTERVAL = 5
HURL = "http://www.gstatic.com/generate_204"
DNS_GROUP = "境外DNS"
NODES = [("香港 01", 1, 10), ("香港 家宽 01", 2, 10), ("新加坡 家宽 01", 3, 10), ("台湾 01", 4, 10),
         ("日本 01", 5, 10), ("美国 家宽 01", 6, 10), ("美国 01", 7, 10)]
REQS = [("国外默认（维基）", "en.wikipedia.org"), ("Claude", "claude.ai"), ("OpenAI", "chatgpt.com"),
        ("PayPal", "www.paypal.com"), ("没有规则命中（走到 MATCH）", "zz-unmatched.example"),
        ("对照：规则直接给 DIRECT", "captive.apple.com"), ("对照：国内直连组", "www.baidu.com")]
UDP_TARGETS = [("Claude（有逐条守卫）", "claude.ai"), ("国外默认（维基）", "en.wikipedia.org"),
               ("没有规则命中（走到 MATCH）", "zz-unmatched.example"), ("对照：国内直连组", "www.baidu.com")]
MIHOMO = os.environ.get("MIHOMO_BIN", "/root/proxy-vendor/bin/mihomo-linux-amd64-v1.19.31")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return r.returncode, r.stdout, r.stderr


def check(path, android=False):
    t = time.time()
    rc, out, err = run([CORE, "-t", "-c", path] + (["--android"] if android else []), timeout=300,
                       env={"HOME": os.path.join(OUT, "home-check"), "PATH": "/usr/bin:/bin"})
    try:
        parsed = json.loads(out)
    except ValueError:
        parsed = None
    return {"退出码": rc, "输出": parsed if parsed is not None else out[-2000:], "stderr 末尾": err[-800:],
            "耗时 秒": round(time.time() - t, 2)}


def load(flavor):
    p = os.path.join(REPO, "dist", "mihomo", f"mihomo-{flavor}.yaml")
    with open(p, "rb") as f:
        b = f.read()
    return p, hashlib.sha256(b).hexdigest(), yaml.safe_load(b.decode("utf-8"))


def experiment_conf(conf, base, override):
    """同 live.py：DNS 换替身、订阅换本机文件、健康检查换 http 并缩短间隔；override 按变体换。"""
    ddns, sdns = base + 3, base + 4
    dns = conf["dns"]
    foreign, domestic = list(dns["nameserver"]), list(dns["direct-nameserver"])
    assert all(u.endswith("#" + DNS_GROUP) for u in foreign), foreign
    f_st = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]
    d_st, s_st = [f"tcp://127.0.0.1:{ddns}"], [f"tcp://127.0.0.1:{sdns}"]

    def stand(v):
        if v == foreign:
            return f_st
        if v == domestic:
            return d_st
        if v == ["system"]:
            return s_st
        raise RuntimeError(f"没见过的服务器列表 {v}")
    dns["nameserver"], dns["direct-nameserver"], dns["proxy-server-nameserver"] = f_st, d_st, d_st
    dns["default-nameserver"] = [f"127.0.0.1:{ddns}"]
    for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
        if key in dns:
            dns[key] = {k: stand(v) for k, v in dns[key].items()}
    dns["listen"] = f"127.0.0.1:{base + 9}"
    conf.pop("tun", None)
    conf.update({"mixed-port": base + 7, "allow-lan": False, "bind-address": "127.0.0.1",
                 "external-controller": f"127.0.0.1:{base + 8}", "log-level": "debug", "find-process-mode": "off",
                 "geo-auto-update": False, "profile": {"store-selected": False, "store-fake-ip": False}})
    pv = conf["proxy-providers"]["订阅1"]
    hc = dict(pv["health-check"])
    hc.update({"url": HURL, "interval": INTERVAL})
    newpv = {"type": "file", "path": "./sub1.yaml", "health-check": hc, "exclude-type": pv["exclude-type"]}
    if override is not None:
        newpv["override"] = override
    conf["proxy-providers"] = {"订阅1": newpv}
    for g in conf["proxy-groups"]:
        if "url" in g:
            g["url"] = HURL
            g["interval"] = INTERVAL
    return conf


def api_get(port, path):
    import urllib.parse
    import urllib.request
    q = urllib.parse.quote(path, safe="/?=&")
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{q}", timeout=10) as r:
        return json.loads(r.read().decode() or "null")


class UdpSink(threading.Thread):
    """直连到目的地的 UDP 会落到这里（目的地名字经国内 DNS 替身解析成 127.0.0.1）；记下端口、来源地址和内容。"""
    def __init__(self, port):
        super().__init__(daemon=True)
        self.port = port
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", port))
        self.got = []

    def run(self):
        while True:
            try:
                data, addr = self.sock.recvfrom(65536)
            except OSError:
                return
            self.got.append({"端口": self.port, "来源": addr[0], "内容": data.decode(errors="replace")[:80]})


def udp_send(mix_port, host, dport, payload, wait=1.0):
    """经混合端口做 SOCKS5 UDP ASSOCIATE，发一个目的地写成域名的 UDP 包（同 r22_draft4/udp_fallthrough_probe.py 的 udp_once）。"""
    try:
        with socket.create_connection(("127.0.0.1", mix_port), timeout=5) as c:
            c.settimeout(5)
            c.sendall(b"\x05\x01\x00")
            if c.recv(2) != b"\x05\x00":
                return "SOCKS5 握手不成"
            c.sendall(b"\x05\x03\x00\x01" + socket.inet_aton("0.0.0.0") + b"\x00\x00")
            rep = c.recv(64)
            if len(rep) < 10 or rep[1] != 0:
                return f"UDP ASSOCIATE 被拒（回复 {rep[:2].hex()}）"
            relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
            if relay[0] == "0.0.0.0":
                relay = ("127.0.0.1", relay[1])
            addr = b"\x03" + bytes([len(host)]) + host.encode()
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
                u.sendto(b"\x00\x00\x00" + addr + struct.pack("!H", dport) + payload, relay)
                time.sleep(wait)
        return "已发出"
    except OSError as e:
        return "oserr:" + type(e).__name__


def groups_snapshot(api):
    allp = api_get(api, "/proxies").get("proxies", {})
    return {g: {"type": v.get("type"), "now": v.get("now"), "all": v.get("all")} for g, v in allp.items() if v.get("all") is not None}


def live(core, flavor, variant, override, node_udp, base):
    pub_path, pub_sha, conf = load(flavor)
    home = os.path.join(OUT, f"{core}-{flavor}-{variant}-udp{int(node_udp)}")
    os.makedirs(home, exist_ok=True)
    conf = experiment_conf(conf, base, override)
    src = os.path.join(home, "exp.yaml")                 # 0.9.6 的运行模式会把它复制成 <目录>/config.yaml（帮助里写的）
    mh.write_yaml(src, conf)
    mh.write_yaml(os.path.join(home, "sub1.yaml"),
                  {"proxies": [mh.socks_node(n, base, i, udp=node_udp) for n, i, _ in NODES]})
    mh.copy_geodata(home)
    res = {"内核": core, "公开稿": os.path.relpath(pub_path, REPO), "公开稿 sha256": pub_sha, "实验配置 sha256": sha(src),
           "订阅上的 override": override, "节点能转发 UDP": node_udp}
    if core == "concord":
        res["检查模式"] = check(src)
        cmd = [CORE, "run", "-c", src, "-d", home]
    else:
        rc, out, err = run([MIHOMO, "-t", "-d", home, "-f", src], timeout=300)
        res["mihomo -t"] = [rc, (out + err).strip().splitlines()[-1][:200]]
        cmd = [MIHOMO, "-d", home, "-f", src]
    lab = mh.Lab(base, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], home)
    # 每个 UDP 目标用自己的目的端口：节点收到的包里目的地已经是解析后的 IP（两个内核都是），只能按端口认是哪一条
    sinks = [UdpSink(base + 50 + k) for k in range(len(UDP_TARGETS))]
    for sk in sinks:
        sk.start()
    logf = open(os.path.join(home, "core.log"), "w")
    p = subprocess.Popen(cmd, stdout=logf, stderr=subprocess.STDOUT, env={"HOME": home, "PATH": "/usr/bin:/bin"})
    try:
        if not mh.wait_port(base + 8, 60):
            res["运行"] = "控制口没起来，看 core.log"
            return res
        time.sleep(3 * INTERVAL)                          # 等订阅的健康检查和组的测速各跑过几轮
        provs = api_get(base + 8, "/providers/proxies").get("providers", {})
        res["订阅1 里的节点"] = [x.get("name") for x in provs.get("订阅1", {}).get("proxies", [])]
        res["全部组"] = groups_snapshot(base + 8)
        res["请求"] = []
        for label, host in REQS:
            r, dt = mh.http_via_proxy(base + 7, host, base, "/probe")
            res["请求"].append({"看什么": label, "主机": host, "结果": r, "耗时 秒": dt})
        res["UDP"] = []
        for k, (label, host) in enumerate(UDP_TARGETS):
            st = udp_send(base + 7, host, base + 50 + k, f"udp:{host}".encode())
            res["UDP"].append({"看什么": label, "主机": host, "目的端口": base + 50 + k, "发送": st})
        time.sleep(1.0)
        evs = lab.events()
        got = [g for sk in sinks for g in sk.got]
        res["源站记下的请求来源"] = [(e.get("node"), e.get("path")) for e in evs if e.get("kind") == "hello"]
        res["节点收到的 UDP 包"] = [(e.get("node"), e.get("dst"), e.get("port")) for e in evs if e.get("kind") == "node_udp_packet"]
        res["直连收到的 UDP 包"] = got
        for row in res["UDP"]:
            row["到了节点"] = sorted({n for n, _, pt in res["节点收到的 UDP 包"] if pt == row["目的端口"]})
            row["直连到了目的地"] = any(g["端口"] == row["目的端口"] for g in got)
    finally:
        p.terminate()
        try:
            p.wait(10)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        logf.close()
        lab.stop()
        for sk in sinks:
            sk.sock.close()
    with open(os.path.join(home, "core.log"), encoding="utf-8", errors="replace") as f:
        lines = f.read().splitlines()
    res["内核日志前 8 行"] = [ln[:300] for ln in lines[:8]]
    res["内核日志里 UDP 的行（最多 12 条）"] = [ln[-300:] for ln in lines if "[UDP]" in ln][:12]
    res["内核日志 WARN/ERROR 行（去重，最多 20 条）"] = list(dict.fromkeys(
        ln[-300:] for ln in lines if "[WARN" in ln or "[ERROR" in ln or "level=warning" in ln or "level=error" in ln))[:20]
    return res


def compare_groups(a, b):
    """对照两个内核的组：成员和先后（all）、默认选中（now）。"""
    names = sorted(set(a) | set(b))
    only = {"只在 0.9.6": sorted(set(a) - set(b)), "只在 mihomo": sorted(set(b) - set(a))}
    diff_all = {n: {"0.9.6": a[n]["all"], "mihomo": b[n]["all"]} for n in names if n in a and n in b and a[n]["all"] != b[n]["all"]}
    diff_now = {n: {"0.9.6": a[n]["now"], "mihomo": b[n]["now"]} for n in names if n in a and n in b and a[n]["now"] != b[n]["now"]}
    return {"两边都有的组": len([n for n in names if n in a and n in b]), **only,
            "成员或先后不同的组": diff_all, "默认选中不同的组": diff_now}


FLAVORS = ("jiakuan-profile", "simple-profile", "profile", "simple-core", "core")
report = {"内核": {"0.9.6": {"路径": "<解出来的 FlClashCore>", "sha256": sha(CORE)},
                   "mihomo": {"路径": "<登记的 mihomo v1.19.31>", "sha256": sha(MIHOMO)}},
          "隔离": netns_facts(), "公开稿订阅上的 override": {}, "检查模式（公开稿原样）": {}}
for flavor in FLAVORS:
    _, _, c = load(flavor)
    pvs = c["proxy-providers"]
    report["公开稿订阅上的 override"][flavor] = {k: ("override" in v) for k, v in pvs.items()}
    assert pvs and not any("override" in v for v in pvs.values()), flavor
for flavor in FLAVORS:
    p = os.path.join(REPO, "dist", "mihomo", f"mihomo-{flavor}.yaml")
    report["检查模式（公开稿原样）"][flavor] = {"sha256": sha(p), "桌面": check(p), "--android": check(p, True)}

RUNS = [("concord", True), ("concord", False), ("mihomo", True), ("mihomo", False)]
report["运行模式"] = {}
b = BASE
for flavor in ("jiakuan-profile", "simple-profile"):           # 完整版的 DNS 不走“境外DNS”组，实验台的替换套不上（probe.py 也只跑这两份）
    for core, node_udp in RUNS:
        key = f"{flavor} / {core} / 原样（不写override） / 节点{'能' if node_udp else '不能'}转发UDP"
        report["运行模式"][key] = live(core, flavor, "原样", None, node_udp, b)
        b += 100
    rm = report["运行模式"]
    report.setdefault("组对照（0.9.6 vs 官方 mihomo，都是原样，节点能转发 UDP）", {})[flavor] = compare_groups(
        rm[f"{flavor} / concord / 原样（不写override） / 节点能转发UDP"].get("全部组", {}),
        rm[f"{flavor} / mihomo / 原样（不写override） / 节点能转发UDP"].get("全部组", {}))

with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
print("写好了", os.path.join(OUT, "report.json"))
