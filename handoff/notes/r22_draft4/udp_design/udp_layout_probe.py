#!/usr/bin/env python3
"""一次性核对（2026-12-08）：mihomo 简易版几种 UDP 写法，在官方 v1.19.31 上实际怎么走。

  flat  ：我们第四份送审稿的写法（订阅 override.udp=true；平铺规则，最后 MATCH,国外默认 再接 MATCH,REJECT）
  sub   ：把同一份平铺规则（去掉最后的 MATCH,REJECT）放进 sub-rules 的一张表，外层只有
          SUB-RULE,(NETWORK,TCP) / SUB-RULE,(NETWORK,UDP) / MATCH,REJECT（GPT 重写版的写法），订阅照留 override.udp
  astra ：GPT 重写版自己的产物原样（sub-rules，订阅上没有 override.udp）
  and   ：平铺规则不变，每条交给代理组的规则后面紧跟一条 AND,((NETWORK,UDP),(同一条件)),REJECT，订阅照留 override.udp
第一次跑的是 flat / sub / astra（日志 udp-layouts-1-flat-sub-astra.log），第二次把 main() 里的 astra 换成 and
（日志 udp-layouts-2-flat-sub-and.log；这个文件就是第二次的样子）。最后一个参数在第二次运行时没有用到。

节点（本机空端口，拨号必失败，只看日志里交给了谁）：
  日本 01：HTTP 节点（mihomo 写死不能转发 UDP，override 管不了）
  日本 02：SS 节点，没写 udp（协议能转发 UDP，靠 override 才算能）
  美国 01：SOCKS5，udp: true
用法（仓库根目录）：python3 -I handoff/notes/r22_draft4/udp_design/udp_layout_probe.py <仓库根> <mihomo> <geodata> <我们的简易版 core 配置> <GPT 的简易版 core 配置>
"""
import os, re, shutil, socket, struct, subprocess, sys, tempfile, time, urllib.parse

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4"))
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402
import udp_fallthrough_probe as up  # noqa: E402

TARGETS = ["claude.ai", "91.108.4.1", "www.google.com", "203.0.113.10", "www.baidu.com"]


def tcp_once(port, host, dport=443):
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=5) as c:
            c.settimeout(5)
            c.sendall(b"\x05\x01\x00"); c.recv(2)
            try:
                addr = b"\x01" + socket.inet_aton(host)
            except OSError:
                addr = b"\x03" + bytes([len(host)]) + host.encode()
            c.sendall(b"\x05\x01\x00" + addr + struct.pack("!H", dport))
            try:
                c.recv(64)
            except OSError:
                pass
    except OSError:
        pass
    time.sleep(0.3)


def run(binary, geodata, orig, layout, switch):
    closed = crr.free_port_tcp_udp()
    stub = crr.DnsStub("probe", {})
    home = tempfile.mkdtemp(prefix="subrule-probe-")
    try:
        nodes = {"proxies": [
            {"name": "日本 01", "type": "http", "server": "127.0.0.1", "port": closed},
            {"name": "日本 02", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm", "password": "probe"},
            {"name": "美国 01", "type": "socks5", "server": "127.0.0.1", "port": closed, "udp": True},
        ]}
        with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
            yaml.safe_dump(nodes, f, allow_unicode=True)
        conf = dict(orig)
        conf["proxy-providers"] = {n: {**{k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check")},
                                       "type": "file", "path": "./nodes.yaml"} for n, p in orig["proxy-providers"].items()}
        if layout == "sub":
            flat = list(orig["rules"])
            assert flat[-2:] == ["MATCH,国外默认", "MATCH,REJECT"], flat[-2:]
            conf["sub-rules"] = {"业务分流": flat[:-1]}
            conf["rules"] = ["SUB-RULE,(NETWORK,TCP),业务分流", "SUB-RULE,(NETWORK,UDP),业务分流", "MATCH,REJECT"]
        if layout == "and":
            flat = list(orig["rules"]); out = []
            for r in flat:
                out.append(r)
                parts = r.split(",")
                if parts[0] == "MATCH" or parts[2] in ("DIRECT", "REJECT"):
                    continue
                cond = ",".join([parts[0], parts[1]] + parts[3:])
                out.append(f"AND,((NETWORK,UDP),({cond})),REJECT")
            conf["rules"] = out
            print(f"  （AND 写法：规则 {len(flat)} → {len(out)} 条）")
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
        with open(logp, "w", encoding="utf-8") as log:
            proc = subprocess.Popen([binary, "-d", home, "-f", cfg], stdout=log, stderr=subprocess.STDOUT)
            try:
                if not crr.wait_port(port, proc) or not crr.wait_port(ctl, proc):
                    raise RuntimeError("mihomo 没有启动成功：" + crr._log_tail(logp))
                time.sleep(1.0)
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
        out = {}
        for host in TARGETS:
            for net in ("UDP", "TCP"):
                res = []
                for line in text.splitlines():
                    if f"--> {host}:443 " not in line or f"[{net}]" not in line:
                        continue
                    m = re.search(r"--> \S+ (match .+? using .+?|doesn't match any rule using .+?)\"?\s*$", line)
                    if m:
                        res.append(m.group(1))
                    elif "error" in line:
                        m2 = re.search(rf"\[{net}\] dial (\S+) .*--> \S+ error", line)
                        res.append("交给 " + (m2.group(1) if m2 else "?") + "（拨号失败是预期的）")
                out[(host, net)] = list(dict.fromkeys(res)) or ["日志里没有"]
        out["skipped"] = sorted(set(re.findall(r'msg="(\S+) UDP is not supported', text)))
        return out
    finally:
        shutil.rmtree(home, ignore_errors=True)
        crr.close_stubs([stub])


def main():
    binary, geodata, ours, astra = sys.argv[2:6]
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    o = yaml.safe_load(open(ours, encoding="utf-8"))
    a = yaml.safe_load(open(astra, encoding="utf-8"))
    scenarios = [
        ("Claude→日本→日本 01(HTTP)，Telegram→日本，国外默认→美国", [("日本", "日本 01"), ("国外默认", "美国"), ("Telegram", "日本")]),
        ("日本→日本 02(SS 未写 udp)，国外默认→日本", [("日本", "日本 02"), ("国外默认", "日本")]),
    ]
    for label, switch in scenarios:
        for name, conf, layout in (("flat（第四份送审稿）", o, "flat"), ("sub + override", o, "sub"), ("逐条 AND 拒绝 + override", o, "and")):
            print(f"\n== {label}｜{name}", flush=True)
            res = run(binary, geodata, conf, layout, switch)
            for host in TARGETS:
                print(f"  {host:16} UDP：{'；'.join(res[(host, 'UDP')])}")
                print(f"  {'':16} TCP：{'；'.join(res[(host, 'TCP')])}")
            print(f"  跳过记录：{res['skipped']}")


if __name__ == "__main__":
    main()
