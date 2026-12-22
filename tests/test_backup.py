"""两个机场同时开（generator/backup.py，2026-12-22 傍晚使用者提的）：备用机场的节点名前面加“备用·”。
FlClash 的在 tests/test_flclash.py 的 TwoAirports；这里是 Loon、Quantumult X 共用的解析器、Loon 的插件、Stash 的覆写。
解析器用 node 真跑，机器上没有 node 时跳过；App 里的样子要在设备上看。节点、域名都是编的。"""
import base64
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from urllib.parse import quote, unquote

import yaml

from helpers import ROOT, outputs
from generator import backup, verify

NODE = shutil.which("node")
P = backup.PREFIX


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


def loon(*texts, kind=1):
    return run([{"loon": {"text": t, "type": kind}} for t in texts])


def qx(*pairs):
    return run([{"qx": {"content": t, "tag": tag}} for t, tag in pairs])


@unittest.skipUnless(NODE, "这台机器上没有 node，解析器没有真跑")
class Parser(unittest.TestCase):
    LINES = ['台湾 05 家宽 = AnyTLS,entry1.airport.example,443,"pass=word,1",udp=true,sni=a.example',
             "🇭🇰 香港 01=shadowsocks,entry2.airport.example,8388,aes-128-gcm,\"x\""]

    def test_loon_sections(self):
        """分段的订阅只改 [Proxy] 里的节点：机场给节点用的 [DNS]、[Host] 一个字都不动，注释、空行也不动。"""
        text = "\n".join(["# 说明 = 不是节点", "[DNS]", "doh-server = https://doh.airport-dns.example/q", "[Host]",
                          "entry1.airport.example = x1.alias.example", "[Proxy]", self.LINES[0], "", "; 停用 = trojan,a,1", self.LINES[1]])
        got = loon(text, "\n".join(self.LINES), text.replace("\n", "\r\n"))
        want = text.replace(self.LINES[0], P + self.LINES[0]).replace(self.LINES[1], P + self.LINES[1])
        self.assertEqual(got, [want, "\n".join(P + x for x in self.LINES), want])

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
        for got in (*loon(text, b64(text), b64(text + "\n")), *(x["content"] for x in qx((text, "备用机场"), (b64(text), "备用机场")))):
            rows = got.split("\n")
            for a, n, row in zip(plain, names, rows):
                self.assertTrue(row.startswith(a), row)
                self.assertEqual(unquote(row[len(a):]), P + n)
            self.assertEqual(json.loads(un64(rows[6][len("vmess://"):])), {**node, "ps": P + node["ps"]})
            self.assertEqual(un64(rows[7][len("ssr://"):]), body.replace(b64("香港 >> 02", True), b64(P + "香港 >> 02", True)))

    def test_quantumult_x(self):
        """只改标签以“备用”开头的订阅；主机场的订阅原样交回去。"""
        rows = ["shadowsocks=a.example:80, method=chacha20, password=pwd, fast-open=false, tag=台湾 05 家宽",
                "trojan=b.example:443, password=x, over-tls=true, tag = 香港 01, udp-relay=true"]
        want = [rows[0].replace("tag=", "tag=" + P), rows[1].replace("tag = ", "tag = " + P)]
        text = "\n".join(rows)
        got = qx((text, "备用机场"), (b64(text), "备用2"), (text, "订阅1"), (b64(text), "订阅1"), (text, ""))
        self.assertEqual(got, [{"content": x} for x in ("\n".join(want), "\n".join(want), text, b64(text), text)])

    def test_what_it_does_not_know_stays(self):
        """认不出来的一个字都不动（节点照样能用，只是没有前缀）；规则、插件这些别的资源也不动。"""
        odd = ["", "<html><body>404</body></html>", "vmess://%%%", "ssr://AAAA", "STATUS=剩余流量 100G", "aGVsbG8=", "ss://YWVz@a.example:443"]
        self.assertEqual(loon(*odd), odd)
        rule = "DOMAIN-SUFFIX,example.com,Claude\na = trojan,b,1"
        self.assertEqual([loon(rule, kind=k) for k in (0, 2, 3, 4, 5)], [[rule]] * 5)

    def test_names_land_in_the_same_groups(self):
        """加了前缀的名字进的组和原来一样：Loon、Quantumult X、Stash 每一条筛选都拿一批名字比。"""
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
            elif rel.startswith("stash/") and rel.endswith(".stoverride"):
                rules |= {g["filter"] for g in yaml.safe_load(text).get("proxy-groups") or [] if "filter" in g}
        self.assertGreater(len(rules), 60)
        off = []
        for rx in map(re.compile, sorted(rules)):
            off += [(n, rx.pattern[:60]) for n in names if not n.endswith("·无可用节点") and bool(rx.search(n)) != bool(rx.search(P + n))]
        self.assertEqual(off[:5], [])


class Files(unittest.TestCase):
    def test_loon(self):
        """插件是官方的解析器类型；版本要求只写在说明里（Mac 版另有一套版本号，写成最低版本可能装不了）。"""
        t = outputs()[backup.PLUGIN_REL]
        self.assertIn("#!type=parser", t.splitlines())
        self.assertIn("3.5.0", t)
        self.assertNotIn("#!loon_version", t)

    def test_configs_do_not_mention_it(self):
        """只有一个机场的人什么都不用管：各软件的配置里没有备用机场的东西（FlClash 的脚本里是一行空的链接）。"""
        for rel, text in outputs().items():
            if not rel.startswith(("backup/", "flclash/")) and rel != "manifest.json":
                self.assertNotIn(backup.NAME, text, rel)
                self.assertNotIn("backup/", text, rel)

    def test_stash_order(self):
        """照文档“组装与过滤顺序”（配置里的节点在前，远程代理集在后）：每个收节点的组都带上备用机场，主机场的排在前面。"""
        from test_stash import OnAirport, merge
        extra = yaml.safe_load(outputs()[backup.STASH_REL])
        for rel in OnAirport.FILES:
            c = merge(merge(OnAirport.AIRPORT, yaml.safe_load(outputs()[rel]), OnAirport.MARKS), extra, set())
            self.assertEqual(list(c["proxy-providers"]), [backup.NAME], rel)
            self.assertEqual(c["proxies"][-len(OnAirport.NAMES):], OnAirport.AIRPORT["proxies"], rel)
            pools = [g for g in c["proxy-groups"] if "filter" in g]
            self.assertTrue(pools and all(g.get("include-all") is True and "use" not in g for g in pools), rel)

    def test_verify_catches(self):
        files = outputs()

        def swap(a, b):
            def change(t):
                self.assertIn(a, t)
                return t.replace(a, b, 1)
            return change
        for rel, what, change in (
                (backup.PARSER_REL, "前缀不对", swap('PREFIX = "备用·"', 'PREFIX = ""')),
                (backup.PARSER_REL, "偷偷联网", swap("$done(inLoon", '$task.fetch({ url: "https://x" }); $done(inLoon')),
                (backup.PLUGIN_REL, "不是解析器", swap("#!type=parser\n", "")),
                (backup.PLUGIN_REL, "指到别的脚本", swap("backup-parser.js", "other.js")),
                (backup.PLUGIN_REL, "多一段", lambda t: t + "[Rule]\nFINAL,DIRECT\n"),
                (backup.STASH_REL, "公开的覆写里带着链接", swap("'${args.backup_url}'", "https://x/sub")),
                (backup.STASH_REL, "参数有默认值", swap("    required: true\n", "    required: true\n    default: https://x/sub\n")),
                (backup.STASH_REL, "多改一段", lambda t: t + "rules: []\n")):
            self.assertEqual(verify.check_backup(rel, files[rel]), [], rel)
            self.assertTrue(verify.check_backup(rel, change(files[rel])), f"{rel} {what}")
            got = verify.check_outputs({rel: change(files[rel])})
            self.assertTrue(got and all(p.startswith(rel) for p in got), f"{rel} {what}：{got[:2]}")
