#!/usr/bin/env python3
"""一次性核对（2026-12-08）：使用者选定 mihomo 的 UDP 写法（12-08，“拒绝规则按二来”“按你的第二个常见协议补上”）以后，
直接拿生成出来的 dist/mihomo/*-core.yaml 在官方 mihomo 上实测：规则、组、订阅的 override 原样不改。

和 udp_guard_probe.py 的区别：那一份是按 GPT 的分段守卫自己拼规则；这一份不拼，规则和 override-expr 都是生成器写的。
改了的（第 32 轮 R12：以前只写了前三样，笼统说“原样”）：订阅换成本机文件（节点是连不上的假节点）、DNS 换成本机假 DNS、
端口换成空闲端口、去掉 tun、日志改成 debug、只监听本机、关掉 GEO 自动更新和查进程、不存选择。
“32 项”是 2 份配置（简易版、完整版）× 16 个指定的格子，不是 32 种网络环境；没指定期望的格子只打印、不判。

判据（第 32 轮 R12 改严）：指定了期望的格子，日志里必须有这个主机这种连接的记录，而且每一条记录都要含期望的片段——
以前只要有一条含就算过，同一格里同时有一条冲突的记录（例如一条被守卫拒绝、一条交给了别的组）也算过。
“交给某组（拨号失败是预期的）”和“match … using 某组[节点]”是两种不同的记录：前者是交给了这个组、节点连不上，
后者是规则命中、连上了（这里的节点都连不上，所以只在 UDP 由内核自己处理时出现）。期望写的是哪一种就只认哪一种。
r22_draft4/logs/udp-dist-probe.log 是改判据以前跑的；改了以后重跑的日志在 r22_draft5/logs/udp-dist-probe.log。
2026-12-17 按使用者 12-16 选的“乙”改期望（docs/00 2026-12-16 一节）：订阅上不再写 override，没写 udp 的 SS（日本 02）、
VMess（日本 07）、Trojan（日本 08）不再被补上 udp，内核算它们不能转发 UDP，所以这几格的 UDP 改为期望被守卫或 MATCH,REJECT 拒绝。
下面第 1、3 条里“白名单补上”是 12-08 到 12-16 的写法，留作记录。改期望以前在乙上跑的日志：r23_design/yi/udp_dist_probe-yi.log。

核对的事：
  1. 订阅里有 HTTP、SSH、Snell（不写版本、写 2）、SS（不写 udp / 写 false）、VMess、Trojan、SOCKS5 时，整份订阅读得进来，
     白名单只给 ss / vmess / vless / trojan 里没写 udp 的节点补上 udp: true；
  2. 组选到不能转发 UDP 的节点时，UDP 被紧跟在原规则后面的那条守卫拒绝（日志里看得到具体条件），不从别的组出去、不直连；
     TCP 仍走原规则；
  3. 组选到能转发 UDP 的节点时，UDP 走原规则（守卫不起作用）。

用法（仓库根目录，先 source env.sh）：
  python3 -I handoff/notes/r22_draft4/udp_design/udp_dist_probe.py <仓库根> <mihomo> <geodata> <简易版 core> <完整版 core>
发现不符合预期的，最后一行打印“有不符合预期的结果”，退出码 1。
"""
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4/udp_design"))
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402
import udp_fallthrough_probe as up  # noqa: E402
from udp_layout_probe import tcp_once  # noqa: E402
from udp_guard_probe import nodes  # noqa: E402

GUARD_CLAUDE = "match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT"
TARGETS = ["claude.ai", "91.108.4.1", "www.google.com", "203.0.113.10", "www.baidu.com"]


def run(binary, geodata, orig, switch):
    closed = crr.free_port_tcp_udp()
    stub = crr.DnsStub("probe", {})
    home = tempfile.mkdtemp(prefix="dist-probe-")
    try:
        with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(nodes(closed), f, allow_unicode=True)
        conf = dict(orig)
        provs = {}
        for n, p in orig["proxy-providers"].items():
            q = {k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check")}
            q.update({"type": "file", "path": "./nodes.yaml"})   # override 原样保留
            provs[n] = q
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
        members = {}
        with open(logp, "w", encoding="utf-8") as log:
            proc = subprocess.Popen([binary, "-d", home, "-f", cfg], stdout=log, stderr=subprocess.STDOUT)
            try:
                if not crr.wait_port(port, proc) or not crr.wait_port(ctl, proc):
                    raise RuntimeError("mihomo 没有启动成功：" + crr._log_tail(logp))
                time.sleep(1.0)
                op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
                provs_json = json.load(op.open(f"http://127.0.0.1:{ctl}/providers/proxies"))["providers"]
                for pname in orig["proxy-providers"]:
                    for p in provs_json.get(pname, {}).get("proxies", []):
                        members[p["name"]] = (p.get("type"), p.get("udp"))
                for group, member in switch:
                    up.api(ctl, "PUT", "/proxies/" + urllib.parse.quote(group), {"name": member})
                for host in TARGETS:
                    up.udp_once(port, host, wait=0.8)
                    tcp_once(port, host)
                time.sleep(1.0)
            finally:
                proc.terminate()
                try:
                    proc.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    proc.kill(); proc.wait()
        crr.close_stubs([stub])
        text = open(logp, encoding="utf-8", errors="replace").read()
        out = {"members": members, "rules": len(conf["rules"]),
               "errors": [l.strip()[-160:] for l in text.splitlines() if "level=error" in l and "initial" in l][:2]}
        for host in TARGETS:
            for net in ("UDP", "TCP"):
                res = []
                for line in text.splitlines():
                    if f"--> {host}:443 " not in line or f"[{net}]" not in line:
                        continue
                    m = re.search(r"--> \S+ (match .+? using .+?|doesn't match any rule using .+?)\"?\s*$", line)
                    if m:
                        res.append(m.group(1)[:200])
                    elif "error" in line:
                        m2 = re.search(rf"\[{net}\] dial (\S+) .*--> \S+ error", line)
                        res.append("交给 " + (m2.group(1) if m2 else "?") + "（拨号失败是预期的）")
                out[(host, net)] = list(dict.fromkeys(res)) or ["日志里没有"]
        return out
    finally:
        shutil.rmtree(home, ignore_errors=True)
        crr.close_stubs([stub])


def region(full, name, node):
    """把“日本”这一类地区组切到某个节点：完整版先切到“日本·手动”再切节点。"""
    return [(name, f"{name}·手动"), (f"{name}·手动", node)] if full else [(name, node)]


def main():
    binary, geodata, simple, full = sys.argv[2:6]
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    bad = []
    for label, path, is_full in (("简易版", simple, False), ("完整版", full, True)):
        c = yaml.safe_load(open(path, encoding="utf-8"))
        guards = sum(1 for r in c["rules"] if r.startswith("AND,((NETWORK,UDP),"))
        print(f"\n######## {label}：{path}（规则 {len(c['rules'])} 条，其中守卫 {guards} 条）")
        print(f"订阅的 override：{json.dumps(next(iter(c['proxy-providers'].values())).get('override'), ensure_ascii=False)}")
        R = lambda n, node: region(is_full, n, node)  # noqa: E731
        scenarios = [
            # (说明, 切换, 期望：{(主机, 网络): 日志里要出现的片段})
            ("Claude→日本→日本 01（HTTP）；Telegram→日本；国外默认→美国→美国 01（SOCKS5 udp: true）",
             R("日本", "日本 01") + [("Telegram", "日本"), ("国外默认", "美国")] + R("美国", "美国 01"),
             {("claude.ai", "UDP"): GUARD_CLAUDE, ("claude.ai", "TCP"): "交给 Claude",
              ("91.108.4.1", "UDP"): "(IPCIDR,91.108.4.0/22))) using REJECT", ("91.108.4.1", "TCP"): "交给 Telegram",
              ("www.google.com", "UDP"): "交给 Google",
              ("203.0.113.10", "UDP"): "交给 国外默认",
              ("www.baidu.com", "UDP"): "using 国内直连[DIRECT]"}),
            ("日本→日本 02（SS 没写 udp；乙以后不再补，算不能转发 UDP）；国外默认→日本",
             R("日本", "日本 02") + [("国外默认", "日本")],
             {("claude.ai", "UDP"): GUARD_CLAUDE,
              ("203.0.113.10", "UDP"): "match Match using REJECT"}),
            ("日本→日本 06（SS 写了 udp: false）；国外默认→日本",
             R("日本", "日本 06") + [("国外默认", "日本")],
             {("claude.ai", "UDP"): GUARD_CLAUDE, ("claude.ai", "TCP"): "交给 Claude",
              ("203.0.113.10", "UDP"): "match Match using REJECT", ("203.0.113.10", "TCP"): "交给 国外默认"}),
            ("日本→日本 04（Snell 没写版本）",
             R("日本", "日本 04"),
             {("claude.ai", "UDP"): GUARD_CLAUDE, ("claude.ai", "TCP"): "交给 Claude"}),
            ("日本→日本 07（VMess 没写 udp；乙以后不再补，算不能转发 UDP）",
             R("日本", "日本 07"),
             {("claude.ai", "UDP"): GUARD_CLAUDE}),
        ]
        for title, switch, expect in scenarios:
            print(f"\n== {label}｜{title}", flush=True)
            res = run(binary, geodata, c, switch)
            if title.startswith("Claude"):
                print("  订阅读进来的节点（类型，算不算能转发 UDP）：")
                for k, v in res["members"].items():
                    print(f"    {k}：{v}")
                print(f"  订阅的错误：{res['errors'] or '无'}")
                # 乙（2026-12-16）以后不再补 udp：只有订阅里写了 udp: true 的 SOCKS5（美国 01）算能转发
                want = {"日本 01": False, "日本 02": False, "日本 03": False, "日本 04": False, "日本 05": False,
                        "日本 06": False, "日本 07": False, "日本 08": False, "美国 01": True}
                got = {k: v[1] for k, v in res["members"].items()}
                if got != want or res["errors"]:
                    bad.append(f"{label}：订阅读进来的节点不符合预期 {got}")
            for host in TARGETS:
                for net in ("UDP", "TCP"):
                    shown = "；".join(res[(host, net)])
                    exp = expect.get((host, net))
                    mark = ""
                    if exp is not None:
                        recs = res[(host, net)]
                        ok = recs != ["日志里没有"] and all(exp in r for r in recs)
                        mark = "  ✓" if ok else f"  ✗ 期望每条记录都含：{exp}"
                        if not ok:
                            bad.append(f"{label}｜{title}｜{host} {net}")
                    print(f"  {host if net == 'UDP' else '':16} {net}：{shown}{mark}")
    print()
    if bad:
        print("有不符合预期的结果：")
        for b in bad:
            print("  " + b)
        print("有不符合预期的结果")
        return 1
    print("全部符合预期。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
