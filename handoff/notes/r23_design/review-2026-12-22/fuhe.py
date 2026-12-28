#!/usr/bin/env python3
"""完整复核（2026-12-22）：不用生成器、写盘前检查、测试里的任何代码，直接读最终文件，对着使用者确认过的最终诉求逐条算。

读的是四个软件、两版、共 12 份：Loon 2、圈叉 2、Stash 完整配置 2、Stash 覆写 2（盖在假机场的配置上，按官方文档的合并规则）、
FlClash 扩展脚本 2（真的用 node 跑，喂假机场的配置）、FlClash 完整配置 2。节点名、节点在哪个地区、网址该去哪都是手写的。
只算“配置怎么写、按官方文档会怎样”；App 里实际怎样要看真机。
圈叉家宽版的组 2026-12-27 起都是手选的，挂了自动换由定时小脚本做：照官方 mcp-script-manual.md 演一个假的圈叉，真的跑它，看停在哪个节点。
用法：python3 -I fuhe.py <工程目录>；要 node。有一处不对就以非零退出。"""
import json
import re
import subprocess
import sys

sys.path.insert(0, "/usr/lib/python3/dist-packages")
import yaml  # noqa: E402

ROOT = sys.argv[1].rstrip("/")
R = {"hk": "香港", "tw": "台湾", "jp": "日本", "sg": "新加坡", "kr": "韩国", "us": "美国", "xx": "其他地区"}
SEVEN = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
FIVE = ["新加坡", "台湾", "日本", "美国", "韩国"]
RESI = re.compile("家宽|家寬|住宅|蜂窝|星链")

# ---- 假机场：（名字, 人标的地区；? 说不清落地；- 提示行；cn 回国线路，不是出国节点）----
NODES = []
for rid, n, homes in (("hk", 15, (13, 14, 15)), ("tw", 11, range(5, 12)), ("jp", 12, range(8, 13)), ("sg", 12, (12,)),
                      ("kr", 7, (1, 3, 4, 5)), ("us", 15, range(10, 16))):
    NODES += [(f"{R[rid]} {i:02d}" + (" 家宽" if i in homes else ""), rid) for i in range(1, n + 1)]
NODES += [("🇹🇼 台湾 家宽 A", "tw"), ("TW-HiNet 家宽 02", "tw"), ("台灣 家寬 03", "tw"), ("日本 蜂窝 01", "jp"), ("美国 星链 01", "us"),
          ("香港 蜂窝 01", "hk"), ("HK 家宽 03", "hk"), ("Hong Kong Home 家宽", "hk"), ("🇭🇰 HKT 家宽", "hk"), ("香港 HKBN 家宽 09", "hk"),
          ("香港-台湾 中继 家宽", "?"), ("台湾 → 香港 家宽", "?"), ("日本-美国 01 家宽", "?"), ("英国 01", "xx"), ("德国 家宽 01", "xx"),
          ("土耳其 01", "xx"), ("剩余流量：99.5 GB", "-"), ("套餐到期：2027-01-01", "-"), ("距离下次重置剩余：12 天", "-")]
NAMES, REGION = [n for n, _ in NODES], dict(NODES)
AIRPORT = {
    "mixed-port": 7890, "mode": "rule", "ipv6": True,
    "dns": {"enable": True, "listen": "0.0.0.0:7874", "ipv6": True, "enhanced-mode": "fake-ip", "fake-ip-filter": ["*.lan", "+.claude.ai"],
            "default-nameserver": ["223.5.5.5"], "nameserver": ["223.5.5.5", "119.29.29.29"], "proxy-server-nameserver": ["127.0.0.1:7874"],
            "nameserver-policy": {"+.alias.example": ["https://doh.airport.example/dns-query"], "+.claude.ai": ["223.5.5.5"]}},
    "hosts": {"entry.airport.example": "x.alias.example", "claude.ai": "192.0.2.1"},
    "proxies": [{"name": n, "type": "trojan", "server": "entry.airport.example", "port": 443, "password": "x", "udp": True} for n in NAMES],
    "proxy-groups": [{"name": "机场的组", "type": "select", "proxies": NAMES + ["DIRECT"]}, {"name": "Claude", "type": "select", "proxies": ["DIRECT"]}],
    "rules": ["DOMAIN-SUFFIX,claude.ai,DIRECT", "MATCH,机场的组"]}

# ---- 哪个网址该去哪（手写）----
CLAUDE = """claude.ai www.claude.ai api.claude.ai downloads.claude.ai anything.claude.ai claude.com platform.claude.com docs.claude.com code.claude.com
support.claude.com status.claude.com anthropic.com www.anthropic.com api.anthropic.com console.anthropic.com statsig.anthropic.com mcp-proxy.anthropic.com
a-cdn.anthropic.com docs.anthropic.com claudeusercontent.com bridge.claudeusercontent.com x1.claudeusercontent.com claudemcpcontent.com claudemcpclient.com
clau.de x.claude.site js.stripe.com api.stripe.com m.stripe.network hooks.stripe.com js.intercomcdn.com
api-iam.intercom.io hcaptcha.com newassets.hcaptcha.com""".split()
# 官网的静态资源放在共享 CDN 上的那个主机（servd-anthropic-website.b-cdn.net）走国外默认：规则源里写明的取舍，docs/04；challenges.cloudflare.com 同（docs/06 第 38 项 ①）
OTHER = {"chatgpt.com": "OpenAI", "api.openai.com": "OpenAI", "www.paypal.com": "PayPal", "challenges.cloudflare.com": "国外默认",
         "www.baidu.com": "国内直连", "www.taobao.com": "国内直连", "www.youtube.com": "YouTube", "www.netflix.com": "Netflix"}
HOME_SITES = ("www.baidu.com", "www.taobao.com")


# ---- 各种格式读成同一个样子：groups {名: (类型, [成员])}；成员是 ("组", 名) ("点", 节点) ("占", 占位) ("直", _) ("拒", _) ----
def kind_of(m, groups, local):
    if m in groups:
        return ("组", m)
    if m in local:
        return ("占", m)
    if m.upper() == "DIRECT":
        return ("直", m)
    if m.upper().startswith("REJECT"):
        return ("拒", m)
    return ("点", m) if m in REGION else ("？", m)


def section(t, name):
    body = re.search(r"^\[%s\]\n(.*?)(?=^\[|\Z)" % re.escape(name), t, re.M | re.S).group(1)
    return [x for x in body.splitlines() if x and x[0] not in "#;"]


def loon(t):
    local = [x.split(" = ")[0] for x in section(t, "Proxy")]
    flt = {x.split(" = ", 1)[0]: re.compile(re.search(r'FilterKey = "(.*)"$', x).group(1)) for x in section(t, "Remote Filter")}
    raw = {}
    for x in section(t, "Proxy Group"):
        name, rest = x.split(" = ", 1)
        parts = [p.strip() for p in rest.split(",")]
        raw[name] = (parts[0], [p for p in parts[1:] if "=" not in p])

    def expand(g, nodes):
        out = []
        for m in raw[g][1]:
            out += [("点", n) for n in nodes if flt[m].search(n)] + [("占", n) for n in local if flt[m].search(n)] if m in flt else [kind_of(m, raw, local)]
        return list(dict.fromkeys(out))
    return {k: v[0] for k, v in raw.items()}, expand, section(t, "Rule")


def qx(t):
    local = [re.search(r"tag=(.+)$", x).group(1).strip() for x in section(t, "server_local")]
    raw = {}
    for x in section(t, "policy"):
        kind, rest = x.split("=", 1)
        parts = rest.split(", ")
        raw[parts[0]] = (kind, [p for p in parts[1:] if "=" not in p], [re.compile(p.split("=", 1)[1]) for p in parts[1:] if p.startswith("server-tag-regex=")])

    def expand(g, nodes):
        out = [kind_of(m, raw, local) for m in raw[g][1]]
        for r in raw[g][2]:
            out += [("占", n) for n in local if r.search(n)] + [("点", n) for n in nodes if r.search(n)]
        return list(dict.fromkeys(out))
    return {k: v[0] for k, v in raw.items()}, expand, section(t, "filter_local")


def clash(c, stash):
    local = [p["name"] for p in c.get("proxies") or [] if p["name"] not in REGION]
    raw = {g["name"]: g for g in c["proxy-groups"]}

    def expand(g, nodes):
        d = raw[g]
        own = [kind_of(m, raw, local) for m in d.get("proxies") or []]
        own = [x for x in own if x[0] != "点" or x[1] in nodes]
        pool = []
        if d.get("include-all"):
            pool = [("占", n) for n in local] + [("点", n) for n in nodes]
            pool = sorted(pool, key=lambda x: x[1]) if stash else pool
        elif d.get("include-all-providers") or d.get("use"):
            pool = [("点", n) for n in nodes]
        if d.get("filter"):
            pool = [x for p in d["filter"].split("`") for x in pool if re.search(p, x[1])]
        out = list(dict.fromkeys(own + pool))
        return out or ([] if stash else [("拒", "REJECT")])
    return {k: v["type"] for k, v in raw.items()}, expand, c["rules"]


def overlay(t):
    """Stash 文档“覆写文件”：文字、数字、开关盖掉原值；字典逐项合并；数组默认插在原数组前面；键后面写 #!replace 的整个换掉。"""
    marks, path = set(), []
    for line in t.splitlines():
        m = re.match(r"^( *)(?:'([^']+)'|([\w.+-]+)):(.*)$", line)
        if m:
            depth = len(m.group(1)) // 2
            path = path[:depth] + [m.group(2) or m.group(3)]
            if m.group(4).strip() == "#!replace":
                marks.add(tuple(path))
        if "#!" in line and tuple(path) not in marks:
            raise SystemExit("不认识的标记：" + line)

    def merge(base, over, at=()):
        if at in marks or type(base) is not type(over):
            return over
        if isinstance(over, dict):
            return {**base, **{k: merge(base[k], v, at + (k,)) if k in base else v for k, v in over.items()}}
        return over + base if isinstance(over, list) else over
    body = yaml.safe_load(t)
    for k in ("name", "desc"):
        body.pop(k)
    return merge(AIRPORT, body)


def script(path):
    js = ("const fs=require('fs'),vm=require('vm'),c=vm.createContext({});vm.runInContext(fs.readFileSync(process.argv[1],'utf8'),c);"
          "fs.writeFileSync(1,JSON.stringify(JSON.parse(fs.readFileSync(0,'utf8')).map((x)=>vm.runInContext('main',c)(x))))")
    configs = []
    for nodes in SITUATIONS.values():
        configs.append({**AIRPORT, "proxies": [p for p in AIRPORT["proxies"] if p["name"] in nodes]})
    p = subprocess.run(["node", "-e", js, path], input=json.dumps([c for c in configs if c["proxies"]]), capture_output=True, text=True, check=True)
    got = iter(json.loads(p.stdout))
    return {name: (next(got) if c["proxies"] else None) for name, c in zip(SITUATIONS, configs)}


# ---- 各种节点情况 ----
SITUATIONS = {"全有": NAMES, "只剩香港": [n for n in NAMES if REGION[n] == "hk"], "只剩提示行": [n for n in NAMES if REGION[n] == "-"],
              "没有家宽": [n for n in NAMES if not RESI.search(n)], "一个都没有": []}
SITUATIONS.update({f"没有{R[r]}": [n for n in NAMES if REGION[n] != r] for r in R if r != "xx"})

# 假的圈叉：脚本能问的几句话照官方 mcp-script-manual.md 回答；dead 里的节点测不通
FAKE_QX = """
const fs = require("fs"), vm = require("vm"), code = fs.readFileSync(process.argv[1], "utf8");
(async () => {
  const out = [];
  for (const { groups, picks, dead } of JSON.parse(fs.readFileSync(0, "utf8"))) {
    const now = { ...picks }, kept = {};
    const chain = (g) => { const c = [g]; while (groups[c.at(-1)] && c.length < 9) c.push(now[c.at(-1)]); return c; };
    const answer = {
      get_policy_state: () => Object.fromEntries(Object.keys(groups).map((g) => [g, chain(g)])),
      get_customized_policy: (names) => Object.fromEntries(names.filter((g) => groups[g]).map((g) => [g, { candidates: groups[g] }])),
      url_latency_benchmark: (names) => Object.fromEntries(names.map((n) => [n, dead.includes(n) ? [-1, -1] : [40, 90]])),
      set_policy_state: (x) => { for (const [g, n] of Object.entries(x)) { if (!groups[g].includes(n)) throw new Error(g + " 里没有 " + n); now[g] = n; } },
    };
    await new Promise((end) => vm.runInNewContext(code, {
      console: { log() {} }, $done: end, $task: { fetch: async () => ({}) },
      $prefs: { valueForKey: (k) => kept[k], setValueForKey: (v, k) => { kept[k] = v; return true; } },
      $configuration: { sendMessage: async ({ action, content }) => ({ ret: answer[action](content) }) },
    }));
    out.push(now);
  }
  console.log(JSON.stringify(out));
})().catch((e) => { console.error(e); process.exit(1); });
"""

bad = []


class App:
    def __init__(self, label, edition, load):
        self.label, self.edition, self.load = label, edition, load      # load(情况) → (类型表, expand, 规则, 整份配置或 None)

    def fail(self, *what):
        bad.append((self.label, self.edition, " ".join(map(str, what))))
        print("  ✗", self.label, self.edition, *what)

    def leaves(self, expand, g, nodes, seen=()):
        """从组 g 一路往下能碰到的：{(哪一类, 名字, 经过的组)}"""
        if g in seen:
            raise SystemExit("循环：" + "→".join(seen + (g,)))
        members = expand(g, nodes)
        if not members:
            return {("空", g, g)}
        out = set()
        for kind, m in members:
            out |= self.leaves(expand, m, nodes, seen + (g,)) if kind == "组" else {(kind, m, g)}
        return out

    def check(self):
        home = self.edition == "家宽版"
        kinds, expand, rules, conf = self.load("全有")
        opts = [r + ("家宽" if home else "") for r in FIVE]
        members = [m for _, m in expand("Claude", NAMES)]
        if members != opts:
            self.fail("Claude 的选项是", members)
        for case, nodes in SITUATIONS.items():
            if self.label == "FlClash 扩展脚本" and case in ("一个都没有",):
                continue                                                # 一个节点都没有时脚本报错，不交回配置（tests/test_flclash.py）
            kinds, expand, rules, conf = self.load(case)
            for g in kinds:                                             # 不能有空组；直连只在写明 DIRECT 的组里
                if not expand(g, nodes):
                    self.fail(case, g, "是空组（Stash 当作直连）")
            for opt in opts:                                            # Claude 每个选项只到自己地区的节点、占位、拒绝
                zone = opt[:-2] if home else opt
                for kind, name, via in self.leaves(expand, opt, nodes):
                    ok = kind == "拒" or (kind == "占" and name == zone + "·无可用节点") or (
                        kind == "点" and (R.get(REGION[name]) == zone or (REGION[name] == "?" and zone in name)) and (not home or RESI.search(name)))
                    if not ok:
                        self.fail(case, "Claude →", opt, "能到", kind, name, "，经过", via)
                    if home and kind == "点" and REGION[name] == "?" and kinds[via] not in ("select", "static"):
                        self.fail(case, "Claude →", opt, "会自动换到说不清落地的", name)
            for kind, name, via in self.leaves(expand, "OpenAI", nodes):
                if kind == "直" or (kind == "点" and REGION[name] == "hk"):
                    self.fail(case, "OpenAI 能到", kind, name, "，经过", via)
            for kind, name, via in self.leaves(expand, "PayPal", nodes):
                if kind == "直" or (kind == "点" and not (("美国" in name) and RESI.search(name))):
                    self.fail(case, "PayPal 能到", kind, name, "，经过", via)
            for r in SEVEN:                                             # 地区组只放自己地区的
                for kind, name, via in self.leaves(expand, r, nodes):
                    if kind == "直" or (kind == "点" and R.get(REGION[name]) != r and not (REGION[name] == "?" and r in name)):
                        self.fail(case, r, "里有", kind, name, "，经过", via)
        kinds, expand, rules, conf = self.load("全有")
        mem = expand("国外默认", NAMES)                                  # 国外默认：七个地区 + 全部节点
        if [m for k, m in mem if k == "组"] != [m for k, m in mem[:7]] or {m for _, m in mem[:7]} != set(SEVEN):
            self.fail("国外默认的前七项", [m for _, m in mem[:7]])
        missing = {n for n in NAMES if REGION[n] != "-"} - {m for k, m in mem if k == "点"}
        if missing:
            self.fail("国外默认少了节点", sorted(missing))
        mine = [g for g in kinds if not re.fullmatch(r"(?:%s)(?:家宽)?(?:·手动|·.{2}档)?|境外DNS|PayPal·美国固定" % "|".join(SEVEN), g)]
        self.sites = [g for g in mine if g not in ("国外默认", "国内直连", "广告拦截")]
        if home and self.label == "圈叉":                               # 手选的组，占位排最前；自动换由小脚本做
            for opt in opts:
                if kinds[opt] != "static" or expand(opt, NAMES)[0] != ("占", opt[:-2] + "·无可用节点"):
                    self.fail(opt, kinds[opt], expand(opt, NAMES)[0])
            self.switch(kinds, expand)
        elif home:                                                      # 自动换的组：第一个是手动层，后面只有自己地区的
            for opt in opts:
                first, rest = expand(opt, NAMES)[0], expand(opt, NAMES)[1:]
                if kinds[opt] not in ("fallback", "available") or first != ("组", opt + "·手动"):
                    self.fail(opt, kinds[opt], first)
                self.sizes = len(rest)
        elif any(k not in ("select", "static") for g, k in kinds.items() if g != "境外DNS"):
            self.fail("简易版有自动换的组")
        self.rules(rules)
        return self

    def switch(self, kinds, expand):
        """圈叉的小脚本真的跑一遍：换到的只能是这个地区里名字说得清的家宽；说不清的只有自己点了才用；一个都不通就停在原来的地方。"""
        plays, wants = [], []
        for case, nodes in SITUATIONS.items():
            groups = {g: [m for _, m in expand(g, nodes)] for g in kinds}
            for zone in FIVE:
                g = zone + "家宽"
                sure = [n for n in groups[g] if R.get(REGION.get(n)) == zone]
                vague = [n for n in groups[g] if REGION.get(n) == "?"]
                start = {**{k: v[0] for k, v in groups.items()}, "Claude": g}
                for what, mine, dead, want in ([("刚导入，没点过", None, [], sure), ("说得清的全挂了，只剩说不清的", None, sure, [])]
                                               + [("点的那个挂了", n, [n], [x for x in sure if x != n]) for n in sure[:1]]
                                               + [("整个地区都挂了", n, sure + vague, [n]) for n in sure[:1]]
                                               + [("点的就是说不清的，它好好的", n, [], [n]) for n in vague[:1]]
                                               + [("点的就是说不清的，它挂了", n, [n], sure) for n in vague[:1]]):
                    picks = {**start, **({g: mine} if mine else {})}
                    plays.append({"groups": groups, "picks": picks, "dead": dead})
                    wants.append((case, g, what, want or [picks[g]], groups))
        r = subprocess.run(["node", "-e", FAKE_QX, f"{ROOT}/dist/quantumultx/quantumultx-jiakuan.js"], input=json.dumps(plays),
                           capture_output=True, text=True, check=True)
        for (case, g, what, want, groups), now in zip(wants, json.loads(r.stdout), strict=True):
            if now[g] not in want or now["Claude"] != g:
                self.fail(case, g, what, "以后，停在", now["Claude"], now[g])
            for z in SEVEN:                                             # 顺便看别的地区组：只会换到自己地区里说得清的。名字里带“香港”的
                if R.get(REGION.get(now[z])) != z and now[z] != groups[z][0] and not (z == "香港" and z in now[z]):      # 四个软件都算香港，不进 Claude
                    self.fail(case, z, what, "以后，停在", now[z])
        self.played = len(plays)

    def rules(self, rules):
        rules = [str(r) for r in rules]
        self.first = {}
        for host, want in [(h, "Claude") for h in CLAUDE] + list(OTHER.items()):
            got, before = self.where(rules, host)
            if want == "国内直连" and got in ("DIRECT", "direct"):
                got = "国内直连"
            if got != want:
                self.fail(host, "去了", got, "，应该是", want)
            self.first[host] = got
        # claude.ai 那条前面的规则：按网址写的上面已经逐条比过；按网址算不出来的（集合、逻辑、端口、程序）列出来看
        at = next(i for i, r in enumerate(rules) if re.search(r",\s*Claude\s*(?:,|$)", r) and "claude.ai" in r)
        self.before = [r for r in rules[:at] if not re.match(r"(?:DOMAIN|HOST)(?:-SUFFIX|-KEYWORD|-WILDCARD)?,", r, re.I)
                       and not re.match(r"AND,\(\(NETWORK,UDP\),\(DOMAIN(?:-SUFFIX|-KEYWORD|-WILDCARD)?,[^()]*\)\),REJECT$", r)
                       and not (re.match(r"IP-?6?-?CIDR", r, re.I) and re.search(r",\s*(?:DIRECT|direct)", r))]
        self.port53 = [r for r in rules if re.search(r"DE?ST-PORT,53,|DST-PORT,53", r)]
        self.process = [r for r in rules if r.startswith("PROCESS") and re.search(r",\s*Claude\s*$", r)]

    def where(self, rules, host):
        for r in rules:
            p = [x.strip() for x in r.split(",")]
            k, v = p[0].upper(), (p[1].lower() if len(p) > 1 else "")
            if k == "GEOIP" and v == "cn" and host in HOME_SITES:          # 圈叉、Loon：国内网站先查地址，再按国内 IP 直连
                return "国内直连", r
            if k in ("FINAL", "MATCH"):
                return p[1], None
            hit = {"DOMAIN": host == v, "HOST": host == v, "DOMAIN-SUFFIX": host == v or host.endswith("." + v),
                   "HOST-SUFFIX": host == v or host.endswith("." + v), "DOMAIN-KEYWORD": v in host, "HOST-KEYWORD": v in host}.get(k)
            if k in ("DOMAIN-WILDCARD", "HOST-WILDCARD"):
                hit = re.fullmatch(re.escape(v).replace(r"\*", ".*").replace(r"\?", "."), host) is not None
            if k == "GEOSITE" and v == "cn" and host in HOME_SITES:
                hit = True
            if hit:
                return p[2], r
        return None, None


def read(rel):
    with open(f"{ROOT}/dist/{rel}", encoding="utf-8") as f:
        return f.read()


def fixed(got):
    return lambda case: got


apps = []
for ed, tag in (("家宽版", "jiakuan"), ("简易版", "simple")):
    apps.append(App("Loon", ed, fixed((*loon(read(f"loon/loon-{tag}.conf")), None))))
    apps.append(App("圈叉", ed, fixed((*qx(read(f"quantumultx/quantumultx-{tag}.conf")), None))))
    for label, conf in (("Stash 覆写", overlay(read(f"stash/stash-{tag}.stoverride"))), ("Stash 完整配置", yaml.safe_load(read(f"stash/stash-{tag}.yaml")))):
        apps.append(App(label, ed, fixed((*clash(conf, True), conf))))
    done = script(f"{ROOT}/dist/flclash/flclash-{tag}.js")
    apps.append(App("FlClash 扩展脚本", ed, lambda case, done=done: (*clash(done[case], False), done[case])))
    conf = yaml.safe_load(read(f"mihomo/mihomo-{tag}-profile.yaml"))
    apps.append(App("FlClash 完整配置", ed, fixed((*clash(conf, False), conf))))

print("一、分组和规则：每份在", len(SITUATIONS), "种节点情况下逐组往下走")
for a in apps:
    a.check()
    print(f"  {a.label}（{a.edition}）：网站分组 {len(a.sites)} 个；Claude 的网址 {len(CLAUDE)} 个都到 Claude；拦 53 端口的规则 {len(a.port53)} 条；"
          f"按程序名交给 Claude 的规则 {len(a.process)} 条；国内两个网站按书写的规则：{a.first['www.baidu.com']}、{a.first['www.taobao.com']}")
    if hasattr(a, "played"):
        print(f"    自动换节点的小脚本跑了 {a.played} 次，停下来的地方都算过")
print("\n二、网站分组，各份一样吗")
base = set(apps[0].sites)
for a in apps:
    if set(a.sites) != base | ({"Copilot"} if a.edition == "简易版" else set()):          # 家宽版的 Copilot 并在“其他 AI”里
        a.fail("网站分组和 Loon 家宽版不同", sorted(set(a.sites) ^ base))
print("  ", len(base), "个（简易版多一个 Copilot）：", "、".join(apps[0].sites))

print("\n三、机场的 DNS 和我们的 DNS（假机场自己的写法里故意放了会漏 Claude 的几条）")
for a in apps:
    conf = a.load("全有")[3]
    if a.label == "FlClash 扩展脚本":
        d = conf["dns"]
        claude = [k for k in d["nameserver-policy"] if "claude" in k or "anthropic" in k]
        ok = (d["proxy-server-nameserver"] == ["127.0.0.1:7874"] and d["listen"] == "127.0.0.1:7874" and conf["ipv6"] is True and d["ipv6"] is False
              and conf["hosts"] == {"entry.airport.example": "x.alias.example"} and not any("claude" in x for x in d["fake-ip-filter"])
              and all("223.5.5.5" not in str(d["nameserver-policy"][k]) for k in claude) and all("#" in x for x in d["nameserver"]))
        print(f"  {a.label}（{a.edition}）：查节点照机场的 {d['proxy-server-nameserver']}；查网站 {d['nameserver']}；"
              f"IPv6：虚拟网卡一起接管（{conf['ipv6']}），不给程序 IPv6 地址（{d['ipv6']}）；hosts 只剩 {list(conf['hosts'])}")
    elif a.label == "Stash 覆写":
        # -8 起机场“要真实地址”的名单也原样留着（有的机场把节点域名写在里面，换掉就查不到节点）。名单里就算有 Claude，本机去查时
        # 也按 nameserver-policy 问国外的 DNS：机场给同一个网址写的国内 DNS 被我们的盖掉
        d = conf["dns"]
        asked = {k: v for k, v in d["nameserver-policy"].items() if "claude" in k or "anthropic" in k}
        ok = (all(d[k] == AIRPORT["dns"][k] for k in ("nameserver", "default-nameserver", "proxy-server-nameserver")) and conf["hosts"] == AIRPORT["hosts"]
              and d["ipv6"] is False and d["follow-rule"] is False and set(AIRPORT["dns"]["fake-ip-filter"]) <= set(d["fake-ip-filter"])
              and len(asked) > 5 and all(v == ["https://1.1.1.1/dns-query", "https://8.8.8.8/dns-query"] for v in asked.values()))
        print(f"  {a.label}（{a.edition}）：机场的 nameserver、hosts、要真实地址的名单原样；dns.ipv6 {d['ipv6']}；归 Claude 的网址（名字里带 claude、"
              f"anthropic 的 {len(asked)} 条）本机要查时只问 1.1.1.1、8.8.8.8")
    else:
        continue
    if not ok:
        a.fail("DNS 不对", json.dumps(conf["dns"], ensure_ascii=False)[:300])
for tag, ed in (("jiakuan", "家宽版"), ("simple", "简易版")):
    general = "\n".join(section(read(f"loon/loon-{tag}.conf"), "General"))
    keys = dict(x.split(" = ", 1) for x in general.splitlines())
    print(f"  Loon（{ed}）：" + "；".join(f"{k} = {keys.get(k)}" for k in ("ip-mode", "ipv6-vif", "hijack-dns", "doh-server", "dns-server", "udp-fallback-mode")))
    if "server-dns" in "\n".join(section(read(f"loon/loon-{tag}.conf"), "Remote Proxy")):
        bad.append(("Loon", ed, "订阅行上又写了 server-dns"))
    print(f"  圈叉（{ed}）：[dns] 里实际生效的行 " + "；".join(x for x in section(read(f"quantumultx/quantumultx-{tag}.conf"), "dns")))

print("\n四、claude.ai 那条规则前面，按网址算不出来的还有哪些（局域网地址段直连、按网址写的不列）")
for a in apps:
    print(f"  {a.label}（{a.edition}）：{len(a.before)} 条" + "".join("\n      " + x for x in a.before))
print("\n一共", len(bad), "处不对")
sys.exit(1 if bad else 0)
