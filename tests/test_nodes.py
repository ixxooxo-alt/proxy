"""Clash/mihomo 订阅 → sing-box 节点转换。期望按 sing-box 1.14 文档字段手写（示例值均为虚构）。"""
import json
import unittest

import yaml

from helpers import model_and_plan
from generator import emit_singbox, nodes as nodeconv
from generator.nodes import load_clash_proxies

SAMPLE = [
    {"name": "🇭🇰 香港 01", "type": "ss", "server": "hk1.example.net", "port": 8388,
     "cipher": "2022-blake3-aes-128-gcm", "password": "RVhBTVBMRS1LRVktMTIzNA==", "udp": True},
    {"name": "日本 东京 VLESS", "type": "vless", "server": "jp1.example.net", "port": 443,
     "uuid": "00000000-0000-4000-8000-000000000001", "flow": "xtls-rprx-vision", "tls": True,
     "servername": "www.example.com", "client-fingerprint": "chrome", "network": "tcp", "udp": True,
     "reality-opts": {"public-key": "AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA", "short-id": "abcd"}},
    {"name": "美国 Trojan WS", "type": "trojan", "server": "us1.example.net", "port": 443,
     "password": "EXAMPLE", "sni": "us1.example.net", "network": "ws",
     "ws-opts": {"path": "/ws", "headers": {"Host": "us1.example.net"}}},
    {"name": "新加坡 HY2", "type": "hysteria2", "server": "sg1.example.net", "port": 443,
     "ports": "20000-30000", "password": "EXAMPLE", "sni": "sg1.example.net", "up": "50 Mbps", "down": 200,
     "obfs": "salamander", "obfs-password": "EXAMPLE-OBFS"},
    {"name": "台湾 TUIC", "type": "tuic", "server": "tw1.example.net", "port": 443,
     "uuid": "00000000-0000-4000-8000-000000000002", "password": "EXAMPLE", "sni": "tw1.example.net",
     "congestion-controller": "bbr", "udp-relay-mode": "native", "alpn": ["h3"]},
    {"name": "韩国 VMess gRPC", "type": "vmess", "server": "kr1.example.net", "port": 443,
     "uuid": "00000000-0000-4000-8000-000000000003", "alterId": 0, "cipher": "auto", "tls": True,
     "servername": "kr1.example.net", "network": "grpc", "grpc-opts": {"grpc-service-name": "svc"}, "udp": True},
    # 不支持：shadow-tls 插件、TUIC v4、未知参数 —— 必须报告并跳过
    {"name": "英国 SS ShadowTLS", "type": "ss", "server": "uk1.example.net", "port": 443, "cipher": "aes-128-gcm",
     "password": "EXAMPLE", "plugin": "shadow-tls", "plugin-opts": {"host": "www.example.com", "password": "x", "version": 3}},
    {"name": "德国 TUIC v4", "type": "tuic", "server": "de1.example.net", "port": 443, "token": "EXAMPLE"},
    {"name": "法国 奇怪参数", "type": "trojan", "server": "fr1.example.net", "port": 443, "password": "x",
     "some-future-option": True},
    {"name": "剩余流量：100GB", "type": "ss", "server": "127.0.0.1", "port": 1, "cipher": "aes-128-gcm", "password": "x"},
]


class NodeConversion(unittest.TestCase):
    def setUp(self):
        self.out, self.report, self.renamed = convert(SAMPLE)
        self.by = {o["tag"]: o for o in self.out}

    def test_supported_protocols(self):
        ss = self.by["🇭🇰 香港 01"]
        self.assertEqual(ss, {"tag": "🇭🇰 香港 01", "server": "hk1.example.net", "server_port": 8388,
                              "type": "shadowsocks", "method": "2022-blake3-aes-128-gcm", "password": "RVhBTVBMRS1LRVktMTIzNA=="})
        v = self.by["日本 东京 VLESS"]
        self.assertEqual(v["type"], "vless")
        self.assertEqual(v["flow"], "xtls-rprx-vision")
        self.assertEqual(v["tls"], {"enabled": True, "server_name": "www.example.com",
                                    "utls": {"enabled": True, "fingerprint": "chrome"},
                                    "reality": {"enabled": True, "public_key": "AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA", "short_id": "abcd"}})
        self.assertNotIn("transport", v)
        t = self.by["美国 Trojan WS"]
        self.assertEqual(t["transport"], {"type": "ws", "path": "/ws", "headers": {"Host": "us1.example.net"}})
        self.assertEqual(t["network"], "tcp", "订阅未开启 UDP 时保持只走 TCP")
        self.assertEqual(t["tls"], {"enabled": True, "server_name": "us1.example.net"})
        h = self.by["新加坡 HY2"]
        self.assertEqual(h["server_ports"], ["20000:30000"])
        self.assertEqual((h["up_mbps"], h["down_mbps"]), (50, 200))
        self.assertEqual(h["obfs"], {"type": "salamander", "password": "EXAMPLE-OBFS"})
        tu = self.by["台湾 TUIC"]
        self.assertEqual((tu["congestion_control"], tu["udp_relay_mode"]), ("bbr", "native"))
        self.assertEqual(tu["tls"]["alpn"], ["h3"])
        vm = self.by["韩国 VMess gRPC"]
        self.assertEqual(vm["transport"], {"type": "grpc", "service_name": "svc"})
        self.assertEqual(vm["security"], "aes-128-gcm", "auto 加 TLS：照 mihomo 在 arm64 / amd64 上的选择写明（R22-F09）")

    def test_tls_never_relaxed(self):
        for o in self.out:
            if "tls" in o:
                self.assertNotIn("insecure", o["tls"], f"{o['tag']} 原订阅未要求跳过证书校验")

    def test_unsupported_reported_not_silently_changed(self):
        text = "\n".join(self.report)
        for name in ("英国 SS ShadowTLS", "德国 TUIC v4", "法国 奇怪参数"):
            self.assertIn(name, text)
            self.assertNotIn(name, self.by)
        # 第 33 轮 F10：不认识的键名不写出来（键名是订阅写的，可能是任意文字），只写个数；mihomo 的字段名照写
        self.assertNotIn("some-future-option", text)
        self.assertIn("跳过 法国 奇怪参数（trojan）：存在未映射的参数  1 个键名不显示", text)

    def test_nodes_land_in_regions_and_info_nodes_excluded(self):
        m, p = model_and_plan()
        conf = json.loads(emit_singbox.build(m, p, "1.14", self.out))
        ob = {o["tag"]: o for o in conf["outbounds"]}
        self.assertEqual(ob["香港·手动"]["outbounds"], ["🇭🇰 香港 01"])
        self.assertEqual(ob["日本·自动"]["outbounds"], ["日本 东京 VLESS"])
        self.assertEqual(ob["PayPal·美国固定"]["outbounds"], ["无可用节点"], "只收美国的家宽、蜂窝、星链（使用者 2026-12-22），这里没有")
        for g in ob.values():
            if g["type"] in ("selector", "urltest"):
                self.assertNotIn("剩余流量：100GB", g["outbounds"])
        self.assertEqual(ob["其他地区"]["outbounds"], ["无可用节点"], "转换失败的欧洲节点不应出现")
        self.assertIn("无可用节点", ob)
        self.assertEqual(ob["无可用节点"]["type"], "block")


# sing-box v1.14.1 各出站允许的顶层字段（option/*.go 结构体的 json 标签；DialerOptions 只列本转换器会写的几项）。
# 用来离线防止 F01 这类“字段名在别的出站存在、但这个出站没有”的错误；最终以官方 sing-box check 为准。
DIAL = {"tag", "type", "server", "server_port", "tcp_fast_open", "tcp_multi_path"}
ALLOWED = {
    "shadowsocks": DIAL | {"method", "password", "plugin", "plugin_opts", "network", "udp_over_tcp", "multiplex"},
    "vmess": DIAL | {"uuid", "security", "alter_id", "global_padding", "authenticated_length", "network", "tls",
                     "packet_encoding", "multiplex", "transport"},
    "vless": DIAL | {"uuid", "flow", "network", "tls", "multiplex", "transport", "packet_encoding"},
    "trojan": DIAL | {"password", "network", "tls", "multiplex", "transport"},
    "hysteria2": DIAL | {"server_ports", "hop_interval", "up_mbps", "down_mbps", "obfs", "password", "network", "tls"},
    "tuic": DIAL | {"uuid", "password", "congestion_control", "udp_relay_mode", "udp_over_stream", "zero_rtt_handshake",
                    "heartbeat", "network", "tls"},
    "anytls": DIAL | {"tls", "password", "idle_session_check_interval", "idle_session_timeout", "min_idle_session"},
    "socks": DIAL | {"version", "username", "password", "network", "udp_over_tcp"},
    "http": DIAL | {"username", "password", "tls", "path", "headers"},
}


class Skipped(dict):
    """被跳过的节点：当成“没有”用（是假的）；去读它的字段算断言失败、报出跳过的原因，不是 AttributeError 那样的报错。"""

    def __init__(self, why):
        super().__init__()
        self.why = why

    def _read(self, *_):
        raise AssertionError(f"这个节点被跳过了：{self.why}")
    __getitem__ = __contains__ = get = _read


def convert(nodes, *args, **kwargs):
    """转换器自己抛异常也算断言失败：坏节点该跳过、写进报告，不该让整份配置生成不了。"""
    try:
        return nodeconv.convert(nodes, *args, **kwargs)
    except Exception as e:
        raise AssertionError(f"转换器抛了 {type(e).__name__}：{e}") from e


def one(d):
    out, report, renamed = convert([d])
    why = "\n".join(report)
    return (out[0] if out else Skipped(why)), why


class NodeConversionNegative(unittest.TestCase):
    """审核 F01 / F02 / F03 / F12 的负向输入：要么等价转换，要么报告并跳过，不能静默改语义。"""

    def test_fields_exist_on_each_outbound_type(self):
        base = {"server": "x.example.net", "port": 443}
        samples = [
            {"name": "http 无 udp", "type": "http", **base},
            {"name": "http 带账号", "type": "http", "username": "u", "password": "p", "tls": True, **base},
            {"name": "socks 无 udp", "type": "socks5", **base},
            {"name": "anytls udp", "type": "anytls", "password": "p", "udp": True, **base},
            {"name": "trojan 无 udp", "type": "trojan", "password": "p", **base},
            {"name": "ss 无 udp", "type": "ss", "cipher": "aes-128-gcm", "password": "p", **base},
        ] + SAMPLE
        out, report, _ = convert(samples)
        for o in out:
            extra = set(o) - ALLOWED[o["type"]]
            self.assertFalse(extra, f"{o['tag']}（{o['type']}）写了该出站没有的字段 {sorted(extra)}")
        by = {o["tag"]: o for o in out}
        self.assertNotIn("network", by["http 无 udp"], "HTTP 出站没有 network 字段（F01）")
        self.assertEqual(by["socks 无 udp"]["network"], "tcp")

    def test_anytls_without_udp_is_reported(self):
        ob, rep = one({"name": "a", "type": "anytls", "server": "x.example.net", "port": 443, "password": "p"})
        self.assertFalse(ob)
        self.assertIn("UDP", rep)

    def test_missing_required_fields_are_reported(self):
        base = {"server": "x.example.net", "port": 443}
        cases = [
            {"name": "ss 缺密码", "type": "ss", "cipher": "aes-128-gcm", **base},
            {"name": "ss 缺加密", "type": "ss", "password": "p", **base},
            {"name": "trojan 空密码", "type": "trojan", "password": "", **base},
            {"name": "vmess 缺 uuid", "type": "vmess", **base},
            {"name": "vless 缺 uuid", "type": "vless", **base},
            {"name": "hy2 缺密码", "type": "hysteria2", **base},
            {"name": "tuic 缺密码", "type": "tuic", "uuid": "u", **base},
            {"name": "anytls 缺密码", "type": "anytls", "udp": True, **base},
            {"name": "端口不是数字", "type": "ss", "cipher": "aes-128-gcm", "password": "p", "server": "x", "port": "abc"},
            {"name": "缺服务器", "type": "trojan", "password": "p", "port": 443},
        ]
        out, report, _ = convert(cases + ["不是字典", 42])
        self.assertEqual(out, [])
        text = "\n".join(report)
        for c in cases:
            self.assertIn(c["name"], text)
        self.assertNotIn('"None"', json.dumps(out))
        self.assertIn("第 12 项", text)

    def test_v2ray_plugin_mux_and_host_semantics(self):
        base = {"type": "ss", "server": "x.example.net", "port": 443, "cipher": "aes-128-gcm", "password": "p",
                "plugin": "v2ray-plugin"}
        off, _ = one({"name": "关 mux", **base, "plugin-opts": {"mode": "websocket", "mux": False}})
        self.assertIn("mux=0", off["plugin_opts"], "mux: false 不能被当成缺省重新开启（F03）")
        self.assertIn("host=bing.com", off["plugin_opts"], "缺省 Host 按 mihomo 的 bing.com 写出")
        on, _ = one({"name": "缺省 mux", **base, "plugin-opts": {"mode": "websocket", "host": "cdn.example.com"}})
        self.assertIn("mux=1", on["plugin_opts"])
        self.assertIn("host=cdn.example.com", on["plugin_opts"])
        for opts in ({"mode": "websocket", "headers": {"X-A": "1"}}, {"mode": "websocket", "some-new-key": 1},
                     {"host": "a.example.com"}, {"mode": "websocket", "v2ray-http-upgrade": True}):
            ob, rep = one({"name": "不支持", **base, "plugin-opts": opts})
            self.assertFalse(ob, opts)
            self.assertIn("不支持", rep)

    def test_obfs_plugin_semantics(self):
        base = {"type": "ss", "server": "x.example.net", "port": 443, "cipher": "aes-128-gcm", "password": "p",
                "plugin": "obfs"}
        ob, _ = one({"name": "obfs", **base, "plugin-opts": {"mode": "tls"}})
        self.assertEqual(ob["plugin_opts"], "obfs=tls;obfs-host=bing.com")
        for opts in ({}, {"mode": "http", "extra": 1}):
            ob, rep = one({"name": "obfs 不支持", **base, "plugin-opts": opts})
            self.assertFalse(ob, opts)

    def test_ws_early_data_and_http_upgrade(self):
        base = {"type": "vmess", "server": "x.example.net", "port": 443, "uuid": "u", "network": "ws", "udp": True}
        ob, _ = one({"name": "ed 在路径里", **base, "ws-opts": {"path": "/ray?ed=2048"}})
        self.assertEqual(ob["transport"], {"type": "ws", "path": "/ray", "max_early_data": 2048,
                                           "early_data_header_name": "Sec-WebSocket-Protocol"})
        ob, _ = one({"name": "ed 无头名", **base, "ws-opts": {"path": "/ray", "max-early-data": 2048}})
        self.assertNotIn("early_data_header_name", ob["transport"], "未写头名时两个内核都把 early data 放在路径里")
        ob, _ = one({"name": "httpupgrade", **base, "ws-opts": {"path": "/up", "v2ray-http-upgrade": True,
                                                              "headers": {"Host": "h.example.com", "X-Token": "t"}}})
        self.assertEqual(ob["transport"], {"type": "httpupgrade", "path": "/up", "host": "h.example.com",
                                           "headers": {"X-Token": "t"}})
        ob, rep = one({"name": "httpupgrade+ed", **base, "ws-opts": {"v2ray-http-upgrade": True, "max-early-data": 1}})
        self.assertFalse(ob)

    def test_names_colliding_with_groups_are_renamed_and_still_filtered(self):
        m, p = model_and_plan()
        reserved = emit_singbox.reserved_tags(m)
        self.assertTrue({"日本", "DIRECT", "无可用节点", "Grok", "日本·自动"} <= reserved)
        nodes = [{"name": n, "type": "ss", "server": "x.example.net", "port": 443, "cipher": "aes-128-gcm",
                  "password": "p", "udp": True} for n in ("日本", "DIRECT", "无可用节点", "日本（节点）")]
        out, report, renamed = convert(nodes, reserved)
        tags = [o["tag"] for o in out]
        self.assertEqual(len(tags), 4)
        self.assertFalse(set(tags) & reserved)
        self.assertEqual(len(set(tags)), 4)
        self.assertEqual(sorted(renamed.values()), sorted(["日本", "DIRECT", "无可用节点", "日本（节点）"]))
        conf = json.loads(emit_singbox.build(m, p, "1.14", out, renamed))
        all_tags = [o["tag"] for o in conf["outbounds"]]
        self.assertEqual(len(all_tags), len(set(all_tags)), "整份配置不能有重名出站")
        ob = {o["tag"]: o for o in conf["outbounds"]}
        jp = [renamed.get(t, t) for t in ob["日本·手动"]["outbounds"]]
        self.assertIn("日本", jp, "改名后仍按订阅原名进入日本组")



class FullReview20261118(unittest.TestCase):
    """全项目复核（2026-11-18，docs/08 第 21 轮）F01–F03 和同一类：只能走 TLS 的协议、布尔字段的写法、packet-encoding 的取值。"""
    BASE = {"server": "x.example.net", "port": 443}

    def test_tls_only_protocols_keep_tls_whatever_the_subscription_says(self):
        """F01：mihomo 的 Trojan、Hysteria2、TUIC、AnyTLS 没有 tls 开关（不认这个字段），订阅里写了 tls: false 也照样走 TLS。
        以前 Trojan 按 tls: false 转成了不加密的出站。现在四种都开 TLS，并在报告里提一句。"""
        cases = [{"type": "trojan", "password": "p"},
                 {"type": "trojan", "password": "p", "network": "ws", "ws-opts": {"path": "/ws"}},
                 {"type": "hysteria2", "password": "p"},
                 {"type": "tuic", "uuid": "00000000-0000-4000-8000-000000000001", "password": "p"},
                 {"type": "anytls", "password": "p", "udp": True}]
        for c in cases:
            for v in (False, "false", 0, None):
                ob, rep = one({"name": "n", **self.BASE, **c, "tls": v, "sni": "x.example.net", "skip-cert-verify": False})
                self.assertTrue(ob, (c, v, rep))
                self.assertEqual(ob["tls"], {"enabled": True, "server_name": "x.example.net"}, (c, v))
                self.assertIn("只能走 TLS", rep, (c, v))
            for extra in ({}, {"tls": True}):
                ob, rep = one({"name": "n", **self.BASE, **c, **extra})
                self.assertEqual(ob["tls"], {"enabled": True}, (c, extra))
                self.assertEqual(rep, "", "没写 tls、或者写了 true，不用提")
            ob, _ = one({"name": "n", **self.BASE, **c, "tls": False, "skip-cert-verify": True})
            self.assertIs(ob["tls"]["insecure"], True, "订阅要求跳过证书校验的，照旧跳过")
        # 真有 TLS 开关的协议（mihomo 的 VMess、VLESS、HTTP 有 tls 字段）：照订阅的开关
        for c in ({"type": "vmess", "uuid": "u"}, {"type": "vless", "uuid": "u"}, {"type": "http"}):
            ob, rep = one({"name": "n", **self.BASE, **c, "tls": False})
            self.assertNotIn("tls", ob, c)
            self.assertEqual(rep, "", c)
            ob, _ = one({"name": "n", **self.BASE, **c, "tls": True})
            self.assertEqual(ob["tls"], {"enabled": True}, c)

    def test_boolean_fields_must_really_be_booleans(self):
        """F02：带引号的 "false" 在 Python 里是真，以前 skip-cert-verify: "false" 反而跳过了证书校验。布尔字段只认 true / false
        （和整数：mihomo 的解码器把整数按非零为真）；别的写法 mihomo 也读不了，跳过这个节点并说明是哪个字段。"""
        ss = {"type": "ss", "cipher": "aes-128-gcm", "password": "p"}
        bad = [({"type": "http", "tls": True, "skip-cert-verify": "false"}, "skip-cert-verify"),
               ({"type": "trojan", "password": "p", "skip-cert-verify": "false"}, "skip-cert-verify"),
               ({"type": "vmess", "uuid": "u", "tls": "true"}, "tls"),
               ({"type": "vless", "uuid": "u", "tls": True, "skip-cert-verify": "no"}, "skip-cert-verify"),
               ({**ss, "udp": "false"}, "udp"),
               ({**ss, "tfo": "true"}, "tfo"),
               ({**ss, "mptcp": "false"}, "mptcp"),
               ({**ss, "udp-over-tcp": "false"}, "udp-over-tcp"),
               ({**ss, "smux": {"enabled": "false"}}, "smux.enabled"),
               ({**ss, "smux": {"enabled": True, "padding": "false"}}, "smux.padding"),
               ({**ss, "plugin": "v2ray-plugin", "plugin-opts": {"mode": "websocket", "tls": "false"}}, "plugin-opts.tls"),
               ({**ss, "plugin": "v2ray-plugin", "plugin-opts": {"mode": "websocket", "mux": "false"}}, "plugin-opts.mux"),
               ({"type": "vmess", "uuid": "u", "network": "ws", "ws-opts": {"path": "/", "v2ray-http-upgrade": "false"}},
                "ws-opts.v2ray-http-upgrade"),
               ({"type": "vmess", "uuid": "u", "global-padding": "false"}, "global-padding"),
               ({"type": "vmess", "uuid": "u", "authenticated-length": "false"}, "authenticated-length"),
               ({"type": "tuic", "uuid": "00000000-0000-4000-8000-000000000001", "password": "p", "reduce-rtt": "false"}, "reduce-rtt"),
               ({"type": "tuic", "uuid": "00000000-0000-4000-8000-000000000001", "password": "p", "disable-sni": "false"}, "disable-sni"),
               ({"type": "socks5", "tls": "false"}, "tls"),
               ({"type": "socks5", "skip-cert-verify": "false"}, "skip-cert-verify")]
        for c, key in bad:
            ob, rep = one({"name": "n", **self.BASE, **c})
            self.assertFalse(ob, c)
            self.assertIn(f"{key} 应该是 true / false", rep, c)
        ob, rep = one({"name": "n", **self.BASE, **ss, "smux": "true"})
        self.assertFalse(ob)
        self.assertIn("smux 不是键值表", rep)
        # 真正的布尔值和整数照常转换
        good = [({**ss, "udp": 0}, lambda o: o["network"] == "tcp"),
                ({**ss, "udp": 1}, lambda o: "network" not in o),
                ({**ss, "udp": False}, lambda o: o["network"] == "tcp"),
                ({"type": "http", "tls": True, "skip-cert-verify": False}, lambda o: o["tls"] == {"enabled": True}),
                ({"type": "http", "tls": True, "skip-cert-verify": 0}, lambda o: o["tls"] == {"enabled": True}),
                ({"type": "http", "tls": True, "skip-cert-verify": True}, lambda o: o["tls"]["insecure"] is True),
                ({"type": "trojan", "password": "p", "skip-cert-verify": 1}, lambda o: o["tls"]["insecure"] is True),
                ({"type": "socks5", "tls": False, "skip-cert-verify": False}, lambda o: "tls" not in o),
                ({**ss, "plugin": "v2ray-plugin", "plugin-opts": {"mode": "websocket", "mux": 0}},
                 lambda o: "mux=0" in o["plugin_opts"]),
                ({**ss, "plugin": "v2ray-plugin", "plugin-opts": {"mode": "websocket", "mux": True, "tls": True}},
                 lambda o: o["plugin_opts"] == "mode=websocket;tls;host=bing.com;mux=1"),
                ({**ss, "smux": {"enabled": False}}, lambda o: "multiplex" not in o)]
        for c, ok in good:
            ob, rep = one({"name": "n", **self.BASE, **c})
            self.assertTrue(ob, (c, rep))
            self.assertTrue(ok(ob), (c, ob))

    def test_packet_encoding_values(self):
        """F03：packet 是 mihomo 对 packetaddr 的另一种写法（v1.19.31 adapter/outbound/vmess.go、vless.go），sing-box 1.14.1 / 1.12.0
        不认，建出站时报 unknown packet encoding。转换成 packetaddr；认不出的值跳过并报告。"""
        for t, absent in (("vmess", None), ("vless", "xudp")):
            base = {"name": "n", "type": t, **self.BASE, "uuid": "u", "udp": True}
            for v, want in (("packet", "packetaddr"), ("packetaddr", "packetaddr"), ("xudp", "xudp"), ("", absent), (None, absent)):
                ob, rep = one({**base, "packet-encoding": v})
                self.assertEqual((ob.get("packet_encoding"), rep), (want, ""), (t, v))
            ob, _ = one(base)
            self.assertEqual(ob.get("packet_encoding"), absent, "没写时：VMess 不加，VLESS 照 mihomo 用 xudp")
            ob, rep = one({**base, "packet-encoding": "foo"})
            self.assertFalse(ob)
            self.assertIn("packet-encoding", rep)
            # mihomo 另有 xudp、packet-addr 两个开关：没有映射，照旧报告并跳过
            for k in ("xudp", "packet-addr"):
                ob, rep = one({**base, k: True})
                self.assertFalse(ob, (t, k))
                self.assertIn(k, rep)


class FullReviewsTwoAndThree(unittest.TestCase):
    """2026-11-18 的另两份全项目复核（docs/08 第 22、23 轮）和 F03 的同一类自查：sing-box 不认的取值、Reality、Hysteria2 的端口、
    多路复用、按 mihomo 的读法解析订阅。以前这些写法会被原样写进配置，sing-box 读配置或建出站时报错，整份配置启动不了。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = {"uuid": "00000000-0000-4000-8000-000000000001"}
    PK = "AQIDBAUGBwgJCgsMDQ4PEBESExQVFhcYGRobHB0eHyA"

    def test_values_singbox_does_not_accept_are_skipped(self):
        """F03 的同一类：加密方式、flow、拥塞控制、uTLS 指纹、多路复用协议只放行 sing-box 1.14.1、1.12.0 都认的取值
        （handoff/notes/r22_singbox_enum_sweep.py 拿官方程序逐个核对）。"""
        u = self.UUID
        bad = [({"type": "ss", "cipher": "aes-128-ccm", "password": "p"}, "cipher"),
               ({"type": "ss", "cipher": "AES-128-GCM", "password": "p"}, "cipher"),
               ({"type": "ss", "cipher": "chacha20", "password": "p"}, "cipher"),
               ({"type": "vmess", **u, "cipher": "aes-128-ctr"}, "cipher"),
               ({"type": "tuic", **u, "password": "p", "congestion-controller": "bbr_meta_v1"}, "congestion-controller"),
               ({"type": "vless", **u, "tls": True, "client-fingerprint": "chrome120"}, "client-fingerprint"),
               ({"type": "trojan", "password": "p", "client-fingerprint": "randomizednoalpn"}, "client-fingerprint"),
               ({"type": "ss", "cipher": "aes-128-gcm", "password": "p", "smux": {"enabled": True, "protocol": "mplex"}},
                "smux.protocol")]
        for c, key in bad:
            ob, rep = one({"name": "n", **self.BASE, **c})
            self.assertFalse(ob, c)
            self.assertIn(f"{key}=", rep, c)
            self.assertIn("sing-box 1.14.1、1.12.0 都不认", rep, c)
        good = [({"type": "ss", "cipher": "2022-blake3-aes-128-gcm", "password": "RVhBTVBMRS1LRVktMTIzNA=="},
                 lambda o: o["method"] == "2022-blake3-aes-128-gcm"),
                ({"type": "ss", "cipher": "none", "password": "p"}, lambda o: o["method"] == "none"),
                ({"type": "vmess", **u}, lambda o: o["security"] == "auto"),
                ({"type": "vmess", **u, "cipher": ""}, lambda o: o["security"] == "auto"),
                ({"type": "vmess", **u, "cipher": "zero"}, lambda o: o["security"] == "zero"),
                ({"type": "tuic", **u, "password": "p", "congestion-controller": "new_reno"},
                 lambda o: o["congestion_control"] == "new_reno"),
                ({"type": "vless", **u, "tls": True, "client-fingerprint": "chrome"},
                 lambda o: o["tls"]["utls"] == {"enabled": True, "fingerprint": "chrome"}),
                # none 在 mihomo 里是不用 uTLS（component/tls/utls.go）：不写 uTLS（以前写成指纹 none，sing-box 不认）
                ({"type": "vless", **u, "tls": True, "client-fingerprint": "none"}, lambda o: "utls" not in o["tls"]),
                # 没开 TLS 时指纹用不到，写了什么都不管
                ({"type": "vmess", **u, "client-fingerprint": "chrome120"}, lambda o: "tls" not in o),
                ({"type": "ss", "cipher": "aes-128-gcm", "password": "p", "smux": {"enabled": True, "protocol": "smux"}},
                 lambda o: o["multiplex"]["protocol"] == "smux")]
        for c, ok in good:
            ob, rep = one({"name": "n", **self.BASE, **c})
            self.assertTrue(ob, (c, rep))
            self.assertTrue(ok(ob), (c, ob))

    def test_reality_needs_a_fingerprint_a_public_key_and_a_hex_short_id(self):
        """第二份复核 C2：short-id 留空以前写成 "None"、公钥 null 写成 JSON null；Reality 没有指纹时 sing-box 建出站就报错。"""
        base = {"name": "n", "type": "vless", **self.BASE, **self.UUID, "tls": True, "servername": "www.example.com",
                "flow": "xtls-rprx-vision", "client-fingerprint": "chrome"}
        for sid, want in ((None, ""), ("", ""), ("abcd", "abcd"), ("0123456789abcdef", "0123456789abcdef"), (12, "12")):
            ob, rep = one({**base, "reality-opts": {"public-key": self.PK, "short-id": sid}})
            self.assertEqual(ob["tls"]["reality"], {"enabled": True, "public_key": self.PK, "short_id": want}, (sid, rep))
        ob, _ = one({**base, "reality-opts": {"public-key": self.PK}})
        self.assertEqual(ob["tls"]["reality"]["short_id"], "")
        for opts, needle in (({"public-key": self.PK, "short-id": "abc"}, "short-id"),
                             ({"public-key": self.PK, "short-id": "0123456789abcdef01"}, "short-id"),
                             ({"public-key": self.PK, "short-id": "zz"}, "short-id"),
                             ({"short-id": "ab"}, "public-key"), ({"public-key": None}, "public-key"),
                             ({"public-key": "EXAMPLE"}, "public-key"), ({"public-key": self.PK + "="}, "public-key")):
            ob, rep = one({**base, "reality-opts": opts})
            self.assertFalse(ob, opts)
            self.assertIn(needle, rep, opts)
        for extra in ({"client-fingerprint": None}, {"client-fingerprint": "none"}):
            ob, rep = one({**base, **extra, "reality-opts": {"public-key": self.PK}})
            self.assertFalse(ob, extra)
            self.assertIn("Reality 要有 client-fingerprint", rep)

    def test_hysteria2_ports_and_hop_interval_like_mihomo(self):
        """第二份复核 C2：mihomo 的 ports 逗号、斜杠都能分隔，可以有单个端口；sing-box 每一项都要写成 a:b。
        hop-interval 可以是区间；mihomo 把 0 当成 30、小于 5 的按 5。"""
        base = {"name": "n", "type": "hysteria2", **self.BASE, "password": "p"}
        for ports, want in (("443,20000-30000/40000-40010", ["443:443", "20000:30000", "40000:40010"]),
                            (443, ["443:443"]), ("20000 - 30000", ["20000:30000"]), ("443,,444", ["443:443", "444:444"])):
            ob, rep = one({**base, "ports": ports})
            self.assertEqual(ob["server_ports"], want, (ports, rep))
            self.assertNotIn("hop_interval", ob)
        for ports in ("0-10", "443-70000", "30000-20000", "a-b", ",".join(str(1000 + i) for i in range(29))):
            ob, rep = one({**base, "ports": ports})
            self.assertFalse(ob, ports)
            self.assertIn("ports", rep)
        for hop, want, note in (("30", "30s", False), (3, "5s", False), ("0", "30s", False), ("30-60", "30s", True),
                                ("60-30", "60s", False)):
            ob, rep = one({**base, "ports": "20000-30000", "hop-interval": hop})
            self.assertEqual(ob["hop_interval"], want, hop)
            self.assertEqual("区间" in rep, note, (hop, rep))
        ob, rep = one({**base, "ports": "20000-30000", "hop-interval": "x"})
        self.assertFalse(ob)
        self.assertIn("hop-interval", rep)

    def test_multiplex_only_where_singbox_has_it(self):
        """第二份复核 C2：sing-box 只有 shadowsocks、vmess、vless、trojan 有 multiplex 字段，别的写了读配置就报错。"""
        smux = {"smux": {"enabled": True}}
        for c in ({"type": "socks5"}, {"type": "http"}, {"type": "hysteria2", "password": "p"},
                  {"type": "tuic", **self.UUID, "password": "p"}, {"type": "anytls", "password": "p", "udp": True}):
            ob, rep = one({"name": "n", **self.BASE, **c, **smux})
            self.assertFalse(ob, c)
            self.assertIn("没有多路复用", rep)
            ob, _ = one({"name": "n", **self.BASE, **c, "smux": {"enabled": False}})
            self.assertNotIn("multiplex", ob, c)
        for c in ({"type": "ss", "cipher": "aes-128-gcm", "password": "p"}, {"type": "vmess", **self.UUID},
                  {"type": "vless", **self.UUID}, {"type": "trojan", "password": "p"}):
            ob, rep = one({"name": "n", **self.BASE, **c, **smux})
            self.assertEqual(ob["multiplex"], {"enabled": True, "protocol": "h2mux"}, (c, rep))

    def test_subscription_is_parsed_like_mihomo(self):
        """第二份复核 C3：mihomo 用 go.yaml.in/yaml/v3 v3.0.5 读订阅。0 开头的数字两边都按八进制读（审核方说 mihomo 保留前导零，
        核对源码不是这样）；不同的是 yes / no / on / off（PyYAML 读成布尔，mihomo 是文字）、六十进制（1:20）、0089 这种
        （mihomo 读成小数）。这里按 mihomo 的读法。"""
        text = "\n".join([
            "proxies:",
            "  - {name: a, type: ss, server: x.example.net, port: 0443, cipher: aes-128-gcm, password: 01234567, udp: true}",
            "  - {name: b, type: socks5, server: x.example.net, port: 1080, username: no, password: yes}",
            "  - {name: c, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 0089}",
            "  - {name: d, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: p, udp: on}",
            "  - {name: e, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 1:20}",
            "  - {name: f, type: ss, server: x.example.net, port: 0x1BB, cipher: aes-128-gcm, password: 1_000}",
            "  - {name: g, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 1.5}",
            "  - {name: h, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: true}",
            "  - {name: i, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 2026-11-18}",
            "  - {name: j, type: ss, server: x.example.net, port: 0o17, cipher: aes-128-gcm, password: 1e3, udp: ~}"])
        ps = {p["name"]: p for p in load_clash_proxies(text)}
        self.assertEqual((ps["a"]["password"], ps["a"]["port"], ps["a"]["udp"]), (342391, 291, True))
        self.assertEqual((ps["b"]["username"], ps["b"]["password"]), ("no", "yes"))
        self.assertEqual((ps["c"]["password"], ps["d"]["udp"], ps["e"]["password"]), (89.0, "on", "1:20"))
        self.assertEqual((ps["f"]["port"], ps["f"]["password"]), (443, 1000))
        self.assertEqual((ps["j"]["port"], ps["j"]["password"], ps["j"]["udp"]), (15, 1000.0, None))
        out, report, _ = convert(list(ps.values()))
        by = {o["tag"]: o for o in out}
        self.assertEqual(by["a"]["password"], "342391", "和 mihomo 一样：先读成整数，再写成十进制")
        self.assertEqual((by["b"]["username"], by["b"]["password"]), ("no", "yes"), "以前 username: no 被当成没写、password: yes 写成 True")
        self.assertEqual(by["e"]["password"], "1:20")
        self.assertEqual(by["f"]["password"], "1000")
        text = "\n".join(report)
        for name, needle in (("c", "跳过 c（ss）：password 读出来是小数"), ("d", "udp 应该是 true / false"),
                             ("g", "跳过 g（ss）：password 读出来是小数"), ("h", "缺少必填字段 password"),
                             ("i", "跳过 i（ss）：password 读出来是日期或时间"), ("j", "跳过 j（ss）：password 读出来是小数")):
            self.assertNotIn(name, by)
            self.assertIn(needle, text, name)
        # 第 33 轮 F10：读歪了的密码不回显（以前报告里写“password 写成了 89.0”，密码换个样子就整个出现在报告里）
        for secret in ("89", "1.5", "2026-11-18", "1000"):
            self.assertNotIn(secret, text, secret)


class ReviewsOfR22Draft(unittest.TestCase):
    """2026-11-19 两份审核 r22 送审稿（docs/08 第 24、25 轮）：GPT 的 R22-F07–F14、另一个 AI 的 F01–F03。
    读订阅、整数字段、取值的归一化都照 mihomo v1.19.31 的实际做法（官方程序实测：handoff/notes/r22b_review_probes.py）；
    SS2022 密钥、QUIC 上的 uTLS、VMess 的 auto 加 TLS 照 sing-box 1.14.1、1.12.0 建出站的实际要求。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = {"uuid": "00000000-0000-4000-8000-000000000001"}
    K16 = "RVhBTVBMRS1LRVktMTIzNA=="                       # 虚构：base64 的 16 字节
    K32 = "RVhBTVBMRS1LRVktMTIzNDU2Nzg5MDEyMzQ1Njc4OTA="   # 虚构：base64 的 32 字节

    def node(self, **kw):
        return one({"name": "n", **self.BASE, **kw})

    def test_ss2022_keys_are_checked_like_singbox(self):
        """R22-F07：密钥按冒号分段、每段标准 base64、aes-128 16 字节、另两种 32 字节、chacha20 只能一段（sing-shadowsocks2 v0.2.1）。
        不合格的跳过、报告里只说原因不回显密钥；写盘前检查用同一个判据。"""
        bad = [("2022-blake3-aes-128-gcm", "NOT!BASE64!KEY", "不是标准 base64"),
               ("2022-blake3-aes-128-gcm", "RVhBTVBMRS1LRVktMTIzNA", "不是标准 base64"),      # 没补齐 =
               ("2022-blake3-aes-256-gcm", self.K16, "要 32 字节"),
               ("2022-blake3-chacha20-poly1305", f"{self.K32}:{self.K32}", "多段密钥")]
        for method, key, why in bad:
            ob, rep = self.node(type="ss", cipher=method, password=key)
            self.assertFalse(ob, (method, key))
            self.assertIn(why, rep, (method, key))
            self.assertNotIn(key, rep.replace(f"{self.K32}:{self.K32}", ""), "报告里不回显密钥")
        for method, key in (("2022-blake3-aes-128-gcm", self.K16), ("2022-blake3-aes-256-gcm", self.K32),
                            ("2022-blake3-aes-128-gcm", f"{self.K16}:{self.K16}"), ("2022-blake3-chacha20-poly1305", self.K32)):
            ob, rep = self.node(type="ss", cipher=method, password=key)
            self.assertTrue(ob, (method, rep))
        from generator import verify
        cfg = {"outbounds": [{"type": "shadowsocks", "tag": "s", "server": "x.example.net", "server_port": 443,
                              "method": "2022-blake3-aes-128-gcm", "password": "x"}, {"type": "direct", "tag": "direct"}]}
        self.assertTrue(any("SS2022 密钥不合格" in p for p in verify.check_singbox(json.dumps(cfg))))

    def test_values_are_normalized_like_mihomo_before_the_whitelist(self):
        """R22-F08：mihomo 先把 VMess 的 cipher 转小写、VLESS 的 flow 只取前 16 个字符、不加引号的数字指纹转成文字，再用。"""
        u = self.UUID
        ob, _ = self.node(type="vmess", **u, cipher="AES-128-GCM")
        self.assertEqual(ob["security"], "aes-128-gcm")
        ob, rep = self.node(type="vless", **u, tls=True, flow="xtls-rprx-vision-udp443")
        self.assertEqual(ob["flow"], "xtls-rprx-vision")
        self.assertIn("只取前 16 个字节", rep)
        ob, rep = self.node(type="vless", **u, tls=True, flow="abc")
        self.assertNotIn("flow", ob)
        self.assertIn("不到 16 个字节", rep)
        ob, rep = self.node(type="vless", **u, tls=True, flow="xtls-rprx-direct")
        self.assertFalse(ob)
        self.assertIn("mihomo 也建不起", rep)
        ob, _ = self.node(type="trojan", password="p", **{"client-fingerprint": 360})
        self.assertEqual(ob["tls"]["utls"], {"enabled": True, "fingerprint": "360"})

    def test_vmess_auto_with_tls_gets_an_explicit_cipher(self):
        """R22-F09：sing-box 遇到 auto 加 TLS 会把内层改成 zero；mihomo 在 arm64 / amd64 上用 aes-128-gcm。照它写明，报告里说明。"""
        ob, rep = self.node(type="vmess", **self.UUID, cipher="auto", tls=True)
        self.assertEqual(ob["security"], "aes-128-gcm")
        self.assertIn("会把内层加密改成 zero", rep)
        ob, _ = self.node(type="vmess", **self.UUID, cipher="auto")
        self.assertEqual(ob["security"], "auto", "没有 TLS 时两个内核的 auto 都按架构选，照写")
        from generator import verify
        cfg = {"outbounds": [{"type": "vmess", "tag": "v", "server": "x.example.net", "server_port": 443, "uuid": self.UUID["uuid"],
                              "security": "auto", "tls": {"enabled": True}}, {"type": "direct", "tag": "direct"}]}
        self.assertTrue(any("auto 加 TLS" in p for p in verify.check_singbox(json.dumps(cfg))))

    def test_quic_protocols_do_not_get_utls(self):
        """R22-F10：TUIC、Hysteria2 写了浏览器指纹也不开 uTLS（mihomo 没有这个字段；sing-box 在 QUIC 上用 uTLS 拨号报错）。AnyTLS 走 TCP，照写。"""
        fp = {"client-fingerprint": "chrome"}
        for kw in ({"type": "tuic", **self.UUID, "password": "p", **fp}, {"type": "hysteria2", "password": "p", **fp}):
            ob, rep = self.node(**kw)
            self.assertTrue(ob, rep)
            self.assertNotIn("utls", ob["tls"], kw["type"])
            self.assertIn("走 QUIC", rep, kw["type"])
        ob, _ = self.node(type="anytls", password="p", udp=True, **fp)
        self.assertEqual(ob["tls"]["utls"], {"enabled": True, "fingerprint": "chrome"})
        from generator import verify
        cfg = {"outbounds": [{"type": "tuic", "tag": "t", "server": "x.example.net", "server_port": 443, "uuid": self.UUID["uuid"],
                              "password": "p", "tls": {"enabled": True, "utls": {"enabled": True, "fingerprint": "chrome"}}},
                             {"type": "direct", "tag": "direct"}]}
        self.assertTrue(any("开了 uTLS" in p for p in verify.check_singbox(json.dumps(cfg))))

    def test_legacy_chrome_fingerprints_are_kept_with_a_note(self):
        """R22-F11：chrome_psk 这五个，sing-box 认名字、实际用普通 Chrome。照写（节点能用），报告里说明。"""
        ob, rep = self.node(type="trojan", password="p", **{"client-fingerprint": "chrome_pq"})
        self.assertEqual(ob["tls"]["utls"]["fingerprint"], "chrome_pq")
        self.assertIn("实际用的是普通 Chrome", rep)
        ob, rep = self.node(type="trojan", password="p", **{"client-fingerprint": "firefox"})
        self.assertNotIn("普通 Chrome", rep)

    def test_integer_fields_are_read_like_go(self):
        """R22-F14、另一个 AI 的 F03：整数字段按 mihomo 的 decodeInt——文字按 Go 的 ParseInt(基数 0)，布尔读不了；
        Hysteria2 不加引号的 password: 0 不是“缺密码”。"""
        for raw, want in (("0100", 64), ("0x01bb", 443), ("4_43", 443), (443.9, 443), ("443", 443)):
            ob, rep = self.node(type="trojan", password="p", port=raw)
            self.assertEqual(ob["server_port"], want, raw)
            if isinstance(raw, str) and raw[0] == "0":
                self.assertIn("按 Go 的规则读成", rep, raw)
        for raw in ("08", True, "abc"):
            ob, rep = self.node(type="trojan", password="p", port=raw)
            self.assertFalse(ob, raw)
        ob, rep = self.node(type="vmess", **self.UUID, alterId=True)
        self.assertFalse(ob)
        self.assertIn("alterId 应该是数字", rep)
        ob, rep = self.node(type="hysteria2", password=0)
        self.assertEqual(ob["password"], "0", rep)
        ob, rep = self.node(type="hysteria2", up=True, password="p")
        self.assertFalse(ob)

    def test_scalars_are_resolved_like_go_yaml(self):
        """R22-F12、另一个 AI 的 F01、F02：不带引号的值照 go-yaml v3.0.5 的 resolve 读。左边的值都拿官方 mihomo v1.19.31
        实测过（放进节点名字，从控制接口读回来，handoff/notes/r22b_review_probes.py）。以前 0x_、2026-02-30、= 让整份订阅读不下去。"""
        import datetime
        cases = {"0x_": "0x_", "0b_": "0b_", "0o_": "0o_", "0_": 0, "1_000": 1000, "0x_20": 32, "1__0": 10, "0x1_": 1,
                 "_1": "_1", "01234567": 342391, "0o17": 15, "0089": 89.0, "1_0.5": 10.5, ".5": 0.5,
                 "123456789012345678901": 1.2345678901234568e20, "-9223372036854775809": -9.223372036854776e18,
                 "10000000000000000000": 10000000000000000000, "0x1FFFFFFFFFFFFFFFFF": "0x1FFFFFFFFFFFFFFFFF",
                 "2026-02-30": "2026-02-30", "2026-01-02T03:04:05": "2026-01-02T03:04:05", "2026-1-2": datetime.date(2026, 1, 2),
                 "=": "=", "1e400": "1e400", "0b2": "0b2",
                 "2０２６-1-2": "2０２６-1-2"}   # 全角数字：Go 只认 0–9，不是日期（交送审稿前自查，2026-11-19）
        for raw, want in cases.items():
            got = load_clash_proxies(f"proxies:\n  - {{name: n, password: {raw}}}\n")[0]["password"]
            self.assertEqual((type(got), got), (type(want), want), raw)
        text = "\n".join(["proxies:",
                          "  - {name: a, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 0x_}",
                          "  - {name: b, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 1_0.5}",
                          "  - {name: c, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 2026-1-2}",
                          "  - {name: d, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: 123456789012345678901}",
                          "  - {name: e, type: ss, server: x.example.net, port: 443, cipher: aes-128-gcm, password: ok}"])
        out, report, _ = convert(load_clash_proxies(text))
        self.assertEqual({o["tag"]: o["password"] for o in out}, {"a": "0x_", "e": "ok"}, "一个怪值只影响它自己那个节点")
        self.assertEqual(sum("，不是文字（订阅里没加引号）" in r for r in report), 3, report)
        self.assertFalse(any(x in r for r in report for x in ("1_0.5", "2026-1-2", "123456789012345678901")), report)

    def test_duplicate_keys_reject_the_subscription(self):
        """R22-F13：同一张表里同一个键写两次，mihomo（go-yaml）整份报错；这里也整份不转换，只报键名和行号、不回显值。
        合并（<<）继承来的键被同名的键盖掉是合法的。"""
        text = "\n".join(["proxies:", "  - name: a", "    type: trojan", "    server: x.example.net", "    port: 443",
                          "    password: SECRET-VALUE", "    skip-cert-verify: true", "    skip-cert-verify: false"])
        with self.assertRaises(ValueError) as cm:
            load_clash_proxies(text)
        msg = str(cm.exception)
        self.assertIn("第 8 行的 skip-cert-verify（第 7 行已经有了）", msg)
        self.assertNotIn("SECRET-VALUE", msg)
        text = "\n".join(["base: &b {type: trojan, server: x.example.net, port: 443, password: p, sni: a.example}",
                          "proxies:", "  - {<<: *b, name: a, sni: b.example}"])
        self.assertEqual(load_clash_proxies(text)[0]["sni"], "b.example")

    def test_duplicate_keys_are_checked_where_mihomo_checks_them(self):
        """交送审稿前自查（2026-11-19）：mihomo 用 proxy-providers 读订阅只认 proxies（v1.19.31 adapter/provider/provider.go 的
        ProxySchema），go-yaml 只在读进来的表上查重复，所以只有最外层和 proxies 里面算；合并（<<）要在展开之前看。以前构造时才查、
        又查整份：被引用的表自己也合并、又盖掉继承来的键时被误认成重复，proxy-groups、不认识的键里的重复也整份不转换。
        能读的几种官方 mihomo 实测过（handoff/notes/r22b_review_probes.py）。"""
        node = "type: trojan, server: x.example.net, port: 443, password: p"
        readable = {
            "嵌套合并": f"base: &base {{{node}, sni: a.example}}\nproxies:\n  - &a {{<<: *base, name: a, sni: b.example}}\n"
                        "hk: {<<: *a, name: b}\n",
            "不认识的键里重复": f"x: {{tls: true, tls: false}}\nproxies:\n  - {{{node}, name: a}}\n",
            "proxy-groups 里重复": f"proxies:\n  - {{{node}, name: a}}\nproxy-groups:\n  - {{name: g, name: h}}\n"}
        for label, text in readable.items():
            try:
                got = load_clash_proxies(text)
            except ValueError as e:
                self.fail(f"{label}：官方 mihomo 读得了，这里却不读：{e}")
            self.assertEqual([p["name"] for p in got], ["a"], label)
        self.assertEqual(load_clash_proxies(readable["嵌套合并"])[0]["sni"], "b.example")
        rejected = {
            "最外层": (f"proxies: []\nproxies:\n  - {{{node}, name: a}}\n", "第 2 行的 proxies（第 1 行已经有了）"),
            "节点里面的表": (f"proxies:\n  - {{{node}, name: a, ws-opts: {{headers: {{Host: a, Host: b}}}}}}\n",
                       "第 2 行的 Host（第 2 行已经有了）"),
            "合并进节点的表": (f"b: &b {{sni: a.example, sni: b.example}}\nproxies:\n  - {{<<: *b, {node}, name: a}}\n",
                        "第 1 行的 sni（第 1 行已经有了）"),
            "合并进最外层的表": ("base: &base\n  proxies:\n    - {name: b, name: c}\n<<: *base\n", "第 3 行的 name（第 3 行已经有了）")}
        for label, (text, where) in rejected.items():
            with self.assertRaises(ValueError, msg=label) as cm:
                load_clash_proxies(text)
            self.assertIn(where, str(cm.exception), label)


class GptReviewOfR22Draft2(unittest.TestCase):
    """GPT 审核 r22 第二份送审稿（2026-12-06，docs/08 第 27 轮）A01–A03、F-I1、F-I2、F-N3：每个字段按 mihomo 选项结构体的类型读，
    读不了的只跳过这一个节点，好节点照常生成；sing-box 只认的取值和范围照它。官方程序的对照：handoff/notes/r22_gpt1206_probes.py。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = {"uuid": "00000000-0000-4000-8000-000000000001"}
    GOOD = {"name": "good", "type": "trojan", "server": "g.example.net", "port": 443, "password": "p"}

    def node(self, **kw):
        return one({"name": "n", **self.BASE, **kw})

    def both(self, bad):
        """坏节点和一个好节点一起转：好节点必须照常转出来（A02），坏节点跳过并写进报告。"""
        out, report, _ = convert([dict(self.GOOD), {"name": "bad", **self.BASE, **bad}])
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        json.dumps(out, allow_nan=False)
        return "\n".join(report)

    def test_uot_version_like_mihomo(self):
        """A01：mihomo 没写或写 0 按 1，1、2 照用，别的建不起节点；sing-box 只认 1、2。以前没写时填 2、256 照抄。"""
        ss = {"type": "ss", "cipher": "aes-128-gcm", "password": "p", "udp-over-tcp": True}
        for raw, want in ((None, 1), (0, 1), (1, 1), (2, 2), ("2", 2)):
            kw = dict(ss) if raw is None else {**ss, "udp-over-tcp-version": raw}
            ob, rep = self.node(**kw)
            self.assertEqual(ob["udp_over_tcp"], {"enabled": True, "version": want}, (raw, rep))
        for raw in (3, 256, -1, True):
            self.assertIn("udp-over-tcp-version", self.both({**ss, "udp-over-tcp-version": raw}), raw)

    def test_bad_values_skip_one_node_not_the_whole_config(self):
        """A02：带宽无穷大（以前 OverflowError 漏过单节点的处理）、ALPN 里的日期（以前写 JSON 时 TypeError），构建都整个失败。"""
        import datetime
        ob, rep = self.node(type="hysteria2", password="p", up=float("inf"), down=100)
        self.assertNotIn("up_mbps", ob)
        self.assertEqual(ob["down_mbps"], 100)
        self.assertIn("等于没写", rep)
        self.assertIn("alpn", self.both({"type": "trojan", "password": "p", "alpn": [datetime.date(2026, 1, 2)]}))
        self.assertIn("alpn", self.both({"type": "trojan", "password": "p", "alpn": [1.5]}))

    def test_hysteria2_bandwidth_like_mihomo(self):
        """StringToBps：纯数字是 Mbps；带单位要写到 bps（大写 B 是字节）；别的写法读成 0，等于没写。"""
        for raw, want in ((100, 100), ("100", 100), ("100 Mbps", 100), ("100Mbps", 100), ("1 Gbps", 1000),
                          ("100 MBps", 800), ("1000 Kbps", 1)):
            ob, rep = self.node(type="hysteria2", password="p", up=raw)
            self.assertEqual(ob.get("up_mbps"), want, (raw, rep))
        for raw in ("100m", "100 M", "fast", "", None, 0, "-5", 1.5):
            ob, rep = self.node(type="hysteria2", password="p", up=raw)
            self.assertNotIn("up_mbps", ob, raw)
        self.assertIn("不是整数 Mbps", self.both({"type": "hysteria2", "password": "p", "up": "100 Kbps"}))
        self.assertIn("up 写成了 true", self.both({"type": "hysteria2", "password": "p", "up": True}))

    def test_list_fields_must_be_lists(self):
        """A03、F-I1：ALPN、h2 的 host、http 的 path 和每个请求头值在 mihomo 里是文字列表，写成单个文字 mihomo 建不起节点。
        以前 ALPN 包成一项、h2 的 host 被 list() 拆成一个个字符。列表里的数字照 mihomo 转成文字。"""
        vm = {"type": "vmess", **self.UUID, "cipher": "none", "tls": True}
        self.assertIn("alpn", self.both({"type": "trojan", "password": "p", "alpn": "h2"}))
        self.assertIn("h2-opts.host", self.both({**vm, "network": "h2", "h2-opts": {"host": "a.example.net"}}))
        self.assertIn("http-opts.headers 里 Host 的值", self.both({**vm, "network": "http", "http-opts": {"headers": {"Host": "a.example.net"}}}))
        self.assertIn("http-opts.path", self.both({**vm, "network": "http", "http-opts": {"path": "/a"}}))
        ob, _ = self.node(type="trojan", password="p", alpn=["h2", 1])
        self.assertEqual(ob["tls"]["alpn"], ["h2", "1"])
        ob, _ = self.node(**vm, network="h2", **{"h2-opts": {"host": ["a.example.net", "b.example.net"], "path": "/p"}})
        self.assertEqual(ob["transport"], {"type": "http", "host": ["a.example.net", "b.example.net"], "path": "/p"})
        # http 伪装不带 TLS（带 TLS 的两边说的不是同一种话，跳过：第 28 轮，见 test_http_over_tls_is_skipped）
        ob, _ = self.node(**dict(vm, tls=False), network="http", **{"http-opts": {"method": "GET", "path": ["/a"],
                                                                 "headers": {"Host": ["a.example.net"], "X": ["1"]}}})
        self.assertEqual(ob["transport"], {"type": "http", "method": "GET", "path": "/a", "host": ["a.example.net"],
                                           "headers": {"X": ["1"]}})

    def test_text_fields_are_text(self):
        """F-I1、F-I2：ws 的路径、请求头，gRPC 服务名，http 的 method，插件的 mode / host / path 都是文字字段：整数照 mihomo 写成十进制，
        小数、日期、列表跳过；early data 不能是负数（sing-box 是 uint32）。"""
        import datetime
        vm = {"type": "vmess", **self.UUID, "cipher": "none"}
        for bad, key in (({"network": "ws", "ws-opts": {"path": ["/a"]}}, "ws-opts.path"),
                         ({"network": "ws", "ws-opts": {"headers": {"Host": 1.5}}}, "ws-opts.headers 里 Host 的值"),
                         # 第 33 轮 F10：请求头的名字是订阅写的，不在字段名词表里的不写出来
                         ({"network": "ws", "ws-opts": {"headers": {"X-MARKER-9": 1.5}}}, "ws-opts.headers 里 某个键 的值"),
                         ({"network": "ws", "ws-opts": {"headers": "Host: a"}}, "ws-opts.headers"),
                         ({"network": "ws", "ws-opts": {"max-early-data": -1}}, "max-early-data"),
                         ({"network": "ws", "ws-opts": {"early-data-header-name": True}}, "early-data-header-name"),
                         ({"network": "ws", "ws-opts": {"path": "/a?ed=-5"}}, "ed"),
                         ({"network": "grpc", "grpc-opts": {"grpc-service-name": datetime.date(2026, 1, 2)}}, "grpc-service-name"),
                         ({"network": "http", "http-opts": {"method": ["GET"]}}, "http-opts.method")):
            self.assertIn(key, self.both({**vm, **bad}), bad)
        ob, _ = self.node(**vm, network="ws", **{"ws-opts": {"path": 1, "headers": {"Host": 2}}})
        self.assertEqual(ob["transport"], {"type": "ws", "path": "1", "headers": {"Host": "2"}})
        ob, _ = self.node(**vm, network="grpc", **{"grpc-opts": {"grpc-service-name": 7}})
        self.assertEqual(ob["transport"], {"type": "grpc", "service_name": "7"})
        ss = {"type": "ss", "cipher": "aes-128-gcm", "password": "p", "plugin": "v2ray-plugin"}
        self.assertIn("plugin-opts.path", self.both({**ss, "plugin-opts": {"mode": "websocket", "path": [1]}}))
        ob, _ = self.node(**ss, **{"plugin-opts": {"mode": "websocket", "host": "a;b", "path": "/x=1"}})
        self.assertEqual(ob["plugin_opts"], "mode=websocket;host=a\\;b;path=/x\\=1;mux=1", "分号、等号要转义（sing-box 的 SIP003 写法）")

    def test_tuic_udp_relay_mode_like_mihomo(self):
        """F-I2 的对照：mihomo 只有 quic 是 QUIC，别的文字都当 native；整数转成文字（也是 native），true / false 读不了。"""
        tu = {"type": "tuic", **self.UUID, "password": "p"}
        for raw, want in (("quic", "quic"), ("native", "native"), ("QUIC", "native"), ("x", "native"), (1, "native")):
            ob, rep = self.node(**tu, **{"udp-relay-mode": raw})
            self.assertEqual(ob["udp_relay_mode"], want, raw)
        self.assertIn("udp-relay-mode", self.both({**tu, "udp-relay-mode": True}))

    def test_name_and_server_like_the_mihomo_provider(self):
        """F-I1、F-I2 的核实：mihomo 读订阅时名称不是文字的节点直接略过；server 是文字字段，整数写成十进制，true / false、小数跳过。"""
        self.assertIn("不是文字", self.both({"name": 123, "type": "trojan", "password": "p"}))
        self.assertIn("server", self.both({"type": "trojan", "password": "p", "server": True}))
        self.assertIn("server", self.both({"type": "trojan", "password": "p", "server": 1.5}))
        ob, _ = self.node(type="trojan", password="p", server=167772161)
        self.assertEqual(ob["server"], "167772161")

    def test_vless_flow_length_in_utf8_bytes(self):
        """A03：mihomo 的 len(option.Flow) 数的是 UTF-8 字节。六个汉字是 18 字节：mihomo 取前 16 字节、不是 xtls-rprx-vision，建不起节点；
        以前按 6 个字符当成“没写”。"""
        self.assertIn("16 个字节", self.both({"type": "vless", **self.UUID, "tls": True, "flow": "流控流控流控"}))
        ob, rep = self.node(type="vless", **self.UUID, tls=True, flow="流控流控流")          # 15 字节：mihomo 当成没写
        self.assertNotIn("flow", ob)

    def test_final_type_check_catches_anything_left(self):
        """A02 的兜底：转完的出站里只能有文字、整数、布尔、列表、表；漏了类型检查的字段在这里挡下（只跳过这个节点）。"""
        from generator import nodes as n
        with self.assertRaises(n.Unsupported):
            n._plain_json({"a": [1, {"b": 1.5}]}, "出站")
        with self.assertRaises(n.Unsupported):
            n._plain_json({"a": 1 << 64}, "出站")
        n._plain_json({"a": [1, "x", True, {"b": []}]}, "出站")

    def test_final_type_check_is_applied_to_every_node(self):
        """上一项只查了 _plain_json 自己；这里查转换时真的用了它：某个字段漏了类型检查、带出一个小数时，这个节点跳过，别的照常。"""
        from unittest import mock
        from generator import nodes as n
        real = n._dial

        def leaky(d, used, ob, *a, **k):
            real(d, used, ob, *a, **k)
            if d.get("name") == "bad":
                ob["leak"] = 1.5
        with mock.patch.object(n, "_dial", leaky):
            self.assertIn("写不进 sing-box 配置", self.both({"type": "trojan", "password": "p"}))

    def test_unexpected_error_skips_one_node(self):
        """A02 的另一道兜底：转换器没料到的异常（以前是 OverflowError）只跳过这一个节点、写进报告，别的节点照常生成。"""
        from unittest import mock
        from generator import nodes as n
        real = n.convert_one

        def boom(d, notes=None):
            if d.get("name") == "bad":
                raise OverflowError("cannot convert float infinity to integer")
            return real(d, notes)
        with mock.patch.object(n, "convert_one", boom):
            self.assertIn("字段缺失或格式错误（OverflowError", self.both({"type": "trojan", "password": "p"}))

    def test_duplicate_keys_only_in_the_proxies_that_take_effect(self):
        """F-N3 的合并这一半：被盖掉、mihomo 不读的那份 proxies 里有重复键时照样能读；生效的那份有重复时整份不转换
        （官方 mihomo 实测，handoff/notes/r22_gpt1206_probes.py）。"""
        if yaml.__version__ == "6.0.4":
            self.skipTest("PyYAML 6.0.4 自己的毛病：<<: [*a, *b] 该是排在前面的赢，它反过来了（6.0.3、6.0.5 都对）。换一个版本再跑")
        good = "{name: good, type: trojan, server: g.example.net, port: 443, password: p}"
        ok = ["base: &b\n  proxies:\n    - {name: x, name: y}\n<<: *b\nproxies:\n  - " + good + "\n",
              "a: &a\n  proxies:\n    - " + good + "\nb: &b\n  proxies:\n    - {name: x, name: y}\n<<: [*a, *b]\n"]
        for text in ok:
            self.assertEqual([p["name"] for p in load_clash_proxies(text)], ["good"], text)
        with self.assertRaises(ValueError):
            load_clash_proxies("a: &a\n  proxies:\n    - " + good + "\nb: &b\n  proxies:\n    - {name: x, name: y}\n<<: [*b, *a]\n")


class Review28SimpleDraft3(unittest.TestCase):
    """第 28 轮审核（r22 第三份送审稿的简易版审核，docs/08 第 28 轮）第一部分第 4 条和第二部分“SFA 能导入、未必能连”：
    一个坏节点不能拖累整批；官方 sing-box 读配置时就拒绝的值（TUIC 的 uuid、超出 Go 范围的时长）在转换时跳过这一个节点；
    两内核默认补法不同的 SNI / Host 照 mihomo 写明。官方程序的对照：handoff/notes/r22_draft3/r28_probes.py。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = "00000000-0000-4000-8000-000000000001"
    GOOD = {"name": "good", "type": "trojan", "server": "g.example.net", "port": 443, "password": "p"}

    def node(self, **kw):
        return one({"name": "n", **self.BASE, **kw})

    def both(self, bad):
        out, report, _ = convert([dict(self.GOOD), {"name": "bad", **self.BASE, **bad}])
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        return "\n".join(report)

    def test_tuic_uuid_forms_like_singbox(self):
        """sing-box（gofrs/uuid 的 FromString）认的写法照收，认不出的跳过；以前照抄，整份 SFA 配置启动不了。
        认哪些按官方 sing-box 1.14.1、1.12.0 逐个试出来（handoff/notes/r22_draft4/r28_probes.py 第 3 部分）。"""
        u = self.UUID
        for good in (u, u.upper(), u.replace("-", ""), "{" + u + "}", "urn:uuid:" + u, "{" + u.replace("-", "") + "}"):
            ob, rep = self.node(type="tuic", uuid=good, password="p")
            self.assertTrue(ob, (good, rep))
            self.assertEqual(ob["uuid"], good)
        from generator import verify
        ob = {"type": "tuic", "tag": "n", "server": "x.example.net", "server_port": 443, "password": "p", "tls": {"enabled": True}}
        for bad in ("u", u[:-1], u + "0", "URN:UUID:" + u, "urn:uuid:{" + u + "}", "{" + u, u.replace("-", "_")):
            rep = self.both({"type": "tuic", "uuid": bad, "password": "p"})
            # 转换器自己就要拦（它的说明里写 mihomo 怎么处理）；转换器漏了时，后面的写盘前检查也会让这个节点被跳过，
            # 只查共同的那半句分不出是哪一层拦的（2026-12-08 变异试跑 M316 没被发现，补了这一句）
            self.assertIn("uuid 不是合格的 UUID", rep, bad)
            self.assertIn("mihomo 当成全零", rep, bad)
            self.assertTrue(verify.node_problems(dict(ob, uuid=bad)), f"写盘前检查也要拦：{bad!r}")
            if len(bad) > 8:             # uuid 是登录凭据：写盘前检查的说明里不写出它（第 28 轮自查）
                self.assertNotIn(bad, "".join(verify.node_problems(dict(ob, uuid=bad))))
        for bad in ("", 123):            # 没写、不是文字：转换器另有说法
            self.assertIn("uuid", self.both({"type": "tuic", "uuid": bad, "password": "p"}), bad)
            self.assertTrue(verify.node_problems(dict(ob, uuid=bad)), f"写盘前检查也要拦：{bad!r}")
        self.assertEqual(verify.node_problems(dict(ob, uuid=u)), [])

    def test_durations_beyond_go_range_are_skipped(self):
        """mihomo 的整数秒 / 毫秒换成 sing-box 的时长；超出 Go 时长（纳秒的 int64，约 292 年）的，sing-box 读配置时报错。"""
        limit_s = ((1 << 63) - 1) // 10 ** 9
        tuic = {"type": "tuic", "uuid": self.UUID, "password": "p"}
        hy2 = {"type": "hysteria2", "password": "p", "ports": "20000-30000"}
        for kw, key, field, ok in (
                ({"type": "anytls", "password": "p", "udp": True}, "idle-session-timeout", "idle_session_timeout", f"{limit_s}s"),
                ({"type": "anytls", "password": "p", "udp": True}, "idle-session-check-interval", "idle_session_check_interval", f"{limit_s}s"),
                (tuic, "heartbeat-interval", "heartbeat", f"{((1 << 63) - 1) // 10 ** 6}ms"),
                (hy2, "hop-interval", "hop_interval", f"{limit_s}s")):
            val = int(ok.rstrip("ms"))
            ob, rep = self.node(**kw, **{key: val})
            self.assertEqual(ob[field], ok, rep)
            self.assertIn(f"{key}={val + 1} 太大", self.both({**kw, key: val + 1}))
            from generator import verify
            self.assertEqual(verify.node_problems(ob), [])
            unit = "ms" if ok.endswith("ms") else "s"
            self.assertTrue(verify.node_problems(dict(ob, **{field: f"{val + 1}{unit}"})), f"写盘前检查也要拦：{field}")
            self.assertTrue(verify.node_problems(dict(ob, **{field: "1.5s"})), "转换器只写整数")

    def test_node_that_fails_the_write_check_is_skipped_alone(self):
        """转换器每转一个节点就跑一遍写盘前检查的节点部分：有问题只跳过这一个，别的照常生成（以前空的 Host 列表转换器收下、
        写盘前检查不收，整份 SFA 配置都不生成）。"""
        from unittest import mock
        from generator import verify
        real = verify.node_problems
        # 第 33 轮 F10 起转换器传给这一步的名字是“第几项”（检查结果要能放进不带名字的那份报告），不是节点名
        with mock.patch.object(verify, "node_problems", lambda o: ["假的问题"] if o.get("tag") == "第 2 项" else real(o)):
            self.assertIn("过不了写盘前检查（假的问题）", self.both({"type": "trojan", "password": "p"}))
        # 空的 Host 列表：mihomo 当没写，这里也不写（以前写成 host: []，写盘前检查拒绝整份）
        vm = {"type": "vmess", "uuid": self.UUID, "cipher": "none"}
        ob, rep = self.node(**vm, network="http", **{"http-opts": {"path": ["/a"], "headers": {"Host": []}}})
        self.assertTrue(ob, rep)
        self.assertNotIn("host", ob["transport"])
        self.assertEqual(verify.node_problems(ob), [])

    def test_http_with_tls_is_skipped(self):
        """mihomo 的 http 伪装开了 TLS 是 TLS 里的 HTTP/1.1，sing-box 的 HTTP 传输带 TLS 时是 HTTP/2：没有等效写法，跳过；不带 TLS 的照转。"""
        for t in ({"type": "vmess", "uuid": self.UUID, "cipher": "none"}, {"type": "vless", "uuid": self.UUID}):
            self.assertIn("HTTP/2", self.both({**t, "tls": True, "network": "http", "http-opts": {"path": ["/a"]}}))
            ob, rep = self.node(**t, network="http", **{"http-opts": {"path": ["/a"]}})
            self.assertEqual(ob["transport"]["type"], "http", rep)
            self.assertNotIn("tls", ob)

    def test_ws_sni_and_host_filled_like_mihomo(self):
        """VMess、VLESS 没写 servername 时 mihomo 用 ws / httpupgrade 的 Host 当 SNI；Trojan 没写 Host 时 mihomo 用 SNI 当 Host。
        sing-box 两样都用服务器地址，服务器写 IP、靠 Host / SNI 找站点的节点以前在 SFA 上连不上。"""
        for t in ({"type": "vmess", "uuid": self.UUID, "cipher": "none"}, {"type": "vless", "uuid": self.UUID}):
            ob, rep = self.node(**t, tls=True, server="192.0.2.1", network="ws",
                                **{"ws-opts": {"path": "/w", "headers": {"host": "cdn.example.net"}}})
            self.assertEqual(ob["tls"].get("server_name"), "cdn.example.net")
            self.assertIn("当 SNI", rep)
            ob, rep = self.node(**t, tls=True, server="192.0.2.1", servername="sni.example.net", network="ws",
                                **{"ws-opts": {"path": "/w", "headers": {"Host": "cdn.example.net"}}})
            self.assertEqual(ob["tls"]["server_name"], "sni.example.net", "写了 servername 的照写的")
            ob, rep = self.node(**t, server="192.0.2.1", network="ws", **{"ws-opts": {"path": "/w", "headers": {"Host": "cdn.example.net"}}})
            self.assertNotIn("tls", ob, "不开 TLS 的不补 SNI")
        tr = {"type": "trojan", "password": "p", "server": "192.0.2.1", "sni": "cdn.example.net"}
        ob, rep = self.node(**tr, network="ws", **{"ws-opts": {"path": "/w"}})
        self.assertEqual(ob["transport"].get("headers"), {"Host": "cdn.example.net"})
        self.assertIn("当 Host", rep)
        ob, rep = self.node(**tr, network="ws", **{"ws-opts": {"path": "/w", "headers": {"Host": "h.example.net"}}})
        self.assertEqual(ob["transport"]["headers"], {"Host": "h.example.net"}, "写了 Host 的照写的")
        ob, rep = self.node(type="trojan", password="p", network="ws", **{"ws-opts": {"path": "/w"}})
        self.assertNotIn("headers", ob["transport"], "没写 sni：两边都用服务器地址，不用补")
        self.assertEqual(rep, "")

    def test_uot_version_checked_even_when_off(self):
        """mihomo 的 UoT 版本检查在“开没开”的外面：udp-over-tcp: false 时写了 5 也建不起这个节点。以前关着时不查。"""
        ss = {"type": "ss", "cipher": "aes-128-gcm", "password": "p"}
        for uot in (False, None):
            kw = {**ss, "udp-over-tcp-version": 5}
            if uot is not None:
                kw["udp-over-tcp"] = uot
            self.assertIn("没开 UoT 也一样", self.both(kw))
            ob, rep = self.node(**{**kw, "udp-over-tcp-version": 2})
            self.assertNotIn("udp_over_tcp", ob, rep)

    def test_unsafe_names_are_escaped_in_the_report(self):
        """节点名里有换行、控制字符、改变文字方向的字符时，报告里换成转义过的写法；配置里仍是原名（sing-box 的 JSON 本来就转义）。"""
        for name in ("a\nb", "a\x1b[2Jb", "a‮b", "a⁦b"):
            out, report, _ = convert([{"name": name, **self.BASE, "type": "trojan", "password": "p", "tls": False},
                                      {"name": name, **self.BASE, "type": "trojan", "password": "p"}])
            # 第 32 轮 R06：名字里有换行的不收（各端筛选正则和逐步分类对它的结果不一样），两条都写进报告
            self.assertEqual([o["tag"] for o in out], [] if "\n" in name else [name])
            text = "\n".join(report)
            self.assertNotIn(name, text)
            self.assertIn(json.dumps(name), text)
            self.assertEqual(len(report), 2, report)
        out, report, _ = convert([{"name": "日本 01 ✈", **self.BASE, "type": "trojan", "password": "p", "tls": False}])
        self.assertIn("提示 日本 01 ✈（trojan）", report[0], "普通名字照原样显示")


class SmallFixes20261208(unittest.TestCase):
    """2026-12-08 对比另一个 AI 的重写版时查出、使用者说“十处小修改，你就做吧”的其中三处（docs/08 第 30 轮）：
    第 4 处 Trojan 写了 network: h2 / http；第 5 处 VMess / VLESS 的 h2 没开 TLS；第 7 处 TUIC 心跳间隔 ≤ 0。
    依据都是官方源码（mihomo v1.19.31、sing-box v1.14.1），文件和行号写在 generator/nodes.py 里。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = "00000000-0000-4000-8000-000000000001"
    GOOD = {"name": "good", "type": "trojan", "server": "g.example.net", "port": 443, "password": "p"}

    def node(self, **kw):
        return one({"name": "n", **self.BASE, **kw})

    def both(self, bad):
        out, report, _ = convert([dict(self.GOOD), {"name": "bad", **self.BASE, **bad}])
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        return "\n".join(report)

    def test_trojan_h2_and_http_are_plain_trojan_like_mihomo(self):
        """mihomo 的 Trojan 只认 ws、grpc，写了 h2 / http 也按普通 TLS 连。以前 h2 转成 sing-box 的 HTTP/2 传输（SFA 上连不上），
        http 加 TLS 整个跳过（SFA 上少一个节点）。现在照 mihomo 转成普通 Trojan，报告里说明。ws、grpc 照旧转传输。"""
        for net, opts in (("h2", {"host": ["a.example.net"], "path": "/p"}), ("http", {"path": ["/p"], "method": "GET"})):
            ob, rep = self.node(type="trojan", password="p", network=net, **{f"{net}-opts": opts})
            self.assertTrue(ob, (net, rep))
            self.assertNotIn("transport", ob, net)
            self.assertTrue(ob["tls"]["enabled"], net)
            self.assertIn(f'network 写的是 "{net}"：mihomo 的 Trojan 只认 ws、grpc，写了这个也按普通 TLS 连', rep)
        ob, rep = self.node(type="trojan", password="p", network="ws", **{"ws-opts": {"path": "/w"}})
        self.assertEqual(ob["transport"]["type"], "ws")
        ob, rep = self.node(type="trojan", password="p", network="grpc", **{"grpc-opts": {"grpc-service-name": "g"}})
        self.assertEqual(ob["transport"]["type"], "grpc")

    def test_vmess_and_vless_h2_without_tls_are_skipped(self):
        """mihomo 的 h2 不开 TLS 时是明文 HTTP/2（h2c），sing-box 的 HTTP 传输不带 TLS 时是 HTTP/1.1：说的不是同一种话，跳过并报告。
        开了 TLS 的照旧转成 HTTP 传输。"""
        h2 = {"network": "h2", "h2-opts": {"host": ["a.example.net"], "path": "/p"}}
        for kind in ({"type": "vmess", "uuid": self.UUID, "cipher": "aes-128-gcm", "alterId": 0},
                     {"type": "vless", "uuid": self.UUID}):
            self.assertIn("h2c", self.both({**kind, **h2}), kind["type"])
            self.assertIn("h2c", self.both({**kind, **h2, "tls": False}), kind["type"])
            ob, rep = self.node(**kind, **h2, tls=True)
            self.assertTrue(ob, rep)
            self.assertEqual(ob["transport"]["type"], "http", kind["type"])

    def test_tuic_heartbeat_zero_or_negative_is_ten_seconds(self):
        """mihomo 把 heartbeat-interval ≤ 0 当成没写、用 10 秒（tuic.go 第 161–163 行）。以前负数原样写成“-5ms”交给 sing-box，
        0 不写。现在都照 mihomo 写 10000ms，报告里说明；正数照抄；没写的不写（交给 sing-box 自己的默认，docs/06）。"""
        tuic = {"type": "tuic", "uuid": self.UUID, "password": "p"}
        for hb in (0, -5, -1000):
            ob, rep = self.node(**tuic, **{"heartbeat-interval": hb})
            self.assertEqual(ob["heartbeat"], "10000ms", hb)
            self.assertIn(f"heartbeat-interval 写的是 {hb}", rep)
        ob, rep = self.node(**tuic, **{"heartbeat-interval": 3000})
        self.assertEqual((ob["heartbeat"], rep), ("3000ms", ""))
        ob, rep = self.node(**tuic)
        self.assertNotIn("heartbeat", ob)


class Review32Draft4(unittest.TestCase):
    """GPT 审核第四份送审稿（docs/08 第 32 轮）属实、在转换器里改的：R05 重复键的键名不再原样显示；R06 名字不是文字、
    名字里有换行时只跳过这一个节点（以前整批停下 / 两边分组对不上），两份报告共用转义；R07 sing-box 里是 Go 的 int 的字段
    按 32 位范围检查（以前 2^63 转换、写盘前检查都放过，官方 sing-box 1.14.1、1.12.0 读配置就报错）。"""
    BASE = {"server": "x.example.net", "port": 443}
    UUID = "00000000-0000-4000-8000-000000000001"
    GOOD = {"name": "good", "type": "trojan", "server": "g.example.net", "port": 443, "password": "p"}

    def test_duplicate_key_names_are_not_echoed(self):
        """R05：重复键报错以前把键名原样写出来——键名也是订阅里的原文（审核方用一个标记键名复现）。现在只显示常见字段名。"""
        from generator.nodes import SafeError
        for key, shown in (("MARKER-SECRET-KEY", False), ("password", True), ("smux", True)):
            text = f"proxies:\n  - {{name: n, type: ss, {key}: 1, {key}: 2}}\n"
            with self.assertRaises(SafeError) as cm:
                load_clash_proxies(text)
            msg = str(cm.exception)
            self.assertNotIn("SECRET", msg)
            if shown:
                self.assertIn(key, msg)
            else:
                self.assertIn("键名是订阅里写的，不显示", msg)

    def test_name_that_is_not_text_skips_only_that_node(self):
        """R06：名字误写成映射（审核方的例子：以日期为键）、数字、列表时，以前格式化名字就抛 TypeError，整次生成退出、正常节点也没导出。"""
        text = "proxies:\n  - {name: good, type: trojan, server: g.example.net, port: 443, password: p}\n" \
               "  - {name: {2024-01-01: SECRET-x}, type: trojan, server: x.example.net, port: 443, password: p}\n" \
               "  - {name: 5, type: trojan, server: x.example.net, port: 443, password: p}\n" \
               "  - {name: [a], type: trojan, server: x.example.net, port: 443, password: p}\n" \
               "  - {type: trojan, server: x.example.net, port: 443, password: p}\n"
        out, report, _ = convert(load_clash_proxies(text))
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        text_r = "\n".join(report)
        self.assertNotIn("SECRET", text_r)
        for i, typ in ((2, "dict"), (3, "int"), (4, "list")):
            self.assertIn(f"跳过第 {i} 项（trojan）：名称不是文字（{typ}）", text_r)

    def test_names_with_line_breaks_are_skipped(self):
        """R06：名字里有换行（\\n、\\r、U+2028 等）时，逐步分类看整个名字，各端筛选正则里的“.”不匹配换行，两边分到的地区不一样
        （审核方复现：“香港\\n01”逐步分类是香港、筛选正则哪个都不进）。不收、写进报告（报告里转义）。"""
        for name in ("香港\n01", "香港\r01", "香港 01", "香港\x8501", "香港\x0b01"):
            out, report, _ = convert([dict(self.GOOD), {"name": name, **self.BASE, "type": "trojan", "password": "p"}])
            self.assertEqual([o["tag"] for o in out], ["good"], (name, report))
            self.assertEqual(len(report), 1, report)
            self.assertIn("名称里有换行", report[0])
            self.assertNotIn(name, report[0])
            self.assertEqual(len(report[0].splitlines()), 1, "报告还是一行")

    def test_region_report_escapes_names(self):
        """R06：节点分组报告（regions.render_report）以前用原名，换行把一行拆成两行、改变文字方向的字符让一行颠倒。现在和转换报告
        共用 regions.shown_name：只转义不安全的字符，中文照常显示。"""
        from generator import regions
        m, _ = model_and_plan()
        names = ["香港 01", "日本‮01", "美国\x1b[2J01"]
        lines, _ = regions.render_report(m.region_spec, names, show_all=True)
        text = "\n".join(lines)
        self.assertIn("香港 01", text)
        self.assertNotIn("‮", text)
        self.assertNotIn("\x1b", text)
        self.assertIn('"日本\\u202e01"', text)
        self.assertIn('"美国\\u001b[2J01"', text)
        self.assertEqual(regions.shown_name("香港 01"), "香港 01")
        self.assertEqual(regions.shown_name('a"\\\n'), '"a\\"\\\\\\n"')

    def test_go_int_fields_are_bounded(self):
        """R07：VMess 的 alterId、AnyTLS 的 min-idle-session、smux 的 max-connections / min-streams / max-streams、Hysteria2 的 up / down，
        在 sing-box 里是 Go 的 int。以前已经是整数就照抄，2^63 转换、写盘前检查都放过；官方 sing-box 1.14.1、1.12.0 读配置时报
        cannot unmarshal number，整份配置启动不了（docs/08 第 32 轮，本机实测）。现在按 32 位范围检查，超出的只跳过这一个节点。"""
        from generator import verify
        from generator.nodes import SINGBOX_INT_MAX, SINGBOX_INT_MIN
        self.assertEqual((SINGBOX_INT_MIN, SINGBOX_INT_MAX), (-2 ** 31, 2 ** 31 - 1))
        vm = {"type": "vmess", "uuid": self.UUID, "cipher": "auto"}
        ss = {"type": "ss", "cipher": "aes-128-gcm", "password": "p"}
        any_ = {"type": "anytls", "password": "p", "udp": True}
        hy = {"type": "hysteria2", "password": "p"}
        cases = [(vm, "alterId", "alter_id", None), (any_, "min-idle-session", "min_idle_session", None),
                 (hy, "up", "up_mbps", None), (hy, "down", "down_mbps", None)]
        for k in ("max-connections", "min-streams", "max-streams"):
            cases.append((ss, k, k.replace("-", "_"), "smux"))
        for base, key, field, nest in cases:
            for value, ok in ((2 ** 63, False), (2 ** 31, False), (2 ** 31 - 1, True), (8, True)):
                d = {**base, "smux": {"enabled": True, key: value}} if nest else {**base, key: value}
                out, report, _ = convert([dict(self.GOOD), {"name": "n", **self.BASE, **d}])
                tags = [o["tag"] for o in out]
                if base is hy and value == 2 ** 63:
                    # Hysteria2 的带宽超出 64 位时 mihomo 读成 0、等于没写（以前就照这个转换：不写这个字段，报告里提一句）
                    self.assertEqual(tags, ["good", "n"], report)
                    self.assertNotIn(field, out[1])
                    self.assertIn("mihomo 读成 0", "\n".join(report))
                    continue
                if not ok:
                    self.assertEqual(tags, ["good"], (key, value, report))
                    # 要是转换器自己拦下的（报告里写订阅里的键名）；只靠后面的写盘前检查（写 sing-box 的字段名）兜住不算
                    own = f"{key} 换算成 Mbps 是 {value}，超出" if base is hy else f"{key} 是 {value}，超出"
                    self.assertIn(own, "\n".join(report), (key, value))
                    self.assertIn("超出 sing-box 的整数范围", "\n".join(report), (key, value))
                    continue
                self.assertEqual(tags, ["good", "n"], (key, value, report))
                ob = out[1]
                got = ob["multiplex"][field] if nest else ob[field]
                self.assertEqual(got, value, (key, value))
                self.assertEqual(verify.node_problems(ob), [], (key, value))
                # 写盘前检查：同一个出站把值改大就报（转换器以外的来源也拦得住）
                big = json.loads(json.dumps(ob))
                (big["multiplex"] if nest else big)[field] = 2 ** 63
                self.assertTrue(any(field in p and "整数范围" in p for p in verify.node_problems(big)), (key, verify.node_problems(big)))


class Review33Draft5(unittest.TestCase):
    """2026-12-12 GPT 审核第五份送审稿（docs/08 第 33 轮）：F07 不是代理节点的类型、F09 写不成 UTF-8 的字符、
    F10 报告不回显订阅里的值、F12 写盘前检查补端口和布尔值。每一层单独核对：转换器自己拦下（报告里写订阅里的键名），
    不靠后面的写盘前检查兜住。"""
    GOOD = {"name": "good", "type": "trojan", "server": "g.example.net", "port": 443, "password": "p"}
    BASE = {"type": "ss", "server": "x.example.net", "port": 443, "cipher": "aes-128-gcm", "password": "p"}

    def test_unencodable_text_skips_only_that_node(self):
        """F09：订阅里写成 "\\ud800" 这种转义的孤立代理码位，PyYAML 收下、mihomo（go.yaml.in/yaml/v3 v3.0.5）整份订阅读不进来。
        以前一路带到写盘，算摘要时 UnicodeEncodeError，整次生成退出、一个私密文件也没写。现在转换器只跳过这一个节点，报告写字段位置、不写值。"""
        text = "\n".join(["proxies:",
                          "  - {name: good, type: trojan, server: g.example.net, port: 443, password: p}",
                          '  - {name: "日本 \\ud800", type: trojan, server: g.example.net, port: 443, password: p}',
                          '  - {name: u, type: socks5, server: g.example.net, port: 1080, username: "\\udc00x", password: p}',
                          '  - {name: k, type: trojan, server: g.example.net, port: 443, password: p, ws-opts: {headers: {"\\ud801": a}}}'])
        ps = load_clash_proxies(text)
        self.assertEqual(len(ps), 4)
        out, report, _ = convert(ps)
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        joined = "\n".join(report)
        joined.encode("utf-8")              # 报告本身写得成 UTF-8
        self.assertIn("跳过第 2 项：字段 name", joined)
        self.assertIn("跳过第 3 项：字段 username", joined)
        self.assertIn("跳过第 4 项：字段 ws-opts.headers", joined)
        self.assertIn("mihomo", joined)
        from generator.nodes import unencodable
        from generator import regions
        self.assertIsNone(unencodable({"a": ["b", {"c": "d"}]}))
        # 报告里显示名字时转义（写不成 UTF-8 的字也转义）：用断言判，不让 encode 抛错（变异检查分得出断言失败和报错）
        self.assertIsNone(unencodable(regions.shown_name("日本 \ud800")))
        self.assertIn("\\ud800", regions.shown_name("日本 \ud800"))
        self.assertEqual(unencodable({"ws-opts": ["b", {"path": "\udfff"}]}), "ws-opts[1].path")
        self.assertEqual(unencodable({"MARKER-KEY": "\udfff"}), "某个键", "不认识的键名不写出来")

    def test_report_does_not_echo_values(self):
        """F10：值读歪了（列表、日期、表）的报告以前把值原样写出来，密码就出现在报告里；Python 自己的错误信息也常带着值。
        现在只写类型、长度，非凭据的短词（network 这类）才照写；没料到的错误只写错误的种类。"""
        marker = "MARKER-ZZ9-SECRET"
        nodes = [dict(self.GOOD),
                 {"name": "a", **self.BASE, "password": [marker]},
                 {"name": "b", **self.BASE, "password": {"k": marker}},
                 {"name": "c", "type": "vless", "server": "x.example.net", "port": 443, "uuid": marker, "flow": marker},
                 {"name": "d", "type": "trojan", "server": "x.example.net", "port": 443, "password": "p", "network": marker},
                 {"name": "e", "type": "trojan", "server": "x.example.net", "port": 443, "password": "p",
                  "reality-opts": {"public-key": marker, "short-id": marker + "zz"}},
                 {"name": "f", "type": "trojan", "server": "x.example.net", "port": 443, "password": "p", marker: 1}]
        out, report, _ = convert(nodes)
        joined = "\n".join(report)
        self.assertEqual([o["tag"] for o in out], ["good"], joined)
        self.assertNotIn("MARKER", joined)
        self.assertIn("跳过 a（ss）：缺少必填字段 password", joined)
        self.assertIn("跳过 d（trojan）：不支持的传输 network=17 个字符的文字", joined)
        self.assertIn("跳过 f（trojan）：存在未映射的参数  1 个键名不显示", joined)
        # 不带名字的那份：每行“第几项（类型）”，没有名字
        share = []
        out, report, _ = convert(nodes, share=share)
        self.assertEqual(len(share), len(report))
        self.assertTrue(all(x.startswith("第 ") for x in share), share)
        self.assertIn("第 5 项（trojan）：跳过：不支持的传输 network=17 个字符的文字", share)
        self.assertFalse(any("MARKER" in x for x in share))
        # 名字只出现在给自己看的那份
        out, report, _ = convert([{"name": "我家 Wi-Fi 专用", **self.BASE, "udp": "on"}], share=share)
        self.assertIn("我家 Wi-Fi 专用", report[0])
        self.assertNotIn("我家", share[-1])
        self.assertEqual(share[-1], '第 1 项（ss）：跳过：udp 应该是 true / false，订阅里写的是 "on"（mihomo 也读不了这种写法）')
        # 没料到的错误：只写种类
        from unittest import mock
        with mock.patch("generator.nodes.convert_one", side_effect=ValueError("invalid literal " + marker)):
            out, report, _ = convert([dict(self.GOOD)])
        self.assertEqual(out, [])
        self.assertIn("ValueError，详情不显示", report[0])
        self.assertNotIn("MARKER", report[0])

    def test_non_proxy_types_are_named(self):
        """F07：mihomo 的订阅里可以写 direct、dns、reject、rematch（v1.19.31 adapter/parser.go），不是代理节点。
        以前报“缺少必填字段 server”，看不出它其实是直连这类条目；写了 server 的还会往下走。现在直接说类型。"""
        nodes = [dict(self.GOOD)] + [{"name": f"香港 {i}", "type": t, "server": "x.example.net", "port": 443}
                                     for i, t in enumerate(("direct", "DNS", "reject", "rematch"))]
        out, report, _ = convert(nodes)
        self.assertEqual([o["tag"] for o in out], ["good"], report)
        for t in ("direct", "dns", "reject", "rematch"):
            self.assertTrue(any(f"类型是 {t}，不是代理节点" in r for r in report), (t, report))

    def test_second_check_ports_and_bools(self):
        """F12：写盘前检查（转换器每转一个节点也跑）以前不查 server_port；max_early_data、udp_over_tcp.version 是 True 时也放过
        （Python 里 True 是整数 1）。sing-box 读到这种出站整份配置起不来。"""
        from generator import verify
        out, report, _ = convert([dict(self.GOOD)])
        ob = out[0]
        self.assertEqual(verify.node_problems(ob), [])
        # 没写 server_port 不报：Hysteria2 换端口时只写 server_ports
        for bad in (65536, 0, -1, True, "443", 443.0):
            o = json.loads(json.dumps(ob))
            o["server_port"] = bad
            self.assertTrue(any("server_port" in p for p in verify.node_problems(o)), (bad, verify.node_problems(o)))
        for good in (1, 65535):
            o = dict(ob, server_port=good)
            self.assertEqual(verify.node_problems(o), [], good)
        o = dict(ob, transport={"type": "ws", "path": "/", "max_early_data": True})
        self.assertTrue(any("max_early_data" in p for p in verify.node_problems(o)), verify.node_problems(o))
        out, report, _ = convert([{"name": "s", **self.BASE, "udp-over-tcp": True}])
        self.assertTrue(out, report)
        o = json.loads(json.dumps(out[0]))
        self.assertEqual(verify.node_problems(o), [])
        o["udp_over_tcp"] = {"enabled": True, "version": True}
        self.assertTrue(any("udp_over_tcp" in p for p in verify.node_problems(o)), verify.node_problems(o))
        # 检查结果也不回显值（转换器每转一个节点就跑这一步，结果写进报告）
        o = dict(ob, tls={"enabled": True, "alpn": "MARKER-ALPN"})
        got = verify.node_problems(o)
        self.assertTrue(any("tls.alpn" in p for p in got), got)
        self.assertFalse(any("MARKER" in p for p in got), got)
        # 选择组、自动测速组、直连、拒绝不带端口，不查
        for t in ("selector", "urltest", "direct", "block"):
            self.assertFalse(any("server_port" in p for p in verify.node_problems({"type": t, "tag": "x"})), t)


if __name__ == "__main__":
    unittest.main()
