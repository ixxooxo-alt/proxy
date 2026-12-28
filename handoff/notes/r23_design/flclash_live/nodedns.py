#!/usr/bin/env python3
"""节点的域名只有机场自己的 DNS 才查得对时，几种导入方式各能连上几个节点；同时看 Claude 的网址都问了谁（2026-12-22）。

假机场照使用者机场的写法（docs/evidence 里 12 月 4 日的 FlClash 报告；这里的名字、地址全是编的）：节点的入口域名在普通 DNS 上查到的是
错的地址；机场的配置让内核先问自己的 127.0.0.1:7874，按 hosts 把入口域名换成别名，再去问机场自己的 DNS。
对比四种：机场原配置（对照）、以前的做法（mihomo-jiakuan-profile.yaml，用 proxy-providers 引进订阅）、扩展脚本家宽版、扩展脚本简易版；
每种都走一遍系统代理（混合端口）和虚拟网卡（TUN）。内核：FlClash 0.9.7 自带的（和 App 一样由内核跑脚本、再套上 App 的那些设置）；
CORE=mihomo 时用官方 mihomo 跑同一份合成好的配置。

在两个新的网络命名空间里跑：一个放内核和“用户的程序”，默认路由指向另一个；另一个是 nodedns_world.py 扮演的外面的世界。
不碰真实网络和节点。需要 root、ip 命令、/dev/net/tun。实验里只换掉必须换的：境外、国内 DoH 换成同一地址的 TCP 5300，测速网址换成 http
（没有证书）。没有测：真的 AnyTLS 握手、Windows 和 Mac 的虚拟网卡、App 界面。
用法（先 source env.sh）：python3 -I nodedns.py <结果目录> <FlClash 0.9.7 的 FlClashCore>；有一项不过就以非零退出。
几种方式互不相干，可以各开一个进程同时跑：KINDS=机场原配置（逗号隔开可以写几个），结果目录要分开。
AIRPORT=别名（默认，使用者的机场）| 自己的DNS | 按域名指定 | 写死地址 | 没写DNS：换机场的写法（STYLES）。
SECOND=1：再加一个节点名一字不差的备用机场（链接贴在扩展脚本里），只跑扩展脚本的两种：两边的节点是不是都在、点谁就是谁、
主机场一个地区全挂了是不是换到备用机场的同一个地区、两边都挂了连不连得上（应该连不上），另外记下内核占的内存。
备用机场也照使用者的备用机场写（2026-12-24）：入口域名靠它自己的 hosts 换成别名、问它自己的 DNS 才查得对。FILLED=0：不把它的 DNS、hosts 填进
扩展脚本（Stash 是参数留默认值），这时它的节点应该一个都连不上。填的两格由脚本旁边的小网页读它的配置填出来，不是实验里写死的。
TWODNS：它给节点写了两个 DNS（2026-12-26 的 Windows 报告：使用者的备用机场就写了两个）。头一个不答：内核一起问，后一个答得出来就该全都连得上
（FlClash 的内核在虚拟网卡起来的那一刻会把正在连的 DNS 断开（crates/engine/src/tun.rs 的 reset_connections），后一个因此报错的话，要等头一个满 5 秒才重问，
所以这种情形里头一遍没连上的过 5 秒再测一遍；照源码看，用机场自己的配置、同样写两个也会这样，没有单独试）；
公共的也行：头一个是阿里的公共 DNS，别名它也查得到（使用者的就是这样）。这时 Stash 加上 FILLED=0，参数留默认值也应该全都连得上。
SECOND=过期：备用机场的链接下载下来只有一句“订阅已过期”，看主机场受不受影响（应该和没有备用机场时一样）。
MAIN=空：主机场的订阅里一个节点都没有（proxies: []，例如到期了）。国外的应该都打不开、国内照常；加上 SECOND=1 时应该由备用机场顶上，
只有家宽版的 PayPal 不自己换过去（2026-12-28 使用者定的“不换”）：没点过就停在占位上，点了备用机场的一个才通。
（下载下来是 0 字节的，内核在跑脚本以前就报“the profile is empty”、拒绝全部连接，脚本管不到。）
STASH=1：不跑扩展脚本，改跑 Stash 的覆写（照官方文档的合并规则把覆写盖到假机场的配置上，没有 SECOND 时用只有一个机场的那份，SECOND=1 用 -2 的；
备用机场的节点由覆写里的小脚本改名，用 node 真跑，主机场的不加后缀）。Stash 的内核这里没有，借这个内核看组的先后、谁顶上谁；
小脚本接不接得住订阅的下载、两边内核不一样的地方，看不出来，要真机。
机场没写的，照 Stash 的默认补上：DNS 一直开着（官方样例和《内置 DNS 服务》里都没有 enable 这一项）、用假地址（同一页写的默认）。一个 DNS 都没写时
Stash 问谁，文档没写，这里当成一台普通的国内 DNS。
两个机场时，备用机场的节点表比它的域名名单（规则集 backup-airport-domains）早到一点：使用者的机场让内核查节点时问自己的 127.0.0.1:7874，名单没到
就给了假地址，还记了一次，所以头一次用的那几个节点会等满 5 秒连不上，再用就好（2026-12-28 量的）。只在第一次下载时有：两份都存在本机以后重开 3 次，
没有再出现。所以 Stash 的两个机场，备用机场头一遍没连上的过 5 秒再测一遍，个数照样写出来；主机场的不等。
ONLYPROXY=1：只走系统代理，不再走一遍虚拟网卡（快一半）。
LEAKY=1（只用在一个机场）：机场把 claude.ai、anthropic.com 写进要真实地址的名单，还指定用国内的 DNS 查。看 Claude 的网址会不会因此问到国内 DNS。
Stash 的 DNS 查询是直接出去的（follow-rule 不开），实验里的境外 DNS 直接连不上：这时 Claude 打不开算对，问到国内才算错。"""
import concurrent.futures
import json
import os
import re
import signal
import socket
import struct
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(1, os.path.join(REPO, "tests"))
import mh  # noqa: E402

OUT, FL97 = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
CORE = os.environ.get("CORE", "flclash097")
WORLD, CLIENT = f"ndw{os.getpid()}", f"ndc{os.getpid()}"
ROUTER_DNS = "10.77.0.53"
WORLD_IPS = ["223.5.5.5", "119.29.29.29", "1.12.12.12", "1.1.1.1", "8.8.8.8", ROUTER_DNS, "203.0.113.53", "203.0.113.54", "203.0.113.80", "203.0.113.77"]
MIX, API = 7890, 9090
STAND = {**{f"https://{ip}/dns-query": f"tcp://{ip}:5300" for ip in ("1.1.1.1", "8.8.8.8", "223.5.5.5", "1.12.12.12")},
         "https://www.gstatic.com/generate_204": "http://www.gstatic.com/generate_204"}
CLAUDE = ["claude.ai", "api.anthropic.com", "console.anthropic.com", "js.stripe.com"]
# 哪条域名规则都不认识：要先查出地址才能判断归属，用来看境外 DNS 是不是经节点去问（不能用 .example：geosite:private 里有它，会去问路由器）
UNKNOWN = "www.not-in-any-rule-lab.com"
REGIONS = [("香港", 15, (13, 15)), ("台湾", 11, (5, 11)), ("日本", 12, (8, 12)), ("新加坡", 14, (12, 12)), ("韩国", 5, (1, 5)),
           ("美国", 15, (10, 15)), ("英国", 3, None), ("德国", 4, None), ("澳大利亚", 2, None)]
fails = []


def sh(*cmd):
    subprocess.run(cmd, check=True)


DOH = "http://doh.airport-dns.example/dns-query"
STYLES = {      # 机场怎么让内核查到节点的地址
    "别名": "使用者的机场：先问自己的 127.0.0.1:7874，按 hosts 换成别名，再问机场的 DNS",
    "自己的DNS": "proxy-server-nameserver 直接写机场的 DNS",
    "按域名指定": "没写 proxy-server-nameserver，nameserver-policy 里把节点的域名指给机场的 DNS",
    "写死地址": "hosts 里把节点的域名写成地址",
    "没写DNS": "配置里没有 dns，节点的域名哪里都查得对",
}


def airport(style):
    """（机场的配置, 节点表, 各 DNS 的答案）。81 个节点、5 个入口域名。"""
    nodes, proxies = [], []
    for region, count, home in REGIONS:
        for k in range(1, count + 1):
            i = len(nodes)
            name = f"{region} {k:02d}" + (" 家宽" if home and home[0] <= k <= home[1] else "")
            nodes.append({"name": name, "ip": f"198.51.100.{i % 5 + 1}", "wrong_ip": f"192.0.2.{i % 5 + 1}", "port": 2000 + i})
            proxies.append({"name": name, "type": "socks5", "server": f"entry{i % 5}.airport.example", "port": 2000 + i})
    conf = {
        "mixed-port": 7890, "allow-lan": True, "mode": "rule", "log-level": "info", "external-controller": "0.0.0.0:9090",
        "dns": {"enable": True, "listen": "0.0.0.0:7874", "ipv6": False, "enhanced-mode": "fake-ip", "fake-ip-range": "198.18.0.1/16",
                "fake-ip-filter": ["*.lan", "+.airport.example", "+.alias.example"],
                "default-nameserver": ["223.5.5.5", "119.29.29.29"], "nameserver": ["223.5.5.5", "119.29.29.29"]},
        "proxies": proxies,
        "proxy-groups": [{"name": "Proxy", "type": "select", "proxies": [p["name"] for p in proxies]}],
        "rules": ["DOMAIN-SUFFIX,baidu.com,DIRECT", "MATCH,Proxy"]}
    entry = {f"entry{j}.airport.example": f"198.51.100.{j + 1}" for j in range(5)}
    alias = {f"x{j}.alias.example": f"198.51.100.{j + 1}" for j in range(5)}
    wrong = {f"entry{j}.airport.example": f"192.0.2.{j + 1}" for j in range(5)}
    answers = {"普通": wrong, "机场": entry, "别名": []}
    if style == "别名":
        conf["dns"].update({"proxy-server-nameserver": ["127.0.0.1:7874"], "nameserver-policy": {"+.alias.example": [DOH]}})
        conf["hosts"] = {f"entry{j}.airport.example": f"x{j}.alias.example" for j in range(5)}
        answers = {"普通": wrong, "机场": alias, "别名": sorted(alias)}
    elif style == "自己的DNS":
        conf["dns"]["proxy-server-nameserver"] = [DOH]
    elif style == "按域名指定":
        conf["dns"]["nameserver-policy"] = {"+.airport.example": DOH}
    elif style == "写死地址":
        conf["hosts"] = entry
        answers["机场"] = {}
    else:
        del conf["dns"]
        answers = {"普通": entry, "机场": {}, "别名": []}
    return conf, nodes, answers


STASH = os.environ.get("STASH", "")             # 1：跑 Stash 的覆写，不跑扩展脚本
MINE, BACKUP = "" if STASH else "·A", "·B"       # 两个机场的名字，加在节点名后面；Stash 的主机场不加
INTERVAL = 5                    # 备用机场的实验里检查间隔从 300 秒缩成这么多，只为了快；先后不变


SECOND_DOH = "http://doh.second-dns.example/dns-query"
FILLED = os.environ.get("FILLED", "1") == "1"        # 备用机场的 DNS（FlClash 还有 hosts）填没填
TWODNS = os.environ.get("TWODNS", "")               # 备用机场给节点写了两个 DNS：头一个不答、公共的也行


def second_airport():
    """备用机场（使用者 2026-12-22：“我要两个机场全部开启导入”）：节点名和主机场的一字不差；入口域名在普通 DNS 上是错的，
    要按它自己的 hosts 换成别名、问它自己的 DNS。返回（它的订阅, 节点表, 普通 DNS 的答案）。"""
    nodes, proxies = [], []
    for region, count, home in REGIONS:
        for k in range(1, count + 1):
            i = len(nodes)
            name = f"{region} {k:02d}" + (" 家宽" if home and home[0] <= k <= home[1] else "")
            nodes.append({"name": name + BACKUP, "ip": f"198.51.100.{i % 3 + 11}", "wrong_ip": f"192.0.2.{i % 3 + 11}", "port": 3000 + i})
            proxies.append({"name": name, "type": "socks5", "server": f"gate{i % 3}.second-airport.example", "port": 3000 + i})
    conf = {"dns": {"enable": True, "listen": "0.0.0.0:7874", "ipv6": False, "enhanced-mode": "fake-ip", "fake-ip-range": "198.18.0.1/16",
                    "default-nameserver": ["223.5.5.5", "119.29.29.29"], "nameserver": ["223.5.5.5", "119.29.29.29"],
                    "proxy-server-nameserver": ["udp://127.0.0.1:7874"], "nameserver-policy": {"+.alias-two.example": [SECOND_DOH]}},
            "hosts": {f"gate{j}.second-airport.example": f"y{j}.alias-two.example" for j in range(3)}, "proxies": proxies, "rules": ["MATCH,DIRECT"]}
    ordinary = {f"gate{j}.second-airport.example": f"192.0.2.{j + 11}" for j in range(3)}
    if TWODNS:      # 203.0.113.200 这个地址上什么都没有
        first = {"头一个不答": "203.0.113.200", "公共的也行": "https://223.5.5.5/dns-query"}[TWODNS]
        conf["dns"].update({"nameserver": [first, SECOND_DOH], "nameserver-policy": {}})
        if TWODNS == "公共的也行":
            ordinary.update({f"y{j}.alias-two.example": f"198.51.100.{j + 11}" for j in range(3)})
    return conf, nodes, ordinary


def from_page(conf):
    """脚本旁边的小网页读备用机场的配置，填出来的两格（DNS、hosts）。"""
    job = {"page": read(os.path.join(SCRIPTS, "flclash-fill.html")), "steps": [["airport", {"name": "backup.yaml", "text": yaml.safe_dump(conf, allow_unicode=True, sort_keys=False)}]]}
    r = subprocess.run(["node", os.path.join(REPO, "tests", "flclash_fill_run.js")], input=json.dumps(job), capture_output=True, text=True, timeout=60, check=True)
    typed = json.loads(r.stdout)["typed"]
    print("  小网页填出来的 DNS：", typed["备用机场DNS"], flush=True)
    return stand_in(typed["备用机场DNS"]), typed["备用机场hosts"]


def app_patch(tun):
    """FlClash 0.9.7 桌面版交给内核的设置（lib/common/recipe.dart 的 recipePatchOf，默认设置），加上实验要的控制口和日志。"""
    rows = {"interface-name": "", "log-level": "info", "routing-mark": 0, "mixed-port": MIX, "port": 0, "socks-port": 0, "redir-port": 0,
            "tproxy-port": 0, "allow-lan": False, "authentication": [], "skip-auth-prefixes": [], "find-process-mode": "strict",
            "mode": "rule", "geo-auto-update": False, "external-controller": f"127.0.0.1:{API}", "profile/store-selected": False,
            "tun/dns-hijack": ["any:53"], "tun/enable": tun, "tun/device": "FlClash", "tun/auto-route": True, "tun/auto-detect-interface": True}
    return [{"op": "replace", "path": "/" + k, "value": v} for k, v in rows.items()]


def stand_in(text):
    for a, b in STAND.items():
        text = text.replace(a, b)
    return text


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".new", "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(path + ".new", path)     # 一下子换上：另一头正在读的，读到的不是旧的就是新的，不会读到写了一半的


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def override(kind):
    return os.path.join(REPO, "dist", "stash", f"stash-{'jiakuan' if '家宽' in kind else 'simple'}{'-2' if SECOND else ''}.stoverride")


def stash(kind, conf):
    """机场的配置盖上 Stash 的覆写，再换成这个内核认得的写法（测速网址、代理集的地址和类型）。"""
    from test_stash import marks, merge
    text = stand_in(read(override(kind))).replace("${args.backup_dns}", SECOND_DOH if FILLED else "223.5.5.5")
    c = merge(conf, yaml.safe_load(text), marks(text))
    c["dns"] = {"enable": True, "enhanced-mode": "fake-ip", "default-nameserver": ["223.5.5.5"], "nameserver": ["223.5.5.5"], **c["dns"]}    # 见文件头
    for g in c["proxy-groups"]:
        if g["type"] != "select":
            g.update({"url": "http://www.gstatic.com/generate_204", "interval": INTERVAL if SECOND else g["interval"]})
    for p in (c.get("proxy-providers") or {}).values():
        p.update({"type": "http", "proxy": "DIRECT", "url": "http://203.0.113.80/sub2.yaml"})      # 世界里放的是小脚本交出来的
    for p in (c.get("rule-providers") or {}).values():
        p.update({"type": "http", "proxy": "DIRECT", "url": "http://203.0.113.80/domains2.txt"})
    return {k: v for k, v in c.items() if k not in ("name", "desc", "arguments", "arguments-version", "http", "script-providers")}


def renamed(text):
    """备用机场的订阅经过覆写里的小脚本（tests/test_stash.py 的跑法，node 真跑）以后：（改好名字的节点, 它们的域名）；它报错时世界回 502。"""
    from test_stash import TwoAirports
    return [TwoAirports().rename("stash/stash-jiakuan-2.stoverride", text, name=BACKUP[1:], what=what, dns=SECOND_DOH if FILLED else "223.5.5.5")[0]["response"]["body"] for what in ("nodes", "domains")]


def recipe(home, kind, conf, tun):
    """这一种导入方式的合成单（App 的做法：机场的订阅 + 脚本 + App 的设置）。"""
    write(os.path.join(home, "sub.yaml"), yaml.safe_dump(conf, allow_unicode=True, sort_keys=False))
    c = {"source": {"path": "sub.yaml", "inbounds": False, "system": False}, "providers": "providers", "patch": app_patch(tun)}
    if kind == "以前的做法":
        old = yaml.safe_load(stand_in(read(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"))))
        old["proxy-providers"]["订阅1"]["url"] = "http://203.0.113.80/sub.yaml"
        write(os.path.join(home, "old.yaml"), yaml.safe_dump(old, allow_unicode=True, sort_keys=False))
        c["source"] = {"path": "old.yaml"}
    elif kind.startswith("Stash"):
        write(os.path.join(home, "merged.yaml"), yaml.safe_dump(stash(kind, conf), allow_unicode=True, sort_keys=False))
        c["source"]["path"] = "merged.yaml"
    elif kind.startswith("扩展脚本"):
        name = "flclash-jiakuan.js" if "家宽" in kind else "flclash-simple.js"
        text = stand_in(read(os.path.join(SCRIPTS, name)))
        if SECOND:
            for what, value in (("备用机场链接", "http://203.0.113.80/sub2.yaml"), ("备用机场名字", BACKUP[1:]), ("主机场名字", MINE[1:])):
                text, n = re.subn(rf'^const {what} = ".*?";', f'const {what} = "{value}";', text, flags=re.M)
                if n != 1:
                    raise RuntimeError(f"脚本里没有 {what} 那一行")
            if FILLED:
                typed, rows = from_page(second_airport()[0])
                for x, y in (('const 备用机场DNS = "";', f'const 备用机场DNS = "{typed}";'), ("const 备用机场hosts = ``;", f"const 备用机场hosts = `\n{rows}\n`;")):
                    if text.count(x) != 1:
                        raise RuntimeError(f"脚本里没有 {x}")
                    text = text.replace(x, y)
            text, k = re.subn(r'"interval": (?:300|3600)\b', f'"interval": {INTERVAL}', text)
            if not k:
                raise RuntimeError("脚本里没找到检查间隔")
        write(os.path.join(home, "script.js"), text)
        c["script"] = "script.js"
    path = os.path.join(home, "recipe.yaml")
    write(path, json.dumps({"compose": c}, ensure_ascii=False))
    return path


def start(home, path):
    """在“用户的机器”里起内核；0.9.7 直接读合成单，官方 mihomo 读 0.9.7 合成好的那份配置。"""
    log = open(os.path.join(home, "core.log"), "w", encoding="utf-8")
    env = {"HOME": home, "PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "LANG": "C.UTF-8", "SKIP_SAFE_PATH_CHECK": "1"}
    r = subprocess.run([FL97, "-t", "-c", path, "--document"], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=60, env=env)
    made = json.loads(r.stdout)
    if r.returncode or "error" in made:
        raise RuntimeError(f"合成失败：{made}")
    write(os.path.join(home, "composed.yaml"), made["document"])
    write(os.path.join(home, "compose-warnings.json"), json.dumps(made["warnings"], ensure_ascii=False, indent=1))
    if CORE == "mihomo":
        doc = yaml.safe_load(made["document"])
        doc["tun"].setdefault("stack", "gvisor")
        doc["tun"].pop("strict-route", None)      # 这个容器的系统内核没有 IPv6 策略路由，带着它官方内核开不了虚拟网卡
        doc["external-controller"] = f"127.0.0.1:{API}"      # 合成的文档里不带这一项（归 App 管）
        write(os.path.join(home, "config.yaml"), yaml.safe_dump(doc, allow_unicode=True, sort_keys=False))
        cmd = [mh.MIHOMO, "-d", home, "-f", os.path.join(home, "config.yaml")]
    else:
        cmd = [FL97, "run", "-c", path, "-d", home]
    p = subprocess.Popen(["ip", "netns", "exec", CLIENT, *cmd], stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env, cwd=home)
    if not mh.wait_port(API, 60):
        p.kill()
        raise RuntimeError("内核没起来：" + read(os.path.join(home, "core.log"))[-1500:])
    return p, log, made["warnings"]


def api(path, timeout=60):
    with urllib.request.urlopen(f"http://127.0.0.1:{API}" + urllib.parse.quote(path, safe="/?=&:%"), timeout=timeout) as r:
        return json.loads(r.read() or b"null")


def works(node, kind):
    """单独测一个节点（App 里点一下测速也是这样）。以前的做法里、还有备用机场的节点，在订阅名下，另一个接口。"""
    path = f"/providers/proxies/订阅1/{node}/healthcheck" if kind == "以前的做法" else f"/proxies/{node}/delay"
    if node.endswith(BACKUP):
        path = f"/providers/proxies/备用机场/{node}/healthcheck"
    try:
        return api(path + "?timeout=5000&url=http://www.gstatic.com/generate_204")["delay"] > 0
    except urllib.error.HTTPError:               # 不通时内核回 503 / 504
        return False


def choose(group, name):
    """在 App 里点一下。"""
    req = urllib.request.Request(f"http://127.0.0.1:{API}/proxies/" + urllib.parse.quote(group), data=json.dumps({"name": name}).encode(), method="PUT")
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status


def until(want, tun, seconds, host="claude.ai"):
    """一直请求到 want 说可以为止。返回（用了几秒, 路上看到的结果，连着相同的只记一个）。"""
    t0, seen = time.time(), []
    while True:
        x = fetch(host, tun)
        if not seen or seen[-1] != x:
            seen.append(x)
        if want(x) or time.time() - t0 > seconds:
            return round(time.time() - t0, 1), seen
        time.sleep(0.5)


def two_airports(case, kind, tun, add):
    """两个机场同名的节点：点得准、主机场全挂了用备用机场同一个地区的、两边都挂了连不上、恢复了用回主机场的。"""
    home_edition = "家宽" in kind
    groups = {n: g for n, g in api("/proxies")["proxies"].items() if "all" in g}
    tw = "台湾家宽" if home_edition else "台湾"
    manual = tw + "·手动" if home_edition else tw
    members = groups[manual]["all"]
    theirs = [x for x in members if x.endswith(BACKUP)]
    mine = [x for x in members if x.endswith(MINE) and x not in theirs and not x.endswith("无可用节点")]
    want = mine + [x[:len(x) - len(MINE)] + BACKUP for x in mine]
    add(ok(case, "同名的两批节点都在组里，主机场的整批在前、备用机场的整批在后",
           [x for x in members if x in mine + theirs] == want and len(mine) == (7 if home_edition else 11), members))
    choose("Claude", tw)
    got = {}
    for name in (x + y for x in ("台湾 05 家宽", "台湾 08 家宽") for y in (MINE, BACKUP)):
        choose(manual, name)
        got[name] = until(lambda x, name=name: x == "node=" + name, tun, 15)[1][-1]
    add(ok(case, "点哪个机场的就用哪个机场的（名字相同也分得清）", all(v == "node=" + k for k, v in got.items()), got))
    choose("Claude", "新加坡家宽" if home_edition else "新加坡")
    if home_edition:
        failover(case, tun, add)


def failover(case, tun, add):
    down = os.path.join(OUT, "down.json")
    sg, sg2 = "新加坡 12 家宽" + MINE, "新加坡 12 家宽" + BACKUP
    first = until(lambda x: x == "node=" + sg, tun, 15)
    add(ok(case, "两边都好：先用主机场的", first[1][-1] == "node=" + sg, first))
    write(down, json.dumps([sg], ensure_ascii=False))
    a = until(lambda x: x == "node=" + sg2, tun, 60)
    add(ok(case, "主机场的新加坡家宽挂了 → 自动用备用机场的新加坡家宽，不跨地区、不直连", a[1][-1] == "node=" + sg2
           and not [x for x in a[1] if x.startswith("node=") and "新加坡 12 家宽" not in x], a))
    write(down, json.dumps([sg, sg2], ensure_ascii=False))
    time.sleep(3 * INTERVAL)
    b = [fetch("claude.ai", tun) for _ in range(5)]
    add(ok(case, "两个机场的新加坡家宽都挂了 → 连不上，不到别的地区、不直连", not [x for x in b if x.startswith("node=")], b))
    write(down, "[]")
    c = until(lambda x: x == "node=" + sg, tun, 90)
    add(ok(case, "恢复以后用回主机场的", c[1][-1] == "node=" + sg and not [x for x in c[1] if x.startswith("node=") and "新加坡 12 家宽" not in x], c))


def ask_router(name):
    """像普通程序那样问路由器的 DNS（虚拟网卡开着时内核会接过去）。返回地址。"""
    q = struct.pack("!HHHHHH", 7, 0x0100, 1, 0, 0, 0) + b"".join(bytes([len(x)]) + x.encode() for x in name.split(".")) + b"\0\0\1\0\1"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.settimeout(8)
        s.sendto(q, (ROUTER_DNS, 53))
        data = s.recv(4096)
    return socket.inet_ntoa(data[-4:]) if struct.unpack("!H", data[6:8])[0] else None


def fetch(name, tun):
    """打开 http://name/，返回 node=…（经哪个节点）、node=direct，或者失败的原因。"""
    t0 = time.time()
    try:
        if tun:
            ip = ask_router(name)
            if ip is None:
                return "没查到地址"
            s = socket.create_connection((ip, 80), timeout=10)
            line = f"GET /hello HTTP/1.1\r\nHost: {name}\r\nConnection: close\r\n\r\n"
        else:
            s = socket.create_connection(("127.0.0.1", MIX), timeout=10)
            line = f"GET http://{name}/hello HTTP/1.1\r\nHost: {name}\r\nConnection: close\r\n\r\n"
        with s:
            s.settimeout(10)
            s.sendall(line.encode())
            data = b""
            while b"node=" not in data and len(data) < 65536:
                part = s.recv(4096)
                if not part:
                    break
                data += part
        head = data.split(b"\r\n", 1)[0].decode("latin-1")
        body = data.split(b"\r\n\r\n", 1)[-1].decode("utf-8", "replace")
        return body if body.startswith("node=") else head or f"断开（{time.time() - t0:.1f} 秒）"
    except OSError as e:
        return f"{type(e).__name__}（{time.time() - t0:.1f} 秒）"


def events(path, since):
    rows = [json.loads(x) for x in read(path).splitlines() if x.strip()]
    return [x for x in rows if x["t"] >= since]


def ok(case, what, good, detail):
    print(("  PASS " if good else "  FAIL ") + what + " | " + json.dumps(detail, ensure_ascii=False)[:300], flush=True)
    if not good:
        fails.append(f"{case}：{what}")
    return {"项": what, "通过": bool(good), "细节": detail}


def run(kind, tun, conf, nodes, evfile):
    case = f"{kind} / {'虚拟网卡' if tun else '系统代理'}"
    print(case, flush=True)
    home = os.path.join(OUT, case.replace(" / ", "-"))
    os.makedirs(home, exist_ok=True)
    mh.copy_geodata(home)
    since = time.time()
    p, log, warnings = start(home, recipe(home, kind, conf, tun))
    try:
        time.sleep(3)
        names = [n["name"] for n in nodes]
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            count = lambda these: {n for n, good in zip(these, pool.map(lambda n: works(n, kind), these)) if good}
            up = count(names)
            late = sorted(set(names) - up)
            if late and (TWODNS == "头一个不答" or STASH and SECOND == "1" and all(n.endswith(BACKUP) for n in late)):
                print("  头一遍没连上的", len(late), "个，过 5 秒再测一遍", flush=True)
                time.sleep(5)
                up |= count(late)
        got = {h: fetch(h, tun) for h in CLAUDE + ["www.paypal.com", "chatgpt.com", "en.wikipedia.org", "www.baidu.com", UNKNOWN]}
        listen = {k: api("/configs").get(k) for k in ("mixed-port", "tun")}
        memory = {k: int(re.search(k + r":\s+(\d+) kB", read(f"/proc/{p.pid}/status")).group(1)) for k in ("VmHWM", "VmRSS")}
        later = []
        if SECOND == "1" and not MAIN:
            two_airports(case, kind, tun, later.append)
        if SECOND == "1" and MAIN and "家宽" in kind:
            never, pick = got["www.paypal.com"], [x for x in api("/proxies")["proxies"]["美国家宽·手动"]["all"] if x.endswith(BACKUP)][-1]
            choose("美国家宽·手动", pick)
            got["www.paypal.com"] = fetch("www.paypal.com", tun)
            later.append(ok(case, "PayPal 没点过：打不开，不自己换到备用机场；点了备用机场的一个：走的就是它",
                            not never.startswith("node=") and got["www.paypal.com"] == "node=" + pick, [never, got["www.paypal.com"]]))
    finally:
        p.send_signal(signal.SIGTERM)
        try:
            p.wait(15)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        log.close()
    time.sleep(0.5)
    evs = events(evfile, since)
    asked = {}
    for x in evs:
        if x["kind"] == "dns":
            asked.setdefault(x["server"], set()).add(x["name"])
    wrong = sum(x["kind"] == "连到错的节点地址" for x in evs)
    leaked = {who: sorted(n for n in seen if any(n == c or n.endswith("." + c) for c in ("claude.ai", "anthropic.com", "stripe.com")))
              for who, seen in asked.items() if who != "境外DNS"}
    leaked = {k: v for k, v in leaked.items() if v}
    direct_hosts = sorted({x["host"] for x in evs if x["kind"] == "网站" and x["node"] == "direct"})
    rec = {"情形": case, "内核": CORE, "合成时的提示": warnings, "连得上的节点": f"{len(up)}/{len(nodes)}", "连到错地址的次数": wrong, "各网址": got,
           "各 DNS 收到的名字": {k: sorted(v)[:40] for k, v in asked.items()}, "直连的网站": direct_hosts, "内核当时的设置": listen, "内存 KiB": memory, "判断": []}
    print("  连得上的节点", rec["连得上的节点"], "；连到错地址", wrong, "次；内存（KiB）", memory, "；", json.dumps(got, ensure_ascii=False)[:400], flush=True)
    rec["判断"] += later
    add = rec["判断"].append
    if kind == "以前的做法":
        add(ok(case, "重现使用者遇到的问题：一个节点都连不上", not up and wrong > 0, {"连得上": len(up), "连到错地址": wrong}))
        return rec
    add(ok(case, "每个节点都连得上，没有连到错的地址", len(up) == len(nodes) and not wrong, {"连得上": len(up), "缺": sorted(set(names) - set(up))[:5]}))
    if not nodes:
        add(ok(case, "一个节点都没有：国外的都打不开，百度照常直连", got["www.baidu.com"] == "node=direct" and direct_hosts == ["www.baidu.com"]
               and not [h for h, x in got.items() if h != "www.baidu.com" and x.startswith("node=")], got))
        add(ok(case, "Claude 的网址没有交给国内、路由器、机场的 DNS", not leaked, leaked))
        return rec
    if kind.startswith(("扩展脚本", "Stash")):
        own = {"claude.ai": "新加坡", "www.paypal.com": "美国", "chatgpt.com": "台湾" if "家宽" in kind else "日本"}
        own.update({c: "新加坡" for c in CLAUDE})
        closed = {"claude.ai", "console.anthropic.com"} if LEAKY and STASH else set()       # 境外 DNS 直接连不上，打不开就算对
        add(ok(case, "Claude、PayPal、OpenAI 各走自己地区的节点" + ("（机场要求真实地址的两个 Claude 网址打不开也算）" if closed else ""),
               all(got[h].startswith("node=" + r) or h in closed and got[h] == "没查到地址" for h, r in own.items()), {h: got[h] for h in own}))
        add(ok(case, "百度直连", got["www.baidu.com"] == "node=direct", got["www.baidu.com"]))
        add(ok(case, "直连的只有百度", direct_hosts == ["www.baidu.com"], direct_hosts))
        add(ok(case, "Claude 的网址没有交给国内、路由器、机场的 DNS", not leaked, leaked))
        seen = asked.get("境外DNS", set())
        # Stash 的覆写不改机场的 nameserver：规则不认识的名字问的是机场配置里写的 DNS（使用者 12-22 放宽的），这里只看它经节点出去
        add(ok(case, "规则不认识的那个名字经节点出去" if STASH else "境外 DNS 收到了规则不认识的那个名字，并且只经节点去问",
               (STASH or UNKNOWN in seen) and got[UNKNOWN].startswith("node=") and got[UNKNOWN] != "node=direct"
               and (LEAKY and STASH or not any(x["kind"] == "境外DNS被直接连" for x in evs))
               and not any(x["kind"] == "dns" and x["server"] == "境外DNS" and x["via"].startswith("10.77.") for x in evs), sorted(seen)[:10]))
        if tun:
            add(ok(case, "路由器的 DNS 没收到任何查询（都被内核接过去了）", not asked.get("系统DNS"), sorted(asked.get("系统DNS", ()))[:10]))
    return rec


SCRIPTS = os.environ.get("FLCLASH_SCRIPTS", os.path.join(REPO, "dist", "flclash"))
SECOND = os.environ.get("SECOND", "")           # 1、过期：再加一个备用机场（只跑扩展脚本的两种）
MAIN = os.environ.get("MAIN", "")               # 空：主机场的订阅是空的（只跑扩展脚本的两种）
LEAKY = os.environ.get("LEAKY", "")             # 1：机场把 Claude 的网址写进要真实地址的名单，还给它们指定了国内的 DNS


def main():
    os.makedirs(OUT, exist_ok=True)
    style = os.environ.get("AIRPORT", "别名")
    conf, nodes, answers = airport(style)
    print(f"机场的写法：{style}（{STYLES[style]}）" + (f"；另有一个节点名一字不差的备用机场（SECOND={SECOND}）" if SECOND else ""), flush=True)
    write(os.path.join(OUT, "down.json"), "[]")
    if LEAKY:
        print("机场把 Claude 的网址写进要真实地址的名单，还给它们指定了国内的 DNS（LEAKY=1）", flush=True)
        conf["dns"]["fake-ip-filter"] += ["+.claude.ai", "+.anthropic.com"]
        conf["dns"].setdefault("nameserver-policy", {}).update({"+.claude.ai": ["223.5.5.5"], "+.anthropic.com": ["119.29.29.29"]})
    if MAIN:
        print("主机场的订阅里一个节点都没有（MAIN=空）", flush=True)
        conf, nodes = {"proxies": [], "proxy-groups": [], "rules": ["MATCH,DIRECT"]}, []
    if SECOND:
        nodes = [{**n, "name": n["name"] + MINE} for n in nodes]        # 这张表里写的是加了后缀的名字：App 里看到的、网站回答的都是它
        conf2, nodes2, plain2 = second_airport()
        if SECOND == "过期":
            conf2, nodes2 = "订阅已过期，请续费", []
        nodes, answers["普通"] = nodes + nodes2, {**answers["普通"], **plain2}
        answers["机场2"] = {f"y{j}.alias-two.example": f"198.51.100.{j + 11}" for j in range(3)}
        answers["别名"] = [*answers["别名"], *(x for x in answers["机场2"] if x not in plain2)]        # 普通 DNS 不认识的名字
        text2 = yaml.safe_dump(conf2, allow_unicode=True, sort_keys=False)
        text2, domains2 = renamed(text2) if STASH else (text2, "")
        write(os.path.join(OUT, "sub2.yaml"), text2)
        write(os.path.join(OUT, "domains2.txt"), domains2)
    evfile, spec = os.path.join(OUT, "events.jsonl"), os.path.join(OUT, "world.json")
    write(evfile, "")
    write(spec, json.dumps({"nodes": nodes, **answers}, ensure_ascii=False))
    etc = f"/etc/netns/{CLIENT}"
    world = None
    results = []
    try:
        for ns in (WORLD, CLIENT):
            sh("ip", "netns", "add", ns)
        sh("ip", "link", "add", "ndw0", "netns", WORLD, "type", "veth", "peer", "name", "ndc0", "netns", CLIENT)
        sh("ip", "-n", WORLD, "addr", "add", "10.77.0.1/24", "dev", "ndw0")
        sh("ip", "-n", CLIENT, "addr", "add", "10.77.0.2/24", "dev", "ndc0")
        for ns, dev in ((WORLD, "ndw0"), (CLIENT, "ndc0")):
            sh("ip", "-n", ns, "link", "set", "lo", "up")
            sh("ip", "-n", ns, "link", "set", dev, "up")
        for ip in WORLD_IPS + [f"198.51.100.{j + 1}" for j in range(5)] + [f"192.0.2.{j + 1}" for j in range(5)] + [f"198.51.100.{j + 11}" for j in range(3)] + [f"192.0.2.{j + 11}" for j in range(3)]:
            sh("ip", "-n", WORLD, "addr", "add", ip + "/32", "dev", "ndw0" if ip == ROUTER_DNS else "lo")
        sh("ip", "-n", CLIENT, "route", "add", "default", "via", "10.77.0.1")
        write(os.path.join(etc, "resolv.conf"), f"nameserver {ROUTER_DNS}\n")
        sub = os.path.join(OUT, "sub.yaml")
        write(sub, yaml.safe_dump(conf, allow_unicode=True, sort_keys=False))
        world = subprocess.Popen(["ip", "netns", "exec", WORLD, sys.executable, "-I", os.path.join(HERE, "nodedns_world.py"), evfile, spec, sub,
                                  *([os.path.join(OUT, x) for x in ("sub2.yaml", "down.json", "domains2.txt")] if SECOND else [])])
        end = time.time() + 20
        while "就绪" not in read(evfile):
            if world.poll() is not None or time.time() > end:
                raise RuntimeError("外面的世界没起来")
            time.sleep(0.2)
        fd = os.open(f"/var/run/netns/{CLIENT}", os.O_RDONLY)
        os.setns(fd, os.CLONE_NEWNET)          # 从这里起，这个程序自己也在“用户的机器”里
        os.close(fd)
        kinds = "Stash覆写家宽版,Stash覆写简易版" if STASH else "扩展脚本家宽版,扩展脚本简易版" if SECOND or MAIN else "机场原配置,以前的做法,扩展脚本家宽版,扩展脚本简易版"
        for kind in os.environ.get("KINDS", kinds).split(","):
            for tun in ((False,) if os.environ.get("ONLYPROXY") else (False, True)):
                results.append(run(kind, tun, conf, nodes, evfile))
    finally:
        if world is not None:
            world.terminate()
            world.wait(10)
        for ns in (WORLD, CLIENT):
            subprocess.run(["ip", "netns", "del", ns], check=False)
        if os.path.exists(os.path.join(etc, "resolv.conf")):
            os.remove(os.path.join(etc, "resolv.conf"))
            os.rmdir(etc)
        write(os.path.join(OUT, "report.json"),
              json.dumps({"内核": CORE, "机场的写法": style, "结果": results, "不通过": fails}, ensure_ascii=False, indent=1))
    print("不通过：", fails or "无")
    sys.exit(1 if fails else 0)


main()
