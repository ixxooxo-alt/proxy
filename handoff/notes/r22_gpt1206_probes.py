#!/usr/bin/env python3
"""GPT 审核 r22 第二份送审稿（2026-12-06 交来，docs/08 第 27 轮）里 SFA 节点转换的几条，用官方程序核对、并据以修改转换器。
一次性核对，不进 run_checks.sh。

1. 订阅（proxy-providers）里这些写法，mihomo v1.19.31 读出哪些节点：ALPN、h2 的 host、http 的请求头写成单个文字（mihomo 的类型是
   文字列表），名字不是文字，UoT 版本写成 256 / 没写，被盖掉的那份 proxies 里有重复键（F-N3）。
2. sing-box 1.14.1、1.12.0 的 check：UoT 版本 256、负的 early data 报错（A01、F-I2）；转换器转出来的好节点能过。
3. 转换器对同样的写法：跳过哪个、留下哪个——一个节点写坏了，别的节点照常生成（A02）。

用法：python3 -B handoff/notes/r22_gpt1206_probes.py <mihomo> <sing-box 1.14.1> <sing-box 1.12.0> <工作目录（新建）>
最后一行“全部符合”，退出码 0。示例值都是虚构的。"""
import importlib.util
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)
from generator import nodes  # noqa: E402

_spec = importlib.util.spec_from_file_location("r22b_probes", os.path.join(HERE, "r22b_review_probes.py"))
_old = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_old)
mihomo_provider_names, singbox_check = _old.mihomo_provider_names, _old.singbox_check

bad = []


def check(label, ok, detail=""):
    print(f"[{'符合' if ok else '不符合'}] {label}" + (f"：{detail}" if detail else ""))
    if not ok:
        bad.append(label)


GOOD = "{name: good, type: trojan, server: g.example.net, port: 443, password: p}"


def sub(*items, extra=""):
    return extra + "proxies:\n" + "".join(f"  - {x}\n" for x in items)


# (说明, 订阅, mihomo 读出的节点, 转换器转出的节点)
# mihomo 一列是 2026-12-06 在 v1.19.31 上实测的结果：一个节点读不了，mihomo 整份订阅一个节点也不给（provider 解析报错）；
# 转换器只跳过那一个（写进报告），这一点和 mihomo 不同，是有意的：SFA 里少一个坏节点，好节点照常能用
CASES = [
    ("ALPN 写成单个文字", sub(GOOD, "{name: b, type: trojan, server: b.example.net, port: 443, password: p, alpn: h2}"),
     [], ["good"]),
    ("ALPN 列表里有不加引号的日期", sub(GOOD, "{name: b, type: trojan, server: b.example.net, port: 443, password: p, alpn: [2026-01-02]}"),
     [], ["good"]),
    ("h2 的 host 写成单个文字", sub(GOOD, "{name: b, type: vmess, server: b.example.net, port: 443, uuid: 00000000-0000-4000-8000-000000000001, "
                                    "cipher: none, tls: true, network: h2, h2-opts: {host: b.example.net}}"),
     [], ["good"]),
    ("http 的请求头值写成单个文字", sub(GOOD, "{name: b, type: vmess, server: b.example.net, port: 80, uuid: 00000000-0000-4000-8000-000000000001, "
                                       "cipher: none, network: http, http-opts: {headers: {Host: b.example.net}}}"),
     [], ["good"]),
    ("名字是不加引号的数字", sub(GOOD, "{name: 123, type: trojan, server: b.example.net, port: 443, password: p}"),
     ["good"], ["good"]),
    ("UoT 版本 256", sub(GOOD, "{name: b, type: ss, server: b.example.net, port: 8388, cipher: aes-128-gcm, password: p, "
                              "udp-over-tcp: true, udp-over-tcp-version: 256}"),
     [], ["good"]),
    ("UoT 没写版本", sub(GOOD, "{name: b, type: ss, server: b.example.net, port: 8388, cipher: aes-128-gcm, password: p, udp-over-tcp: true}"),
     ["good", "b"], ["good", "b"]),
    ("Hysteria2 带宽是无穷大", sub(GOOD, "{name: b, type: hysteria2, server: b.example.net, port: 443, password: p, up: .inf, down: 100}"),
     ["good", "b"], ["good", "b"]),
    ("被盖掉的那份 proxies 里有重复键（F-N3）",
     "base: &b\n  proxies:\n    - {name: x, name: y}\n<<: *b\n" + sub(GOOD),
     ["good"], ["good"]),
    ("<< 列表里第二份 proxies 有重复键（被第一份盖掉）",
     "a: &a\n  proxies:\n    - " + GOOD + "\nb: &b\n  proxies:\n    - {name: x, name: y}\n<<: [*a, *b]\n",
     ["good"], ["good"]),
    ("<< 列表里第一份 proxies 有重复键（生效的那一份）",
     "a: &a\n  proxies:\n    - " + GOOD + "\nb: &b\n  proxies:\n    - {name: x, name: y}\n<<: [*b, *a]\n",
     [], None),
]


def converter_names(text):
    try:
        proxies = nodes.load_clash_proxies(text)
    except ValueError:
        return None
    out, _, _ = nodes.convert(proxies)
    return [o["tag"] for o in out]


def main(mihomo, sb114, sb112, work):
    os.makedirs(work)
    print("\n1. mihomo 用 proxy-providers 读出的节点、转换器转出的节点")
    for i, (label, text, want_m, want_c) in enumerate(CASES):
        d = os.path.join(work, f"case{i}")
        os.makedirs(d)
        got = mihomo_provider_names(mihomo, d, text)
        check(f"{label}：mihomo 读出 {want_m}", sorted(got) == sorted(want_m), f"读出 {got}")
        mine = converter_names(text)
        check(f"{label}：转换器转出 {want_c if want_c is not None else '整份不转换'}", mine == want_c, f"转出 {mine}")

    print("\n2. sing-box check：不合格的值报错，转换器转出来的好节点能过")
    base = {"tag": "n", "server": "x.example.net", "server_port": 443}
    rejected = [
        ("UoT 版本 256", {**base, "type": "shadowsocks", "method": "aes-128-gcm", "password": "p",
                         "udp_over_tcp": {"enabled": True, "version": 256}}),
        ("负的 early data", {**base, "type": "vmess", "uuid": "00000000-0000-4000-8000-000000000001",
                            "transport": {"type": "ws", "path": "/", "max_early_data": -1}}),
    ]
    for label, ob in rejected:
        for name, b in (("1.14.1", sb114), ("1.12.0", sb112)):
            rc, out = singbox_check(b, work, ob)
            check(f"{label}：sing-box {name} check 报错", rc != 0, out)
    good = [
        {"name": "uot", "type": "ss", "server": "x.example.net", "port": 8388, "cipher": "aes-128-gcm", "password": "p", "udp-over-tcp": True},
        {"name": "alpn", "type": "trojan", "server": "x.example.net", "port": 443, "password": "p", "alpn": ["h2", 1]},
        {"name": "h2", "type": "vmess", "server": "x.example.net", "port": 443, "uuid": "00000000-0000-4000-8000-000000000001",
         "cipher": "none", "tls": True, "network": "h2", "h2-opts": {"host": ["a.example.net"], "path": 1}},
        {"name": "tuic", "type": "tuic", "server": "x.example.net", "port": 443, "uuid": "00000000-0000-4000-8000-000000000001",
         "password": "p", "udp-relay-mode": "QUIC"},
        {"name": "plugin", "type": "ss", "server": "x.example.net", "port": 8388, "cipher": "aes-128-gcm", "password": "p",
         "plugin": "v2ray-plugin", "plugin-opts": {"mode": "websocket", "path": "/a;b=c"}},
        {"name": "hy2", "type": "hysteria2", "server": "x.example.net", "port": 443, "password": "p", "up": "1 Gbps", "down": "100 Mbps"},
    ]
    out, report, _ = nodes.convert(good)
    check("好节点全部转出来", [o["tag"] for o in out] == [g["name"] for g in good], "；".join(report))
    for ob in out:
        for name, b in (("1.14.1", sb114), ("1.12.0", sb112)):
            rc, msg = singbox_check(b, work, ob)
            check(f"{ob['tag']}：sing-box {name} check 通过", rc == 0, msg)
    by = {o["tag"]: o for o in out}
    check("UoT 没写版本时写 1（mihomo 的缺省）", by["uot"]["udp_over_tcp"] == {"enabled": True, "version": 1}, str(by["uot"]))
    check("插件路径里的分号、等号转义", "path=/a\\;b\\=c" in by["plugin"]["plugin_opts"], by["plugin"]["plugin_opts"])
    check("1 Gbps 是 1000 Mbps", by["hy2"]["up_mbps"] == 1000 and by["hy2"]["down_mbps"] == 100, str(by["hy2"]))

    print("\n全部符合" if not bad else f"\n不符合 {len(bad)} 项：" + "；".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    raise SystemExit(main(*sys.argv[1:]))
