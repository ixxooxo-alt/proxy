#!/usr/bin/env python3
"""小网页、Stash 的脚本从机场配置里读“给节点用的 DNS”（generator/clash_text.js 的 serversAt、serversFor），和 PyYAML 对着跑（2026-12-26）。

随机编几千份 dns:（缩进、引号、一行写完、换行符、键的先后、IPv6、后面跟着组名的都有），两边读出来的服务器要一个不多、一个不少、先后一样。
全是编的，没有真机场的内容。用法：python3 dnsread.py [份数，缺省 4000]；要 PyYAML 和 node。有一份不一样就以非零退出；
“长行折成两行”的另算一遍，只报数：那种写法里折开的那一个会漏掉，不会多读出不存在的，真机场的配置没见过这样写。"""
import json
import os
import random
import re
import subprocess
import sys

import yaml

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
SERVERS = ["223.5.5.5", "https://223.5.5.5/dns-query", "tls://dns.example:853", "[2001:db8::53]:53", "https://[2001:db8::53]/q", "https://a.example/q#h3=true",
           "https://a.example/q#🚀 节点选择", "https://a.example/q#🚀 节点选择&h3=true", "quic://dns.example:784", "system", "127.0.0.1:7874",
           "https://1.12.12.12/dns-query", "dhcp://en0", "udp://119.29.29.29:53"]
DOMAINS = ["+.alias.example", "y0.alias.example", "*.alias.example", ".alias.example", "geosite:cn", "geosite:cn,private", "rule-set:cn,+.alias.example",
           "+.alias.example,+.other.example", "+.not-alias.example", "alias.example.com", "+.x.alias.example.net", "geosite:cn,y0.alias.example"]
ASK = "y0.alias.example"
JS = r"""
const c = require("vm").createContext({});
require("vm").runInContext(require("fs").readFileSync(process.argv[1], "utf8") + "\n;var F = { section, serversFor, serversAt };", c);
const out = JSON.parse(require("fs").readFileSync(0, "utf8")).map((text) => {
  const dns = c.F.section(text, "dns");
  return [[...c.F.serversAt(dns, "proxy-server-nameserver")], [...c.F.serversFor(dns, "%s")]];
});
console.log(JSON.stringify(out));
""" % ASK


def pick():
    return random.sample(SERVERS, random.randint(1, 4))


def one_or_more():
    some = pick()
    return some[0] if len(some) == 1 and random.random() < .5 else some


def sample(fold):
    dns = {"enable": True, "listen": "0.0.0.0:1053"}
    for key in ("default-nameserver", "proxy-server-nameserver", "nameserver", "fallback", "direct-nameserver"):
        if random.random() < .7:
            dns[key] = one_or_more() if key == "proxy-server-nameserver" else pick()
    if random.random() < .7:
        dns["nameserver-policy"] = {k: one_or_more() for k in random.sample(DOMAINS, random.randint(1, 5))}
    rows = list(dns.items())
    random.shuffle(rows)
    dns = dict(rows)
    text = yaml.safe_dump({"dns": dns}, allow_unicode=True, sort_keys=False, default_flow_style=random.choice([True, False, None]), indent=random.choice([2, 4]),
                          width=80 if fold else 10**6, default_style=random.choice([None, None, '"', "'"]))
    text = re.sub(r"(?m)^(\s*)(['\"])([\w-]+)\2:", r"\1\3:", text)      # 键不带引号，值和域名照样带
    text = re.sub(r"!!\w+ (['\"])(\w+)\1", r"\2", text)
    if text.startswith("{"):                                            # 整份写成一行的本来就不认，只让 dns: 后面写成一行
        text = "dns: " + yaml.safe_dump(dns, default_flow_style=True, allow_unicode=True, sort_keys=False, width=10**6)
    if random.random() < .3 and "\n- " not in text:
        text = text.replace("\n", "\r\n")
    return text


def expected(text):
    """照 PyYAML 读出来的：后面跟着的组名里有空格的，只取到空格。"""
    dns = yaml.safe_load(text)["dns"]

    def servers(value):
        return [x.split()[0].replace("\\U0001F680", "🚀") for x in (value if isinstance(value, list) else [value])] if value else []

    for tail in (ASK, "alias.example"):
        for key, value in (dns.get("nameserver-policy") or {}).items():
            if any(re.fullmatch(r"[+*.]*" + re.escape(tail), k) for k in key.split(",")):
                return [servers(dns.get("proxy-server-nameserver")), servers(value)]
    return [servers(dns.get("proxy-server-nameserver")), servers(dns.get("nameserver"))]


def main():
    total, wrong = int(sys.argv[1]) if len(sys.argv) > 1 else 4000, 0
    for fold in (False, True):
        random.seed(26)
        texts = [sample(fold) for _ in range(total)]
        r = subprocess.run(["node", "-e", JS, os.path.join(REPO, "generator", "clash_text.js")], input=json.dumps(texts), capture_output=True, text=True, check=True)
        got = json.loads(r.stdout.replace("\\\\U0001F680", "🚀"))
        want = [expected(t) for t in texts]
        bad = [i for i in range(total) if got[i] != want[i]]
        extra = sum(any(set(a) - set(b) for a, b in zip(got[i], want[i])) for i in bad)
        print(f"{'长行折成两行的' if fold else '一般的写法'}：{total} 份（写了不止一个 DNS 的 {sum(len(w[1]) > 1 for w in want)} 份），"
              f"读得不一样的 {len(bad)} 份，其中多读出不存在的 {extra} 份")
        for i in bad[:0 if fold else 3]:
            print(got[i], want[i], texts[i][:600], sep="\n")
        wrong += 0 if fold else len(bad)
    return 1 if wrong else 0


if __name__ == "__main__":
    sys.exit(main())
