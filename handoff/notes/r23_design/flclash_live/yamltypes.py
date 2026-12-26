#!/usr/bin/env python3
"""Clash 节点里不带引号的数字、日期、true 这些，官方内核（mihomo）最后当成什么用（2026-12-27，使用者转来的“待核实的 YAML 语义”）。

每种写法一个节点、一份节点文件（proxy-providers，type: file），节点是本机的假 SOCKS5 服务器：内核连上来时交的密码就是它读到的值；
名字看接口 /providers/proxies；端口看连不连得上。另外把同一份文件交给 Loon、Quantumult X 的解析器，看换出来的那一行写的是什么，放在一起比。
全在本机（127.0.0.1），不碰真实网络和节点。用法（先 source env.sh）：python3 yamltypes.py <结果目录>。
SAME 里的（机场平常的写法）两边必须一样，密码必须照写的文字，不对就以非零退出。ODD 里的内核会读成另一个数、或者不收：那是机场没加引号，
Clash 软件自己也连不上，我们照写的文字，只列出来看。"""
import json
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
OUT = os.path.abspath(sys.argv[1])
SAME = ["123456", '"123456"', '"0123"', '"1e5"', "yes", "on", "12:30:45", "!<str> 0123", "!!str 1e5", "&a 123456", "a b", "1.2.3", "a1e5", "Aa/+==", "'true'"]
ODD = ["0123", "08", "0o17", "0x1F", "0b11", "1_000", "+1", "1.50", "1e5", "1234e567", ".5", "123456789012345678901234567890", ".inf", "true", "2022-01-01", "~", ""]
SECRETS = SAME + ODD
NAMES = ["香港 01", "yes", "123", "0123", "1e5", "true", "2022-01-01"]
seen = {}


def fake_socks():
    s = socket.create_server(("127.0.0.1", 0))

    def talk(c):
        with c:
            c.settimeout(3)
            try:
                ways = c.recv(262)
                c.sendall(b"\x05\x02" if 2 in ways[2:2 + ways[1]] else b"\x05\x00")
                if 2 in ways[2:2 + ways[1]]:
                    x = c.recv(520)
                    user, rest = x[2:2 + x[1]], x[2 + x[1]:]
                    seen[user.decode()] = rest[1:1 + rest[0]].decode()
                    c.sendall(b"\x01\x00")
                else:
                    seen[f"没有密码 {time.time()}"] = None
                c.recv(300)
                c.sendall(b"\x05\x04\x00\x01" + b"\0" * 6)
            except OSError:
                pass

    def serve():
        while True:
            threading.Thread(target=talk, args=(s.accept()[0],), daemon=True).start()
    threading.Thread(target=serve, daemon=True).start()
    return s.getsockname()[1]


def ours(text):
    """同一份文件，解析器给两个 App 写成什么"""
    cases = [{"loon": {"text": text, "type": 1, "argument": {"name": ""}}}, {"qx": {"content": text, "tag": ""}}]
    r = subprocess.run([shutil.which("node"), os.path.join(REPO, "tests", "backup_run.js"), os.path.join(REPO, "dist", "backup", "backup-parser.js")],
                       input=json.dumps(cases), capture_output=True, text=True, check=True)
    loon, qx = json.loads(r.stdout)
    return loon.split("\n")[0], qx["content"].split("\n")[0]


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(os.path.join(OUT, "p"))
    port = fake_socks()
    ports = [str(port), f'"{port}"', hex(port), f"{port}.0"]
    nodes = [("密码", x, f"{{name: s{i}, type: socks5, server: 127.0.0.1, port: {port}, username: s{i}, password: {x}}}") for i, x in enumerate(SECRETS)]
    nodes += [("端口", x, f"{{name: p{i}, type: socks5, server: 127.0.0.1, port: {x}, username: p{i}, password: x}}") for i, x in enumerate(ports)]
    nodes += [("名字", x, f"{{name: {x}, type: socks5, server: 127.0.0.1, port: {port}, username: n{i}, password: x}}") for i, x in enumerate(NAMES)]
    conf = {"mode": "rule", "log-level": "info", "external-controller": "127.0.0.1:29090", "rules": ["MATCH,DIRECT"], "proxy-providers": {}}
    for i, (_, _, node) in enumerate(nodes):
        with open(os.path.join(OUT, "p", f"{i}.yaml"), "w", encoding="utf-8") as f:
            f.write("proxies:\n  - " + node + "\n")
        conf["proxy-providers"][f"v{i}"] = {"type": "file", "path": f"./p/{i}.yaml"}
    with open(os.path.join(OUT, "config.yaml"), "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False)
    log = open(os.path.join(OUT, "core.log"), "w", encoding="utf-8")
    core = subprocess.Popen([os.environ["MIHOMO_BIN"], "-d", OUT, "-f", os.path.join(OUT, "config.yaml")], stdout=log, stderr=subprocess.STDOUT)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def ask(path, timeout=5):
        with opener.open("http://127.0.0.1:29090" + path, timeout=timeout) as r:
            return json.load(r)
    try:
        for _ in range(60):
            try:
                got = ask("/providers/proxies")["providers"]
                break
            except OSError:
                time.sleep(0.5)
        time.sleep(1)
        got = ask("/providers/proxies")["providers"]
        rows, off = [], []
        for i, (what, x, node) in enumerate(nodes):
            names = [p["name"] for p in got.get(f"v{i}", {}).get("proxies", []) if p["type"] == "Socks5"]
            read = None                                                    # 内核读到的；None 是这个节点它不收
            if names:
                before = len(seen)
                try:
                    ask(f"/providers/proxies/v{i}/{urllib.parse.quote(names[0], safe='')}/healthcheck?timeout=1000&url=http%3A%2F%2F127.0.0.1%3A9%2F")
                except (OSError, ValueError):
                    pass
                user = re.search(r"username: (\w+)", node).group(1)
                read = names[0] if what == "名字" else seen.get(user, "（没带密码）" if len(seen) > before else "（连不上）") if what == "密码" else ("连上了" if user in seen else "连不上")
            fake = node.replace("type: socks5", "type: anytls").replace("server: 127.0.0.1", "server: s.example")
            row, _ = ours("proxies:\n  - " + fake + "\n")
            made = re.match(r'(?P<name>.*?) = AnyTLS,s\.example,(?P<port>\d+),"(?P<secret>.*?)",', row)
            mine = made and {"密码": made["secret"], "名字": made["name"], "端口": "连上了" if made["port"] == str(port) else f"写成 {made['port']}"}[what]
            same = "一样" if mine == read else "内核不收" if read is None else "不一样"
            rows.append((what, x.replace(str(port), "端口号"), "不收" if read is None else read, mine or "没有这个节点", same))
            literal = re.sub(r"^[!&]\S+ ", "", x).strip("\"'")
            wrong = {"密码": same != "一样" if x in SAME else mine != (literal if literal not in ("", "~") else None),
                     "端口": same != "一样" and x in ports[:2], "名字": mine != x}[what]
            if wrong:
                off.append(rows[-1])
    finally:
        core.send_signal(signal.SIGINT)
        core.wait(10)
        log.close()
    with open(os.path.join(OUT, "结果.md"), "w", encoding="utf-8") as f:
        f.write("| 哪一项 | 订阅里照这样写 | 官方内核用的 | 换成 Loon 那行写的 | |\n|---|---|---|---|---|\n")
        f.writelines(f"| {a} | `{b}` | {c} | {d} | {e} |\n" for a, b, c, d, e in rows)
    print(open(os.path.join(OUT, "结果.md"), encoding="utf-8").read())
    count = {k: sum(r[4] == k for r in rows) for k in ("一样", "不一样", "内核不收")}
    print(f"{len(rows)} 种写法：{count}；不该这样的 {len(off)} 种 {off or ''}")
    return 1 if off else 0


if __name__ == "__main__":
    sys.exit(main())
