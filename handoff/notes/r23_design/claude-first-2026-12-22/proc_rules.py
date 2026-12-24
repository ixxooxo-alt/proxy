#!/usr/bin/env python3
"""按程序分流、拦 53 端口的最小实验（2026-12-22）：官方 mihomo v1.19.31 和 FlClash 0.9.6 自带的内核各跑一遍。

看四件事：
  A 把 curl 复制成各种“Claude 程序”的名字和路径，经本机代理口去同一个没有别的规则管的国外名字，看从哪个节点出去；
  B 连别人的 53 端口被拒绝；内核自己用普通 UDP（53 端口）去查节点服务器的域名不受影响；
  C Claude 程序发 UDP：选中的节点不能转发 UDP 时被拒绝，不从别的组出去、不直连；能转发时从 Claude 组出去；
  D 每个新连接多查一次“是哪个程序”，大概多花多少时间（这台 Linux 上，只看量级）。
进程规则取自 dist/mihomo/mihomo-jiakuan-profile.yaml 里的 PROCESS- 开头各行（加 --plan 时用下面写死的这份草案）。
在新的网络命名空间里跑（只有 lo），节点、DNS、网站都是本机替身，不访问外网。

用法（source env.sh 以后，仓库根目录）：
  CORE=mihomo|concord python3 -I handoff/notes/r23_design/claude-first-2026-12-22/proc_rules.py <运行目录> <起始端口> [--plan]"""
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "r23_design", "flclash_live"))
sys.dont_write_bytecode = True
import flcore  # noqa: E402
import mh  # noqa: E402

PLAN = [r"PROCESS-NAME-REGEX,^claude", "PROCESS-NAME,com.anthropic.claude", r"PROCESS-PATH-REGEX,/\.local/share/claude/versions/",
        r"PROCESS-PATH-REGEX,/Claude\.app/", r"PROCESS-PATH-REGEX,\\WindowsApps\\Claude_",
        r"PROCESS-PATH-REGEX,\\Packages\\Claude_"]        # 最后一条 2026-12-24 加的
CORE = os.environ.get("CORE", "mihomo")
if os.environ.get("FL_IN_NETNS") != "1":
    os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:],
               dict(os.environ, FL_IN_NETNS="1"))
flcore.lo_up()
assert flcore.interfaces() == ["lo"], "没有隔离成功"
flcore.lo_alias(flcore.LAB_FOREIGN_IPS + ("119.29.29.29",))
OUT, BASE = os.path.abspath(sys.argv[1]), int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
MIX, API = BASE + 7, BASE + 8


def rules_from_dist():
    import yaml
    with open(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"), encoding="utf-8") as f:
        rules = yaml.safe_load(f)["rules"]
    got = [r for r in rules if r.startswith("PROCESS-") or "(PROCESS-" in r]
    assert got and "DST-PORT,53,REJECT" in rules, "dist 里还没有进程规则或 53 端口规则，先生成，或者加 --plan"
    return ["DST-PORT,53,REJECT"] + got


if "--plan" in sys.argv:
    PROC = ["DST-PORT,53,REJECT"]
    for p in PLAN:
        PROC += [p + ",Claude", f"AND,((NETWORK,UDP),({p})),REJECT"]
else:
    PROC = rules_from_dist()
print("内核", CORE, "用的规则：")
for r in PROC:
    print("  ", r)

# ---- B：普通 DNS（UDP 53）替身，挂在 223.5.5.5、119.29.29.29 上；节点的服务器写成域名，由内核去问它 ----
dns_seen = []


def plain_dns(ip):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((ip, 53))

    def loop():
        while True:
            try:
                q, a = s.recvfrom(4096)
            except OSError:
                return
            i, labels = 12, []
            while q[i]:
                labels.append(q[i + 1:i + 1 + q[i]].decode("latin1"))
                i += q[i] + 1
            qtype = struct.unpack("!H", q[i + 1:i + 3])[0]
            name = ".".join(labels).lower()
            dns_seen.append((ip, name, qtype))
            question = q[12:i + 5]
            if qtype == 1 and name.endswith("nodes.example"):
                s.sendto(q[:2] + b"\x81\x80" + struct.pack("!HHHH", 1, 1, 0, 0) + question
                         + b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + socket.inet_aton("127.0.0.1"), a)
            else:
                s.sendto(q[:2] + b"\x81\x80" + struct.pack("!HHHH", 1, 0, 0, 0) + question, a)
    threading.Thread(target=loop, daemon=True).start()


for ip in ("223.5.5.5", "119.29.29.29"):
    plain_dns(ip)

# ---- C：直连的 UDP 会落到这里（实验台境外 DNS 替身把国外名字答成 93.184.216.34） ----
udp_direct = []
for ip in flcore.LAB_FOREIGN_IPS:
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.bind((ip, BASE + 6))

    def catch(u=u, ip=ip):
        while True:
            d, a = u.recvfrom(4096)
            udp_direct.append((ip, d[:40]))
    threading.Thread(target=catch, daemon=True).start()


def node_by_name(name, idx, udp):
    n = mh.socks_node(name, BASE, idx, udp=udp)
    n["server"] = f"n{idx}.nodes.example"
    return n


conf = {
    "mixed-port": MIX, "allow-lan": False, "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{API}", "mode": "rule",
    "log-level": "debug", "find-process-mode": "strict", "ipv6": False,
    "tun": {"strict-route": True},                                   # 产物里只写这一项（不开 TUN），看检查模式认不认
    "dns": {"enable": True, "ipv6": False, "enhanced-mode": "fake-ip", "fake-ip-range": "198.18.0.1/16", "respect-rules": True,
            "nameserver": ["tcp://1.1.1.1:53#国外默认"], "proxy-server-nameserver": ["223.5.5.5", "119.29.29.29"],
            "default-nameserver": ["223.5.5.5", "119.29.29.29"], "direct-nameserver": [f"tcp://127.0.0.1:{BASE + 3}"]},
    "proxies": [node_by_name("家宽", 1, True), node_by_name("别的", 2, True), node_by_name("家宽·不带 UDP", 3, False)],
    "proxy-groups": [{"name": "Claude", "type": "select", "proxies": ["家宽", "家宽·不带 UDP"]},
                     {"name": "国外默认", "type": "select", "proxies": ["别的"]}],
    "rules": ["IP-CIDR,127.0.0.0/8,DIRECT,no-resolve"] + PROC + ["DOMAIN-SUFFIX,baidu.com,DIRECT", "MATCH,国外默认", "MATCH,REJECT"],
}
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": 0} for i in (1, 2, 3)], OUT)
if CORE == "concord":
    for android in (False, True):
        c = flcore.check096(OUT, cfg, android=android)
        print("检查模式" + ("（安卓）" if android else "") + "：", json.dumps(c, ensure_ascii=False)[:500])
else:
    print("检查模式：退出码", mh.check(OUT, cfg)[0])
k = (flcore.Concord if CORE == "concord" else mh.Mihomo)(OUT, cfg, API)
curl = os.path.realpath(shutil.which("curl"))
CASES = [
    ("普通 curl（对照，不该进 Claude）", "bin/curl", False),
    ("Homebrew、VS Code：claude", "opt/homebrew/Caskroom/claude-code/2.1.354/claude", True),
    ("npm 装的（Mac、Linux 上也叫 claude.exe）", "usr/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe", True),
    ("Mac 桌面版主程序：Claude", "Applications/Claude.app/Contents/MacOS/Claude", True),
    ("Mac 桌面版帮手：Claude Helper", "Applications/Claude.app/Contents/Frameworks/Claude Helper.app/Contents/MacOS/Claude Helper", True),
    ("Mac 桌面版：Helpers/disclaimer", "Applications/Claude.app/Contents/Helpers/disclaimer", True),
    ("Mac 装在自己的“应用程序”里", "Users/me/Applications/Claude.app/Contents/MacOS/Electron", True),
    ("官方安装器：versions/版本号", "Users/me/.local/share/claude/versions/2.1.354", True),
    ("Windows：claude.exe", "win1/claude.exe", True),
    ("Windows 桌面版：Claude.exe", "win2/Claude.exe", True),
    ("Windows 桌面版别的程序", r"win3/C:\Program Files\WindowsApps\Claude_1.7196.1.0_x64__pzs8sxrjxfjjc\app\cowork-svc.exe", True),
    ("安卓包名（用同名程序代替）", "android/com.anthropic.claude", True),
    ("名字只是带 claude 的别的程序（对照，不该进）", "bin/myclaude", False),
    ("别的程序放在叫 claude 的目录里（对照，不该进）", "home/claude/bin/tool", False),
    ("Windows 桌面版自己下载的程序", r"win5/C:\Users\a\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\x\helper.exe", True),
    ("Windows 上别的商店程序的数据（对照，不该进）", r"win6/C:\Users\a\AppData\Local\Packages\NotClaude_abc\x\helper.exe", False),
    ("Windows 上别的商店程序（对照，不该进）", r"win4/C:\Program Files\WindowsApps\NotClaude_1.0_x64__abc\app\other.exe", False),
]
env = {"PATH": "/usr/bin:/bin", "HOME": OUT, "LANG": "C.UTF-8"}
bad = 0


def put(rel, src):
    p = os.path.join(OUT, "fs", rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if not os.path.exists(p):
        shutil.copy(src, p)
        os.chmod(p, 0o755)
    return p


def fetch(prog, url, *more):
    r = subprocess.run([prog, "-sS", "-m", "8", "-x", f"http://127.0.0.1:{MIX}", *more, url], capture_output=True, text=True, env=env)
    return (r.stdout.strip() + " " + r.stderr.strip()).strip()[:160]


def say(ok, title, got):
    global bad
    bad += not ok
    print(("对  " if ok else "不对"), title, "→", got)


UDP_CODE = r"""
import socket, struct, sys, time
port, host, dport = int(sys.argv[1]), sys.argv[2], int(sys.argv[3])
c = socket.create_connection(("127.0.0.1", port), timeout=5); c.settimeout(5)
c.sendall(b"\x05\x01\x00"); assert c.recv(2) == b"\x05\x00"
c.sendall(b"\x05\x03\x00\x01" + socket.inet_aton("0.0.0.0") + b"\x00\x00")
rep = c.recv(64); relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
if relay[0] == "0.0.0.0": relay = ("127.0.0.1", relay[1])
u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM); u.bind(("127.0.0.1", 0))
for _ in range(3):
    u.sendto(b"\x00\x00\x00\x03" + bytes([len(host)]) + host.encode() + struct.pack("!H", dport) + b"probe", relay); time.sleep(0.5)
time.sleep(1.0)
"""
try:
    print("A 按程序分流")
    for title, rel, want in CASES:
        got = fetch(put(rel, curl), "http://unlisted.example.org/x")
        say(got == ("node=n1" if want else "node=n2"), title, got)
    claude, plain = put(CASES[1][1], curl), put(CASES[0][1], curl)
    got = fetch(claude, f"http://127.0.0.1:{BASE}/x")
    say(got == "node=direct", "Claude 程序连本机（局域网规则在前，应直连）", got)
    got = fetch(claude, "http://www.baidu.com/x")
    say(got == "node=n1", "Claude 程序去百度（按程序走，应进 Claude）", got)
    print("B 53 端口")
    for title, prog, url in (("Claude 程序连 1.1.1.1:53（应拒绝）", claude, "http://1.1.1.1:53/x"),
                             ("普通程序连 223.5.5.5:53（应拒绝）", plain, "http://223.5.5.5:53/x")):
        got = fetch(prog, url, "-w", " code=%{http_code}")
        say("node=" not in got, title, got)
    asked = sorted({(n, t) for _, n, t in dns_seen})
    say(any(n.endswith("nodes.example") for n, _ in asked), "内核自己用普通 UDP 查节点的域名（上面的连接能通就说明查到了）", asked)
    say(not any(n.endswith("example.org") or "baidu" in n or "claude" in n for n, _ in asked), "网站的名字没有交给这两个 DNS", len(asked))
    print("C Claude 程序的 UDP")
    py = os.path.realpath(sys.executable)
    pclaude, pplain = put("py1/claude", py), put("py2/pytool", py)
    for title, prog, member, want in (
            ("普通程序（对照）：从国外默认出去", pplain, "家宽", "n2"),
            ("Claude 程序，节点能转发 UDP：从 Claude 组出去", pclaude, "家宽", "n1"),
            ("Claude 程序，节点不能转发 UDP：拒绝，不从别的组出去、不直连", pclaude, "家宽·不带 UDP", None)):
        k.select("Claude", member)
        time.sleep(0.3)
        n0, d0 = len(lab.events()), len(udp_direct)
        # 换了位置的 python 找不到自己的标准库，用 PYTHONHOME 告诉它（所以不能加 -I，那会不看这个变量；跑的是上面这段自己写的代码）
        r = subprocess.run([prog, "-S", "-P", "-c", UDP_CODE, str(MIX), "udp.example.org", str(BASE + 6)], capture_output=True, text=True,
                           env=dict(env, PYTHONHOME=sys.base_prefix))
        seen = sorted({e["node"] for e in lab.events()[n0:] if e.get("kind") == "node_udp_packet"})
        say(r.returncode == 0 and seen == ([want] if want else []) and len(udp_direct) == d0, title,
            f"收到包的节点 {seen}，直连收到 {len(udp_direct) - d0} 个" + ("" if r.returncode == 0 else "，发包程序出错：" + r.stderr[-200:]))
    k.select("Claude", "家宽")
    print("D 每个新连接的耗时（中位数，毫秒；只看量级）")
    res = {}
    for title, host in (("排在进程规则前面（本机地址，不查程序）", "127.0.0.1"), ("排在后面（要查一次程序）", "www.baidu.com")):
        ts = []
        for _ in range(200):
            out, sec = mh.http_via_proxy(MIX, host, BASE, timeout=5)
            ts.append(sec * 1000)
        ts.sort()
        res[title] = ts[len(ts) // 2]
        print("   ", title, round(ts[len(ts) // 2], 1), "（最慢", round(ts[-1], 1), "）最后一次结果", out)
finally:
    k.stop()
    lab.stop()
print("内核", CORE, "不对的条数：", bad)
sys.exit(1 if bad else 0)
