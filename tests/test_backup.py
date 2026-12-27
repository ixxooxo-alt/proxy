"""两个机场同时开（generator/backup.py，2026-12-22 晚上使用者定的）：节点名后面加上使用者填的机场名字。
FlClash 的在 tests/test_flclash.py 的 TwoAirports，Stash 的在 tests/test_stash.py 的 TwoAirports；这里是 Loon、Quantumult X 共用的
解析器、Loon 的两个插件。解析器用 node 真跑，机器上没有 node 时跳过；App 里的样子要在设备上看。节点、域名都是编的。"""
import base64
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import quote, unquote

import yaml

import helpers
from helpers import ROOT, outputs
import test_region_groups as region_groups
from generator import backup, verify

NODE = shutil.which("node")
A = "·A"
DONE = "\n# 节点名、别名和 DNS 都补好了"          # Loon 的，改好的一份末尾有这一行（# 开头的 Loon 不看）


def b64(text, url=False):
    made = base64.b64encode(text.encode()).decode()
    return made.replace("+", "-").replace("/", "_").rstrip("=") if url else made


def un64(text):
    text = text.replace("-", "+").replace("_", "/")
    return base64.b64decode(text + "=" * (-len(text) % 4)).decode()


def run(cases):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "parser.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(outputs()[backup.PARSER_REL])
        r = subprocess.run([NODE, os.path.join(ROOT, "tests", "backup_run.js"), path], input=json.dumps(cases),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def loon(*texts, kind=1, argument={"name": "A"}):
    return run([{"loon": {"text": t, "type": kind, "argument": argument}} for t in texts])


def qx(*pairs, **more):
    return run([{"qx": {"content": t, "tag": tag, **more}} for t, tag in pairs])


# 备用机场的 Clash 配置（编的）：hosts 里一条节点用得到、一条用不到；别名归机场自己的 DNS 查，另有两个普通的
CLASH = "\n".join(["dns:", "  enable: true", "  nameserver:", "    - 192.0.2.53", "  nameserver-policy:",
                   "    '+.alias.example': ['https://dns.example/q', 'https://own.airport-dns.example/q']",
                   "hosts:", "  entry1.airport.example: x1.alias.example", "  www.airport.example: x9.alias.example",
                   "proxies:", "  - {name: 台湾 05 家宽, type: anytls, server: entry1.airport.example, port: 443, password: x}", "rules:", "  - MATCH,x", ""])


def loon_row(line):
    """Loon 的一行拆开：名字、协议和按位置写的几项、后面的“参数=值”。引号里的逗号不算分隔；引号去掉再比。"""
    assert " = " in line, f"不是 Loon 的一行节点：{line[:200]}"
    name, rest = line.split(" = ", 1)
    parts = re.findall(r'(?:[^,"]|"[^"]*")+', rest)
    at = next((i for i, p in enumerate(parts) if re.match(r"[a-z][\w-]*=", p)), len(parts))
    return name, [p.strip('"') for p in parts[:at]], {k: v.strip('"') for k, v in (p.split("=", 1) for p in parts[at:])}


def qx_row(line):
    """Quantumult X 的一行拆开：名字（tag）、协议和地址、别的“参数=值”。"""
    assert ", tag=" in line, f"不是 Quantumult X 的一行节点：{line[:200]}"
    first, *rest = line.split(", ")
    rest = dict(p.split("=", 1) for p in rest)
    return rest.pop("tag"), first.split("=", 1), rest


UUID = "52396e06-041a-4cc2-be5c-8525eb457809"
KEY = "LgJ9bNTyUqBLFkDA12-QgEL7c1yQ1ztk-V1Q-3OLXSk"          # Loon 官方文档里的示例公钥
PIN = "0123456789abcdef" * 4
# 每行：Clash 节点（没写 server、port 的是 s.example、443）；Loon 那行按位置写的几项和参数；Quantumult X 那行的协议和参数。
# 写不出来的写原因。左边没写的几项（sni、Host、ws 的路径……）照官方内核的默认补，右边照两家官方文档的例子写
NODES = [
    ("type: anytls, password: 'p,w=1', udp: true, sni: a.example, skip-cert-verify: true, idle-session-timeout: 30, client-fingerprint: chrome",
     (["AnyTLS", "p,w=1"], {"sni": "a.example", "skip-cert-verify": "true", "tls-profile": "chrome", "idle-session-timeout": "30", "udp": "true"}), "值里有逗号"),
    ("type: anytls, password: p",                          # 没写 sni 的用服务器的域名；两边都写明要验证书（Quantumult X 不写就是不验）
     (["AnyTLS", "p"], {"sni": "s.example", "skip-cert-verify": "false"}),
     ("anytls", {"password": "p", "over-tls": "true", "tls-host": "s.example", "tls-verification": "true"})),
    ("type: anytls, password: p, server: 192.0.2.1",       # 服务器写的是地址：没有名字可写
     (["AnyTLS", "p"], {"skip-cert-verify": "false"}), ("anytls", {"password": "p", "over-tls": "true", "tls-verification": "true"})),
    ("type: anytls, password: p, server: '2001:db8::1'",
     (["AnyTLS", "p"], {"skip-cert-verify": "false"}), ("anytls", {"password": "p", "over-tls": "true", "tls-verification": "true"})),
    ("type: ss, cipher: aes-128-gcm, password: 123456, port: '8388', udp: true",      # 不带引号的数字是照写的文字，带引号的端口照样是端口
     (["Shadowsocks", "aes-128-gcm", "123456"], {"udp": "true"}), ("shadowsocks", {"method": "aes-128-gcm", "password": "123456", "udp-relay": "true"})),
    ("type: ss, cipher: 2022-blake3-aes-128-gcm, password: 'a/b==:c+d==', udp: true, udp-over-tcp: true, udp-over-tcp-version: 2",
     (["Shadowsocks", "2022-blake3-aes-128-gcm", "a/b==:c+d=="], {"udp-over-tcp": "true", "udp": "true"}),
     ("shadowsocks", {"method": "2022-blake3-aes-128-gcm", "password": "a/b==:c+d==", "udp-over-tcp": "sp.v2", "udp-relay": "true"})),
    ("type: ss, cipher: aes-128-gcm, password: p, udp: true, udp-over-tcp: true",      # 第 1 版：Loon 没有，UDP 直接走
     (["Shadowsocks", "aes-128-gcm", "p"], {"udp": "true"}),
     ("shadowsocks", {"method": "aes-128-gcm", "password": "p", "udp-over-tcp": "sp.v1", "udp-relay": "true"})),
    ("type: ss, cipher: chacha20-ietf-poly1305, password: p, plugin: obfs, plugin-opts: {mode: http, host: h.example}",
     (["Shadowsocks", "chacha20-ietf-poly1305", "p"], {"obfs-name": "http", "obfs-host": "h.example", "obfs-uri": "/"}),
     ("shadowsocks", {"method": "chacha20-ietf-poly1305", "password": "p", "obfs": "http", "obfs-host": "h.example"})),
    ("type: ss, cipher: aes-256-gcm, password: p, plugin: obfs, plugin-opts: {mode: tls}",
     (["Shadowsocks", "aes-256-gcm", "p"], {"obfs-name": "tls", "obfs-host": "bing.com"}),
     ("shadowsocks", {"method": "aes-256-gcm", "password": "p", "obfs": "tls", "obfs-host": "bing.com"})),
    ("type: ss, cipher: aes-256-gcm, password: p, plugin: shadow-tls, plugin-opts: {host: h.example, password: q, version: 3}",
     (["Shadowsocks", "aes-256-gcm", "p"], {"shadow-tls-password": "q", "shadow-tls-sni": "h.example", "shadow-tls-version": "3"}), "shadow-tls"),
    ("type: ssr, cipher: aes-256-cfb, password: p, protocol: auth_aes128_md5, protocol-param: '1:a', obfs: tls1.2_ticket_auth, obfs-param: h.example",
     (["ShadowsocksR", "aes-256-cfb", "p"], {"protocol": "auth_aes128_md5", "protocol-param": "1:a", "obfs": "tls1.2_ticket_auth", "obfs-param": "h.example"}),
     ("shadowsocks", {"method": "aes-256-cfb", "password": "p", "ssr-protocol": "auth_aes128_md5", "ssr-protocol-param": "1:a",
                      "obfs": "tls1.2_ticket_auth", "obfs-host": "h.example"})),
    (f"type: vmess, uuid: {UUID}, alterId: 0, cipher: auto, udp: true, tls: true, network: ws, ws-opts: {{path: '/a?ed=2048', headers: {{Host: h.example}}}}",
     (["VMess", "auto", UUID], {"transport": "ws", "path": "/a?ed=2048", "host": "h.example", "alterId": "0", "over-tls": "true", "sni": "h.example",
                                "skip-cert-verify": "false", "udp": "true"}),
     ("vmess", {"method": "aes-128-gcm", "password": UUID, "obfs": "wss", "obfs-host": "h.example", "obfs-uri": "/a?ed=2048", "tls-verification": "true",
                "udp-relay": "true"})),
    (f"type: vmess, uuid: {UUID}, alterId: 0, cipher: none, network: ws, ws-opts: {{}}",
     (["VMess", "none", UUID], {"transport": "ws", "path": "/", "alterId": "0", "over-tls": "false"}),
     ("vmess", {"method": "none", "password": UUID, "obfs": "ws", "obfs-uri": "/"})),
    (f"type: vmess, uuid: {UUID}, alterId: 64, cipher: chacha20-poly1305",
     (["VMess", "chacha20-ietf-poly1305", UUID], {"transport": "tcp", "alterId": "64", "over-tls": "false"}),
     ("vmess", {"method": "chacha20-poly1305", "password": UUID, "aead": "false"})),
    (f"type: vmess, uuid: {UUID}, alterId: 0, cipher: aes-128-gcm, network: http, http-opts: {{path: [/p, /q], headers: {{Host: [h.example, i.example]}}}}",
     (["VMess", "aes-128-gcm", UUID], {"transport": "http", "path": "/p", "host": "h.example", "alterId": "0", "over-tls": "false"}),
     ("vmess", {"method": "aes-128-gcm", "password": UUID, "obfs": "http", "obfs-host": "h.example", "obfs-uri": "/p"})),
    (f"type: vmess, uuid: {UUID}, alterId: 0, cipher: auto, tls: true, servername: a.example, network: grpc, grpc-opts: {{grpc-service-name: g}}",
     (["VMess", "auto", UUID], {"transport": "grpc", "grpc-service-name": "g", "alterId": "0", "over-tls": "true", "sni": "a.example", "skip-cert-verify": "false"}), "grpc"),
    (f"type: vless, uuid: {UUID}, udp: true, tls: true, flow: xtls-rprx-vision, servername: a.example, reality-opts: {{public-key: {KEY}, short-id: 16416884}}",
     (["VLESS", UUID], {"transport": "tcp", "flow": "xtls-rprx-vision", "over-tls": "true", "sni": "a.example", "public-key": KEY, "short-id": "16416884", "udp": "true"}),
     ("vless", {"method": "none", "password": UUID, "obfs": "over-tls", "obfs-host": "a.example", "vless-flow": "xtls-rprx-vision",
                "reality-base64-pubkey": KEY, "reality-hex-shortid": "16416884", "udp-relay": "true"})),
    (f"type: vless, uuid: {UUID}, tls: true, servername: a.example, network: ws, ws-opts: {{path: /w, headers: {{Host: h.example}}}}, encryption: none",
     (["VLESS", UUID], {"transport": "ws", "path": "/w", "host": "h.example", "over-tls": "true", "sni": "a.example", "skip-cert-verify": "false"}),
     ("vless", {"method": "none", "password": UUID, "obfs": "wss", "obfs-host": "h.example", "obfs-uri": "/w", "tls-verification": "true"})),
    (f"type: trojan, password: p, sni: a.example, alpn: [h2, http/1.1], fingerprint: '{':'.join(re.findall('..', PIN.upper()))}'",
     (["Trojan", "p"], {"transport": "tcp", "alpn": "h2,http/1.1", "sni": "a.example", "skip-cert-verify": "false", "tls-cert-sha256": PIN}),
     ("trojan", {"password": "p", "over-tls": "true", "tls-host": "a.example", "tls-verification": "true", "tls-cert-sha256": PIN})),
    ("type: trojan, password: p, network: ws, ws-opts: {path: /w, headers: {host: h.example}}",      # trojan 没写 sni 的用服务器的域名，不用 Host
     (["Trojan", "p"], {"transport": "ws", "path": "/w", "host": "h.example", "sni": "s.example", "skip-cert-verify": "false"}),
     ("trojan", {"password": "p", "obfs": "wss", "obfs-host": "h.example", "obfs-uri": "/w", "tls-verification": "true"})),
    ("type: hysteria2, password: p, sni: a.example, ports: 20000-20100/30000, hop-interval: 30, up: 50, down: 200 Mbps, obfs: salamander, obfs-password: o, alpn: [h3]",
     (["Hysteria2", "p"], {"sni": "a.example", "skip-cert-verify": "false", "alpn": "h3", "salamander-password": "o", "server-ports": "20000:20100,30000",
                           "hop-interval": "30", "download-bandwidth": "200", "udp": "true"}),
     ("hysteria2", {"password": "p", "tls-host": "a.example", "tls-verification": "true", "salamander-password": "o", "port-hopping": "20000-20100,30000",
                    "port-hopping-interval": "30", "download-bandwidth": "200", "udp-relay": "true"})),
    ("type: hysteria2, password: p, obfs: gecko, obfs-password: o, down: 10 MBps",      # 字节的单位不猜，不写就是由线路自己定
     (["Hysteria2", "p"], {"sni": "s.example", "skip-cert-verify": "false", "gecko-password": "o", "udp": "true"}),
     ("hysteria2", {"password": "p", "tls-host": "s.example", "gecko-password": "o", "tls-verification": "true", "udp-relay": "true"})),
]
# 两边都写不出来的：少了那一项就连不上，不写这个节点
UNABLE = [("type: tuic, uuid: x, password: p", "tuic（没有换这种）"), ("type: wireguard, private-key: x", "wireguard（没有换这种）"),
          ("type: ss, cipher: aes-128-ccm, password: p", "ss（加密方式 aes-128-ccm）"),
          ("type: ss, cipher: aes-128-gcm, password: p, plugin: v2ray-plugin, plugin-opts: {mode: websocket}", "ss（v2ray-plugin）"),
          (f"type: vmess, uuid: {UUID}, cipher: auto, tls: true, network: h2", "vmess（h2）"), (f"type: vless, uuid: {UUID}, tls: true, network: xhttp", "vless（xhttp）"),
          (f"type: vless, uuid: {UUID}, encryption: mlkem768x25519plus.native.0rtt.x", "vless（encryption）"),
          (f"type: vmess, uuid: {UUID}, cipher: auto, network: ws, ws-opts: {{v2ray-http-upgrade: true}}", "vmess（ws-opts.v2ray-http-upgrade）"),
          ("type: vmess, uuid: not-a-uuid, cipher: auto", "vmess（用户编号不对）"), (f"type: vless, uuid: {UUID}0", "vless（用户编号不对）"), ("type: vless", "vless（用户编号不对）"),
          ("type: trojan, password: p, dialer-proxy: 别的节点", "trojan（dialer-proxy）"), ("type: trojan, password: p, ss-opts: {enabled: true}", "trojan（ss-opts.enabled）"),
          (f"type: vless, uuid: {UUID}, tls: true, ech-opts: {{enable: true}}", "vless（ech-opts.enable）"), ("type: anytls, password: ''", "anytls（没有密码）"),
          ("type: anytls, password: p, port: 99999", "anytls（名字、地址或端口不对）"), ("type: anytls, password: p, port: 0", "anytls（名字、地址或端口不对）"),
          ("type: anytls, password: p, port: abc", "anytls（名字、地址或端口不对）"), ("type: anytls, password: p, server: ''", "anytls（名字、地址或端口不对）")]


def clash(*nodes, head="", tail="rules:\n  - MATCH,x\n"):
    """一份 Clash 配置：每个节点写成一行；没写名字、服务器、端口的补上。"""
    rows = []
    for i, node in enumerate(nodes):
        have = {k.lower() for k in yaml.safe_load("{" + node + "}")}
        rows.append("  - {" + ", ".join([x for k, x in (("name", f"name: 台湾 {i:02d}"), ("server", "server: s.example"), ("port", "port: 443")) if k not in have] + [node]) + "}")
    return head + "\n".join(["proxies:", *rows, tail])


@unittest.skipUnless(NODE, "这台机器上没有 node，解析器没有真跑")
class Parser(unittest.TestCase):
    LINES = ['台湾 05 家宽 = AnyTLS,entry1.airport.example,443,"pass=word,1",udp=true,sni=a.example',
             "🇭🇰 香港 01=shadowsocks,entry2.airport.example,8388,aes-128-gcm,\"x\""]

    def test_loon_sections(self):
        """分段的订阅只改 [Proxy] 里的节点：机场给节点用的 [DNS]、[Host] 一个字都不动，注释、空行也不动。"""
        text = "\n".join(["# 说明 = 不是节点", "[DNS]", "dns-server = system, 223.5.5.5", "doh-server = https://doh.airport-dns.example/q", "[Host]",
                          "entry1.airport.example = x1.alias.example", "[Proxy]", self.LINES[0], "", "; 停用 = trojan,a,1", self.LINES[1]])
        named = [self.LINES[0].replace("台湾 05 家宽", "台湾 05 家宽·A"), self.LINES[1].replace("🇭🇰 香港 01", "🇭🇰 香港 01·A")]
        got = loon(text, "\n".join(self.LINES), text.replace("\n", "\r\n"))
        want = text.replace(self.LINES[0], named[0]).replace(self.LINES[1], named[1])
        self.assertEqual(got, [want + DONE, "\n".join(named) + DONE, want + DONE])

    def test_only_the_name_before_the_equals_sign(self):
        """2026-12-26（Loon Mac 报告 M4）：Loon 的名字在等号前面；引号里的密码带着“, tag=”，以前后缀加进了密码里。"""
        line = '台湾 05 家宽 = AnyTLS,entry1.airport.example,443,"a, tag=b",udp=true'
        self.assertEqual(loon(line), [line.replace("台湾 05 家宽", "台湾 05 家宽·A") + DONE])

    def test_never_twice(self):
        """2026-12-26（Loon Mac 报告 M2）：改好的一份又交回来，一个字都不动，也不再下载；各种格式都一样。"""
        node = "vmess://" + b64(json.dumps({"ps": "香港 01", "add": "f.example"}))
        texts = ["\n".join(self.LINES), "[Proxy]\n" + self.LINES[0], "trojan://p@b.example:443#a", node, CLASH]
        once = [x["made"] for x in run([{"loon": {"text": t, "type": 1, "argument": {"name": "A"}, "answer": {"status": 200, "data": CLASH}}} for t in texts])]
        self.assertTrue(all(o != t and o.endswith(DONE) for o, t in zip(once, texts)))
        again = run([{"loon": {"text": t, "type": 1, "argument": {"name": "A"}, "answer": {"status": 200, "data": CLASH}}} for t in once])
        self.assertEqual([(x["made"], x["asked"]) for x in again], [(o, []) for o in once])

    def test_the_airports_own_hosts_and_dns(self):
        """2026-12-26：Loon 从订阅里只读节点，备用机场自己写的别名、DNS 丢了，18–27 个节点连不上（韩国 5 个六轮全挂）。订阅自己没带
        [DNS]、[Host] 的，用 Clash 的身份把同一个链接再下载一次，抄成 Loon 的写法放在节点前面；只抄节点用得到的。
        链接关着的时候用上次抄到的；从来没抄到过、机场什么都没写，就只有节点。设备上存的那份不带链接。
        先照分流走，走不通再直连试一次：第一次导入时还没有节点，照分流走是连不上的。"""
        plain, named = self.LINES[0], self.LINES[0].replace("台湾 05 家宽", "台湾 05 家宽·A")

        def ask(text=plain, saved=None, first=(), **answer):
            return run([{"loon": {"text": text, "type": 1, "argument": {"name": "A"}, "answer": [*first, answer], "saved": saved or {}}}])[0]
        rows = ("[DNS]\ndoh-server = https://dns.example/q,https://own.airport-dns.example/q\n"
                "[Host]\nentry1.airport.example = x1.alias.example\n[Proxy]\n")
        got = ask(status=200, data=CLASH)
        self.assertEqual(got["made"], rows + named + DONE)
        once = {"url": "https://airport.example/sub", "timeout": 10000, "insecure": False, "headers": {"User-Agent": "clash.meta"}}
        self.assertEqual(got["asked"], [once])
        self.assertNotIn("airport.example/sub", json.dumps(got["saved"]))
        no_node_yet = ask(first=[{"error": "connection refused", "status": 0}], status=200, data=CLASH)
        self.assertEqual((no_node_yet["made"], no_node_yet["asked"]), (rows + named + DONE, [once, {**once, "node": "DIRECT"}]))
        self.assertEqual(ask("[Proxy]\n" + plain, status=200, data=CLASH)["made"], rows + "\n" + named + DONE)      # 自己带着 [Proxy] 的：不写两遍
        for closed in ({"status": 403, "data": "x"}, {"status": 200, "data": plain}, {"error": "timeout", "status": 0}):
            self.assertEqual(ask(saved=got["saved"], **closed)["made"], rows + named + DONE, closed)
            self.assertEqual(ask(**closed)["made"], named + DONE, closed)
        # 机场的 DNS：几种写法各归各的；查节点专用的（proxy-server-nameserver）先用；组名、Loon 不认得的不要
        other = CLASH[:CLASH.index("hosts:")] + "proxies:\n  - {name: a, server: a.example}\n"
        other = other.replace("dns:\n", "dns:\n  proxy-server-nameserver: [system, 'udp://192.0.2.1:53', 'https://d.example/q#选 择', 'tls://192.0.2.2', h3://d.example/q]\n")
        self.assertEqual(ask(status=200, data=other)["made"],
                         "[DNS]\ndns-server = system,192.0.2.1:53\ndoh-server = https://d.example/q\ndoh3-server = h3://d.example/q\n[Proxy]\n" + named + DONE)
        nothing = ask(saved=got["saved"], status=200, data="proxies:\n  - {name: a, server: a.example}\n")
        self.assertEqual((nothing["made"], nothing["saved"]), (named + DONE, {}))          # 换了机场、新的什么都没写：上一家的不留
        # 订阅自己带着的：不下载第二次
        for own in ("[DNS]\ndns-server = 192.0.2.9\n[Proxy]\n", "[Host]\na.example = b.example\n[Proxy]\n"):
            got = ask(own + plain, status=200, data=CLASH)
            self.assertEqual((got["made"], got["asked"]), (own + named + DONE, []))

    def test_the_name_you_typed(self):
        """名字两头的空格不要；没填的原样不动。Loon 也可以不用插件的参数，直接写在订阅那一行里（argument="name=A"，给脚本的是文字）。"""
        line = self.LINES[0]
        want = line.replace("台湾 05 家宽", "台湾 05 家宽·奶昔")
        self.assertEqual([loon(line, argument=x)[0] for x in ({"name": " 奶昔 "}, "name=奶昔", "奶昔")], [want + DONE] * 3)
        self.assertEqual([loon(line, argument=x)[0] for x in ({"name": ""}, {"name": "  "}, {}, "", None)], [line] * 5)

    def test_links(self):
        """各种节点链接，明文的和整份 Base64 的：只有名字变，地址、密码、参数都不变。"""
        plain = ["ss://YWVz@a.example:443#", "trojan://p%40w@b.example:443?sni=x#", "vless://id@c.example:443?type=ws&path=%2F#",
                 "hysteria2://pw@d.example:443/?obfs=salamander#", "hy2://pw@d.example:443#", "anytls://pw@e.example:443/?sni=x#"]
        names = ["台湾 01", "日本 08 家宽", "🇺🇸 美国 10 家宽", "香港 01 | x1.5", "新加坡 12 家宽", "韩国 01+家宽"]
        links = [a + quote(n) for a, n in zip(plain, names)]
        node = {"v": "2", "ps": "🇹🇼 台湾 05 家宽", "add": "f.example", "port": "443", "id": "x"}
        links.append("vmess://" + b64(json.dumps(node, ensure_ascii=False)))
        body = f"g.example:443:origin:aes-256-cfb:plain:{b64('pw', True)}/?obfsparam=&remarks={b64('香港 >> 02', True)}&group={b64('g', True)}"
        links.append("ssr://" + b64(body, True))
        text = "\n".join(links)
        for got in (*loon(text, b64(text), b64(text + "\n")), *(x["content"] for x in qx((text, "A"), (b64(text), "A")))):
            rows = got.split("\n")
            for a, n, row in zip(plain, names, rows):
                self.assertTrue(row.startswith(a), row)
                self.assertEqual(unquote(row[len(a):]), n + A)
            self.assertEqual(json.loads(un64(rows[6][len("vmess://"):])), {**node, "ps": node["ps"] + A})
            self.assertEqual(un64(rows[7][len("ssr://"):]), body.replace(b64("香港 >> 02", True), b64("香港 >> 02" + A, True)))

    def test_quantumult_x(self):
        """名字就是订阅的标签；没写标签的原样不动，规则、重写的订阅也不动。"""
        rows = ["shadowsocks=a.example:80, method=chacha20, password=pwd, fast-open=false, tag=台湾 05 家宽",
                "trojan=b.example:443, password=x, over-tls=true, tag = 香港 01, udp-relay=true"]
        want = "\n".join([rows[0] + "·机场A", rows[1].replace("香港 01", "香港 01·机场A")])
        text = "\n".join(rows)
        self.assertEqual(qx((text, "机场A"), (b64(text), "机场A"), (text, ""), (b64(text), " ")),
                         [{"content": x} for x in (want, want, text, b64(text))])
        self.assertEqual([qx((text, "机场A"), type=x)[0]["content"] for x in ("server", "filter", "rewrite")], [want, text, text])

    def both(self, text, name="A"):
        """同一份给 Loon、Quantumult X：交回 (Loon 的几行, Quantumult X 的几行)，末尾那行记号去掉。"""
        made = loon(text, argument={"name": name})[0]
        self.assertTrue(made.endswith(DONE), made[-200:])
        return made[:-len(DONE)].split("\n"), qx((text, name))[0]["content"].split("\n")

    def test_clash_becomes_their_own_format(self):
        """2026-12-26（Loon Mac 真机：3 个节点的 Clash 样本导入 0 个；另外 20 份、28 个节点也是 0 个）：Loon、Quantumult X 官方写明能读的
        订阅格式里都没有 Clash，以前只改了名字就原样交回去。现在一个节点换成一行它们自己的写法：逐个节点、逐项比，多一项、少一项都不行。"""
        for i, (node, for_loon, for_qx) in enumerate(NODES):
            item = {"server": "s.example", "port": 443, **yaml.safe_load("{" + node + "}")}
            here, there = self.both(clash(node))
            if isinstance(for_qx, str):                 # Quantumult X 写不出来：节点不写，末尾写明少了什么
                self.assertEqual(there, [f"# 写不出来、没有带过来的节点：{item['type']}（{for_qx}）×1"], node)
            else:
                at = f"[{item['server']}]" if ":" in item["server"] else item["server"]
                self.assertEqual(qx_row(there[0]), ("台湾 00·A", [for_qx[0], f"{at}:{item['port']}"], for_qx[1]), node)
            (kind, *first), options = for_loon
            self.assertEqual(loon_row(here[0]), ("台湾 00·A", [kind, item["server"], str(item["port"]), *first], options), node)

    def test_what_cannot_be_written(self):
        """两边都没有的协议、少了就连不上的项、坏掉的端口：只少那一个节点，不连累别的，末尾的注释写明少了几个、为什么。"""
        good = "type: anytls, password: p"
        for node, why in UNABLE:
            for rows in self.both(clash(good, node, good)):
                self.assertEqual(len(rows), 3, node)
                self.assertTrue("台湾 00·A" in rows[0] and "台湾 02·A" in rows[1], node)
                self.assertEqual(rows[2], f"# 写不出来、没有带过来的节点：{why}×1", node)
        # 哪几项没带过去也写明（只写名字，不写值）；一个都写不出来时没有节点行，软件会报“没有节点”，不会悄悄当成别的
        for rows in self.both(clash(good + ", client-fingerprint: firefox, ws-opts: {headers: {X-Secret: abc}}", good + ", client_fingerprint: random, tfo: true")):
            self.assertEqual(rows[2:], ["# 没有带过来的项：client-fingerprint×2、ws-opts.headers.x-secret×1、tfo×1"])
        for rows in self.both(clash("type: tuic, password: p")):
            self.assertEqual(rows, ["# 写不出来、没有带过来的节点：tuic（没有换这种）×1"])
        # 写法读不懂的（几行连成一个值的、引用别处的）也只少那一个
        for rows in self.both("proxies:\n  - name: 台湾 01\n    type: anytls\n    server: a.example\n    port: 1\n    password: |\n      p\n"
                              "  - {name: 台湾 02, type: anytls, server: a.example, port: 1, password: *p}\n  - {name: 台湾 03, " + good + ", server: a.example, port: 1}\n"):
            self.assertEqual((len(rows), "台湾 03·A" in rows[0], rows[1]), (2, True, "# 写不出来、没有带过来的节点：（读不懂）×2"))
        # 引号：Loon 的值里不能有引号，Quantumult X 的值里不能有逗号
        here, there = self.both(clash("type: anytls, password: 'a\"b'", "type: anytls, password: 'a,b'"))
        self.assertEqual(([loon_row(x)[1][3] for x in here[:1]], here[1]), (["a,b"], "# 写不出来、没有带过来的节点：anytls（值里有引号）×1"))
        self.assertEqual((qx_row(there[0])[2]["password"], there[1]), ('a"b', "# 写不出来、没有带过来的节点：anytls（值里有逗号）×1"))

    def test_clash_text_of_every_style(self):
        """同一批节点写成各种样子（一项一行、写在 {} 里、整张表一行、带引号、\\U 写法、80 列折行、Base64、BOM、CRLF），换出来都一样；
        密码、名字里带着“name:”“tag=”“#”、注释掉的节点、嵌套的 name 都不影响。对照的是 PyYAML 读出来的值（当文字读，不猜类型）。
        个数、名字、字段、顺序分开比：两个机场同名、同一份里同名的都各是各的。"""
        dice = random.Random(20261226)
        words = ["p", "a, name: b", "x, tag=台湾", "a #b", "a: b", "- x", "0123", "1e5", "true", "2022-01-01", "null", "a'b", "a\\b", "[x", "{x}", "&x", "*x", "%x", "@x", "!x", "é 中", "a  b"]
        names = ["🇭🇰 香港 01", "台湾 05 家宽", "台湾 05 家宽", "日本 08 # 晚上慢", "美国 01 | x1.5", "[SG] 新加坡 01", "韩国 01: 快"]
        texts, want = [], []
        for i in range(60):
            nodes = []
            for _ in range(dice.randint(1, 6)):
                rows = [("name", dice.choice(names)), ("type", "anytls"), ("server", dice.choice(["a.example", "b.example"])), ("port", dice.randint(1, 65535)),
                        ("password", dice.choice(words)), ("sni", dice.choice(["c.example", "d.example"])),
                        ("tls-opts", {"name": "别改我", "headers": {"name": ["别改我"], "server": "x"}}), ("remark", dice.choice(words))]
                dice.shuffle(rows)
                nodes.append(dict(rows))
            text = yaml.dump({"port": 1, "proxies": nodes, "rules": ["MATCH,x"]}, sort_keys=False, allow_unicode=dice.random() < .5, width=dice.choice([80, 9999]),
                             default_flow_style=dice.choice([False, None]), indent=dice.choice([2, 4]))
            if dice.random() < .2:
                text = "proxies: " + yaml.dump(nodes, default_flow_style=True, sort_keys=False, allow_unicode=True, width=9999)
            if dice.random() < .3:
                text = text.replace("proxies:\n", "proxies: # 节点\n# - {name: 停用, type: anytls}\n")
            read = yaml.load(text, Loader=yaml.BaseLoader)["proxies"]
            self.assertEqual([(p["name"], p["password"]) for p in read], [(p["name"], p["password"]) for p in nodes])
            texts.append([lambda x: x, b64, lambda x: "\ufeff" + x, lambda x: x.replace("\n", "\r\n")][i % 4](text))
            want.append(read)
        for text, nodes, made, there in zip(texts, want, loon(*texts), qx(*[(t, "机场甲") for t in texts])):
            rows = [loon_row(x) for x in made[:-len(DONE)].split("\n") if not x.startswith("#")]
            self.assertEqual(len(rows), len(nodes), text)
            self.assertEqual([name for name, _, _ in rows], [p["name"] + A for p in nodes], text)
            self.assertEqual([first for _, first, _ in rows], [["AnyTLS", p["server"], p["port"], p["password"]] for p in nodes], text)
            self.assertEqual([options for _, _, options in rows], [{"sni": p["sni"], "skip-cert-verify": "false"} for p in nodes], text)
            can = [p for p in nodes if "," not in p["password"]]
            rows = [qx_row(x) for x in there["content"].split("\n") if not x.startswith("#")]
            self.assertEqual([(name, first[1], x["password"], x["tls-host"]) for name, first, x in rows],
                             [(p["name"] + "·机场甲", f"{p['server']}:{p['port']}", p["password"], p["sni"]) for p in can], text)

    def test_styles_mixed_in_one_subscription(self):
        """同一份里几种写法混着：Clash 的一行一个、一项一行、JSON 样子的；Loon、Quantumult X 自己的一行和分享链接混着的，各改各的，注释不动。"""
        text = ("proxies:\n  - {password: 'x, name: 假的', name: 台湾 01, type: anytls, server: a.example, port: 1}\n  # - {name: 停用}\n"
                "  - type: anytls # name: 假的\n    tls-opts:\n      name: 假的\n    name: '台湾 02'\n    server: b.example\n    port: 2\n    password: y\n\n"
                "  - {\"name\":\"\\U0001F1F9\\U0001F1FC 台湾 03\",\"type\":\"anytls\",\"server\":\"c.example\",\"port\":3,\"password\":\"z\"}\nrules: []\n")
        here, there = self.both(text)
        want = [("台湾 01·A", "a.example", "1", "x, name: 假的"), ("台湾 02·A", "b.example", "2", "y"), ("🇹🇼 台湾 03·A", "c.example", "3", "z")]
        self.assertEqual([(name, *first[1:]) for name, first, _ in map(loon_row, here[:3])], want)
        self.assertEqual([(name, first[1], x["password"]) for name, first, x in map(qx_row, there[:2])], [(n, f"{s}:{p}", k) for n, s, p, k in want[1:]])
        self.assertEqual((here[3:], there[2:]), (["# 没有带过来的项：tls-opts.name×1"], ["# 写不出来、没有带过来的节点：anytls（值里有逗号）×1", "# 没有带过来的项：tls-opts.name×1"]))
        uri = "trojan://p@d.example:443?sni=d.example#" + quote("日本 01")
        loon_text = "\n".join([self.LINES[0], "# 日本 = 说明", uri, self.LINES[1]])
        qx_text = "\n".join(["trojan=e.example:443, password=a=b, over-tls=true, tag=美国 01", "; 停用 = 1", uri])
        self.assertEqual(loon(loon_text), [loon_text.replace("家宽 =", "家宽·A =").replace("香港 01=", "香港 01·A=").replace(uri, uri + quote(A)) + DONE])
        self.assertEqual(qx((qx_text, "A")), [{"content": qx_text.replace("美国 01", "美国 01·A").replace(uri, uri + quote(A))}])

    def test_two_airports_with_the_same_names(self):
        """两个机场的节点名一模一样，一个发软件自己的写法、一个发 Clash 格式，合在一起看：个数、名字、字段、每个地区组里的先后，分开比。
        组里照订阅的先后收节点（“先列完一个机场、再列下一个”）是照文档推断的，真机上要看。"""
        names = ["台湾 01", "台湾 05 家宽", "日本 01", "台湾 05 家宽", "美国 02 住宅", "香港 01", "台湾 蜂窝 03", "剩余流量：99 GB"]      # 一个机场自己也有重名的
        yours = clash(*[f"name: '{n}', type: ss, cipher: aes-128-gcm, server: b.example, port: {i + 1}, password: b{i}" for i, n in enumerate(names)])
        mine = {"loon": "\n".join(f'{n} = AnyTLS,a.example,{i + 1},"a{i}",sni=a.example,udp=true' for i, n in enumerate(names)),
                "quantumultx": "\n".join(f"anytls=a.example:{i + 1}, password=a{i}, over-tls=true, tls-host=a.example, tag={n}" for i, n in enumerate(names))}
        got = {"loon": [loon(mine["loon"], argument={"name": "甲"})[0], loon(yours, argument={"name": "乙"})[0]],
               "quantumultx": [x["content"] for x in qx((mine["quantumultx"], "甲"), (yours, "乙"))]}
        for app, (first, second) in got.items():
            rows = [[(loon_row if app == "loon" else qx_row)(x) for x in t.split("\n") if not x.startswith("#")] for t in (first, second)]
            self.assertEqual([len(x) for x in rows], [len(names)] * 2, app)
            self.assertEqual([[r[0] for r in x] for x in rows], [[n + s for n in names] for s in ("·甲", "·乙")], app)
            for i in range(len(names)):
                (_, a, more_a), (_, b, more_b) = rows[0][i], rows[1][i]
                if app == "loon":
                    self.assertEqual((a, more_a), (["AnyTLS", "a.example", str(i + 1), f"a{i}"], {"sni": "a.example", "udp": "true"}))
                    self.assertEqual((b, more_b), (["Shadowsocks", "b.example", str(i + 1), "aes-128-gcm", f"b{i}"], {}))
                else:
                    self.assertEqual((a, more_a), (["anytls", f"a.example:{i + 1}"], {"password": f"a{i}", "over-tls": "true", "tls-host": "a.example"}))
                    self.assertEqual((b, more_b), (["shadowsocks", f"b.example:{i + 1}"], {"method": "aes-128-gcm", "password": f"b{i}"}))
            for edition in ("jiakuan", "simple"):
                manual = "·手动" if (app, edition) == ("loon", "jiakuan") else ""      # 圈叉的家宽版没有“X·手动”，直接在“X”里点
                rel = f"{app}/{app}-{edition}.conf"
                groups = region_groups.READ[app](outputs()[rel])
                for order in (rows, rows[::-1]):                                # 哪个机场在前由使用者加订阅的先后定
                    every = [r[0] for x in order for r in x]
                    for region in ("台湾", "日本", "美国", "香港"):
                        pulls = [x for x in groups[region + manual][1] if isinstance(x, re.Pattern)]
                        seen = [n for rx in pulls for n in every if rx.search(n)]
                        self.assertEqual(seen, [n for n in every if region in n], (rel, region))

    def test_names_that_would_break_the_line(self):
        """名字里的“=”“,”“"”会把一行断开，换成空格；开头的“#”会让整行变成注释，去掉。别的一个字都不动。"""
        here, there = self.both(clash("name: 'a=b,c \"d\"', type: anytls, password: p", "name: '#台湾  01', type: anytls, password: p", "name: '', type: anytls, password: p"))
        self.assertEqual([loon_row(x)[0] for x in here[:2]], ["a b c  d" + A, "台湾  01" + A])
        self.assertEqual([qx_row(x)[0] for x in there[:2]], ["a b c  d" + A, "台湾  01" + A])
        self.assertEqual((len(here), len(there), here[2]), (3, 3, "# 写不出来、没有带过来的节点：anytls（名字、地址或端口不对）×1"))

    def test_clash_brings_its_own_hosts_and_dns(self):
        """Clash 格式的那份里就写着别名和 DNS：Loon 直接从里面抄，不下载第二次；没填机场名字的也要换写法，只是不加后缀。
        Quantumult X 没有给单个节点指定 DNS 的写法，别名换上去多半查不到，不换。"""
        case = {"text": CLASH, "type": 1, "argument": {"name": "A"}, "answer": {"status": 403}}
        got, = run([{"loon": case}])
        rows = ("[DNS]\ndoh-server = https://dns.example/q,https://own.airport-dns.example/q\n[Host]\nentry1.airport.example = x1.alias.example\n[Proxy]\n")
        node = '台湾 05 家宽%s = AnyTLS,entry1.airport.example,443,"x",sni=entry1.airport.example,skip-cert-verify=false'
        self.assertEqual((got["made"], got["asked"], got["saved"]), (rows + node % A + DONE, [], {}))
        self.assertEqual(loon(CLASH, argument={"name": ""}), [rows + node % "" + DONE])
        row = "anytls=entry1.airport.example:443, password=x, over-tls=true, tls-host=entry1.airport.example, tls-verification=true, tag=台湾 05 家宽"
        self.assertEqual(qx((CLASH, "A"), (CLASH, "")), [{"content": row + A}, {"content": row}])

    def test_what_it_does_not_know_stays(self):
        """认不出来的一个字都不动（节点照样能用，只是没有后缀）；规则、插件这些别的资源也不动。"""
        odd = ["", "<html><body>404</body></html>", "vmess://%%%", "vmess://AAAA", "ssr://AAAA", "STATUS=剩余流量 100G", "aGVsbG8=", "ss://YWVz@a.example:443"]
        self.assertEqual(loon(*odd), odd)
        rule = "DOMAIN-SUFFIX,example.com,Claude\na = trojan,b,1"
        self.assertEqual([loon(rule, kind=k) for k in (0, 2, 3, 4, 5)], [[rule]] * 5)

    def test_names_land_in_the_same_groups(self):
        """加了后缀的名字进的组和原来一样：Loon、Quantumult X 每一条筛选都拿一批名字比（FlClash 的在 test_flclash；Stash 不改名）。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_icu
        names = check_icu.sample_names()[0][::7]
        rules = set()
        for rel, text in outputs().items():
            if rel.startswith("loon/loon-"):
                rules |= set(re.findall(r'^\S+ = NameRegex, FilterKey = "(.+)"$', text, re.M))
            elif rel.startswith("quantumultx/quantumultx"):
                rules |= set(re.findall(r"server-tag-regex=(.+?)(?:, img-url=\S+|, check-interval=.*)?$", text, re.M))
        self.assertGreater(len(rules), 60)
        off = []
        for rx in map(re.compile, sorted(rules)):
            off += [(n, s, rx.pattern[:60]) for n in names if not n.endswith("·无可用节点") for s in (A, "·奶昔") if bool(rx.search(n)) != bool(rx.search(n + s))]
        self.assertEqual(off[:5], [])


class Files(unittest.TestCase):
    def test_loon(self):
        """两个插件都是官方的解析器类型，只有“一”“二”和默认的名字不同（Loon 按地址认插件，每个有自己的参数）；版本要求只写在说明里
        （Mac 版另有一套版本号，写成最低版本可能装不了）。备用机场的默认叫“备用”，和 Stash、圈叉一样：不填也分得清；主机场的默认空着，不改名。"""
        one, two = (outputs()[rel] for rel in backup.PLUGIN_RELS.values())
        self.assertEqual(one.replace("机场一", "机场二").replace('name = input,"",', 'name = input,"备用",'), two)
        self.assertIn('name = input,"",', one)
        self.assertIn('default: 备用\n', outputs()["stash/stash-simple-2.stoverride"])
        self.assertIn(", tag=备用, ", outputs()["quantumultx/quantumultx-simple.conf"])
        self.assertIn("#!type=parser", one.splitlines())
        self.assertIn("3.5.0", one)
        self.assertNotIn("#!loon_version", one)

    def test_loon_configs_bring_the_plugins(self):
        """Loon 的家宽版、简易版自带两个小插件（2026-12-28）。导入新版时 Loon 把 [Plugin] 整段换掉：以前这一段是空的，使用者装的两个就没了
        （iPhone 真机 2026-12-25：2 个变 0 个，填的名字也没了）。订阅是按标签认解析插件的，所以标签就是插件自己的名字，不能改。
        写法照官方配置示例的 [Plugin]，见 tests/data/forms.yaml。不给订阅选上就什么都不做，只有一个机场的不用管。"""
        for rel, text in outputs().items():
            if not rel.startswith("loon/loon"):
                continue
            want = [f"{backup.plugin_url(helpers.model_and_plan()[0], x)},policy=国外默认,tag=机场{x}的名字,pin=false,enabled=true" for x in "一二"]
            got = verify._sections(text)["Plugin"]
            self.assertEqual(got, want if "simple" in rel or "jiakuan" in rel else [], rel)
        for which, path in backup.PLUGIN_RELS.items():
            self.assertTrue(backup.plugin_url(helpers.model_and_plan()[0], which).endswith("/main/dist/" + path))
            self.assertIn(f"#!name=机场{which}的名字", outputs()[path])

    def test_configs_do_not_mention_it(self):
        """只有一个机场的人什么都不用管：各软件的配置里没有备用机场的东西（FlClash 的脚本里是三行没填的；Stash 是另外两份覆写；
        圈叉的简易版、家宽版里是停用的一条订阅，见 test_home 的 QuantumultX.test_two_subscriptions；Loon 的是上面那两行小插件）。"""
        own = ("quantumultx/quantumultx-simple", "quantumultx/quantumultx-jiakuan", "loon/loon-simple", "loon/loon-jiakuan")
        for rel, text in outputs().items():
            if not rel.startswith(("backup/", "flclash/") + own) and not rel.endswith("-2.stoverride") and rel != "manifest.json":
                self.assertNotIn(backup.NAME, text, rel)
                self.assertNotIn("backup/", text, rel)

    def test_verify_catches(self):
        files = outputs()

        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        for rel, what, change in (
                (backup.PARSER_REL, "不读填的名字", swap("$resource.tag)", '"")')),
                (backup.PARSER_REL, "偷偷联网", swap("$done(inLoon", '$task.fetch({ url: "https://x" }); $done(inLoon')),
                (backup.PARSER_REL, "下载别的东西", swap("url: $resourceUrl", "url: other")),
                (backup.PARSER_REL, "不验证书", swap("insecure: false", "insecure: true")),
                (backup.PLUGIN_RELS["一"], "不是解析器", swap("#!type=parser\n", "")),
                (backup.PLUGIN_RELS["一"], "指到别的脚本", swap("backup-parser.js", "other.js")),
                (backup.PLUGIN_RELS["二"], "参数没交给脚本", swap(",argument=[{name}]", "")),
                (backup.PLUGIN_RELS["二"], "多一段", lambda t: t + "[Rule]\nFINAL,DIRECT\n"),
                (backup.PLUGIN_RELS["二"], "没有默认的名字", swap('input,"备用"', 'input,""')),
                (backup.PLUGIN_RELS["一"], "主机场也改名", swap('input,""', 'input,"备用"'))):
            self.assertEqual(verify.check_backup(rel, files[rel]), [], rel)
            self.assertTrue(verify.check_backup(rel, change(files[rel])), f"{rel} {what}")
            got = verify.check_outputs({rel: change(files[rel])})
            self.assertTrue(got and all(p.startswith(rel) for p in got), f"{rel} {what}：{got[:2]}")
        for name, more in (("jiakuan", {"home": True}), ("simple", {"simple": True})):
            text = files[f"loon/loon-{name}.conf"]
            self.assertEqual(verify.check_loon(text, **more), [], name)
            for what, change in (("少一个", swap(next(x for x in text.split("\n") if "backup-loon-2" in x) + "\n", "")),
                                 ("标签改了，订阅就认不出", swap("tag=机场二的名字", "tag=备用机场的名字")),
                                 ("指到别的地方", swap("/dist/backup/backup-loon-1", "/dist/backup/backup-loon-3")),
                                 ("没启用", swap("tag=机场二的名字,pin=false,enabled=true", "tag=机场二的名字,pin=false,enabled=false")),
                                 ("多一个", swap("[Plugin]\n", "[Plugin]\nhttps://example.com/x.plugin,policy=国外默认,tag=x,pin=false,enabled=true\n"))):
                got = verify.check_loon(change(text), **more)
                self.assertTrue(got and all("[Plugin]" in p for p in got), f"{name} {what}：{got}")
        full = files["loon/loon.conf"]
        self.assertTrue(verify.check_loon(swap("[Plugin]\n", "[Plugin]\nhttps://example.com/x.plugin,policy=国外默认,tag=x,pin=false,enabled=true\n")(full)))
