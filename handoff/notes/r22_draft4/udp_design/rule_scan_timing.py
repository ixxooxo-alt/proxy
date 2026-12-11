#!/usr/bin/env python3
"""一次性核对（2026-12-08，第 31 轮）：mihomo 的规则从一千条左右变成两千条左右（每条走代理组的规则后面加一条 UDP 拒绝）以后，
一个 TCP 连接选出口要多花多少时间。GPT 在“四问补充”里量过（它自己的脚本和环境）；这里不用它的脚本，按同样的口径自己量一遍。

口径（和 GPT 的相同，依据是官方 mihomo v1.19.31 源码）：rules/wrapper/wrapper.go 给每条规则记 missAt（最近一次没命中的时间）、
hitAt（最近一次命中的时间），都是 time.Now()；hub/route/rules.go 的 GET /rules 把它们和 hitCount、missCount 一起导出。
每次只发一个连接，确认第一条规则的 missCount 正好 +1、命中的那条 hitCount 正好 +1，再取
  扫描耗时 = 命中那条的 hitAt − 第一条的 missAt（从第一条规则开始比到命中为止，最接近“规则逐条比较”本身）；
  宽口径   = 本机发起连接之前（Python time.time_ns）到命中那条的 hitAt（多了回环、SOCKS 握手和入口处理）。
两个时间都是同一台机器的墙上时钟。只测 TCP（守卫的 AND 第一个条件 NETWORK,UDP 对 TCP 不成立就停，logic.go 第 213–219 行）。

配置：生成出来的 core 配置原样（规则、组、DNS 段的结构不动），只改这几处，新旧两份改法完全相同：
  - 订阅换成本机文件（假节点，服务器是本机没人监听的端口），DNS 服务器都换成本机替身（A 查询答文档专用地址）；
  - 组里的 DIRECT、规则里出口是 DIRECT 的都换成 REJECT：命中以后不往外连（国内 IP 202.38.64.1 这类目标不会真的连出去）；
  - 加 mixed-port、external-controller，日志 warning，不开 TUN。
目标：局域网后缀（第 2 条就命中）、国内域名（GEOSITE,cn）、国内 IP（GEOIP,CN）、文档专用的境外 IP（落到 MATCH,国外默认）。
命中哪一条由内核的计数确定、写进日志，不靠猜。新旧交替启动（奇数轮先旧后新，偶数轮先新后旧），每轮每个目标先暖 3 次再记 N 次。
另测 mihomo -t（只读配置不启动）的耗时和进程峰值内存（os.wait4 的 ru_maxrss），新旧各若干次。
配置开了 sniffer 的 parse-pure-ip：目标是 IP 时内核先等 TLS 握手嗅探域名，所以连接一建立就发几个不是 TLS 的字节，让嗅探马上结束、按 IP 匹配
（真实的 HTTPS 连接会发出带域名的握手，按嗅探到的域名匹配——这里量的是按 IP 匹配的那条路）。

用法（仓库根目录，先 source env.sh）：
  python3 -I handoff/notes/r22_draft4/udp_design/rule_scan_timing.py <仓库根> <mihomo> <geodata> <旧 core> <新 core> [轮数 6] [每轮样本 20]
只打印结果；没有“通过 / 不通过”，退出码 0 表示量完了。量的是这台 Linux 云端机器，不是手机。
"""
import json, os, shutil, socket, statistics, struct, subprocess, sys, tempfile, time, urllib.request
from datetime import datetime, timezone

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4/udp_design"))
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402
from udp_guard_probe import nodes  # noqa: E402

TARGETS = [("probe.local", 443, "局域网后缀"), ("www.nju.edu.cn", 443, "国内域名"),
           ("202.38.64.1", 443, "国内 IP"), ("203.0.113.10", 443, "境外 IP（文档专用）")]
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def go_time_ns(s):
    """Go 的 RFC3339Nano（例如 2026-12-08T17:50:01.123456789Z 或 +08:00 结尾）→ 纳秒整数。"""
    if s.startswith("0001-01-01"):
        return 0
    main, frac, tz = s, "", ""
    if s.endswith("Z"):
        main, tz = s[:-1], "+00:00"
    else:
        main, tz = s[:-6], s[-6:]
    if "." in main:
        main, frac = main.split(".")
    base = datetime.fromisoformat(main + tz)
    return int(base.timestamp()) * 1_000_000_000 + int((frac + "000000000")[:9])


def probe_conf(orig, home, closed, dns_addr, port, ctl):
    conf = dict(orig)
    with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
        yaml.safe_dump(nodes(closed), f, allow_unicode=True)
    provs = {}
    for n, p in orig["proxy-providers"].items():
        q = {k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check")}
        q.update({"type": "file", "path": "./nodes.yaml"})
        provs[n] = q
    conf["proxy-providers"] = provs
    dns = dict(orig["dns"])
    for k in ("nameserver", "default-nameserver", "fallback", "proxy-server-nameserver", "direct-nameserver"):
        if k in dns:
            dns[k] = [dns_addr]
    if "nameserver-policy" in dns:
        dns["nameserver-policy"] = {k: [dns_addr] for k in dns["nameserver-policy"]}
    dns.pop("listen", None)
    conf["dns"] = dns
    groups = []
    for g in orig["proxy-groups"]:
        g = dict(g)
        if "proxies" in g:
            g["proxies"] = ["REJECT" if x == "DIRECT" else x for x in g["proxies"]]
        groups.append(g)
    conf["proxy-groups"] = groups
    rules = []
    for r in orig["rules"]:
        parts = r.split(",")
        if parts[-1] == "no-resolve" and parts[-2] == "DIRECT":
            parts[-2] = "REJECT"
        elif parts[-1] == "DIRECT":
            parts[-1] = "REJECT"
        rules.append(",".join(parts))
    conf["rules"] = rules
    conf.update({"mixed-port": port, "allow-lan": False, "bind-address": "127.0.0.1", "log-level": "warning",
                 "external-controller": f"127.0.0.1:{ctl}", "geo-auto-update": False, "find-process-mode": "off",
                 "profile": {"store-selected": False, "store-fake-ip": False}})
    conf.pop("tun", None)
    return conf


def get_rules(ctl):
    return json.load(OPENER.open(f"http://127.0.0.1:{ctl}/rules", timeout=10))["rules"]


def socks_connect(port, host, dport):
    s = socket.create_connection(("127.0.0.1", port), timeout=5)
    s.sendall(b"\x05\x01\x00")
    s.recv(2)
    try:
        socket.inet_aton(host)
        addr = b"\x01" + socket.inet_aton(host)
    except OSError:
        addr = b"\x03" + bytes([len(host)]) + host.encode()
    # 紧接着发几个不是 TLS 的字节：配置开了 sniffer 的 parse-pure-ip，目标是 IP、端口 443 时内核先等客户端的 TLS 握手来嗅探域名，
    # 什么都不发就会等到嗅探超时（第一次试跑时 IP 目标的宽口径因此多了约 1 秒）。真实的浏览器会马上发握手；
    # 这里发的字节认不出是 TLS，嗅探立刻结束、按 IP 匹配，规则扫描本身不受影响
    s.sendall(b"\x05\x01\x00" + addr + struct.pack(">H", dport) + b"probe-not-tls\r\n")
    return s


def one_sample(port, ctl, prev, host, dport):
    t0 = time.time_ns()
    s = socks_connect(port, host, dport)
    try:
        deadline = time.time() + 5
        while time.time() < deadline:
            rules = get_rules(ctl)
            hits = [i for i, r in enumerate(rules) if r["extra"]["hitCount"] != prev[i][0]]
            if hits:
                # GET /rules 是按顺序把两千条规则的计数一条条抄出来的；内核正在比对这个连接的时候去读，可能第一条抄到的是比对之前的值、
                # 命中那条抄到的是命中以后的值（2026-12-08 第一次量完整版，第 6 轮遇到一次，报“第一条的未命中计数不是 +1”）。
                # 看到命中以后隔 50 毫秒再读一遍、用这一遍（这时这个连接早已比对完，只有它一个连接）
                time.sleep(0.05)
                rules = get_rules(ctl)
                hits = [i for i, r in enumerate(rules) if r["extra"]["hitCount"] != prev[i][0]]
                break
            time.sleep(0.01)
        else:
            raise RuntimeError(f"{host}：5 秒内没有规则命中")
    finally:
        s.close()
    if len(hits) != 1:
        raise RuntimeError(f"{host}：命中计数变了不止一条 {hits}")
    h = hits[0]
    ex = rules[h]["extra"]
    if ex["hitCount"] != prev[h][0] + 1:
        raise RuntimeError(f"{host}：命中计数不是 +1")
    first = rules[0]["extra"]
    scan = None
    if h > 0:
        if first["missCount"] != prev[0][1] + 1:
            raise RuntimeError(f"{host}：第一条的未命中计数不是 +1（{prev[0][1]} → {first['missCount']}）")
        for i in range(1, h):   # 中间每一条都正好多一次未命中
            if rules[i]["extra"]["missCount"] != prev[i][1] + 1:
                raise RuntimeError(f"{host}：第 {i} 条的未命中计数不是 +1")
        scan = go_time_ns(ex["hitAt"]) - go_time_ns(first["missAt"])
    wide = go_time_ns(ex["hitAt"]) - t0
    new_prev = [(r["extra"]["hitCount"], r["extra"]["missCount"]) for r in rules]
    return h, f"{rules[h]['type']},{rules[h]['payload']},{rules[h]['proxy']}", scan, wide, new_prev


def run_once(binary, geodata, orig, warm, samples):
    closed = crr.free_port_tcp_udp()
    stub = crr.DnsStub("timing", {})
    home = tempfile.mkdtemp(prefix="rule-timing-")
    try:
        stub.start()
        port, ctl = crr.free_port_tcp_udp(), crr.free_port()
        conf = probe_conf(orig, home, closed, f"127.0.0.1:{stub.port}", port, ctl)
        for src, dst in {"geosite.dat": "GeoSite.dat", "geoip.dat": "GeoIP.dat", "geoip.metadb": "geoip.metadb"}.items():
            if os.path.exists(os.path.join(geodata, src)):
                shutil.copy(os.path.join(geodata, src), os.path.join(home, dst))
        cfg = os.path.join(home, "probe.yaml")
        with open(cfg, "w", encoding="utf-8") as f:
            yaml.safe_dump(conf, f, allow_unicode=True, sort_keys=False, width=100000)
        logp = os.path.join(home, "log.txt")
        out = {}
        with open(logp, "w", encoding="utf-8") as log:
            proc = subprocess.Popen([binary, "-d", home, "-f", cfg], stdout=log, stderr=subprocess.STDOUT)
            try:
                if not crr.wait_port(port, proc) or not crr.wait_port(ctl, proc):
                    raise RuntimeError("mihomo 没有启动成功：" + crr._log_tail(logp))
                time.sleep(1.0)
                rules = get_rules(ctl)
                prev = [(r["extra"]["hitCount"], r["extra"]["missCount"]) for r in rules]
                for host, dport, _ in TARGETS:
                    res = []
                    for k in range(warm + samples):
                        h, rule, scan, wide, prev = one_sample(port, ctl, prev, host, dport)
                        if k >= warm:
                            res.append((h, rule, scan, wide))
                    out[host] = res
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()
        return len(rules), out
    finally:
        crr.close_stubs([stub])
        shutil.rmtree(home, ignore_errors=True)


def parse_only(binary, geodata, orig, times):
    """mihomo -t：只读配置、不启动。墙上时间和进程峰值内存（KiB）。"""
    closed = crr.free_port_tcp_udp()
    home = tempfile.mkdtemp(prefix="rule-parse-")
    res = []
    try:
        conf = probe_conf(orig, home, closed, "127.0.0.1:53", 7890, 9090)
        for src, dst in {"geosite.dat": "GeoSite.dat", "geoip.dat": "GeoIP.dat", "geoip.metadb": "geoip.metadb"}.items():
            if os.path.exists(os.path.join(geodata, src)):
                shutil.copy(os.path.join(geodata, src), os.path.join(home, dst))
        cfg = os.path.join(home, "probe.yaml")
        with open(cfg, "w", encoding="utf-8") as f:
            yaml.safe_dump(conf, f, allow_unicode=True, sort_keys=False, width=100000)
        for _ in range(times):
            t0 = time.perf_counter()
            p = subprocess.Popen([binary, "-t", "-d", home, "-f", cfg], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _, status, ru = os.wait4(p.pid, 0)
            dt = (time.perf_counter() - t0) * 1000
            p.returncode = os.waitstatus_to_exitcode(status)
            if p.returncode != 0:
                raise RuntimeError(f"mihomo -t 失败，退出码 {p.returncode}")
            res.append((dt, ru.ru_maxrss))
        return res
    finally:
        shutil.rmtree(home, ignore_errors=True)


def pct(xs, q):
    xs = sorted(xs)
    return xs[max(0, min(len(xs) - 1, int(round(q * len(xs) + 0.5)) - 1))]


def main():
    binary, geodata, old_p, new_p = sys.argv[2:6]
    rounds = int(sys.argv[6]) if len(sys.argv) > 6 else 6
    samples = int(sys.argv[7]) if len(sys.argv) > 7 else 20
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    confs = {}
    for label, p in (("旧", old_p), ("新", new_p)):
        c = yaml.safe_load(open(p, encoding="utf-8"))
        guards = sum(1 for r in c["rules"] if r.startswith("AND,((NETWORK,UDP),"))
        print(f"{label}：{os.path.relpath(p, ROOT) if p.startswith(ROOT) else os.path.basename(os.path.dirname(os.path.dirname(os.path.dirname(p))))+'/…/'+os.path.basename(p)}，规则 {len(c['rules'])} 条（其中 UDP 拒绝 {guards} 条）")
        confs[label] = c
    print(f"每轮每个目标先暖 3 次、再记 {samples} 次；{rounds} 轮，新旧交替启动。单位：微秒（1000 微秒 = 1 毫秒）\n", flush=True)
    data = {(lab, h): [] for lab in confs for h, _, _ in TARGETS}
    hitrule = {}
    for r in range(rounds):
        order = ("旧", "新") if r % 2 == 0 else ("新", "旧")
        for lab in order:
            n, out = run_once(binary, geodata, confs[lab], 3, samples)
            for host, res in out.items():
                data[(lab, host)] += res
                hitrule.setdefault((lab, host), set()).update((h, rule) for h, rule, _, _ in res)
        print(f"第 {r + 1} 轮量完（{'→'.join(order)}）", flush=True)
    print()
    print("| 目标 | 命中的规则（第几条，从 1 数） | 扫描耗时 旧：中位数 / P95 | 新：中位数 / P95 | 中位数差 | 宽口径 旧：中位数 / P95 | 新：中位数 / P95 |")
    print("|---|---|---:|---:|---:|---:|---:|")
    for host, _, desc in TARGETS:
        cells = []
        for lab in ("旧", "新"):
            hs = sorted(hitrule[(lab, host)])
            cells.append("、".join(f"{h + 1}（{rule}）" for h, rule in hs))
        rule_cell = f"旧 {cells[0]} → 新 {cells[1]}"
        so = [x[2] / 1000 for x in data[("旧", host)] if x[2] is not None]
        sn = [x[2] / 1000 for x in data[("新", host)] if x[2] is not None]
        wo = [x[3] / 1000 for x in data[("旧", host)]]
        wn = [x[3] / 1000 for x in data[("新", host)]]
        f = lambda xs: f"{statistics.median(xs):.1f} / {pct(xs, 0.95):.1f}" if xs else "—"  # noqa: E731
        diff = f"{statistics.median(sn) - statistics.median(so):+.1f}" if so and sn else "—"
        print(f"| {desc} `{host}` | {rule_cell} | {f(so)} | {f(sn)} | {diff} | {f(wo)} | {f(wn)} |")
        print(f"|  | 样本数 旧 {len(wo)}、新 {len(wn)}；扫描耗时最大 旧 {max(so) if so else 0:.1f}、新 {max(sn) if sn else 0:.1f} |  |  |  |  |  |")
    print()
    times = max(4, rounds)
    pr = {lab: [] for lab in confs}
    for r in range(times):
        for lab in (("旧", "新") if r % 2 == 0 else ("新", "旧")):
            pr[lab] += parse_only(binary, geodata, confs[lab], 1)
    for lab in ("旧", "新"):
        ms = [x[0] for x in pr[lab]]
        kb = [x[1] for x in pr[lab]]
        print(f"mihomo -t（只读配置），{lab}：{times} 次，耗时中位数 {statistics.median(ms):.1f} ms（最小 {min(ms):.1f}、最大 {max(ms):.1f}），"
              f"进程峰值内存中位数 {statistics.median(kb):.0f} KiB")
    print("\n量完了（这台 Linux 云端机器上的数，不是手机；只量了 TCP 选出口这一段，不含 DNS、连接节点、下载）。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
