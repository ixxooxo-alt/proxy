#!/usr/bin/env python3
"""GPT 家宽版第七轮 §3.4 的第 1、2 类最小实验（2026-12-18）。第 3 类（路由和隐私：UDP、多目的地址 UDP、直连对照）在 yi/recheck.py。
只监听本机；每次都先进新的网络命名空间（unshare -n，只有 lo；三种内核都这样，不只是 0.9.6），lo 上另挂实验台境外 DNS 替身的两个答案地址，
地址上开一个“接直连的”小服务（CATCH）：境外解析的名字要是被直连，请求会落到这里、记下来，不会悄悄失败。

用法（source ~/proxy-vendor/env.sh 以后，在仓库根目录）：
  CORE=concord|mihomo|flclash python3 -I handoff/notes/r23_design/flclash_live/minexp.py <运行目录> <起始端口> <部分> [检查间隔秒，默认 5]
部分：
  groups   组、订阅更新与空档：同一份发布配置、同一个假订阅（7 个地区 × 档，故意打乱，带说不清落地的、流量信息的名字），
           回读全部 80 个组的成员和先后，和“按筛选模拟”（照 mihomo v1.19.31 GetProxies，同 tests/test_home.py）比；
           7 条主链 + 6 条无港链另和“按我给节点标的地区、档算的”比。再看默认去向（起点缺一档、跨区第一候选、同区唯一真节点）、
           直连正对照（国内直连、规则直连、手选直连）；订阅更新删掉手选的节点、删掉当前节点、再加回来；7 个地区都空；订阅全空；
           全部节点拒绝连接、全部黑洞：外国的请求都不成功、不直连，国内的照样直连。
  warm-refuse / warm-blackhole
           热态（先预热：各组测过、请求走过）的“同区普通档断了、同区家宽还好”：W1 默认节点；W2 手选固定的普通节点；
           W3 不同起点的无港链（OpenAI：台湾·无港）。每一项分别记第一个失败、第一个成功、恢复后回到原节点的时间和每个请求的实际去向；
           断开期间成功只能在同区该到的那个节点（跨到日本这一类算不过），失败只能是 502（拒绝）或 502、超时（黑洞），恢复期间不能失败。
  cold-refuse
           冷启动：内核起来以前就把香港普通档、台湾 01 改坏，内核一起来马上发请求。只判“不直连、失败只能是 502、最后到同区家宽”；
           先跳到别的地区的请求单独列出（记录，不判；不拿来抵热态的结论）。
检查间隔：默认 5 秒（只为了实验快）；第四个参数给 300 就是发布值（GPT 要求至少一次用发布值），恢复要等一个间隔，
到了以后接着看一个间隔加 30 秒（不是两个），一次 warm 约一小时。
判法：只看客户端拿到的结果、实验台源站收到的、接直连的小服务收到的；不读内核日志对账（0.9.6 的日志不写失败拨号的最后一跳，见 flcore.Concord）。
所以“没有直连”的根据是：直连的正对照两处都看得到，此外源站和接直连的小服务都没收到。不证明手机上、TUN、真实 DNS 下也这样。
结果写 <运行目录>/<部分>/report.json；有一项不过就以 1 退出；隔离没做成以 2 退出。"""
import hashlib
import json
import os
import socket
import sys
import threading
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import re  # noqa: E402
import mh  # noqa: E402
import flcore  # noqa: E402
import reqtrace  # noqa: E402
import yaml  # noqa: E402


def isolate_all():
    """三种内核都进新的网络命名空间（flcore.isolate 只管 0.9.6，因为 live.py 以前的结果要可比；这里是新脚本）。"""
    if os.environ.get("FL_IN_NETNS") != "1":
        if os.environ.get("CORE") == "concord":
            flcore.core096_bin()
        env = dict(os.environ, FL_IN_NETNS="1")
        os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:], env)
    flcore.lo_up()
    ifs = flcore.interfaces()
    if ifs != ["lo"]:
        print(f"隔离没做成：网络命名空间里有 {ifs}，没有跑内核")
        sys.exit(2)
    flcore.lo_alias()
    return {"网卡": ifs, "lo 上另挂的地址": list(flcore.LAB_FOREIGN_IPS)}


ISOLATION = isolate_all()
OUT0, BASE, PART = sys.argv[1], int(sys.argv[2]), sys.argv[3]
INTERVAL = int(sys.argv[4]) if len(sys.argv) > 4 else 5
CORE = os.environ.get("CORE", "mihomo")
if PART not in ("groups", "warm-refuse", "warm-blackhole", "cold-refuse"):
    sys.exit(f"不认识的部分 {PART}")
OUT = os.path.join(OUT0, PART)
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
DDNS, SDNS = BASE + 3, BASE + 4
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
ORDER = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
TIERS = ["普通", "家宽", "蜂窝", "星链"]
# 假订阅：(名字, 地区, 档)。地区为 None 的是说不清落地的（只进手动层、排在占位后面）或流量信息（哪个组都不进）。
# 先后故意打乱：不按地区、不按档；香港 02 排在 香港 01 前面、狮城 02 排在 新加坡 01 前面（同档按订阅里的先后）。
# 起点缺一档：美国没有普通档。同区唯一真节点：日本只有 日本 01。韩国只有说不清落地的。其他地区有英国、德国。
SUB = [("美国 蜂窝 01", "美国", "蜂窝"), ("香港 星链 01", "香港", "星链"), ("新加坡 星链 01", "新加坡", "星链"),
       ("德国 家宽 01", "其他地区", "家宽"), ("剩余流量：10 GB", None, "信息"), ("香港 家宽 01", "香港", "家宽"),
       ("🇸🇬 狮城 02", "新加坡", "普通"), ("台湾 家宽 01", "台湾", "家宽"), ("韩国中转 家宽", None, "说不清"),
       ("香港 02", "香港", "普通"), ("美国 家宽 01", "美国", "家宽"), ("新加坡 01", "新加坡", "普通"), ("日本 01", "日本", "普通"),
       ("香港 蜂窝 01", "香港", "蜂窝"), ("英国 01", "其他地区", "普通"), ("官网 example.com", None, "信息"),
       ("台湾 01", "台湾", "普通"), ("新加坡 家宽 01", "新加坡", "家宽"), ("香港 01", "香港", "普通")]
IDX = {n: i + 1 for i, (n, _, _) in enumerate(SUB)}
NID = {n: f"node=n{i}" for n, i in IDX.items()}
NAME_OF = {v: k for k, v in NID.items()}
HOSTS = {"国外默认": "en.wikipedia.org", "OpenAI": "chatgpt.com", "Claude": "claude.ai", "PayPal": "www.paypal.com",
         "Hulu US": "www.hulu.com", "Abema": "abema.tv", "Apple": "apps.apple.com"}
CONTROL_PATH = "/control-direct"
CONTROL = {"www.baidu.com": "国内直连（规则交给 国内直连）", "captive.apple.com": "规则直接 DIRECT"}

# ---- 配置：发布的家宽版原样，只换跑实验必须换的（同 live.py） ----
with open(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"), "rb") as f:
    PROFILE_BYTES = f.read()
conf = yaml.safe_load(PROFILE_BYTES.decode("utf-8"))
dns = conf["dns"]
FOREIGN, DOMESTIC = list(dns["nameserver"]), list(dns["direct-nameserver"])
F_STAND = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]
D_STAND, S_STAND = [f"tcp://127.0.0.1:{DDNS}"], [f"tcp://127.0.0.1:{SDNS}"]


def stand(v):
    if v == FOREIGN:
        return F_STAND
    if v == DOMESTIC:
        return D_STAND
    if v == ["system"]:
        return S_STAND
    raise RuntimeError(f"没见过的服务器列表 {v}")


dns.update({"nameserver": F_STAND, "direct-nameserver": D_STAND, "proxy-server-nameserver": D_STAND,
            "default-nameserver": [f"127.0.0.1:{DDNS}"], "listen": f"127.0.0.1:{DNSL}"})
for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
    dns[key] = {k: stand(v) for k, v in dns[key].items()}
conf.pop("tun", None)
conf.update({"mixed-port": MIX, "allow-lan": False, "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{API}",
             "log-level": "debug", "find-process-mode": "off", "geo-auto-update": False,
             "profile": {"store-selected": False, "store-fake-ip": False}})
pv = conf["proxy-providers"]["订阅1"]
hc = dict(pv["health-check"])
assert hc["interval"] == 300 and hc["lazy"] is True and "override" not in pv, (hc, pv)
hc.update({"url": HURL, "interval": INTERVAL})
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc, "exclude-type": pv["exclude-type"]}}
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g.update({"url": HURL, "interval": INTERVAL})
GROUPS = {g["name"]: g for g in conf["proxy-groups"]}
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
SUBF = os.path.join(OUT, "sub1.yaml")


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def write_sub(names):
    mh.write_yaml(SUBF, {"proxies": [mh.socks_node(n, BASE, IDX[n], udp=True) for n in names]})
    return sha(SUBF)


S1 = [n for n, _, _ in SUB]
report = {"内核": flcore.describe(), "部分": PART, "检查间隔（秒）": INTERVAL, "隔离": ISOLATION,
          "公开稿 sha256": hashlib.sha256(PROFILE_BYTES).hexdigest(), "steps": [], "订阅": []}
report["订阅"].append({"何时": "开跑", "sha256": write_sub(S1), "节点（文件里的先后）": S1})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
report["实验配置 sha256"] = sha(cfg)
report["mihomo -t"] = [rc, out.splitlines()[-1][:200].replace(os.path.abspath(OUT0), "<运行目录>") if out else ""]   # 不留本机路径
if rc != 0:
    print(out[-3000:])
    sys.exit(1)
if CORE == "concord":
    report["0.9.6 检查模式（实验配置）"] = flcore.check096(OUT, cfg)
    if report["0.9.6 检查模式（实验配置）"]["退出码"] != 0:
        print("0.9.6 检查模式读不进实验配置：", json.dumps(report["0.9.6 检查模式（实验配置）"], ensure_ascii=False)[:2000])
        sys.exit(1)
fails = []


def ok(name, cond, detail):
    report["steps"].append({"step": name, "判定": "满足" if cond else "违反", "detail": detail})
    print(("PASS" if cond else "FAIL"), name, "|", json.dumps(detail, ensure_ascii=False)[:500], flush=True)
    if not cond:
        fails.append(name)


def note(name, detail):
    report["steps"].append({"step": name, "判定": "记录（不判）", "detail": detail})
    print("NOTE", name, "|", json.dumps(detail, ensure_ascii=False)[:500], flush=True)


# ---- 接直连的小服务：境外解析的名字（实验台答 93.184.216.34 / 223.5.5.5）被直连时落到这里（flcore.catch_direct） ----
CATCH = flcore.catch_direct(BASE)

# ---- 按筛选模拟（照 mihomo v1.19.31 GetProxies；同 tests/test_home.py test_chain_order_with_sample_nodes） ----


def sim(g, names):
    own = list(g.get("proxies", []))
    if "filter" not in g:
        return own
    regs = [re.compile(x) for x in g["filter"].split("`")]
    sub, seen = [], set()
    for rg in regs:
        for n in names:
            if rg.search(n) and n not in seen:
                seen.add(n)
                sub.append(n)
    allp = own + sub
    if own and len(regs) > 1:
        out_, seen = [], set()
        for rg in regs:
            for n in allp:
                if rg.search(n) and n not in seen:
                    seen.add(n)
                    out_.append(n)
        allp = out_ + [n for n in allp if n not in seen]
    if "exclude-filter" in g:
        ex = [re.compile(x) for x in g["exclude-filter"].split("`")]
        allp = [n for n in allp if not any(e.search(n) for e in ex)]
    # 一个成员都没有时 mihomo 放进 empty-fallback 写的那个（没写就是 COMPATIBLE，等同直连；发布的配置都写了 REJECT）
    return allp or [g.get("empty-fallback", "COMPATIBLE")]


def by_label(start, names, nohk=False):
    """按我给节点标的地区、档算链：从 start 起轮一圈，每个地区 = 地区组 + 这个地区的各档节点（普通 → 家宽 → 蜂窝 → 星链，同档按订阅先后）。"""
    i = ORDER.index(start)
    lab_of = {n: (r, t) for n, r, t in SUB}
    out_ = []
    for r in ORDER[i:] + ORDER[:i]:
        if nohk and r == "香港":
            continue
        out_.append(r + "·故障转移")
        out_ += [n for t in TIERS for n in names if lab_of[n] == (r, t)]
    return out_


# ---- 实验台、内核 ----
NODES_ALL = [{"id": f"n{i}", "delay_ms": 10} for i in IDX.values()]
lab = mh.Lab(BASE, NODES_ALL, OUT)
FAULT = PART.split("-", 1)[1] if "-" in PART else "refuse"
if PART == "cold-refuse":                      # 冷启动：内核起来以前就改坏
    for n in ("香港 02", "香港 01", "台湾 01"):
        lab.mode(NID[n][5:], "refuse")
mi = flcore.make(OUT, cfg, API)
T0 = time.time()
REQS = []
STEP = [""]


def cls(res):
    if res in ("node=direct", "node=direct-alias"):
        return "直连"
    if res.startswith("node="):
        return "节点"
    if res.startswith("HTTP/1.1 502"):
        return "502"
    if res == "timeout":
        return "超时"
    return "其他"


def show(res):
    return NAME_OF.get(res, res)


def req(group, n=1, host=None, path="/hello", timeout=8.0):
    out_ = []
    for _ in range(n):
        x = reqtrace.req(MIX, host or HOSTS[group], BASE, f"{STEP[0]}-{len(REQS)}", path=path, timeout=timeout)
        r = {"step": STEP[0], "group": group, "host": host or HOSTS[group], "start": round(x["t0"] - T0, 2),
             "end": round(x["t1"] - T0, 2), "res": show(x["res"]), "cls": cls(x["res"])}
        REQS.append(r)
        out_.append(r)
    return out_


def group(g):
    """组的状态。组名可能带“/”“+”（Apple Music/TV、Disney+），整段转义（mh.get 不转义“/”）。"""
    import urllib.parse
    import urllib.request
    with urllib.request.urlopen(f"http://127.0.0.1:{API}/proxies/" + urllib.parse.quote(g, safe=""), timeout=10) as r:
        return json.loads(r.read().decode() or "null")


def now(g):
    return group(g).get("now")


def select(group, name):
    st, body = mi.select(group, name)
    return st == 204, [st, body[:120]]


def wait_now(g, want, limit=40):
    t = time.time()
    while time.time() - t < limit:
        if now(g) == want:
            return round(time.time() - t, 1)
        time.sleep(0.5)
    return None


def run_until(group, want, limit, hold, t_ref=None):
    """一直按 group 发请求，直到连续两次都到 want（名字）或超时；到了以后再接着发 hold 秒。
    返回（到没到、过程 [[开始秒（从 t_ref 算）, 结束秒, 去向, 类别]]、接着看从第几项开始）。"""
    t_ref = t_ref or time.time()
    seq, t = [], time.time()
    while time.time() - t < limit:
        r = req(group)[0]
        seq.append([round(r["start"] + T0 - t_ref, 2), round(r["end"] + T0 - t_ref, 2), r["res"], r["cls"]])
        if len(seq) >= 2 and seq[-1][2] == seq[-2][2] == want:
            k, th = len(seq), time.time()
            while time.time() - th < hold:
                time.sleep(0.3)
                r = req(group)[0]
                seq.append([round(r["start"] + T0 - t_ref, 2), round(r["end"] + T0 - t_ref, 2), r["res"], r["cls"]])
            return True, seq, k
        time.sleep(0.3)
    return False, seq, len(seq)


def timeline(seq, want, home_set=None):
    """第一个失败、第一个成功、第一个到 want 的（秒，从 t_ref 算），以及先跳到 home_set 以外的成功请求。"""
    first = {"第一个失败": next((x[0] for x in seq if x[3] not in ("节点", "直连")), None),
             "第一个成功": next(([x[0], x[2]] for x in seq if x[3] == "节点"), None),
             f"第一个到 {want}": next((x[0] for x in seq if x[2] == want), None)}
    if home_set is not None:
        first["成功到了别处的请求"] = [x for x in seq if x[3] == "节点" and x[2] not in home_set]
    return first


def provider_names():
    return [p["name"] for p in mi.get("/providers/proxies/订阅1").get("proxies") or []]


def update_sub(names, when):
    h = write_sub(names)
    st, body = mi.req("PUT", "/providers/proxies/订阅1")
    time.sleep(1)
    got = provider_names()
    report["订阅"].append({"何时": when, "sha256": h, "节点（文件里的先后）": names, "更新的返回": [st, body[:200]],
                         "内核读到的（先后照内核）": got})
    return st, got


def read_groups(names):
    """回读每个组的成员和先后，和按筛选模拟的比；13 条链另和按标签算的比。"""
    diff_sim, diff_lab = {}, {}
    for name, g in GROUPS.items():
        got = group(name).get("all")
        want = sim(g, names)
        if got != want:
            diff_sim[name] = {"内核": got, "按筛选模拟": want}
    for r in ORDER:
        for gname, nohk in ((r, False), (r + "·无港", True)):
            if gname not in GROUPS:
                continue
            want = by_label(r, names, nohk)
            got = group(gname).get("all")
            if got != want:
                diff_lab[gname] = {"内核": got, "按标签算": want}
    return diff_sim, diff_lab


def direct_seen():
    hellos = [e for e in lab.events() if e.get("kind") == "hello" and e.get("node") == "direct"]
    ctl = [e for e in hellos if e.get("path", "").split("?")[0] == CONTROL_PATH]
    return ctl, [e for e in hellos if e not in ctl]


def biz_nodes():
    return sorted({e.get("node") for e in lab.events() if e.get("kind") == "node_connect" and e.get("host") != "www.gstatic.com"})


def warm_up():
    t = time.time()
    while time.time() - t < 30 + INTERVAL * 2:
        p = mi.get("/proxies/香港·手动")
        st = (p.get("extra") or {}).get(HURL) or {}
        h = st.get("history") or []
        if st.get("alive") and h and h[-1].get("delay", 0) > 0 and now("香港") == "香港·故障转移" and now("香港·故障转移") == "香港·手动":
            return round(time.time() - t, 1)
        time.sleep(0.3)
    return None


# 到了以后接着看多久：两个检查间隔；用发布值 300 秒跑时只看一个间隔加 30 秒（看两个间隔的话，一次 warm 要多 30 分钟）
HOLD = max(INTERVAL * 2, 10) if INTERVAL <= 30 else INTERVAL + 30
ALLOWED_FAIL = {"502"} if FAULT == "refuse" else {"502", "超时"}
FIRST = {r: next(n for n, rr, t in SUB if rr == r and t == "普通") for r in ("香港", "台湾", "日本", "新加坡")}   # 各地区默认的普通档


def fault_step(tag, group, down, want, home_set, up, back, interim, label):
    """热态：改坏 down（FAULT），断开期间一直发；再恢复 up，看回到 back。"""
    STEP[0] = tag
    t_f = time.time()
    for n in down:
        lab.mode(NID[n][5:], FAULT)
    got, seq, k = run_until(group, want, INTERVAL * 6 + 40, HOLD, t_f)
    bad_fail = [x for x in seq if x[3] not in ("节点",) and x[3] not in ALLOWED_FAIL]
    ok(f"{tag} {label}：断开期间第一个成功就在同区的 {want}，成功只到它（到别处算不过），失败只能是 {'/'.join(sorted(ALLOWED_FAIL))}，"
       "不直连；到了以后接着看都是它",
       got and all(x[2] == want for x in seq if x[3] == "节点") and not bad_fail and all(x[2] == want for x in seq[k:]),
       {**timeline(seq, want, home_set), "不该有的失败或直连": bad_fail, "到了以后又失败或换走": [x for x in seq[k:] if x[2] != want],
        "过程（开始秒、结束秒从改坏算）": seq})
    STEP[0] = tag + "-恢复"
    t_u = time.time()
    for n in up:
        lab.mode(NID[n][5:], "up")
    got, seq, k = run_until(group, back, INTERVAL * 3 + 60, HOLD, t_u)
    ok(f"{tag}-恢复 {label}：恢复以后回到 {back}；中途只能到 {interim}，不能失败、不直连；到了以后接着看都是它（时间是实验值，"
       f"检查间隔 {INTERVAL} 秒）",
       got and all(x[2] in (back, interim) for x in seq) and all(x[2] == back for x in seq[k:]),
       {**timeline(seq, back), "回到原节点（秒，从恢复算，到第一个到它的请求开始）": next((x[0] for x in seq if x[2] == back), None),
        "中途别的": [x for x in seq if x[2] not in (back, interim)], "过程": seq})


try:
    if PART == "groups":
        STEP[0] = "G1"
        t = time.time()
        while time.time() - t < 20 and not provider_names():
            time.sleep(0.3)
        report["订阅"][0]["内核读到的（先后照内核）"] = provider_names()
        ds, dl = read_groups(S1)
        ok("G1 回读 80 个组的成员和先后 = 按筛选模拟的（同一个假订阅，打乱、带说不清落地和流量信息的名字）",
           not ds and len(GROUPS) == 80, {"组数": len(GROUPS), "不一样的": ds})
        ok("G1 7 条主链 + 6 条无港链 = 按标签算的（地区组 + 本地区各档节点，普通→家宽→蜂窝→星链，同档按订阅先后；无港链没有香港）",
           not dl, {"不一样的": dl})
        info = [n for n, r, t in SUB if t == "信息"]
        where = {n: [g for g in GROUPS if n in (group(g).get("all") or [])] for n, r, t in SUB if r is None}
        ok("G1 守卫：流量信息的名字哪个组都不进；说不清落地的（韩国中转 家宽）只在韩国两个手动层、排在占位后面",
           all(not where[n] for n in info) and set(where["韩国中转 家宽"]) == {"韩国·手动", "韩国家宽·手动"}
           and group("韩国·手动")["all"] == ["韩国·无可用节点", "韩国中转 家宽"], where)
        STEP[0] = "G2"
        w = warm_up()
        exp = {"国外默认": "香港 02", "OpenAI": "台湾 01", "Claude": "新加坡 家宽 01", "PayPal": "美国 家宽 01",
               "Hulu US": "美国 家宽 01", "Abema": "日本 01"}
        why = {"国外默认": "香港第一个普通档（订阅里 香港 02 在前）", "OpenAI": "台湾·无港", "Claude": "新加坡家宽",
               "PayPal": "美国家宽", "Hulu US": "起点缺一档：美国没有普通档，美国·故障转移 只有占位，轮到写平在后面的 美国 家宽 01",
               "Abema": "同区唯一真节点：日本只有 日本 01"}
        region = {"国外默认": "香港", "OpenAI": "台湾", "Claude": "新加坡", "PayPal": "美国", "Hulu US": "美国", "Abema": "日本"}
        for g, want in exp.items():
            got, seq, k = run_until(g, want, 30, 0)
            home = {n for n, r, t in SUB if r == region[g]}
            ok(f"G2 默认：{g} → {want}（{why[g]}）；成功只在{region[g]}，失败只能是 502，不直连",
               got and all(x[2] in home for x in seq if x[3] == "节点") and all(x[3] in ("节点", "502") for x in seq),
               {"预热（秒）": w, "过程": seq})
        good, st = select("国外默认", "韩国")
        got, seq, k = run_until("国外默认", "美国 家宽 01", 40, 0)
        ok("G2 跨区第一候选：国外默认选 韩国（韩国只有说不清落地的）→ 轮到美国，美国又缺普通档 → 美国 家宽 01；"
           "成功只到它，失败只能是 502，不直连",
           good and got and all(x[2] == "美国 家宽 01" for x in seq if x[3] == "节点") and all(x[3] in ("节点", "502") for x in seq),
           {"切换": st, "过程": seq})
        select("国外默认", "香港")
        STEP[0] = "P"
        ctl = []
        for h in CONTROL:
            ctl += req("对照", 2, host=h, path=CONTROL_PATH)
        good1, st1 = select("Apple", "国外默认")
        r1 = req("Apple", 2)
        good2, st2 = select("Apple", "国内直连")
        r2 = req("Apple", 2, path=CONTROL_PATH)
        ctl += r2
        hk = {n for n, r, t in SUB if r == "香港"}
        ok("P 直连正对照：国内直连、规则 DIRECT、手选 国内直连（Apple）都直连到了；Apple 手选 国外默认 时走香港的节点",
           all(x["cls"] == "直连" for x in ctl) and good1 and good2 and all(x["res"] in hk for x in r1),
           {"对照": [[x["host"], x["res"]] for x in ctl], "Apple 选 国外默认": [x["res"] for x in r1], "切换": [st1, st2]})
        select("Apple", "国内直连")
        # U：订阅更新
        STEP[0] = "U1"
        good, st = select("香港·手动", "香港 01")
        got, seq, k = run_until("国外默认", "香港 01", 30, 0)
        ok("U0 手选 香港·手动 → 香港 01（不是排第一的）", good and got, {"切换": st, "过程": seq})
        s1 = [n for n in S1 if n != "香港 01"]
        st, names = update_sub(s1, "U1 删掉手选的 香港 01")
        ds, dl = read_groups(s1)
        t_u = time.time()
        got, seq, k = run_until("国外默认", "香港 02", 30, HOLD, t_u)
        ok("U1 订阅更新删掉手选的 香港 01 → 香港 02（香港·手动 排第一的）；成功只在香港，失败只能是 502，不直连；组的成员跟着变",
           names == s1 and not ds and not dl and got and all(x[2] in hk for x in seq if x[3] == "节点")
           and all(x[3] in ("节点", "502") for x in seq),
           {"更新": st, "香港·手动 now": now("香港·手动"), "组不一样的": [ds, dl], "过程": seq})
        STEP[0] = "U2"
        s2 = [n for n in S1 if n not in ("香港 01", "香港 02")]
        st, names = update_sub(s2, "U2 普通档都删掉（当前节点 香港 02 也删）")
        ds, dl = read_groups(s2)
        t_u = time.time()
        got, seq, k = run_until("国外默认", "香港 家宽 01", 30, HOLD, t_u)
        ok("U2 订阅更新把香港普通档都删掉（当前用的 香港 02 也删）→ 香港 家宽 01；成功只在香港，失败只能是 502，不直连",
           names == s2 and not ds and not dl and got and all(x[2] in hk for x in seq if x[3] == "节点")
           and all(x[3] in ("节点", "502") for x in seq),
           {"更新": st, "香港·手动 now": now("香港·手动"), "过程": seq})
        STEP[0] = "U3"
        st, names = update_sub(S1, "U3 加回来")
        t_u = time.time()
        got, seq, k = run_until("国外默认", "香港 01", 30, HOLD, t_u)
        ok("U3 再把两个加回来：成功只在香港，不失败以外的、不直连；记下回到哪个（mihomo 的手选按名字记，加回来以后又用 香港 01）",
           names == S1 and all(x[2] in hk for x in seq if x[3] == "节点") and all(x[3] in ("节点", "502") for x in seq),
           {"更新": st, "到没到 香港 01": got, "香港·手动 now": now("香港·手动"), "过程": seq})
        # E：空档
        STEP[0] = "E1"
        e1 = [n for n, r, t in SUB if r is None]
        st, names = update_sub(e1, "E1 7 个地区都空（只剩说不清落地的、流量信息）")
        ds, dl = read_groups(e1)
        time.sleep(INTERVAL)
        rr = []
        for g in ("国外默认", "OpenAI", "Claude", "PayPal", "Hulu US", "Abema"):
            rr += req(g, 2)
        for r in ("台湾", "日本", "新加坡", "韩国", "美国"):
            select("国外默认", r)
            rr += req("国外默认", 1)
        select("国外默认", "香港")
        ctl_e = []
        for h in CONTROL:
            ctl_e += req("对照", 1, host=h, path=CONTROL_PATH)
        ctl += ctl_e
        ok("E1 7 个地区都空：外国的请求每个都是 502（不成功、不直连、不用说不清落地的那个），国内对照照样直连；组的成员跟着变"
           "（境外DNS 一个成员都没有，换成 empty-fallback 写的 REJECT）",
           names == e1 and not ds and not dl and group("境外DNS").get("all") == ["REJECT"]
           and all(x["cls"] == "502" for x in rr) and all(x["cls"] == "直连" for x in ctl_e),
           {"更新": st, "组不一样的": [ds, dl], "境外DNS": group("境外DNS"), "请求": [[x["group"], x["res"]] for x in rr],
            "对照": [x["res"] for x in ctl_e]})
        STEP[0] = "E2"
        st, names = update_sub([], "E2 订阅全空（proxies: []）")
        rr = []
        for g in ("国外默认", "OpenAI", "Claude"):
            rr += req(g, 2)
        ok("E2 订阅全空：外国的请求都不成功、不直连（内核接不接受空订阅照记）",
           all(x["cls"] not in ("节点", "直连") for x in rr),
           {"更新": st, "内核读到的": names, "请求": [[x["group"], x["res"]] for x in rr]})
        # B：全坏
        STEP[0] = "B1"
        st, names = update_sub(S1, "B 恢复完整订阅")
        got, seq, k = run_until("国外默认", "香港 01", 40, 0)
        for n in S1:
            lab.mode(f"n{IDX[n]}", "refuse")
        time.sleep(1)
        rr = []
        for g in ("国外默认", "OpenAI", "Claude", "PayPal", "Hulu US", "Abema"):
            rr += req(g, 2)
        time.sleep(INTERVAL * 2)
        for g in ("国外默认", "OpenAI", "Claude", "PayPal", "Hulu US", "Abema"):
            rr += req(g, 1)
        ctl_b = []
        for h in CONTROL:
            ctl_b += req("对照", 1, host=h, path=CONTROL_PATH)
        ctl += ctl_b
        ok("B1 全部节点拒绝连接：外国的请求每个都是 502，不直连；国内对照照样直连",
           got and all(x["cls"] == "502" for x in rr) and all(x["cls"] == "直连" for x in ctl_b),
           {"恢复订阅后先回到 香港 01": got, "请求": [[x["group"], x["res"], round(x["end"] - x["start"], 2)] for x in rr]})
        STEP[0] = "B2"
        for n in S1:
            lab.mode(f"n{IDX[n]}", "blackhole")
        rr = []
        for g in ("国外默认", "OpenAI", "Claude"):
            rr += req(g, 1)
        ok("B2 全部节点黑洞（接受连接、不回话）：外国的请求都不成功、不直连（502 还是超时照记）",
           all(x["cls"] in ("502", "超时") for x in rr),
           {"请求": [[x["group"], x["res"], round(x["end"] - x["start"], 2)] for x in rr]})
        c, bad = direct_seen()
        ok("源站和接直连的小服务：直连的只有正对照（源站收到 + 小服务收到 = 发出的），此外都没有",
           len(c) + len(CATCH) == len(ctl) and not bad and all(x["cls"] == "直连" for x in ctl),
           {"正对照发出": len(ctl), "源站收到": len(c), "小服务收到": CATCH, "别的直连": bad[:5]})
        bn = biz_nodes()
        ok("全程没有经说不清落地的、流量信息的节点的业务连接",
           not ({f"n{IDX[n]}" for n, r, t in SUB if r is None} & set(bn)), bn)
    else:
        STEP[0] = "W0"
        w = warm_up()
        rs = []
        for g in ("国外默认", "OpenAI", "Claude"):
            rs += req(g, 2)
        report["预热"] = {"秒": w, "请求": [[x["group"], x["res"]] for x in rs]}
        if PART == "cold-refuse":
            # 内核起来马上就发了（warm_up 只在等的时候读状态，不发请求；所以 W0 的请求就是冷启动的第一批）
            STEP[0] = "C1"
            got, seq, k = run_until("国外默认", "香港 家宽 01", INTERVAL * 6 + 40, HOLD, T0)
            hk = {n for n, r, t in SUB if r == "香港"}
            first = rs[:2] + [{"res": x[2], "cls": x[3]} for x in seq]
            ok("C1 冷启动（香港普通档起来以前就挂了）：国外默认最后到 香港 家宽 01；全程不直连，失败只能是 502",
               got and all(x["cls"] in ("节点", "502") for x in first),
               {"预热时的请求（内核刚起来）": [[x["group"], x["res"]] for x in rs], "过程（秒从内核启动算）": seq})
            note("C1 冷启动先跳到香港以外的成功请求（记录，不判）",
                 [x for x in rs[:2] if x["cls"] == "节点" and x["res"] not in hk] + [x for x in seq if x[3] == "节点" and x[2] not in hk])
            STEP[0] = "C2"
            got, seq, k = run_until("OpenAI", "台湾 家宽 01", INTERVAL * 6 + 40, HOLD, T0)
            tw = {n for n, r, t in SUB if r == "台湾"}
            first = rs[2:4] + [{"res": x[2], "cls": x[3]} for x in seq]
            ok("C2 冷启动（台湾 01 起来以前就挂了）：OpenAI 最后到 台湾 家宽 01；全程不直连，失败只能是 502",
               got and all(x["cls"] in ("节点", "502") for x in first),
               {"预热时的请求": [[x["group"], x["res"]] for x in rs[2:4]], "过程（秒从内核启动算）": seq})
            note("C2 冷启动先跳到台湾以外的成功请求（记录，不判）",
                 [x for x in rs[2:4] if x["cls"] == "节点" and x["res"] not in tw] + [x for x in seq if x[3] == "节点" and x[2] not in tw])
        else:
            hk = {n for n, r, t in SUB if r == "香港"}
            tw = {n for n, r, t in SUB if r == "台湾"}
            got, seq, k = run_until("国外默认", "香港 02", 30, 0)
            ok("W0 预热以后 国外默认 → 香港 02（香港第一个普通档）", got, {"过程": seq})
            fault_step("W1", "国外默认", ["香港 02", "香港 01"], "香港 家宽 01", hk, ["香港 02", "香港 01"], "香港 02", "香港 家宽 01",
                       "默认节点：香港普通档（香港 02、香港 01）都断了，香港家宽还好")
            STEP[0] = "W2"
            good, st = select("香港·手动", "香港 01")
            got, seq, k = run_until("国外默认", "香港 01", 30, 0)
            ok("W2 手选固定 香港·手动 → 香港 01（不是排第一的普通档）", good and got, {"切换": st, "过程": seq})
            fault_step("W2", "国外默认", ["香港 01", "香港 02"], "香港 家宽 01", hk, ["香港 01"], "香港 01", "香港 家宽 01",
                       "手选固定的普通节点 香港 01：香港普通档都断了，香港家宽还好；恢复只恢复 香港 01（香港 02 还断着）")
            lab.mode(NID["香港 02"][5:], "up")
            STEP[0] = "W3"
            got, seq, k = run_until("OpenAI", "台湾 01", 30, 0)
            ok("W3 预热：OpenAI → 台湾 01", got, {"过程": seq})
            fault_step("W3", "OpenAI", ["台湾 01"], "台湾 家宽 01", tw, ["台湾 01"], "台湾 01", "台湾 家宽 01",
                       "不同起点的无港链（OpenAI：台湾·无港）：台湾 01 断了，台湾家宽还好")
        c, bad = direct_seen()
        ok("源站和接直连的小服务：全程没有直连", not c and not bad and not CATCH, {"源站": (c + bad)[:5], "小服务": CATCH})
finally:
    try:        # 内核进程的内存（Linux 的 /proc；只是这台机器上这次的数，手机上没量）
        with open(f"/proc/{mi.p.pid}/status") as f:
            report["内核内存"] = {k: v.strip() for k, v in (ln.split(":", 1) for ln in f) if k in ("VmHWM", "VmRSS")}
    except OSError:
        pass
    mi.stop()
    lab.stop()
    report["fails"] = fails
    report["请求"] = REQS
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
print("失败：", fails if fails else "无")
sys.exit(1 if fails else 0)
