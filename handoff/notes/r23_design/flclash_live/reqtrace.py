"""reqtrace.py：逐个请求对账（家宽版审核第 3 轮 C03，2026-12-15）：每个实验请求带一个序号，按序号和本机端口，把同一个请求在三处的记录对上：
  - 客户端：发请求时记下本机端口（sport）、开始 / 结束时刻和结果（node=… / HTTP 状态行 / timeout / …）；
  - 源站（实验台 lab.py）：hello 事件里的路径带着序号（/hello?q=序号），节点按来源地址认出（127.0.0.1 来的是 direct）；
  - 内核日志：混合端口上这个连接的日志行都写着 “127.0.0.1:<sport> -->”：成功的写 “using 组[最后出口]”，
    每次拨号失败写一行 “dial 组 … error: …”（v1.19.31 tunnel/tunnel.go；重试几次就几行）。
以前（logcheck.py）只按整份日志分类，失败行没有对到请求上；成功的最后出口除了直连都放行（C03）。

判定（每个请求一行）：
  不符        成功但出口不在这一步允许的节点里、三处的出口对不上、源站见到直连、失败拨号到了直连或不认识的地址；
  符合        成功，三处的出口一致且在允许的节点里；中途的失败拨号（重试）都落在允许失败的节点上（看得到地址）；
  切换期间失败 请求失败（502、超时），源站没收到这个请求，失败拨号都落在允许失败的节点上（看得到地址）；
  证据不完整  其余：有拨号失败没写地址（超时、EOF 这类，日志只写错误、不写最后拨的地址）、该有的日志行没有、序号对不上……
              “证据不完整”不算通过（审核第 3 轮：“未知”留在未通过栏）。
日志行归到哪个请求（2026-12-15 第一次正式跑以后改）：Linux 会很快把同一个本机端口给下一个连接（实测相隔 3.8 秒），
以前按“端口 + 请求开始前 1 秒到结束后 15 秒”找行，把后一个连接的成功行也算到前一个请求上，判成“不符”（flclash_live/reqtrace_port_reuse_r3.json）。
现在：同一个端口上的行，归“开始时刻不晚于这一行的、最近的那个请求”（以下一个请求的开始时刻分界），而且不晚于它结束后 15 秒；
行里的目标主机还要和请求的主机相同。归不到任何请求的行记为“没对上”。序号重复直接报错。
没有写地址的失败（context deadline exceeded、EOF）：按 v1.19.31 的源码，节点（SOCKS5）的 TCP 连接本身失败时错误写成
“<节点地址> connect error”（adapter/outbound/socks5.go），连上节点以后握手失败才只写 EOF / 超时；直连没有握手，失败时写的是
“dial tcp <地址>”。这是从源码推断的，不当作证据：这种行照样记“证据不完整”，只在说明里附上这条推断。"""
import datetime
import re
import socket
import time

LINE_T = re.compile(r'^time="([^"]+)"')
OK_LINE = re.compile(r"\[(TCP|UDP)\] 127\.0\.0\.1:(\d+) --> (\S+) .* using ([^\[\"]+)(?:\[(.+)\])?\"")
DIAL_LINE = re.compile(r"\[(TCP|UDP)\] dial .*? 127\.0\.0\.1:(\d+) --> (\S+) error: (.*)\"$")
ADDR = re.compile(r"(\d+\.\d+\.\d+\.\d+):(\d+) ")
DIRECT_NAMES = {"DIRECT": "direct", "国内直连": "direct"}     # 日志里直连的最后出口写成这两个名字，源站记作 direct


def req(mix, host, base, tag, path="/hello", timeout=8.0):
    """经混合端口发一个 HTTP 代理请求（每次新连接），路径带序号。返回 {tag, t0, t1, sport, res}。"""
    t0, sport = time.time(), None
    try:
        s = socket.create_connection(("127.0.0.1", mix), timeout=timeout)
        sport = s.getsockname()[1]
        s.settimeout(timeout)
        s.sendall(f"GET http://{host}:{base}{path}?q={tag} HTTP/1.1\r\nHost: {host}:{base}\r\nConnection: close\r\n\r\n".encode())
        buf = b""
        while True:
            c = s.recv(65536)
            if not c:
                break
            buf += c
        s.close()
        txt = buf.decode(errors="replace")
        status = txt.split("\r\n", 1)[0]
        body = txt.split("\r\n\r\n", 1)[1].strip() if "\r\n\r\n" in txt else ""
        res = body if status.startswith("HTTP/1.1 200") and body.startswith("node=") else (status or "empty")
    except socket.timeout:
        res = "timeout"
    except OSError as e:
        res = "oserr:" + type(e).__name__
    return {"tag": tag, "t0": t0, "t1": time.time(), "sport": sport, "res": res, "host": host}


def _epoch(ts):
    # 2026-12-14T13:14:32.322716952Z → 秒（取到微秒）
    head, frac = ts.rstrip("Z").split(".") if "." in ts else (ts.rstrip("Z"), "0")
    return datetime.datetime.fromisoformat(head).replace(tzinfo=datetime.timezone.utc).timestamp() + float("0." + frac[:6])


def _host(dest):
    return dest.rsplit(":", 1)[0]


def read_log(path):
    """{sport: [(秒, 'ok', 最后出口, 目标主机) | (秒, 'dial', 错误文字, 目标主机)]}"""
    out = {}
    with open(path, encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = LINE_T.match(ln)
            if not m or "127.0.0.1:" not in ln:
                continue
            d = DIAL_LINE.search(ln)
            if d:
                out.setdefault(int(d.group(2)), []).append((_epoch(m.group(1)), "dial", d.group(4), _host(d.group(3))))
                continue
            o = OK_LINE.search(ln)
            if o:
                out.setdefault(int(o.group(2)), []).append((_epoch(m.group(1)), "ok", (o.group(5) or o.group(4)).strip(),
                                                            _host(o.group(3))))
    return out


def assign(reqs, log, slack=15.0, tol=0.05):
    """把日志行分给请求。返回（每个请求的行列表，用掉的 (端口, 时刻) 集合）。
    同一个端口上：一行归开始时刻（减 tol）不晚于它的、最近的那个请求，而且不晚于那个请求结束后 slack 秒；
    请求记了主机的，行里的目标主机要相同。归不到的行不用（算“没对上”）。"""
    by_port = {}
    for i, r in enumerate(reqs):
        if r.get("sport"):
            by_port.setdefault(r["sport"], []).append(i)
    rows = [[] for _ in reqs]
    used = set()
    for sp, idxs in by_port.items():
        idxs.sort(key=lambda i: reqs[i]["t0"])
        for x in log.get(sp, []):
            k = None
            for i in idxs:
                if reqs[i]["t0"] - tol <= x[0]:
                    k = i
                else:
                    break
            if k is None or x[0] > reqs[k]["t1"] + slack:
                continue
            if reqs[k].get("host") and x[3] != reqs[k]["host"]:
                continue
            rows[k].append(x)
            used.add((sp, x[0]))
    return rows, used


def hop(err, base, ports):
    """失败拨号的最后一跳：节点 nX / 占位 / 直连（源站端口）/ 别的地址 / 没写地址"""
    a = ADDR.match(err)
    if not a:
        return "没写地址"
    if a.group(1) == "127.0.0.1" and a.group(2) == "1":
        return "占位"
    if a.group(1) == "127.0.0.1" and int(a.group(2)) in ports:
        return ports[int(a.group(2))]
    if int(a.group(2)) == base:
        return "直连"
    return "别的地址"


BLIND = "失败（日志不写最后一跳）"


def attribute(reqs, log_path, events, base, names, slack=15.0, blind_dials=False):
    """reqs：[{tag, t0, t1, sport, res, ok: 允许成功的节点集合, may_fail: 允许失败拨号的节点集合（可含 "占位"）, ...}]
    names：{节点名: 编号 nX}。每个请求加上 源站、日志成功出口、失败拨号、判定、原因。返回 (各请求, 汇总)。
    blind_dials（2026-12-18，FlClash 0.9.6 的内核用）：它的拨号失败行不写地址。这种“没写地址”不记“证据不完整”，
    请求失败、源站没收到、此外没有别的问题时判“失败（日志不写最后一跳）”，单列，不并进“切换期间失败”：
    只能说没有到源站（实验台里直连一定连得上源站，由直连正对照证明），说不出拨的是哪个节点。
    请求成功但中途有这种失败行的（重试），照样记“证据不完整”。"""
    seen_tags, dup = set(), set()
    for r in reqs:
        (dup if r["tag"] in seen_tags else seen_tags).add(r["tag"])
    if dup:
        raise ValueError(f"序号重复：{sorted(dup)[:5]}")
    log = read_log(log_path)
    rows_of, used = assign(reqs, log, slack)
    ports = {base + 10 + int(n[1:]): n for n in names.values()}
    hello = {}
    for e in events:
        if e.get("kind") == "hello" and "?q=" in e.get("path", ""):
            hello.setdefault(e["path"].split("?q=", 1)[1], []).append(e.get("node"))
    out = []
    for r, rows in zip(reqs, rows_of):
        oks = [DIRECT_NAMES.get(x[2]) or names.get(x[2], x[2]) for x in rows if x[1] == "ok"]
        hops = [hop(x[2], base, ports) for x in rows if x[1] == "dial"]
        seen = hello.get(r["tag"], [])
        res = r["res"]
        bad, short = [], []
        if res.startswith("node="):
            node = res[5:]
            if node not in r["ok"]:
                bad.append(f"成功出口 {node} 不在允许的 {sorted(r['ok'])} 里")
            if seen != [node]:
                bad.append(f"源站见到的是 {seen}") if seen else short.append("源站没有这个序号")
            if oks != [node]:
                (bad if oks else short).append(f"日志成功出口 {oks}" if oks else "日志没有成功行")
        else:
            if seen:
                bad.append(f"请求失败，源站却收到了（{seen}）")
            if oks:
                short.append(f"请求失败，日志却有成功行 {oks}")
            if not hops:
                short.append("请求失败，日志没有拨号失败的行")
        blind = False
        for h in hops:
            if h in ("直连", "别的地址"):
                bad.append(f"失败拨号到了{h}")
            elif h == "没写地址" and blind_dials and not res.startswith("node="):
                blind = True
            elif h == "没写地址":
                short.append("有拨号失败没写地址")
            elif h not in r["may_fail"]:
                bad.append(f"失败拨号到了不该失败的 {h}")
        if "direct" in seen and "direct" not in r["ok"]:
            bad.append("源站见到直连")
        verdict = ("不符" if bad else "证据不完整" if short else "符合" if res.startswith("node=") else BLIND if blind
                   else "切换期间失败")
        out.append({**{k: v for k, v in r.items() if k not in ("ok", "may_fail")},
                    "允许成功": sorted(r["ok"]), "允许失败拨号": sorted(r["may_fail"]),
                    "源站": seen, "日志成功出口": oks, "失败拨号": hops, "判定": verdict,
                    "原因": sorted(set(bad + short))})
    stray = sum(1 for sp, rows in log.items() for x in rows if (sp, x[0]) not in used)
    summary = {k: sum(1 for x in out if x["判定"] == k) for k in ("符合", "切换期间失败", BLIND, "证据不完整", "不符")}
    summary["失败拨号（按请求对上的行）"] = {}
    for x in out:
        for h in x["失败拨号"]:
            summary["失败拨号（按请求对上的行）"][h] = summary["失败拨号（按请求对上的行）"].get(h, 0) + 1
    summary["日志里没对上这些请求的连接行"] = stray
    return out, summary
