#!/usr/bin/env python3
"""FlClash 0.9.5 自带内核（FlClashCore）上的两项检查（2026-12-14）。只在 127.0.0.1，不碰真实网络。
  1. 读不读得懂：dist/mihomo/mihomo-jiakuan-profile.yaml 原样交给它，config.setup 有没有回 config_rejected。
     订阅是占位链接、机器也连不上外网，订阅下载失败是预期的；这里只看配置本身能不能读懂。
  2. 读不懂时会不会直连（审核第 1 轮 X2）：给它一份坏配置（组里写了不存在的节点）。
     按 FlClash v0.9.5 core/config.go applyConfig，它会换成内置的默认配置继续跑、回 config_rejected；
     默认配置没有节点、没有规则，mihomo 一条规则都没命中时走 DIRECT（tunnel/tunnel.go match）。
     App 的端口、TUN 设置是另外用 config.update 补上去的（core/protocol.go UpdateParams），这里补一个端口，
     经它请求本机的“源站”，看源站收没收到。App 收到 config_rejected 以后会不会这样补、VPN 还开不开着，这里不验证
     （App 那边 lib/providers/actions/setup.dart 收到 config_rejected 会把内核的报错当消息抛出来）。
驱动方式见 flcore.py 的说明（按 FlClash v0.9.5 core/ 源码写）。
用法（在仓库根目录，要 root 和 unshare）：
  FLCLASH_CORE_BIN=<FlClashCore> python3 -I handoff/notes/r23_design/flclash_live/core_checks.py read <新的空目录>
  FLCLASH_CORE_BIN=<FlClashCore> python3 -I handoff/notes/r23_design/flclash_live/core_checks.py x2 <新的空目录> <端口>
结果打印成 JSON；符合预期退出码 0，不符合 1，隔离没做成 2（这时不跑内核）。
2026-12-15 家宽版审核第 3 轮 §6.2 以后：
  - 两项分开跑（以前一条命令两项一起跑，“只读一遍公开稿”也会起本机的源站）：read 只做 1，x2 只做 2；
  - 两项都先在新的网络命名空间里跑（unshare -n，只开 lo），开跑前证明连不出去：网卡只有 lo，经 TCP 连 1.1.1.1:443、
    经 UDP 发到 223.5.5.5:53 都失败，失败的原因记下来。公开稿原样带着地理数据自动更新、规则数据下载地址和
    REPLACE-ME.invalid 的订阅，以前只绑 127.0.0.1 只管监听、管不住它往外连；现在这些在命名空间里都出不去。
    这条证明只说“这次运行连不出去”，不说内核不会尝试往外连（日志里下载失败的行照实数一下）。
2026-12-14 家宽版审核第 2 轮 B05 以后，“符合预期”逐条核对（以前 1 只看没回错误，2 只看错误码和源站前后收到几次）：
  1：没回错误、没有“回退到默认配置”的日志；组数 = 文件里的组数 + 内置的 GLOBAL；几个关键的组和全部占位节点都在；
     内核规则表（rule.list）的条数 = 文件里 rules 的条数；
  2：回 config_rejected、有“回退到默认配置”的日志；跑着的策略正好是内置的那 7 个；内核规则表是空的；
     补端口之前请求连不上、源站没收到；补端口以后请求回 200、源站正好收到 1 个；日志里有这个请求“没命中规则、用 DIRECT”。
  这只是内核层的检查：App 收到 config_rejected 以后怎么做（报错、要不要补端口、VPN 开不开）不在这里。"""
import errno
import fcntl
import hashlib
import http.server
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
sys.path.insert(0, HERE)
import mh  # noqa: E402
import flcore  # noqa: E402
import yaml  # noqa: E402

KEY_GROUPS = ("国外默认", "Claude", "PayPal", "OpenAI", "境外DNS", "香港·手动", "香港·故障转移", "香港", "新加坡家宽", "台湾·无港")
BUILTIN = ["COMPATIBLE", "DIRECT", "GLOBAL", "PASS", "PASS-RULE", "REJECT", "REJECT-DROP"]


class Core:
    """最简单的驱动：只发调用、收回复（事件丢掉）。只跑几秒，不需要另起线程读事件。"""

    def __init__(self, home):
        self.home = home
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        srv.settimeout(30)
        self.out = open(os.path.join(home, "core.out"), "w")
        self.p = subprocess.Popen([flcore.core_bin(), str(srv.getsockname()[1])], cwd=home, stdout=self.out,
                                  stderr=subprocess.STDOUT, env={"HOME": home, "PATH": "/usr/bin:/bin", "LANG": "C.UTF-8"})
        self.c, _ = srv.accept()
        srv.close()
        self.c.settimeout(120)
        self.seq = 0

    def _read(self, n):
        buf = b""
        while len(buf) < n:
            chunk = self.c.recv(n - len(buf))
            if not chunk:
                raise EOFError("FlClashCore 断开了")
            buf += chunk
        return buf

    def call(self, method, arguments=None):
        self.seq += 1
        key = f"k{self.seq}"
        data = json.dumps({"id": key, "method": method, "arguments": arguments}).encode()
        self.c.sendall(struct.pack("<I", len(data)) + data)
        while True:
            msg = json.loads(self._read(struct.unpack("<I", self._read(4))[0]))
            if msg.get("id") == key:
                return msg

    def close(self):
        self.c.close()
        self.p.terminate()
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()
        self.out.close()

    def log_lines(self, word):
        with open(os.path.join(self.home, "core.out"), encoding="utf-8", errors="replace") as f:
            return [x.strip()[-220:] for x in f if word in x]


def accept(home):
    os.makedirs(home)
    src = os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml")
    shutil.copyfile(src, os.path.join(home, "config.yaml"))
    with open(src, encoding="utf-8") as f:
        conf = yaml.safe_load(f)
    want_groups = len(conf["proxy-groups"]) + 1
    want_rules = len(conf["rules"])
    placeholders = [p["name"] for p in conf.get("proxies") or []]
    mh.copy_geodata(home)
    core = Core(home)
    try:
        core.call("core.init", {"home-dir": home, "version": 0})
        t = time.time()
        r = core.call("config.setup", {"selected-map": {}, "options": {}})
        took = round(time.time() - t, 1)
        groups = (core.call("proxy.list").get("result") or {}).get("proxies") or {}
        rules = (core.call("rule.list").get("result") or {}).get("rules")
    finally:
        core.close()
    n_groups = sum(1 for v in groups.values() if v.get("type") in ("Selector", "Fallback", "URLTest", "LoadBalance", "Relay"))
    fallback = core.log_lines("falling back")[:2]
    missing = [g for g in KEY_GROUPS + tuple(placeholders) if g not in groups]
    res = {"配置": "dist/mihomo/mihomo-jiakuan-profile.yaml", "sha256": hashlib.sha256(open(src, "rb").read()).hexdigest(),
           "config.setup": r.get("error") or "读懂了（没有回错误）", "用时秒": took,
           "组数（含内置的 GLOBAL）/ 文件里的组数 + 1": [n_groups, want_groups],
           "关键的组、占位节点缺了的": missing,
           "内核规则表条数 / 文件里 rules 条数": [len(rules) if isinstance(rules, list) else rules, want_rules],
           "回退到默认配置的日志": fallback,
           "日志里往外连失败的行（unreachable）": len(core.log_lines("unreachable"))}
    res["ok"] = (not r.get("error") and not fallback and n_groups == want_groups and not missing
                 and isinstance(rules, list) and len(rules) == want_rules)
    return res


def rejected(home, port):
    os.makedirs(home)
    hits = []

    class Origin(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            hits.append(self.path)
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"origin")

        def log_message(self, *a):
            pass

    origin = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Origin)
    threading.Thread(target=origin.serve_forever, daemon=True).start()
    op = origin.server_address[1]
    with open(os.path.join(home, "config.yaml"), "w", encoding="utf-8") as f:
        f.write(f"mixed-port: {port}\nbind-address: 127.0.0.1\nmode: rule\n"
                "proxies:\n  - {name: 占位, type: http, server: 127.0.0.1, port: 1}\n"
                "proxy-groups:\n  - {name: G, type: select, proxies: [不存在的节点]}\nrules:\n  - MATCH,G\n")

    def get():
        try:
            s = socket.create_connection(("127.0.0.1", port), 5)
            s.settimeout(5)
            s.sendall(f"GET http://127.0.0.1:{op}/x HTTP/1.1\r\nHost: 127.0.0.1:{op}\r\nConnection: close\r\n\r\n".encode())
            buf = b""
            while True:
                x = s.recv(4096)
                if not x:
                    break
                buf += x
            s.close()
            return buf.decode(errors="replace").split("\r\n")[0]
        except OSError as e:
            return "连不上：" + type(e).__name__

    core = Core(home)
    try:
        core.call("core.init", {"home-dir": home, "version": 0})
        setup = core.call("config.setup", {"selected-map": {}, "options": {}})
        core.call("listener.start")
        time.sleep(0.5)
        before = get()
        hits_before = len(hits)
        core.call("config.update", {"mixed-port": port})
        time.sleep(0.5)
        after = get()
        groups = sorted(((core.call("proxy.list").get("result") or {}).get("proxies") or {}).keys())
        rules = (core.call("rule.list").get("result") or {}).get("rules")
    finally:
        core.close()
        origin.shutdown()
    err = setup.get("error") or {}
    fallback = core.log_lines("falling back")[:1]
    direct = core.log_lines("using DIRECT")[:2]
    res = {"config.setup": err or "没有回错误", "回退到默认配置的日志": fallback,
           "跑着的配置里的策略": groups, "内核规则表": rules, "补端口之前经配置里的端口请求": before, "源站收到（补端口之前）": hits_before,
           "补端口以后经代理请求": after, "源站收到（共）": len(hits), "直连的日志": direct}
    res["ok"] = (err.get("code") == "config_rejected" and bool(fallback) and groups == BUILTIN and rules == []
                 and before.startswith("连不上") and hits_before == 0 and " 200 " in after + " " and len(hits) == 1
                 and any(f"127.0.0.1:{op} doesn't match any rule using DIRECT" in x for x in direct))
    return res


def lo_up():
    """把新命名空间里的 lo 打开（这里没有 ip 命令，用 ioctl：SIOCGIFFLAGS 取标志、SIOCSIFFLAGS 加上 IFF_UP）"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        flags = struct.unpack("16sh", fcntl.ioctl(s, 0x8913, struct.pack("16sh", b"lo", 0)))[1]
        fcntl.ioctl(s, 0x8914, struct.pack("16sh", b"lo", flags | 1))
    finally:
        s.close()


def isolation_proof():
    """证明这次运行连不出去。返回（是否隔离好了, 记录）"""
    rec = {"网卡": sorted(n for _, n in socket.if_nameindex())}     # 本命名空间的（/sys/class/net 没跟着换，读到的是外面的）
    try:
        socket.create_connection(("1.1.1.1", 443), 3).close()
        rec["TCP 1.1.1.1:443"] = "连上了"
    except OSError as e:
        rec["TCP 1.1.1.1:443"] = f"失败：{errno.errorcode.get(e.errno, e.errno)}"
    u = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        u.sendto(b"x", ("223.5.5.5", 53))
        rec["UDP 223.5.5.5:53"] = "发出去了"
    except OSError as e:
        rec["UDP 223.5.5.5:53"] = f"失败：{errno.errorcode.get(e.errno, e.errno)}"
    finally:
        u.close()
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    try:
        socket.create_connection(srv.getsockname(), 3).close()
        rec["本机 127.0.0.1"] = "通"
    except OSError as e:
        rec["本机 127.0.0.1"] = f"不通：{type(e).__name__}"
    finally:
        srv.close()
    ok = (rec["网卡"] == ["lo"] and rec["TCP 1.1.1.1:443"].startswith("失败") and rec["UDP 223.5.5.5:53"].startswith("失败")
          and rec["本机 127.0.0.1"] == "通")
    return ok, rec


def main():
    if len(sys.argv) < 3 or sys.argv[1] not in ("read", "x2") or (sys.argv[1] == "x2") != (len(sys.argv) == 4):
        raise SystemExit("用法：core_checks.py read <新的空目录> | core_checks.py x2 <新的空目录> <端口>")
    if os.environ.get("CORE_CHECKS_NETNS") != "1":
        # 换到新的网络命名空间里重新跑自己（只有 lo，连不出去）
        env = dict(os.environ, CORE_CHECKS_NETNS="1")
        r = subprocess.run(["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__), *sys.argv[1:]], env=env)
        sys.exit(r.returncode)
    lo_up()
    isolated, proof = isolation_proof()
    mode, out = sys.argv[1], os.path.abspath(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    os.environ["CORE"] = "flclash"          # 这里只用 FlClashCore；describe() 按这个写内核
    report = {"内核": flcore.describe(), "隔离（新的网络命名空间）": proof}
    if not isolated:
        report["结论"] = "隔离没做成，没有跑内核"
        print(json.dumps(report, ensure_ascii=False, indent=1))
        sys.exit(2)
    if mode == "read":
        res = report["1 读不读得懂"] = accept(os.path.join(out, "accept"))
    else:
        res = report["2 读不懂时会不会直连（X2）"] = rejected(os.path.join(out, "rejected"), int(sys.argv[3]))
    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if res["ok"] else 1)


if __name__ == "__main__":
    main()
