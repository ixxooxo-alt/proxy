"""2026-12-22 使用者定的“Claude 组是第一目标”（docs/00 最后几节、docs/06“2026-12-22 你定下的事项”）。
每个软件、每一版都查，不从生成器的模型取期望，期望在这里单独写死：
  1. Claude 组的选项和先后：新加坡（默认）、台湾、日本、美国、韩国；家宽版是同样顺序的五个家宽组。没有直连、香港、国外默认、其他地区；
  2. 从 Claude 组一路往下，碰不到直连、拒绝、香港、其他地区、国外默认；
  3. 程序自己直接连别的 DNS 服务器的 53 端口：拒绝（docs/06 第 37 项），局域网里的 DNS 服务器除外；
  4. Claude 的程序发出的连接，不管去哪里都进 Claude 组（局域网、53 端口除外）；
  5. 简易版：某个地区一个节点都没有时，这个地区的组里还剩一个连不上的占位节点，不是空组；
  6. 家宽版：每个自动换的组都有别的组用到，没有组用到的不写出来；
  7. IPv6 不绕过代理：Loon 的虚拟网卡在有 IPv6 的网络里也配 IPv6 地址，直接连 IPv6 地址的才进得了 Loon。
哪个软件做到哪一步，看各个类里列的文件。Loon、Stash、Quantumult X 没有能在这里运行的内核，用的是 tests/emulate.py 的模拟器；
mihomo 的规则另在官方内核和 FlClash 自带的内核上跑过（handoff/notes/r23_design/claude-first-2026-12-22/proc_rules.py，用的是同一张表）。"""
import re
import unittest

import yaml

from helpers import CLIENT_FILES, emulate, family, load_yaml, model_and_plan, outputs, parsed, text

REGIONS = ["新加坡", "台湾", "日本", "美国", "韩国"]                 # 使用者 2026-12-22 给的先后，第一个是默认
HOMES = [r + "家宽" for r in REGIONS]
NEVER = {"DIRECT", "REJECT", "国内直连", "香港", "其他地区", "国外默认"}
SEVEN = ["香港", "日本", "韩国", "台湾", "新加坡", "美国", "其他地区"]
SUFFIX = "·无可用节点"

LOON = ["loon/loon.conf", "loon/loon-strict.conf", "loon/loon-simple.conf", "loon/loon-simple-strict.conf", "loon/loon-jiakuan.conf"]
LOON_SIMPLE = ["loon/loon-simple.conf", "loon/loon-simple-strict.conf"]
LOON_HOME = "loon/loon-jiakuan.conf"
STASH = ["stash/stash.yaml", "stash/stash-strict.yaml", "stash/stash-simple.yaml", "stash/stash-simple-strict.yaml", "stash/stash-jiakuan.yaml"]
STASH_HOME = "stash/stash-jiakuan.yaml"
QX_HOME = "quantumultx/quantumultx-jiakuan.conf"
MIHOMO = ["mihomo/mihomo-core.yaml", "mihomo/mihomo-profile.yaml", "mihomo/mihomo-simple-core.yaml", "mihomo/mihomo-simple-profile.yaml",
          "mihomo/mihomo-jiakuan-profile.yaml"]
MIHOMO_SIMPLE = MIHOMO[2:4]
MIHOMO_HOME = MIHOMO[4]


def section(t: str, name: str) -> list:
    """[name] 一节里的行（不要注释和空行）。"""
    out, on = [], False
    for raw in t.splitlines():
        line = raw.strip()
        if line.startswith("[") and line.endswith("]"):
            on = line == f"[{name}]"
        elif on and line and not line.startswith("#"):
            out.append(line)
    return out


def loon_groups(t: str) -> dict:
    """{组名: (类型, [成员])}，成员不含带等号的参数。"""
    out = {}
    for line in section(t, "Proxy Group"):
        name, rest = [x.strip() for x in line.split("=", 1)]
        items = [x.strip() for x in rest.split(",")]
        out[name] = (items[0], [x for x in items[1:] if "=" not in x])
    return out


def loon_filters(t: str) -> dict:
    return {k.strip(): re.fullmatch(r'NameRegex,\s*FilterKey\s*=\s*"(.*)"', v.strip()).group(1)
            for k, v in (line.split("=", 1) for line in section(t, "Remote Filter"))}


def reach(graph: dict, start: str) -> set:
    seen, todo = set(), [start]
    while todo:
        x = todo.pop()
        for y in graph.get(x, []):
            if y not in seen:
                seen.add(y)
                todo.append(y)
    return seen


class ClaudeOptions(unittest.TestCase):
    """第 1 条：每一份配置里 Claude 组有哪几项、先后、默认。"""

    def members(self, client: str) -> list:
        conf, fam = parsed(client), family(client)
        if fam in ("mihomo", "stash"):
            return next(g for g in conf["proxy-groups"] if g["name"] == "Claude")["proxies"]
        if fam == "singbox":
            return next(o for o in conf["outbounds"] if o["tag"] == "Claude")["outbounds"]
        if fam == "loon":
            return loon_groups(text(client))["Claude"][1]
        line = next(x for x in section(text(client), "policy") if x.split("=", 1)[1].split(",")[0].strip() == "Claude")
        return [x.strip() for x in line.split("=", 1)[1].split(",")[1:] if "=" not in x]

    def test_every_client(self):
        for client in CLIENT_FILES:
            with self.subTest(client):
                self.assertEqual(self.members(client), REGIONS)

    def test_home_edition(self):
        files = outputs()
        self.assertEqual(loon_groups(files[LOON_HOME])["Claude"], ("select", HOMES))
        for rel in (STASH_HOME, "mihomo/mihomo-jiakuan-profile.yaml"):
            with self.subTest(rel):
                g = next(g for g in yaml.safe_load(files[rel])["proxy-groups"] if g["name"] == "Claude")
                self.assertEqual((g["type"], g["proxies"]), ("select", HOMES))
        line = next(x for x in section(files[QX_HOME], "policy") if x.startswith("static=Claude"))
        self.assertEqual([x.strip() for x in line.split("=", 1)[1].split(",")[1:] if "=" not in x], HOMES)

    def test_source_refuses_anything_else(self):
        """规则源里把不该有的一项加回 Claude 组，读进来就报错，不等到写盘。"""
        import copy
        import dataclasses
        from generator import home as home_mod
        from generator.model import SourceError, validate
        m, _ = model_and_plan()
        for extra in sorted(NEVER - {"REJECT"}):
            with self.subTest(extra=extra):
                groups = [dataclasses.replace(g, options=list(g.options) + [extra]) if g.name == "Claude" else g for g in m.groups]
                with self.assertRaisesRegex(SourceError, "Claude 组不能有"):
                    validate(dataclasses.replace(m, groups=groups))
        for extra in ("国外默认", "其他地区", "台湾", "台湾·手动", "香港", "国内直连", "DIRECT"):
            with self.subTest(home=extra):
                h = copy.deepcopy(m.home)
                h["groups"]["Claude"]["members"].append(extra)
                with self.assertRaisesRegex(SourceError, "Claude 只能选家宽组"):
                    home_mod.derive(dataclasses.replace(m, home=h))


class LoonFrontRules(unittest.TestCase):
    """第 3、4 条，Loon（标准版、严格版、简易版、家宽版都写）：紧跟在局域网规则后面、别的规则前面。"""
    PORT = "DEST-PORT,53,REJECT"
    PROCESS = ["PROCESS-NAME,claude*,Claude", "PROCESS-NAME,/*/Claude.app/*,Claude",
               "PROCESS-NAME,/*/.local/share/claude/versions/*,Claude"]

    def test_position(self):
        files = outputs()
        for rel in LOON:
            with self.subTest(rel):
                rules = section(files[rel], "Rule")
                self.assertIn(self.PORT, rules)
                i = rules.index(self.PORT)
                self.assertEqual(rules[i:i + 4], [self.PORT] + self.PROCESS)
                # 前面只有固定直连的局域网、系统联网检测；局域网里的 DNS 服务器（路由器）因此不受影响
                self.assertTrue(i and all(r.split(",")[2] == "DIRECT" for r in rules[:i]))
                for need in ("IP-CIDR,192.168.0.0/16,DIRECT,no-resolve", "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
                             "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve"):
                    self.assertIn(need, rules[:i])
                # 只写这四条，别处没有第二份
                kinds = [r for r in rules if r.split(",")[0] in ("DEST-PORT", "SRC-PORT", "PROCESS-NAME")]
                self.assertEqual(kinds, [self.PORT] + self.PROCESS)

    def test_what_they_catch(self):
        conf = emulate.parse_loon(outputs()[LOON_HOME])
        fx = emulate.Fixtures(load_yaml("fixtures.yaml"))
        conn = emulate.Conn
        cases = [
            # (说明, 连接, 该去哪)
            ("别的程序直接问国内 DNS", conn(ip="223.5.5.5", port=53), "REJECT"),
            ("别的程序直接问国外 DNS", conn(ip="8.8.8.8", port=53), "REJECT"),
            ("问路由器", conn(ip="192.168.1.1", port=53), "DIRECT"),
            ("Claude 的程序自己问 DNS", conn(ip="223.5.5.5", port=53, process="/usr/local/bin/claude"), "REJECT"),
            ("Claude Code（官方安装器装的）", conn(host="example.org", port=443, process="/Users/a/.local/share/claude/versions/2.1.0"), "Claude"),
            ("Claude Code（npm 装的）", conn(host="registry.npmjs.org", port=443, process="/usr/local/lib/node_modules/x/claude.exe"), "Claude"),
            ("Claude 桌面版的小程序", conn(host="www.baidu.com", port=443,
                                          process="/Applications/Claude.app/Contents/Frameworks/Claude Helper.app/Contents/MacOS/Claude Helper"), "Claude"),
            ("Claude 的程序访问局域网", conn(ip="192.168.1.9", port=8080, process="/usr/local/bin/claude"), "DIRECT"),
            ("别的程序，名字里只是带 claude", conn(host="www.baidu.com", port=443, process="/usr/local/bin/myclaude"), "DIRECT"),
            ("别的程序，在名叫 claude 的目录里", conn(host="www.baidu.com", port=443, process="/Users/a/claude/run"), "DIRECT"),
            ("浏览器打开 claude.ai", conn(host="claude.ai", port=443, process="/Applications/Safari.app/Contents/MacOS/Safari"), "Claude"),
        ]
        for what, c, want in cases:
            with self.subTest(what):
                self.assertEqual(emulate.loon_route(conf, c, fx), want)
        # iPhone 忽略进程规则：同样的连接按域名走
        phone = conn(host="www.baidu.com", port=443, process=None)
        self.assertEqual(emulate.loon_route(conf, phone, fx), "DIRECT")


    def test_checked_before_writing(self):
        """写盘前检查（generator/verify.py）：这几条少了、换了位置、改了去向，都不写出来。只在内存里改。"""
        from generator import verify
        t = outputs()["loon/loon.conf"]
        self.assertEqual(verify.check_loon(t), [])
        nl = "\n"
        lan, last = "IP-CIDR,192.168.0.0/16,DIRECT,no-resolve" + nl, self.PROCESS[-1] + nl
        bad = {
            "没有拦 53 端口": (t.replace(self.PORT + nl, ""), "应正好是"),
            "没有 Claude 桌面版那条": (t.replace(self.PROCESS[1] + nl, ""), "应正好是"),
            "Claude 的程序交给了别的组": (t.replace(self.PROCESS[0], "PROCESS-NAME,claude*,国外默认"), "应正好是"),
            "拦成了直连": (t.replace(self.PORT, "DEST-PORT,53,DIRECT"), "应正好是"),
            "别处又写了一条": (t.replace("FINAL,国外默认", "DEST-PORT,853,REJECT\nFINAL,国外默认"), "应正好是"),
            "进程规则排在拦 53 端口前面": (t.replace(last, "").replace(self.PORT + nl, last + self.PORT + nl), "应正好是"),
            "没有挨在一起": (t.replace(self.PORT + nl, self.PORT + nl + "DOMAIN,a.example,DIRECT" + nl), "没有挨在一起"),
            "局域网排到了后面": (t.replace(lan, "").replace(last, last + lan), "要排在拦 53 端口的规则前面"),
            "前面混进了别的去向": (t.replace(lan, lan + "DOMAIN-SUFFIX,example.net,国外默认" + nl), "前面只该有固定直连的局域网规则"),
        }
        for what, (changed, want) in bad.items():
            with self.subTest(what):
                self.assertNotEqual(changed, t)
                got = verify.check_loon(changed)
                self.assertTrue(any(want in p for p in got), f"没报“{want}”，报的是 {got}")


class StashFrontRules(unittest.TestCase):
    """第 3、4 条，Stash 五份都写。第 4 条只在 Mac 上起作用（2026-12-24 加的）：iPhone、iPad 上的 Stash 忽略按程序的规则（官方“规则类型”页）。"""
    PORT = "DST-PORT,53,REJECT"
    PROCESS = ["PROCESS-NAME,claude*,Claude", "PROCESS-NAME,/Applications/Claude.app/,Claude"]

    def test_position(self):
        files = outputs()
        for rel in STASH:
            with self.subTest(rel):
                conf = yaml.safe_load(files[rel])
                rules = conf["rules"]
                self.assertIn(self.PORT, rules)
                i = rules.index(self.PORT)
                self.assertTrue(i and all(r.split(",")[2] == "DIRECT" for r in rules[:i]))
                for need in ("IP-CIDR,192.168.0.0/16,DIRECT,no-resolve", "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
                             "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve"):
                    self.assertIn(need, rules[:i])
                self.assertEqual(rules[i:i + 3], [self.PORT] + self.PROCESS)
                kinds = [r for r in rules if r.split(",")[0] in ("DST-PORT", "SRC-PORT", "PROCESS-NAME", "PROCESS-PATH")]
                self.assertEqual(kinds, [self.PORT] + self.PROCESS)
                # Stash 自己的 DNS 查询不按规则走，不会被这一条拦（查节点域名用的就是普通 DNS、53 端口）
                self.assertIs(conf["dns"]["follow-rule"], False)

    def test_what_it_catches(self):
        conn, fx = emulate.Conn, emulate.Fixtures(load_yaml("fixtures.yaml"))
        for rel in STASH:
            conf = emulate.parse_stash(outputs()[rel])
            for what, c, want in (
                    ("别的 App 直接问国内 DNS", conn(ip="223.5.5.5", port=53), "REJECT"),
                    ("别的 App 直接问国外 DNS", conn(ip="8.8.8.8", port=53), "REJECT"),
                    ("写域名问 DNS", conn(host="dns.google", port=53), "REJECT"),
                    ("问路由器", conn(ip="192.168.1.1", port=53), "DIRECT"),
                    ("同一个地址的别的端口", conn(ip="223.5.5.5", port=443), "国内直连"),
                    ("打开 claude.ai", conn(host="claude.ai", port=443), "Claude"),
                    ("Mac 上的 Claude Code 去别的网站", conn(host="www.baidu.com", process="/opt/homebrew/bin/claude"), "Claude"),
                    ("npm 装的", conn(host="www.baidu.com", process="/usr/local/lib/node_modules/x/claude.exe"), "Claude"),
                    ("桌面版里的小程序", conn(host="www.baidu.com", process="/Applications/Claude.app/Contents/Frameworks/x/crashpad"), "Claude"),
                    ("Claude 的程序问路由器", conn(ip="192.168.1.1", port=53, process="/opt/homebrew/bin/claude"), "DIRECT"),
                    ("Claude 的程序自己问国内 DNS", conn(ip="223.5.5.5", port=53, process="/opt/homebrew/bin/claude"), "REJECT"),
                    ("别的程序", conn(host="www.baidu.com", process="/Applications/Safari.app/Contents/MacOS/Safari"), "国内直连"),
                    ("iPhone 上不知道是哪个程序", conn(host="www.baidu.com"), "国内直连")):
                with self.subTest(rel=rel, what=what):
                    self.assertEqual(emulate.stash_route(conf, c, fx), want)

    def test_checked_before_writing(self):
        from generator import verify
        t = outputs()["stash/stash.yaml"]
        self.assertEqual(verify.check_stash(t), [])
        port, lan = f"  - {self.PORT}\n", "  - IP-CIDR,192.168.0.0/16,DIRECT,no-resolve\n"
        cli = f"  - {self.PROCESS[0]}\n"
        self.assertEqual((t.count(port), t.count(lan), t.count(cli)), (1, 1, 1))
        bad = {
            "没有按程序分流": (t.replace(cli, ""), "应正好是"),
            "Claude 的程序交给了别的组": (t.replace(cli, cli.replace(",Claude", ",国外默认")), "应正好是"),
            "没有拦 53 端口": (t.replace(port, ""), "应正好是"),
            "拦成了直连": (t.replace(port, "  - DST-PORT,53,DIRECT\n"), "应正好是"),
            "写了两条": (t.replace(port, port + "  - DST-PORT,853,REJECT\n"), "应正好是"),
            "局域网排到了后面": (t.replace(lan, "").replace(port, port + lan), "要排在拦 53 端口的规则前面"),
            "前面混进了别的去向": (t.replace(lan, lan + "  - DOMAIN-SUFFIX,example.net,国外默认\n"), "前面只该有固定直连的局域网规则"),
            "Stash 自己的 DNS 查询也走规则": (t.replace("follow-rule: false", "follow-rule: true"), "dns.follow-rule 应写明 false"),
        }
        for what, (changed, want) in bad.items():
            with self.subTest(what):
                self.assertNotEqual(changed, t)
                got = verify.check_stash(changed)
                self.assertTrue(any(want in p for p in got), f"没报“{want}”，报的是 {got}")


class MihomoFrontRules(unittest.TestCase):
    """第 3、4 条，mihomo（FlClash 等）五份都写：紧跟在局域网规则后面、别的规则前面。交给 Claude 组的每条后面跟着自己的 UDP 拒绝规则
    （选中的节点不能转发 UDP 时拒绝，不从别的组出去、不直连）。"""
    PORT = "DST-PORT,53,REJECT"
    PROCESS = [r"PROCESS-NAME-REGEX,^claude", "PROCESS-NAME,com.anthropic.claude", r"PROCESS-PATH-REGEX,/\.local/share/claude/versions/",
               r"PROCESS-PATH-REGEX,/Claude\.app/", r"PROCESS-PATH-REGEX,\\WindowsApps\\Claude_", r"PROCESS-PATH-REGEX,\\Packages\\Claude_"]
    BLOCK = [PORT] + [x for p in PROCESS for x in (p + ",Claude", f"AND,((NETWORK,UDP),({p})),REJECT")]

    def test_position(self):
        files = outputs()
        for rel in MIHOMO:
            with self.subTest(rel):
                conf = yaml.safe_load(files[rel])
                rules = conf["rules"]
                self.assertIn(self.PORT, rules)
                i = rules.index(self.PORT)
                self.assertEqual(rules[i:i + len(self.BLOCK)], self.BLOCK)
                self.assertTrue(i and all(r.split(",")[2] == "DIRECT" for r in rules[:i]))
                for need in ("IP-CIDR,192.168.0.0/16,DIRECT,no-resolve", "IP-CIDR,10.0.0.0/8,DIRECT,no-resolve",
                             "IP-CIDR,127.0.0.0/8,DIRECT,no-resolve"):
                    self.assertIn(need, rules[:i])
                kinds = [r for r in rules if "PROCESS-" in r or "-PORT," in r]
                self.assertEqual(kinds, self.BLOCK)
                # 不查是哪个程序的话，上面几条都不起作用
                self.assertEqual(conf["find-process-mode"], "strict")

    def test_strict_route(self):
        """Windows 上系统会同时问几块网卡的 DNS，TUN 的“严格路由”让发往别的网卡的 53 端口出不去。客户端托管版只写这一项，
        别的由 App 定（FlClash 0.9.6 保留配置里的这一项）；内核通用版本来就写全了。"""
        files = outputs()
        for rel in MIHOMO:
            with self.subTest(rel):
                tun = yaml.safe_load(files[rel]).get("tun") or {}
                self.assertIs(tun.get("strict-route"), True)
                self.assertEqual(set(tun) == {"strict-route"}, "-profile" in rel)

    def test_what_they_catch(self):
        """和 proc_rules.py 同一张表，另加端口、局域网、浏览器。"""
        conn, fx = emulate.Conn, emulate.Fixtures(load_yaml("fixtures.yaml"))
        apps = "C:\\Program Files\\WindowsApps\\"
        for rel in (MIHOMO_SIMPLE[1], MIHOMO_HOME):
            conf = emulate.parse_mihomo(outputs()[rel])

            def site(process, host="www.baidu.com"):
                return conn(host=host, port=443, process=process)
            cases = [
                ("别的程序直接问国内 DNS", conn(ip="223.5.5.5", port=53), "REJECT"),
                ("别的程序直接问国外 DNS", conn(ip="8.8.8.8", port=53), "REJECT"),
                ("问路由器", conn(ip="192.168.1.1", port=53), "DIRECT"),
                ("Claude 的程序自己问 DNS", conn(ip="223.5.5.5", port=53, process="/usr/local/bin/claude"), "REJECT"),
                ("Claude 的程序访问局域网", conn(ip="192.168.1.9", port=8080, process="/usr/local/bin/claude"), "DIRECT"),
                ("Homebrew、VS Code：claude", site("/opt/homebrew/Caskroom/claude-code/2.1.354/claude"), "Claude"),
                ("npm 装的", site("/usr/lib/node_modules/@anthropic-ai/claude-code/bin/claude.exe"), "Claude"),
                ("Mac 官方安装器", site("/Users/me/.local/share/claude/versions/2.1.354"), "Claude"),
                ("Mac 桌面版主程序", site("/Applications/Claude.app/Contents/MacOS/Claude"), "Claude"),
                ("Mac 桌面版别的小程序", site("/Applications/Claude.app/Contents/Helpers/disclaimer"), "Claude"),
                ("Windows 命令行", site("C:\\Users\\me\\.local\\bin\\claude.exe"), "Claude"),
                ("Windows 桌面版", site(apps + "Claude_1.7196.1.0_x64__pzs8sxrjxfjjc\\app\\Claude.exe"), "Claude"),
                ("Windows 桌面版别的程序", site(apps + "Claude_1.7196.1.0_x64__pzs8sxrjxfjjc\\app\\cowork-svc.exe"), "Claude"),
                ("安卓版", site("com.anthropic.claude"), "Claude"),
                ("安卓上别的应用", site("com.android.chrome"), "国内直连"),
                ("名字只是带 claude", site("/usr/local/bin/myclaude"), "国内直连"),
                ("在名叫 claude 的目录里", site("/home/claude/bin/tool"), "国内直连"),
                ("Windows 桌面版自己下载的程序", site("C:\\Users\\a\\AppData\\Local\\Packages\\Claude_pzs8sxrjxfjjc\\LocalCache\\Roaming\\x\\helper.exe"), "Claude"),
                ("Windows 上别的商店程序的数据", site("C:\\Users\\a\\AppData\\Local\\Packages\\NotClaude_abc\\x\\helper.exe"), "国内直连"),
                ("Windows 上别的商店程序", site(apps + "NotClaude_1.0_x64__abc\\app\\other.exe"), "国内直连"),
                ("不知道是哪个程序", site(None), "国内直连"),
                ("浏览器打开 claude.ai", site("/Applications/Safari.app/Contents/MacOS/Safari", "claude.ai"), "Claude"),
            ]
            for what, c, want in cases:
                with self.subTest(rel=rel, what=what):
                    self.assertEqual(emulate.mihomo_route(conf, c, fx), want)

    def test_checked_before_writing(self):
        """写盘前检查：这几条少了、换了位置、改了去向，不查程序，严格路由没写或多写了别的，都不写出来。只在内存里改。"""
        from generator import verify
        t = outputs()["mihomo/mihomo-profile.yaml"]
        self.assertEqual(verify.check_mihomo(t), [])
        port, lan = f"  - {self.PORT}\n", "  - IP-CIDR,192.168.0.0/16,DIRECT,no-resolve\n"
        app = "".join(f"  - {x}\n" for x in self.BLOCK[-4:-2])                 # Mac 桌面版那条和它的 UDP 拒绝规则
        tun, mode = "tun:\n  strict-route: true\n", "find-process-mode: strict\n"
        self.assertEqual([t.count(x) for x in (port, lan, app, tun, mode)], [1] * 5)
        bad = {
            "没有拦 53 端口": (t.replace(port, ""), "应正好是"),
            "拦成了直连": (t.replace(port, "  - DST-PORT,53,DIRECT\n"), "应正好是"),
            "没有 Mac 桌面版那条": (t.replace(app, ""), "应正好是"),
            "Claude 的程序交给了别的组": (t.replace("^claude,Claude", "^claude,国外默认"), "应正好是"),
            "别处又写了一条": (t.replace("  - MATCH,国外默认\n", "  - DST-PORT,853,REJECT\n  - MATCH,国外默认\n"), "应正好是"),
            "没有挨在一起": (t.replace(app, "  - DOMAIN,a.example,DIRECT\n" + app), "没有挨在一起"),
            "局域网排到了后面": (t.replace(lan, "").replace(app, app + lan), "要排在拦 53 端口的规则前面"),
            "前面混进了别的去向": (t.replace(lan, lan + "  - DOMAIN-SUFFIX,example.net,DIRECT\n  - DOMAIN,b.example,REJECT\n"),
                          "前面只该有固定直连的局域网规则"),
            "不查是哪个程序": (t.replace(mode, "find-process-mode: off\n"), "find-process-mode"),
            "没写严格路由": (t.replace(tun, ""), "tun.strict-route"),
            "严格路由关着": (t.replace(tun, "tun:\n  strict-route: false\n"), "tun.strict-route"),
            "客户端托管版多写了别的": (t.replace(tun, tun + "  enable: true\n"), "tun 只该写 strict-route"),
        }
        for what, (changed, want) in bad.items():
            with self.subTest(what):
                self.assertNotEqual(changed, t)
                got = verify.check_mihomo(changed)
                self.assertTrue(any(want in p for p in got), f"没报“{want}”，报的是 {got}")


class LoonIPv6(unittest.TestCase):
    """第一目标第 4 条“IPv6 不泄露”。第三轮真机：没写 ipv6-vif 时，Mac 的界面显示“TUN IPv6 配置 关闭”。"""

    def test_written_and_checked(self):
        from generator import verify
        for rel in LOON:
            with self.subTest(client=rel):
                general = section(outputs()[rel], "General")
                self.assertEqual([x for x in general if x.startswith(("ip-mode", "ipv6-vif"))], ["ip-mode = v4-only", "ipv6-vif = auto"])
        t = outputs()["loon/loon.conf"]
        line = "\nipv6-vif = auto\n"
        self.assertEqual(t.count(line), 1)
        for name, new in (("没写", "\n"), ("写成 off", "\nipv6-vif = off\n"), ("写了两行", line + "ipv6-vif = off\n")):
            with self.subTest(case=name):
                self.assertTrue(any("ipv6-vif" in p for p in verify.check_loon(t.replace(line, new, 1))), name)


class LoonPort53(unittest.TestCase):
    """第一目标第 3 条：程序不用系统的 DNS、自己问别的服务器时，发往任何服务器 53 端口的 UDP 查询都由 Loon 接管（官方写法 *:53）；
    以前只写了四个地址。没接管到的由 LoonFrontRules 里查的那条规则拒绝。"""

    def test_dns_queries_of_apps_are_taken_over(self):
        for rel in LOON:
            self.assertEqual([x for x in section(outputs()[rel], "General") if x.startswith("hijack-dns")], ["hijack-dns = *:53"], rel)


class FrontRulesSource(unittest.TestCase):
    """project.yaml 的 front_rules 写错时，读规则源就报错。"""

    def test_bad_settings(self):
        import copy
        import dataclasses
        from generator.model import SourceError, _check_front_rules, validate
        m, _ = model_and_plan()
        good = m.project["front_rules"]
        self.assertEqual(_check_front_rules(good), [])
        rule = {"type": "PROCESS-NAME", "value": "claude*", "note": "x"}

        def loon(*items):
            return {"process": {**good["process"], "loon": list(items)}}

        def mihomo(value):
            return {"process": {**good["process"], "mihomo": [{"type": "PROCESS-NAME-REGEX", "value": value, "note": "x"}]}}
        for what, change, want in (
                ("整节没有", None, "缺少 front_rules"),
                ("多一项", {"udp": 1}, "udp"),
                ("端口写成文字", {"plain_dns_port": "53"}, "plain_dns_port"),
                ("端口是 0", {"plain_dns_port": 0}, "plain_dns_port"),
                ("端口是 True", {"plain_dns_port": True}, "plain_dns_port"),
                ("没有 Loon 的", {"process": {}}, "各写一份"),
                ("Loon 的是空的", loon(), "非空的列表"),
                ("类型不认识", loon({**rule, "type": "PROCESS-PATH"}), "type 只能是"),
                ("表达式有空格", loon({**rule, "value": "Claude Helper*"}), "不含空白"),
                ("表达式有逗号", loon({**rule, "value": "claude,DIRECT"}), "不含空白"),
                ("少写说明", loon({"type": "PROCESS-NAME", "value": "claude*"}), "type、value、note"),
                ("重复", loon(rule, rule), "重复"),
                ("mihomo 的正则写错", mihomo("claude["), "正则写错了"),
                ("mihomo 的正则谁都匹配", mihomo("claude|"), "会匹配任何程序")):
            with self.subTest(what):
                got = _check_front_rules(None if change is None else {**good, **change})
                self.assertTrue(any(want in e for e in got), got)
        missing = {k: v for k, v in good.items() if k != "process_group"}
        self.assertTrue(any("缺少 process_group" in e for e in _check_front_rules(missing)))
        project = copy.deepcopy(m.project)
        project["front_rules"]["process_group"] = "没有这个组"
        with self.assertRaisesRegex(SourceError, "process_group"):
            validate(dataclasses.replace(m, project=project))


class LoonSimplePlaceholders(unittest.TestCase):
    """第 5 条，Loon 简易版（标准版、严格版）。"""

    def test_dead_nodes(self):
        files = outputs()
        for rel in LOON_SIMPLE:
            with self.subTest(rel):
                self.assertEqual(section(files[rel], "Proxy"), [f"{r}{SUFFIX} = HTTP,127.0.0.1,1" for r in SEVEN])
        for rel in ("loon/loon.conf", "loon/loon-strict.conf"):          # 完整版没改
            self.assertEqual(section(files[rel], "Proxy"), [])

    def test_groups_end_with_their_own(self):
        """六个地区、其他地区、PayPal·美国固定：先是节点筛选，最后是本地区的占位；“没点过时用排第一的”，所以平时默认仍是真节点。"""
        files = outputs()
        for rel in LOON_SIMPLE:
            groups, names = loon_groups(files[rel]), {r: r for r in SEVEN}
            names["PayPal·美国固定"] = "美国"
            for g, region in names.items():
                with self.subTest(rel=rel, group=g):
                    kind, mem = groups[g]
                    # 六个地区的节点按编号拆成二十一条筛选（2026-12-25），另外两个组只有一条
                    self.assertEqual((kind, len(mem)), ("select", 2 if g in ("其他地区", "PayPal·美国固定") else 22))
                    self.assertTrue(all(x.startswith("F-") for x in mem[:-1]), mem)
                    self.assertEqual(mem[-1], region + SUFFIX)
            for g, (_, mem) in groups.items():
                if g not in names:
                    self.assertFalse([x for x in mem if x.endswith(SUFFIX)], f"{rel} {g} 不该直接有占位节点")

    def test_no_filter_picks_them(self):
        """占位节点是配置里写的节点，Loon 的筛选可能也会挑它（没验证）：每条筛选都不收，免得占位混进“国外默认”，或者排到真节点前面。"""
        files = outputs()
        for rel in LOON_SIMPLE:
            for name, rx in loon_filters(files[rel]).items():
                with self.subTest(rel=rel, filter=name):
                    self.assertEqual([r for r in SEVEN if re.search(rx, r + SUFFIX)], [])
        # 真节点照收
        rx = loon_filters(files[LOON_SIMPLE[0]])
        self.assertTrue(re.search(rx["F-TW-REST"], "台湾 05 家宽") and re.search(rx["F-TW-05"], "台湾 05") and re.search(rx["F-ALL"], "台湾 05 家宽"))


class ClaudeReachLoon(unittest.TestCase):
    """第 2 条，Loon：从 Claude 组一路往下，只碰得到五个地区自己的节点和占位；带香港两个字的节点进不来。"""

    def check(self, t: str, want_regions: list):
        groups, filters = loon_groups(t), loon_filters(t)
        graph = {k: v[1] for k, v in groups.items()}
        got = reach(graph, "Claude")
        self.assertEqual(got & NEVER, set())
        leaves = {x for x in got if x not in groups}
        for x in leaves - set(filters):
            self.assertTrue(x.endswith(SUFFIX) and x[:-len(SUFFIX)] in REGIONS, x)
        for x in leaves & set(filters):
            for name in ("香港 01", "香港 05 家宽", "HK 03", "Hong Kong 1", "澳门 01", "剩余流量：10 GB", "到期时间 2027-01-01"):
                self.assertIsNone(re.search(filters[x], name), f"{x} 收了 {name}")
        # Claude 的每一项只碰得到它自己那个地区
        for region in want_regions:
            own = reach(graph, region) | {region}
            others = {r for r in REGIONS if r not in region}
            self.assertFalse([x for x in own for r in others if r in x], f"{region} 往下碰得到别的地区：{own}")

    def test_simple(self):
        for rel in LOON_SIMPLE:
            with self.subTest(rel):
                self.check(outputs()[rel], REGIONS)

    def test_home(self):
        self.check(outputs()[LOON_HOME], HOMES)


class ClaudeReachStash(unittest.TestCase):
    """第 2 条，Stash：从 Claude 组一路往下，每个按名字筛节点的组只收它自己那个地区的节点和占位；香港的、直连的都进不来。"""
    NODES = {"新加坡": "新加坡 12 家宽", "台湾": "台湾 05 家宽", "日本": "日本 08 家宽", "美国": "美国 10 家宽", "韩国": "韩国 01 家宽"}
    OTHERS = ["香港 01", "香港 05 家宽", "HK 03", "Hong Kong 1", "澳门 01", "英国 01", "剩余流量：10 GB", "到期时间 2027-01-01",
              "DIRECT", "direct", "REJECT", "REJECT-DROP"]

    def check(self, rel: str, want: list):
        groups = {g["name"]: g for g in yaml.safe_load(outputs()[rel])["proxy-groups"]}
        graph = {n: g.get("proxies") or [] for n, g in groups.items()}
        self.assertEqual(graph["Claude"], want)
        got = reach(graph, "Claude")
        self.assertEqual(got & NEVER, set())
        self.assertLessEqual(got, set(groups))                                  # 没有写明的单个节点
        for x in want:
            region = x.replace("家宽", "")
            leaves = [y for y in reach(graph, x) | {x} if "filter" in groups[y]]
            self.assertTrue(leaves)
            for y in leaves:
                g, rx = groups[y], re.compile(groups[y]["filter"])
                self.assertFalse(g.get("proxies"), y)
                self.assertEqual((g["include-all"], g["exclude-type"]), (True, "Direct"), y)
                self.assertEqual([r for r in SEVEN if rx.search(r + SUFFIX)], [region], y)
                self.assertEqual([n for n in self.OTHERS if rx.search(n)], [], y)
                self.assertLessEqual({r for r, n in self.NODES.items() if rx.search(n)}, {region}, y)
            self.assertTrue([y for y in leaves if re.search(groups[y]["filter"], self.NODES[region])], x)

    def test_simple(self):
        for rel in STASH[2:4]:
            with self.subTest(rel):
                self.check(rel, REGIONS)

    def test_home(self):
        self.check(STASH_HOME, HOMES)


class ClaudeReachMihomo(unittest.TestCase):
    """第 2 条，mihomo（FlClash）：从 Claude 组一路往下，每个按名字筛节点的组只收它自己那个地区的节点；一个都没有时拒绝，不直连。"""
    NODES = {"新加坡": "新加坡 12 家宽", "台湾": "台湾 05 家宽", "日本": "日本 08 家宽", "美国": "美国 10 家宽", "韩国": "韩国 01 家宽"}
    OTHERS = ["香港 01", "香港 05 家宽", "HK 03", "Hong Kong 1", "澳门 01", "英国 01", "剩余流量：10 GB", "到期时间 2027-01-01", "DIRECT", "REJECT"]

    def check(self, rel: str, want: list):
        conf = yaml.safe_load(outputs()[rel])
        groups = {g["name"]: g for g in conf["proxy-groups"]}
        dead = {p["name"] for p in conf.get("proxies") or [] if (p["server"], p["port"]) == ("127.0.0.1", 1)}
        graph = {n: g.get("proxies") or [] for n, g in groups.items()}
        self.assertEqual(graph["Claude"], want)
        got = reach(graph, "Claude")
        self.assertEqual(got & NEVER, set())
        self.assertLessEqual(got, set(groups) | dead)                           # 写明的成员只有组和连不上的占位节点
        for x in want:
            region = x.replace("家宽", "")
            below = reach(graph, x) | {x}
            self.assertLessEqual(below & dead, {region + SUFFIX}, x)
            leaves = [y for y in below if y in groups and "filter" in groups[y]]
            self.assertTrue(leaves)
            for y in leaves:
                g = groups[y]
                self.assertEqual((g["include-all-providers"], g["empty-fallback"], g["exclude-type"]),
                                 (True, "REJECT", "direct|dns|reject|rematch"), y)
                self.assertFalse({"use", "include-all", "include-all-proxies"} & set(g), y)
                for rx in g["filter"].split("`"):
                    self.assertEqual([n for n in self.OTHERS if re.search(rx, n)], [], (y, rx[:60]))
                    self.assertLessEqual({r for r, n in self.NODES.items() if re.search(rx, n)}, {region}, (y, rx[:60]))
            self.assertTrue([y for y in leaves if any(re.search(rx, self.NODES[region]) for rx in groups[y]["filter"].split("`"))], x)

    def test_simple(self):
        for rel in MIHOMO_SIMPLE:
            with self.subTest(rel):
                self.check(rel, REGIONS)

    def test_home(self):
        self.check(MIHOMO_HOME, HOMES)


class UnusedHomeGroups(unittest.TestCase):
    """第 6 条：家宽版每一个自动换的组，都有别的组用到。"""

    def test_loon(self):
        groups = loon_groups(outputs()[LOON_HOME])
        used = {x for _, mem in groups.values() for x in mem}
        self.assertEqual([g for g, (kind, _) in groups.items() if kind == "fallback" and g not in used], [])
        self.assertEqual(len(groups), 66)

    def test_the_others(self):
        files = outputs()
        stash, mihomo = ({g["name"]: (g["type"], g.get("proxies") or []) for g in yaml.safe_load(files[rel])["proxy-groups"]}
                         for rel in (STASH_HOME, MIHOMO_HOME))
        lines = [[x.strip() for x in line.split("=", 1)[1].split(",")] + [line.split("=", 1)[0].strip()]
                 for line in section(files[QX_HOME], "policy")]
        qx = {x[0]: (x[-1], [y for y in x[1:-1] if "=" not in y]) for x in lines}
        for rel, groups, count in ((STASH_HOME, stash, 94), (QX_HOME, qx, 94), (MIHOMO_HOME, mihomo, 67)):
            with self.subTest(rel):
                used = {x for _, mem in groups.values() for x in mem}
                self.assertEqual([g for g, (kind, _) in groups.items() if kind in ("fallback", "available") and g not in used], [])
                self.assertEqual(len(groups), count)

    def test_checked_before_writing(self):
        """写盘前检查：又写出没有组用到的自动换的组，不写盘（Loon 的在 test_home.test_route_guards_loon）。"""
        from helpers import simple_spec
        from test_home import problems_of
        files = outputs()
        line = next(x for x in files[QX_HOME].split("\n") if x.startswith("available=新加坡家宽,"))
        conf = yaml.safe_load(files[STASH_HOME])
        extra = dict(next(g for g in conf["proxy-groups"] if g["name"] == "新加坡家宽"), name="新加坡·故障转移")
        conf["proxy-groups"].append(extra)
        flclash = yaml.safe_load(files[MIHOMO_HOME])
        extra = dict(next(g for g in flclash["proxy-groups"] if g["name"] == "新加坡家宽"), name="新加坡·故障转移")
        flclash["proxy-groups"].append(extra)
        for rel, changed in ((QX_HOME, files[QX_HOME].replace(line, line + "\n" + line.replace("新加坡家宽,", "新加坡·故障转移,", 1))),
                             (STASH_HOME, yaml.safe_dump(conf, allow_unicode=True, sort_keys=False)),
                             (MIHOMO_HOME, yaml.safe_dump(flclash, allow_unicode=True, sort_keys=False))):
            with self.subTest(rel):
                self.assertEqual(problems_of(files, rel, simple_spec()), [])
                got = problems_of({**files, rel: changed}, rel, simple_spec())
                self.assertTrue(any("家宽版的 新加坡·故障转移 没有任何组用到" in p for p in got), got[:4])


if __name__ == "__main__":
    unittest.main()
