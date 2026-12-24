#!/usr/bin/env python3
"""nodedns.py 用的“外面的世界”（2026-12-22）：只在它建的隔离网络里跑，不碰真实网络。
用法：python3 -I nodedns_world.py <事件文件.jsonl> <节点表.json> <订阅.yaml> [<备用机场的订阅.yaml> <挂掉的节点.json>]

扮演：
  - 普通 DNS（223.5.5.5、119.29.29.29、1.12.12.12）和路由器的 DNS（10.77.0.53）：节点的入口域名答一个错的地址
    （机场没有自己的 DNS 的那一种答对的），别名答“没有这个名字”，机场 DNS 自己的域名答得对，其余的名字都答直连网站的地址；
  - 机场自己的 DNS（http，203.0.113.53）：只有它答得出别名（或入口域名）对的地址；
  - 境外 DNS（1.1.1.1、8.8.8.8）：经节点来问的照答；有人直接连上来就记一条“境外 DNS 被直接连”；
    配置里的加密 DNS（境外、国内）在实验里换成同一地址的 TCP 5300（没有证书；不能用 53：我们的规则拦 53 端口）；
  - 节点：SOCKS5，开在对的地址上；错的地址上也有人听，连上来就记一条、立刻断开（像真机上那种握手被重置）；
  - 网站：直连过来的回 node=direct，经节点来的由节点回 node=<节点名>；http://203.0.113.80/sub.yaml 是机场的订阅，/sub2.yaml 是备用机场的；
  - 备用机场的入口域名：普通 DNS 答得对，主机场的 DNS 不认识（节点表里没有 wrong_ip）；<挂掉的节点.json> 里写着名字的节点一连就断。
每件事记一行 JSON。"""
import asyncio
import base64
import ipaddress
import json
import struct
import sys
import time
import urllib.parse

EV = open(sys.argv[1], "a", buffering=1, encoding="utf-8")
with open(sys.argv[2], encoding="utf-8") as _f:
    SPEC = json.load(_f)            # {"nodes": [{name, ip, port, wrong_ip}], "普通": {节点域名: 地址}, "机场": {节点域名或别名: 地址}, "别名": [...]}
PLAIN_DNS = {"223.5.5.5": "国内DNS", "119.29.29.29": "国内DNS", "1.12.12.12": "国内DNS", "10.77.0.53": "系统DNS"}
AIRPORT_DNS = "203.0.113.53"
AIRPORT_DNS_NAME = "doh.airport-dns.example"
FOREIGN_DNS = ("1.1.1.1", "8.8.8.8")
SECURE = 5300                       # 加密 DNS 的替身开在这个 TCP 端口
DIRECT_SITE, FOREIGN_SITE = "203.0.113.80", "203.0.113.77"
SUBSCRIPTIONS = {}
for _path, _file in zip(("/sub.yaml", "/sub2.yaml"), sys.argv[3:5]):
    with open(_file, "rb") as _f:
        SUBSCRIPTIONS[_path] = _f.read()
DOWN = sys.argv[5] if len(sys.argv) > 5 else None
if len(sys.argv) > 6:               # Stash 的小脚本交出来的备用机场节点域名
    with open(sys.argv[6], "rb") as _f:
        SUBSCRIPTIONS["/domains2.txt"] = _f.read()


def is_down(node):
    if not DOWN:
        return False
    with open(DOWN, encoding="utf-8") as f:
        return node in json.load(f)


def ev(**kw):
    EV.write(json.dumps({"t": round(time.time(), 3), **kw}, ensure_ascii=False) + "\n")


def reply(query: bytes, who: str, via: str) -> bytes:
    i, labels = 12, []
    while query[i]:
        labels.append(query[i + 1:i + 1 + query[i]].decode("ascii", "replace"))
        i += query[i] + 1
    name, qtype = ".".join(labels).lower(), struct.unpack("!H", query[i + 1:i + 3])[0]
    question = query[12:i + 5]
    ip, rcode = None, 0
    if who == "机场DNS":
        ip = SPEC["机场"].get(name)
        rcode = 0 if ip else 3
    elif who == "备用机场DNS":
        ip = SPEC["机场2"].get(name)
        rcode = 0 if ip else 3
    elif who == "境外DNS":
        ip = FOREIGN_SITE
    elif name in SPEC["别名"]:
        rcode = 3
    else:
        ip = SPEC["普通"].get(name) or ({AIRPORT_DNS_NAME: AIRPORT_DNS, "doh.second-dns.example": "203.0.113.54"}.get(name, DIRECT_SITE))
    answer = ip if (qtype == 1 and ip) else None
    ev(kind="dns", server=who, via=via, name=name, qtype=qtype, answer=answer, rcode=rcode)
    tail = b"\xc0\x0c" + struct.pack("!HHIH", 1, 1, 60, 4) + ipaddress.IPv4Address(answer).packed if answer else b""
    return query[:2] + struct.pack("!HHHHH", 0x8180 | rcode, 1, 1 if answer else 0, 0, 0) + question + tail


class UdpDns(asyncio.DatagramProtocol):
    def __init__(self, who):
        self.who = who

    def connection_made(self, transport):
        self.tr = transport

    def datagram_received(self, data, addr):
        try:
            self.tr.sendto(reply(data, self.who, addr[0]), addr)
        except (IndexError, struct.error) as e:
            ev(kind="读不懂的查询", server=self.who, err=repr(e))


async def tcp_dns(reader, writer, who, via):
    while True:
        n = struct.unpack("!H", await reader.readexactly(2))[0]
        out = reply(await reader.readexactly(n), who, via)
        writer.write(struct.pack("!H", len(out)) + out)
        await writer.drain()


async def http_head(reader):
    head = b""
    while b"\r\n\r\n" not in head:
        part = await reader.read(4096)
        if not part:
            return None, b""
        head += part
    head, rest = head.split(b"\r\n\r\n", 1)
    return head.decode("latin-1"), rest


async def web(reader, writer, node, dst):
    """网站。node：哪个节点转来的，直连是 direct。"""
    while True:
        head, _ = await http_head(reader)
        if head is None:
            return
        method, path = head.split(" ")[:2]
        host = next((x.split(":", 1)[1].strip() for x in head.split("\r\n")[1:] if x.lower().startswith("host:")), "")
        probe = "/generate_204" in path
        if path in SUBSCRIPTIONS:
            ev(kind="取订阅", node=node, path=path)
        elif probe:
            await asyncio.sleep(0.02)            # 测速不到 1 毫秒时，官方 mihomo 的接口把 0 毫秒当成失败
        else:
            ev(kind="网站", node=node, host=host, dst=dst)
        body = b"" if probe else SUBSCRIPTIONS.get(path) or f"node={node}".encode()
        status = b"204 No Content" if probe else b"502 Bad Gateway" if body == b"failed" else b"200 OK"       # failed：Stash 的小脚本没下载下来
        writer.write(b"HTTP/1.1 " + status + b"\r\n" +
                     b"Content-Length: %d\r\n\r\n" % len(body) + (body if method != "HEAD" else b""))
        await writer.drain()


async def airport_doh(reader, writer, via, who="机场DNS"):
    while True:
        head, rest = await http_head(reader)
        if head is None:
            return
        method, path = head.split(" ")[:2]
        if method == "GET":
            q = urllib.parse.parse_qs(urllib.parse.urlparse(path).query)["dns"][0]
            query = base64.urlsafe_b64decode(q + "=" * (-len(q) % 4))
        else:
            size = next(int(x.split(":", 1)[1]) for x in head.split("\r\n") if x.lower().startswith("content-length:"))
            while len(rest) < size:
                rest += await reader.read(4096)
            query = rest[:size]
        out = reply(query, who, via)
        writer.write(b"HTTP/1.1 200 OK\r\nContent-Type: application/dns-message\r\nContent-Length: %d\r\n\r\n" % len(out) + out)
        await writer.drain()


async def socks_node(reader, writer, node):
    if is_down(node):
        writer.transport.abort()
        return
    head = await reader.readexactly(2)
    await reader.readexactly(head[1])
    writer.write(b"\x05\x00")
    _, cmd, _, atyp = await reader.readexactly(4)
    if atyp == 3:
        host = (await reader.readexactly((await reader.readexactly(1))[0])).decode()
    else:
        host = str(ipaddress.ip_address(await reader.readexactly(4 if atyp == 1 else 16)))
    port = struct.unpack("!H", await reader.readexactly(2))[0]
    if cmd != 1:
        writer.write(b"\x05\x07\x00\x01" + bytes(6))
        return
    writer.write(b"\x05\x00\x00\x01" + bytes(6))
    await writer.drain()
    if host in FOREIGN_DNS and port == SECURE:
        await tcp_dns(reader, writer, "境外DNS", node)
    else:
        await web(reader, writer, node, f"{host}:{port}")


def closing(handler):
    async def run(reader, writer):
        try:
            await handler(reader, writer, writer.get_extra_info("peername")[0], writer.get_extra_info("sockname")[0])
        except (asyncio.IncompleteReadError, ConnectionError, OSError):
            pass
        finally:
            writer.close()
    return run


async def main():
    loop = asyncio.get_running_loop()
    keep = []
    for ip, who in PLAIN_DNS.items():
        keep.append(await loop.create_datagram_endpoint(lambda who=who: UdpDns(who), local_addr=(ip, 53)))
        for port in (53, SECURE):
            keep.append(await asyncio.start_server(closing(lambda r, w, a, d, who=who: tcp_dns(r, w, who, a)), ip, port))

    async def foreign_direct(r, w, a, d):
        ev(kind="境外DNS被直接连", via=a, dst=d)
    for ip in FOREIGN_DNS:
        for port in (53, SECURE):
            keep.append(await asyncio.start_server(closing(foreign_direct), ip, port))
    keep.append(await asyncio.start_server(closing(lambda r, w, a, d: airport_doh(r, w, a)), AIRPORT_DNS, 80))
    keep.append(await asyncio.start_server(closing(lambda r, w, a, d: airport_doh(r, w, a, "备用机场DNS")), "203.0.113.54", 80))
    for ip in (DIRECT_SITE, FOREIGN_SITE):
        keep.append(await asyncio.start_server(closing(lambda r, w, a, d: web(r, w, "direct", d)), ip, 80))

    for n in SPEC["nodes"]:
        async def node(r, w, a, d, name=n["name"]):
            await socks_node(r, w, name)

        async def wrong(r, w, a, d, name=n["name"]):
            ev(kind="连到错的节点地址", node=name)
            w.transport.abort()
        keep.append(await asyncio.start_server(closing(node), n["ip"], n["port"]))
        if "wrong_ip" in n:
            keep.append(await asyncio.start_server(closing(wrong), n["wrong_ip"], n["port"]))
    ev(kind="就绪")
    await asyncio.Event().wait()


asyncio.run(main())
