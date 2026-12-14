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
用法（在仓库根目录）：FLCLASH_CORE_BIN=<FlClashCore> python3 -I handoff/notes/r23_design/flclash_live/core_checks.py <新的空目录> <端口>
结果打印成 JSON；两项都符合预期（1 读得懂；2 被拒、补端口后源站收到 1 个请求）退出码 0。"""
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
    mh.copy_geodata(home)
    core = Core(home)
    try:
        core.call("core.init", {"home-dir": home, "version": 0})
        t = time.time()
        r = core.call("config.setup", {"selected-map": {}, "options": {}})
        took = round(time.time() - t, 1)
        groups = (core.call("proxy.list").get("result") or {}).get("proxies") or {}
    finally:
        core.close()
    return {"配置": "dist/mihomo/mihomo-jiakuan-profile.yaml", "sha256": hashlib.sha256(open(src, "rb").read()).hexdigest(),
            "config.setup": r.get("error") or "读懂了（没有回错误）", "用时秒": took,
            "组数（含内置的 GLOBAL）": sum(1 for v in groups.values() if v.get("type") in ("Selector", "Fallback", "URLTest", "LoadBalance", "Relay")),
            "回退到默认配置的日志": core.log_lines("falling back")[:2], "ok": not r.get("error")}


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
    finally:
        core.close()
        origin.shutdown()
    err = setup.get("error") or {}
    res = {"config.setup": err or "没有回错误", "回退到默认配置的日志": core.log_lines("falling back")[:1],
           "跑着的配置里的策略": groups, "补端口之前经配置里的端口请求": before, "源站收到（补端口之前）": hits_before,
           "补端口以后经代理请求": after, "源站收到（共）": len(hits), "直连的日志": core.log_lines("using DIRECT")[:2]}
    res["ok"] = err.get("code") == "config_rejected" and len(hits) == 1 and hits_before == 0
    return res


def main():
    out, port = os.path.abspath(sys.argv[1]), int(sys.argv[2])
    os.makedirs(out, exist_ok=True)
    os.environ["CORE"] = "flclash"          # 这里只用 FlClashCore；describe() 按这个写内核
    report = {"内核": flcore.describe(), "1 读不读得懂": accept(os.path.join(out, "accept")),
              "2 读不懂时会不会直连（X2）": rejected(os.path.join(out, "rejected"), port)}
    print(json.dumps(report, ensure_ascii=False, indent=1))
    sys.exit(0 if report["1 读不读得懂"]["ok"] and report["2 读不懂时会不会直连（X2）"]["ok"] else 1)


if __name__ == "__main__":
    main()
