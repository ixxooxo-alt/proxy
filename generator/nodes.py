"""把 Clash / mihomo 格式的订阅（proxies 列表）转换为 sing-box 出站。
原则：不支持的协议或参数一律报告并跳过该节点——不静默删除关键参数、不改变协议、不放宽 TLS 校验。
两个内核对同一参数的缺省值不同时（例如 v2ray-plugin 的 mux / host），显式写出 mihomo 的取值，不靠“都省略”。
订阅内容只在用户本机处理，产物写入 dist/private/，不进入公开产物。"""
from __future__ import annotations

import base64
import datetime
import json
import math
import re
import urllib.request
from typing import Dict, List, Tuple

import yaml

COMMON_IGNORED = {"name", "type", "server", "port"}
# mihomo 订阅里能写、但不是代理节点的类型（v1.19.31 adapter/parser.go 的 ParseProxy：direct、dns、reject、rematch）。
# 转换器不收（convert_one 里“不支持的协议类型”）；节点分组报告里单独列出来（第 33 轮 F07）
MIHOMO_NON_PROXY_TYPES = frozenset({"direct", "dns", "reject", "rematch"})


class Unsupported(Exception):
    pass


# ---------------------------------------------------------------------------
# 报告里怎么提到订阅里的值（第 33 轮 F10）：转换报告是私密文件，但使用者会照 docs/09 把跳过的那一行发出去。
# 以前很多报告直接写出订阅里的原值：密码写成列表、日期时，报告里就是密码本身（GPT 用一个无害的标记复现）。
# 现在只写“是什么样的值”（类型、长度）；只有不是凭据、不是地址的字段（加密方式、传输方式这类），而且值是一个短词时，才写出值本身
# ---------------------------------------------------------------------------

# 字段名里有这些字（或者按 - . _ 拆开以后有这些段）的，值可能是凭据、地址或者带凭据的路径：一律不写出值
_SECRET_SUBSTR = ("pass", "key", "token", "secret", "auth", "uuid", "user", "psk", "path", "host", "server", "sni", "header",
                  "cert", "url", "reserved", "name")
_SECRET_PARTS = {"ip", "id", "sid", "ca", "peer"}
# 值是数字写法时可以写出来的字段（速率、端口、换端口间隔、版本号）：写错了的“100 Mpbs”“70000”这类，写出来便于对照
_NUMERIC_KEYS = ("up", "down", "ports", "port", "hop-interval", "version", "udp-over-tcp-version", "heartbeat-interval")
_NUMERIC_TEXT = re.compile(r"[0-9][0-9 .:,/-]{0,19}(?:\s*[KMGkmg]?bps)?")


def _desc(v) -> str:
    """一个值“是什么样的”，不写出值本身。"""
    if v is None:
        return "空值（null）"
    if isinstance(v, bool):
        return "true / false"
    if isinstance(v, int):
        return "整数"
    if isinstance(v, float):
        return "小数"
    if isinstance(v, str):
        return f"{len(v)} 个字符的文字"
    if isinstance(v, list):
        return f"列表（{len(v)} 项）"
    if isinstance(v, dict):
        return f"键值表（{len(v)} 项）"
    if isinstance(v, (datetime.date, datetime.datetime, datetime.time)):
        return "日期或时间"
    return f"{type(v).__name__} 类型的值"


def _val(v, key: str) -> str:
    """报告里提到字段 key 的值：不是凭据、地址类的字段，值是整数、true / false，或者是固定词表里的选项词（传输方式、加密方式、
    指纹名这类，_SHOWABLE_VALUES）时写出来（加引号）；速率、端口这几个字段的值是数字写法时也写。别的只写它是什么样的值（_desc）。
    第 33 轮 F10：以前“像短词”的值都写（字母、数字、连字符，40 个字以内），密码这种写法也像短词——
    订阅把密码错放进 network 这类字段时会写进报告。现在报告里的字只来自固定的词表。"""
    k = key.lower()
    if not any(h in k for h in _SECRET_SUBSTR) and not set(re.split(r"[^a-z0-9]+", k)) & _SECRET_PARTS:
        if isinstance(v, bool) or v is None:
            return json.dumps(v)
        if isinstance(v, int):
            return str(v)
        if isinstance(v, str) and (v.lower() in _SHOWABLE_VALUES
                                   or (k.rsplit(".", 1)[-1] in _NUMERIC_KEYS and _NUMERIC_TEXT.fullmatch(v))):
            return json.dumps(v, ensure_ascii=False)
    return _desc(v)


def _key_label(k) -> str:
    """报告里提到订阅里的一个键：是固定词表里的字段名才写出来，否则写“某个键”（键名也是订阅写的，可能是任意文字）。"""
    return k if isinstance(k, str) and k in _KNOWN_KEYS else "某个键"


def _keys_shown(keys) -> str:
    """不支持的字段名：固定词表里的字段名（_KNOWN_KEYS）照写；别的（有人把整条链接、密码写成了键）只写有几个。"""
    shown, hidden = [], 0
    for k in sorted(keys, key=str):
        if isinstance(k, str) and k in _KNOWN_KEYS:     # 第 33 轮 F10：以前“像字段名”的都写，密码这种写法也像
            shown.append(k)
        else:
            hidden += 1
    return "、".join(shown) + (f"{'，另有' if shown else ''} {hidden} 个键名不显示（键名是订阅里写的）" if hidden else "")


def unencodable(obj, where: str = "") -> str | None:
    """obj（订阅里的一个节点）里第一处写不成 UTF-8 的文字（孤立的代理码位，例如订阅里写成 "\\uD800" 这种转义）在哪：
    返回字段的位置（不写出值），都能写时返回 None。键名也查（第 33 轮 F09：以前这种名字、用户名一路带到写盘，
    算私密清单的摘要时 UnicodeEncodeError，整次生成退出，一个私密文件也没写）。"""
    def bad(x):
        try:
            x.encode("utf-8")
            return False
        except UnicodeEncodeError:
            return True
    if isinstance(obj, str):
        return where or "（值）" if bad(obj) else None
    if isinstance(obj, list):
        for i, x in enumerate(obj):
            got = unencodable(x, f"{where}[{i}]")
            if got:
                return got
    if isinstance(obj, dict):
        for k, x in obj.items():
            ks = _key_label(k) if isinstance(k, str) and not bad(k) else "（一个写不出来的键）"
            if isinstance(k, str) and bad(k):
                return f"{where}.{ks}" if where else ks
            got = unencodable(x, f"{where}.{ks}" if where else str(ks))
            if got:
                return got
    return None


def _take(d: dict, used: set, key: str, default=None):
    used.add(key)
    return d.get(key, default)


def _bool_value(v, key: str) -> bool:
    """布尔字段只认真正的 true / false（和整数：mihomo 的解码器开着弱类型，整数按非零为真）。
    带引号的 "false" 在 Python 里是真，以前会被当成开启——例如 skip-cert-verify: "false" 反而跳过证书校验；
    mihomo 读到字符串直接报错（v1.19.31 common/structure/structure.go 的 decodeBool），这里也跳过这个节点（全项目复核 F02）。"""
    if isinstance(v, bool):
        return v
    if isinstance(v, int):
        return v != 0
    # 布尔字段的值不是凭据：短词照写（字段名里可能有 cert 这类字，不按字段名判）
    raise Unsupported(f"{key} 应该是 true / false，订阅里写的是 {_val(v, 'flag')}（mihomo 也读不了这种写法）")


def _bool(d: dict, used: set, key: str, default: bool = False) -> bool:
    used.add(key)
    v = d.get(key)
    return default if v is None else _bool_value(v, key)


def _text(v, key: str) -> str:
    """文字字段（密码、UUID、用户名、SNI、short-id……）。订阅里没加引号时，YAML 会把一些写法读成别的类型（第二份全项目复核 C3）：
      - 整数照 mihomo 写成十进制：mihomo 也是先读成整数（go.yaml.in/yaml/v3 v3.0.5 的 resolve.go；0123 这种也按八进制读成 83），
        再转成文字（common/structure/structure.go 的 decodeString，FormatInt），两边得到同一个值；
      - 小数、true / false、日期：mihomo 要么报错、要么写成科学计数法（同一个 decodeString），读不出订阅里原来的字，跳过这个节点。
    订阅按 mihomo 的读法解析（load_clash_proxies），yes / no / on / off 这类词在两边都是文字，不会变成 True / False。"""
    if isinstance(v, str):
        return v
    if isinstance(v, int) and not isinstance(v, bool):
        return str(v)
    # 不写出值：这类字段多是密码、UUID 这种凭据（第 33 轮 F10）
    raise Unsupported(f"{key} 读出来是{_desc(v)}，不是文字（订阅里没加引号）：mihomo 读这种写法会报错或者改成别的字，"
                      "这里不猜，请在订阅里给它加上引号")


def _req(d: dict, used: set, key: str) -> str:
    """必填字段：不存在、为 null 或空字符串都报告，不能写成 "None" 或空凭据（审核 F12）。"""
    used.add(key)
    v = d.get(key)
    if v is None or (isinstance(v, str) and not v.strip()) or isinstance(v, (dict, list, bool)):
        raise Unsupported(f"缺少必填字段 {key}")
    return _text(v, key)


def _text_list(v, key: str) -> list:
    """mihomo 里类型是“文字列表”（[]string）的字段：alpn、h2-opts.host、http-opts.path、http-opts.headers 的每个值。
    mihomo 的解码器要求订阅里写的就是列表（common/structure/structure.go 的 decodeSlice：不是列表就报 is not a slice，
    这个节点建不起来），列表里每一项再按文字读（_text）。以前写成单个字符串时：alpn 包成一项、h2 的 host 用 list() 拆成了
    一个个字符（GPT 审核 r22 第二份送审稿 A03），列表里的日期、小数原样写进 sing-box 配置（A02：写盘时报错，整份 SFA 配置都不生成）。
    列表里留空的项（YAML 读成 null）mihomo 当成空文字，sing-box 拿到空文字的 ALPN、Host 没有意义，这里跳过这个节点。"""
    if not isinstance(v, list):
        raise Unsupported(f"{key} 要写成列表，订阅里写的是{_desc(v)}"
                          "（mihomo 读到不是列表的值会报错，建不起这个节点）")
    out = []
    for i, x in enumerate(v):
        if x is None or x == "":
            raise Unsupported(f"{key} 的第 {i + 1} 项是空的")
        out.append(_text(x, f"{key}[{i}]"))
    return out


def _text_map(v, key: str) -> dict:
    """mihomo 里类型是“文字到文字”（map[string]string）的请求头：键和值都按文字读（_text）；不是键值表就跳过这个节点。"""
    if not isinstance(v, dict):
        raise Unsupported(f"{key} 要写成键值表，订阅里写的是{_desc(v)}")
    return {_text(k, f"{key} 的键"): _text(x, f"{key} 里 {_key_label(k)} 的值") for k, x in v.items()}


# ---------------------------------------------------------------------------
# Go 的整数读法（strconv.ParseUint / ParseInt，基数 0）。订阅读法（go_plain_scalar）和整数字段（_go_int）共用
# ---------------------------------------------------------------------------

def _go_underscore_ok(s: str) -> bool:
    """Go strconv 的 underscoreOK：下划线只能夹在数字之间，或者紧跟在 0b / 0o / 0x 前缀后面（后面还得是数字）。"""
    saw, i, hexa = "^", 0, False
    if s[:1] in ("+", "-"):
        s = s[1:]
    if len(s) >= 2 and s[0] == "0" and s[1].lower() in "box":
        i, saw, hexa = 2, "0", s[1].lower() == "x"
    for c in s[i:]:
        if "0" <= c <= "9" or (hexa and c.isascii() and "a" <= c.lower() <= "f"):
            saw = "0"
        elif c == "_":
            if saw != "0":
                return False
            saw = "_"
        elif saw == "_":
            return False
        else:
            saw = "!"
    return saw != "_"


def _go_parse_uint(s: str, base: int = 0, bits: int = 64):
    """Go 的 strconv.ParseUint(s, base, bits)：读得出返回整数，写法不对或越界返回 None。
    基数 0 时：0b / 0o / 0x 前缀（后面至少一位）、0 开头按八进制、别的按十进制；下划线按 underscoreOK。"""
    if not s:
        return None
    s0, base0 = s, base == 0
    if base0:
        base = 10
        if s[0] == "0":
            if len(s) >= 3 and s[1].lower() in "box":
                base, s = {"b": 2, "o": 8, "x": 16}[s[1].lower()], s[2:]
            else:
                base, s = 8, s[1:]
    n, underscores, limit = 0, False, (1 << bits) - 1
    for c in s:
        if c == "_" and base0:
            underscores = True
            continue
        if "0" <= c <= "9":
            d = ord(c) - 48
        elif c.isascii() and c.isalpha():
            d = ord(c.lower()) - 87
        else:
            return None
        if d >= base:
            return None
        n = n * base + d
        if n > limit:
            return None
    if underscores and not _go_underscore_ok(s0):
        return None
    return n


def _go_parse_int(s: str, base: int = 0, bits: int = 64):
    """Go 的 strconv.ParseInt(s, base, bits)：前面可以有一个 + 或 -，其余同 _go_parse_uint，按有符号 64 位核对范围。"""
    if not s:
        return None
    neg = s[0] == "-"
    un = _go_parse_uint(s[1:] if s[0] in "+-" else s, base, bits)
    if un is None:
        return None
    cutoff = 1 << (bits - 1)
    if (not neg and un >= cutoff) or (neg and un > cutoff):
        return None
    return -un if neg else un


def _go_int(v, key: str) -> int:
    """mihomo 的整数字段（端口、alterId 等；common/structure/structure.go 的 decodeInt，解码器开着弱类型）：整数照用；
    小数去掉小数部分；文字按 Go 的 ParseInt(基数 0) 读——"0100" 是八进制 64、"0x01bb" 是 443、"08" 读不出来；
    true / false 读不了（mihomo 报错）。以前直接用 Python 的 int()：布尔当成 1，"0100" 当成十进制 100，"0x01bb" 读不出来
    （GPT 审核 r22 送审稿 R22-F14，另一个 AI 的 F03）。"""
    if isinstance(v, bool):
        raise Unsupported(f"{key} 应该是数字，订阅里写的是 true / false（mihomo 也读不了这种写法）")
    if isinstance(v, int):
        return v
    if isinstance(v, float) and math.isfinite(v):
        return int(v)
    if isinstance(v, str):
        n = _go_parse_int(v)
        if n is not None:
            return n
    raise Unsupported(f"{key} 写成了 {_val(v, key)}，按 mihomo 的读法读不出数字")


# sing-box 里是 Go 的 int 的字段（第 32 轮 R07）：VMess 的 alter_id、AnyTLS 的 min_idle_session、multiplex 的
# max_connections / min_streams / max_streams（1.14.1、1.12.0 的 option/vmess.go、anytls.go、multiplex.go 都是 int），
# Hysteria2 的 up_mbps / down_mbps（option/hysteria2.go 也是 int）。以前已经是整数的就照抄：2^63 这种值转换、写盘前检查都放过，
# 官方 sing-box 1.14.1、1.12.0 读配置时报 cannot unmarshal number，整份配置启动不了（这里实测，docs/08 第 32 轮）。
# Go 的 int 在 64 位系统上是 64 位、32 位系统上只有 32 位，这里保守按 32 位：大到这个程度的值本来就不合理
SINGBOX_INT_MIN, SINGBOX_INT_MAX = -(1 << 31), (1 << 31) - 1


def singbox_int_problem(v) -> str | None:
    """合格返回 None。转换器和写盘前检查共用。"""
    if isinstance(v, bool) or not isinstance(v, int):
        return f"不是整数（{type(v).__name__}）"
    if not SINGBOX_INT_MIN <= v <= SINGBOX_INT_MAX:
        return f"是 {v}，超出 sing-box 的整数范围（保守按 32 位：{SINGBOX_INT_MIN}–{SINGBOX_INT_MAX}）"
    return None


def _singbox_int(v, key: str) -> int:
    n = _go_int(v, key)
    why = singbox_int_problem(n)
    if why:
        raise Unsupported(f"{key} {why}：sing-box 读配置时报错，整份配置启动不了")
    return n


# SS2022 的密钥（GPT 审核 r22 送审稿 R22-F07）：sing-box 1.14.1、1.12.0 都用 sing-shadowsocks2 v0.2.1，
# shadowaead_2022/method.go 的 NewMethod 把 password 按冒号分段，每段按标准 base64 解（要补齐 =），解出来 aes-128-gcm 要 16 字节、
# 另两种要 32 字节，chacha20-poly1305 只能有一段。不合就在建出站时报错（decode key / bad key length），整份配置启动不了。
# 以前只看加密方式在不在表里、密码非空，写盘前检查也放过（官方程序实测：两个版本的 check 都报 FATAL）
SS2022_KEY_BYTES = {"2022-blake3-aes-128-gcm": 16, "2022-blake3-aes-256-gcm": 32, "2022-blake3-chacha20-poly1305": 32}


def ss2022_key_problem(method: str, password) -> str | None:
    """合格返回 None，否则返回原因（不带密钥本身）。不是 SS2022 的加密方式时返回 None。转换器和写盘前检查共用。"""
    size = SS2022_KEY_BYTES.get(method)
    if size is None:
        return None
    if not isinstance(password, str):
        return "密钥不是文字"
    parts = password.split(":")
    if method == "2022-blake3-chacha20-poly1305" and len(parts) > 1:
        return "chacha20-poly1305 不支持用冒号连起来的多段密钥"
    for i, part in enumerate(parts, 1):
        try:
            key = base64.b64decode(part.replace("\r", "").replace("\n", ""), validate=True)
        except ValueError:
            return f"第 {i} 段不是标准 base64（字符不对或没有补齐 =）"
        if len(key) != size:
            return f"第 {i} 段解出来是 {len(key)} 字节，{method} 要 {size} 字节"
    return None


# packet-encoding（VMess、VLESS 的 UDP 封装）：mihomo 把 packet 当成 packetaddr 的别名（v1.19.31 adapter/outbound/vmess.go、vless.go），
# sing-box 1.14.1、1.12.0 只认空、packetaddr、xudp，别的值在建立出站时报 unknown packet encoding（protocol/vmess、vless 的 outbound.go）。
# 以前原样写进去，配置生成成功、SFA 却建不起这个出站（全项目复核 F03）
PACKET_ENCODING = {"packetaddr": "packetaddr", "packet": "packetaddr", "xudp": "xudp"}


def _packet_encoding(d: dict, used: set, default: str | None) -> str | None:
    pe = _take(d, used, "packet-encoding")
    if pe is None or pe == "":
        return default
    if pe not in PACKET_ENCODING:
        raise Unsupported(f"packet-encoding={_val(pe, 'packet-encoding')}：sing-box 只认 packetaddr、xudp（mihomo 另把 packet 当成 packetaddr），无法确定原意")
    return PACKET_ENCODING[pe]


# 原样写给 sing-box、取值有限的字段（全项目复核 F03 的同一类，2026-11-18）：sing-box 1.14.1、1.12.0 建出站时只认下面这些，
# 别的取值报错，整份配置都启动不了（不只是少一个节点）。取值表是拿两个官方程序逐个跑 sing-box check 得来的
# （handoff/notes/r22_singbox_enum_sweep.out）。不在表里的跳过这个节点、写进报告。例如 mihomo 文档列着的 aes-128-ccm、
# chacha8-ietf-poly1305、lea-128-gcm 等加密方式，mihomo 认的 chrome120、firefox120、safari16 指纹，sing-box 都不认
SS_METHODS = {"aes-128-gcm", "aes-192-gcm", "aes-256-gcm", "chacha20-ietf-poly1305", "xchacha20-ietf-poly1305",
              "2022-blake3-aes-128-gcm", "2022-blake3-aes-256-gcm", "2022-blake3-chacha20-poly1305", "none",
              "aes-128-ctr", "aes-192-ctr", "aes-256-ctr", "aes-128-cfb", "aes-192-cfb", "aes-256-cfb",
              "rc4-md5", "chacha20-ietf", "xchacha20"}
VMESS_SECURITY = {"auto", "none", "zero", "aes-128-gcm", "chacha20-poly1305", "aes-128-cfb"}
VLESS_FLOWS = {"xtls-rprx-vision"}
TUIC_CONGESTION = {"cubic", "new_reno", "bbr"}
UTLS_FINGERPRINTS = {"chrome", "firefox", "edge", "safari", "360", "qq", "ios", "android", "random", "randomized",
                     "chrome_psk", "chrome_psk_shuffle", "chrome_padding_psk_shuffle", "chrome_pq", "chrome_pq_psk"}
MUX_PROTOCOLS = {"smux", "yamux", "h2mux"}

# 第 33 轮 F10：报告里可以写出来的值、键名，只来自下面这几个固定词表（订阅里写的别的字一律只写类型、长度或个数）。
# 节点类型：mihomo v1.19.31 adapter/parser.go 认的类型
_KNOWN_TYPES = frozenset({"ss", "ssr", "vmess", "vless", "trojan", "hysteria", "hysteria2", "tuic", "wireguard", "socks5", "http",
                          "snell", "anytls", "mieru", "ssh", "sudoku", "masque", "direct", "dns", "reject", "rematch"})
# 选项词：上面几组 sing-box 认的值，加上订阅里常见的传输方式、模式、插件名、开关写法
_SHOWABLE_VALUES = frozenset(
    {x.lower() for x in SS_METHODS | VMESS_SECURITY | VLESS_FLOWS | TUIC_CONGESTION | UTLS_FINGERPRINTS | MUX_PROTOCOLS}
    | {"tcp", "udp", "ws", "grpc", "h2", "http", "httpupgrade", "xhttp", "quic", "kcp", "splithttp", "tls", "websocket",
       "xtls-rprx-vision-udp443", "xtls-rprx-direct", "xtls-rprx-origin", "xtls-rprx-splice",
       "packetaddr", "packet", "xudp", "native", "salamander", "obfs", "simple-obfs", "v2ray-plugin", "shadow-tls", "restls",
       "kcptun", "gost-plugin", "ipv4", "ipv6", "dual", "ipv4-prefer", "ipv6-prefer", "prefer-ipv4", "prefer-ipv6",
       "on", "off", "yes", "no", "y", "n", "true", "false", "none", "auto", "zero"} | _KNOWN_TYPES)
# mihomo v1.19.31 adapter/outbound/*.go 里节点字段的名字（结构体标签 proxy:"…"，共 337 个；第 33 轮从官方源码取的）
_MIHOMO_FIELDS = frozenset("""
    accept-dns accept-routes aead-method allowed-ips alpn alterId amnezia-wg-option auth auth-key auth-str
    authenticated-length base-nanoseconds bbr-profile brutal-opts c-max-reuse-times ca cert certificate cipher
    client-fingerprint client-metadata comp-lzo config congestion congestion-controller connection-enrolment
    connection-ready connection-recall-exit content-padding-addition control-url custom-table custom-tables cwnd
    data-ciphers data-ciphers-fallback defer-instance-derived-write-time dev dhcp dialer-proxy disable disable-cookies
    disable-kcp-input disable-mtu-discovery disable-p2p disable-quic-input disable-reuse disable-sni dns down
    down-speed downlink-capacity download-settings early-data-header-name ech-opts embedded-traffic-generator enable
    enable-encryption enable-exit-node enable-kcp-proxy enable-pure-downlink enable-quic-proxy enabled encrypted-hello
    encryption encryption-algorithm ephemeral exit-node exit-node-allow-lan-access exit-nodes
    explicit-nonce-ciphersuites fast-open fingerprint flow forward global-padding goto-location grpc-opts
    grpc-service-name grpc-user-agent h-keep-alive-period h-max-request-times h-max-reusable-secs h1 h2
    h2-do-not-wait-for-download-finish h2-opts h2-pool-size h3 h4 handshake-mode handshake-timeout header
    header-protection-key headers health-check heartbeat-interval hop-interval host host-key host-key-algorithms
    hostname http-mask http-mask-host http-mask-mode http-mask-multiplex http-mask-tls http-opts httpmask i1 i2 i3 i4
    i5 identity-secret idle-session-check-interval idle-session-timeout initial-connection-receive-window
    initial-stream-receive-window instance-name interface-name ip ip-stack ip-version ipv4 ipv6 itime j1 j2 j3 jc
    jls-opts jmax jmin kcp keep-alive-interval keepalive-timeout key key-direction latency-first listeners
    local-private-key local-public-key low-bandwidth mapped-listeners max-concurrency max-connection-receive-window
    max-connections max-datagram-frame-size max-early-data max-handshake-attempts max-open-streams max-request-size
    max-simultaneous-write-connection max-stream-receive-window max-streams max-udp-relay-packet-size max-write-delay
    max-write-duration-ms max-write-size mekya-opts method min-idle-session min-streams mkcp-opts mode mptcp mtu
    multiplex multiplexing mux name name-cert-verify network network-name network-secret next-step no-grpc-header
    no-listener obfs obfs-max-packet-size obfs-min-packet-size obfs-opts obfs-param obfs-password obfs-protocol
    only-tcp orbit packet-addr packet-encoding packet-writing-buffer padding padding-max padding-min password path
    path-root peer-info peers persistent-keepalive physical-mtu ping ping-interval ping-restart planet plugin
    plugin-opts polling-interval-initial port port-range ports pre-shared-key primary-egress-outbound
    primary-ingress-outbound primary-key primary-port private-key private-key-passphrase private-mode proto protocol
    protocol-param proxy-networks psk public-key query-server-name quic quic-versions random-trailers read-buffer
    reality-opts realm-id realm-opts recv-window recv-window-conn reduce-rtt refresh-server-ip-interval
    reject-after-time rekey-after-time rekey-timeout remote-dns-resolve remote-trace-level remote-trace-target
    request-timeout reserved restls-opts restls-script reuse reuse-settings routing-mark s1 s2 s3 s4
    sc-max-each-post-bytes sc-min-posts-interval-ms secondary-port secure-mode seed seq-key seq-placement
    sequence-watermarking-enabled server server-url servername session-key session-length session-placement
    session-table shadow-tls-opts short-id skip-cert-verify sni ss-opts state-dir statistic steps stun-servers
    support-x25519mlkem768 table-type target-rematch-name target-sub-rule tcp-fallback-mode tcp-fallback-relay tfo
    tld-dns-zone tls tls-auth tls-crypt tls-crypt-v2 tlsmirror-opts token traffic-pattern tran-window transport
    transport-layer-padding tti udp udp-mtu udp-over-stream udp-over-stream-version udp-over-tcp udp-over-tcp-version
    udp-relay-mode uniform-random-multiplier-nanoseconds up up-speed uplink-capacity uplink-chunk-size uplink-data-key
    uplink-data-placement uplink-http-method uri url username uuid v2ray-http-upgrade v2ray-http-upgrade-fast-open
    value values version version-hint wait-time weight workers world write-buffer ws-headers ws-opts x-padding-bytes
    x-padding-header x-padding-key x-padding-method x-padding-obfs-mode x-padding-placement xhttp-opts xudp zero-rtt
""".split())
# 这五个名字 sing-box 认（check 能过），但 1.14.1、1.12.0 都当成普通 Chrome（common/tls/utls_client.go 的 uTLSClientHelloID：
# fallthrough 到 HelloChrome_Auto）；mihomo 各自用一种旧版 Chrome 的握手（component/tls/utls.go）。照写，在报告里说明
# （GPT 审核 r22 送审稿 R22-F11；没有照它的建议跳过：节点照样能连，跳过就少一个能用的节点）
UTLS_SINGBOX_CHROME_ALIASES = {"chrome_psk", "chrome_psk_shuffle", "chrome_padding_psk_shuffle", "chrome_pq", "chrome_pq_psk"}


def _enum(v, allowed: set, key: str):
    if not isinstance(v, str) or v not in allowed:
        raise Unsupported(f"{key}={_val(v, key)}：sing-box 1.14.1、1.12.0 都不认这个取值"
                          "（建出站时报错，整份配置启动不了），跳过这个节点")
    return v


# sing-box 1.14 各出站是否有 multiplex 字段（option/*.go 的结构体；1.12.0 相同）
MULTIPLEX_TYPES = {"shadowsocks", "vmess", "vless", "trojan"}

# sing-box 1.14 各出站是否有 network 字段（option/*.go 的结构体）；http、anytls 没有（审核 F01）
NETWORK_FIELD = {"shadowsocks", "vmess", "vless", "trojan", "socks", "hysteria2", "tuic"}


def _tls(d: dict, used: set, *, sni_key: str, default_enabled: bool, notes: list | None = None) -> dict | None:
    enabled = _bool(d, used, "tls", default_enabled)
    sni = _take(d, used, sni_key)
    insecure = _bool(d, used, "skip-cert-verify", False)
    alpn = _take(d, used, "alpn")
    cf = _take(d, used, "client-fingerprint")
    reality = _take(d, used, "reality-opts")
    if "fingerprint" in d:
        used.add("fingerprint")
        raise Unsupported("fingerprint（证书指纹固定）在 sing-box 中没有等效字段")
    if not enabled:
        if reality:
            raise Unsupported("提供了 reality-opts 却未启用 TLS，无法确定原意")
        return None          # 未启用 TLS 时 servername / alpn / 指纹在 mihomo 中同样不生效
    # client-fingerprint：没写、写 none 在 mihomo 里都是不用 uTLS（v1.19.31 component/tls/utls.go 的 GetFingerprint），
    # 以前把 none 原样写成 uTLS 指纹，sing-box 不认、整份配置启动不了（全项目复核 F03 的同一类）。
    # 订阅里不加引号写成数字（360）时，mihomo 先转成文字 "360" 再查表（decodeString），这里也先转（R22-F08）
    if cf is not None:
        cf = _text(cf, "client-fingerprint")
    if cf in (None, "", "none"):
        cf = None
    else:
        _enum(cf, UTLS_FINGERPRINTS, "client-fingerprint")
        if cf in UTLS_SINGBOX_CHROME_ALIASES and notes is not None:
            notes.append(f"client-fingerprint 是 {_val(cf, 'client-fingerprint')}：sing-box 认这个名字，但实际用的是普通 Chrome 的握手（mihomo 用的是这一种旧版 Chrome 的），"
                         "照写")
    if reality and not cf:
        # sing-box 的 Reality 必须带 uTLS（不带时建出站报 uTLS is required by reality client）；
        # mihomo 也一样，连接时报 REALITY is based on uTLS（transport/vmess/tls.go）
        raise Unsupported("Reality 要有 client-fingerprint（uTLS 指纹）：订阅里没写或写的是 none，sing-box 建出站时报错，mihomo 连接时也报错")
    t = {"enabled": True}
    if sni:
        t["server_name"] = _text(sni, sni_key)
    if insecure:
        t["insecure"] = True          # 原订阅就要求跳过校验时才设置，不主动放宽
    if alpn is not None:
        alpn = _text_list(alpn, "alpn")      # A02、A03：必须是文字列表，见 _text_list
        if alpn:
            t["alpn"] = alpn
    if cf:
        t["utls"] = {"enabled": True, "fingerprint": str(cf)}
    if reality:
        if not isinstance(reality, dict):
            raise Unsupported("reality-opts 不是键值表")
        extra = set(reality) - {"public-key", "short-id"}
        if extra:
            raise Unsupported(f"reality-opts 不支持的字段 {_keys_shown(extra)}")
        # 第二份全项目复核 C2：short-id 留空（YAML 读成 null）以前写成了字符串 "None"、公钥是 null 时写成 JSON null，
        # sing-box 1.14.1、1.12.0 建出站都报错，整份配置启动不了。mihomo 把留空的 short-id 当成空（解码时 null 不赋值），
        # 公钥和 short-id 都按 base64url（不带 =）、十六进制解（transport/vless 的 RealityOptions.Parse），sing-box 同样
        pk = reality.get("public-key")
        pk = _text(pk, "reality-opts.public-key") if pk is not None else ""
        if not re.fullmatch(r"[A-Za-z0-9_-]{43}", pk) or len(base64.urlsafe_b64decode(pk + "=")) != 32:
            raise Unsupported("reality-opts.public-key 缺少，或者不是 32 字节的 base64url 公钥（sing-box、mihomo 都会报错）")
        sid = reality.get("short-id")
        sid = "" if sid is None else _text(sid, "reality-opts.short-id")
        if not re.fullmatch(r"(?:[0-9a-fA-F]{2}){0,8}", sid):
            raise Unsupported(f"reality-opts.short-id（{_desc(sid)}）：要是空的，或者 2–16 位、偶数个的十六进制"
                              "（sing-box、mihomo 都会报错）")
        t["reality"] = {"enabled": True, "public_key": pk, "short_id": sid}
    return t


def _forced_tls(d: dict, used: set, notes: list, t: str, quic: bool = False) -> dict:
    """Trojan、Hysteria2、TUIC、AnyTLS 只能走 TLS。mihomo 的这四种节点没有 tls 开关（v1.19.31 adapter/outbound/ 下 trojan.go、hysteria2.go、
    tuic.go、anytls.go 的选项结构体里都没有这个字段，解码时不认的键直接忽略），订阅里写了什么都照样走 TLS；这里也总是开 TLS，
    和 mihomo 用同一份订阅时一样。以前 Trojan 按订阅里的 tls: false 把 TLS 关掉，转出来是不加密的 Trojan（全项目复核 F01）。
    订阅里写了 tls 又不是 true 时，在报告里提一句（不跳过：mihomo 照样能用这个节点）。"""
    if "tls" in d and d["tls"] is not True:
        notes.append(f"订阅里写了 tls: {_val(d['tls'], 'tls')}，但 {t} 只能走 TLS（mihomo 也不认这个字段），照常开 TLS")
    d2 = dict(d)
    d2["tls"] = True
    if quic:
        # TUIC、Hysteria2 走 QUIC：mihomo 的这两种节点没有 client-fingerprint 字段（adapter/outbound/tuic.go、hysteria2.go），
        # 写了也不用 uTLS；sing-box 却会真的开 uTLS，而 QUIC 拨号要的是标准 TLS 配置，uTLS 的那一种直接报错
        # （1.14.1 common/tls/utls_client.go 的 STDConfig：unsupported usage for uTLS），check 能过、一连就失败。
        # 这里照 mihomo 忽略它，在报告里说明（GPT 审核 r22 送审稿 R22-F10）
        used.add("client-fingerprint")
        cf = d2.pop("client-fingerprint", None)
        if cf not in (None, "", "none"):
            notes.append(f"写了 client-fingerprint，但 {t} 走 QUIC：mihomo 的 {t} 没有这个字段、不用 uTLS，"
                         "sing-box 在 QUIC 上用 uTLS 一连就报错，这里不写")
    return _tls(d2, used, sni_key="sni", default_enabled=True, notes=notes)


def _hy2_ports(text: str) -> list:
    """Hysteria2 的 ports（第二份全项目复核 C2）。mihomo（v1.19.31 common/utils/ranges.go）逗号、斜杠都能分隔，每段是一个端口或 a-b，
    最多 28 段；sing-box 的 server_ports 每一项都要写成 a:b，单个端口写 p:p（1.14.1、1.12.0 写成单个数字都报 bad port range）。
    以前只按逗号分、单个端口原样写，整份配置启动不了。"""
    items = [x.strip() for x in re.split(r"[,/]", text) if x.strip()]
    if not items or len(items) > 28:
        raise Unsupported(f"ports={_val(text, 'ports')}：要 1–28 段端口或端口区间（mihomo 也是）")
    out = []
    for x in items:
        m = re.fullmatch(r"(\d+)(?:\s*-\s*(\d+))?", x)
        a, b = (int(m.group(1)), int(m.group(2) or m.group(1))) if m else (0, 0)
        if not 1 <= a <= b <= 65535:
            raise Unsupported(f"ports 里的 {_val(x, 'ports')} 不是 1–65535 的端口或端口区间")
        out.append(f"{a}:{b}")
    return out


def _hy2_hop(text: str) -> tuple:
    """hop-interval：秒数，或者“最短-最长”的区间（mihomo v1.19.31 adapter/outbound/hysteria2.go：0 当成缺省的 30，小于 5 按 5，
    最长小于最短时按最短）。返回 (最短, 最长)。"""
    m = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", text)
    if not m:
        raise Unsupported(f"hop-interval={_val(text, 'hop-interval')} 不是秒数或秒数区间")
    start, end = int(m.group(1)), int(m.group(2) or 0)
    start = 30 if start == 0 else max(start, 5)
    return start, max(end, start)


# Go 的 time.Duration 是纳秒数的 int64：sing-box 读 "30s" 这类写法时，超过约 292 年（9223372036 秒）的报
# invalid duration，整份配置启动不了（1.14.1、1.12.0 的 check 都这样；第 28 轮审核第一部分第 4 条，handoff/notes/r22_draft4/r28_probes.py 第 3 部分）
INT64_MAX_NS = (1 << 63) - 1
_DURATION_NS = {"ms": 10 ** 6, "s": 10 ** 9}


def _duration(n: int, unit: str, key: str) -> str:
    """mihomo 的整数时长（秒、毫秒）写成 sing-box 的时长文字；超出 Go 时长的范围时跳过这个节点（mihomo 那边整数照收，
    算时长时悄悄溢出，结果说不准）。"""
    if abs(n) * _DURATION_NS[unit] > INT64_MAX_NS:
        raise Unsupported(f"{key}={n} 太大：换成 sing-box 的时长超出范围（最多约 292 年），sing-box 读配置时报错，整份配置启动不了")
    return f"{n}{unit}"


# TUIC 的 uuid：sing-box 用 gofrs/uuid 的 FromString（36 位带横线、32 位十六进制、大括号包着的、urn:uuid: 开头的都认），
# 认不出来就拒绝整份配置；mihomo 用 FromStringOrNil，认不出来当成全零（连接时认证失败）。VMess、VLESS 两边都收任意文字，
# 不在这里查（第 28 轮审核第一部分第 4 条，r28_probes 第 3 部分）
def uuid_problem(value) -> str:
    """不是 gofrs/uuid 认得的写法时返回原因，否则返回空文字。转换器和写盘前检查共用。
    认的写法按官方 sing-box 1.14.1、1.12.0 的 check 逐个试出来的（handoff/notes/r22_draft4/r28_probes.py 第 3 部分）：36 位带横线或 32 位十六进制（大小写都行），
    外面可以包一对大括号，或者前面加小写的 urn:uuid:（不能两样都有）。"""
    if not isinstance(value, str):
        return "不是文字"
    v = value
    if v.startswith("urn:uuid:"):
        v = v[9:]
    elif len(v) >= 2 and v[0] == "{" and v[-1] == "}":
        v = v[1:-1]
    if re.fullmatch(r"(?i)[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|[0-9a-f]{32}", v):
        return ""
    return "要写成 36 位带横线或 32 位十六进制"


def _http_over_tls(d: dict, ob: dict) -> None:
    """network: http 加 TLS 的跳过（第 28 轮审核第二部分）：mihomo 的 http 是 TCP 上的 HTTP/1.1 伪装，开了 TLS 就是 TLS 里面再伪装
    （transport/vmess/http.go）；sing-box 的 HTTP 传输带 TLS 时用的是 HTTP/2（v1.14.1 transport/v2rayhttp/client.go 第 40–51、86 行），
    两边说的不是同一种话，转出来能导入、连不上。不带 TLS 时两边都是 HTTP/1.1，照旧转。"""
    if d.get("network") == "http" and isinstance(ob.get("tls"), dict) and ob["tls"].get("enabled"):
        raise Unsupported("network: http 又开了 TLS：mihomo 是 TLS 里的 HTTP/1.1 伪装，sing-box 的 HTTP 传输带 TLS 时是 HTTP/2，没有等效写法")


def _h2_without_tls(d: dict, ob: dict) -> None:
    """VMess、VLESS 的 network: h2 没开 TLS 的跳过（2026-12-08 对比另一个 AI 的重写版时发现，对照官方源码确认）：
    mihomo 不开 TLS 时直接在 TCP 上说 HTTP/2（h2c，v1.19.31 adapter/outbound/vmess.go 第 262–273 行、vless.go 第 242–253 行，
    streamTLSConn 不开 TLS 时原样返回；transport/vmess/h2.go 第 107–113 行 SetUnencryptedHTTP2）；sing-box 的 HTTP 传输
    不带 TLS 时用 HTTP/1.1（v1.14.1 transport/v2rayhttp/client.go 第 40–45、86 行）。两边说的不是同一种话，转出来能导入、连不上。"""
    if d.get("network") == "h2" and not (isinstance(ob.get("tls"), dict) and ob["tls"].get("enabled")):
        raise Unsupported("network: h2 没开 TLS：mihomo 用明文 HTTP/2（h2c），sing-box 的 HTTP 传输不带 TLS 时是 HTTP/1.1，没有等效写法")


# mihomo 的 Trojan 只认这两种传输，别的（h2、http）写了也不用，按普通 TLS 连（v1.19.31 adapter/outbound/trojan.go 第 79、211 行
# 只分 ws、grpc；TrojanOption 里没有 h2-opts、http-opts）
TROJAN_IGNORED_NETWORKS = ("h2", "http")


def _trojan_ignored_network(d: dict, used: set, notes: list) -> bool:
    """Trojan 写了 network: h2 / http 时照 mihomo 当成没写（2026-12-08 对比另一个 AI 的重写版时发现）：以前转成 sing-box 的
    HTTP/2 传输（h2）或者跳过（http 加 TLS），SFA 上要么连不上、要么少一个节点，mihomo 那边却是普通 Trojan，能用。"""
    net = d.get("network")
    if net not in TROJAN_IGNORED_NETWORKS:
        return False
    used.add("network")
    for k in ("h2-opts", "http-opts"):
        if k in d:
            used.add(k)
    notes.append(f"network 写的是 {_val(net, 'network')}：mihomo 的 Trojan 只认 ws、grpc，写了这个也按普通 TLS 连，这里照它转成普通 Trojan")
    return True


def _ws_host_and_sni(ob: dict, notes: list) -> None:
    """WebSocket / HTTP Upgrade 加 TLS 时，Host 头和 SNI 互相补的规矩照 mihomo（第 28 轮审核第二部分“SFA 能导入、未必能连”）。
    sing-box 两样都不互相补：没写 server_name 时 SNI 用服务器地址，没写 Host 时 Host 头也用服务器地址。
    - VMess、VLESS（v1.19.31 adapter/outbound/vmess.go 第 197–203 行、vless.go 第 178–183 行）：没写 servername 时，
      用 ws 请求头里的 Host 当 SNI；
    - Trojan（trojan.go 第 96–98 行，sni 没写时就是服务器地址，第 286–288 行）：ws 请求头里没写 Host 时，Host 用 SNI。
    服务器写的是 IP、靠 Host / SNI 找 CDN 上的站点时，以前转出来的节点在 SFA 上能导入、连不上。"""
    tls, tr = ob.get("tls"), ob.get("transport")
    if not isinstance(tls, dict) or not isinstance(tr, dict) or tr.get("type") not in ("ws", "httpupgrade"):
        return
    if tr["type"] == "ws":
        hdrs = tr.get("headers") or {}
        host = next((v for k, v in hdrs.items() if k.lower() == "host"), None)
    else:
        host = tr.get("host")
    if ob["type"] in ("vmess", "vless"):
        if host and not tls.get("server_name"):
            tls["server_name"] = host
            notes.append(f"没写 servername：mihomo 用 {tr['type']} 的 Host 当 SNI，这里照写 server_name")
    elif ob["type"] == "trojan":
        # 没写 sni 时 mihomo 的 Host 就是服务器地址，sing-box 不写 Host 也用服务器地址，不用补
        sni = tls.get("server_name")
        if not host and sni and sni != ob.get("server"):
            if tr["type"] == "ws":
                tr["headers"] = {**(tr.get("headers") or {}), "Host": sni}
            else:
                tr["host"] = sni
            notes.append(f"{tr['type']} 没写 Host：mihomo 用 SNI 当 Host，这里照写")


def _opts(d: dict, used: set, key: str, allowed: set) -> dict:
    o = _take(d, used, key, {}) or {}
    if not isinstance(o, dict):
        raise Unsupported(f"{key} 不是键值表")
    extra = set(o) - allowed
    if extra:
        raise Unsupported(f"{key} 不支持的字段 {_keys_shown(extra)}")
    return o


# ws-opts.max-early-data：mihomo 是整数，sing-box 是 uint32（option/v2ray_transport.go 的 MaxEarlyData），负数、超过 32 位的
# 写进去 sing-box 读配置时报错，整份配置启动不了（GPT 审核 r22 第二份送审稿 F-I1、F-I2）
UINT32_MAX = (1 << 32) - 1


def _transport(d: dict, used: set) -> dict | None:
    """传输层。每个字段按 mihomo 选项结构体的类型读（v1.19.31 adapter/outbound/vmess.go 的 WSOptions、GrpcOptions、
    HTTP2Options、HTTPOptions）：文字字段按 _text，文字列表按 _text_list，请求头按 _text_map。以前原样照抄：
    ws 路径、请求头、gRPC 服务名写成数字、日期、列表时照样写进 sing-box 配置，early data 是负数也照写，
    h2 的 host 写成一个字符串时被拆成一个个字符（GPT 审核 r22 第二份送审稿 A02、A03、F-I1、F-I2）。"""
    net = _take(d, used, "network", "tcp")
    if net is not None:
        net = _text(net, "network")
    if net in (None, "tcp"):
        for k in ("ws-opts", "grpc-opts", "h2-opts", "http-opts"):
            if k in d:
                raise Unsupported(f"network=tcp 却有 {k}")
        return None
    if net == "ws":
        o = _opts(d, used, "ws-opts", {"path", "headers", "max-early-data", "early-data-header-name", "v2ray-http-upgrade"})
        path = _text(o["path"], "ws-opts.path") if o.get("path") is not None else "/"
        headers = _text_map(o["headers"], "ws-opts.headers") if o.get("headers") is not None else {}
        max_ed = _go_int(o["max-early-data"], "ws-opts.max-early-data") if o.get("max-early-data") is not None else 0
        ed_header = _text(o["early-data-header-name"], "ws-opts.early-data-header-name") \
            if o.get("early-data-header-name") is not None else ""
        if not 0 <= max_ed <= UINT32_MAX:
            raise Unsupported(f"ws-opts.max-early-data={max_ed}：sing-box 只认 0–{UINT32_MAX}（读配置时报错，整份配置启动不了）")
        if _bool_value(o.get("v2ray-http-upgrade", False), "ws-opts.v2ray-http-upgrade"):    # 按布尔读（全项目复核 F02 的同一类）
            # HTTP Upgrade：Host 单独成字段，其余请求头原样保留（审核 F03：以前只留 Host / path）
            if max_ed or ed_header:
                raise Unsupported("v2ray-http-upgrade 与 early-data 同时出现，sing-box 的 httpupgrade 没有等效写法")
            t = {"type": "httpupgrade", "path": path}
            host = headers.pop("Host", None)
            if host:
                t["host"] = host
            if headers:
                t["headers"] = headers
            return t
        # mihomo 会把路径里的 ?ed=N 解释成 early data（请求头 Sec-WebSocket-Protocol）并从路径中去掉；sing-box 不认，照搬 mihomo
        # （transport/vmess/websocket.go 的 StreamWebsocketConn：N 按 Go 的 Atoi 读——只认十进制数字，前面可以有一个 + 或 -）
        m = re.match(r"^([^?]*)\?(.*)$", path)
        if m:
            q = [kv for kv in m.group(2).split("&") if kv]
            ed = [kv for kv in q if kv.split("=", 1)[0] == "ed"]
            if ed:
                raw = ed[0].split("=", 1)[1] if "=" in ed[0] else ""
                if not re.fullmatch(r"[+-]?[0-9]+", raw):
                    raise Unsupported("ws 路径里的 ed 参数无法解析（路径不显示：里面可能带着凭据）")
                max_ed = int(raw)
                if not 0 <= max_ed <= UINT32_MAX:
                    raise Unsupported(f"ws 路径里的 ed（{_desc(raw)}）：sing-box 只认 0–{UINT32_MAX}")
                ed_header = "Sec-WebSocket-Protocol"
                rest = [kv for kv in q if kv.split("=", 1)[0] != "ed"]
                path = m.group(1) + ("?" + "&".join(rest) if rest else "")
        t = {"type": "ws", "path": path}
        if headers:
            t["headers"] = headers
        if max_ed:
            t["max_early_data"] = max_ed
            if ed_header:          # 不写时两个内核都把 early data 放在路径里；以前默认写成请求头，与 mihomo 不同
                t["early_data_header_name"] = ed_header
        return t
    if net == "grpc":
        o = _opts(d, used, "grpc-opts", {"grpc-service-name"})
        name = o.get("grpc-service-name")
        return {"type": "grpc", "service_name": "" if name is None else _text(name, "grpc-opts.grpc-service-name")}
    if net == "h2":
        o = _opts(d, used, "h2-opts", {"host", "path"})
        t = {"type": "http"}
        if o.get("host") is not None:
            hosts = _text_list(o["host"], "h2-opts.host")
            if hosts:
                t["host"] = hosts
        if o.get("path") is not None and o["path"] != "":
            t["path"] = _text(o["path"], "h2-opts.path")
        return t
    if net == "http":
        o = _opts(d, used, "http-opts", {"method", "path", "headers"})
        t = {"type": "http"}
        if o.get("method") is not None and o["method"] != "":
            t["method"] = _text(o["method"], "http-opts.method")
        paths = _text_list(o["path"], "http-opts.path") if o.get("path") is not None else []
        if len(paths) > 1:
            raise Unsupported("http-opts.path 多个路径在 sing-box 中无等效写法")
        if paths:
            t["path"] = paths[0]
        if o.get("headers") is not None:
            raw = o["headers"]
            if not isinstance(raw, dict):
                raise Unsupported("http-opts.headers 不是键值表")
            # mihomo 的类型是 map[string][]string：每个值都要写成列表（不是列表的 mihomo 报错）
            hdr = {_text(k, "http-opts.headers 的键"): _text_list(v, f"http-opts.headers 里 {_key_label(k)} 的值") for k, v in raw.items()}
            if "Host" in hdr:
                host = hdr.pop("Host")
                # 写成空列表时 mihomo 用服务器地址当 Host（transport/vmess/http.go 第 61–64 行），sing-box 不写 host 也是服务器地址；
                # 以前照抄成空列表，写盘前检查不收，整次生成都失败（第 28 轮审核第一部分第 4 条）
                if host:
                    t["host"] = host
            if hdr:
                t["headers"] = hdr
        return t
    raise Unsupported(f"不支持的传输 network={_val(net, 'network')}")


def _dial(d: dict, used: set, ob: dict, udp_capable_default: bool):
    udp = _bool(d, used, "udp", udp_capable_default)
    if not udp:
        if ob["type"] in NETWORK_FIELD:
            ob["network"] = "tcp"          # 保持原语义：订阅未开启 UDP 转发
        elif ob["type"] == "anytls":
            # sing-box 的 AnyTLS 出站总会转发 UDP（UoT），也没有 network 字段，无法保留“不转发 UDP”（审核 F01）
            raise Unsupported("订阅未开启 UDP，但 sing-box 的 AnyTLS 无法禁止 UDP 转发；需要时请在订阅里开启 udp")
        # http：sing-box 的 HTTP 出站本来只走 TCP，不写 network 语义相同
    if _bool(d, used, "tfo", False):
        ob["tcp_fast_open"] = True
    if _bool(d, used, "mptcp", False):
        ob["tcp_multi_path"] = True
    ipv = _take(d, used, "ip-version")
    if ipv not in (None, "dual"):
        raise Unsupported(f"ip-version={_val(ipv, 'ip-version')} 暂未映射")
    for k in ("interface-name", "routing-mark", "dialer-proxy"):
        if k in d:
            used.add(k)
            raise Unsupported(f"{k} 暂未映射")
    smux = _take(d, used, "smux")
    if smux is not None and not isinstance(smux, dict):
        raise Unsupported("smux 不是键值表")
    if smux and _bool_value(smux.get("enabled", False), "smux.enabled"):
        if ob["type"] not in MULTIPLEX_TYPES:
            # 第二份全项目复核 C2：sing-box 只有这四种出站有 multiplex 字段（option/ 下的结构体），别的写了，
            # 1.14.1、1.12.0 读配置时都报 unknown field "multiplex"，整份配置启动不了
            raise Unsupported(f"订阅开了 smux，但 sing-box 的 {ob['type']} 出站没有多路复用（multiplex），无法表达")
        extra = set(smux) - {"enabled", "protocol", "max-connections", "min-streams", "max-streams", "padding"}
        if extra:
            raise Unsupported(f"smux 不支持的字段 {_keys_shown(extra)}")
        mx = {"enabled": True, "protocol": _enum(_text(smux.get("protocol", "h2mux"), "smux.protocol"), MUX_PROTOCOLS, "smux.protocol")}
        for a, b in (("max-connections", "max_connections"), ("min-streams", "min_streams"), ("max-streams", "max_streams")):
            if a in smux:
                mx[b] = _singbox_int(smux[a], f"smux.{a}")
        if _bool_value(smux.get("padding", False), "smux.padding"):
            mx["padding"] = True
        ob["multiplex"] = mx


_GO_RATE = re.compile(r"([0-9]+)[\t\n\f\r ]*([KMGT]?)([Bb])ps")      # mihomo common/utils/mbps.go 的 rateStringRegexp
HY2_MBPS_TO_BPS = 125000          # sing-box 1.14.1 protocol/hysteria2 的 up_mbps 换算：每 Mbps 125000 字节每秒（mihomo 的 Mbps 一样）
INT64_MAX = (1 << 63) - 1


def _mbps(v, key: str, notes: list) -> int | None:
    """Hysteria2 的 up / down。mihomo 里这是文字字段（adapter/outbound/hysteria2.go 的 Up、Down），先按 decodeString 转成文字
    （整数写成十进制，小数写成科学计数法，true / false 报错），再按 common/utils/mbps.go 的 StringToBps 读：
    纯数字（Go 的 Atoi）是 Mbps；“数字 + 可选空白 + K/M/G/T + b/B + ps”是带单位的速率（大写 B 是字节）；别的写法读成 0，等于没写。
    返回 sing-box 的整数 Mbps，没写（读成 0）返回 None。
    以前小数直接 int()：无穷大抛 OverflowError，越过单节点的错误处理，整份 SFA 配置都不生成（GPT 审核 r22 第二份送审稿 A02）；
    “100m”这种 mihomo 读成 0 的写法当成 100，“100 MBps”（字节）也当成 100 Mbps。"""
    if v is None:                       # 留空：mihomo 解码时 null 不赋值，等于没写
        return None
    if isinstance(v, bool) or isinstance(v, (list, dict)):
        raise Unsupported(f"{key} 写成了 {_val(v, key)}（mihomo 也读不了这种写法）")
    if isinstance(v, float):
        notes.append(f"{key} 写成了小数 {_val(v, key)}：mihomo 转成科学计数法的文字以后读不出速率，等于没写；这里也不写")
        return None
    text = _text(v, key)
    if text == "":
        return None
    if re.fullmatch(r"[+-]?[0-9]+", text):                                  # Go 的 Atoi（十进制，可带一个正负号）
        n = int(text)
        if not -(1 << 63) <= n <= INT64_MAX:                                # Atoi 越界读不出，再按带单位的写法也对不上，读成 0
            notes.append(f"{key}={_val(text, key)} 超出范围：mihomo 读成 0，等于没写；这里也不写")
            return None
        text = f"{n} Mbps"
    m = _GO_RATE.fullmatch(text)
    if not m:
        notes.append(f"{key} 写成了 {_val(text, key)}：mihomo 读不出速率（要写成 100、100 Mbps 这样），"
                     "等于没写；这里也不写")
        return None
    value = int(m.group(1))
    if value > (1 << 64) - 1:
        notes.append(f"{key}={_val(text, key)} 超出范围：mihomo 读成 0，等于没写；这里也不写")
        return None
    bps = value * {"": 1, "K": 10 ** 3, "M": 10 ** 6, "G": 10 ** 9, "T": 10 ** 12}[m.group(2)]
    if bps > (1 << 64) - 1:
        raise Unsupported(f"{key}={_val(text, key)} 大得不合理（mihomo 算的时候会溢出）")
    if m.group(3) == "b":
        bps //= 8
    if bps == 0:
        return None
    if bps % HY2_MBPS_TO_BPS:
        raise Unsupported(f"{key}={_val(text, key)} 不是整数 Mbps：sing-box 的带宽只能写整数 Mbps，写不出同样的值")
    mbps = bps // HY2_MBPS_TO_BPS
    if mbps * HY2_MBPS_TO_BPS > INT64_MAX:
        raise Unsupported(f"{key}={_val(text, key)} 大得不合理（sing-box 换算时会溢出）")
    return mbps


MIHOMO_PLUGIN_DEFAULT_HOST = "bing.com"     # mihomo 的 obfs / v2ray-plugin 缺省 Host；sing-box 缺省值不同，所以显式写出


def _sip003(v: str) -> str:
    """sing-box 的 plugin_opts 是“键=值;键=值”（transport/sip003/args.go 的 ParsePluginOptions）：值里的分号、等号、反斜杠
    要加反斜杠转义。以前 host、path 原样拼进去，路径里有分号时被拆成两个参数（交这一稿前自查，F-I1 的同一类）。"""
    return re.sub(r"([\\;=])", r"\\\1", v)


def _plugin_opts(opts, allowed: set) -> dict:
    """mihomo 读插件参数用的是开着弱类型的同一个解码器（adapter/outbound/shadowsocks.go 的 NewShadowSocks），
    mode、host、path 是文字字段：整数转成十进制，别的类型（小数、日期、列表……）这里跳过这个节点（GPT 审核 r22 第二份送审稿 F-I1 的同一类）。"""
    if not isinstance(opts, dict):
        raise Unsupported("plugin-opts 不是键值表")
    extra = set(opts) - allowed
    if extra:
        raise Unsupported(f"plugin-opts 不支持的字段 {_keys_shown(extra)}")
    out = dict(opts)
    for k in ("mode", "host", "path"):
        if out.get(k) is not None:
            out[k] = _text(out[k], f"plugin-opts.{k}")
    return out


def _plain_json(v, where: str):
    """转完的出站里只能有文字、整数（64 位以内）、true / false、列表和以文字为键的表。转换器自己的最后一道检查：
    哪个字段漏了类型检查，这里也会把这个节点挡下、写进报告，而不是写盘时整份出错（GPT 审核 r22 第二份送审稿 A02：
    ALPN 里不加引号的日期一路带进出站，写 JSON 时报 TypeError，构建退出 3，一个好节点也没生成）。"""
    if isinstance(v, (bool, str)):
        return
    if isinstance(v, int):
        if not -(1 << 63) <= v <= (1 << 64) - 1:
            raise Unsupported(f"{where} 是 {v}，超出 64 位整数")
        return
    if isinstance(v, list):
        for i, x in enumerate(v):
            _plain_json(x, f"{where}[{i}]")
        return
    if isinstance(v, dict):
        for k, x in v.items():
            if not isinstance(k, str):
                raise Unsupported(f"{where} 里有不是文字的键（{_desc(k)}）")
            _plain_json(x, f"{where}.{_key_label(k)}")
        return
    raise Unsupported(f"{where} 的值是{_desc(v)}，写不进 sing-box 配置")


def convert_one(d: dict, notes: list | None = None) -> dict:
    """notes：转换成功、但要在报告里提一句的事（例如 Trojan 写了 tls: false）。"""
    notes = [] if notes is None else notes
    used = set(COMMON_IGNORED)
    t = d.get("type")
    name, server = d.get("name"), d.get("server")
    if name is None or (isinstance(name, str) and not name.strip()):
        raise Unsupported("缺少节点名称")
    if not isinstance(name, str):
        # mihomo 读订阅（proxy-providers）时，名称不是文字的节点直接略过（v1.19.31 adapter/provider/provider.go：mName.(string)），
        # 不会转成文字再用；以前这里 str() 以后照样转换（GPT 审核 r22 第二份送审稿 F-I1、F-I2 的核实结果）
        raise Unsupported(f"节点名称读出来是{_desc(name)}，不是文字（订阅里没加引号）："
                          "mihomo 读订阅时直接略过这种节点，这里也跳过")
    if isinstance(t, str) and t.lower() in MIHOMO_NON_PROXY_TYPES:
        # 第 33 轮 F07：以前报“缺少必填字段 server”，看不出它其实是直连 / 拒绝这类条目
        raise Unsupported(f"类型是 {t.lower()}，不是代理节点（mihomo 里是直连、DNS、拒绝这类内置出站）：SFA 不收；"
                          "Clash 系的地区组只按名字筛，会把它放进地区组（docs/06 待决第 30 项）")
    if server is None or (isinstance(server, str) and not server.strip()):
        raise Unsupported("缺少必填字段 server")
    # server 是 mihomo 的文字字段：整数照 decodeString 写成十进制，true / false、小数（mihomo 写成科学计数法）等跳过
    server = _text(server, "server")
    port = _go_int(d.get("port"), "port")        # 带引号的 "0100" 是八进制 64，和 mihomo 一样（R22-F14）
    raw_port = d.get("port")
    if isinstance(raw_port, str) and not re.fullmatch(r"[+]?[1-9][0-9_]*", raw_port.strip()):
        notes.append(f"port 写成了 {_val(raw_port, 'port')}：mihomo 按 Go 的规则读成 {port}（0 开头是八进制、0x 开头是十六进制），这里也是")
    if not 1 <= port <= 65535:
        raise Unsupported(f"端口超出范围：{port}")
    ob = {"tag": name, "server": server, "server_port": port}
    if t == "ss":
        ob["type"] = "shadowsocks"
        ob["method"] = _enum(_req(d, used, "cipher"), SS_METHODS, "cipher")
        ob["password"] = _req(d, used, "password")
        problem = ss2022_key_problem(ob["method"], ob["password"])
        if problem:
            raise Unsupported(f"password 不是 {ob['method']} 要的密钥（{problem}）：sing-box 建这个出站时报错，整份配置启动不了")
        plugin = _take(d, used, "plugin")
        opts = _take(d, used, "plugin-opts", {}) or {}
        if plugin == "obfs":
            o = _plugin_opts(opts, {"mode", "host"})
            if o.get("mode") not in ("http", "tls"):
                raise Unsupported(f"obfs 插件 mode={_val(o.get('mode'), 'mode')}（mihomo 只接受 http / tls，缺省即报错）")
            ob["plugin"] = "obfs-local"
            ob["plugin_opts"] = f"obfs={o['mode']};obfs-host={_sip003(o.get('host') or MIHOMO_PLUGIN_DEFAULT_HOST)}"
        elif plugin == "v2ray-plugin":
            o = _plugin_opts(opts, {"mode", "tls", "host", "path", "mux", "skip-cert-verify", "headers",
                                    "fingerprint", "certificate", "private-key", "ech-opts", "name-cert-verify",
                                    "v2ray-http-upgrade", "v2ray-http-upgrade-fast-open"})
            if o.get("mode") != "websocket":
                raise Unsupported(f"v2ray-plugin mode={_val(o.get('mode'), 'mode')}（mihomo 只接受 websocket，缺省即报错）")
            for k in ("skip-cert-verify", "headers", "fingerprint", "certificate", "private-key", "ech-opts",
                      "name-cert-verify", "v2ray-http-upgrade", "v2ray-http-upgrade-fast-open"):
                if o.get(k):
                    raise Unsupported(f"v2ray-plugin 的 {k} 在 sing-box 的插件参数里没有等效写法")
            host = o.get("host") or MIHOMO_PLUGIN_DEFAULT_HOST
            parts = ["mode=websocket"]
            if _bool_value(o.get("tls", False), "plugin-opts.tls"):
                parts.append("tls")
            parts.append(f"host={_sip003(host)}")
            if o.get("path"):
                parts.append(f"path={_sip003(o['path'])}")
            # mihomo 缺省开启 mux、写 false 才关闭；sing-box 缺省 mux=1。显式写出，避免 false 被当成缺省重新开启（审核 F03）
            # 2026-11-18：mux 也按布尔读，写成字符串的跳过（全项目复核 F02 的同一类；以前把 "false"、"0" 字符串当成关闭）
            parts.append("mux=" + ("1" if o.get("mux") is None or _bool_value(o["mux"], "plugin-opts.mux") else "0"))
            ob["plugin_opts"] = ";".join(parts)
            ob["plugin"] = "v2ray-plugin"
        elif plugin:
            raise Unsupported(f"ss 插件 {_val(plugin, 'plugin')} 不支持")
        uot = _bool(d, used, "udp-over-tcp", False)
        ver = _take(d, used, "udp-over-tcp-version")
        # 版本不论开没开 UoT 都查：mihomo 的检查在 if 外面（shadowsocks.go 第 490–496 行），udp-over-tcp: false 时写了 5 这种版本，
        # mihomo 照样建不起这个节点；以前只在开着时查（第 28 轮审核第二部分）
        v = 0 if ver is None else _go_int(ver, "udp-over-tcp-version")
        if v not in (0, 1, 2):
            raise Unsupported(f"udp-over-tcp-version={_val(v, 'udp-over-tcp-version')}：mihomo、sing-box 都只认 1、2（mihomo 建不起这个节点"
                              + ("，sing-box 整份配置启动不了）" if uot else "，没开 UoT 也一样）"))
        if uot:
            # mihomo（adapter/outbound/shadowsocks.go 的 NewShadowSocks）：没写或写 0 按 1（旧版 UoT），1、2 照用，别的报错，
            # 这个节点建不起来。sing-box 的 version 是 uint8，只认 1、2（option/udp_over_tcp.go）。
            # 以前没写时填 2——和 mihomo 用的 1 不一样，服务器只认一种时连不上；写了 256 这种值照抄，整份 SFA 配置启动不了
            # （GPT 审核 r22 第二份送审稿 A01；没写时填 2 是交这一稿前自查发现的）
            ob["udp_over_tcp"] = {"enabled": True, "version": v or 1}
        _dial(d, used, ob, False)
    elif t == "vmess":
        ob["type"] = "vmess"
        ob["uuid"] = _req(d, used, "uuid")
        ob["alter_id"] = _singbox_int(_take(d, used, "alterId", 0), "alterId")
        # mihomo 先把 cipher 转成小写（adapter/outbound/vmess.go 的 NewVmess：strings.ToLower），AES-128-GCM 和 aes-128-gcm 一样（R22-F08）
        cipher = _take(d, used, "cipher")
        ob["security"] = _enum("auto" if cipher is None or cipher == "" else _text(cipher, "cipher").lower(), VMESS_SECURITY, "cipher")
        if _bool(d, used, "global-padding", False):
            ob["global_padding"] = True
        if _bool(d, used, "authenticated-length", False):
            ob["authenticated_length"] = True
        pe = _packet_encoding(d, used, None)
        if pe:
            ob["packet_encoding"] = pe
        tls = _tls(d, used, sni_key="servername", default_enabled=False, notes=notes)
        if tls:
            ob["tls"] = tls
            if ob["security"] == "auto":
                # sing-box 1.14.1、1.12.0 遇到 auto 又开了 TLS，会把内层加密改成 zero（protocol/vmess/outbound.go），只靠外层 TLS；
                # mihomo 的 auto 按处理器架构选（MetaCubeX/sing-vmess v0.2.5 protocol.go 的 AutoSecurityType）：arm64、amd64 上是
                # aes-128-gcm，内层照样加密。这里照它写明 aes-128-gcm，在报告里说明（GPT 审核 r22 送审稿 R22-F09；没有照它的建议跳过：
                # 这种节点很常见，跳过就用不了。32 位 ARM 上 mihomo 选的是 chacha20-poly1305，写 aes-128-gcm 照样能连，只是慢一点）
                ob["security"] = "aes-128-gcm"
                notes.append("cipher 是 auto 又开了 TLS：sing-box 会把内层加密改成 zero（只靠外层 TLS），"
                             "mihomo 在 arm64 / amd64 上用的是 aes-128-gcm，这里照它写明 aes-128-gcm")
        tr = _transport(d, used)
        if tr:
            ob["transport"] = tr
        _http_over_tls(d, ob)
        _h2_without_tls(d, ob)
        _ws_host_and_sni(ob, notes)
        _dial(d, used, ob, False)
    elif t == "vless":
        ob["type"] = "vless"
        ob["uuid"] = _req(d, used, "uuid")
        flow = _take(d, used, "flow")
        if flow is not None and flow != "":
            # mihomo（adapter/outbound/vless.go 的 NewVless）：不到 16 个字符的 flow 当成没写；满 16 个的只取前 16 个，
            # 必须是 xtls-rprx-vision，不是就报错（R22-F08：xtls-rprx-vision-udp443 在 mihomo 里就是 xtls-rprx-vision）
            # 长度按 UTF-8 字节算：mihomo 是 Go 的 len(option.Flow)，数的是字节，不是字符（GPT 审核 r22 第二份送审稿 A03：
            # 以前按 Python 的字符数，六个汉字（18 字节）在这里被当成“不到 16 个”丢掉，mihomo 却进了“取前 16 字节”那一支、报错）
            flow = _text(flow, "flow")
            raw = flow.encode("utf-8")
            if len(raw) < 16:
                notes.append(f"flow 写的是 {_val(flow, 'flow')}，不到 16 个字节：mihomo 当成没写（普通 VLESS），这里也不写")
            elif raw[:16] != b"xtls-rprx-vision":
                raise Unsupported(f"flow={_val(flow, 'flow')}：mihomo 只取前 16 个字节，不是 xtls-rprx-vision，"
                                  "mihomo 也建不起这个节点")
            else:
                if len(raw) > 16:
                    notes.append(f"flow 写的是 {_val(flow, 'flow')}：mihomo 只取前 16 个字节，按 xtls-rprx-vision 处理")
                ob["flow"] = _enum("xtls-rprx-vision", VLESS_FLOWS, "flow")
        if d.get("encryption") not in (None, "", "none"):
            used.add("encryption")
            raise Unsupported("VLESS encryption 在 sing-box 中不支持")
        used.add("encryption")
        ob["packet_encoding"] = _packet_encoding(d, used, "xudp")
        tls = _tls(d, used, sni_key="servername", default_enabled=False, notes=notes)
        if tls:
            ob["tls"] = tls
        tr = _transport(d, used)
        if tr:
            ob["transport"] = tr
        _http_over_tls(d, ob)
        _h2_without_tls(d, ob)
        _ws_host_and_sni(ob, notes)
        _dial(d, used, ob, False)
    elif t == "trojan":
        ob["type"] = "trojan"
        ob["password"] = _req(d, used, "password")
        if "ss-opts" in d:
            used.add("ss-opts")
            raise Unsupported("trojan ss-opts（trojan-go）不支持")
        # 普通 TCP 和 ws 都总是走 TLS；以前按订阅里的 tls: false 把 TLS 关掉（全项目复核 F01），见 _forced_tls
        ob["tls"] = _forced_tls(d, used, notes, "Trojan")
        if not _trojan_ignored_network(d, used, notes):
            tr = _transport(d, used)          # 只剩 ws、grpc（和没写 / tcp）
            if tr:
                ob["transport"] = tr
        _ws_host_and_sni(ob, notes)
        _dial(d, used, ob, False)
    elif t == "hysteria2":
        ob["type"] = "hysteria2"
        # 先看 password，没写或是空的再看 auth（以前用 or：不加引号的 password: 0 在 Python 里是假，被当成缺密码，另一个 AI 的 F03）
        pw = _take(d, used, "password")
        if pw is None or pw == "":
            pw = _take(d, used, "auth")
        used.add("auth")
        if pw is None or (isinstance(pw, str) and not pw.strip()) or isinstance(pw, (dict, list, bool)):
            raise Unsupported("缺少必填字段 password")
        ob["password"] = _text(pw, "password")
        ports = _take(d, used, "ports")
        if ports is not None and ports != "":
            ob["server_ports"] = _hy2_ports(_text(ports, "ports"))
            hop = _take(d, used, "hop-interval")
            if hop is not None and hop != "":
                start, end = _hy2_hop(_text(hop, "hop-interval"))
                ob["hop_interval"] = _duration(start, "s", "hop-interval")
                if end > start:
                    notes.append(f"hop-interval 是区间 {start}-{end} 秒：sing-box 1.12 没有区间的写法，这里按 {start} 秒固定间隔换端口")
        used.add("hop-interval")
        for key, field in (("up", "up_mbps"), ("down", "down_mbps")):
            if key in d:
                mbps = _mbps(_take(d, used, key), key, notes)
                if mbps is not None:
                    why = singbox_int_problem(mbps)
                    if why:
                        raise Unsupported(f"{key} 换算成 Mbps {why}：sing-box 读配置时报错，整份配置启动不了")
                    ob[field] = mbps
        obfs = _take(d, used, "obfs")
        if obfs:
            if obfs != "salamander":
                raise Unsupported(f"hysteria2 obfs={_val(obfs, 'obfs')} 不支持")
            ob["obfs"] = {"type": "salamander", "password": _req(d, used, "obfs-password")}
        used.add("obfs-password")
        ob["tls"] = _forced_tls(d, used, notes, "Hysteria2", quic=True)
        _dial(d, used, ob, True)
    elif t == "tuic":
        ob["type"] = "tuic"
        if "token" in d:
            used.add("token")
            raise Unsupported("TUIC v4（token）不支持，仅支持 v5")
        ob["uuid"] = _text(_req(d, used, "uuid"), "uuid")
        why = uuid_problem(ob["uuid"])
        if why:
            raise Unsupported(f"uuid 不是合格的 UUID（{why}）：sing-box 读配置时报错、整份配置启动不了；mihomo 当成全零，连接时认证失败")
        ob["password"] = _req(d, used, "password")
        cc = _take(d, used, "congestion-controller")
        if cc:
            ob["congestion_control"] = _enum(_text(cc, "congestion-controller"), TUIC_CONGESTION, "congestion-controller")
        mode = _take(d, used, "udp-relay-mode")
        if mode is not None and mode != "":
            # mihomo（adapter/outbound/tuic.go 的 NewTuic）：文字字段，只有 quic 是 QUIC，别的一律当 native。
            # sing-box 1.14.1、1.12.0 的 check 收任意文字、整数和 true / false 才报错（GPT 审核 r22 第二份送审稿 F-I2 的对照），
            # 以前原样照抄：写成数字、布尔时整份 SFA 配置启动不了，写成别的文字时和 mihomo 的意思不一定一样
            mode = _text(mode, "udp-relay-mode")
            if mode not in ("quic", "native"):
                notes.append(f"udp-relay-mode 写的是 {_val(mode, 'udp-relay-mode')}：mihomo 只把 quic 当 QUIC，别的都当 native，这里写 native")
            ob["udp_relay_mode"] = "quic" if mode == "quic" else "native"
        if _bool(d, used, "reduce-rtt", False):
            ob["zero_rtt_handshake"] = True
        hb = _take(d, used, "heartbeat-interval")
        if hb is not None and hb != "":
            n = _go_int(hb, "heartbeat-interval")
            if n <= 0:
                # mihomo 把 0 和负数当成没写，用 10 秒（v1.19.31 adapter/outbound/tuic.go 第 161–163 行）；以前负数原样写成
                # “-5ms”交给 sing-box，0 不写、交给 sing-box 自己的默认。照 mihomo 明写 10 秒（2026-12-08 对比另一个 AI 的重写版时发现）。
                # sing-box 自己的默认也是 10 秒，但只管 0：sing-quic tuic/client.go（1.12.0 用的 v0.5.0-beta.3 第 54–56 行、1.14.1 用的
                # v0.7.0 第 55–57 行）只把 0 改成 10 秒，负数原样交给定时器（docs/08 第 31 轮）。所以订阅没写时仍不写
                notes.append(f"heartbeat-interval 写的是 {n}：mihomo 当成没写、用 10 秒，这里照写 10 秒")
                n = 10000
            ob["heartbeat"] = _duration(n, "ms", "heartbeat-interval")
        if _bool(d, used, "disable-sni", False):
            raise Unsupported("disable-sni 暂未映射")
        for k in ("request-timeout", "max-udp-relay-packet-size", "max-open-streams", "fast-open", "ip"):
            if k in d:
                used.add(k)
                raise Unsupported(f"tuic {k} 暂未映射")
        ob["tls"] = _forced_tls(d, used, notes, "TUIC", quic=True)
        _dial(d, used, ob, True)
    elif t == "anytls":
        ob["type"] = "anytls"
        ob["password"] = _req(d, used, "password")
        for a, b in (("idle-session-check-interval", "idle_session_check_interval"),
                     ("idle-session-timeout", "idle_session_timeout")):
            v = _take(d, used, a)
            if v is not None:
                ob[b] = _duration(_go_int(v, a), "s", a)
        v = _take(d, used, "min-idle-session")
        if v is not None:
            ob["min_idle_session"] = _singbox_int(v, "min-idle-session")
        ob["tls"] = _forced_tls(d, used, notes, "AnyTLS")
        _dial(d, used, ob, False)
    elif t in ("socks5", "http"):
        ob["type"] = "socks" if t == "socks5" else "http"
        if t == "socks5":
            ob["version"] = "5"
        u = _take(d, used, "username")
        pw = _take(d, used, "password")
        if u is not None and u != "":
            ob["username"] = _text(u, "username")
        if pw is not None and pw != "":
            ob["password"] = _text(pw, "password")
        if t == "http":
            tls = _tls(d, used, sni_key="sni", default_enabled=False, notes=notes)
            if tls:
                ob["tls"] = tls
            if "headers" in d:
                used.add("headers")
                raise Unsupported("http 代理自定义 headers 暂未映射")
        else:
            if _bool(d, used, "tls", False):
                raise Unsupported("socks5 over TLS 在 sing-box 中不支持")
            _bool(d, used, "skip-cert-verify", False)     # 没有 TLS 时用不到，只查写法（全项目复核 F02）
        _dial(d, used, ob, False)
    else:
        raise Unsupported(f"不支持的协议类型 {_val(t, 'type')}")

    leftover = set(d) - used
    if leftover:
        raise Unsupported(f"存在未映射的参数 {_keys_shown(leftover)}")
    _plain_json(ob, "出站")
    return ob


class SubscriptionLoader(yaml.SafeLoader):
    """按 mihomo 的读法解析订阅（第二份全项目复核 C3；2026-11-19 按 r22 送审稿的两份审核重写：GPT 的 R22-F12、F13，
    另一个 AI 的 F01、F02）。mihomo v1.19.31 用 go.yaml.in/yaml/v3 v3.0.5（go.mod），它决定不带引号的值是什么类型的办法
    （resolve.go 的 resolve）和 PyYAML 的 YAML 1.1 读法不同，这里照它来，见 go_plain_scalar：
      - 布尔只认 true / True / TRUE / false / False / FALSE；yes、no、on、off、y、n 都是文字；
      - 以数字、+、-、. 开头的：先看是不是日期（四种写法，日期不存在的不算），再去掉下划线按 Go 的 ParseInt、ParseUint
        （64 位）读整数，再按小数读，都不是就保留原来的文字。以前 0x_、2026-02-30 这类值会让整份订阅读不下去，
        超过 64 位的整数照原样留成整数（mihomo 读成小数、再写成科学计数法）；
      - 同一个键在同一张表里写了两次：mihomo（go-yaml 的 decode.go）读这张表时报 mapping key already defined，订阅整份读不了，
        这里也整份不转换，只报键名和行号（以前悄悄用了后一个值，例如 skip-cert-verify 先 true 后 false）。查哪些表见 duplicate_keys。
    null、合并键（<<）照 PyYAML 的；“=”在 PyYAML 里是一个特别的值、SafeLoader 读到会出错，go-yaml 当文字，这里也当文字。
    年份是 0000 的日期 go-yaml 也读成时间（Go 的 time 有 0 年），Python 的日期表示不了，这里留成文字：只差在 mihomo 读不了这个节点、
    转换器把它当文字转出来。"""


MERGE_TAG = "tag:yaml.org,2002:merge"


def duplicate_keys(root) -> list:
    """订阅里同一张表写了两次的键：[(键, 第一次的行, 重复的行)]。在组装出节点树以后、构造之前查（load_clash_proxies）。
    照 mihomo 的范围：它用 proxy-providers 读订阅时只认 proxies 这一个字段（v1.19.31 adapter/provider/provider.go 的 ProxySchema），
    go-yaml 只在真正读进来的表上查重复——最外层和 proxies 里面（顺着锚点、合并用到的表也算）。别的部分（proxy-groups、rules、
    不认识的键）它不读也不查，转换也用不到，这里同样不查。比的是键的原文，合并（<<）进来的键被同名的键盖掉是合法的。
    2026-11-19 交送审稿前自查改的：以前在构造每张表时查，又查整份订阅——PyYAML 构造时会把合并展开进被引用的那张表，
    那张表要是自己也合并、又盖掉了继承来的键，轮到它时就被误认成重复；mihomo 不读的部分里有重复也会整份不转换（官方 mihomo 实测
    两种都能读，handoff/notes/r22b_review_probes.py）。"""
    found, walked, tops = [], set(), set()

    def own_keys(node):
        seen = {}
        for key_node, _ in node.value:
            if isinstance(key_node, yaml.ScalarNode):
                line = key_node.start_mark.line + 1
                if key_node.value in seen:
                    found.append((key_node.value, seen[key_node.value], line))
                else:
                    seen[key_node.value] = line

    def walk(node):                                   # proxies 里面：每一张表都查
        if id(node) in walked:
            return
        walked.add(id(node))
        if isinstance(node, yaml.MappingNode):
            own_keys(node)
            for key_node, value_node in node.value:
                walk(key_node)
                walk(value_node)
        elif isinstance(node, yaml.SequenceNode):
            for item in node.value:
                walk(item)

    def top(node):                                    # 最外层和用 << 合并进最外层的表：只查它们自己的键
        if id(node) in tops:
            return
        tops.add(id(node))
        own_keys(node)
        for key_node, value_node in node.value:
            if key_node.tag == MERGE_TAG:
                for m in value_node.value if isinstance(value_node, yaml.SequenceNode) else [value_node]:
                    if isinstance(m, yaml.MappingNode):
                        top(m)

    def effective_proxies(node, seen):
        """真正生效的那一份 proxies：自己写的优先；没写时按 << 列出的顺序，第一个带 proxies 的表（它自己也按这个规则找）。
        被盖掉的那几份 mihomo 不读，也就不查（GPT 审核 r22 第二份送审稿 F-N3 的“合并这一半”：以前每一份都进去查，
        被盖掉的那份里有重复键时整份误拒）。"""
        for key_node, value_node in node.value:
            if isinstance(key_node, yaml.ScalarNode) and key_node.tag != MERGE_TAG and key_node.value == "proxies":
                return value_node
        for key_node, value_node in node.value:
            if key_node.tag == MERGE_TAG:
                for m in value_node.value if isinstance(value_node, yaml.SequenceNode) else [value_node]:
                    if isinstance(m, yaml.MappingNode) and id(m) not in seen:
                        seen.add(id(m))
                        got = effective_proxies(m, seen)
                        if got is not None:
                            return got
        return None

    if isinstance(root, yaml.MappingNode):
        top(root)
        eff = effective_proxies(root, set())
        if eff is not None:
            walk(eff)
    return found


GO_PLAIN_TAG = "tag:proxy-rules.local,2026:go-plain"
SubscriptionLoader.yaml_implicit_resolvers = {
    k: [(tag, rx) for tag, rx in v if tag not in ("tag:yaml.org,2002:bool", "tag:yaml.org,2002:int", "tag:yaml.org,2002:float",
                                                  "tag:yaml.org,2002:timestamp", "tag:yaml.org,2002:value")]
    for k, v in yaml.SafeLoader.yaml_implicit_resolvers.items()}
SubscriptionLoader.add_implicit_resolver("tag:yaml.org,2002:bool", re.compile(r"^(?:true|True|TRUE|false|False|FALSE)$"), list("tTfF"))
SubscriptionLoader.add_implicit_resolver(GO_PLAIN_TAG, re.compile(r"^[-+.0-9]"), list("-+.0123456789"))

# go-yaml v3.0.5 resolve.go：yamlStyleFloat、resolveMap 里的特殊小数、allowedTimestampFormats
_YAML_STYLE_FLOAT = re.compile(r"[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?")
_GO_SPECIAL_FLOATS = {**{x: math.nan for x in (".nan", ".NaN", ".NAN")},
                      **{x: math.inf for x in (".inf", ".Inf", ".INF", "+.inf", "+.Inf", "+.INF")},
                      **{x: -math.inf for x in ("-.inf", "-.Inf", "-.INF")}}
_GO_TIMESTAMPS = (   # 2006-1-2T15:4:5.999999999Z07:00、小写 t 的同一种、2006-1-2 15:4:5.999999999、2006-1-2（Go 的 time.Parse）
    # 数字只认 0–9（Python 的 \d 还认全角等别的数字，Go 不认；2026-11-19 交送审稿前自查改的）
    re.compile(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})T([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2})(?:[.,][0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})"),
    re.compile(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})t([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2})(?:[.,][0-9]+)?(Z|[+-][0-9]{2}:[0-9]{2})"),
    re.compile(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2}) ([0-9]{1,2}):([0-9]{1,2}):([0-9]{1,2})(?:[.,][0-9]+)?()"),
    re.compile(r"([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})()()()()"))


def _go_timestamp(s: str):
    """go-yaml 的 parseTimestamp：前四位是数字、接着是“-”，再按四种写法用 Go 的 time.Parse 试（日期、时间要真实存在）。
    认得出就返回 datetime.date，否则 None。"""
    if not re.match(r"[0-9]{4}-", s):
        return None
    for rx in _GO_TIMESTAMPS:
        m = rx.fullmatch(s)
        if not m:
            continue
        y, mo, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
        clock = [int(x) for x in m.group(4, 5, 6) if x]
        zone = m.group(7)
        if zone not in ("", "Z") and (int(zone[1:3]) > 24 or int(zone[4:6]) > 60):
            continue
        if clock and (clock[0] >= 24 or clock[1] >= 60 or clock[2] >= 60):
            continue
        try:
            return datetime.date(y, mo, day)
        except ValueError:
            continue
    return None


def _go_float(s: str):
    """Go 的 strconv.ParseFloat 在十进制写法上（调用前写法已经核对过）：得到无穷大就是越界，算读不出来。"""
    try:
        f = float(s.replace("_", ""))
    except ValueError:
        return None
    return None if math.isinf(f) else f


def go_plain_scalar(s: str):
    """不带引号、以数字、+、-、. 开头的值：照 go-yaml v3.0.5 的 resolve 依次试，返回 int、float、datetime.date，或者原来的文字。"""
    if s in _GO_SPECIAL_FLOATS:
        return _GO_SPECIAL_FLOATS[s]
    if s[0] == ".":                                                   # 只当小数试（带下划线时照 Go 的规则）
        if re.fullmatch(r"\.[0-9_]+(?:[eE][-+]?[0-9_]+)?", s) and _go_underscore_ok(s):
            f = _go_float(s)
            if f is not None:
                return f
        return s
    ts = _go_timestamp(s)
    if ts is not None:
        return ts
    plain = s.replace("_", "")
    for v in (_go_parse_int(plain), _go_parse_uint(plain)):
        if v is not None:
            return v
    if _YAML_STYLE_FLOAT.fullmatch(plain):
        f = _go_float(plain)
        if f is not None:
            return f
    for prefix, base in (("0b", 2), ("-0b", 2), ("0o", 8), ("-0o", 8)):
        if plain.startswith(prefix):
            digits = plain[len(prefix):]
            v = _go_parse_int(("-" if prefix[0] == "-" else "") + digits, base)
            if v is None and prefix[0] != "-":
                v = _go_parse_uint(digits, base)
            if v is not None:
                return v
    return s


SubscriptionLoader.add_constructor(GO_PLAIN_TAG, lambda loader, node: go_plain_scalar(loader.construct_scalar(node)))


class SafeError(ValueError):
    """消息里只有位置、类型这类信息，不带订阅链接、节点密码等原文，可以原样显示在终端上（第 28 轮审核第一部分第 3 条）。
    键名也算订阅里的原文（第 32 轮 R05），只有下面 _SHOWABLE_KEYS 里的才显示。"""


# 重复的键报错时可以显示名字的键：mihomo 订阅里常见的字段名（字段名本身不是凭据）。别的键名是订阅写的，
# 可以是任意文字——有人把整条链接、密码写成了键（第 32 轮 R05：GPT 用一个无害的标记复现，报错原样带出了它），只报行号
_SHOWABLE_KEYS = frozenset({
    "proxies", "proxy-groups", "rules", "proxy-providers", "name", "type", "server", "port", "password", "uuid", "alterId",
    "cipher", "udp", "tls", "sni", "servername", "skip-cert-verify", "client-fingerprint", "fingerprint", "alpn", "network",
    "ws-opts", "h2-opts", "http-opts", "grpc-opts", "path", "headers", "Host", "host", "plugin", "plugin-opts", "mode",
    "flow", "reality-opts", "public-key", "short-id", "username", "version", "psk", "obfs", "obfs-password", "up", "down",
    "smux", "enabled", "protocol", "max-connections", "min-streams", "max-streams", "padding", "token", "congestion-controller",
    "udp-relay-mode", "reduce-rtt", "heartbeat-interval", "request-timeout", "ip-version", "packet-encoding",
    "udp-over-tcp", "udp-over-tcp-version", "idle-session-check-interval", "idle-session-timeout", "min-idle-session",
    "ports", "hop-interval", "dialer-proxy", "interface-name", "routing-mark", "tfo", "mptcp",
})


_KNOWN_KEYS = _SHOWABLE_KEYS | _MIHOMO_FIELDS


def _dup_key_shown(key) -> str:
    return f" {key}" if isinstance(key, str) and key in _SHOWABLE_KEYS else "一个键（键名是订阅里写的，不显示）"


def load_clash_proxies(text: str) -> List[dict]:
    loader = SubscriptionLoader(text)
    try:
        root = loader.get_single_node()
        dups = duplicate_keys(root)
        if dups:
            shown = "；".join(f"第 {line} 行的{_dup_key_shown(key)}（第 {first} 行已经有了）" for key, first, line in dups[:5])
            more = f"等 {len(dups)} 处" if len(dups) > 5 else ""
            raise SafeError(f"订阅里同一个键在同一处写了两次：{shown}{more}。mihomo 读这样的订阅会整份报错（mapping key already defined），"
                             "这里也不猜用哪一个，整份不转换；请让机场修正订阅")
        data = loader.construct_document(root) if root is not None else None
    finally:
        loader.dispose()
    if isinstance(data, dict) and isinstance(data.get("proxies"), list):
        return data["proxies"]
    raise SafeError("不是 Clash / mihomo 格式的订阅（缺少 proxies 列表）。"
                     "请在机场处选择 Clash / mihomo 格式，或用 --singbox-sub-url 自动以 clash.meta UA 下载。")


def safe_reason(e: BaseException) -> str:
    """出错时显示什么：只给位置、类型这类信息，不显示订阅内容、订阅链接、节点密码这类原文（第 28 轮审核第一部分第 3 条：
    以前把异常原文整个打到终端上，YAML 报错会带出出错的那一行订阅，urllib 的个别报错会带出整个链接）。
    2026-12-14 从 build.py 挪过来，节点名工具也用（家宽版审核第 2 轮 X3：YAML 报错原样带出了出错那一行的密码）。"""
    import errno
    import os
    import traceback
    import urllib.error
    if isinstance(e, SafeError):
        return str(e)
    if isinstance(e, yaml.MarkedYAMLError):
        m = e.problem_mark or e.context_mark
        return "订阅 / 节点文件不是合格的 YAML" + (f"（第 {m.line + 1} 行第 {m.column + 1} 列附近）" if m else "")
    if isinstance(e, yaml.YAMLError):
        return "订阅 / 节点文件不是合格的 YAML"
    if isinstance(e, urllib.error.HTTPError):
        return f"下载订阅失败：HTTP {e.code}"
    if isinstance(e, urllib.error.URLError):
        return f"下载订阅失败：连不上（{type(e.reason).__name__}）"
    if isinstance(e, UnicodeDecodeError):
        return f"{type(e).__name__}：文件不是 UTF-8 文字（第 {e.start} 个字节附近）"
    if isinstance(e, OSError) and e.errno:
        return f"{type(e).__name__}（{errno.errorcode.get(e.errno, e.errno)}）"
    tb = traceback.extract_tb(e.__traceback__)
    where = f"，出错位置 {os.path.basename(tb[-1].filename)} 第 {tb[-1].lineno} 行" if tb else ""
    return f"{type(e).__name__}{where}（为了不把订阅链接、节点密码显示出来，这里不显示异常原文）"


def single_url_problem(url) -> str:
    """--singbox-sub-url 只收一个 http / https 订阅链接；不是的话返回原因（不含链接本身），联网以前就拒绝。
    第 28 轮审核第一部分第 2 条：README 以前教人把可能有好几个机场的 SUB_URLS（逗号分开）整个交给它，
    几个链接连在一起时，整串发给第一家机场，后面几家的订阅地址（带着它们的凭据）就成了第一家收到的请求内容。"""
    if not isinstance(url, str) or not url:
        return "是空的"
    if any(c.isspace() for c in url):
        return "里面有空格或换行，像是几个链接连在一起"
    if url.count("://") > 1:
        return f"里面有 {url.count('://')} 个“://”，像是几个链接连在一起（SUB_URLS 可以有几个，SFA 只能用一个）"
    if "://" not in url or url.split("://", 1)[0].lower() not in ("http", "https"):
        return "不是 http:// 或 https:// 开头"
    return ""


def fetch_subscription(url: str) -> str:
    why = single_url_problem(url)
    if why:
        raise SafeError(f"订阅链接{why}")
    req = urllib.request.Request(url, headers={"User-Agent": "clash.meta"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", errors="replace")


# 报告里显示节点名：名字里有控制字符、换行、改变文字方向的字符时，换成带引号、转义过的写法，免得终端上一行报告被拆开、
# 前后颠倒，看起来像另一个节点（第 28 轮审核第二部分；配置里写的仍是原名，sing-box 的 JSON 本来就转义）。
# 第 32 轮 R06：节点分组报告（regions.render_report）以前用的是原名，换行照样把一行拆成两行；两份报告现在共用 regions 里的这一个
from .regions import UNSAFE_SHOWN as _UNSAFE_SHOWN, shown_name as _shown  # noqa: E402

# 名字里有换行：mihomo、Stash 等的节点筛选正则里的“.”不匹配换行，逐步分类却看整个名字，两边分到的地区不一样
# （第 32 轮 R06：“香港\n01”逐步分类是香港，筛选正则哪个地区都不进）。哪个算对没有可靠的依据，SFA 里不收这种节点、写进报告
_LINE_BREAKS = re.compile("[\n\r\x0b\x0c\x85\u2028\u2029]")


def _type_shown(d: dict) -> str:
    """报告里写的节点类型：mihomo 认的类型名照写，别的只写是什么样的值（第 33 轮 F10：类型也是订阅写的）。"""
    t = d.get("type")
    if isinstance(t, str) and t.lower() in _KNOWN_TYPES:
        return t.lower()
    return "类型不认识：" + _desc(t) if t is not None else "没写类型"


def convert(proxies: List[dict], reserved=frozenset(), share: List[str] | None = None) -> Tuple[List[dict], List[str], Dict[str, str]]:
    """返回 (sing-box 出站, 报告, 改名表 {新标签: 订阅里的原名})。
    reserved：配置里节点以外的出站标签（策略组、DIRECT、无可用节点）。节点与它们同名时 sing-box 会拒绝整份配置，
    所以改名并写进报告，筛选和固定节点仍按原名匹配（审核 F02）。
    share：给了列表时，每一行报告另写一行不带节点名字的（“第 3 项（ss）：跳过：……”），可以整段发给别人看（第 33 轮 F10：
    名字本身也可能是私人的）。原因里的字只来自固定的说明和词表，订阅里的数字（端口、速率）可能出现。"""
    out, report, seen, renamed = [], [], set(), {}
    share = [] if share is None else share
    taken = set(reserved)
    from .verify import node_problems   # 放在这里：verify 也引用本模块
    for i, d in enumerate(proxies, 1):
        if not isinstance(d, dict):
            report.append(f"跳过第 {i} 项：不是节点（{type(d).__name__}）")
            share.append(f"第 {i} 项：跳过：不是节点（{type(d).__name__}）")
            continue
        where = unencodable(d)
        if where:
            # 第 33 轮 F09：订阅里写成 "\uD800" 这种转义的孤立代理码位，PyYAML 照收，写盘、算摘要时才出错，以前整次生成退出。
            # 只写第几项、哪个字段，不写名字和值（名字本身可能就写不出来）。mihomo 用的 go.yaml.in/yaml/v3 v3.0.5 读到这种转义
            # 直接报错（scannerc.go 第 2575 行 found invalid Unicode character escape code），整份订阅都读不进来
            report.append(f"跳过第 {i} 项：字段 {where} 里有写不成 UTF-8 的字符（孤立的代理码位，多半是订阅里写成了 \\uD800 这种转义）。"
                          "这里只跳过这一项；Clash 系客户端（mihomo）读到这种写法整份订阅都读不进来，请让机场改掉")
            share.append(f"第 {i} 项：跳过：" + report[-1].split("：", 1)[1])
            continue
        name = d.get("name")
        if not isinstance(name, str):
            # 第 32 轮 R06：以前把不是文字的名字 json.dumps 成文字再显示——名字是“以日期为键的表”时 json.dumps 本身就抛 TypeError，
            # 而且在下面逐个节点的 try 外面，整份 SFA 配置都不生成、好节点也没了。现在只报第几项、名字是什么类型，不转换原对象
            report.append(f"跳过第 {i} 项（{_type_shown(d)}）：名称不是文字（{'没写名称' if name is None else type(name).__name__}）")
            share.append(f"第 {i} 项（{_type_shown(d)}）：跳过：名称不是文字")
            continue
        shown = _shown(name)
        if _LINE_BREAKS.search(name):
            report.append(f"跳过 {shown}（{_type_shown(d)}）：名称里有换行。各客户端的节点筛选正则遇到换行，和这里的逐步分类结果不一样"
                          "（哪个地区都不进，或者进了别的地区），不确定该进哪组，不收；请让机场改名")
            share.append(f"第 {i} 项（{_type_shown(d)}）：跳过：名称里有换行")
            continue
        notes = []
        # 转换、写盘前的逐节点检查、提示的格式化都在这一个 try 里：哪一步出了没料到的错，都只跳过这一个节点
        # （以前写盘前检查和提示在 try 外面，第 32 轮 R06）
        try:
            if name in seen:
                raise Unsupported("节点名称重复")
            ob = convert_one(d, notes)
            # 写盘前检查对每个节点出站查的那些，这里逐个节点先查一遍：有问题只跳过这一个，不拖累整批
            # （第 28 轮审核第一部分第 4 条：以前空的 Host 列表转换器收下、写盘前检查不收，整份 SFA 配置都不生成）
            # 检查结果里写“第几项”、不写名字：原因要能原样放进不带名字的那份（share）
            bad = node_problems(dict(ob, tag=f"第 {i} 项"))
            if bad:
                raise Unsupported(f"转出来的节点过不了写盘前检查（{'；'.join(bad)}）")
            hints = [f"提示 {shown}（{_type_shown(d)}）：{_shown(str(x))}" for x in notes]
            share_hints = [f"第 {i} 项（{_type_shown(d)}）：提示：{_shown(str(x))}" for x in notes]
        except Unsupported as e:
            report.append(f"跳过 {shown}（{_type_shown(d)}）：{_shown(str(e))}")
            share.append(f"第 {i} 项（{_type_shown(d)}）：跳过：{_shown(str(e))}")
            continue
        except Exception as e:       # noqa: BLE001
            # 转换器没料到的写法（以前是 OverflowError 漏过去，整份 SFA 配置都不生成：GPT 审核 r22 第二份送审稿 A02）：
            # 只跳过这一个节点、写进报告，别的节点照常生成
            # 只写错误的种类：Python 自己的错误信息里常带着出错的那个值（KeyError 的键、ValueError 的原文），可能是凭据（第 33 轮 F10）
            report.append(f"跳过 {shown}（{_type_shown(d)}）：字段缺失或格式错误（{type(e).__name__}，详情不显示：可能带着订阅里的值）")
            share.append(f"第 {i} 项（{_type_shown(d)}）：跳过：字段缺失或格式错误（{type(e).__name__}）")
            continue
        seen.add(name)
        report += hints
        share += share_hints
        tag = name
        if tag in taken:
            n = 1
            tag = f"{name}（节点）"
            while tag in taken:
                n += 1
                tag = f"{name}（节点{n}）"
            renamed[tag] = name
            report.append(f"改名 {shown} → {_shown(tag)}：与配置里的策略组 / 出站同名，sing-box 不允许重名")
            share.append(f"第 {i} 项：改名：与配置里的策略组 / 出站同名，sing-box 不允许重名，名字后面加了“（节点）”")
        ob["tag"] = tag
        taken.add(tag)
        out.append(ob)
    return out, report, renamed
