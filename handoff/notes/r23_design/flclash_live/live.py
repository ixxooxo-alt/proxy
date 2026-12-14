#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）用官方内核 v1.19.31 实跑（2026-12-13）。只监听 127.0.0.1，不碰真实网络和节点。
用生成器写出的 dist/mihomo/mihomo-jiakuan-profile.yaml，策略组和规则原样不动，只换掉跑实验必须换的
（做法同 handoff/notes/simple_mihomo/scripts/e6_simple_dist.py，实验台也用那里的 lab.py、mh.py）：
  - 订阅换成本机文件，节点是实验台的 SOCKS5（名字见 NODES；订阅里故意不按档排；没有韩国节点，看空地区）；
  - 健康检查地址改成 http（实验台没有 TLS）；
  - 检查间隔：订阅上和组上都从 300 秒（2026-12-14 前是 480 秒）缩成 INTERVAL 秒。只为了实验快，切换的先后不变，切换要多久要按实际间隔算；
  - DNS 服务器换成本机替身，端口、控制口只开在 127.0.0.1；不记住选择（store-selected 关）；GEO 数据不自动更新。
看的东西：各组的成员和先后；默认走哪个节点；手选的节点挂了按 普通 → 家宽 → 蜂窝 → 星链 换、恢复后换回；
整个地区挂了轮到下一个地区；Claude 的家宽组全挂了连不上、不直连；只有名字说不清落地的节点的地区（韩国）没点过时用占位、
连接失败，不会用上那个节点（审核第 1 轮 F01，2026-12-14）。
2026-12-14 审核第 1 轮 F09 以后：有一项不过就以非零退出；记录的就是判断用的那批请求；“连不上”要很快失败（不是等超时）。
用法（source ~/proxy-vendor/env.sh 以后，在仓库根目录）：python3 -I handoff/notes/r23_design/flclash_live/live.py <运行目录> <base_port>
  起始端口请选 32768 以下：节点“挂掉”时实验台关掉它的端口、恢复时再打开，Linux 默认把 32768–60999 分给临时连接，中间可能被占用（2026-12-14 两次因此没跑完）。
2026-12-14 起另设 CORE=flclash、FLCLASH_CORE_BIN=<FlClashCore> 就换成 FlClash 0.9.5 自带的内核跑（flcore.py；配置检查 -t 仍用 MIHOMO_BIN）。"""
import json
import re
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh  # noqa: E402
import flcore  # noqa: E402  CORE=flclash 时换成 FlClash 0.9.5 自带的内核
import yaml  # noqa: E402

OUT, BASE = sys.argv[1], int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
DDNS, SDNS = BASE + 3, BASE + 4
INTERVAL = 5
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
# (名字, 编号, 延迟 ms)。订阅里的先后故意打乱：香港先列蜂窝、家宽，再列普通
NODES = [("香港 蜂窝 01", 1, 10), ("香港 家宽 01", 2, 10), ("香港 01", 3, 10), ("香港 02", 4, 10),
         ("新加坡 星链 01", 5, 10), ("新加坡 家宽 01", 6, 10),
         ("台湾 家宽 01", 7, 10), ("台湾 01", 8, 10),
         ("日本 01", 9, 10), ("美国 家宽 01", 10, 10), ("英国 01", 11, 10),
         ("韩国中转 家宽", 12, 10)]     # 名字说不清落地（只进手动层、排在占位后面）；韩国没有别的节点
NID = {n: f"n{i}" for n, i, _ in NODES}
HOSTS = {"国外默认": "en.wikipedia.org", "Claude": "claude.ai", "OpenAI": "chatgpt.com", "PayPal": "www.paypal.com"}

with open(os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml"), encoding="utf-8") as f:
    conf = yaml.safe_load(f)
dns = conf["dns"]
FOREIGN = list(dns["nameserver"])
assert all(u.endswith("#" + DNS_GROUP) for u in FOREIGN), FOREIGN
F_STAND = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]
D_STAND = [f"tcp://127.0.0.1:{DDNS}"]
S_STAND = [f"tcp://127.0.0.1:{SDNS}"]
DOMESTIC = list(dns["direct-nameserver"])


def stand(v):
    if v == FOREIGN:
        return F_STAND
    if v == DOMESTIC:
        return D_STAND
    if v == ["system"]:
        return S_STAND
    raise RuntimeError(f"没见过的服务器列表 {v}")


dns["nameserver"] = F_STAND
dns["direct-nameserver"] = D_STAND
dns["proxy-server-nameserver"] = D_STAND
dns["default-nameserver"] = [f"127.0.0.1:{DDNS}"]
for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
    dns[key] = {k: stand(v) for k, v in dns[key].items()}
dns["listen"] = f"127.0.0.1:{DNSL}"
conf.pop("tun", None)
conf.update({"mixed-port": MIX, "allow-lan": False, "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{API}",
             "log-level": "debug", "find-process-mode": "off", "geo-auto-update": False,
             "profile": {"store-selected": False, "store-fake-ip": False}})
pv = conf["proxy-providers"]["订阅1"]
hc = dict(pv["health-check"])
assert hc["interval"] == 300 and hc["lazy"] is True, hc   # 2026-12-14 前是 480
hc.update({"url": HURL, "interval": INTERVAL})
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                    "exclude-type": pv["exclude-type"], "override": pv["override"]}}
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g["url"] = HURL
        g["interval"] = INTERVAL
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
mh.write_yaml(os.path.join(OUT, "sub1.yaml"), {"proxies": [mh.socks_node(n, BASE, i, udp=True) for n, i, _ in NODES]})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
print("mihomo -t：", rc, out.splitlines()[-1][:200])
if rc != 0:
    print(out[-3000:])
    sys.exit(1)

report = {"内核": flcore.describe(), "mihomo_t": [rc, out.splitlines()[-1][:200]], "steps": []}
fails = []


def ok(name, cond, detail):
    report["steps"].append({"step": name, "ok": bool(cond), "detail": detail})
    print(("PASS" if cond else "FAIL"), name, "|", json.dumps(detail, ensure_ascii=False)[:400], flush=True)
    if not cond:
        fails.append(name)


lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], OUT)
mi = flcore.make(OUT, cfg, API)
T0 = time.time()


def n6_tested_since(t0):
    """mihomo 记下的、t0 以后对“新加坡 家宽 01”的测速次数（含失败的）"""
    from datetime import datetime
    n = 0
    for h in mi.get("/providers/proxies/订阅1/新加坡 家宽 01").get("history") or []:
        ts = re.sub(r"(\.\d{6})\d*", r"\1", h["time"]).replace("Z", "+00:00")
        if datetime.fromisoformat(ts).timestamp() >= t0:
            n += 1
    return n


def now(g):
    return mi.group(g).get("now")


def wait_now(g, want, limit=40):
    t = time.time()
    while time.time() - t < limit:
        if now(g) == want:
            return round(time.time() - t, 1)
        time.sleep(0.5)
    return None


def req(group, n=1):
    """按规则会落到 group 的主机发 n 个请求（每个新连接）。结果：node=nX（哪个节点转来的）、node=direct（直连）或失败。"""
    return [mh.http_via_proxy(MIX, HOSTS[group], BASE, timeout=8.0)[0] for _ in range(n)]


def all_of(g):
    return mi.group(g).get("all")


def settle(group, want, limit):
    """一直按 group 发请求，直到连续两次都是 want 或超时。返回（是否到了、过程）。
    过程里记每个请求的结果，用来看中途有没有先跳到别的地区（见 D、E 的说明）。"""
    seq, t = [], time.time()
    while time.time() - t < limit:
        seq.append([round(time.time() - t, 1), req(group)[0]])
        if len(seq) >= 2 and seq[-1][1] == seq[-2][1] == want:
            return True, seq
        time.sleep(0.3)
    return False, seq


def detour(seq, own):
    """过程里不是 own 这几个节点、也不是失败的请求：先跳到了别的地区。"""
    return [x for x in seq if x[1].startswith("node=") and x[1] not in own]


try:
    time.sleep(4)
    # A. 成员和先后
    want_all = {
        "香港·手动": ["香港 01", "香港 02", "香港 家宽 01", "香港 蜂窝 01", "香港·无可用节点"],
        "香港·故障转移": ["香港·手动", "香港 01", "香港 02", "香港 家宽 01", "香港 蜂窝 01"],
        "新加坡家宽·手动": ["新加坡 家宽 01", "新加坡 星链 01", "新加坡·无可用节点"],
        "新加坡家宽": ["新加坡家宽·手动", "新加坡 家宽 01", "新加坡 星链 01"],
        "台湾家宽": ["台湾家宽·手动", "台湾 家宽 01"],
        # 2026-12-14 起手动层有占位（排在名字只指向这个地区的节点后面），名字说不清落地的排在占位后面
        "韩国·手动": ["韩国·无可用节点", "韩国中转 家宽"], "韩国家宽·手动": ["韩国·无可用节点", "韩国中转 家宽"],
        "韩国·故障转移": ["韩国·手动"], "韩国家宽": ["韩国家宽·手动"],
        "其他地区·手动": ["英国 01", "其他地区·无可用节点"],
        # 2026-12-14 起：香港的各档节点直接排在 香港·故障转移 后面（筛选同 香港·故障转移），其余地区组按原来的先后排在最后
        "香港": ["香港·故障转移", "香港 01", "香港 02", "香港 家宽 01", "香港 蜂窝 01",
               "台湾·故障转移", "日本·故障转移", "新加坡·故障转移", "韩国·故障转移", "美国·故障转移", "其他地区·故障转移"],
        "台湾·无港": ["台湾·故障转移", "台湾 01", "台湾 家宽 01",
                  "日本·故障转移", "新加坡·故障转移", "韩国·故障转移", "美国·故障转移", "其他地区·故障转移"],
    }
    for g, w in want_all.items():
        a = all_of(g)
        ok(f"A 成员 {g}", a == w, a)
    # A2. 没点过时用排第一的：韩国只有说不清落地的节点，排第一的是占位
    for g in ("韩国·手动", "韩国家宽·手动"):
        ok(f"A2 {g} 没点过 → 占位（不是 韩国中转 家宽）", now(g) == "韩国·无可用节点", now(g))
    hidden = {g: mi.group(g).get("hidden") for g in ["香港·故障转移", "新加坡家宽", "香港", "台湾·无港", DNS_GROUP, "香港·手动", "Claude"]}
    ok("A 藏起来的组", hidden == {"香港·故障转移": True, "新加坡家宽": True, "香港": True, "台湾·无港": True, DNS_GROUP: True,
                            "香港·手动": None, "Claude": None} or all(hidden[k] for k in ["香港·故障转移", "新加坡家宽", "香港", "台湾·无港", DNS_GROUP])
       and not any(hidden[k] for k in ["香港·手动", "Claude"]), hidden)
    # B. 默认走哪里（各组第一次检查之后）
    time.sleep(2)
    r = req("国外默认", 2)
    ok("B 国外默认 → 香港 01", r == ["node=n3"] * 2, {"res": r, "now": [now(x) for x in ["国外默认", "香港", "香港·故障转移", "香港·手动"]]})
    r = req("Claude", 2)
    ok("B Claude → 新加坡 家宽 01", r == ["node=n6"] * 2, {"res": r, "now": [now(x) for x in ["Claude", "新加坡家宽", "新加坡家宽·手动"]]})
    r = req("OpenAI", 2)
    ok("B OpenAI → 台湾 01（不轮香港，首选台湾）", r == ["node=n8"] * 2, {"res": r, "now": [now(x) for x in ["OpenAI", "台湾·无港"]]})
    r = req("PayPal", 2)
    ok("B PayPal → 美国 家宽 01", r == ["node=n10"] * 2, {"res": r, "now": [now(x) for x in ["PayPal", "美国家宽"]]})
    # C. 手选
    mi.select("香港·手动", "香港 02")
    ok("C 手选 香港 02", req("国外默认", 2) == ["node=n4"] * 2, now("香港·故障转移"))
    # D–G. 手选的挂了按档换，恢复后换回
    # D、E 期间一直发请求。第二次实跑（live2）发现：节点刚挂时，香港·故障转移 和外面一层的 香港（一串）同时因为连接失败
    # 立即重测（groupbase.go onDialFailed）；外层测 香港·故障转移 时它若还指着挂了的节点，外层就先换到 台湾·故障转移。
    # 2026-12-14 使用者定：链里在 香港·故障转移 后面直接排上香港的各档节点（race2.py 实测 0/8 再跳）。所以从这天起
    # D、E 要求全程不跳出香港；仍是一直发请求、到连续两次是目标为止（外层可能先直接用香港的节点，再回到 香港·故障转移）。
    hk = {"node=n1", "node=n2", "node=n3", "node=n4"}
    lab.mode("n4", "refuse")
    got, seq = settle("国外默认", "node=n3", INTERVAL * 4)
    ok("D 手选的挂了 → 最后到普通档的 香港 01，全程不失败、不直连、不跳出香港",
       got and all(x[1].startswith("node=") and x[1] != "node=direct" for x in seq) and not detour(seq, hk),
       {"跳出香港": detour(seq, hk), "过程": seq})
    lab.mode("n3", "refuse")
    got, seq = settle("国外默认", "node=n2", INTERVAL * 4)
    ok("E 普通档全挂 → 最后到家宽档（跳过同样挂了的 香港 02），全程不失败、不直连、不跳出香港",
       got and all(x[1].startswith("node=") and x[1] != "node=direct" for x in seq) and not detour(seq, hk),
       {"跳出香港": detour(seq, hk), "过程": seq})
    lab.mode("n3", "up")
    t = wait_now("香港·故障转移", "香港 01")
    ok("F 普通档恢复 → 换回 香港 01", t is not None and req("国外默认", 2) == ["node=n3"] * 2, {"秒": t})
    lab.mode("n4", "up")
    t = wait_now("香港·故障转移", "香港·手动")
    ok("G 手选的恢复 → 换回手选的 香港 02", t is not None and req("国外默认", 2) == ["node=n4"] * 2, {"秒": t})
    # H–I. 整个地区挂了轮到下一个地区，恢复后回来
    for n in ("n1", "n2", "n3", "n4"):
        lab.mode(n, "refuse")
    t = wait_now("香港", "台湾·故障转移", 60)
    r = req("国外默认", 3)
    ok("H 香港全挂 → 轮到台湾（台湾 01）", t is not None and r == ["node=n8"] * 3, {"秒": t, "res": r})
    for n in ("n1", "n2", "n3", "n4"):
        lab.mode(n, "up")
    t = wait_now("香港", "香港·故障转移", 60)
    ok("I 香港恢复 → 回到香港", t is not None and req("国外默认", 2) == ["node=n4"] * 2, {"秒": t})
    # J–K. Claude 的家宽组：按档换；全挂了连不上，不直连、不跨地区
    # 这时 Claude 已经闲了好几个检查间隔。组上 lazy：没用到的组不测，组自己写的成员（新加坡家宽·手动）的状态不更新
    time.sleep(INTERVAL * 2)
    lab.mode("n6", "refuse")
    tj = time.time()
    t = wait_now("新加坡家宽", "新加坡 星链 01", INTERVAL * 4)
    # 审核第 1 轮 F09：这一步只看到“没换”，不说明“没测”。另记这段时间里 mihomo 测了 n6 几次：
    # n6 是拒绝连接，测的请求到不了本机，所以从 mihomo 的 /providers/proxies/订阅1/<节点> 读 history（订阅里的节点不在 /proxies 里）（adapter.go URLTest 每测一次记一条，
    # 失败的也记，最多留 10 条）
    n6_tests = n6_tested_since(tj)
    ok("J1 Claude 闲着时家宽档挂了：不发请求时组没换（lazy；只看到没换，不说明没测）", t is None,
       {"等了秒": INTERVAL * 4, "这段时间 mihomo 测 n6 的次数（history）": n6_tests,
        "n6 history 总条数（对照：不是读不到）": len(mi.get("/providers/proxies/订阅1/新加坡 家宽 01").get("history") or []),
        "now": [now(x) for x in ["新加坡家宽", "新加坡家宽·手动"]]})
    # 有请求进来以后换到星链档。n6 是“拒绝连接”：mihomo 遇到拒绝连接会让组马上重测（groupbase.go onDialFailed），
    # 不是凑满 max-failed-times（3）次；这一步不证明“3 次失败”那条路（审核第 1 轮 F09）
    series, t1 = [], time.time()
    while time.time() - t1 < 40:
        r = req("Claude")[0]
        series.append([round(time.time() - t1, 1), r, now("新加坡家宽")])
        if r == "node=n5":
            break
        time.sleep(0.5)
    bad = [x for x in series if x[1] != "node=n5"]
    ok("J2 有请求进来以后换到星链档（新加坡 星链 01）", series and series[-1][1] == "node=n5" and all(not x[1].startswith("node=") for x in bad),
       {"换走前失败的请求数": len(bad), "用时秒": series[-1][0] if series else None, "过程": series})
    lab.mode("n5", "refuse")
    time.sleep(INTERVAL * 3)
    r = req("Claude", 4)
    ok("K 新加坡家宽、星链都挂了 → Claude 连不上、很快失败（不直连、不换到别的地区、不是等超时）",
       all(not x.startswith("node=") and x != "timeout" for x in r), {"res": r, "now": [now(x) for x in ["新加坡家宽", "新加坡家宽·手动"]]})
    # K2. PayPal 同理（2026-12-14 借独立稿“Claude、PayPal 全断不直连”的检查）：美国家宽只有 美国 家宽 01
    lab.mode("n10", "refuse")
    req("PayPal", 2)          # 让组用上（lazy），再等几个检查间隔
    time.sleep(INTERVAL * 3)
    r = req("PayPal", 4)
    ok("K2 美国家宽档全挂了 → PayPal 连不上、很快失败（不直连、不换到别的地区、不是等超时）",
       all(not x.startswith("node=") and x != "timeout" for x in r), {"res": r, "now": [now(x) for x in ["美国家宽", "美国家宽·手动"]]})
    lab.mode("n10", "up")
    t = wait_now("美国家宽", "美国家宽·手动")
    ok("K3 恢复以后 PayPal → 美国 家宽 01", t is not None and req("PayPal", 2) == ["node=n10"] * 2, {"秒": t})
    # L. 只有名字说不清落地的节点的地区：没点过时用占位，连不上（2026-12-13 起是“拒绝”，2026-12-14 起是占位）
    mi.select("Claude", "韩国家宽")
    time.sleep(1)
    r = req("Claude", 2)
    ok("L Claude 选 韩国家宽（韩国只有 韩国中转 家宽，没点过）→ 连不上、很快失败，不直连、不用那个节点",
       all(not x.startswith("node=") and x != "timeout" for x in r), {"res": r, "now": [now(x) for x in ["韩国家宽", "韩国家宽·手动"]]})
    lab.mode("n5", "up")
    lab.mode("n6", "up")
    mi.select("Claude", "新加坡家宽")
    t = wait_now("新加坡家宽", "新加坡家宽·手动")
    ok("M 恢复以后 Claude → 新加坡 家宽 01", t is not None and req("Claude", 2) == ["node=n6"] * 2, {"秒": t})
    # N. 国外默认选“韩国”：韩国没有节点，轮到美国
    mi.select("国外默认", "韩国")
    t = wait_now("韩国", "美国·故障转移", 60)
    r = req("国外默认", 2)
    ok("N 国外默认选 韩国（没有节点）→ 轮到美国（美国 家宽 01）", t is not None and r == ["node=n10"] * 2, {"秒": t, "res": r})
    seen = [e.get("node") for e in lab.events() if e.get("kind") not in ("probe",)]
    ok("全程没有直连到源站的连接", "direct" not in seen, sorted(set(x for x in seen if x)))
    # 审核第 1 轮 F09：替身 DNS 有的名字答的不是本机地址，选了直连但没到源站的连接上面那条看不到。
    # 这里直接读 mihomo 自己的日志：每个连接选中的出口写在 “using …”、拨号失败写在 “dial …”，有 DIRECT 就算错。
    with open(os.path.join(OUT, "mihomo.log"), encoding="utf-8", errors="replace") as f:
        mlog = [x for x in f if "[TCP]" in x or "[UDP]" in x]
    direct = [x.strip()[-200:] for x in mlog if re.search(r"using (DIRECT|国内直连)|\[DIRECT\]|dial (DIRECT|国内直连) ", x)]
    ok("mihomo 日志里没有一个连接选到直连（含没到源站的）", not direct and len(mlog) > 20,
       {"日志里的连接行": len(mlog), "选到直连的": direct[:5]})
    # 业务连接 = 节点收到的、去测试网站以外的主机的连接（去 www.gstatic.com 的是健康检查：订阅上的检查会测订阅里的每个节点）
    biz = sorted({e.get("node") for e in lab.events() if e.get("kind") == "node_connect" and e.get("host") != "www.gstatic.com"})
    ok("全程没有经 韩国中转 家宽（n12）的业务连接（它只有点了才用；健康检查不算）", "n12" not in biz, biz)
finally:
    mi.stop()
    lab.stop()
    report["fails"] = fails
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
print("失败：", fails if fails else "无")
sys.exit(1 if fails else 0)
