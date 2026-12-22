#!/usr/bin/env python3
"""Claude 的网址用各种查询类型去问内核，会不会交给国内 DNS（2026-12-22）：官方 mihomo v1.19.31 和 FlClash 0.9.6 自带的内核。

用公开稿里原样的 dns 段（fake-ip、nameserver-policy、geosite 都在），只把服务器换成本机替身：国内的、国外的、系统的各一个，
记下谁收到了哪个名字、哪种类型。问的名字：规则里交给 Claude 组的全部网址；对照用百度（国内替身应该看得到它的 TXT 等）和
example.org（没有规则管的国外网址）。
在新的网络命名空间里跑（只有 lo），/etc/resolv.conf 在自己的挂载空间里换成替身，不影响本机，不访问外网。
只代表内核收到查询以后怎么做；系统有没有把查询交给内核（TUN、系统 DNS、私人 DNS），要在真机上看。

用法（source env.sh 以后，仓库根目录）：
  CORE=mihomo|concord python3 -I handoff/notes/r23_design/claude-first-2026-12-22/dns_names.py <运行目录> <起始端口>"""
import collections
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
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "r23_design", "flclash_live"))
sys.dont_write_bytecode = True
import flcore  # noqa: E402
import mh  # noqa: E402
import yaml  # noqa: E402

CORE = os.environ.get("CORE", "mihomo")
if os.environ.get("FL_IN_NETNS") != "1":
    os.execvpe("unshare", ["unshare", "-n", "-m", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:],
               dict(os.environ, FL_IN_NETNS="1"))
flcore.lo_up()
assert flcore.interfaces() == ["lo"], "没有隔离成功"
OUT, BASE = os.path.abspath(sys.argv[1]), int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
PORT = {"国内": BASE + 1, "国外": BASE + 2, "系统": 53}
API, LISTEN = BASE + 8, BASE + 9
with open(os.path.join(OUT, "resolv.conf"), "w") as f:
    f.write("nameserver 127.0.0.53\n")
subprocess.run(["mount", "--bind", os.path.join(OUT, "resolv.conf"), "/etc/resolv.conf"], check=True)
TYPES = {"A": 1, "NS": 2, "CNAME": 5, "SOA": 6, "MX": 15, "TXT": 16, "AAAA": 28, "SRV": 33, "SVCB": 64, "HTTPS": 65, "ANY": 255, "CAA": 257}
seen = []


def parse(q):
    i, labels = 12, []
    while q[i]:
        labels.append(q[i + 1:i + 1 + q[i]].decode())
        i += q[i] + 1
    return ".".join(labels).lower(), struct.unpack("!H", q[i + 1:i + 3])[0], q[12:i + 5]


def reply(q, who):
    name, t, question = parse(q)
    seen.append((who, name, t))
    if t == 1:
        return q[:2] + b"\x81\x80" + struct.pack("!HHHH", 1, 1, 0, 0) + question + b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + bytes((93, 184, 216, 34))
    return q[:2] + b"\x81\x80" + struct.pack("!HHHH", 1, 0, 0, 0) + question


def serve(who):
    ip = "127.0.0.53" if who == "系统" else "127.0.0.1"
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    u.bind((ip, PORT[who]))
    t = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    t.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    t.bind((ip, PORT[who]))
    t.listen(64)

    def udp():
        while True:
            q, a = u.recvfrom(4096)
            u.sendto(reply(q, who), a)

    def conn(c):
        try:
            while True:
                h = c.recv(2, socket.MSG_WAITALL)
                if len(h) < 2:
                    return
                r = reply(c.recv(struct.unpack("!H", h)[0], socket.MSG_WAITALL), who)
                c.sendall(struct.pack("!H", len(r)) + r)
        except OSError:
            return

    def tcp():
        while True:
            c, _ = t.accept()
            threading.Thread(target=conn, args=(c,), daemon=True).start()
    threading.Thread(target=udp, daemon=True).start()
    threading.Thread(target=tcp, daemon=True).start()


for w in PORT:
    serve(w)


def stand(x):
    """服务器换成替身；写法不认识就停下，不悄悄放过。"""
    if isinstance(x, list):
        return [stand(y) for y in x]
    bare = x.split("#")[0]
    if bare in ("https://223.5.5.5/dns-query", "https://1.12.12.12/dns-query", "223.5.5.5", "119.29.29.29"):
        return f"tcp://127.0.0.1:{PORT['国内']}#DIRECT"
    if bare in ("https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"):
        return f"tcp://127.0.0.1:{PORT['国外']}#DIRECT"
    if bare == "system":
        return "system"
    raise SystemExit(f"不认识的 DNS 服务器写法 {x}")


def ask(name, t):
    q = os.urandom(2) + b"\x01\x00" + struct.pack("!HHHH", 1, 0, 0, 0)
    q += b"".join(bytes([len(p)]) + p.encode() for p in name.split(".")) + b"\0" + struct.pack("!HH", t, 1)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.settimeout(6)
    s.sendto(q, ("127.0.0.1", LISTEN))
    try:
        r = s.recv(4096)
    except OSError:
        return "没有回答"
    finally:
        s.close()
    n, code = struct.unpack("!H", r[6:8])[0], r[3] & 15
    if n and t == 1:
        ip = socket.inet_ntoa(r[-4:])
        return "假地址" if ip.startswith("198.18.") else ip
    return f"{n} 条" if n else {0: "空", 2: "SERVFAIL", 3: "NXDOMAIN", 4: "NOTIMP", 5: "REFUSED"}.get(code, str(code))


bad = 0
for edition in ("jiakuan", "simple"):
    with open(os.path.join(REPO, "dist", "mihomo", f"mihomo-{edition}-profile.yaml"), encoding="utf-8") as f:
        c = yaml.safe_load(f)
    d = c["dns"]
    for k in ("default-nameserver", "proxy-server-nameserver", "direct-nameserver", "nameserver"):
        d[k] = stand(d[k])
    for k in ("nameserver-policy", "proxy-server-nameserver-policy"):
        d[k] = {p: stand(v) for p, v in d[k].items()}
    d["default-nameserver"] = [f"127.0.0.1:{PORT['国内']}"]
    d["listen"] = f"127.0.0.1:{LISTEN}"
    home = os.path.join(OUT, edition)
    os.makedirs(home, exist_ok=True)
    mh.copy_geodata(home)
    names = sorted({r.split(",")[1] for r in c["rules"] if r.startswith(("DOMAIN,", "DOMAIN-SUFFIX,")) and r.split(",")[2] == "Claude"})
    cfg = os.path.join(home, "config.yaml")
    mh.write_yaml(cfg, {"mode": "rule", "log-level": "warning", "ipv6": c["ipv6"], "external-controller": f"127.0.0.1:{API}",
                        "geodata-mode": c["geodata-mode"], "geox-url": c["geox-url"], "geo-auto-update": False, "dns": d,
                        "rules": ["MATCH,DIRECT"]})
    core = flcore.make(home, cfg, API) if CORE != "mihomo" else mh.Mihomo(home, cfg, API)
    time.sleep(2)
    print(f"== 内核 {CORE}，{edition}：Claude 组的网址 {len(names)} 个，每个问 {len(TYPES)} 种类型")
    table = {}
    for label, group in (("Claude", names), ("百度（对照）", ["www.baidu.com"]), ("example.org（对照）", ["www.example.org"])):
        for t, code in TYPES.items():
            seen.clear()
            ans = collections.Counter(ask(n, code) for n in group)
            time.sleep(0.05)
            got = collections.Counter(w for w, n, _ in seen if n in group)
            other = [x for x in seen if x[1] not in group]
            table[(label, t)] = got
            print(f"  {label} {t:5} 回答 {dict(ans)}；收到查询的：{dict(got) or '谁都没有'}" + (f"；另有 {other[:4]}" if other else ""))
            if label == "Claude" and (got["国内"] or got["系统"] or other):
                bad += 1
    if not any(table[("百度（对照）", t)]["国内"] for t in TYPES):
        bad += 1
        print("  对照没成：国内替身一次都没收到百度的查询，这次的结果不能用")
    core.stop()
print("内核", CORE, "不对的条数：", bad)
sys.exit(1 if bad else 0)
