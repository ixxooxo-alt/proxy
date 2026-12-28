#!/usr/bin/env python3
"""真机测试用的小工具，Stash、FlClash 通用（两个 App 的控制接口是同一套）。只要 Python 3.8 以上和系统里的 curl。

先设环境变量；或者在旁边建一个 clash_probe.env，一行写一个，例如 API=http://127.0.0.1:9090（值不要写进报告、截图）：
  API    控制接口的地址，例如 http://127.0.0.1:9090
  KEY    接口的密钥；没设密钥就不用写
  PROXY  App 给别的程序用的代理地址，例如 http://127.0.0.1:7890

  python3 clash_probe.py nodes [名字]      每个真节点测一次能不能连，按地区数一数；机场自己的配置也能用，拿来对照
  python3 clash_probe.py look 文件 [名字]    组数、空组、混进直连的组、选项和顺序，和我们的文件（配置、覆写、扩展脚本）对；每个地区组有没有别的地区的节点；Stash 还看内存
  python3 clash_probe.py ready            简易版：还停在“无可用节点”的地区，点上第一个真节点
  python3 clash_probe.py regions          Claude 的每个选项各打开一次 claude.ai，看出口在哪个国家
  python3 clash_probe.py regions 国外默认   七个地区组各打开一次 cloudflare 的网页（不碰 Claude），看出口在哪个国家
  python3 clash_probe.py dead 台湾         把这个地区点的节点换成连不上的占位，看多久换走、换到哪，再换回来
  python3 clash_probe.py paypal           家宽版：把 PayPal 用的节点换成连不上的占位，看 6 分钟：应该一直打不开、不换到别的节点；再换回来
  python3 clash_probe.py homes 新加坡 台湾  （用简易版）这几个地区的每个家宽节点各打开一次 claude.ai
  python3 clash_probe.py copies [名字]     在 to-phone/ 里写两份测试用的配置：none.yaml 一个节点都没有；maindead.yaml 主机场的节点只抄了名字、全都连不上
  python3 clash_probe.py watch 120        120 秒里出现过的连接：网址、规则、一路经过的组和节点（很短的连接可能漏掉）
  python3 clash_probe.py log 120 claude   只有 FlClash：120 秒里每个新连接：哪个程序、去哪里、规则、组和节点，一条不漏；后面写了词就只留带这个词的
  python3 clash_probe.py apps 程序1 程序2  只有电脑版 FlClash：两个程序各打开五个网址（靠虚拟网卡接管），看各走哪个组
  python3 clash_probe.py pages            只有电脑：不经过代理端口，像普通程序那样打开网页（后面可以写网址），看出口在哪个国家、打不打得开
  python3 clash_probe.py gap 600          只有电脑：同样的走法，600 秒里每秒打开一次 cloudflare 的网页（不碰 Claude），出口一变就记一行
  python3 clash_probe.py ask 223.5.5.5     只有电脑：直接向这几个 DNS 服务器问 Claude 的网址，看拿到的是假地址、空的，还是真地址
  python3 clash_probe.py dns claude       只有 Stash：查过的网址里带 claude 的，交给了哪个 DNS
  python3 clash_probe.py rules 配置文件    只有 Stash：不真的连接，逐条问命中哪条规则

“名字”是给备用机场填的那个后缀（不带“·”），只有两个机场同时开时才写：两个机场的节点会分开数。
regions、dead、paypal、homes 做完会把选择恢复原样，按 Ctrl-C 中断也会。
输出里没有密钥、节点地址、出口 IP；节点的名字会出现。"""
import json
import os
import re
import shutil
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BESIDE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "clash_probe.env")
SET = {}
if os.path.exists(BESIDE):
    with open(BESIDE, encoding="utf-8-sig") as f_env:                                    # Windows 的记事本可能在开头加一个看不见的记号
        SET = {k.strip(): v.strip() for k, v in (x.split("=", 1) for x in f_env if "=" in x)}
API, KEY, PROXY = ((os.environ.get(k) or SET.get(k, "")).strip().rstrip("/") for k in ("API", "KEY", "PROXY"))
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 接口在本机或局域网，不经过代理
WANT = {"新加坡": "SG", "台湾": "TW", "日本": "JP", "美国": "US", "韩国": "KR"}
SEVEN = "香港|台湾|日本|新加坡|韩国|美国|其他地区"
OWN = re.compile(rf"({SEVEN})(?:家宽)?(?:·[^·]*(?:手动|档))?")                # 地区组的名字：台湾、台湾·手动、台湾家宽、台湾·普通档……
HOLDER = "·无可用节点"
BUILTIN = ("DIRECT", "REJECT", "REJECT-DROP", "COMPATIBLE", "PASS")
NOT_NODES = {"direct", "reject", "rejectdrop", "compatible", "pass", "passrule", "dns"}     # /proxies 里不是节点的类型
DELAY = "http://www.gstatic.com/generate_204"
KNOWN_DNS = {"223.5.5.5", "119.29.29.29", "1.12.12.12", "1.1.1.1", "8.8.8.8", "2606:4700:4700::1111"}
CLAUDE = "https://claude.ai/cdn-cgi/trace"
FOREIGN = "https://www.cloudflare.com/cdn-cgi/trace"                       # 规则里没单独写，走“国外默认”
FIVE = ((CLAUDE, "Claude 的网址"), (FOREIGN, "规则里没单独写的国外网址"), ("https://github.com", "写给别的组的网址"),
        ("https://www.baidu.com", "国内网址"), ("https://1.1.1.1/cdn-cgi/trace", "直接写 IP 的"))
SRC = r"(?:(?:\[[0-9a-fA-F:.%]+\]|[\d.]+):\d+(?:\((?P<app>.*)\))?|\w+)"                 # 从哪里来（程序名）；内核自己发的只写内核的名字
GO = re.compile(r"\[(?:TCP|UDP)\] " + SRC + r" --> (?P<to>\S+) (?:match (?P<rule>.+) |doesn't match any rule )?using (?P<path>.+)")
CLAUDE_AT = re.compile(r"/\.local/share/claude/versions/|/Claude\.app/|\\WindowsApps\\Claude_", re.I)                      # 规则里按安装位置认的
FAIL = re.compile(r"\[(?:TCP|UDP)\] dial (?P<path>.+?)(?: \(match (?P<rule>.+?)\))? " + SRC + r" --> (?P<to>\S+) error")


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


def plain(url, wait=15):
    """不经过代理端口：电脑上的普通程序就是这样连的，靠虚拟网卡接管。只留国家代码。"""
    p = subprocess.run([shutil.which("curl") or "curl", "-sg", "-m", str(wait), "--noproxy", "*", "-w", "\nhttp=%{http_code}", url],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    loc, code = (re.search(x, p.stdout, re.M) for x in (rb"^loc=(\w+)", rb"^http=(\d+)\s*\Z"))
    return "loc=" + loc.group(1).decode() if loc else "打不开" if not code or code.group(1) == b"000" else "打开了（" + code.group(1).decode() + "）"


def taken_over():
    """FlClash 接管了没有：系统查网址，得到的应该是它给的假地址。拿 cloudflare 的网址问，不碰 Claude。"""
    try:
        return any(x[4][0].startswith(("198.18.", "198.19.")) for x in socket.getaddrinfo("www.cloudflare.com", 443, socket.AF_INET, socket.SOCK_STREAM))
    except OSError:
        return False


NOT_YET = "FlClash 现在没有接管这台电脑（系统查到的不是它给的假地址）。先看它启动没有、虚拟网卡开了没有"


def pages(*urls):
    for url in urls or (CLAUDE, "https://chatgpt.com/cdn-cgi/trace", FOREIGN, "https://www.baidu.com"):
        if re.search(r"claude|anthropic", url) and not taken_over():
            print(f"没有打开 | {url} | {NOT_YET}；这时候打开就是直连 Claude", flush=True)
            continue
        print(f"{plain(url)} | {url}", flush=True)


def gap(seconds="600"):
    last, total, end = None, {}, time.time() + float(seconds)
    while time.time() < end:
        t = time.time()
        now = plain(FOREIGN, 2)
        if now != last:
            print(time.strftime("%H:%M:%S", time.localtime(t)), now, flush=True)
            last = now
        time.sleep(max(0, 1 - (time.time() - t)))
        total[now] = total.get(now, 0) + min(5, time.time() - t)                          # 电脑睡着的那一段不算进去
    print("加起来：", "；".join(f"{k} {v:.0f} 秒" for k, v in total.items()))


def script(text):
    """FlClash 的扩展脚本：组和规则写在 DATA 里（JSON，夹着整行的 // 注释）。成员写成 {…} 的，是脚本从机场的节点里挑。"""
    body = text[text.index("const DATA = ") + 13:text.index("\n};\n") + 2]
    data = json.loads("\n".join(x for x in body.split("\n") if not x.strip().startswith("//")))
    out = {g["name"]: {"proxies": [x for x in g["proxies"] if isinstance(x, str)]} for g in data["groups"]}
    for g in data["groups"]:
        if len(out[g["name"]]["proxies"]) != len(g["proxies"]):
            out[g["name"]].update({"filter": "脚本里挑的", "empty-fallback": "REJECT"})
    return out, data["rules"]


def config(path):
    """我们自己生成的配置文件，写法固定，按行读就行。返回 ({组名: {键: 值}}, [规则])。"""
    out, rules, part, cur = {}, [], "", None
    with open(path, encoding="utf-8") as f:
        if path.endswith(".js"):
            return script(f.read())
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


def whose(name, word):
    return "备用机场" if word and name.endswith("·" + word) else "主机场"


def nodes(word=""):
    """第一次没通的再测一次。订阅引进来的节点（备用机场）走另一个地址；也不能一个一个测的（回答 404），就整批测。"""
    memory()
    table = {k: v for k, v in call("/proxies")["proxies"].items() if v.get("all") is None}
    todo = [k for k, v in table.items() if str(v.get("type")).lower() not in NOT_NODES and HOLDER not in k]
    subs = {k: v for k, v in ((call("/providers/proxies") or {}).get("providers") or {}).items()
            if v.get("vehicleType") != "Compatible" and k not in ("default", *groups())}               # 只要订阅引进来的
    where = {x["name"]: f"/providers/proxies/{q(k)}/{q(x['name'])}/healthcheck" for k, v in subs.items() for x in v.get("proxies") or []
             if x.get("all") is None and HOLDER not in x["name"] and str(x.get("type")).lower() not in NOT_NODES and x["name"] not in table}
    todo += sorted(where)

    def one(name):
        for _ in range(2):
            try:
                if (call(f"{where.get(name) or f'/proxies/{q(name)}/delay'}?timeout=8000&url={q(DELAY)}", timeout=15) or {}).get("delay"):
                    return True
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
            except OSError:
                pass
        return False
    with ThreadPoolExecutor(4) as pool:                                                  # 手机上内存小，一次只测 4 个
        good = dict(zip(todo, pool.map(one, todo)))
    if None in good.values():
        for k in subs:
            print(f"（{k} 的节点只能整批测，等一下）", flush=True)
            try:
                call(f"/providers/proxies/{q(k)}/healthcheck", timeout=300)
            except OSError:
                pass
        time.sleep(3)
        for v in (call("/providers/proxies") or {}).get("providers", {}).values():
            for x in v.get("proxies") or []:
                if x["name"] in good and good[x["name"]] is None:
                    good[x["name"]] = bool((x.get("history") or [{}])[-1].get("delay"))
    for who in ("主机场", "备用机场") if word else ("主机场",):
        mine = [x for x in good if whose(x, word) == who]
        print(f"{who if word else '全部'}：连得上 {sum(bool(good[x]) for x in mine)} / {len(mine)}")
        for r in SEVEN.split("|")[:6] + ["别的"]:
            of = [x for x in mine if (r in x if r != "别的" else not any(k in x for k in SEVEN.split("|")[:6]))]
            if of:
                print(f"  {r} {sum(bool(good[x]) for x in of)}/{len(of)}", *(["连不上的：" + "、".join(x for x in of if not good[x])] if not all(good[x] for x in of) else []))


def copies(word=""):
    g = groups()
    names = [x for x in g["国外默认"]["all"] if x not in g and HOLDER not in x and whose(x, word) == "主机场"]
    dead = "".join(f"  - {{name: {json.dumps(x, ensure_ascii=False)}, type: http, server: 127.0.0.1, port: 1}}\n" for x in names)
    os.makedirs("to-phone", exist_ok=True)
    for name, what, part in (("none.yaml", "一个节点都没有", "proxies: []\n"),
                             ("maindead.yaml", "主机场的节点只抄了名字，地址都是本机的 1 号端口，全都连不上", "proxies:\n" + dead)):
        with open(os.path.join("to-phone", name), "w", encoding="utf-8") as f:
            f.write(f"# 测试用：{what}\nmode: rule\n{part}rules:\n  - MATCH,DIRECT\n")
    print(f"写好了：to-phone/none.yaml；to-phone/maindead.yaml（{len(names)} 个连不上的节点，只有名字）")


def first_real(g, name):
    real = [x for x in g[name]["all"] if HOLDER not in x]
    return real[0] if real else None


def one_region(g, bad):
    """每个地区组（台湾、台湾·手动、台湾家宽……）只该有自己地区的节点，“国外默认”该有全部节点。地区按节点名字认。"""
    where = {}
    for name, v in g.items():
        m = OWN.fullmatch(name)
        for x in v["all"] if m else ():
            if x in g:
                if not x.startswith(m.group(1)):
                    bad.append(f"{name} 里有别的地区的组：{x}")
            elif HOLDER in x:
                if not x.startswith(m.group(1)):
                    bad.append(f"{name} 里有别的地区的占位：{x}")
            elif x.upper() not in BUILTIN:
                where.setdefault(x, set()).add(m.group(1))
    odd = [f"{x}（在{'、'.join(sorted(r))}）" for x, r in where.items() if len(r) > 1 or any(k in x and k not in r for k in SEVEN.split("|")[:6])]
    every = [x for x in g["国外默认"]["all"] if x not in g]
    print(f"国外默认：{len(g['国外默认']['all']) - len(every)} 个地区组，后面 {len(every)} 个节点；七个地区里的节点加起来 {len(where)} 个（没有重复算）")
    if odd:
        print("名字和所在的地区对不上、或者同时在两个地区的（名字里写了两个地区的才正常）：", "、".join(odd))
    lost, more = set(where) - set(every), {x for x in every if HOLDER in x or x.upper() in BUILTIN or x not in where}
    if lost or more:
        bad.append(f"“国外默认”和七个地区的节点对不上：少了 {len(lost)} 个 {sorted(lost)[:3]}，多了 {len(more)} 个 {sorted(more)[:3]}")


def memory():
    try:
        print("内存：已用", mask(json.dumps(call("/diagnosis/usedMemory"), ensure_ascii=False)),
              "| 还能用", mask(json.dumps(call("/diagnosis/availableMemory"), ensure_ascii=False)))
    except urllib.error.HTTPError:
        pass


def look(path, word=""):
    want, _ = config(path)
    g, bad, note, none = groups(), [], [], []
    ver, conf = (x if isinstance(x, dict) else {"version": x} for x in (call("/version"), call("/configs")))
    print("版本", ver.get("version"), "| 模式", conf.get("mode"), "| 组数", len(g), "| 配置文件里", len(want))
    memory()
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
        extra = [x for x in have if x.upper() in BUILTIN and x not in own]
        if have == ["REJECT"] and w.get("empty-fallback") == "REJECT":
            none.append(name)
        elif extra:
            bad.append(f"{name} 里多出了 {'、'.join(extra)}（一共 {len(have)} 个成员）")
        if not nodes and have != own:
            bad.append(f"{name} 的选项和配置文件不一样：{have}")
        region = re.match(r"香港|台湾|日本|新加坡|韩国|美国|其他地区", name.replace("PayPal·", ""))
        holder = region.group() + HOLDER if region else ""
        if nodes and holder and (w.get("include-all") or holder in own) and holder not in have:
            bad.append(f"{name} 里没有占位（{len(have)} 个成员）")
        if nodes and holder and (name.endswith("手动") or "香港·手动" not in want):
            real = [whose(x, word) for x in have if HOLDER not in x and x.upper() not in BUILTIN]
            both = f"（主机场 {real.count('主机场')}，备用机场 {real.count('备用机场')}）" if word else ""
            note.append(f"  {name}：真节点 {len(real)} 个{both}；第一个成员 {have[0] if have else '无'}；现在选中 {g[name].get('now')}")
            if real != sorted(real):
                bad.append(f"{name} 里备用机场的节点排到了主机场的前面")
            if len(set(have)) != len(have):
                bad.append(f"{name} 里有重复的名字")
    print("Claude 的选项：", "、".join(g["Claude"]["all"]), "| 现在：", chain("Claude", g))
    print("每个地区：", *note, sep="\n")
    one_region(g, bad)
    if word and not any(whose(x, word) == "备用机场" for x in g["国外默认"]["all"]):
        bad.append(f"一个名字带“·{word}”的节点都没有：备用机场没有进来，或者名字没有改成")
    if none:
        print("一个节点都没有、只剩“拒绝”的组（打不开，不会直连）：", "、".join(none))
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


def regions(group="Claude"):
    claude = group == "Claude"
    with Restore(group):
        g = groups()
        for o in g[group]["all"] if claude else [x for x in g[group]["all"] if re.fullmatch(SEVEN, x)]:
            pick(group, o)
            loc, sec = trace(CLAUDE if claude else FOREIGN)
            good = loc in WANT.values() and o.startswith(next(r for r in WANT if WANT[r] == loc)) or (loc, o) == ("HK", "香港")
            print(f"{'通过' if good else '看一眼' if o == '其他地区' else '注意'} | {o} | loc={loc} | {sec} 秒 | {chain(o, groups())}")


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


def paypal(wait="380"):
    """只开首页，不登录。380 秒：我们每 300 秒测一轮节点，要等过一轮才知道换不换。"""
    g = groups()
    manual, holder = g["PayPal"]["all"][0], "美国" + HOLDER
    if g["PayPal"]["all"] != ["美国家宽·手动"] or holder not in g[manual]["all"]:
        sys.exit(f"这一项只给家宽版用：PayPal 里应该只有“美国家宽·手动”，那个组里要有“{holder}”")

    def visit():
        p = subprocess.run([shutil.which("curl") or "curl", "-s", "-m", "15", "--noproxy", "", "-x", PROXY, "-o", os.devnull, "-w", "%{http_code}", "https://www.paypal.com"],
                           stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        return "打不开" if p.stdout in (b"", b"000") else "打开了"
    with Restore(manual):
        real = g[manual]["now"] if HOLDER not in str(g[manual]["now"]) else first_real(g, manual)
        pick(manual, real)
        before = visit()
        print(f"先正常打开一次：{before}（{real}）", flush=True)
        if before != "打开了":
            sys.exit("这个节点本来就打不开 PayPal，测了也说明不了什么。先在“美国家宽·手动”里点一个连得上的，再来一次")
        pick(manual, holder)
        start, seen = time.time(), []
        while time.time() - start < float(wait):
            now = (visit(), chain("PayPal", groups()))
            if now not in seen:
                print(f"  换成占位以后 {int(time.time() - start):>3} 秒 | {now[0]} | {now[1]}", flush=True)
                seen.append(now)
            time.sleep(15)
        pick(manual, real)
        after = visit()
        print(f"换回来：{after}（{real}）")
        print("注意：换成占位以后不该打得开，也不该换到别的节点" if seen != [("打不开", f"PayPal → {manual} → {holder}")] else
              "通过：一直打不开，没有换到别的节点；换回来就好了" if after == "打开了" else "注意：换回来还是打不开，过一分钟自己再打开一次")


def homes(*regs):
    g = groups()
    for r in regs or WANT:
        manual, option = (r + "家宽·手动", r + "家宽") if r + "家宽·手动" in g else (r, r)
        with Restore("Claude", manual):
            pick("Claude", option)
            for n in [x for x in g[manual]["all"] if re.search("家宽|家寬|住宅", x) and HOLDER not in x]:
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
            key = (path[0] if path else "?", m.get("host") or m.get("destinationIP") or "?", str(m.get("destinationPort", "")), m.get("network", ""),
                   f"{c.get('rule', '')} {c.get('rulePayload', '')}".strip() + (f"（程序 {m['process']}）" if m.get("process") else ""), " → ".join(path))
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


def claude_app(name):
    return re.match(r"claude|com\.anthropic\.claude", name, re.I) is not None


class Log:
    """后台一直收内核的连接日志。rows 里每个新连接一行：(程序, 去哪里, 规则, 组[节点])。出错的原因里会有节点地址，不留。"""

    def __enter__(self):
        self.rows = []
        threading.Thread(target=self.read, daemon=True).start()
        time.sleep(1.5)
        return self

    def __exit__(self, *_):
        pass

    def read(self):
        req = urllib.request.Request(API + "/logs?level=info")
        if KEY:
            req.add_header("Authorization", "Bearer " + KEY)
        try:
            for raw in OPENER.open(req, timeout=None):                       # 有第一条日志时，内核才开始回答
                text = json.loads(raw).get("payload", "") if raw.strip() else ""
                m, failed = GO.search(text), None
                if not m:
                    m = failed = FAIL.search(text)
                if m:
                    app = re.sub(r"(?:, )?uid=\d+$", "", m.group("app") or "")
                    self.rows.append((app or "没写程序", mask(m.group("to")), m.group("rule") or "", m.group("path") + ("（没连上）" if failed else "")))
        except (OSError, ValueError) as e:
            print(f"日志断了：{type(e).__name__}", file=sys.stderr)


def odd(app, to, rule, path):
    """不该出现的走法，在行尾标出来。去局域网的、被拒绝的不算。"""
    if path.startswith("Claude"):
        return "  ← Claude 组不该到这里" if re.search("DIRECT|直连|香港", path) else ""
    if path.startswith("REJECT") or (path == "DIRECT" and re.match(r"IPCIDR|GeoIP\(private|GeoSite\(private|DomainSuffix\((lan|local|home)", rule, re.I)):
        return ""
    return "  ← 该走 Claude 组" if claude_app(app) or re.search(r"claude|anthropic", to) else ""


def log(seconds="60", word=""):
    with Log() as got:
        print(f"开始看 {seconds} 秒……", flush=True)
        time.sleep(float(seconds))
    count = {}
    for r in list(got.rows):
        if re.search(word, " ".join(r), re.I):
            count[r] = count.get(r, 0) + 1
    print("程序 | 去哪里 | 规则 | 组[节点] | 几条")
    for r in sorted(count):
        print(f"{' | '.join(r)} | {count[r]}{odd(*r)}")
    print(f"一共 {len(got.rows)} 条，列出来的 {sum(count.values())} 条")


def apps(*programs):
    """程序要能像 curl 那样用，最后一个参数是网址。"""
    if not taken_over():
        sys.exit(NOT_YET + "。什么都没做，免得直连 Claude")
    env = {k: v for k, v in os.environ.items() if not k.lower().endswith("_proxy")}
    with Log() as got:
        for p in programs:
            name = os.path.basename(p)
            claude = claude_app(name) or CLAUDE_AT.search(os.path.abspath(p))
            for url, what in FIVE:
                start = len(got.rows)
                try:
                    subprocess.run([p, "-s", "-m", "15", "-o", os.devnull, url], env=env, timeout=25, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                except subprocess.TimeoutExpired:
                    pass
                except OSError as e:
                    sys.exit(f"{name} 跑不起来：{type(e).__name__}")
                time.sleep(1)
                mine = [r for r in got.rows[start:] if r[0].lower() == name.lower()]
                good = mine and all(r[3].startswith("Claude") for r in mine) if claude or url == CLAUDE \
                    else mine and not any(r[3].startswith("Claude") for r in mine)
                print(f"{'通过' if good else '注意'} | {name}{'' if claude_app(name) or not claude else '（按安装位置认）'} | {what} {url.split('/')[2]} | "
                      + ("；".join(sorted({f'{r[2] or "没有规则"} → {r[3]}' for r in mine})) or "日志里没有这个程序的连接"), flush=True)


def ask(*servers):
    def one(server, name, kind, tcp):
        q = struct.pack(">6H", 0x2B2B, 0x0100, 1, 0, 0, 0) + b"".join(bytes([len(x)]) + x.encode() for x in name.split(".")) + struct.pack(">BHH", 0, kind, 1)
        try:
            with socket.socket(socket.AF_INET6 if ":" in server else socket.AF_INET, socket.SOCK_STREAM if tcp else socket.SOCK_DGRAM) as s:
                s.settimeout(4)
                s.connect((server, 53))
                s.sendall((struct.pack(">H", len(q)) if tcp else b"") + q)
                f = s.makefile("rb") if tcp else None
                raw = f.read(int.from_bytes(f.read(2), "big")) if tcp else s.recv(4096)
        except socket.timeout:
            return "没有回答"
        except OSError as e:
            return f"被拒绝（{type(e).__name__}）"
        if len(raw) < 12:
            return "连上了就被关掉，没有回答"
        count, at, found = struct.unpack(">H", raw[6:8])[0], len(q), []
        for _ in range(count):
            while raw[at] and raw[at] < 0xC0:
                at += raw[at] + 1
            at += 2 if raw[at] >= 0xC0 else 1
            t, _, _, size = struct.unpack(">HHIH", raw[at:at + 10])
            data, at = raw[at + 10:at + 10 + size], at + 10 + size
            found.append(mask(socket.inet_ntoa(data)) if t == 1 else "真地址（IPv6）" if t == 28 else f"类型 {t} 的内容")
        return "、".join(dict.fromkeys(found)) or f"空的（代码 {raw[3] & 15}）"
    if not taken_over():
        sys.exit(NOT_YET + "。什么都没问，免得把 Claude 的网址交给国内 DNS")
    for name in ("claude.ai", "api.anthropic.com"):
        try:
            got = {mask(x[4][0]) for x in socket.getaddrinfo(name, 443, proto=socket.IPPROTO_TCP)}
        except OSError as e:
            got = {type(e).__name__}
        print(f"{'注意' if any('真地址' in x for x in got) else '通过'} | 程序平常的查法 | {name} | {'、'.join(sorted(got))}")
        for i, s in enumerate(servers or ("223.5.5.5", "119.29.29.29", "1.1.1.1"), 1):
            for tcp in (False, True):
                got = {k: one(s, name, n, tcp) for k, n in (("A", 1), ("AAAA", 28), ("HTTPS", 65))}
                print(f"{'注意' if re.search('真地址|类型 65', str(got)) else '通过'} | 直接问 {s if s in KNOWN_DNS else f'你给的第 {i} 台'} {'TCP' if tcp else 'UDP'} | {name} | "
                      + "；".join(f"{k}：{v}" for k, v in got.items()), flush=True)


def mask(text):
    def one(m):
        ip = m.group()
        return ip if ip in KNOWN_DNS else "假地址" if ip.startswith("198.18.") or ip.startswith("198.19.") else "真地址"
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", one, text)
    return re.sub(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F:]*", lambda m: m.group() if m.group() in KNOWN_DNS else "真地址（IPv6）", text)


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
    for f in (sys.stdout, sys.stderr):
        f.reconfigure(encoding="utf-8", errors="replace")               # Windows 上默认的编码写不出有些字
    cmds = {f.__name__: f for f in (nodes, look, ready, regions, dead, paypal, homes, copies, watch, log, apps, pages, gap, ask, dns, rules)}
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    if sys.argv[1] not in ("ask", "pages", "gap") and not API or (sys.argv[1] in ("regions", "dead", "paypal", "homes") and not PROXY):
        sys.exit("先设好 API（和 PROXY），说明见：python3 clash_probe.py")
    try:
        cmds[sys.argv[1]](*sys.argv[2:])
    except TypeError as e:
        if "positional argument" not in str(e):
            raise
        sys.exit(f"{sys.argv[1]} 后面要写的东西不对，用法见：python3 clash_probe.py")
    except FileNotFoundError as e:
        sys.exit(f"找不到文件：{e.filename}")
    except urllib.error.HTTPError as e:
        sys.exit(f"接口回答 {e.code}：{'密钥不对' if e.code == 401 else '没开外部控制，或者没有这个功能'}（{e.url.split('?')[0].replace(API, '')}）")
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"连不上接口：{type(e).__name__}。检查地址、是不是同一个 Wi-Fi、App 有没有在运行")
