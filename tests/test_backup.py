"""两个机场同时开（generator/backup.py，2026-12-22 晚上使用者定的）：节点名后面加上使用者填的机场名字。
FlClash 的在 tests/test_flclash.py 的 TwoAirports，Stash 的在 tests/test_stash.py 的 TwoAirports；这里是 Loon、Quantumult X 共用的
解析器、Loon 的两个插件。解析器用 node 真跑，机器上没有 node 时跳过；App 里的样子要在设备上看。节点、域名都是编的。"""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import quote, unquote

from helpers import ROOT, outputs
from generator import backup, verify

NODE = shutil.which("node")
A = "·A"
DONE = "\n# 节点名、别名和 DNS 都补好了"          # Loon 的，改好的一份末尾有这一行（# 开头的 Loon 不看）


def b64(text, url=False):
    made = base64.b64encode(text.encode()).decode()
    return made.replace("+", "-").replace("/", "_").rstrip("=") if url else made


def un64(text):
    text = text.replace("-", "+").replace("_", "/")
    return base64.b64decode(text + "=" * (-len(text) % 4)).decode()


def run(cases):
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "parser.js")
        with open(path, "w", encoding="utf-8") as f:
            f.write(outputs()[backup.PARSER_REL])
        r = subprocess.run([NODE, os.path.join(ROOT, "tests", "backup_run.js"), path], input=json.dumps(cases),
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def loon(*texts, kind=1, argument={"name": "A"}):
    return run([{"loon": {"text": t, "type": kind, "argument": argument}} for t in texts])


def qx(*pairs, **more):
    return run([{"qx": {"content": t, "tag": tag, **more}} for t, tag in pairs])


# 备用机场的 Clash 配置（编的）：hosts 里一条节点用得到、一条用不到；别名归机场自己的 DNS 查，另有两个普通的
CLASH = "\n".join(["dns:", "  enable: true", "  nameserver:", "    - 192.0.2.53", "  nameserver-policy:",
                   "    '+.alias.example': ['https://dns.example/q', 'https://own.airport-dns.example/q']",
                   "hosts:", "  entry1.airport.example: x1.alias.example", "  www.airport.example: x9.alias.example",
                   "proxies:", "  - {name: 台湾 05 家宽, type: anytls, server: entry1.airport.example, port: 443}", "rules:", "  - MATCH,x", ""])


@unittest.skipUnless(NODE, "这台机器上没有 node，解析器没有真跑")
class Parser(unittest.TestCase):
    LINES = ['台湾 05 家宽 = AnyTLS,entry1.airport.example,443,"pass=word,1",udp=true,sni=a.example',
             "🇭🇰 香港 01=shadowsocks,entry2.airport.example,8388,aes-128-gcm,\"x\""]

    def test_loon_sections(self):
        """分段的订阅只改 [Proxy] 里的节点：机场给节点用的 [DNS]、[Host] 一个字都不动，注释、空行也不动。"""
        text = "\n".join(["# 说明 = 不是节点", "[DNS]", "dns-server = system, 223.5.5.5", "doh-server = https://doh.airport-dns.example/q", "[Host]",
                          "entry1.airport.example = x1.alias.example", "[Proxy]", self.LINES[0], "", "; 停用 = trojan,a,1", self.LINES[1]])
        named = [self.LINES[0].replace("台湾 05 家宽", "台湾 05 家宽·A"), self.LINES[1].replace("🇭🇰 香港 01", "🇭🇰 香港 01·A")]
        got = loon(text, "\n".join(self.LINES), text.replace("\n", "\r\n"))
        want = text.replace(self.LINES[0], named[0]).replace(self.LINES[1], named[1])
        self.assertEqual(got, [want + DONE, "\n".join(named) + DONE, want + DONE])

    def test_only_the_name_before_the_equals_sign(self):
        """2026-12-26（Loon Mac 报告 M4）：Loon 的名字在等号前面；引号里的密码带着“, tag=”，以前后缀加进了密码里。"""
        line = '台湾 05 家宽 = AnyTLS,entry1.airport.example,443,"a, tag=b",udp=true'
        self.assertEqual(loon(line), [line.replace("台湾 05 家宽", "台湾 05 家宽·A") + DONE])

    def test_never_twice(self):
        """2026-12-26（Loon Mac 报告 M2）：改好的一份又交回来，一个字都不动，也不再下载；各种格式都一样。"""
        node = "vmess://" + b64(json.dumps({"ps": "香港 01", "add": "f.example"}))
        texts = ["\n".join(self.LINES), "[Proxy]\n" + self.LINES[0], "trojan://p@b.example:443#a", node,
                 "proxies:\n  - {name: 香港 01, server: a.example}\n"]
        once = [x["made"] for x in run([{"loon": {"text": t, "type": 1, "argument": {"name": "A"}, "answer": {"status": 200, "data": CLASH}}} for t in texts])]
        self.assertTrue(all(o != t and o.endswith(DONE) for o, t in zip(once, texts)))
        again = run([{"loon": {"text": t, "type": 1, "argument": {"name": "A"}, "answer": {"status": 200, "data": CLASH}}} for t in once])
        self.assertEqual([(x["made"], x["asked"]) for x in again], [(o, []) for o in once])

    def test_the_airports_own_hosts_and_dns(self):
        """2026-12-26：Loon 从订阅里只读节点，备用机场自己写的别名、DNS 丢了，18–27 个节点连不上（韩国 5 个六轮全挂）。订阅自己没带
        [DNS]、[Host] 的，用 Clash 的身份把同一个链接再下载一次，抄成 Loon 的写法放在节点前面；只抄节点用得到的。
        链接关着的时候用上次抄到的；从来没抄到过、机场什么都没写，就只有节点。设备上存的那份不带链接。
        先照分流走，走不通再直连试一次：第一次导入时还没有节点，照分流走是连不上的。"""
        plain, named = self.LINES[0], self.LINES[0].replace("台湾 05 家宽", "台湾 05 家宽·A")

        def ask(text=plain, saved=None, first=(), **answer):
            return run([{"loon": {"text": text, "type": 1, "argument": {"name": "A"}, "answer": [*first, answer], "saved": saved or {}}}])[0]
        rows = ("[DNS]\ndoh-server = https://dns.example/q,https://own.airport-dns.example/q\n"
                "[Host]\nentry1.airport.example = x1.alias.example\n[Proxy]\n")
        got = ask(status=200, data=CLASH)
        self.assertEqual(got["made"], rows + named + DONE)
        once = {"url": "https://airport.example/sub", "timeout": 10000, "insecure": False, "headers": {"User-Agent": "clash.meta"}}
        self.assertEqual(got["asked"], [once])
        self.assertNotIn("airport.example/sub", json.dumps(got["saved"]))
        no_node_yet = ask(first=[{"error": "connection refused", "status": 0}], status=200, data=CLASH)
        self.assertEqual((no_node_yet["made"], no_node_yet["asked"]), (rows + named + DONE, [once, {**once, "node": "DIRECT"}]))
        self.assertEqual(ask("[Proxy]\n" + plain, status=200, data=CLASH)["made"], rows + "\n" + named + DONE)      # 自己带着 [Proxy] 的：不写两遍
        for closed in ({"status": 403, "data": "x"}, {"status": 200, "data": plain}, {"error": "timeout", "status": 0}):
            self.assertEqual(ask(saved=got["saved"], **closed)["made"], rows + named + DONE, closed)
            self.assertEqual(ask(**closed)["made"], named + DONE, closed)
        # 机场的 DNS：几种写法各归各的；查节点专用的（proxy-server-nameserver）先用；组名、Loon 不认得的不要
        other = CLASH[:CLASH.index("hosts:")] + "proxies:\n  - {name: a, server: a.example}\n"
        other = other.replace("dns:\n", "dns:\n  proxy-server-nameserver: [system, 'udp://192.0.2.1:53', 'https://d.example/q#选 择', 'tls://192.0.2.2', h3://d.example/q]\n")
        self.assertEqual(ask(status=200, data=other)["made"],
                         "[DNS]\ndns-server = system,192.0.2.1:53\ndoh-server = https://d.example/q\ndoh3-server = h3://d.example/q\n[Proxy]\n" + named + DONE)
        nothing = ask(saved=got["saved"], status=200, data="proxies:\n  - {name: a, server: a.example}\n")
        self.assertEqual((nothing["made"], nothing["saved"]), (named + DONE, {}))          # 换了机场、新的什么都没写：上一家的不留
        # 订阅自己带着的：不下载第二次
        for own in ("[DNS]\ndns-server = 192.0.2.9\n[Proxy]\n", "[Host]\na.example = b.example\n[Proxy]\n"):
            got = ask(own + plain, status=200, data=CLASH)
            self.assertEqual((got["made"], got["asked"]), (own + named + DONE, []))

    def test_the_name_you_typed(self):
        """名字两头的空格不要；没填的原样不动。Loon 也可以不用插件的参数，直接写在订阅那一行里（argument="name=A"，给脚本的是文字）。"""
        line = self.LINES[0]
        want = line.replace("台湾 05 家宽", "台湾 05 家宽·奶昔")
        self.assertEqual([loon(line, argument=x)[0] for x in ({"name": " 奶昔 "}, "name=奶昔", "奶昔")], [want + DONE] * 3)
        self.assertEqual([loon(line, argument=x)[0] for x in ({"name": ""}, {"name": "  "}, {}, "", None)], [line] * 5)

    def test_links(self):
        """各种节点链接，明文的和整份 Base64 的：只有名字变，地址、密码、参数都不变。"""
        plain = ["ss://YWVz@a.example:443#", "trojan://p%40w@b.example:443?sni=x#", "vless://id@c.example:443?type=ws&path=%2F#",
                 "hysteria2://pw@d.example:443/?obfs=salamander#", "hy2://pw@d.example:443#", "anytls://pw@e.example:443/?sni=x#"]
        names = ["台湾 01", "日本 08 家宽", "🇺🇸 美国 10 家宽", "香港 01 | x1.5", "新加坡 12 家宽", "韩国 01+家宽"]
        links = [a + quote(n) for a, n in zip(plain, names)]
        node = {"v": "2", "ps": "🇹🇼 台湾 05 家宽", "add": "f.example", "port": "443", "id": "x"}
        links.append("vmess://" + b64(json.dumps(node, ensure_ascii=False)))
        body = f"g.example:443:origin:aes-256-cfb:plain:{b64('pw', True)}/?obfsparam=&remarks={b64('香港 >> 02', True)}&group={b64('g', True)}"
        links.append("ssr://" + b64(body, True))
        text = "\n".join(links)
        for got in (*loon(text, b64(text), b64(text + "\n")), *(x["content"] for x in qx((text, "A"), (b64(text), "A")))):
            rows = got.split("\n")
            for a, n, row in zip(plain, names, rows):
                self.assertTrue(row.startswith(a), row)
                self.assertEqual(unquote(row[len(a):]), n + A)
            self.assertEqual(json.loads(un64(rows[6][len("vmess://"):])), {**node, "ps": node["ps"] + A})
            self.assertEqual(un64(rows[7][len("ssr://"):]), body.replace(b64("香港 >> 02", True), b64("香港 >> 02" + A, True)))

    def test_quantumult_x(self):
        """名字就是订阅的标签；没写标签的原样不动，规则、重写的订阅也不动。"""
        rows = ["shadowsocks=a.example:80, method=chacha20, password=pwd, fast-open=false, tag=台湾 05 家宽",
                "trojan=b.example:443, password=x, over-tls=true, tag = 香港 01, udp-relay=true"]
        want = "\n".join([rows[0] + "·机场A", rows[1].replace("香港 01", "香港 01·机场A")])
        text = "\n".join(rows)
        self.assertEqual(qx((text, "机场A"), (b64(text), "机场A"), (text, ""), (b64(text), " ")),
                         [{"content": x} for x in (want, want, text, b64(text))])
        self.assertEqual([qx((text, "机场A"), type=x)[0]["content"] for x in ("server", "filter", "rewrite")], [want, text, text])

    def test_clash_yaml(self):
        """有的机场同一个链接有时发 Clash 格式（2026-12-23 Mac 真机抓到：每行开头的空格被去掉，230 个节点变成 0 个）：只有节点名变，
        别的一个字都不动，缩进也在；整份 Base64 的先解开；开头带看不见的记号（BOM）的也认。Loon 读不到 hosts，别名在节点上换好。"""
        text = "\n".join(["mixed-port: 7890", "dns:", "  enable: true", "hosts:", "  entry1.airport.example: x1.alias.example", "proxies: # 节点",
                          "  - name: 台湾 05 家宽", "    type: anytls", "    server: entry1.airport.example", "    tls-opts:", "      name: 别改我",
                          "  - {name: '香港 01', type: ss, server: b.example, password: 'a, name: b'}", "proxy-groups:", "  - name: Proxy", "    type: select",
                          "    proxies:", "      - 台湾 05 家宽", "rules:", "  - MATCH,Proxy", ""])
        want = text.replace("- name: 台湾 05 家宽", '- name: "台湾 05 家宽·A"').replace("{name: '香港 01'", '{name: "香港 01·A"')
        swapped = want.replace("server: entry1.airport.example", 'server: "x1.alias.example"\n    sni: "entry1.airport.example"\n    servername: "entry1.airport.example"')
        self.assertEqual(loon(text, b64(text), "\ufeff" + text, text.replace("\n", "\r\n")), [swapped + DONE] * 4)
        first = text[text.index("proxies: #"):]                                 # 第一行就是 proxies:，前面带着 BOM
        self.assertEqual(loon("\ufeff" + first), [want[want.index("proxies: #"):] + DONE])
        self.assertEqual(qx((text, "A")), [{"content": want}])

    def test_the_whole_list_on_one_line(self):
        """2026-12-26（Loon Mac 报告 M4）：转换工具 subconverter 可以把整张节点表写在一行里，以前认不出，后缀没加上。"""
        text = "port: 1\nproxies: [{name: 香港 01, server: a.example, ws-opts: {path: /}}, {name: \"日本 02\", server: b.example}]\nrules: [a]"
        want = 'port: 1\nproxies:\n  - {name: "香港 01·A", server: a.example, ws-opts: {path: /}}\n  - {name: "日本 02·A", server: b.example}\nrules: [a]'
        self.assertEqual((loon(text), qx((text, "A"))), ([want + DONE], [{"content": want}]))

    def test_what_it_does_not_know_stays(self):
        """认不出来的一个字都不动（节点照样能用，只是没有后缀）；规则、插件这些别的资源也不动。"""
        odd = ["", "<html><body>404</body></html>", "vmess://%%%", "vmess://AAAA", "ssr://AAAA", "STATUS=剩余流量 100G", "aGVsbG8=", "ss://YWVz@a.example:443"]
        self.assertEqual(loon(*odd), odd)
        rule = "DOMAIN-SUFFIX,example.com,Claude\na = trojan,b,1"
        self.assertEqual([loon(rule, kind=k) for k in (0, 2, 3, 4, 5)], [[rule]] * 5)

    def test_names_land_in_the_same_groups(self):
        """加了后缀的名字进的组和原来一样：Loon、Quantumult X 每一条筛选都拿一批名字比（FlClash 的在 test_flclash；Stash 不改名）。"""
        import sys
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import check_icu
        names = check_icu.sample_names()[0][::7]
        rules = set()
        for rel, text in outputs().items():
            if rel.startswith("loon/loon-"):
                rules |= set(re.findall(r'^\S+ = NameRegex, FilterKey = "(.+)"$', text, re.M))
            elif rel.startswith("quantumultx/quantumultx"):
                rules |= set(re.findall(r"server-tag-regex=(.+?)(?:, img-url=\S+|, check-interval=.*)?$", text, re.M))
        self.assertGreater(len(rules), 60)
        off = []
        for rx in map(re.compile, sorted(rules)):
            off += [(n, s, rx.pattern[:60]) for n in names if not n.endswith("·无可用节点") for s in (A, "·奶昔") if bool(rx.search(n)) != bool(rx.search(n + s))]
        self.assertEqual(off[:5], [])


class Files(unittest.TestCase):
    def test_loon(self):
        """两个插件都是官方的解析器类型，只有名字里的“一”“二”不同（Loon 按地址认插件，每个有自己的参数）；版本要求只写在说明里
        （Mac 版另有一套版本号，写成最低版本可能装不了）。"""
        one, two = (outputs()[rel] for rel in backup.PLUGIN_RELS.values())
        self.assertEqual(one.replace("机场一", "机场二"), two)
        self.assertNotEqual(one, two)
        self.assertIn("#!type=parser", one.splitlines())
        self.assertIn("3.5.0", one)
        self.assertNotIn("#!loon_version", one)

    def test_configs_do_not_mention_it(self):
        """只有一个机场的人什么都不用管：各软件的配置里没有备用机场的东西（FlClash 的脚本里是三行没填的；Stash 是另外两份覆写）。"""
        for rel, text in outputs().items():
            if not rel.startswith(("backup/", "flclash/")) and not rel.endswith("-2.stoverride") and rel != "manifest.json":
                self.assertNotIn(backup.NAME, text, rel)
                self.assertNotIn("backup/", text, rel)

    def test_verify_catches(self):
        files = outputs()

        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        for rel, what, change in (
                (backup.PARSER_REL, "不读填的名字", swap("$resource.tag)", '"")')),
                (backup.PARSER_REL, "偷偷联网", swap("$done(inLoon", '$task.fetch({ url: "https://x" }); $done(inLoon')),
                (backup.PARSER_REL, "下载别的东西", swap("url: $resourceUrl", "url: other")),
                (backup.PARSER_REL, "不验证书", swap("insecure: false", "insecure: true")),
                (backup.PLUGIN_RELS["一"], "不是解析器", swap("#!type=parser\n", "")),
                (backup.PLUGIN_RELS["一"], "指到别的脚本", swap("backup-parser.js", "other.js")),
                (backup.PLUGIN_RELS["二"], "参数没交给脚本", swap(",argument=[{name}]", "")),
                (backup.PLUGIN_RELS["二"], "多一段", lambda t: t + "[Rule]\nFINAL,DIRECT\n")):
            self.assertEqual(verify.check_backup(rel, files[rel]), [], rel)
            self.assertTrue(verify.check_backup(rel, change(files[rel])), f"{rel} {what}")
            got = verify.check_outputs({rel: change(files[rel])})
            self.assertTrue(got and all(p.startswith(rel) for p in got), f"{rel} {what}：{got[:2]}")
