#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）用官方内核 v1.19.31 实跑（2026-12-13）。只监听 127.0.0.1，不碰真实网络和节点。
用生成器写出的 dist/mihomo/mihomo-jiakuan-profile.yaml，策略组和规则原样不动，只换掉跑实验必须换的
（做法同 handoff/notes/simple_mihomo/scripts/e6_simple_dist.py，实验台也用那里的 lab.py、mh.py）：
  - 订阅换成本机文件，节点是实验台的 SOCKS5（名字见 NODES；订阅里故意不按档排；没有韩国节点，看空地区）；
  - 健康检查地址改成 http（实验台没有 TLS）；
  - 检查间隔：订阅上和组上都从 300 秒（2026-12-14 前是 480 秒）缩成 INTERVAL 秒。只为了实验快，切换的先后不变，切换要多久要按实际间隔算；
  - DNS 服务器换成本机替身，端口、控制口只开在 127.0.0.1；不记住选择（store-selected 关）；GEO 数据不自动更新。
看的东西：各组的成员和先后；默认走哪个节点；手选的节点挂了按 普通 → 家宽 → 蜂窝 → 星链 换、恢复后换回；
整个地区挂了连不上、不到别的地区（2026-12-22 起；以前是轮到下一个地区）；Claude 的家宽组全挂了连不上、不直连；只有名字说不清落地的节点的地区（韩国）没点过时用占位、
连接失败，不会用上那个节点（审核第 1 轮 F01，2026-12-14）。
2026-12-14 审核第 1 轮 F09 以后：有一项不过就以非零退出；记录的就是判断用的那批请求；“连不上”要很快失败（不是等超时）。
用法（source ~/proxy-vendor/env.sh 以后，在仓库根目录）：python3 -I handoff/notes/r23_design/flclash_live/live.py <运行目录> <base_port>
  起始端口请选 32768 以下：节点“挂掉”时实验台关掉它的端口、恢复时再打开，Linux 默认把 32768–60999 分给临时连接，中间可能被占用（2026-12-14 两次因此没跑完）。
2026-12-14 起另设 CORE=flclash、FLCLASH_CORE_BIN=<FlClashCore> 就换成 FlClash 0.9.5 自带的内核跑（flcore.py；配置检查 -t 仍用 MIHOMO_BIN）。
2026-12-14 家宽版审核第 2 轮以后（B02–B04、B08）：
  - 每个业务请求都记开始、结束（相对开跑）和结果，存在 report.json 的“请求”里；“连不上”的几步只认 HTTP 502
    （mihomo 拨号失败时混合端口回的），超时、空回复、别的状态都算不合格；没有约定“多快”的阈值，耗时照列；
  - 节点断了以后最先的那两个请求也入账（以前 K2 丢掉了）；恢复按“故障解除 → 第一个到指定节点的成功回复”计时；
  - 切换（PUT /proxies）核对返回码；L 先切到一个好的家宽组做对照，再切到韩国家宽，同一刻读 Claude 和它下面两层的当前选择；
  - 加一条正常直连的正对照（规则直接给 DIRECT 的 captive.apple.com、交给“国内直连”的 www.baidu.com，路径 /control-direct），
    源站和内核日志都要看得到它们，证明“看不到直连”不是因为看不见；
  - 内核日志里每条拨号失败按最后拨的地址分类（节点端口 / 占位 127.0.0.1:1 / 源站端口 = 直连 / 别的 / 没有地址 = 未知）；
    结论只说“已记录的成功出口和看得到的日志里没有直连”。
2026-12-15 家宽版审核第 3 轮以后（C03、C05）：
  - 每个业务请求带序号（reqtrace.py），收尾时把客户端结果、源站事件、内核日志逐个对上：不符、证据不完整都算不过；
    成功的最后出口要在登记的节点名单里（以前除直连外都放行）；
  - D、E 全程只能是该到的那一个节点（以前只要不跳出香港，中途经过香港别的档也算过）；失败只能是 502、照列
    （第三次正式跑 FlClashCore 的 E 有 1 个 502：节点刚挂那一刻，约 1.6 秒的重试都拨到它，组的重测晚了 1 毫秒；
    和 J2、K 允许的是同一种，以前“不失败”是碰巧赶上了，见 E 处的注释）；
  - I 香港恢复以后：先回到香港，最后回到手选的 香港 02；中间先到香港别的节点的请求和时长照列（第三次正式跑官方内核：
    轮换组已经回到 香港·故障转移，香港·手动 自己的状态要等它下一次测速才更新，这段时间到的是 香港 01；以前只等了外层，
    见 I 处的注释）；
  - J2 换走以前的失败只能是 502（以前超时、空回复等也当成“等待”）；
  - 加 H2：香港全挂、已经轮到台湾以后，台湾第一个节点也挂了（以前没有“轮到第二个地区以后再出故障”的样本）。
    第一次试跑（原版内核）：先到日本约一个检查间隔（实验值 5 秒），然后才到 台湾 家宽 01。原因（读 v1.19.31 源码推断）：
    轮换“香港”里台湾只有 台湾·故障转移 这一个组，台湾的节点没有写平；台湾 01 一挂，轮换组和 台湾·故障转移 同时重测，
    轮换组经 台湾·故障转移 测的那一下它还指着台湾 01，于是被记成不通，要等轮换组下一次检查才回来。
    所以 H2 只要求：不直连、失败只能是 502、只到登记的节点，最后到 台湾 家宽 01；先跳到别的地区的请求、时长和失败照列
    （原来写“中途不失败”，第二次正式跑官方内核有 1 个 502，见 H2 处的注释）；
  - C 先等整条路（轮换“香港”→ 香港·故障转移 → 香港·手动）测成能用再点（第一次正式跑碰上了启动现象，见 C 处的注释）；
  - K3、M 的计时起点写准：K3 从实验台把节点改回“正常”算起；M 从两个节点恢复、并且重新把 Claude 选回新加坡家宽以后算起。
    两者都是实验里的起点到成功回复的时间，不是发布值 300 秒下“没人碰它时自己切回去”要多久。
2026-12-18（家宽版审核第 6 轮 F03、第 7 轮 G01）：
  - CORE=concord 换成 FlClash 0.9.6 自带的内核（flcore.Concord：`FlClashCore run -c`）。先进新的网络命名空间（unshare -n，只有 lo；
    不是就退出 2），lo 上另挂实验台境外 DNS 替身的两个答案地址；记下隔离情况和 0.9.6 检查模式读实验配置的结果（读不进就退出 1）；
  - 0.9.6 的日志行不带时间、拨号失败的行不写最后一跳：时间由读日志的线程补上；这种失败在日志检查和逐请求对账里单列为
    “失败（日志不写最后一跳）”，只有直连正对照 P 通过才认（此时“没有直连”只靠源站没收到证明）；
  - D、E、H2、I 到了目标以后再接着看两个检查间隔（HOLD），这段时间又失败或又换走都算不过；
  - H2 收紧：台湾还有能用的 台湾 家宽 01 时，有一个请求成功到了别的地区就算不过（以前只照列）。
  - 隔离着跑时在 lo 别名的地址上开“接直连的”小服务：外国名字被直连会成功到它、算不过，不会混进看不出最后一跳的失败里；
2026-12-22（轮换改回只在第一个地区后面排节点、只写两条筛选；generator/home.py 的 for_mihomo 说明）：
  - A 轮换的成员：第一个地区组 → 这个地区的普通档 → 这个地区其余的（按订阅里的先后）→ 其余的地区组；
  - E 普通档全挂的那一刻，轮换可能先用香港别的档（订阅里排在前面的蜂窝），最后要到家宽档；中途只能是香港的节点、失败只能是 502、照列；
  - H2 回到“照列”：已经轮到台湾、台湾正在用的节点又挂了，先跳到再下一个地区是知道的取舍（Claude 以外的组，使用者 2026-12-21 放宽）；
    仍要求不直连、失败只能是 502、最后到 台湾 家宽 01 并且接着看两个检查间隔都是它。
2026-12-22 晚些时候（使用者定的：每个地区组只放自己地区的节点，国外默认放七个地区 + 全部节点；docs/06）：没有跨地区轮换、没有“X·无港”，
地区组就叫“香港”“台湾”。上面讲轮换的几条是当时的写法，步骤跟着改成：
  - A 地区组的成员：X·手动 → 这个地区的普通、家宽、蜂窝、星链；国外默认 = 七个地区组 → 订阅里的全部节点；
  - D、E 全程只能是该到的那一个节点（E 不再先用蜂窝）；失败只能是 502、照列；
  - H 香港全挂 → 每个请求都是 502，不到别的地区、不直连；
  - H2 手动在国外默认里换到台湾 → 台湾 01；它挂了只在台湾里换（台湾 家宽 01），恢复后换回；
  - H3 在国外默认里直接点一个节点（日本 01）→ 固定用它；它挂了连不上（日本没有别的节点会顶上），恢复后又是它；
  - N 国外默认选韩国（只有一个只供手选的节点）→ 每个请求都是 502，不到别的地区。
  只测了“拒绝连接”这一种故障；超时（黑洞）、冷启动和热态分开、发布值 300 秒、订阅更新和空档在 minexp.py。
2026-12-22 晚：加 SCRIPT=1，测 FlClash 的扩展脚本 dist/flclash/flclash-jiakuan.js：先由 0.9.7 的内核把“机场的配置 + 脚本”合成一份
（flcore.compose；机场的配置就是上面那批节点，没写 dns），再照同样的办法换掉跑实验必须换的，步骤和期望一条不改。
CORE=concord097 用 0.9.7 的内核跑。
2026-12-28：PayPal 固定用“美国家宽·手动”里点的那个，挂了不换（使用者定的，docs/06 第 41 项）。美国多一个能用的 美国 蜂窝 01：
  - K2 美国 家宽 01 挂了 → PayPal 每个请求都是 502，不换到它；Claude 这时换到“美国家宽”，照旧自动换到它；
  - K3 恢复后 PayPal 还是 美国 家宽 01。"""
import hashlib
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
import logcheck  # noqa: E402
import reqtrace  # noqa: E402
import yaml  # noqa: E402

# 2026-12-18：CORE=concord 时（FlClash 0.9.6 自带的内核）先进新的网络命名空间（flcore.isolate）
ISOLATION = flcore.isolate(__file__)
OUT, BASE = sys.argv[1], int(sys.argv[2])
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
# 2026-12-18：隔离着跑时（0.9.6）在 lo 别名的地址上开“接直连的”小服务（flcore.catch_direct）：外国名字要是被直连，
# 请求会成功到它（结果 node=direct-alias），不会混进 0.9.6 日志里看不出最后一跳的“连不上”
CATCH = flcore.catch_direct(BASE) if ISOLATION else None
DDNS, SDNS = BASE + 3, BASE + 4
INTERVAL = 5
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
# (名字, 编号, 延迟 ms)。订阅里的先后故意打乱：香港先列蜂窝、家宽，再列普通
NODES = [("香港 蜂窝 01", 1, 10), ("香港 家宽 01", 2, 10), ("香港 01", 3, 10), ("香港 02", 4, 10),
         ("新加坡 星链 01", 5, 10), ("新加坡 家宽 01", 6, 10),
         ("台湾 家宽 01", 7, 10), ("台湾 01", 8, 10),
         ("日本 01", 9, 10), ("美国 家宽 01", 10, 10), ("英国 01", 11, 10),
         ("韩国中转 家宽", 12, 10),     # 名字说不清落地（只进手动层、排在占位后面）；韩国没有别的节点
         ("美国 蜂窝 01", 13, 10)]
NID = {n: f"n{i}" for n, i, _ in NODES}
HOSTS = {"国外默认": "en.wikipedia.org", "Claude": "claude.ai", "OpenAI": "chatgpt.com", "PayPal": "www.paypal.com"}

SCRIPT = os.environ.get("SCRIPT") == "1"
PROFILE = os.path.join(REPO, "dist", *(("flclash", "flclash-jiakuan.js") if SCRIPT else ("mihomo", "mihomo-jiakuan-profile.yaml")))
with open(PROFILE, "rb") as f:
    PROFILE_BYTES = f.read()
PROFILE_SHA = hashlib.sha256(PROFILE_BYTES).hexdigest()     # 审核第 3 轮 §7：以前 live 的结果里没有公开稿的完整摘要
SOCKS = [mh.socks_node(n, BASE, i, udp=True) for n, i, _ in NODES]
conf = flcore.compose(OUT, {"proxies": SOCKS}, PROFILE) if SCRIPT else yaml.safe_load(PROFILE_BYTES.decode("utf-8"))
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
    if not SCRIPT or key in dns:
        dns[key] = {k: stand(v) for k, v in dns[key].items()}
dns["listen"] = f"127.0.0.1:{DNSL}"
conf.pop("tun", None)
conf.update({"mixed-port": MIX, "allow-lan": False, "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{API}",
             "log-level": "debug", "find-process-mode": "off", "geo-auto-update": False,
             "profile": {"store-selected": False, "store-fake-ip": False}})
if SCRIPT:
    assert not conf.get("proxy-providers") and all(p in conf["proxies"] for p in SOCKS), "节点应当直接写在配置里、原样不动"
else:
    pv = conf["proxy-providers"]["订阅1"]
    hc = dict(pv["health-check"])
    assert hc["interval"] == 300 and hc["lazy"] is True, hc   # 2026-12-14 前是 480
    hc.update({"url": HURL, "interval": INTERVAL})
    conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                        "exclude-type": pv["exclude-type"]}}
    # 2026-12-16 起发布的配置订阅上不写 override（使用者选的“乙”）；以前的发布值有，照原样带上
    if "override" in pv:
        conf["proxy-providers"]["订阅1"]["override"] = pv["override"]
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g["url"] = HURL
        g["interval"] = INTERVAL
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
BLIND = os.environ.get("CORE", "mihomo").startswith("concord")      # 0.9.6、0.9.7 的内核：拨号失败的日志行不写最后一跳（flcore.Concord 的说明）
mh.write_yaml(os.path.join(OUT, "sub1.yaml"), {"proxies": SOCKS})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
print("mihomo -t：", rc, out.splitlines()[-1][:200])
if rc != 0:
    print(out[-3000:])
    sys.exit(1)

with open(cfg, "rb") as f:
    CFG_SHA = hashlib.sha256(f.read()).hexdigest()
report = {"内核": flcore.describe(), "公开稿 sha256": PROFILE_SHA, "实验配置 sha256": CFG_SHA, "mihomo_t": [rc, out.splitlines()[-1][:200]], "steps": []}
if BLIND:
    report["隔离"] = ISOLATION
    report["内核的检查模式（实验配置）"] = flcore.check096(OUT, cfg)
    if report["内核的检查模式（实验配置）"]["退出码"] != 0:
        print("内核的检查模式读不进实验配置：", json.dumps(report["内核的检查模式（实验配置）"], ensure_ascii=False)[:2000])
        sys.exit(1)
fails = []


def ok(name, cond, detail):
    report["steps"].append({"step": name, "ok": bool(cond), "detail": detail})
    print(("PASS" if cond else "FAIL"), name, "|", json.dumps(detail, ensure_ascii=False)[:400], flush=True)
    if not cond:
        fails.append(name)


lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], OUT)
mi = flcore.make(OUT, cfg, API)
T0 = time.time()


def _ts(s):
    from datetime import datetime
    return datetime.fromisoformat(re.sub(r"(\.\d{6})\d*", r"\1", s).replace("Z", "+00:00")).timestamp()


def n6_history():
    """内核记下的对“新加坡 家宽 01”的测速（含失败的）。用扩展脚本时节点直接写在配置里，在 /proxies 下。"""
    return mi.get("/proxies/新加坡 家宽 01" if SCRIPT else "/providers/proxies/订阅1/新加坡 家宽 01").get("history") or []


def n6_tested_since(t0):
    return sum(1 for h in n6_history() if _ts(h["time"]) >= t0)


def now(g):
    return mi.group(g).get("now")


def wait_now(g, want, limit=40):
    t = time.time()
    while time.time() - t < limit:
        if now(g) == want:
            return round(time.time() - t, 1)
        time.sleep(0.5)
    return None


def wait_checked_alive(g, limit=30):
    """等组 g 最近一次测速（测试地址 HURL）是“能用”。刚启动时组还没测过，alive 的初值也是 true，
    所以要求有测速记录、最后一条的延迟大于 0。返回（等了几秒，最后读到的那条）；等不到返回（None，…）。"""
    t, last = time.time(), None
    while time.time() - t < limit:
        p = mi.get(f"/proxies/{g}")
        st = (p.get("extra") or {}).get(HURL) or {"alive": p.get("alive"), "history": p.get("history")}
        hist = st.get("history") or []
        last = hist[-1] if hist else None
        if st.get("alive") and last and last.get("delay", 0) > 0:
            return round(time.time() - t, 1), last
        time.sleep(0.2)
    return None, last


REQS = []          # 每个业务请求：步骤、组、开始、结束（秒，相对开跑）、结果
TRACED = []        # 同一批请求给 reqtrace.attribute 用的原始记录（序号、本机端口、绝对时刻）
STEP = [""]
CONTROL_PATH = "/control-direct"
CONTROL_HOSTS = {"captive.apple.com": "DIRECT", "www.baidu.com": "国内直连"}   # 正对照：规则交给直连的两个名字


def req_rec(group, n=1, host=None, path="/hello"):
    """按规则会落到 group 的主机发 n 个请求（每个新连接），返回记录 [{start, end, secs, res, cls}]。
    结果：node=nX（哪个节点转来的）、node=direct（直连到源站）、HTTP 状态行、timeout、empty、oserr:…"""
    out = []
    for _ in range(n):
        x = reqtrace.req(MIX, host or HOSTS[group], BASE, f"{STEP[0]}-{len(REQS)}", path=path, timeout=8.0)
        res, secs = x["res"], round(x["t1"] - x["t0"], 3)
        TRACED.append(x)
        r = {"step": STEP[0], "group": group, "host": host or HOSTS[group], "start": round(x["t0"] - T0, 2),
             "end": round(x["t1"] - T0, 2), "secs": secs, "res": res, "cls": cls(res), "tag": x["tag"]}
        REQS.append(r)
        out.append(r)
    return out


def req(group, n=1):
    return [r["res"] for r in req_rec(group, n)]


def cls(res):
    """结果的类别。拨号失败时 mihomo 的混合端口回 HTTP 502；别的失败（超时、空回复、别的状态、连接异常）另列，不算“预期的失败”。"""
    if res in ("node=direct", "node=direct-alias"):
        return "直连"
    if res.startswith("node="):
        return "节点"
    if res.startswith("HTTP/1.1 502"):
        return "502"
    if res == "timeout":
        return "超时"
    return "其他"


def fail_rows(recs, t_fault):
    """连不上的那几步的明细：从故障开始算的开始、结束时刻，耗时，结果。"""
    return [[round(r["start"] - t_fault, 2), round(r["end"] - t_fault, 2), r["secs"], r["res"]] for r in recs]


def first_ok_after(group, want, t_fix, limit=40):
    """故障解除（t_fix，相对开跑）以后一直发请求，直到第一个到 want 的成功回复。返回（从解除到这个回复完成的秒数，过程）。"""
    seq, t = [], time.time()
    while time.time() - t < limit:
        r = req_rec(group)[0]
        seq.append([round(r["start"] - t_fix, 2), round(r["end"] - t_fix, 2), r["res"]])
        if r["res"] == want:
            return seq[-1][1], seq
        time.sleep(0.5)
    return None, seq


def select(group, name):
    """切换并核对返回码（mihomo 成功时回 204）。"""
    st, body = mi.select(group, name)
    return st == 204, [st, body[:120]]


def all_of(g):
    return mi.group(g).get("all")


HOLD = INTERVAL * 2     # 到了以后接着看多久（秒）：两个检查间隔（2026-12-18，审核第 6 轮 F03）


def settle(group, want, limit, hold=HOLD):
    """一直按 group 发请求，直到连续两次都是 want 或超时；到了以后再接着发 hold 秒（审核第 6 轮 F03：恢复后持续看，不只两次）。
    返回（是否到了、过程、过程里“接着看”从哪一项开始；没到时是 len(过程)）。
    过程里记每个请求的结果，用来看中途有没有先跳到别的地区（见 D、E 的说明）、到了以后有没有又失败或又换走。"""
    seq, t = [], time.time()
    while time.time() - t < limit:
        seq.append([round(time.time() - t, 1), req(group)[0]])
        if len(seq) >= 2 and seq[-1][1] == seq[-2][1] == want:
            k, t_hold = len(seq), time.time()
            while time.time() - t_hold < hold:
                time.sleep(0.3)
                seq.append([round(time.time() - t, 1), req(group)[0]])
            return True, seq, k
        time.sleep(0.3)
    return False, seq, len(seq)


def held(seq, k, want):
    """“接着看”那一段：不是 want 的请求（又失败、又换走）。"""
    return [x for x in seq[k:] if x[1] != want]


def detour(seq, own):
    """过程里不是 own 这几个节点、也不是失败的请求：先跳到了别的地区。"""
    return [x for x in seq if x[1].startswith("node=") and x[1] not in own]


try:
    time.sleep(4)
    # A. 成员和先后
    want_all = {
        "香港·手动": ["香港 01", "香港 02", "香港 家宽 01", "香港 蜂窝 01", "香港·无可用节点"],
        "香港": ["香港·手动", "香港 01", "香港 02", "香港 家宽 01", "香港 蜂窝 01"],
        "台湾": ["台湾·手动", "台湾 01", "台湾 家宽 01"],
        "新加坡家宽·手动": ["新加坡 家宽 01", "新加坡 星链 01", "新加坡·无可用节点"],
        "新加坡家宽": ["新加坡家宽·手动", "新加坡 家宽 01", "新加坡 星链 01"],
        "台湾家宽": ["台湾家宽·手动", "台湾 家宽 01"],
        # 2026-12-14 起手动层有占位（排在名字只指向这个地区的节点后面），名字说不清落地的排在占位后面
        "韩国·手动": ["韩国·无可用节点", "韩国中转 家宽"], "韩国家宽·手动": ["韩国·无可用节点", "韩国中转 家宽"],
        "韩国": ["韩国·手动"], "韩国家宽": ["韩国家宽·手动"],
        "其他地区·手动": ["英国 01", "其他地区·无可用节点"],
        # 国外默认（2026-12-22 使用者定的）：七个地区组在前，后面是订阅里的全部节点（只有一条筛选，按订阅里的先后；没有占位）
        "国外默认": ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"] + [n for n, _, _ in NODES],
    }
    for g, w in want_all.items():
        a = all_of(g)
        ok(f"A 成员 {g}", a == w, a)
    # A2. 没点过时用排第一的：韩国只有说不清落地的节点，排第一的是占位
    for g in ("韩国·手动", "韩国家宽·手动"):
        ok(f"A2 {g} 没点过 → 占位（不是 韩国中转 家宽）", now(g) == "韩国·无可用节点", now(g))
    hidden = {g: mi.group(g).get("hidden") for g in ["新加坡家宽", "香港", "台湾", DNS_GROUP, "香港·手动", "Claude"]}
    ok("A 藏起来的组", all(hidden[k] for k in ["新加坡家宽", "香港", "台湾", DNS_GROUP]) and not any(hidden[k] for k in ["香港·手动", "Claude"]), hidden)
    STEP[0] = "B"
    # B. 默认走哪里（各组第一次检查之后）
    time.sleep(2)
    r = req("国外默认", 2)
    ok("B 国外默认 → 香港 01", r == ["node=n3"] * 2, {"res": r, "now": [now(x) for x in ["国外默认", "香港", "香港·手动"]]})
    r = req("Claude", 2)
    ok("B Claude → 新加坡 家宽 01", r == ["node=n6"] * 2, {"res": r, "now": [now(x) for x in ["Claude", "新加坡家宽", "新加坡家宽·手动"]]})
    r = req("OpenAI", 2)
    ok("B OpenAI → 台湾 01（首选台湾）", r == ["node=n8"] * 2, {"res": r, "now": [now(x) for x in ["OpenAI", "台湾"]]})
    r = req("PayPal", 2)
    ok("B PayPal → 美国 家宽 01", r == ["node=n10"] * 2, {"res": r, "now": [now(x) for x in ["PayPal", "美国家宽·手动"]]})
    # C. 手选
    STEP[0] = "P"
    # P. 直连正对照（B04）：规则交给 DIRECT、国内直连的名字，经同一个混合端口发，源站要看到 node=direct、内核日志要看到 using DIRECT / 国内直连
    ctl = []
    for h, g in CONTROL_HOSTS.items():
        ctl += req_rec(g, 2, host=h, path=CONTROL_PATH)
    ok("P 直连正对照：规则交给直连的名字确实直连到源站（证明这套记录看得到直连）",
       all(r["res"] == "node=direct" for r in ctl), [[r["host"], r["res"], r["secs"]] for r in ctl])
    STEP[0] = "C"
    # 启动现象（2026-12-15 第 3 轮第一次正式跑看到的）：内核起来那一刻（订阅的节点还没装进来）第一次测速，“香港·手动”可能记成不通，
    # 组是 lazy 的，没被用到就不重测。启动现象另由 startup.py 量；C 只看“整条路都测成能用以后”点上的节点有没有用上：
    # 先等 香港·手动 测成能用，再等 香港 用的是 香港·手动（读 now，不发请求），两段各等了多久照记。
    waited, last = wait_checked_alive("香港·手动")
    t_path = time.time()
    path_ok = wait_now("香港", "香港·手动") is not None
    waited_path = round(time.time() - t_path, 1)
    good, st = select("香港·手动", "香港 02")
    ok("C 手选 香港 02", waited is not None and path_ok and good and req("国外默认", 2) == ["node=n4"] * 2,
       {"切换": st, "now": now("香港"), "点之前等 香港·手动 测成能用（秒）": waited, "它最后一次测速": last,
        "再等 香港 → 香港·手动 这条路（秒）": waited_path})
    # D–G. 手选的挂了按档换，恢复后换回
    # D、E 期间一直发请求，到连续两次是目标为止，全程不许跳出香港
    hk = {"node=n1", "node=n2", "node=n3", "node=n4"}
    # 2026-12-15 第三次正式跑：FlClashCore 的 E 第一个请求 502（约 2.5 秒）。日志：香港 01 刚改坏时组还指着它，内核约 1.6 秒内的
    # 10 次重试都拨到 香港 01（拒绝连接），组的重测在最后一次重试之后 1 毫秒才开始，测完就到 香港 家宽 01。这是 J2、K 允许的
    # “换走以前那一下失败”，以前 D、E 写“不失败”比它们严、能过是碰巧赶上；改成“只到该到的那一个节点，失败只能是 502、照列”。
    STEP[0] = "D"
    lab.mode("n4", "refuse")
    got, seq, k = settle("国外默认", "node=n3", INTERVAL * 4)
    ok("D 手选的挂了 → 全程只到普通档的 香港 01（失败只能是 502、照列；不直连、不经过香港别的档、不跳出香港；到了以后接着看两个间隔都是它）",
       got and all(x[1] == "node=n3" or x[1].startswith("HTTP/1.1 502") for x in seq) and not held(seq, k, "node=n3"),
       {"跳出香港": detour(seq, hk), "失败": [x for x in seq if not x[1].startswith("node=")],
        "到了以后又失败或换走": held(seq, k, "node=n3"), "过程": seq})
    STEP[0] = "E"
    lab.mode("n3", "refuse")
    got, seq, k = settle("国外默认", "node=n2", INTERVAL * 4)
    ok("E 普通档全挂 → 全程只到家宽档的 香港 家宽 01（失败只能是 502、照列；不直连、不先用蜂窝、不跳出香港；到了以后接着看两个间隔都是它）",
       got and all(x[1] == "node=n2" or x[1].startswith("HTTP/1.1 502") for x in seq) and not held(seq, k, "node=n2"),
       {"跳出香港": detour(seq, hk), "失败": [x for x in seq if not x[1].startswith("node=")],
        "到了以后又失败或换走": held(seq, k, "node=n2"), "过程": seq})
    STEP[0] = "F"
    lab.mode("n3", "up")
    t = wait_now("香港", "香港 01")
    ok("F 普通档恢复 → 换回 香港 01", t is not None and req("国外默认", 2) == ["node=n3"] * 2, {"秒": t})
    STEP[0] = "G"
    lab.mode("n4", "up")
    t = wait_now("香港", "香港·手动")
    ok("G 手选的恢复 → 换回手选的 香港 02", t is not None and req("国外默认", 2) == ["node=n4"] * 2, {"秒": t})
    # H–I. 整个地区挂了就连不上（不到别的地区、不直连），要自己换；恢复后回来（2026-12-22 使用者定的）
    STEP[0] = "H"
    for n in ("n1", "n2", "n3", "n4"):
        lab.mode(n, "refuse")
    th = time.time() - T0
    r0 = req_rec("国外默认", 2)          # 刚断时的两个，再等几个检查间隔
    time.sleep(INTERVAL * 3)
    r = req_rec("国外默认", 4)
    ok("H 香港全挂 → 连不上：刚断时的 2 个和几个间隔以后的 4 个都是 502，不到别的地区、不直连、不是超时；耗时照列",
       all(x["cls"] == "502" for x in r0 + r),
       {"刚断时（从挂掉算的开始、结束秒，耗时，结果）": fail_rows(r0, th), "几个间隔以后": fail_rows(r, th),
        "now": [now(x) for x in ["国外默认", "香港", "香港·手动"]]})
    # H2. 香港还挂着，手动在国外默认里换到台湾；台湾 01 挂了只在台湾里换
    STEP[0] = "H2"
    good, st = select("国外默认", "台湾")
    got, seq, k = settle("国外默认", "node=n8", INTERVAL * 4, hold=0)
    ok("H2 手动把国外默认换到台湾 → 台湾 01（只到台湾的节点）", good and got and all(x[1] == "node=n8" for x in seq), {"切换": st, "过程": seq})
    lab.mode("n8", "refuse")
    got, seq, k = settle("国外默认", "node=n7", INTERVAL * 4)
    ok("H2 台湾 01 挂了 → 只在台湾里换到 台湾 家宽 01；不到别的地区、不直连，失败只能是 502、照列；到了以后接着看两个间隔都是它",
       got and all(x[1] == "node=n7" or x[1].startswith("HTTP/1.1 502") for x in seq) and not held(seq, k, "node=n7"),
       {"跳出台湾": detour(seq, {"node=n7", "node=n8"}), "失败": [x for x in seq if not x[1].startswith("node=")],
        "到了以后又失败或换走": held(seq, k, "node=n7"), "过程": seq})
    lab.mode("n8", "up")
    t = wait_now("台湾", "台湾·手动", 60)
    ok("H2 恢复：台湾 01 好了 → 回到台湾 01", t is not None and req("国外默认", 2) == ["node=n8"] * 2, {"秒": t})
    # H3. 国外默认里直接点一个节点：固定用它，挂了不会自动换
    STEP[0] = "H3"
    good, st = select("国外默认", "日本 01")
    r = req("国外默认", 2)
    ok("H3 国外默认里直接点 日本 01 → 日本 01", good and r == ["node=n9"] * 2, {"切换": st, "res": r, "now": now("国外默认")})
    lab.mode("n9", "refuse")
    t9 = time.time() - T0
    r0 = req_rec("国外默认", 2)
    time.sleep(INTERVAL * 2)
    r = req_rec("国外默认", 2)
    ok("H3 日本 01 挂了 → 连不上（每个请求都是 502），不会自动换别的节点、不直连", all(x["cls"] == "502" for x in r0 + r),
       {"刚断时": fail_rows(r0, t9), "两个间隔以后": fail_rows(r, t9), "now": now("国外默认")})
    lab.mode("n9", "up")
    t, seq = first_ok_after("国外默认", "node=n9", time.time() - T0)
    ok("H3 恢复 → 还是 日本 01", t is not None and all(x[2] == "node=n9" or cls(x[2]) == "502" for x in seq), {"秒": t, "过程": seq})
    # 2026-12-15 第三次正式跑：组用不用 香港·手动，看的是它自己对 香港·手动 测出来的状态；香港全挂时被测成不通，要等它下一次测速才更新，
    # 这段时间用排在后面的 香港 01（同地区、不直连）。所以一直发请求，直到连着两次到手选的 香港 02；先到香港别的节点的照列。
    STEP[0] = "I"
    t_up = time.time()
    for n in ("n1", "n2", "n3", "n4"):
        lab.mode(n, "up")
    good, st = select("国外默认", "香港")
    got, seq, k = settle("国外默认", "node=n4", INTERVAL * 4)
    first4 = next((x[0] for x in seq if x[1] == "node=n4"), None)
    ok("I 香港恢复、手动换回香港 → 最后回到手选的 香港 02（中途只能是香港的节点，失败只能是 502、照列，不直连；先到香港别的节点的请求和时长照列；"
       "到了以后接着看两个间隔都是它）",
       good and got and all(x[1] in hk or x[1].startswith("HTTP/1.1 502") for x in seq) and not held(seq, k, "node=n4"),
       {"切换": st, "先到香港别的节点或失败的请求": [x for x in seq if x[1] != "node=n4"],
        "到 香港 02 的时长（秒，从换回香港算到第一个到它的请求开始）": first4, "过程": seq})
    # J–K. Claude 的家宽组：按档换；全挂了连不上，不直连、不跨地区
    # 这时 Claude 已经闲了好几个检查间隔。组上 lazy：没用到的组不测，组自己写的成员（新加坡家宽·手动）的状态不更新
    time.sleep(INTERVAL * 2)
    STEP[0] = "J"
    hist0 = len(n6_history())
    lab.mode("n6", "refuse")
    tj = time.time()
    t = wait_now("新加坡家宽", "新加坡 星链 01", INTERVAL * 4)
    # 审核第 1 轮 F09：这一步只看到“没换”，不说明“没测”。另记这段时间里 mihomo 测了 n6 几次：
    # n6 是拒绝连接，测的请求到不了本机，所以从 mihomo 的 /providers/proxies/订阅1/<节点> 读 history（订阅里的节点不在 /proxies 里）（adapter.go URLTest 每测一次记一条，
    # 失败的也记，最多留 10 条）
    n6_tests = n6_tested_since(tj)
    hist = n6_history()
    # 家宽版审核第 2 轮 B08：读的是订阅名下这个节点的测速记录（/providers/proxies/订阅1/…），每测完一次记一条（delay 为 0 是失败），
    # 最多留 10 条；0 条不等于没有正在测的，1 条也不说明是谁触发的。这里只是每半秒采样一次“新加坡家宽”的当前选择
    ok("J1 Claude 闲着时家宽档挂了：不发请求时，采样时没见“新加坡家宽”改到星链，末次仍为手动层（lazy；只看到没换，不说明没测）",
       t is None and now("新加坡家宽") == "新加坡家宽·手动",
       {"等了秒": INTERVAL * 4, "这段时间 mihomo 测 n6 的次数（history）": n6_tests,
        "n6 history 条数（挂之前 / 现在，最多留 10 条）": [hist0, len(hist)],
        "新增的测速记录（相对挂掉的秒数，delay 毫秒；0 = 失败）": [
            [round(_ts(h["time"]) - tj, 1), h.get("delay")] for h in hist if _ts(h["time"]) >= tj],
        "now": [now(x) for x in ["新加坡家宽", "新加坡家宽·手动"]]})
    # 有请求进来以后换到星链档。n6 是“拒绝连接”：mihomo 遇到拒绝连接会让组马上重测（groupbase.go onDialFailed），
    # 不是凑满 max-failed-times（3）次；这一步不证明“3 次失败”那条路（审核第 1 轮 F09）
    STEP[0] = "J2"
    series, t1 = [], time.time()
    while time.time() - t1 < 40:
        r = req("Claude")[0]
        series.append([round(time.time() - t1, 1), r, now("新加坡家宽")])
        if r == "node=n5":
            break
        time.sleep(0.5)
    bad = [x for x in series if x[1] != "node=n5"]
    ok("J2 有请求进来以后换到星链档（新加坡 星链 01）；换走以前的失败只能是 502（超时、空回复、别的状态都不算）",
       series and series[-1][1] == "node=n5" and all(cls(x[1]) == "502" for x in bad),
       {"换走前失败的请求数": len(bad), "用时秒": series[-1][0] if series else None, "过程": series})
    STEP[0] = "K"
    lab.mode("n5", "refuse")
    tk = time.time() - T0
    time.sleep(INTERVAL * 3)
    r = req_rec("Claude", 4)
    ok("K 新加坡家宽、星链都挂了 → Claude 连不上：每个请求都是 502（拨号失败），不直连、不换到别的地区、不是超时；耗时照列",
       all(x["cls"] == "502" for x in r),
       {"请求（从星链挂掉算的开始、结束秒，耗时，结果）": fail_rows(r, tk), "now": [now(x) for x in ["新加坡家宽", "新加坡家宽·手动"]]})
    # K2. PayPal 固定用点的那个（2026-12-28 使用者定的：“不换”）：它挂了，美国另有能用的也不换过去；Claude 的“美国家宽”照旧换
    STEP[0] = "K2"
    lab.mode("n10", "refuse")
    tk2 = time.time() - T0
    r0 = req_rec("PayPal", 2)          # 刚断时的两个，再等几个检查间隔
    time.sleep(INTERVAL * 3)
    r = req_rec("PayPal", 4)
    ok("K2 PayPal 用的 美国 家宽 01 挂了 → 连不上，不换到能用的 美国 蜂窝 01：刚断时的 2 个和几个间隔以后的 4 个都是 502，不直连、不是超时；耗时照列",
       all(x["cls"] == "502" for x in r0 + r),
       {"刚断时（从挂掉算的开始、结束秒，耗时，结果）": fail_rows(r0, tk2), "几个间隔以后": fail_rows(r, tk2),
        "now": [now(x) for x in ["PayPal", "美国家宽·手动"]]})
    good, st = select("Claude", "美国家宽")
    got, seq, k = settle("Claude", "node=n13", INTERVAL * 4)
    r = req("PayPal", 2)
    ok("K2 对照：这时 Claude 换到“美国家宽” → 自动换到 美国 蜂窝 01（失败只能是 502）；PayPal 还是连不上",
       good and got and all(x[1] == "node=n13" or x[1].startswith("HTTP/1.1 502") for x in seq) and [cls(x) for x in r] == ["502"] * 2,
       {"切换": st, "过程": seq, "PayPal": r, "now": [now(x) for x in ["美国家宽", "美国家宽·手动"]]})
    STEP[0] = "K3"
    t_fix = time.time() - T0
    lab.mode("n10", "up")
    t, seq = first_ok_after("PayPal", "node=n10", t_fix)
    ok("K3 恢复以后 PayPal 还是 美国 家宽 01（从实验台把节点改回正常算到第一个到它的成功回复完成；中途只能是 502；"
       "实验里的时间，不是发布值 300 秒下要多久）",
       t is not None and all(x[2] == "node=n10" or cls(x[2]) == "502" for x in seq) and req("PayPal", 2) == ["node=n10"] * 2,
       {"恢复到第一个成功回复完成的秒数": t, "过程（从恢复算的开始、结束秒，结果）": seq})
    # L. 只有名字说不清落地的节点的地区：没点过时用占位，连不上（2026-12-13 起是“拒绝”，2026-12-14 起是占位）
    # L 之前先做对照（B03）：Claude 切到好的 台湾家宽，请求要到 台湾 家宽 01——证明切换生效、这条路是通的
    STEP[0] = "L0"
    good, st = select("Claude", "台湾家宽")
    snap = {x: now(x) for x in ["Claude", "台湾家宽", "台湾家宽·手动"]}
    r = req("Claude", 2)
    ok("L0 对照：Claude 切到 台湾家宽 → 台湾 家宽 01", good and snap["Claude"] == "台湾家宽" and r == ["node=n7"] * 2,
       {"切换": st, "当时的选择": snap, "res": r})
    STEP[0] = "L"
    good, st = select("Claude", "韩国家宽")
    snap = {x: now(x) for x in ["Claude", "韩国家宽", "韩国家宽·手动"]}
    tl = time.time() - T0
    r = req_rec("Claude", 2)
    ok("L Claude 切到 韩国家宽（韩国没有合格的自动候选，只有一个只供手选的 韩国中转 家宽，没点过）→ 每个请求都是 502，"
       "不直连、不用那个节点；耗时照列",
       good and snap == {"Claude": "韩国家宽", "韩国家宽": "韩国家宽·手动", "韩国家宽·手动": "韩国·无可用节点"}
       and all(x["cls"] == "502" for x in r),
       {"切换": st, "当时的选择": snap, "请求（从切换算的开始、结束秒，耗时，结果）": fail_rows(r, tl)})
    STEP[0] = "M"
    t_up = time.time() - T0
    lab.mode("n5", "up")
    lab.mode("n6", "up")
    good, st = select("Claude", "新加坡家宽")
    t_sel = time.time() - T0
    t, seq = first_ok_after("Claude", "node=n6", t_sel)
    ok("M 两个节点恢复、并且手动把 Claude 选回 新加坡家宽 以后 → 新加坡 家宽 01（从选回完成算到第一个到它的成功回复完成；"
       "中途只能是 502 或新加坡的星链。这是手动选回以后的时间，不是没人碰时自己切回去）",
       good and t is not None and all(x[2] in ("node=n6", "node=n5") or cls(x[2]) == "502" for x in seq)
       and req("Claude", 2) == ["node=n6"] * 2,
       {"切换": st, "节点恢复（秒，相对开跑）": round(t_up, 2), "选回完成（秒，相对开跑）": round(t_sel, 2),
        "选回完成到第一个成功回复完成的秒数": t, "过程": seq})
    # N. 国外默认选“韩国”：韩国没有名字只指向韩国的节点，手动层没点过时是占位 → 连不上，不到别的地区
    STEP[0] = "N"
    good, st = select("国外默认", "韩国")
    snap = {x: now(x) for x in ["国外默认", "韩国", "韩国·手动"]}
    tn = time.time() - T0
    r = req_rec("国外默认", 3)
    ok("N 国外默认选 韩国（没有合格的自动候选，只有一个只供手选的，没点过）→ 每个请求都是 502，不到别的地区、不直连",
       good and snap == {"国外默认": "韩国", "韩国": "韩国·手动", "韩国·手动": "韩国·无可用节点"} and all(x["cls"] == "502" for x in r),
       {"切换": st, "当时的选择": snap, "请求（从切换算的开始、结束秒，耗时，结果）": fail_rows(r, tn)})
    # 源站：除了正对照（路径 /control-direct），没有直连到源站的请求；正对照要看得到
    hellos = [e for e in lab.events() if e.get("kind") == "hello"]
    ctl_seen = [e for e in hellos if e.get("node") == "direct" and e.get("path", "").split("?")[0] == CONTROL_PATH]
    bad_seen = [e for e in hellos if e.get("node") == "direct" and e.get("path", "").split("?")[0] != CONTROL_PATH]
    ok("源站：正对照的直连都看得到，此外没有直连到源站的请求",
       len(ctl_seen) == len(ctl) and not bad_seen,
       {"正对照 发出 / 源站看到": [len(ctl), len(ctl_seen)], "别的直连": bad_seen[:5],
        "源站看到的出口": sorted({e.get("node") for e in hellos})})
    if CATCH is not None:
        ok("接直连的小服务（lo 别名的地址）：没收到连接（外国名字没有被直连）", not CATCH, CATCH[:5])
    # 内核日志（B04）：成功的连接看 using 后面的最后出口；拨号失败的按最后拨的地址分类（logcheck.py）。正对照的两个名字单独数
    lg = logcheck.read(os.path.join(OUT, "mihomo.log"), BASE, [i for _, i, _ in NODES], CONTROL_HOSTS, (DDNS, SDNS),
                       allowed_exits={n for n, _, _ in NODES}, blind_dials=BLIND)
    ok("内核日志：正对照的直连都记上了；此外成功的连接最后出口没有直连，拨号失败的最后一跳都是节点或占位（没有直连、别的地址、未知）",
       lg["正对照记上的直连"] >= len(ctl) and not lg["直连"] and not lg["可疑"] and lg["连接行"] > 20, lg)
    # 业务连接 = 节点收到的、去测试网站以外的主机的连接（去 www.gstatic.com 的是健康检查：订阅上的检查会测订阅里的每个节点）
    biz = sorted({e.get("node") for e in lab.events() if e.get("kind") == "node_connect" and e.get("host") != "www.gstatic.com"})
    ok("全程没有经 韩国中转 家宽（n12）的业务连接（它只有点了才用；健康检查不算）", "n12" not in biz, biz)
    # 逐请求对账（审核第 3 轮 C03）：每个请求的结果、源站、内核日志三处对上。允许成功的：正对照只许直连，其余只许实验台的节点
    # （不含只供手选的 n12）；允许失败拨号的：实验台的节点和占位。各步具体该到哪个节点由上面各步自己判断，这里管三处一致和没有直连
    names = {n: f"n{i}" for n, i, _ in NODES}
    nodes_ok = {f"n{i}" for _, i, _ in NODES} - {"n12"}
    for x, r in zip(TRACED, REQS):
        ctl = r["host"] in CONTROL_HOSTS
        x.update({"ok": {"direct"} if ctl else nodes_ok, "may_fail": set() if ctl else ({f"n{i}" for _, i, _ in NODES} | {"占位"})})
    per, summ = reqtrace.attribute(TRACED, os.path.join(OUT, "mihomo.log"), lab.events(), BASE, names, blind_dials=BLIND)
    report["逐请求对账明细"] = per
    # 0.9.6 的内核（BLIND）：失败拨号不写地址，这种失败单列为“失败（日志不写最后一跳）”；只有直连正对照（P）过了才认它，
    # 因为“没有直连”此时只靠源站没收到这一条证明（实验台里直连一定连得上源站，P 证明了这一点）
    p_ok = any(x["step"].startswith("P ") and x["ok"] for x in report["steps"])
    ok("逐请求对账：每个请求的结果、源站、内核日志对得上，没有不符的、没有证据不完整的"
       + ("（0.9.6：失败拨号日志不写最后一跳，单列；要直连正对照 P 通过）" if BLIND else "（失败拨号都看得到最后一跳）"),
       summ["不符"] == 0 and summ["证据不完整"] == 0 and (p_ok or not summ[reqtrace.BLIND])
       and summ["符合"] + summ["切换期间失败"] + summ[reqtrace.BLIND] == len(REQS),
       {**summ, "不符或不完整的": [[x["tag"], x["res"], x["判定"], x["原因"]] for x in per if x["判定"] in ("不符", "证据不完整")][:10]})
finally:
    mi.stop()
    lab.stop()
    report["fails"] = fails
    report["请求"] = REQS
    with open(os.path.join(OUT, "report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
print("失败：", fails if fails else "无")
sys.exit(1 if fails else 0)
