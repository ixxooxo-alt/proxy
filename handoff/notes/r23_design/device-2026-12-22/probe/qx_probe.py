#!/usr/bin/env python3
"""真机测试用的小工具，Quantumult X（圈叉）用。只要 Python 3.8 以上。手机和电脑连同一个 Wi-Fi，不要用公共 Wi-Fi。

它靠手机上的一个转接脚本（同一个目录里的 qx_bridge.js）干活。先在电脑上运行 serve：它给公开的配置各做一份测试用的，手机从电脑
下载。测试用的那份改了四处：引用转接脚本；订阅换成两行（主机场、备用机场，都等使用者自己填）；加上给备用机场的节点名加后缀的
解析器；写了 --dns 的，把机场给节点用的 DNS 抄进 [dns]。装好、连上以后设环境变量 PHONE（手机的地址，serve 会显示），再用别的命令。
“名字”是备用机场那条订阅的标签（节点名后面“·”后的那个），两个机场同时开时才写。

  python3 qx_probe.py serve [--dns 机场的Clash配置]… 配置文件…
                                           做测试用的配置，给手机下载；一直开着，按 Ctrl-C 停。只收没填订阅的公开配置
  python3 qx_probe.py nodes [名字]          每个节点测一次，数连得上几个（不通的再测一次）
  python3 qx_probe.py look 配置文件 [名字]    组数、空的组、占位在不在、排第几、混进直连的组；每个组挑的节点和电脑上算的对不对；
                                           每个地区组有没有别的地区的节点；两个机场各有几个、谁排在前面
  python3 qx_probe.py noleak               一个节点都没有的时候：Claude、OpenAI、国外默认和七个地区各打开一次测试网页，都应该打不开
  python3 qx_probe.py ready                还停在“无可用节点”的手选组，点上第一个测得通的真节点
  python3 qx_probe.py regions              Claude 的五个选项各切一次，看出口在哪个国家
  python3 qx_probe.py regions 国外默认       七个地区各切一次（不碰 Claude 的网页），看出口在哪个国家
  python3 qx_probe.py rule                 不指定组，按分流规则打开三个网页
  python3 qx_probe.py dead 台湾             把这个地区点的节点换成占位，看多久换走、换到哪，换回真节点以后多久回来
  python3 qx_probe.py homes 台湾 日本        这几个地区的每个家宽节点各打开一次测试网页（不改选择）
  python3 qx_probe.py now Claude 台湾家宽    这几个组现在停在哪里（组 → … → 节点）
  python3 qx_probe.py flush                清掉圈叉的 DNS 缓存
  python3 qx_probe.py raw state             原样看接口回了什么（state、groups、mode；只显示前 3000 个字）

regions、dead 做完会把选择恢复原样，按 Ctrl-C 中断也会。每次都先打开 cloudflare 的测试网页，出口不是国内才打开 claude.ai 的。
输出里没有订阅、节点地址、IP；节点的名字会出现。维护方只在电脑上用仿的接口试过，没有在真的圈叉上试过。"""
import http.server
import json
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.request

PHONE = os.environ.get("PHONE", "").strip().rstrip("/")
PARSER = "https://raw.githubusercontent.com/ixxooxo-alt/proxy/ce1500eaf868b1fd86658f8f53655d3c342251db/dist/backup/backup-parser.js"
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 手机在局域网，不经过代理
WANT = {"新加坡": "SG", "台湾": "TW", "日本": "JP", "美国": "US", "韩国": "KR", "香港": "HK"}
HOLDER = "·无可用节点"
SEVEN = "香港|台湾|日本|新加坡|韩国|美国|其他地区"
OWN = re.compile(rf"({SEVEN})(?:家宽)?(?:·[^·]*(?:手动|档))?")                # 地区组的名字：台湾、台湾·手动、台湾家宽、台湾·普通档……
CF, CLAUDE, GPT = "www.cloudflare.com", "claude.ai", "chatgpt.com"
HOME_WORDS = re.compile("家宽|家寬|住宅|residential|home", re.I)
PORT = 8000


def do(cmd, args=None, timeout=45):
    path = "/t/" + cmd + ("" if args is None else "/" + json.dumps(args, ensure_ascii=False).encode("utf-8").hex())
    try:
        with OPENER.open(PHONE + path, timeout=timeout) as r:
            got = json.loads(r.read().decode("utf-8"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        sys.exit(f"手机没有正常回答（{type(e).__name__}）。看这几样：圈叉连着吗；“风车 → 工具&分析 → HTTP Backend”的开关开了吗、"
                 "监听地址是不是 0.0.0.0、列表里有没有“真机测试”；PHONE 对不对。\n"
                 "再在手机的浏览器打开 http://127.0.0.1:9999/t/mode：手机上能开、电脑上不能，是监听地址或者 Wi-Fi 的问题。")
    if cmd == "trace":
        return got
    if "error" in got:
        sys.exit(f"{cmd} 出错：{got['error']}")
    return got.get("ret")


def state():
    return do("state")


def members():
    """{组名: [成员，按 App 里的先后]}。candidates 这个名字是照网上在用的脚本写的，官方没写返回的格式。"""
    got = do("groups")
    if not isinstance(got, dict) or not all(isinstance(v, dict) and "candidates" in v for v in got.values()):
        sys.exit("读到的策略组不是预想的格式，先看原样：python3 qx_probe.py raw groups")
    return {k: list(v["candidates"]) for k, v in got.items()}


def chain(name, st=None):
    return " → ".join((st or state()).get(name) or [name, "？"])


def pick(name, member):
    do("set", {name: member})


def visit(policy, host):
    return do("trace", dict({"host": host}, **({"policy": policy} if policy else {})))


def say(r):
    if r.get("loc"):
        return f"loc={r['loc']}（{r['ms'] / 1000:.1f} 秒）" + ("  ←直连了！" if r["loc"] == "CN" else "")
    return f"打不开（{r.get('error') or '状态码 ' + str(r.get('status'))}，{r.get('ms', 0) / 1000:.1f} 秒）"


def conf(path):
    """配置里的 [policy]：{组名: (类型, [写明的成员], 筛选或 None)}"""
    out, section = {}, ""
    with open(path, encoding="utf-8") as f:
        for line in map(str.strip, f):
            if line.startswith("["):
                section = line
            elif section == "[policy]" and "=" in line and line[0] not in "#;":
                kind, rest = line.split("=", 1)
                items = [x.strip() for x in rest.split(",")]
                rx = next((x.split("=", 1)[1] for x in items if x.startswith("server-tag-regex=")), None)
                out[items[0]] = (kind.strip(), [x for x in items[1:] if "=" not in x], rx)
    return out


def whose(name, word):
    return "备用机场" if word and name.endswith("·" + word) else "主机场"


def nodes(word=""):
    got = members()
    every = list(dict.fromkeys(n for n in got["国外默认"] if n not in got and not n.endswith(HOLDER)))
    good = set()
    for _ in range(2):
        todo = [n for n in every if n not in good]
        for i in range(0, len(todo), 8):
            good |= {n for n, ms in (do("bench", todo[i:i + 8]) or {}).items() if (ms or [-1])[-1] > 0}
    for who in ("主机场", "备用机场") if word else ("主机场",):
        mine = [n for n in every if whose(n, word) == who]
        print(f"{who if word else '全部'}：连得上 {sum(n in good for n in mine)} / {len(mine)}")
        for r in SEVEN.split("|")[:6]:
            here = [n for n in mine if r in n]
            print(f"  {r} {sum(n in good for n in here)} / {len(here)}")
        print("  连不上的：" + ("、".join([n for n in mine if n not in good][:12]) or "没有"))


def one_region(want, got, real, bad):
    """每个地区组只该有自己地区的组和节点，“国外默认”该有全部节点。地区按节点名字认。"""
    where = {}
    for g in want:
        m = OWN.fullmatch(g)
        for x in got.get(g) or [] if m else ():
            if x in want or x.endswith(HOLDER):
                if not x.startswith(m.group(1)):
                    bad.append(f"{g}：里面有别的地区的 {x}")
            elif x in real:
                where.setdefault(x, set()).add(m.group(1))
    every = {x for x in got.get("国外默认") or [] if x in real}
    print(f"国外默认里 {len([x for x in got.get('国外默认') or [] if x in want])} 个地区组、{len(every)} 个节点；七个地区里的节点加起来 {len(where)} 个（没有重复算）")
    odd = [f"{x}（在{'、'.join(sorted(r))}）" for x, r in where.items() if len(r) > 1 or any(k in x and k not in r for k in SEVEN.split("|")[:6])]
    if odd:
        print("名字和所在的地区对不上、或者同时在两个地区的（名字里写了两个地区的才正常）：" + "、".join(odd))
    if every != set(where):
        bad.append(f"国外默认：和七个地区的节点对不上，差 {sorted(every ^ set(where))[:4]}")


def two_airports(got, word, bad):
    for g in got:
        if not re.fullmatch(rf"({SEVEN})(?:家宽)?·手动|{SEVEN if '香港·手动' not in got else '-'}|国外默认", g):
            continue
        whose_ = [whose(n, word) for n in got[g] if n not in got and not n.endswith(HOLDER)]
        print(f"{g}：主机场 {whose_.count('主机场')} 个，备用机场 {whose_.count('备用机场')} 个")
        if whose_ != sorted(whose_):
            bad.append(f"{g}：备用机场的节点没有都排在主机场的后面")
    if not any(whose(n, word) == "备用机场" for n in got["国外默认"]):
        bad.append(f"一个名字带“·{word}”的节点都没有：备用机场没有进来，或者名字没有改成")


def look(path, word=""):
    want, got, st, bad = conf(path), members(), state(), []
    names = set(want) | {"direct", "reject", "proxy"}
    real = {n for g, (_, _, rx) in want.items() if rx for n in got.get(g, []) if n not in names and not n.endswith(HOLDER)}
    print(f"运行模式：{do('mode')}（应该是 filter，就是按规则分流）")
    print(f"策略组：配置 {len(want)} 个，App 里对得上的 {len(set(want) & set(got))} 个；认出 {len(real)} 个节点")
    first = last = twice = none = 0
    for g, (_, mem, rx) in want.items():
        have = got.get(g)
        if have is None:
            bad.append(f"{g}：App 里没有这个组")
        elif not have:
            bad.append(f"{g}：是空的（圈叉空组怎么办官方没写，早期教程说走直连）")
        elif rx is None:
            if [x.lower() for x in have] != [x.lower() for x in mem]:
                bad.append(f"{g}：成员和配置不一样：{have[:8]}")
        else:
            hold = [x for x in mem if x.endswith(HOLDER)]
            nodes = [n for n in have if n in real]
            lost = [x for x in mem if x not in have]
            if lost:
                bad.append(f"{g}：写明的成员没有进组：{lost}")
            elif hold:
                first += have[0] == hold[0]
                last += have[-1] == hold[0] and len(have) > 1
                twice += have.count(hold[0]) > 1
                none += not nodes
            if "direct" in [x.lower() for x in have]:
                bad.append(f"{g}：混进了直连")
            odd = {n for n in real if re.search(rx, n)} ^ set(nodes)
            if odd:
                bad.append(f"{g}：挑的节点和电脑上算的不一样，差 {len(odd)} 个：{sorted(odd)[:4]}")
    mixed = [g for g, (_, mem, rx) in want.items() if rx and len(mem) > 1]
    for g in mixed:
        have = got.get(g) or []
        at = [have.index(x) for x in want[g][1] if x in have]
        print(f"{g}：{len(have)} 个成员，写明的几个" + ("排在最前面" if at and max(at) < len(at) else "没有排在最前面") + f"，头两个是 {have[:2]}")
    print(f"带占位的组里：占位排第一的 {first} 个，排最后的 {last} 个，出现两次的 {twice} 个；一个真节点都没有的组 {none} 个")
    one_region(want, got, real, bad)
    if word:
        two_airports(got, word, bad)
    print(f"Claude 的选项：{'、'.join(got.get('Claude', []))}")
    for g in ("Claude", "OpenAI", "国外默认"):
        print(f"现在：{chain(g, st)}")
    print("\n".join(["有问题："] + bad) if bad else "没有发现问题")


def noleak():
    got = members()
    bad = 0
    for g in ["Claude"] + got["Claude"] + ["OpenAI", "国外默认"] + [x[: -len(HOLDER)] for x in sorted({n for v in got.values() for n in v if n.endswith(HOLDER)})]:
        r = visit(g, CF)
        bad += bool(r.get("loc"))
        print(f"{g}：{say(r)}", flush=True)
    print(f"漏了 {bad} 个" if bad else "全都打不开，对")


def ready():
    got, st = members(), state()
    for g, now in st.items():
        real = [n for n in got.get(g, []) if not n.endswith(HOLDER)]
        if len(now) < 2 or not now[1].endswith(HOLDER) or not real:
            continue
        for i in range(0, len(real), 8):
            ping = do("bench", real[i:i + 8])
            alive = [n for n in real[i:i + 8] if (ping.get(n) or [-1])[-1] > 0]
            if alive:
                pick(g, alive[0])
                break
        now = state()[g][1]
        print(f"{g}：" + (f"点成了 {now}" if not now.endswith(HOLDER) else "没有点成（测不通，或者这个组不能手选）"), flush=True)


def regions(group="Claude"):
    before = state()[group][1]
    try:
        for name in members()[group] if group == "Claude" else SEVEN.split("|"):
            pick(group, name)
            a = visit(group, CF)
            if group != "Claude":
                want = WANT.get(name)
                print(f"{'看一眼' if not want else '对' if a.get('loc') == want else '不对'}  {chain(group)}：{say(a)}", flush=True)
                continue
            safe = a.get("loc") not in (None, "", "CN", "HK")
            b = visit("Claude", CLAUDE) if safe else {}
            want = next((v for k, v in WANT.items() if name.startswith(k)), "?")
            ok = a.get("loc") == want and b.get("loc") == want
            print(f"{'对' if ok else '不对'}  {chain('Claude')}：cloudflare {say(a)}；claude.ai {say(b) if safe else '没有去试'}", flush=True)
            if a.get("loc") == "CN":
                print("Claude 组直连了：停下来。")
                break
    finally:
        pick(group, before)
        print(f"已恢复：{chain(group)}")


def rule():
    a = visit("", CF)
    print(f"cloudflare（应该走 {chain('国外默认')}）：{say(a)}")
    if a.get("loc") in (None, "", "CN"):
        sys.exit("脚本自己的请求好像不按分流规则走，或者国外默认现在打不开：不再往下试，改用手机的浏览器看。")
    for host, g in ((GPT, "OpenAI"), (CLAUDE, "Claude")):
        print(f"{host}（应该走 {chain(g)}）：{say(visit('', host))}")


def dead(region):
    got, st = members(), state()
    top = region + "家宽" if region + "家宽" in got else region
    home = top != region
    manual, hold = (top + "·手动" if home else region), region + HOLDER
    node = st[manual][1]
    if node == hold:
        node = next((n for n in got[manual] if n != hold), None) or sys.exit(f"{manual} 里没有真节点")
        print(f"（{manual} 现在停在占位，这次用 {node}，做完恢复）")
    before = {"Claude": st["Claude"][1], manual: st[manual][1]}
    start = time.time()

    def step(note):
        r = visit("Claude", CF)
        print(f"{time.time() - start:5.0f} 秒  {note}  {say(r)}  {chain('Claude')}", flush=True)
        return r

    try:
        pick(manual, node)
        pick("Claude", top)
        if not step("开始前").get("loc"):
            print("开始前就打不开：换一个好的节点再来。")
            return
        if manual not in state()["Claude"]:
            print(f"点了 {node}，圈叉却没有用 {manual}：写进报告。在 App 里给“{top}”手动测一次速，看会不会用上，再重跑。")
            return
        pick(manual, hold)
        start = time.time()
        if not home:
            opened = sum(bool(step("换成占位以后").get("loc")) for _ in range(3))
            print("对：三次都打不开" if not opened else "不对：应该打不开")
            return
        good = 0
        while good < 2 and time.time() - start < 300:
            r = step("换成占位以后")
            good = good + 1 if r.get("loc") else 0
            time.sleep(3)
        print("换走了" if good >= 2 else "5 分钟没有换走")
        pick(manual, node)
        start = time.time()
        while time.time() - start < 600:
            step("换回真节点以后")
            if manual in state()["Claude"]:
                print(f"回到 {manual} 了")
                return
            time.sleep(20)
        print("10 分钟没有回来：在 App 里给这个组手动测一次速，再看一眼")
    finally:
        for g, x in before.items():
            pick(g, x)
        print(f"已恢复：{chain('Claude')}")


def homes(regions_):
    got = members()
    for region in regions_:
        group = next((g for g in (region + "家宽·手动", region) if g in got), None)
        for n in [n for n in got.get(group, []) if not n.endswith(HOLDER) and (group != region or HOME_WORDS.search(n))]:
            r = visit(n, CF)
            print(f"{'对' if r.get('loc') == WANT.get(region) else '不对'}  {n}：{say(r)}", flush=True)


def airport_dns(path):
    """机场的 Clash 配置 → 圈叉 [dns] 里要加的几行：机场给节点的域名写了别名、地址、专门的 DNS，就照着写。只报个数，不显示内容。"""
    try:
        import yaml
    except ImportError:
        sys.exit("读机场的 Clash 配置要用 PyYAML，先运行：python3 -m pip install --user pyyaml")
    with open(path, encoding="utf-8-sig") as f:
        conf = yaml.safe_load(f)
    if not isinstance(conf, dict) or not conf.get("proxies"):
        sys.exit(f"{path}：不是 Clash 格式的配置（里面没有 proxies）")
    dns, hosts = (conf.get(k) if isinstance(conf.get(k), dict) else {} for k in ("dns", "hosts"))
    dns = dns if dns.get("enable") else {}

    def many(x):
        return [str(v) for v in x] if isinstance(x, list) else [str(x)] if x else []

    def find(table, name):
        """照内核的先后：写全的 → *.上一级 → +. 和 . 开头的，越长越先"""
        rows = {k.strip().lower(): v for key, v in (table or {}).items() for k in str(key).split(",")}
        parts = name.split(".")
        keys = [name, "*." + ".".join(parts[1:])] + [head + ".".join(parts[i:]) for i in range(len(parts)) for head in ("+.", ".")]
        return next((rows[k] for k in keys if k in rows), None)

    def server(name, node):
        own = many(dns.get("proxy-server-nameserver")) if node else []
        to = many(find(dns.get("proxy-server-nameserver-policy" if own else "nameserver-policy"), name)) or own or many(dns.get("nameserver"))
        for s in (x.split("#")[0] for x in to):
            kind = "doh-server" if s.startswith("https://") else "doq-server" if s.startswith("quic://") else ""
            if kind:
                return f"{kind}=/{name}/{s}"
            if re.fullmatch(r"(udp://)?[\d.]+(:\d+)?", s) and not s.replace("udp://", "").startswith("127."):
                return f"server=/{name}/{s.replace('udp://', '')}"
        return None

    names = sorted({str(p.get("server") or "").lower() for p in conf["proxies"] if re.fullmatch(r"[^:]*[a-z][^:]*", str(p.get("server") or ""), re.I)})
    lines, lost = [], 0
    for name in names:
        at = name
        for _ in range(5):                                  # 别名可以套别名
            to = (many(find(hosts, at)) or [""])[0].lower()
            if not to:
                line = server(at, at == name)
                lost += line is None and bool(dns)
                lines.append(line)
                break
            address = not re.search("[a-z]", to) or ":" in to
            lines.append(f"{'address' if address else 'alias'}=/{at}/{to}")
            if address:
                break
            at = to
    lines = list(dict.fromkeys(x for x in lines if x))
    count = {k: sum(x.startswith(k) for x in lines) for k in ("alias", "address", "server", "doh-server", "doq-server")}
    print(f"{os.path.basename(path)}：{len(conf['proxies'])} 个节点，{len(names)} 个域名。" + ("抄进 [dns] 的：" + "、".join(
        f"{k} {n} 行" for k, n in count.items() if n) if lines else "机场没有给节点写专门的 DNS，不用抄") + (
        f"。有 {lost} 个域名的 DNS 圈叉写不了，写进报告" if lost else ""))
    return lines


def serve(args):
    paths, dns = [], []
    while args:
        x = args.pop(0)
        if x == "--dns":
            dns += airport_dns(args.pop(0) if args else sys.exit("--dns 后面要写机场的 Clash 配置文件"))
        else:
            paths.append(x)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "qx_bridge.js"), "rb") as f:
        files = {"/qx_bridge.js": f.read()}
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 9))           # 不会真的发东西，只是问系统这台电脑在局域网里的地址
        ip = s.getsockname()[0]
    except OSError:
        ip = "<电脑的地址>"
    finally:
        s.close()
    line = f"http://{ip}:{PORT}/qx_bridge.js, tag=真机测试, path=^/t/, enabled=true"
    for p in paths:
        with open(p, encoding="utf-8") as f:
            t = f.read()
        if "https://REPLACE-ME.invalid/" not in t:
            sys.exit(f"{p}：里面的订阅不是占位的，不放到局域网上。请用第 3 节下载的公开配置")
        subs = "\n".join(f"https://REPLACE-ME.invalid/请换成{who}的订阅链接, tag={tag}, update-interval=-1, opt-parser={parse}, enabled=true"
                         for who, tag, parse in (("主机场", "主机场", "false"), ("备用机场", "备用", "true")))
        for old, new in ((r"\[http_backend\]", "[http_backend]\n" + line), (r"\[general\]", "[general]\nresource_parser_url=" + PARSER),
                         (r"\[dns\]", "\n".join(["[dns]"] + dns)), (r"https://REPLACE-ME\.invalid/.*", subs)):
            t, n = re.subn(rf"(?m)^{old}$", lambda _, new=new: new, t)
            if n != 1:
                sys.exit(f"{p}：没有找到 {old} 那一行")
        name = "test-" + os.path.basename(p)
        files["/" + name] = t.encode("utf-8")
        print(f"在圈叉里下载这份配置：http://{ip}:{PORT}/{name}")
    print(f"地址里的 {ip} 应该是这台电脑在 Wi-Fi 里的地址，不对就停下来换掉。电脑的防火墙问要不要允许，选允许。")
    print("导入以后，在“风车 → 工具&分析 → HTTP Backend”里打开开关，监听地址填 0.0.0.0，端口 9999，再把圈叉关掉重开一次。")
    seen = set()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            body = files.get(self.path.split("?")[0])
            self.send_response(200 if body else 404)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body or b"")))
            self.end_headers()
            self.wfile.write(body or b"")
            peer = self.client_address[0]
            print(f"{'给了' if body else '没有'} {self.path}", flush=True)
            if body and peer not in seen:
                seen.add(peer)
                print(f"手机的地址多半是 {peer}：接下来设 PHONE=http://{peer}:9999", flush=True)

        def log_message(self, *a):
            pass

    try:
        http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("停了")


def main(argv):
    if hasattr(sys.stdout, "reconfigure"):
        # Windows 的窗口默认写不了中文；放到后台、输出写进文件时也要一行一行马上写出来
        sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    cmd, rest = (argv[0], argv[1:]) if argv else ("", [])
    maybe = len(rest[:1])                       # 后面写不写一个词都行的
    todo = {"look": (look, 1 + len(rest[1:2])), "nodes": (nodes, maybe), "noleak": (noleak, 0), "ready": (ready, 0), "regions": (regions, maybe),
            "rule": (rule, 0), "dead": (dead, 1)}
    if cmd == "serve" and rest:
        return serve(rest)
    many = ("homes", "now", "raw")
    if (cmd not in todo and cmd not in many + ("flush",)) or (cmd in todo and len(rest) != todo[cmd][1]) or (cmd in many and not rest):
        print(__doc__)
        return 2
    if not PHONE.startswith("http://"):
        print("先设环境变量 PHONE，例如 http://192.168.1.23:9999（serve 会显示手机的地址）")
        return 2
    if cmd == "homes":
        homes(rest)
    elif cmd == "now":
        st = state()
        print("\n".join(chain(x, st) for x in rest))
    elif cmd == "flush":
        do("flush")
        print("清了")
    elif cmd == "raw":
        print(json.dumps(do(rest[0]), ensure_ascii=False)[:3000])
    else:
        todo[cmd][0](*rest)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
