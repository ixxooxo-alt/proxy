#!/usr/bin/env python3
"""真机测试用的小工具：在电脑上连着 iPhone 里的 Loon（3.5.5 起自带 MCP），自己查、自己换节点。只要 Python 3.8 以上。

这三个请使用者在自己的终端里运行（密钥、链接输入的时候不显示，AI 不要看）：
  python3 loon_probe.py setup               填手机上显示的 MCP 地址和密钥，只存在这台电脑上
  python3 loon_probe.py airport 名字 [解析插件]  给手机现在用的配置加一个机场：贴上订阅链接，直接交给手机，不存
  python3 loon_probe.py forget              全部测完以后，删掉存下来的地址和密钥

  python3 loon_probe.py info                现在用哪份配置、什么模式、连上多久、内存、三个权限够不够
  python3 loon_probe.py check 文件…           请手机上的 Loon 自己看一遍配置、插件的写法对不对，不保存
  python3 loon_probe.py look 配置文件 [名字]    组、选项、每个组里的节点和先后，逐个和配置文件对
  python3 loon_probe.py rules 配置文件        不真的连接：配置里写了的网址全问一遍，看走哪个组
  python3 loon_probe.py nodes [名字] [组]     测一次速，数两个机场、每个地区各连得上几个；没写组就用“国外默认”
  python3 loon_probe.py exits [网址…]        照规则打开 claude.ai、chatgpt.com、cloudflare、百度（或者你写的网址），看出口在哪个国家、经过谁
  python3 loon_probe.py regions [组]         Claude 的每个选项各选一次、各打开一次；写“国外默认”就试七个地区（不碰 Claude）。做完恢复
  python3 loon_probe.py dead 新加坡           把这个地区点的节点换成连不上的占位，看 Claude 多久换走、换到哪，再换回来（简易版应该一直打不开）
  python3 loon_probe.py without 订阅…        先关掉写的这几条订阅（Loon 留着节点），看 Claude 会不会漏，再打开；全关掉就是一个节点都没有
  python3 loon_probe.py clash [解析插件]       让手机试着读一份 Clash 格式的订阅（三个编的节点，由这台电脑发），不存进配置
  python3 loon_probe.py pick 组 选项          点选，例如 pick 台湾·手动 "台湾 02"
  python3 loon_probe.py save 文件            把每个组现在选的谁、有哪些节点，记在电脑上
  python3 loon_probe.py diff 文件            和上次记下来的比，哪些变了
  python3 loon_probe.py ask 配置文件链接       在手机上弹一条通知，点它就开始导入；链接后面写“插件”就是装插件
  python3 loon_probe.py steady 30 [节点…]     看断不断：30 分钟里每 10 秒打开一次国外、国内的网页；写了节点的，也直接从它走一次
  python3 loon_probe.py reqs 10 [词]         最近 10 分钟的请求各走了哪个组；写了词，就列出网址里带这个词的
  python3 loon_probe.py log [词或时间] [文件名]  最近三个日志里每种话出现几次；写 14:32 这样的时间，就列出前后两分钟；写了文件名就只看它
  python3 loon_probe.py tools [词]           手机上有哪些 MCP 工具、参数怎么写
  python3 loon_probe.py call 工具 参数=值…      直接用一个工具；参数复杂的，写成一段 JSON

“名字”是给备用机场填的那个后缀（不带“·”）；只有一个机场就不用写，后面还有东西要写的话写 -。
输出里没有密钥、订阅链接、节点地址、出口 IP；节点的名字、访问过的网址会出现。save、diff 用的文件只留在电脑上，不要上传。

照 Loon 官方的脚本文档，和几个公开的 Loon MCP 小程序的写法写的，在电脑上对着假的 MCP 试过，**没有在真的手机上试过**。
哪个命令不好用，先用 tools、call 看手机到底回答了什么，再改这个文件。"""
import datetime
import getpass
import json
import os
import re
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from itertools import groupby

SAVED = os.path.join(os.path.expanduser("~"), ".loon_probe.json")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))      # 手机在局域网里，不经过代理
SEVEN = "香港|台湾|日本|新加坡|韩国|美国|其他地区"
WANT = {"香港": "HK", "台湾": "TW", "日本": "JP", "新加坡": "SG", "韩国": "KR", "美国": "US"}
HOLDER = "·无可用节点"
BUILTIN = ("DIRECT", "REJECT", "PROXY")
CLAUDE, OPENAI = "https://claude.ai/cdn-cgi/trace", "https://chatgpt.com/cdn-cgi/trace"
FOREIGN, HOMELAND = "https://www.cloudflare.com/cdn-cgi/trace", "https://www.baidu.com/robots.txt"       # cloudflare：规则里没单独写，走“国外默认”
KNOWN = {"223.5.5.5", "119.29.29.29", "1.12.12.12", "1.1.1.1", "8.8.8.8", "2606:4700:4700::1111"}
# 会带出订阅链接、节点地址、Cookie，或者要开抓包、MITM 的，一律不用；删订阅也不用
NEVER = re.compile(r"loon_(profile_get|node_(add|subscribe|update|delete|subscription_delete)|request_(get|trace|curl|export)|capture_\w+|mitm_\w+)")
API = KEY = SESSION = ""


class Loon(Exception):
    """手机回答说不行。"""


def load():
    global API, KEY
    old = {}
    if os.path.exists(SAVED):
        with open(SAVED, encoding="utf-8") as f:
            old = json.load(f)
    API, KEY = (os.environ.get(k) or old.get(k, "") for k in ("API", "KEY"))
    if not (API and KEY):
        sys.exit("还没有连上手机。请使用者在自己的终端里运行：python3 loon_probe.py setup")


def setup():
    global API, KEY
    if not sys.stdin.isatty():
        sys.exit("这一步要使用者自己在终端里运行：密钥不能让 AI 看到")
    print("手机上打开 Loon 的 MCP 页面，下面两样都在那里。")
    at = re.search(r"(?:https?://)?[\w.:\-\[\]]+(?:/mcp)?", input("MCP 地址（像 http://192.168.1.23:9270/mcp）：").strip())
    API = at.group() if at else ""
    API = API if API.startswith("http") else "http://" + API
    API = API if API.endswith("/mcp") else API.rstrip("/") + "/mcp"
    if re.search(r"//(127\.|localhost)", API):
        sys.exit("这是手机自己用的地址，电脑连不上。要填局域网的那个，先在同一页打开“允许外部设备访问”")
    KEY = re.sub(r"^.*Bearer\s+", "", getpass.getpass("密钥（贴上去不会显示，贴完按回车）：").strip()).strip("\"' ")
    tool("loon_status")
    with os.fdopen(os.open(SAVED, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        json.dump({"API": API, "KEY": KEY}, f)
    print("连上了，可以交给 AI 了。全部测完运行：python3 loon_probe.py forget")


def airport(name, plugin=""):
    if not sys.stdin.isatty():
        sys.exit("这一步要使用者自己在终端里运行：订阅链接不能让 AI 看到")
    link = getpass.getpass(f"{name}的订阅链接（贴上去不会显示，贴完按回车）：").strip()
    if not re.fullmatch(r"https?://\S+", link):
        sys.exit("这不像一个链接")
    had = set(members("国外默认"))
    tool("loon_node_subscribe", {"url": link, "name": name, **({"parserPlugin": plugin} if plugin else {})}, 120)
    time.sleep(3)
    more = [x for x in members("国外默认") if x not in had]
    print(f"加好了，多了 {len(more)} 个节点" + (f"，例如 {'、'.join(more[:3])}" if more else "。过几秒再看一次节点数；还是没有，就在手机上看这条订阅有没有报错"))


def forget():
    if os.path.exists(SAVED):
        os.remove(SAVED)
    print("删掉了。再请使用者在手机上关掉“允许外部设备访问”，换一个新的密钥")


# ---------------------------------------------------------------- 和手机说话
def post(method, params, wait):
    global SESSION
    head = {"Authorization": "Bearer " + KEY, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if SESSION:
        head["Mcp-Session-Id"] = SESSION
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).encode()
    for left in range(6, -1, -1):
        try:
            with OPENER.open(urllib.request.Request(API, body, head), timeout=wait) as r:
                SESSION = r.headers.get("Mcp-Session-Id") or SESSION
                text = r.read().decode("utf-8", "replace").strip()
            break
        except urllib.error.HTTPError as e:
            raise Loon(f"手机回答 {e.code}：" + {401: "密钥不对", 403: "没有这个权限，在 MCP 页面里打开"}.get(e.code, "看看 MCP 开着没有"))
        except (urllib.error.URLError, OSError) as e:                     # 切换配置时 VPN 会重启，等它几秒
            if not left or not isinstance(getattr(e, "reason", e), ConnectionRefusedError):
                raise
            time.sleep(2)
    for one in [text] if text.startswith("{") else [x[5:].strip() for x in text.splitlines() if x.startswith("data:")]:
        got = json.loads(one) if one.startswith("{") else {}
        if "error" in got:
            raise Loon(nameless(json.dumps(got["error"], ensure_ascii=False)))
        if "result" in got:
            return got["result"]
    raise Loon("手机的回答看不懂：" + nameless(text[:200]))


def tool(name, args=None, wait=30):
    if not SESSION:
        try:
            post("initialize", {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "loon-probe", "version": "1"}}, wait)
        except Loon as e:
            if "密钥" in str(e):
                raise
    got = post("tools/call", {"name": name, "arguments": args or {}}, wait)
    text = next((c.get("text", "") for c in got.get("content") or [] if c.get("type") == "text"), "")
    if got.get("isError"):
        raise Loon(f"{name}：{nameless(text)[:300]}")
    if got.get("structuredContent") is not None:
        return got["structuredContent"]
    try:
        return json.loads(text)
    except ValueError:
        return {"text": text}


def script(code, argument=None, wait=20):
    """在 Loon 里跑一小段脚本（官方“脚本 API”那一页的写法），$done 交回来的东西原样返回。"""
    got = tool("loon_script_run", {"code": code, "argument": json.dumps(argument, ensure_ascii=False), "timeout": wait}, wait + 15)
    got = got.get("result", got) if isinstance(got, dict) else got
    got = got.get("out", got) if isinstance(got, dict) else got
    try:
        return json.loads(got) if isinstance(got, str) else got
    except ValueError:
        raise Loon("脚本的结果看不懂：" + mask(str(got))[:300])


def mask(text):
    def one(m):
        return m.group() if m.group() in KNOWN else "假地址" if re.match(r"198\.1[89]\.", m.group()) else "真地址"
    text = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}\b", one, str(text))
    return re.sub(r"(?<![\w:])(?=[0-9a-fA-F:]*::|(?:[0-9a-fA-F]{1,4}:){3})[0-9a-fA-F:]{2,}", lambda m: m.group() if m.group() in KNOWN else "真地址（IPv6）", text)


def nameless(text):
    """网址、域名也去掉：里面可能有订阅链接、节点的域名。"""
    return re.sub(r"\b(?:https?://)?(?:[\w-]+\.)+[a-zA-Z][\w-]+(?::\d+)?(?:/[^\s\"']*)?", "〈网址〉", mask(text))


def groups():
    """[(组名, 现在选的, 种类)]，按手机上的先后。"""
    rows, rev = [], None
    while True:
        page = tool("loon_policy_list", {"limit": 50, "offset": len(rows), **({"revision": rev} if rev else {})})
        items = page.get("items")
        if not isinstance(items, list):
            raise Loon("loon_policy_list 的回答里没有 items，只有：" + "、".join(page))
        rows, rev = rows + [(x.get("name"), x.get("selected"), str(x.get("type") or "")) for x in items], page.get("revision")
        if not page.get("hasMore") or not items:
            return rows


def chosen():
    return {name: now for name, now, _ in groups()}


def members(group):
    """一个组里的全部选项，按手机上的先后。"""
    rows, rev = [], None
    while True:
        page = tool("loon_policy_get", {"group": group, "limit": 50, "offset": len(rows), **({"revision": rev} if rev else {})})
        items = page.get("items", page.get("members"))
        if not isinstance(items, list):
            return script('$config.getSubPolicies(JSON.parse($argument), t => $done({out: t || "[]"}))', group)
        rows, rev = rows + [x if isinstance(x, str) else x.get("name") or x.get("node") for x in items], page.get("revision")
        if not page.get("hasMore") or not items:
            return rows


def pick(group, member):
    ok, now = script("const [g, n] = JSON.parse($argument); const ok = $config.setSelectPolicy(g, n); $done({out: JSON.stringify([ok, $config.getSelectedPolicy(g)])})",
                     [group, member])
    if not ok or now != member:
        raise Loon(f"“{group}”没有换成“{member}”，现在是“{now}”")


def chain(name, now):
    out = [name]
    while now.get(out[-1]) and len(out) < 9:
        out.append(now[out[-1]])
    return " → ".join(out)


# 每次都是新连接；只留国家代码，不留 IP。没写 node 的照规则走
OPEN = """const a = JSON.parse($argument), out = []; let left = a.length;
a.forEach((x, i) => { const t = Date.now(), o = {url: x.url + "?" + t + i, timeout: x.wait * 1000, "auto-redirect": false, headers: {"Cache-Control": "no-cache", "Connection": "close"}};
  if (x.node) o.node = x.node;
  $httpClient.get(o, (e, r, b) => { const m = /^loc=(\\w+)/m.exec(typeof b === "string" ? b : "");
    out[i] = {loc: m ? m[1] : "", status: r ? r.status : 0, ms: Date.now() - t, error: e ? String(e).slice(0, 90) : ""};
    if (!--left) $done({out: JSON.stringify(out)}); }); });"""


def opened(*todo, wait=15):
    return script(OPEN, [{"url": u + "/" * (u.count("/") == 2), "node": n, "wait": wait} for u, n in todo], wait + 5)


def said(x):
    return f"loc={x['loc']}" if x["loc"] else f"打开了（{x['status']}）" if x["status"] else "打不开"


def requests(since, page=50):
    """从 since（秒）到现在的请求记录，新的在前。"""
    rows, args = [], {"limit": page, "since": datetime.datetime.fromtimestamp(since, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z"),
                      "source": ["normal", "script"]}
    while True:
        try:
            got = tool("loon_request_list", args)
        except Loon as e:
            if "source" not in args or re.search("retention|权限", str(e)):
                raise
            del args["source"]                                             # 早一点的版本不认这个参数
            continue
        rows += [x for x in got.get("items") or [] if (x.get("requestStartTime") or 9e15) >= since * 1000]
        if not got.get("nextCursor") or not got.get("items") or len(rows) > 5000:
            return rows
        args["cursor"] = got["nextCursor"]


def path_of(x):
    return re.sub(r"\s*[▶→>]+\s*", " → ", str(x.get("policyPath") or x.get("policy") or "没写"))


def odd(host, path, port=0):
    if path.startswith("Claude"):
        return "  ← Claude 组不该到这里" if re.search("DIRECT|直连|香港", path) else ""
    if re.search(r"claude|anthropic", host) and not path.startswith("REJECT"):
        return "  ← Claude 的网址没走 Claude 组"
    return "  ← 查 DNS 的没有拦住" if str(port) == "53" and not re.search("REJECT", path) and not re.match(r"10\.|192\.168\.|172\.", host) else ""


# ---------------------------------------------------------------- 命令
def info():
    s, m = tool("loon_status"), tool("loon_memory")
    mode = {"rule": "自动分流", "direct": "全局直连", "global": "全局代理"}.get(s.get("flowMode"), s.get("flowMode"))
    print(f"配置 {s.get('activeProfile')} | 模式 {mode} | 连上 {int(s.get('uptimeSeconds') or 0) // 60} 分钟 | {memory(m)}")
    for what, ask in (("配置管理", lambda: groups()), ("脚本管理", lambda: script("$done({out: '1'})")), ("网络诊断", lambda: tool("loon_request_status"))):
        try:
            got = ask()
            if what == "网络诊断" and got.get("accessAllowed") is False:
                raise Loon("没有打开")
            print(f"  {what}：可以用" + ("，但是没有保留请求记录：问过使用者，再运行 call loon_request_enable" if isinstance(got, dict) and got.get("retentionEnabled") is False else ""))
        except Loon as e:
            print(f"  {what}：用不了（{e}）")


def memory(m):
    return "内存 " + "，".join(f"{w} {m[k] / 1048576:.0f} MB" for w, k in (("现在", "usedBytes"), ("最高", "peakBytes"), ("还能用", "availableBytes")) if m.get(k) is not None)


def config(path):
    """我们自己生成的配置文件，写法固定，按行读就行。返回 ({组: [成员]}, {筛选: 正则}, [[类型, 值, 组]])。"""
    part, cur = {}, []
    with open(path, encoding="utf-8") as f:
        for s in (x.strip() for x in f):
            if re.fullmatch(r"\[[\w ]+\]", s):
                cur = part.setdefault(s[1:-1], [])
            elif s and not s.startswith("#"):
                cur.append(s)
    want = {k.strip(): [y.strip() for y in v.split(",")[1:] if "=" not in y] for k, v in (x.split("=", 1) for x in part["Proxy Group"])}
    pick_by = {k.strip(): re.compile(re.search(r'FilterKey\s*=\s*"(.*)"', v).group(1)) for k, v in (x.split("=", 1) for x in part["Remote Filter"])}
    return want, pick_by, [x.split(",") for x in part["Rule"]]


def whose(name, word):
    return "备用机场" if word and name.endswith("·" + word) else "主机场"


def look(path, word=""):
    want, pick_by, _ = config(path)
    rows, bad = groups(), []
    now, names = {x[0]: x[1] for x in rows}, [x[0] for x in rows]
    print(f"配置 {tool('loon_status').get('activeProfile')} | 组 {len(rows)} 个，配置文件里 {len(want)} 个，前五个是 {'、'.join(names[:5])} | {memory(tool('loon_memory'))}")
    for label, lost in (("少了的组", [x for x in want if x not in now]), ("多出来的组", [x for x in names if x not in want])):
        if lost:
            bad.append(f"{label}：{'、'.join(lost)}")
    if sorted(names) == sorted(want) and names != list(want):
        print("（组都在，先后和配置文件不一样；策略页面里的先后以手机上看到的为准）")
    have = {g: members(g) for g in want if g in now}
    every = [x for x in have.get("国外默认", []) if x not in want]
    real = [x for x in every if HOLDER not in x]
    print(f"节点 {len(real)} 个" + (f"：主机场 {sum(whose(x, word) == '主机场' for x in real)}，备用机场 {sum(whose(x, word) == '备用机场' for x in real)}" if word else ""))
    if word and not any(whose(x, word) == "备用机场" for x in real):
        bad.append(f"一个名字带“·{word}”的节点都没有：备用机场没有进来，或者名字没有改成")
    if len(set(every)) != len(every):
        bad.append(f"重名的节点 {len(every) - len(set(every))} 个，例如 {next(x for x in every if every.count(x) > 1)}")
    hit = {k: [n for n in every if r.search(n)] for k, r in pick_by.items()}
    same = 0
    for g, got in have.items():
        should = [x for m in want[g] for x in hit.get(m, [m])]
        if not got:
            bad.append(f"空组：{g}")
        elif got == should:
            same += 1
        elif sorted(got) == sorted(should):
            i = next(i for i, (a, b) in enumerate(zip(got, should)) if a != b)
            bad.append(f"{g}：节点没有少，先后不一样。第 {i + 1} 个应该是“{should[i]}”，手机上是“{got[i]}”")
        else:
            bad.append(f"{g}：多了 {[x for x in got if x not in should][:4]}，少了 {[x for x in should if x not in got][:4]}")
    print(f"每个组里的选项、节点和先后，和配置文件算出来的一样的：{same} / {len(have)} 个组")
    print("点节点的组里，两个机场各占哪一段（一家整批在前，另一家整批在后；最后是占位）：")
    for g, got in have.items():
        if not re.fullmatch(r"F-\w+?(-LIST)?", (want[g] or [""])[0]) or want[g][0].endswith("-HOME"):
            continue
        front = got[:next((i for i, x in enumerate(got) if HOLDER in x), len(got))]
        parts = [(who, list(xs)) for who, xs in groupby(front, lambda x: whose(x, word))]
        print(f"  {g}：" + ("，再".join(f"{who} {len(xs)} 个（{xs[0]}……）" for who, xs in parts) or "没有节点") + f" | 现在选的 {now[g]}")
        if len(parts) > 2:
            bad.append(f"{g}：两个机场的节点混在一起，分成了 {len(parts)} 段")
    print("Claude 的选项：", "、".join(have.get("Claude", [])), "| 现在：", chain("Claude", now))
    print("有问题的：" if bad else "没有发现问题", *(f"  ✗ {x}" for x in bad), sep="\n")


def rules(path):
    _, _, table = config(path)

    def expect(host):
        for r in table:
            if (r[0] == "DOMAIN" and host == r[1]) or (r[0] == "DOMAIN-SUFFIX" and (host == r[1] or host.endswith("." + r[1]))) or (r[0] == "DOMAIN-KEYWORD" and r[1] in host):
                return r[2]
    todo = list(dict.fromkeys((r[1], 443, expect(r[1])) for r in table if r[0] in ("DOMAIN", "DOMAIN-SUFFIX")))
    todo += [("223.5.5.5", 53, "REJECT"), ("192.168.1.1", 53, "DIRECT"), ("160.79.104.10", 443, "Claude")]
    bad = 0
    for i in range(0, len(todo), 20):
        part = todo[i:i + 20]
        got = tool("loon_rule_match_batch", {"requests": [{"host": h, "port": p, "protocol": "udp" if p == 53 else "https"} for h, p, _ in part]}, 60)
        rows = got.get("items", got.get("results"))
        if not isinstance(rows, list) or len(rows) != len(part):
            raise Loon("loon_rule_match_batch 的回答对不上，只有：" + "、".join(got))
        for (host, port, want), x in zip(part, rows):
            if x.get("policy") != want:
                bad += 1
                print(f"  ✗ {host}:{port}，应该是 {want}，回答是 {x.get('policy')}（{x.get('status')}）")
    print(f"问了 {len(todo)} 个，其中该走 Claude 的 {sum(x[2] == 'Claude' for x in todo)} 个；对不上的 {bad} 个")


def nodes(word="", group="国外默认"):
    word = "" if word == "-" else word
    for left in range(5, -1, -1):
        try:
            got = tool("loon_benchmark_group", {"group": group}, 400)
            break
        except Loon as e:
            if not left or "busy" not in str(e):
                raise
            time.sleep(20)                                                 # Loon 自己正在测
    rows = got.get("results", got.get("items"))
    rows = {x.get("name") or x.get("node"): x.get("latency", x.get("result")) for x in rows} if isinstance(rows, list) else rows or {}
    known = set(chosen())
    good = {k: bool(re.search(r"\d", str(v))) for k, v in rows.items() if k not in known and HOLDER not in k and k not in BUILTIN}
    if not good:
        raise Loon("没有测速结果，只有：" + "、".join(got))
    for who in ("主机场", "备用机场") if word else ("主机场",):
        mine = [x for x in good if whose(x, word) == who]
        print(f"{who if word else '全部'}：连得上 {sum(good[x] for x in mine)} / {len(mine)}")
        for r in SEVEN.split("|")[:6] + ["别的"]:
            of = [x for x in mine if (r in x if r != "别的" else not any(k in x for k in WANT))]
            if of:
                print(f"  {r} {sum(good[x] for x in of)}/{len(of)}", *(["连不上的：" + "、".join(x for x in of if not good[x])] if not all(good[x] for x in of) else []))


def check(*files):
    for path in files:
        plugin = path.endswith(".plugin")
        with open(path, encoding="utf-8") as f:
            got = tool("loon_plugin_validate" if plugin else "loon_profile_validate", {"plugin" if plugin else "content": f.read()}, 60)
        print(f"{os.path.basename(path)}：" + ("写法都对" if got.get("valid") is True else "手机说有问题：" + nameless(json.dumps(got, ensure_ascii=False))[:400]))


def exits(*urls):
    t, urls = time.time() - 2, urls or (CLAUDE, OPENAI, FOREIGN, HOMELAND)
    got = opened(*((u, None) for u in urls))
    time.sleep(1)
    try:
        seen = requests(t)
    except Loon as e:
        seen = []
        print(f"（看不到请求记录：{e}）")
    for u, x in zip(urls, got):
        host = u.split("/")[2]
        path = next((path_of(r) for r in seen if r.get("host") == host), "请求记录里没有")
        print(f"{said(x)} | {host} | {x['ms']} 毫秒 | {path}{odd(host, path)}" + (f" | {mask(x['error'])}" if x["error"] else ""))
    return got


class Restore:
    """记下这个组现在选的，退出时恢复。"""

    def __init__(self, group):
        self.group, self.old = group, chosen().get(group)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.old:
            pick(self.group, self.old)
            print(f"已恢复：{self.group} = {self.old}")


def regions(group="Claude"):
    claude = group == "Claude"
    with Restore(group):
        for o in [x for x in members(group) if claude or re.fullmatch(SEVEN, x)]:
            pick(group, o)
            x = opened((CLAUDE if claude else FOREIGN, None))[0]
            want = next((v for k, v in WANT.items() if o.startswith(k)), None)
            print(f"{'看一眼' if not want else '通过' if x['loc'] == want else '注意'} | {o} | {said(x)} | {x['ms'] / 1000:.1f} 秒 | {chain(o, chosen())}", flush=True)


def without(*subs):
    turn = lambda name, on: tool("loon_node_subscription_set_enabled", {"name": name, "enabled": on}, 120)
    groups_now = chosen()
    before = [x for x in members("国外默认") if x not in groups_now]
    off = []
    try:
        for x in subs:
            turn(x, False)
            off.append(x)
        time.sleep(5)
        left = [x for x in members("国外默认") if x not in groups_now and HOLDER not in x]
        print(f"关掉了 {'、'.join(subs)}，还剩 {len(left)} 个节点", flush=True)
        if left:
            regions()
        elif any(x["status"] for x in exits(FOREIGN, OPENAI)):
            print("  ✗ 一个节点都没有，国外的却打得开：漏了。没有再试 claude.ai")
        else:
            exits(CLAUDE, HOMELAND)
    finally:
        for x in reversed(off):
            try:
                turn(x, True)
            except Loon as e:
                print(f"  ✗ {x} 没有打开，请使用者在手机的“节点”里把它打开：{e}")
        time.sleep(5)
        after = [x for x in members("国外默认") if x not in groups_now]
        print("恢复以后：" + ("节点、先后都和关掉以前一样" if after == before else f"节点 {len(before)} → {len(after)} 个，先后{'变了' if sorted(after) == sorted(before) else '、个数变了'}"))


SAMPLE = """proxies:
  - {name: 样本 97, type: ss, server: sample.invalid, port: 443, cipher: aes-128-gcm, password: sample}
  - {name: 样本 98, type: trojan, server: sample.invalid, port: 443, password: sample, sni: sample.invalid}
  - name: 样本 99
    type: vmess
    server: sample.invalid
    port: 443
    uuid: 00000000-0000-4000-8000-000000000000
    alterId: 0
    cipher: auto
    tls: true
"""


def clash(plugin="机场二的名字"):
    came = []

    class Answer(BaseHTTPRequestHandler):
        def do_GET(self):
            came.append(self.path)
            self.send_response(200)
            self.send_header("Content-Type", "text/yaml; charset=utf-8")
            self.end_headers()
            self.wfile.write(SAMPLE.encode())

        def log_message(self, *_):
            pass
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:            # 不真的发东西，只是问系统：去手机要从哪个地址走
        s.connect((urllib.parse.urlsplit(API).hostname, 9))
        me = s.getsockname()[0]
    server = ThreadingHTTPServer((me, 0), Answer)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        got = json.dumps(tool("loon_node_subscribe", {"url": f"http://{me}:{server.server_port}/clash", "name": "样本", "parserPlugin": plugin, "dryRun": True}, 120), ensure_ascii=False)
    finally:
        server.shutdown()
        print(f"手机来取了 {len(came)} 次" + ("" if came else "：没有连到这台电脑，看看电脑的防火墙有没有拦"))
    found = re.findall(r"样本 9[789][^\"\\,=]*", got)
    print(f"认出来的节点：{'、'.join(dict.fromkeys(found)) or '回答里没有节点的名字，看下面写的个数'}（应该是三个，名字后面都有后缀）")
    print("手机的回答：", nameless(got)[:1200])


def dead(region):
    now = chosen()
    home = region + "家宽·手动" in now
    manual, option, holder = region + ("家宽·手动" if home else ""), region + ("家宽" if home else ""), region + HOLDER
    with Restore("Claude"), Restore(manual):
        real = now[manual] if HOLDER not in str(now[manual]) else next(x for x in members(manual) if HOLDER not in x)
        pick(manual, real)
        pick("Claude", option)
        print(f"先正常打开一次：{said(opened((CLAUDE, None))[0])}（{real}）", flush=True)

        def until(done, what, limit=420):
            start, last = time.time(), None
            while time.time() - start < limit:
                at = time.time()
                x, way = opened((CLAUDE, None))[0], chain(option, chosen())
                if (said(x), way) != last:
                    print(f"  {what}以后 {at - start:>3.0f} 秒 | {said(x)} | {way}", flush=True)
                    last = (said(x), way)
                if done and done(x["loc"], way):
                    return
                time.sleep(max(0, at + 10 - time.time()))
            print(f"  {limit} 秒里" + ("没有等到" if done else "看完了"))
        pick(manual, holder)
        if home:
            until(lambda loc, way: loc and manual not in way, "换成占位")
            pick(manual, real)
            until(lambda loc, way: loc and manual in way, "换回真节点")
        else:
            until(None, "换成占位", 120)


def snapshot():
    rows = groups()
    return {"at": time.strftime("%m-%d %H:%M"), "profile": tool("loon_status").get("activeProfile"), "now": {x[0]: x[1] for x in rows},
            "auto": [g for g, _, kind in rows if re.search(r"fallback|url|balance|test", kind, re.I)], "members": {g: members(g) for g, _, _ in rows}}


def save(path):
    got = snapshot()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(got, f, ensure_ascii=False)
    print(f"记下来了：{got['profile']}，{len(got['now'])} 个组。只留在电脑上，不要上传")


def diff(path):
    with open(path, encoding="utf-8") as f:
        old = json.load(f)
    new, bad = snapshot(), []
    print(f"{old['at']}（{old['profile']}）→ {new['at']}（{new['profile']}）")
    for label, a, b in (("没有了的组", old, new), ("多出来的组", new, old)):
        lost = [g for g in a["now"] if g not in b["now"]]
        if lost:
            bad.append(f"{label}：{'、'.join(lost)}")
    both = [g for g in old["now"] if g in new["now"]]
    turned = [f"{g}：{old['now'][g]} → {new['now'][g]}" for g in both if old["now"][g] != new["now"][g]]
    bad += ["选的变了，" + x for g, x in ((x.split("：")[0], x) for x in turned) if g not in new["auto"]]
    a, b = ({x for m in s["members"].values() for x in m} - set(s["now"]) for s in (old, new))
    hand = [g for g in both if g not in new["auto"]]
    print(f"节点 {len(a)} → {len(b)} 个（算上占位）；自己点选的组 {len(hand)} 个，选的没变的 {sum(old['now'][g] == new['now'][g] for g in hand)} 个")
    if len(turned) > sum(x.startswith("选的变了") for x in bad):
        print("自动换的组现在用的变了（会自己变，不算问题）：", "；".join(x for x in turned if x.split("：")[0] in new["auto"]))
    if a != b:
        bad.append(f"少了 {len(a - b)} 个节点 {sorted(a - b)[:5]}，多了 {len(b - a)} 个 {sorted(b - a)[:5]}")
    moved = [g for g in both if a == b and old["members"][g] != new["members"][g]]
    if moved:
        print("里面的节点、先后变了的组（换了新版配置就会这样）：", "、".join(moved))
    print("变了的：" if bad else "没有变", *(f"  ✗ {x}" for x in bad), sep="\n")


def ask(url, kind="配置"):
    link = "loon://import?" + {"配置": "sub", "插件": "plugin"}[kind] + "=" + urllib.parse.quote(url, safe="")
    script("const a = JSON.parse($argument); $notification.post(a.title, '', a.text, {openUrl: a.link}); $done({out: '1'})",
           {"title": f"点这里，导入{kind}", "text": url.split("/")[-1], "link": link})
    print(f"手机上应该弹出一条通知，请使用者点它。没有弹的话，把这个链接给使用者，在手机的 Safari 里打开：\n"
          f"https://www.nsloon.com/openloon/{link[7:]}")


def steady(minutes, *through):
    names = ["国外", "国内", *through]
    todo = [(FOREIGN, None), (HOMELAND, None), *((FOREIGN, n) for n in through)]
    log, lost, boots, mem, end = [], 0, set(), [], time.time() + 60 * float(minutes)
    top = "JSON.parse($config.getConfig() || '{}').final"                    # 规则里没写的网址走哪个组
    code = OPEN.replace("const a = JSON.parse($argument)", f"let w = [], g = {top}; for (let i = 0; g && i < 8; i++) {{ w.push(g); const n = $config.getSelectedPolicy(g); g = n === g ? '' : n }}"
                                                           "\nconst a = JSON.parse($argument)").replace("JSON.stringify(out)", "JSON.stringify([out, w])")
    print(f"开始看 {minutes} 分钟，按 Ctrl-C 提前停，照样有结果", flush=True)
    try:
        while time.time() < end:
            at = time.time()
            try:
                got, way = script(code, [{"url": u, "node": n, "wait": 8} for u, n in todo], 12)
                s, m = tool("loon_status", wait=8), tool("loon_memory", wait=8)
                boots.add(s.get("startedAt"))
                mem.append(m.get("usedBytes") or 0)
            except (Loon, OSError, ValueError) as e:
                lost += 1
                print(clock(at), f"问不到手机（{type(e).__name__}），这一次不算", flush=True)
                time.sleep(max(0, at + 10 - time.time()))
                continue
            row = {"at": at, "end": time.time(), "way": way, **{n: bool(x["status"]) for n, x in zip(names, got)}}
            if not all(row[n] for n in names):
                print(clock(at), "、".join(n for n in names if not row[n]), "打不开 |", " → ".join(way), "|", "；".join(sorted({mask(x["error"]) for x in got if x["error"]})), flush=True)
            elif log and log[-1]["way"] != way:
                print(clock(at), "换了节点：", " → ".join(way), flush=True)
            log.append(row)
            time.sleep(max(0, at + 10 - time.time()))
    except KeyboardInterrupt:
        pass
    if not log:
        sys.exit("一次都没看成")
    print(f"{clock(log[0]['at'])} 到 {clock(log[-1]['end'])}，各打开了 {len(log)} 次" + (f"（{lost} 次问不到手机，不算）" if lost else ""))
    for n in names:
        spells = []                                                        # 一段：从第一次打不开，到下一次打得开
        for i, x in enumerate(log):
            again = i and not log[i - 1][n]
            if again:
                spells[-1][1] = x["at"]
            if not x[n]:
                if again:
                    spells[-1][2] += 1
                else:
                    spells.append([x["at"], x["end"], 1])
        print(f"{n}：" + (f"断过 {len(spells)} 段：" + "；".join(f"{clock(a)} 起 {k} 次、约 {b - a:.0f} 秒" for a, b, k in spells) if spells else "一次都没断"))
    print(f"全部同时打不开的：{sum(not any(x[n] for n in names) for x in log)} 次 | VPN 重新启动过 {len(boots) - 1} 次 | 内存 {min(mem) / 1048576:.0f}–{max(mem) / 1048576:.0f} MB")


def clock(at):
    return time.strftime("%H:%M:%S", time.localtime(at))


def reqs(minutes, word=""):
    rows, count, flags, seen = requests(time.time() - 60 * float(minutes)), {}, {}, {}
    for x in rows:
        host, path = str(x.get("host") or x.get("domain") or "?"), path_of(x)
        top, note = path.split(" → ")[0], odd(str(x.get("host") or ""), path, x.get("port"))
        c = count.setdefault((top, path.split(" → ")[-1]), [0, 0])
        c[0] += 1
        c[1] += bool(re.search(r"fail|error|timeout", str(x.get("status")), re.I))
        if note:
            flags[f"{mask(host)}:{x.get('port')} | {path}{note}"] = flags.get(f"{mask(host)}:{x.get('port')} | {path}{note}", 0) + 1
        if word and re.search(word, host, re.I):
            seen[(mask(host), path)] = seen.get((mask(host), path), 0) + 1
    print(f"最近 {minutes} 分钟 {len(rows)} 条（App 只留最近的一部分）。组 | 最后走的谁 | 几条 | 失败的")
    for (top, last), (n, f) in sorted(count.items(), key=lambda x: -x[1][0]):
        print(f"  {top} | {last} | {n} | {f}")
    for (host, path), n in sorted(seen.items()):
        print(f"  {host} | {path} | {n} 条")
    print("要看的：" if flags else "没有走错的", *(f"  ✗ {k}（{n} 条）" for k, n in flags.items()), sep="\n")


def tidy(line):
    """把时间、数字、网址、地址都换掉，同一种话就归成一条。"""
    return re.sub(r"0x[0-9a-f]+|\d+", "#", re.sub(r"[A-Za-z0-9+/=]{40,}", "〈一长串〉", nameless(line))).strip()


def log(what="", which=""):
    what = "" if what == "-" else what
    files = tool("loon_log_list")
    files = files.get("items", files.get("logs", files.get("files", []))) if isinstance(files, dict) else files
    print("手机上的日志：", "；".join(mask(json.dumps(x, ensure_ascii=False)) for x in files[:8]))
    count, lines = {}, 0
    at = re.fullmatch(r"(\d{1,2}):(\d\d)", what)
    near = {f"{(int(at.group(1)) * 60 + int(at.group(2)) + d) % 1440 // 60:02d}:{(int(at.group(1)) * 60 + int(at.group(2)) + d) % 60:02d}:" for d in range(-2, 3)} if at else set()
    names = [x.get("name") if isinstance(x, dict) else x for x in files]
    for name in [x for x in names if which in x] if which else names[:3]:
        text, args = [], {"name": name, "offset": 0}
        while True:
            got = tool("loon_log_get", args)
            text.append(got.get("content") or got.get("text") or "")
            if not got.get("nextOffset") or len(text) > 400:
                break
            args = {"name": got.get("name") or name, "offset": got["nextOffset"], "revision": got.get("revision")}
        for line in "".join(text).splitlines():
            lines += 1
            if near:
                if any(x in line for x in near):
                    print(" ", nameless(line)[:300])
            elif re.search(what, line, re.I):
                count[tidy(line)[:200]] = count.get(tidy(line)[:200], 0) + 1
    print(f"看了 {lines} 行" + ("" if near else "。出现最多的："))
    for k, n in sorted(count.items(), key=lambda x: -x[1])[:40]:
        print(f"  {n} 次 | {k}")


def tools(word=""):
    todo, cursor = [], {}
    while True:
        got = post("tools/list", cursor, 30)
        todo += got.get("tools") or []
        if not got.get("nextCursor"):
            break
        cursor = {"cursor": got["nextCursor"]}
    for x in todo:
        if word.lower() in x["name"].lower():
            schema = x.get("inputSchema") or {}
            args = [k + ("*" if k in (schema.get("required") or []) else "") for k in schema.get("properties") or {}]
            print(f"{x['name']}（{'、'.join(args)}）" + (f"\n  {x.get('description', '')}" if word else ""))
    print(f"一共 {len(todo)} 个；带 * 的参数必须写")


def call(name, *given):
    if NEVER.fullmatch(name):
        sys.exit(f"{name} 会带出订阅链接、节点地址、Cookie，或者会删订阅、开抓包，这次测试不用它")
    args = {}
    try:
        for x in given:                                                        # 一段 JSON，或者一个个 参数=值（PowerShell 里不用管引号）
            k, v = ("", x) if x.startswith("{") else x.split("=", 1)
            args.update({k: json.loads(v) if re.fullmatch(r"true|false|\d+", v) else v} if k else json.loads(v))
    except ValueError:
        sys.exit("参数写成 参数=值，例如 call loon_policy_get group=Claude；或者一段 JSON")
    if re.search("claude|anthropic", json.dumps(args), re.I) and (re.match(r"loon_dns_(?!.*cache)", name) or args.get("resolve")):
        sys.exit("这样会把 Claude 的网址真的交给国内 DNS 去查，不做")
    text = mask(json.dumps(tool(name, args, 120), ensure_ascii=False, indent=1))
    print(re.sub(r"https?://(?!raw\.githubusercontent\.com/ixxooxo-alt/|www\.gstatic\.com/)[^\s\"]+", "〈链接〉", text)[:20000])


def picked(group, member):
    pick(group, member)
    print(f"{group} 现在选的是 {member}")


if __name__ == "__main__":
    for f_out in (sys.stdout, sys.stderr):
        f_out.reconfigure(encoding="utf-8", errors="replace")               # Windows 上默认的编码写不出有些字
    cmds = {f.__name__: f for f in (setup, airport, forget, info, check, look, rules, nodes, exits, regions, without, clash, dead, save, diff, ask, steady, reqs, log, tools, call)}
    cmds["pick"] = picked
    if len(sys.argv) < 2 or sys.argv[1] not in cmds:
        sys.exit(__doc__)
    if sys.argv[1] not in ("setup", "forget"):
        load()
    try:
        cmds[sys.argv[1]](*sys.argv[2:])
    except TypeError as e:
        if "positional argument" not in str(e):
            raise
        sys.exit(f"{sys.argv[1]} 后面要写的东西不对，用法见：python3 loon_probe.py")
    except FileNotFoundError as e:
        sys.exit(f"找不到文件：{e.filename}")
    except Loon as e:
        sys.exit(str(e))
    except BrokenPipeError:                                                    # 后面接了 head，只看前几行
        os._exit(0)
    except (urllib.error.URLError, OSError) as e:
        sys.exit(f"连不上手机：{type(e).__name__}。看手机的 Loon 开着没有、是不是同一个 Wi-Fi、“允许外部设备访问”开了没有、手机的局域网地址变了没有")
