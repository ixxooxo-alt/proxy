#!/usr/bin/env python3
"""一次性核对（2026-12-08）：GPT 对问题包的回答里建议的 mihomo UDP 写法，按它的文字描述在这里自己重写，用官方 mihomo 实测。
（没有运行、也没有照抄它附带的脚本；外来代码只读不跑。）

建议的写法（回答 3-1）：
  规则：原来的平铺规则顺序不变；连续指向同一个组的规则为一段，段后加一条
        AND,((NETWORK,UDP),(OR,((条件1),(条件2),…))),REJECT（一段只有一条时不用 OR）；
        出口是内置 DIRECT / REJECT 的不加；MATCH 不加（原来最后的 MATCH,REJECT 兜住）；
        要解析 IP 的条件（IP 类规则没写 no-resolve、GEOIP）单独成段；Claude、Telegram 每条一段；其余一段最多 16 条。
  订阅：去掉无条件的 override.udp；可选 override-expr 只给 ss / vmess / vless / trojan 里“没写 udp 这个键”的节点补 udp: true。

核对的事：
  1. 规则条数（回答说简易版 1050 → 1201、完整版 1049 → 1199）；
  2. 订阅里有 HTTP、SSH、Snell（不写版本、写 2）、SS（不写 udp / 写 false）、VMess、Trojan、SOCKS5 时，整份订阅读不读得进来，每个节点算不算能转发 UDP；
  3. 组选到不能转发 UDP 的节点时，UDP 是被这一段的守卫拒绝（日志里看得到具体条件），还是从别的组出去 / 直连；TCP 仍走原规则。

用法（仓库根目录，先 source env.sh）：
  python3 -I handoff/notes/r22_draft4/udp_design/udp_guard_probe.py <仓库根> <mihomo> <geodata> <简易版 core> <完整版 core>
"""
import json, os, re, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request, uuid

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4/udp_design"))
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402
import udp_fallthrough_probe as up  # noqa: E402
from udp_layout_probe import tcp_once  # noqa: E402

BUILTIN = {"DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE"}
KEY_GROUPS = {"Claude", "Telegram"}
IP_TYPES = {"IP-CIDR", "IP-CIDR6", "IP-SUFFIX", "IP-ASN", "GEOIP"}
ALLOWLIST = '(select((.type == "ss" or .type == "vmess" or .type == "vless" or .type == "trojan") and (has("udp") | not)) | .udp) = true'
TARGETS = ["claude.ai", "91.108.4.1", "www.google.com", "203.0.113.10", "www.baidu.com"]


def split_rule(r):
    parts = r.split(",")
    if parts[0] == "MATCH":
        return parts[0], None, parts[1], False
    nr = parts[-1] == "no-resolve"
    target = parts[-2] if nr else parts[-1]
    cond = ",".join(parts[:2] + (["no-resolve"] if nr else []))
    assert len(parts) == (4 if nr else 3), r
    return parts[0], cond, target, nr


def guard_layout(rules, cap=16):
    out, seg, seg_target = [], [], None

    def flush():
        nonlocal seg, seg_target
        if seg:
            conds = seg if len(seg) == 1 else ["OR,(" + ",".join(f"({c})" for c in seg) + ")"]
            out.append(f"AND,((NETWORK,UDP),({conds[0]})),REJECT")
        seg, seg_target = [], None

    for r in rules:
        typ, cond, target, nr = split_rule(r)
        if typ == "MATCH" or target in BUILTIN:
            flush()
            out.append(r)
            continue
        solo = target in KEY_GROUPS or (typ in IP_TYPES and not nr)
        if seg and (target != seg_target or solo or len(seg) >= cap):
            flush()
        out.append(r)
        seg.append(cond)
        seg_target = target
        if solo:
            flush()
    flush()
    return out


def nodes(closed):
    u = lambda: str(uuid.uuid4())  # noqa: E731
    return {"proxies": [
        {"name": "日本 01", "type": "http", "server": "127.0.0.1", "port": closed},
        {"name": "日本 02", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm", "password": "probe"},
        {"name": "日本 03", "type": "ssh", "server": "127.0.0.1", "port": closed, "username": "u", "password": "p"},
        {"name": "日本 04", "type": "snell", "server": "127.0.0.1", "port": closed, "psk": "probe"},
        {"name": "日本 05", "type": "snell", "server": "127.0.0.1", "port": closed, "psk": "probe", "version": 2},
        {"name": "日本 06", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm", "password": "probe", "udp": False},
        {"name": "日本 07", "type": "vmess", "server": "127.0.0.1", "port": closed, "uuid": u(), "alterId": 0, "cipher": "auto"},
        {"name": "日本 08", "type": "trojan", "server": "127.0.0.1", "port": closed, "password": "probe", "sni": "probe.invalid"},
        {"name": "美国 01", "type": "socks5", "server": "127.0.0.1", "port": closed, "udp": True},
    ]}


def run(binary, geodata, orig, provider_mode, switch):
    closed = crr.free_port_tcp_udp()
    stub = crr.DnsStub("probe", {})
    home = tempfile.mkdtemp(prefix="guard-probe-")
    try:
        with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(nodes(closed), f, allow_unicode=True)
        conf = dict(orig)
        provs = {}
        for n, p in orig["proxy-providers"].items():
            q = {k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check", "override")}
            q.update({"type": "file", "path": "./nodes.yaml"})
            if provider_mode == "allowlist":
                q["override"] = {"override-expr": [ALLOWLIST]}
            provs[n] = q
        conf["proxy-providers"] = provs
        conf["rules"] = guard_layout(orig["rules"])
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


def main():
    binary, geodata, simple, full = sys.argv[2:6]
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    s = yaml.safe_load(open(simple, encoding="utf-8"))
    f = yaml.safe_load(open(full, encoding="utf-8"))
    for label, c in (("简易版", s), ("完整版", f)):
        g = guard_layout(c["rules"])
        assert [r for r in g if not r.startswith("AND,((NETWORK,UDP),")] == c["rules"], "原规则的顺序变了"
        print(f"{label}：规则 {len(c['rules'])} → {len(g)} 条（守卫 {len(g) - len(c['rules'])} 条）")
    print("\n简易版守卫举例：")
    for r in guard_layout(s["rules"]):
        if r.startswith("AND") and ("claude.ai" in r or "91.108" in r or "GEOIP" in r):
            print("  " + r[:160])
    scenarios = [
        ("Claude→日本→日本 01（HTTP）；Telegram→日本；国外默认→美国", [("日本", "日本 01"), ("Telegram", "日本"), ("国外默认", "美国")]),
        ("日本→日本 02（SS 没写 udp）；国外默认→日本", [("日本", "日本 02"), ("国外默认", "日本")]),
        ("日本→日本 06（SS 写了 udp: false）", [("日本", "日本 06"), ("国外默认", "美国")]),
        ("日本→日本 04（Snell 没写版本）", [("日本", "日本 04"), ("国外默认", "美国")]),
        ("日本→日本 07（VMess 没写 udp）", [("日本", "日本 07"), ("国外默认", "美国")]),
    ]
    for mode in ("none", "allowlist"):
        for label, switch in scenarios:
            print(f"\n== 订阅：{'不写 override' if mode == 'none' else 'override-expr 白名单补缺'}｜{label}", flush=True)
            res = run(binary, geodata, s, mode, switch)
            if label.startswith("Claude"):
                print(f"  规则条数：{res['rules']}；订阅读进来的节点（类型，算不算能转发 UDP）：")
                for k, v in res["members"].items():
                    print(f"    {k}：{v}")
                print(f"  订阅的错误：{res['errors'] or '无'}")
            for host in TARGETS:
                print(f"  {host:16} UDP：{'；'.join(res[(host, 'UDP')])}")
                print(f"  {'':16} TCP：{'；'.join(res[(host, 'TCP')])}")


if __name__ == "__main__":
    main()
