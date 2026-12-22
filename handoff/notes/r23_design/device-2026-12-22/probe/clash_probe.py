#!/usr/bin/env python3
"""真机测试用的小工具，Stash、FlClash 通用（两个 App 的控制接口是同一套）。只要 Python 3.8 以上和系统里的 curl。

先设环境变量（值不要写进报告、截图）：
  API    控制接口的地址，例如 http://127.0.0.1:9090
  KEY    接口的密钥；没设密钥就不用写
  PROXY  App 给别的程序用的代理地址，例如 http://127.0.0.1:7890

  python3 clash_probe.py look 配置文件     组数、空组、混进直连的组、选项和顺序，和配置文件对；Stash 还看内存
  python3 clash_probe.py ready            简易版：还停在“无可用节点”的地区，点上第一个真节点
  python3 clash_probe.py regions          Claude 的每个选项各打开一次 claude.ai，看出口在哪个国家
  python3 clash_probe.py dead 台湾         把这个地区点的节点换成连不上的占位，看多久换走、换到哪，再换回来
  python3 clash_probe.py homes 新加坡 台湾  （用简易版）这几个地区的每个家宽节点各打开一次 claude.ai
  python3 clash_probe.py watch 120        120 秒里出现过的连接：网址、规则、一路经过的组和节点
  python3 clash_probe.py dns claude       只有 Stash：查过的网址里带 claude 的，交给了哪个 DNS
  python3 clash_probe.py rules 配置文件    只有 Stash：不真的连接，逐条问命中哪条规则

regions、dead、homes 做完会把选择恢复原样，按 Ctrl-C 中断也会。
输出里没有密钥、节点地址、出口 IP；节点的名字会出现。"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

API, KEY, PROXY = (os.environ.get(k, "").strip().rstrip("/") for k in ("API", "KEY", "PROXY"))
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 接口在本机或局域网，不经过代理
WANT = {"新加坡": "SG", "台湾": "TW", "日本": "JP", "美国": "US", "韩国": "KR"}
HOLDER = "·无可用节点"
KNOWN_DNS = {"223.5.5.5", "119.29.29.29", "1.12.12.12", "1.1.1.1", "8.8.8.8"}
CLAUDE = "https://claude.ai/cdn-cgi/trace"


def call(path, method="GET", body=None, timeout=20):
    req = urllib.request.Request(API + path, method=method, data=None if body is None else json.dumps(body).encode())
    if KEY:
        req.add_header("Authorization", "Bearer " + KEY)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with OPENER.open(req, timeout=timeout) as r:
        raw = r.read()
    try:
        return json.loads(raw) if raw.strip() else None
    except ValueError:
        return raw.decode("utf-8", "replace").strip()          # 有的接口回答的不是 JSON


def q(name):
    return urllib.parse.quote(name, safe="")


def groups():
    """{组名: {type, now, all}}；mihomo 自带的 GLOBAL 不算。"""
    return {k: v for k, v in call("/proxies")["proxies"].items() if v.get("all") is not None and k != "GLOBAL"}


def pick(group, member):
    call("/proxies/" + q(group), "PUT", {"name": member})


def chain(name, g):
    out = [name]
    while out[-1] in g and g[out[-1]].get("now") and len(out) < 9:
        out.append(g[out[-1]]["now"])
    return " → ".join(out)


def trace(url=CLAUDE, wait=25):
    """每次都是一条新连接。只留国家代码，不留 IP。返回 (国家 或 '打不开', 用了几秒)。"""
    t = time.time()
    p = subprocess.run([shutil.which("curl") or "curl", "-s", "-m", str(wait), "--noproxy", "", "-x", PROXY, url],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    m = re.search(rb"^loc=(\w+)", p.stdout, re.M)
    return (m.group(1).decode() if m else "打不开"), round(time.time() - t, 1)


def config(path):
    """我们自己生成的配置文件，写法固定，按行读就行。返回 ({组名: {键: 值}}, [规则])。"""
    out, rules, part, cur = {}, [], "", None
    with open(path, encoding="utf-8") as f:
        for line in f:
            s = line.rstrip("\n")
            if s and not s[0].isspace() and not s.startswith("#"):
                part = s.split(":")[0]
            elif s.strip().startswith("#"):
                continue
            elif part == "proxy-groups" and s.startswith("  - name: "):
                cur = out.setdefault(s[10:].strip().strip("'\""), {})
            elif part == "proxy-groups" and cur is not None and s.startswith("    ") and ": " in s:
                k, v = s.strip().split(": ", 1)
                cur[k] = [x.strip().strip("'\"") for x in v.strip("[]").split(",")] if k in ("proxies", "use") else v
            elif part == "rules" and s.startswith("  - "):
                rules.append(s[4:].strip().strip("'\""))
    return out, rules


def first_real(g, name):
    real = [x for x in g[name]["all"] if HOLDER not in x]
    return real[0] if real else None


def look(path):
    want, _ = config(path)
    g, bad, note = groups(), [], []
    ver, conf = (x if isinstance(x, dict) else {"version": x} for x in (call("/version"), call("/configs")))
    print("版本", ver.get("version"), "| 模式", conf.get("mode"), "| 组数", len(g), "| 配置文件里", len(want))
    try:
        print("内存（只有 Stash 有）：已用", mask(json.dumps(call("/diagnosis/usedMemory"), ensure_ascii=False)),
              "| 还能用", mask(json.dumps(call("/diagnosis/availableMemory"), ensure_ascii=False)))
    except urllib.error.HTTPError:
        pass
    for label, names in (("少了的组", set(want) - set(g)), ("多出来的组", set(g) - set(want))):
        if names:
            bad.append(f"{label}：{'、'.join(sorted(names))}")
    for name, w in want.items():
        if name not in g:
            continue
        have, own = g[name]["all"], w.get("proxies", [])
        nodes = "filter" in w
        if not have:
            bad.append(f"空组：{name}")
        extra = [x for x in have if x.upper() in ("DIRECT", "REJECT", "REJECT-DROP", "COMPATIBLE", "PASS") and x not in own]
        if extra:
            bad.append(f"{name} 里多出了 {'、'.join(extra)}（一共 {len(have)} 个成员）")
        if not nodes and have != own:
            bad.append(f"{name} 的选项和配置文件不一样：{have}")
        region = re.match(r"香港|台湾|日本|新加坡|韩国|美国|其他地区", name.replace("PayPal·", ""))
        holder = region.group() + HOLDER if region else ""
        if nodes and holder and (w.get("include-all") or holder in own) and holder not in have:
            bad.append(f"{name} 里没有占位（{len(have)} 个成员）")
        if nodes and holder and (name.endswith("手动") or "香港·手动" not in want):
            note.append(f"  {name}：真节点 {sum(HOLDER not in x for x in have)} 个；第一个成员 {have[0] if have else '无'}；现在选中 {g[name].get('now')}")
    print("Claude 的选项：", "、".join(g["Claude"]["all"]), "| 现在：", chain("Claude", g))
    print("每个地区：", *note, sep="\n")
    print("有问题的：" if bad else "没有发现问题", *(f"  ✗ {x}" for x in bad), sep="\n")


def ready():
    g = groups()
    for name in g:
        if (name in g["Claude"]["all"] or name in ("香港", "其他地区", "PayPal·美国固定")) and HOLDER in str(g[name].get("now")):
            real = first_real(g, name)
            if real:
                pick(name, real)
            print(f"{name}：{'点上了 ' + real if real else '没有真节点，没动'}")


class Restore:
    """记下这几个组现在选的，退出时恢复。"""

    def __init__(self, *names):
        g = groups()
        self.old = {n: g[n]["now"] for n in names}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for n, x in self.old.items():
            pick(n, x)
        g = groups()
        print("已恢复：", "；".join(f"{n} = {g[n]['now']}" for n in self.old))


def regions():
    with Restore("Claude"):
        g = groups()
        for o in g["Claude"]["all"]:
            pick("Claude", o)
            loc, sec = trace()
            region = next((r for r in WANT if o.startswith(r)), "")
            print(f"{'通过' if loc == WANT.get(region) else '注意'} | {o} | loc={loc} | {sec} 秒 | {chain(o, groups())}")


def dead(region):
    g = groups()
    home = region + "家宽·手动" in g
    manual, option = (region + "家宽·手动", region + "家宽") if home else (region, region)
    holder = region + HOLDER
    if holder not in g[manual]["all"]:
        sys.exit(f"{manual} 里没有“{holder}”，这一项没法这样测（FlClash 简易版就没有，看提示词里另外的办法）")
    with Restore("Claude", manual):
        real = g[manual]["now"] if HOLDER not in str(g[manual]["now"]) else first_real(g, manual)
        pick(manual, real)
        pick("Claude", option)
        print(f"先正常打开一次：loc={trace()[0]}（{real}）")

        def until(done, what, limit=360):
            start, last = time.time(), None
            while time.time() - start < limit:
                at = int(time.time() - start)
                loc, sec = trace(wait=15)
                now = chain(option, groups())
                if (loc, now) != last:
                    print(f"  {what}以后 {at:>3} 秒 | loc={loc}（等了 {sec} 秒）| {now}")
                    last = (loc, now)
                if done(loc, now):
                    return
                time.sleep(max(0, 8 - sec))
            print(f"  {limit} 秒里没有等到")
        pick(manual, holder)
        if home:
            until(lambda loc, now: loc != "打不开" and manual not in now, "换成占位")
            pick(manual, real)
            until(lambda loc, now: loc != "打不开" and manual in now, "换回真节点")
        else:
            for i in range(3):
                loc, sec = trace(wait=60)
                print(f"  第 {i + 1} 次：loc={loc}，等了 {sec} 秒", "（应该打不开）" if loc != "打不开" else "")


def homes(*regs):
    g = groups()
    for r in regs or WANT:
        manual, option = (r + "家宽·手动", r + "家宽") if r + "家宽·手动" in g else (r, r)
        with Restore("Claude", manual):
            pick("Claude", option)
            for n in [x for x in g[manual]["all"] if re.search("家宽|家寬", x) and HOLDER not in x]:
                pick(manual, n)
                loc, sec = trace(wait=15)
                print(f"{'通过' if loc == WANT[r] else '注意'} | {n} | loc={loc} | {sec} 秒")


def watch(seconds="60"):
    seen, end = {}, time.time() + float(seconds)
    print(f"开始看 {seconds} 秒……", flush=True)
    while time.time() < end:
        for c in (call("/connections") or {}).get("connections") or []:
            m = c.get("metadata") or {}
            path = list(reversed(c.get("chains") or []))
            key = (path[0] if path else "?", m.get("host") or m.get("destinationIP") or "?", str(m.get("destinationPort", "")),
                   m.get("network", ""), f"{c.get('rule', '')} {c.get('rulePayload', '')}".strip(), " → ".join(path))
            seen.setdefault(key, set()).add(c.get("id"))
        time.sleep(0.5)
    print("一路经过的组和节点 | 网址:端口 协议 | 规则 | 几条")
    for (_, host, port, net, rule, path), ids in sorted(seen.items(), key=lambda x: x[0]):
        flag = ""
        if re.search(r"claude|anthropic", host) and not path.startswith("Claude"):
            flag = "  ← Claude 的网址没走 Claude 组"
        elif path.startswith("Claude") and re.search("DIRECT|直连|香港", path):
            flag = "  ← Claude 组不该到这里"
        print(f"{path} | {host}:{port} {net} | {rule} | {len(ids)}{flag}")


def mask(text):
    def one(m):
        ip = m.group()
        return ip if ip in KNOWN_DNS else "假地址" if ip.startswith("198.18.") or ip.startswith("198.19.") else "真地址"
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", one, text)
    return re.sub(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F:]*", "真地址（IPv6）", text)


def dns(word="claude|anthropic"):
    data = call("/dns/record")
    rows = data if isinstance(data, list) else next((v for v in (data or {}).values() if isinstance(v, list)), [data])
    hit = [x for x in rows if re.search(word, json.dumps(x, ensure_ascii=False), re.I)]
    print(f"一共 {len(rows)} 条记录，带“{word}”的 {len(hit)} 条：")
    for x in hit:
        print(" ", mask(json.dumps(x, ensure_ascii=False)))


def rules(path):
    _, lines = config(path)
    table = [x.split(",") for x in lines]

    def expect(host):
        for r in table:
            k, v = r[0], r[1]
            if (k == "DOMAIN" and host == v) or (k == "DOMAIN-SUFFIX" and (host == v or host.endswith("." + v))) \
                    or (k == "DOMAIN-KEYWORD" and v in host):
                return r[2]
        return None
    todo, count = [("223.5.5.5", 53, "udp", "REJECT"), ("192.168.1.1", 53, "udp", "DIRECT")], {}
    for r in table:
        if r[0] in ("DOMAIN", "DOMAIN-SUFFIX"):
            count[r[2]] = count.get(r[2], 0) + 1
            if r[2] == "Claude" or count[r[2]] <= 3:
                todo.append((r[1], 443, "tcp", expect(r[1])))
    todo += [(h, 443, "tcp", "国内直连") for h in ("www.baidu.com", "www.bilibili.com", "www.taobao.com", "www.zhihu.com", "www.jd.com")]
    bad = 0
    for host, port, net, want in todo:
        got = call(f"/rules/match?target={q(host)}&port={port}&network={net}&resolve=false")
        text = json.dumps(got, ensure_ascii=False)
        if f'"{want}"' not in text:
            bad += 1
            print(f"  ✗ {host}:{port} {net}，应该是 {want}，回答是 {mask(text)[:300]}")
    print(f"问了 {len(todo)} 个（Claude 的 {count.get('Claude', 0)} 条全问了），对不上的 {bad} 个")


if __name__ == "__main__":
    cmds = {f.__name__: f for f in (look, ready, regions, dead, homes, watch, dns, rules)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    if not API or (sys.argv[1] in ("regions", "dead", "homes") and not PROXY):
        sys.exit("先设环境变量 API（和 PROXY），说明见：python3 clash_probe.py")
    try:
        cmds[sys.argv[1]](*sys.argv[2:])
    except TypeError as e:
        if "positional argument" not in str(e):
            raise
        sys.exit(f"{sys.argv[1]} 后面要写的东西不对，用法见：python3 clash_probe.py")
    except urllib.error.HTTPError as e:
        sys.exit(f"接口回答 {e.code}：{'密钥不对' if e.code == 401 else '没开外部控制，或者没有这个功能'}（{e.url.split('?')[0].replace(API, '')}）")
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"连不上接口：{type(e).__name__}。检查地址、是不是同一个 Wi-Fi、App 有没有在运行")
