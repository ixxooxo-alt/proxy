"""live.py、race2.py 共用（家宽版审核第 2 轮 B04，2026-12-14）：读内核日志（mihomo.log），每条连接看最后出口。
  - 成功的连接：日志写 “using 组[最后出口]”（只有一层时是 “using 出口”），取方括号里的；
  - 拨号失败：日志写 “[TCP] dial 组 (match …) 来源 --> 目标 error: 地址 connect error: …”（v1.19.31 tunnel/tunnel.go），
    结构化的位置只有传进去的组名，最后一跳只能从错误文字里的地址看：实验台节点的端口（BASE+10+编号）、
    占位节点 127.0.0.1:1、源站端口（= 直连）、别的地址；没有地址的列为“未知”。
  - 正对照（规则交给直连的名字）单独数，不算进“没有直连”。
  - 内核自己发起的连接（日志来源写 “mihomo”，例如去国内 DNS 替身查名字：直连的名字要在国内解析，按设计直连）单列，
    只认去 DNS 替身端口的；去别处的照样算进成功出口 / 可疑（2026-12-14 第一次加正对照时发现，live_mh9）。
只看得到写进日志的那些：日志丢了、或错误文字里没有地址的，这里也看不出来；结论只说“看得到的日志里”。
家宽版审核第 3 轮 C03（2026-12-15）：成功连接的最后出口以前除了直连都放行；现在调用方给出登记的出口名单（实验台的节点和占位），
不在名单里的成功出口也算可疑。逐个请求的对账另见 reqtrace.py（这里仍是按整份日志数）。"""
import re

USING = re.compile(r" using ([^\[\"]+)(?:\[(.+)\])?\"")
DIAL = re.compile(r"\] dial .*? error: (.*)$")
ADDR = re.compile(r"(\d+\.\d+\.\d+\.\d+):(\d+) ")


def read(path, base, node_numbers, control_hosts=(), dns_ports=(), allowed_exits=None, blind_dials=False):
    """返回 {连接行, 成功的最后出口, 拨号失败的最后一跳, 正对照记上的直连, 直连, 可疑}。
    直连：成功连接的最后出口是 DIRECT / 国内直连（不算正对照）；可疑：拨号失败的最后一跳不是节点、占位（含直连、别的地址、未知）。
    blind_dials（2026-12-18，FlClash 0.9.6 的内核用）：它的拨号失败行只写错误、不写地址，没有地址的记成
    “日志不写最后一跳”，不算可疑——“没有直连”要靠源站和直连正对照另外证明（调用方负责），这里只是看不出来。"""
    with open(path, encoding="utf-8", errors="replace") as f:
        lines = [x for x in f if "[TCP]" in x or "[UDP]" in x]
    ports = {base + 10 + i: f"n{i}" for i in node_numbers}
    used, dials, ctl, own = {}, {}, 0, {}
    for x in lines:
        m = re.search(r"\] (?:mihomo|concord) --> 127\.0\.0\.1:(\d+) ", x)
        if m and int(m.group(1)) in dns_ports and USING.search(x):
            k = f"去 DNS 替身 127.0.0.1:{m.group(1)}（{USING.search(x).group(1).strip()}）"
            own[k] = own.get(k, 0) + 1
            continue
        is_ctl = any(f" --> {h}:" in x for h in control_hosts)
        m = USING.search(x)
        if m:
            last = m.group(2) or m.group(1).strip()
            if is_ctl:
                ctl += last == "DIRECT"
            else:
                used[last] = used.get(last, 0) + 1
            continue
        m = DIAL.search(x)
        if m:
            a = ADDR.match(m.group(1))
            if not a:
                k = "日志不写最后一跳" if blind_dials else "未知（没有地址）"
            elif a.group(1) == "127.0.0.1" and a.group(2) == "1":
                k = "占位 127.0.0.1:1"
            elif a.group(1) == "127.0.0.1" and int(a.group(2)) in ports:
                k = "节点 " + ports[int(a.group(2))]
            elif int(a.group(2)) == base:
                k = "源站端口（直连）"
            else:
                k = "别的地址 " + a.group(0).strip()
            k = ("正对照 " if is_ctl else "") + k
            dials[k] = dials.get(k, 0) + 1
            continue
        dials["读不出来的行"] = dials.get("读不出来的行", 0) + 1
    direct = {k: v for k, v in used.items() if k in ("DIRECT", "国内直连")}
    odd = {k: v for k, v in dials.items() if not k.startswith(("节点 ", "占位 ", "日志不写最后一跳"))}
    if allowed_exits is not None:
        for k, v in used.items():
            if k not in allowed_exits and k not in direct:
                odd["成功但最后出口不在登记的名单里：" + k] = v
    return {"连接行": len(lines), "成功的最后出口": used, "拨号失败的最后一跳": dials, "正对照记上的直连": ctl,
            "内核自己去 DNS 替身": own, "直连": direct, "可疑": odd}
