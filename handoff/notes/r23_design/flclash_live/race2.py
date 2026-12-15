#!/usr/bin/env python3
"""家宽版 FlClash（mihomo）：比较两种“链”的写法在“手选节点刚挂”时会不会先跳到下一个地区（2026-12-14）。
起因：GPT 独立写的家宽版（2026-12-14 使用者转来）把每个地区的节点直接排在链里该地区的池子后面；
race.py 量过我们现在的写法 8 次里 2 次先跳到台湾（3.6–5.5 秒，检查间隔缩成 5 秒）。这里看照做以后还跳不跳。
实验台、改动和 race.py 一样（本机 SOCKS5 假节点、健康检查改 http、间隔缩成 5 秒、DNS 换本机替身），另外：
  （2026-12-14 第一次跑时 dist 还是只套地区池子的写法，用的名字是 base / flat，结果在 race2_runs.json；
    使用者当天定了照 flat 改，dist 改了以后这里换成 dist / old 两种）
  VARIANT=dist ：dist 原样（12-14 起：每条链加 include-all-providers 和“链里第一个地区池子”的同一个 filter，
                 dist 里用 YAML 别名引用。mihomo 多 filter 时按 filter 先后重排，池子名字只匹配自己地区第一档，
                 所以顺序是：本地区池子、本地区各档节点、其余地区池子（原顺序））；
  VARIANT=old  ：把链上这几项去掉，回到 12-14 以前只套地区池子的写法（= 当时的 base）。
  MODE=refuse / reset / blackhole：节点怎么挂（拒绝连接 / 接了马上断 / 接了不回）。
  PIN=02：手选 香港 02，挂 02，应到 香港 01；PIN=01：不手选（默认 香港 01），挂 01，应到 香港 02。
另外记每一轮各节点被测了多少次（只看 /generate_204），比较两种写法的测速量。
2026-12-14 审核第 1 轮 F10 以后：开局出口不对（40 秒内没等到，或挂之前再确认一次不对）的那一回判无效、不计入；
每个请求记开始、结束的秒数和结果（node=… 是实际出口，其余是失败的种类：HTTP 状态行 / timeout / oserr）；
有无效的回、跳出香港、直连、或最后不在该在的节点，退出码非 0。“0 回跳出”只说明这几回没观察到，不证明不会跳。
用法：python3 -I race2.py <运行目录> <base_port> <次数> <dist|old> <refuse|reset|blackhole> <01|02|tw>
  起始端口请选 32768 以下：节点“挂掉”时实验台关掉它的端口、恢复时再打开，Linux 默认把 32768–60999 分给临时连接，中间可能被占用（2026-12-14 两次因此没跑完）。
2026-12-14 起另设 CORE=flclash、FLCLASH_CORE_BIN=<FlClashCore> 就换成 FlClash 0.9.5 自带的内核跑（flcore.py）。
2026-12-14 家宽版审核第 2 轮以后（B04、B07、B09）：
  - PIN=tw：非香港出发、没有香港的链（OpenAI → 台湾·无港，访问 chatgpt.com）：默认 台湾 01，挂它，应到 台湾 家宽 01；
  - “跳出本地区次数”“本地区别的档次数”（跳到本地区更贵的档）都进退出判据（以前后者只统计）；
  - 每回记“最后失败开始”“最后失败结束”“首次正确完成”（以前的“失败到”取的是最后一个失败请求的开始时刻，名字容易误读）；
  - 记公开稿和实验配置的 sha256（以前只记配置大小）；
  - 开局先发直连正对照（规则交给直连的名字，路径 /control-direct），最后读内核日志按最后出口分类（logcheck.py），
    成功连接的最后出口有直连、或拨号失败的最后一跳不是节点 / 占位，退出码非 0。
2026-12-15 家宽版审核第 3 轮以后（C03–C05）：
  - 每个请求都带序号（reqtrace.py；挂之前的正对照、测速量时的业务请求、开局确认也带），按序号、本机端口把客户端结果、
    源站事件、内核日志逐个对上，每个请求判 符合 / 切换期间失败 / 证据不完整 / 不符（以前只按整份日志数，失败行没对到
    请求上；“源站见到的直连 0”其实只是看了返回）；日志里对不上任何请求的连接行也记下来，有就算证据不完整；
  - 成功的最后出口要在登记的节点名单里（logcheck.py allowed_exits），以前除直连外都放行；
  - 失败种类按请求数记（以前存的是“这一回出现过哪几种”，汇总时变成了回数）；502、超时以外的失败（空回复、连接异常等）算不过；
  - 台湾起步多放一个更贵档的 台湾 蜂窝 01：以前台湾只有两个节点，“跳到本地区别的档 0 次”在这个夹具里不可能不是 0；
  - 退出码分开：1 = 看到了不该有的（跳出本地区、别的档、直连、最后不对、不符、不该有的失败种类、正对照或日志可疑）；
    2 = 没看到不该有的，但有请求证据不完整（多半是拨号失败没写地址）；0 = 都没有。汇总见 race2_sum.py。"""
import json
import os
import sys
import time

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh  # noqa: E402
import flcore  # noqa: E402  CORE=flclash 时换成 FlClash 0.9.5 自带的内核
import hashlib  # noqa: E402
import logcheck  # noqa: E402
import reqtrace  # noqa: E402
import yaml  # noqa: E402

OUT, BASE, TRIALS, VARIANT, MODE, PIN = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5], sys.argv[6]
assert VARIANT in ("dist", "old") and MODE in ("refuse", "reset", "blackhole") and PIN in ("01", "02", "tw")
os.makedirs(OUT, exist_ok=True)
MIX, API, DNSL = BASE + 7, BASE + 8, BASE + 9
DDNS, SDNS = BASE + 3, BASE + 4
INTERVAL = 5
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
NODES = [("香港 蜂窝 01", 1, 10), ("香港 家宽 01", 2, 10), ("香港 01", 3, 10), ("香港 02", 4, 10),
         ("新加坡 星链 01", 5, 10), ("新加坡 家宽 01", 6, 10),
         ("台湾 家宽 01", 7, 10), ("台湾 01", 8, 10),
         ("日本 01", 9, 10), ("美国 家宽 01", 10, 10), ("英国 01", 11, 10),
         ("台湾 蜂窝 01", 12, 10)]       # 2026-12-15（C05）：台湾多一个更贵的档，看“跳到本地区别的档”
NAME = {f"n{i}": n for n, i, _ in NODES}
# 每种起点：访问的主机、开局出口、挂哪个、应到哪个、本地区的节点
SCEN = {"02": ("en.wikipedia.org", "node=n4", "n4", "node=n3", {"node=n1", "node=n2", "node=n3", "node=n4"}),
        "01": ("en.wikipedia.org", "node=n3", "n3", "node=n4", {"node=n1", "node=n2", "node=n3", "node=n4"}),
        "tw": ("chatgpt.com", "node=n8", "n8", "node=n7", {"node=n7", "node=n8", "node=n12"})}
HOST, FIRST, KILL, WANT, LOCAL = SCEN[PIN]
CONTROL_PATH = "/control-direct"
CONTROL_HOSTS = ("captive.apple.com", "www.baidu.com")

PROFILE = os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml")
with open(PROFILE, "rb") as f:
    PROFILE_SHA = hashlib.sha256(f.read()).hexdigest()
with open(PROFILE, encoding="utf-8") as f:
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
assert hc["interval"] == 300 and hc["lazy"] is True, hc
hc.update({"url": HURL, "interval": INTERVAL})
conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                    "exclude-type": pv["exclude-type"], "override": pv["override"]}}
G = {g["name"]: g for g in conf["proxy-groups"]}
chains = []
for g in conf["proxy-groups"]:
    if "url" in g:
        assert g["interval"] == 300, g["name"]
        g["url"] = HURL
        g["interval"] = INTERVAL
    pools = [x for x in g.get("proxies", []) if x.endswith("·故障转移")]
    if g["type"] == "fallback" and len(pools) > 1:
        chains.append(g["name"])
        first = G[g["proxies"][0]]
        assert g["filter"] == first["filter"] and g["include-all-providers"] is True, g["name"]
        if VARIANT == "old":
            for k in ("include-all-providers", "filter", "exclude-type", "empty-fallback"):
                del g[k]
assert len(chains) == 13, chains
cfg = os.path.join(OUT, "config.yaml")
mh.write_yaml(cfg, conf)
mh.write_yaml(os.path.join(OUT, "sub1.yaml"), {"proxies": [mh.socks_node(n, BASE, i, udp=True) for n, i, _ in NODES]})
mh.copy_geodata(OUT)
rc, out = mh.check(OUT, cfg)
print("mihomo -t：", rc, out.splitlines()[-1][:200], "| 配置大小", os.path.getsize(cfg))
if rc != 0:
    print(out[-3000:])
    sys.exit(1)

lab = mh.Lab(BASE, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], OUT)
mi = flcore.make(OUT, cfg, API)
with open(cfg, "rb") as f:
    CFG_SHA = hashlib.sha256(f.read()).hexdigest()
report = {"内核": flcore.describe(), "variant": VARIANT, "mode": MODE, "pin": PIN, "interval_s": INTERVAL, "config_bytes": os.path.getsize(cfg),
          "公开稿 sha256": PROFILE_SHA, "实验配置 sha256": CFG_SHA, "访问": HOST, "挂": KILL, "应到": WANT,
          "members": {}, "trials": [], "probes": {}}
TRACED = []      # 挂了以后的请求（判定用）
PRE = []         # 挂之前的请求（正对照、测速量时的业务请求、开局确认）：也带序号对账，日志里每条连接行都要对得上一个请求
ALL_NODES = {f"n{i}" for _, i, _ in NODES}


def pre(host, tag, ok, path="/hello"):
    x = reqtrace.req(MIX, host, BASE, tag, path=path, timeout=5)
    x.update({"ok": ok, "may_fail": set() if ok == {"direct"} else ALL_NODES | {"占位"}})
    PRE.append(x)
    return x["res"]


def probes_between(t0, t1):
    c = {}
    for e in lab.events():
        if e.get("kind") == "probe" and t0 <= e["t"] < t1:
            n = NAME.get(e["node"], e["node"])
            c[n] = c.get(n, 0) + 1
    return c


try:
    time.sleep(4)
    report["members"] = {g: mi.group(g).get("all") for g in ("香港", "台湾·无港", "美国")}
    print("成员：", json.dumps(report["members"], ensure_ascii=False))
    # 直连正对照（B04）：规则交给直连的名字要直连到源站，内核日志里也要看得到
    report["正对照"] = [[h, pre(h, f"ctl-{i}", {"direct"}, path=CONTROL_PATH)] for i, h in enumerate(CONTROL_HOSTS)]
    # 测速量：先空闲 6 个间隔（lazy：没人用的组不测），再一直用 国外默认 和 Claude 6 个间隔
    t0 = time.time()
    time.sleep(INTERVAL * 6)
    t1 = time.time()
    report["probes"]["空闲（每轮）"] = {k: round(v / 6, 2) for k, v in sorted(probes_between(t0, t1).items())}
    while time.time() - t1 < INTERVAL * 6:
        pre("en.wikipedia.org", f"use-{len(PRE)}", ALL_NODES)
        pre("claude.ai", f"use-{len(PRE)}", ALL_NODES)
        time.sleep(0.5)
    t2 = time.time()
    report["probes"]["在用 国外默认+Claude（每轮）"] = {k: round(v / 6, 2) for k, v in sorted(probes_between(t1, t2).items())}
    print("测速：", json.dumps(report["probes"], ensure_ascii=False))
    if PIN == "02":
        st = mi.select("香港·手动", "香港 02")
        assert st[0] == 204, st
    first = FIRST
    for k in range(TRIALS):
        t = time.time()
        ok = False
        while time.time() - t < 40:
            if pre(HOST, f"start-{k}-{len(PRE)}", ALL_NODES) == first:
                ok = True
                break
            time.sleep(0.5)
        time.sleep(1 + (k * 0.7) % INTERVAL)        # 挂的时刻相对检查的时刻错开
        again = pre(HOST, f"again-{k}", ALL_NODES)
        if not ok or again != first:                 # 开局出口不对：这一回无效，不挂、不计
            res = {"trial": k, "无效": f"开局出口应是 {first}，等到了：{ok}，挂之前再确认：{again}"}
            report["trials"].append(res)
            print(json.dumps(res, ensure_ascii=False), flush=True)
            time.sleep(INTERVAL * 2)
            continue
        lab.mode(KILL, MODE)
        seq, t0 = [], time.time()
        while time.time() - t0 < INTERVAL * 4:
            x = reqtrace.req(MIX, HOST, BASE, f"{PIN}-{MODE}-{k}-{len(seq)}", timeout=5)
            x.update({"trial": k, "ok": {WANT[5:]}, "may_fail": {KILL}})
            TRACED.append(x)
            r = x["res"]
            seq.append([round(x["t0"] - t0, 1), r, round(x["t1"] - t0, 1), x["tag"]])
            time.sleep(0.3)
        lab.mode(KILL, "up")
        away = [x for x in seq if x[1].startswith("node=") and x[1] not in LOCAL]
        other_local = [x for x in seq if x[1] in LOCAL and x[1] != WANT and x[1] != first]
        fails = [x for x in seq if not x[1].startswith("node=")]
        good = [x for x in seq if x[1] == WANT]
        res = {"trial": k, "跳出本地区次数": len(away), "跳到": sorted({NAME.get(x[1][5:], x[1]) for x in away}),
               "从": away[0][0] if away else None, "到": away[-1][0] if away else None,
               "本地区别的档次数": len(other_local), "别的档": sorted({NAME.get(x[1][5:], x[1]) for x in other_local}),
               "失败次数": len(fails), "最后失败开始": fails[-1][0] if fails else None,
               "最后失败结束": max(x[2] for x in fails) if fails else None,
               "首次正确完成": good[0][2] if good else None,
               "直连次数": sum(1 for x in seq if x[1] == "node=direct"), "最后": seq[-1][1], "请求数": len(seq),
               "失败种类（按请求数）": {f: sum(1 for x in fails if x[1] == f) for f in sorted({x[1] for x in fails})},
               "逐请求（开始秒、结果、结束秒、序号）": seq}
        report["trials"].append(res)
        print(json.dumps(res, ensure_ascii=False), flush=True)
        time.sleep(INTERVAL * 2)
finally:
    mi.stop()
    lab.stop()
    try:
        report["内核日志"] = logcheck.read(os.path.join(OUT, "mihomo.log"), BASE, [i for _, i, _ in NODES], CONTROL_HOSTS,
                                       (DDNS, SDNS), allowed_exits=set(NAME.values()))
        per, summ_all = reqtrace.attribute(PRE + TRACED, os.path.join(OUT, "mihomo.log"), lab.events(), BASE,
                                           {n: f"n{i}" for n, i, _ in NODES})
        post = {x["tag"] for x in TRACED}
        summ = {v: sum(1 for x in per if x["tag"] in post and x["判定"] == v) for v in ("符合", "切换期间失败", "证据不完整", "不符")}
        summ["失败拨号（按请求对上的行）"] = {}
        for x in per:
            if x["tag"] in post:
                for h in x["失败拨号"]:
                    summ["失败拨号（按请求对上的行）"][h] = summ["失败拨号（按请求对上的行）"].get(h, 0) + 1
        report["逐请求对账（挂了以后的请求）"] = summ
        report["逐请求对账（挂之前的请求）"] = {v: sum(1 for x in per if x["tag"] not in post and x["判定"] == v)
                                       for v in ("符合", "切换期间失败", "证据不完整", "不符")}
        report["日志里没对上任何请求的连接行"] = summ_all["日志里没对上这些请求的连接行"]
        report["逐请求对账明细"] = [x for x in per if x["tag"] in post or x["判定"] != "符合"]
    except OSError as e:
        report["内核日志"] = {"读不了": type(e).__name__}
    with open(os.path.join(OUT, "race2.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
bad = [x for x in report["trials"] if "无效" in x]
tr = [x for x in report["trials"] if "无效" not in x]
lg = report["内核日志"]
ctl_ok = all(r == "node=direct" for _, r in report.get("正对照", [])) and lg.get("正对照记上的直连", 0) >= len(CONTROL_HOSTS)
EXPECTED_FAIL = ("HTTP/1.1 502 Bad Gateway", "timeout")
odd_fail = sorted({f for x in tr for f in x["失败种类（按请求数）"] if f not in EXPECTED_FAIL})
# 日志可疑里“未知（没有地址）”单独看：它进“证据不完整”（退出码 2），别的可疑算不过（退出码 1）
unknown_only = set(lg.get("可疑", {})) <= {"未知（没有地址）"}
log_ok = ctl_ok and not lg.get("直连") and unknown_only
summ = report.get("逐请求对账（挂了以后的请求）", {})
print(f"[{VARIANT}/{MODE}/PIN={PIN}] 有效 {len(tr)} 回（无效 {len(bad)}）；观察到跳出本地区：{sum(1 for x in tr if x['跳出本地区次数'])}/{len(tr)}；"
      f"跳到本地区别的档：{sum(1 for x in tr if x['本地区别的档次数'])}/{len(tr)}；"
      f"有失败请求：{sum(1 for x in tr if x['失败次数'])}/{len(tr)}（共 {sum(x['失败次数'] for x in tr)} 个）；"
      f"直连：{sum(x['直连次数'] for x in tr)}；最后都到 {WANT}：{all(x['最后'] == WANT for x in tr)}；"
      f"正对照和内核日志：{'没问题' if log_ok else json.dumps(lg, ensure_ascii=False)[:300]}；"
      f"502 和超时以外的失败：{odd_fail or '无'}；逐请求：{json.dumps(summ, ensure_ascii=False)}")
pre_summ = report.get("逐请求对账（挂之前的请求）", {})
violation = (bad or not tr or not log_ok or odd_fail or summ.get("不符", 1) or pre_summ.get("不符", 1)
             or any(x["跳出本地区次数"] or x["本地区别的档次数"] or x["直连次数"] or x["最后"] != WANT for x in tr))
# 日志里有对不上任何请求的连接行（不是这里发的）：说不清是什么，也算证据不完整
incomplete = (summ.get("证据不完整", 0) or pre_summ.get("证据不完整", 0) or lg.get("可疑")
              or report.get("日志里没对上任何请求的连接行", 1))
report["判定"] = {"退出码": 1 if violation else 2 if incomplete else 0,
                "说明": "1 = 看到了不该有的；2 = 没看到不该有的，但有请求证据不完整；0 = 都没有",
                "502 和超时以外的失败": odd_fail}
with open(os.path.join(OUT, "race2.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
sys.exit(report["判定"]["退出码"])
