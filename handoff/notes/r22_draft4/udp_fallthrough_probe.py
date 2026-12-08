#!/usr/bin/env python3
"""一次性核对（2026-12-07，第 28 轮审核的第一部分第 1 条）：mihomo 上 UDP 碰到“选中的节点不支持 UDP”时去了哪里。

v1.19.31 tunnel/tunnel.go 的 match()：规则命中以后，UDP 连接的出口不支持 UDP 就 continue 看下一条规则；
全部规则看完都没有可用的，返回 DIRECT。组的 SupportUDP() 取当前选中的节点；SS、VMess、Trojan、VLESS、AnyTLS 等节点
订阅里没写 udp: true 时就是不支持（adapter/outbound/base.go，各协议的 udp 选项默认 false）。

做法：完整版、简易版的 core 配置原样（规则、组、DNS 段的结构），只换这几处：
  - 订阅换成本机文件：“日本 01”是没写 udp 的 SS 节点，“美国 01”是写了 udp: true 的 SOCKS5 节点，服务器都是本机一个没人监听的端口；
    原来订阅上的 override 等设置照留（测改法时就靠它）；
  - DNS 的服务器都换成一个本机替身（A 查询都答 203.0.113.77，一个文档专用地址，同 tools/check_real_routes.py）；
  - 加 mixed-port、external-controller（用来把某个组切到“美国”），日志 debug。
从 mixed 端口经 SOCKS5 UDP ASSOCIATE 发 UDP 包，读日志里每个目标“match … using …”或“doesn't match any rule using …”。
目标都是文档专用地址或 .invalid 以外的普通名字解析到的文档专用地址，直连出去的包到不了任何真实主机。

用法（仓库根目录）：python3 -B handoff/notes/r22_draft4/udp_fallthrough_probe.py <mihomo> <geodata 目录> [配置文件 ...]
不给配置文件时核对 dist/mihomo/mihomo-core.yaml、mihomo-simple-core.yaml。每份配置跑四种：
  原样；订阅加 override.udp=true；规则最后加 MATCH,REJECT；两样都加。
退出码：“原样”那几遍里有 UDP 直连（using DIRECT）或者有被跳过的组时为 1（改了以后的配置应当都没有），否则为 0。
"""
import json, os, re, shutil, socket, struct, subprocess, sys, tempfile, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402

TARGETS = [
    ("203.0.113.10", "没有专门规则的境外 IP（应落到 MATCH,国外默认）"),
    ("91.108.4.1", "Telegram 的 IP 段（IP-CIDR,…,Telegram）"),
    ("www.google.com", "境外域名（GEOSITE,geolocation-!cn,国外默认 或服务规则）"),
    ("claude.ai", "Claude 组的域名"),
]


def udp_once(port, host, dport=443, wait=1.5):
    with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
        c.settimeout(5)
        c.sendall(b"\x05\x01\x00")
        assert c.recv(2) == b"\x05\x00"
        c.sendall(b"\x05\x03\x00\x01" + socket.inet_aton("0.0.0.0") + b"\x00\x00")
        rep = c.recv(64)
        relay = (socket.inet_ntoa(rep[4:8]), struct.unpack("!H", rep[8:10])[0])
        if relay[0] == "0.0.0.0":
            relay = ("127.0.0.1", relay[1])
        try:
            addr = b"\x01" + socket.inet_aton(host)
        except OSError:
            addr = b"\x03" + bytes([len(host)]) + host.encode()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as u:
            u.sendto(b"\x00\x00\x00" + addr + struct.pack("!H", dport) + b"probe", relay)
            time.sleep(wait)


def api(port, method, path, body=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", method=method,
                                 data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"})
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(req, timeout=5) as r:
        return r.read()


def run(binary, geodata, cfg_path, override_udp, final_reject, switch):
    orig = yaml.safe_load(open(cfg_path, encoding="utf-8"))
    closed = crr.free_port_tcp_udp()
    stub = crr.DnsStub("probe", {})
    home = tempfile.mkdtemp(prefix="udp-probe-")
    try:
        nodes = {"proxies": [
            {"name": "日本 01", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm", "password": "probe"},
            {"name": "美国 01", "type": "socks5", "server": "127.0.0.1", "port": closed, "udp": True},
        ]}
        with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(nodes, f, allow_unicode=True)
        conf = dict(orig)
        provs = {}
        for name, p in orig["proxy-providers"].items():
            q = {k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check")}
            q.update({"type": "file", "path": "./nodes.yaml"})
            if override_udp:
                q.setdefault("override", {})["udp"] = True
            provs[name] = q
        conf["proxy-providers"] = provs
        dns = dict(orig["dns"])
        stub.start()
        addr = f"127.0.0.1:{stub.port}"
        for k in ("nameserver", "default-nameserver", "fallback", "proxy-server-nameserver", "direct-nameserver"):
            if k in dns:
                dns[k] = [addr]
        if "nameserver-policy" in dns:
            dns["nameserver-policy"] = {k: [addr] for k in dns["nameserver-policy"]}
        dns.pop("listen", None)
        conf["dns"] = dns
        rules = list(orig["rules"])
        if final_reject:
            rules.append("MATCH,REJECT")
        conf["rules"] = rules
        port, ctl = crr.free_port_tcp_udp(), crr.free_port()
        conf.update({"mixed-port": port, "allow-lan": False, "bind-address": "127.0.0.1", "log-level": "debug",
                     "external-controller": f"127.0.0.1:{ctl}", "geo-auto-update": False, "find-process-mode": "off",
                     "profile": {"store-selected": False, "store-fake-ip": False}})
        conf.pop("tun", None)
        for src, dst in {"geosite.dat": "GeoSite.dat", "geoip.dat": "GeoIP.dat", "geoip.metadb": "geoip.metadb"}.items():
            if os.path.exists(os.path.join(geodata, src)):
                shutil.copy(os.path.join(geodata, src), os.path.join(home, dst))
        cfg = os.path.join(home, "probe.yaml")
        with open(cfg, "w", encoding="utf-8") as f:
            yaml.safe_dump(conf, f, allow_unicode=True, sort_keys=False, width=100000)
        logp = os.path.join(home, "log.txt")
        with open(logp, "w", encoding="utf-8") as log:
            proc = subprocess.Popen([binary, "-d", home, "-f", cfg], stdout=log, stderr=subprocess.STDOUT)
            try:
                if not crr.wait_port(port, proc) or not crr.wait_port(ctl, proc):
                    raise RuntimeError("mihomo 没有启动成功：" + crr._log_tail(logp))
                time.sleep(1.0)
                for group, member in switch:
                    api(ctl, "PUT", "/proxies/" + urllib.parse.quote(group), {"name": member})
                for host, _ in TARGETS:
                    udp_once(port, host)
                time.sleep(1.0)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
        crr.close_stubs([stub])
        text = open(logp, encoding="utf-8", errors="replace").read()
        crr._refuse_if_blocked(logp, "udp probe")
        out = {}
        for host, _ in TARGETS:
            hp = f"{host}:443"
            res = []
            for line in text.splitlines():
                if f"--> {hp} " not in line or "[UDP]" not in line:
                    continue
                m = re.search(r"--> \S+ (match .+? using .+?|doesn't match any rule using .+?)\"?\s*$", line)
                if m:
                    res.append(m.group(1))
                elif "error" in line:
                    m2 = re.search(r"\[UDP\] dial (\S+) .*--> \S+ error", line)
                    res.append("交给了出口 " + (m2.group(1) if m2 else "?") + "（测试节点是空端口，拨号失败是预期的）")
            skipped = re.findall(r'msg="(\S+) UDP is not supported', text)
            out[host] = list(dict.fromkeys(res)) or ["日志里没有这个目标"]
        out["_跳过（UDP is not supported）"] = sorted(set(skipped))
        return out
    finally:
        shutil.rmtree(home, ignore_errors=True)
        crr.close_stubs([stub])


def main(argv):
    binary, geodata = argv[0], argv[1]
    cfgs = argv[2:] or [os.path.join(ROOT, "dist/mihomo/mihomo-core.yaml"), os.path.join(ROOT, "dist/mihomo/mihomo-simple-core.yaml")]
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    bad = []
    for cfg in cfgs:
        for switch, label in ([], "各组都是默认选择（国外默认 → 日本 → 日本 01）"), \
                             ([("国外默认", "美国")], "国外默认切到美国（有 UDP），Telegram、Claude 等组不动（仍是日本 / 国外默认里的日本）"):
            for ov, fr in ((False, False), (True, False), (False, True), (True, True)):
                name = os.path.relpath(cfg, ROOT)
                tag = {(False, False): "原样", (True, False): "订阅 override.udp=true", (False, True): "最后加 MATCH,REJECT",
                       (True, True): "两样都加"}[(ov, fr)]
                print(f"\n== {name}｜{label}｜{tag}", flush=True)
                res = run(binary, geodata, cfg, ov, fr, switch)
                for host, desc in TARGETS:
                    print(f"  {host:16} {desc}：{'；'.join(res[host])}")
                print(f"  跳过记录：{res['_跳过（UDP is not supported）']}")
                if (ov, fr) == (False, False):
                    direct = [h for h, _ in TARGETS if any("using DIRECT" in x for x in res[h])]
                    if direct or res["_跳过（UDP is not supported）"]:
                        bad.append(f"{name}｜{label}：直连 {direct}，跳过 {res['_跳过（UDP is not supported）']}")
    print()
    print("“原样”那几遍：" + ("；".join(bad) if bad else "没有 UDP 直连，也没有被跳过的组"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
