#!/usr/bin/env python3
"""家宽版（mihomo / FlClash）：刚启动时，手选的节点会不会被地区组跳过。

起因（2026-12-14，审核第 2 轮重跑 live.py 时看到的）：内核一启动就给故障转移组的成员测一次速；有几个“X·手动”这一次测成
“不通”，时间上在订阅的节点装进来前后。闲着的组（lazy）要等被用到、再到下一个检查的时刻才重测；这段时间里地区组跳过
“X·手动”，用严筛选的第一个。

2026-12-15 家宽版审核第 3 轮（C01、C02）以后重写：
  - 三种“放回上次的选择”的做法分开跑（--mode）：
      api     控制口一通就用 API 点选（第 2 轮的做法，压力最大：那一刻订阅可能还没装进来，原版内核会回 400）；
      ready   等订阅装进来（两个手动层的成员里都有了要选的节点）再用 API 点选；
      replay  只用于 FlClashCore：像 App 那样，把上次的选择随 config.setup 一起交给内核（selected-map；内核应用配置以后
              按组名 ForceSet，再开监听，见 flcore.py），不再用 API 点；
  - 每回分开记：选择有没有被接受（api / ready 看返回码；replay 没有返回码，记“手动层第一次读到选的节点”的时刻）、
    首个请求的出口、首次“连着两次到手选的”（从这条路第一个请求发出算起：第一次的开始、第一次的完成、第二次的完成）、
    之后又偏离了几次、到本地区别的节点、本地区以外、直连、失败（按种类）；
  - 不再一到“连着两次”就停：整个窗口都发请求（--window 秒；给了 --settle 时，两条路都连着两次以后再看这么多秒就停）；
  - 每个请求记下发出那一刻，日志里这几个组“最后一次测完”的结果（台湾·手动、台湾·故障转移、台湾家宽·手动）。
    测速结果记在组这个对象上，引用它的各个组共用（13 条轮换链里都有 台湾·故障转移，谁最后测完谁说了算；日志的测速行
    不带是哪个组发起的），所以不再说“它在轮换‘台湾’里第一次测速”（第 2 轮那样写不对）；
  - 每个请求带序号（reqtrace.py），结果、源站、内核日志逐个对上；
  - 只看出口是哪个节点；这个脚本不看 DNS（第 2 轮记录说“不经国内 DNS”不是这个实验量出来的）。
  - 读组的当前选择时，组还读不到（原版内核先开控制口、再装配置：hub.go 里 route.Start 在 ApplyConfig 之前；机器忙时
    这段间隔变长）记成“读不到（返回码）”，不让整组实验停下（2026-12-15 第三次正式跑：api 做法第 4 回在这里拿到 404，
    脚本直接退出，那一组作废重跑）。
退出码：0 = 跑完了（结果看 startup.json）。这是量现象的脚本，不判“通过”；首个请求没到手选的节点照实记下。
        逐请求对账有“不符”（出口不在本地区、直连、对不上）时退出码 1。

用法：python3 -I startup.py <输出目录> <端口起点（<32768，每回 +100）> <回数> [--mode api|ready|replay] [--interval 秒]
          [--window 秒] [--settle 秒] [--stop-after-misses N]
      CORE=flclash FLCLASH_CORE_BIN=… 时换成 FlClash 0.9.5 自带的内核（replay 只能用它）。
      --tw-pick：台湾·手动 点哪个（默认 台湾 02，和排第一的 台湾 01 同档；点 台湾 家宽 01 / 02 时看被跳过的那一下会不会换到
      更便宜的普通档——审核第 3 轮 C02 第 6 点“跨档”）。
      --stop-after-misses N：已经有 N 回首个请求没到手选的就不再开新的一回（给发布值 300 秒的有条件实验用：先等到一回
      “被跳过”，再看它多久回来）。"""
import argparse
import json
import os
import re
import sys
import time
import urllib.error

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh  # noqa: E402
import flcore  # noqa: E402
import reqtrace  # noqa: E402
import jkbuild  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("base0", type=int)
ap.add_argument("trials", type=int)
ap.add_argument("--mode", default="api", choices=("api", "ready", "replay"))
ap.add_argument("--interval", type=int, default=5)
ap.add_argument("--window", type=float)
ap.add_argument("--settle", type=float)
ap.add_argument("--stop-after-misses", type=int)
ap.add_argument("--tw-pick", default="台湾 02", choices=("台湾 02", "台湾 家宽 01", "台湾 家宽 02"))
A = ap.parse_args()
OUT_ROOT, BASE0, TRIALS, MODE, INTERVAL = A.out, A.base0, A.trials, A.mode, A.interval
WINDOW = A.window or 3 * INTERVAL + 8
assert BASE0 + 100 * TRIALS < 32768
if MODE == "replay" and os.environ.get("CORE") != "flclash":
    raise SystemExit("replay 只用于 FlClashCore（CORE=flclash）")
os.makedirs(OUT_ROOT, exist_ok=True)
NODES = [("台湾 01", 1, 10), ("台湾 02", 2, 10), ("台湾 家宽 01", 3, 10), ("台湾 家宽 02", 4, 10),
         ("香港 01", 5, 10), ("日本 01", 6, 10), ("新加坡 家宽 01", 7, 10), ("美国 家宽 01", 8, 10)]
NAMES = {n: f"n{i}" for n, i, _ in NODES}
# 两条路：手动层 → 选的节点、业务组 → 选的、地区组（看它当时用谁）、访问的主机、应到、本地区的节点、要看最后一次测速的组
PATHS = {
    "台湾·手动": {"pick": A.tw_pick, "biz": "国外默认", "choice": "台湾", "region": "台湾·故障转移", "host": "en.wikipedia.org",
                "want": NAMES[A.tw_pick], "local": {"n1", "n2", "n3", "n4"}, "watch": ["台湾·手动", "台湾·故障转移"]},
    "台湾家宽·手动": {"pick": "台湾 家宽 02", "biz": "Claude", "choice": "台湾家宽", "region": "台湾家宽", "host": "claude.ai",
                  "want": "n4", "local": {"n3", "n4"}, "watch": ["台湾家宽·手动"]},
}
SELECTED_MAP = {**{m: p["pick"] for m, p in PATHS.items()}, **{p["biz"]: p["choice"] for p in PATHS.values()}}
PROFILE_SHA = jkbuild.profile_sha()


HC = re.compile(r'^time="([^"]+)".*Health Checked, proxy: ([^,]+), url: [^,]+, alive: (\w+), delay: (\d+) ms uid: \{([^}]*)\}')


def health_series(log, names):
    """日志里这几个组每次测完的结果：{名字: [(绝对秒, alive, delay, 任务 uid 前 8 位)]}"""
    out = {n: [] for n in names}
    with open(log, encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = HC.search(ln)
            if m and m.group(2) in out:
                out[m.group(2)].append((reqtrace._epoch(m.group(1)), m.group(3) == "true", int(m.group(4)), m.group(5)[:8]))
    return out


def now_of(mi, g):
    """组当前用的是谁；组还读不到（控制口已开、配置还没装好时原版内核回 404）记成“读不到（返回码）”。"""
    try:
        return mi.group(g).get("now")
    except urllib.error.HTTPError as e:
        return f"读不到（{e.code}）"


def last_before(series, t):
    xs = [x for x in series if x[0] <= t]
    return "还没测完过" if not xs else ("通" if xs[-1][1] else "不通")


def is_ready(mi):
    try:
        return all(p["pick"] in (mi.group(m).get("all") or []) for m, p in PATHS.items())
    except Exception:   # noqa: BLE001  控制口刚起来时偶尔读不到
        return False


def select_all(mi):
    codes = {}
    for m, p in PATHS.items():
        codes[m] = mi.select(m, p["pick"])[0]
        codes[p["biz"]] = mi.select(p["biz"], p["choice"])[0]
    return codes


trials, misses = [], 0
for k in range(TRIALS):
    if A.stop_after_misses and misses >= A.stop_after_misses:
        break
    base = BASE0 + 100 * k
    out = os.path.join(OUT_ROOT, f"t{k}")
    os.makedirs(out, exist_ok=True)
    cfg, cfg_sha = jkbuild.build(out, base, NODES, INTERVAL)
    lab = mh.Lab(base, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], out)
    rec = {"trial": k, "做法": MODE}
    mi, traced, t_ready = None, [], None
    try:
        t0 = time.time()
        mi = flcore.make(out, cfg, base + 8, SELECTED_MAP if MODE == "replay" else None)
        rec["内核起来（秒）"] = round(time.time() - t0, 2)
        if MODE == "api":
            rec["选择返回码"] = select_all(mi)
        elif MODE == "ready":
            while time.time() - t0 < 15 and not is_ready(mi):
                time.sleep(0.05)
            t_ready = time.time() if is_ready(mi) else None
            rec["选择返回码"] = select_all(mi)
        else:
            rec["选择返回码"] = "（replay：随 config.setup 交给内核，没有返回码）"
        rec["选完（秒）"] = round(time.time() - t0, 2)
        res = {m: [] for m in PATHS}
        seen_pick = {m: None for m in PATHS}
        pair_end = {m: None for m in PATHS}
        while time.time() - t0 < WINDOW:
            if t_ready is None and is_ready(mi):
                t_ready = time.time()
            for m, p in PATHS.items():
                x = reqtrace.req(base + 7, p["host"], base, f"{k}-{len(traced)}", timeout=8.0)
                x.update({"ok": p["local"], "may_fail": set(NAMES.values()) | {"占位"}, "path": m})
                traced.append(x)
                snap = {"手动层": now_of(mi, m), "地区组": now_of(mi, p["region"])}
                if p["biz"] == "国外默认":
                    snap["轮换“台湾”"] = now_of(mi, p["choice"])
                if seen_pick[m] is None and snap["手动层"] == p["pick"]:
                    seen_pick[m] = round(time.time() - t0, 2)
                res[m].append({"tag": x["tag"], "开始": round(x["t0"] - t0, 2), "结束": round(x["t1"] - t0, 2),
                               "结果": x["res"], "请求完成后读到的": snap})
                r = res[m]
                if pair_end[m] is None and len(r) >= 2 and r[-1]["结果"] == r[-2]["结果"] == "node=" + p["want"]:
                    pair_end[m] = time.time()
            if A.settle is not None and all(pair_end.values()) and time.time() - max(pair_end.values()) >= A.settle:
                break
            time.sleep(0.5)
        rec["订阅装进来（秒；两个手动层里都有了要选的节点，控制口读到的）"] = round(t_ready - t0, 2) if t_ready else None
        rec["手动层第一次读到选的节点（秒）"] = seen_pick
        rec["请求"] = res
    finally:
        if mi:
            mi.stop()
        lab.stop()
    hs = health_series(os.path.join(out, "mihomo.log"), {w for p in PATHS.values() for w in p["watch"]})
    rec["测速结果（秒，相对脚本启动内核；通否、延迟毫秒、任务）"] = {
        n: [[round(x[0] - t0, 2), x[1], x[2], x[3]] for x in v] for n, v in hs.items()}
    per, summ = reqtrace.attribute(traced, os.path.join(out, "mihomo.log"), lab.events(), base, NAMES)
    by_tag = {x["tag"]: x for x in per}
    for m, p in PATHS.items():
        for r in rec["请求"][m]:
            x = by_tag[r["tag"]]
            r["对账"] = x["判定"]
            if x["原因"]:
                r["对账原因"] = x["原因"]
            r["请求发出时各组最后一次测完的结果"] = {w: last_before(hs[w], x["t0"]) for w in p["watch"]}
    rec["逐请求对账"] = summ
    rec["配置 sha256"] = cfg_sha
    misses += any(rec["请求"][m] and rec["请求"][m][0]["结果"] != "node=" + PATHS[m]["want"] for m in PATHS)
    trials.append(rec)
    print(json.dumps({"trial": k, "首个请求": {m: (rec["请求"][m] or [{}])[0].get("结果") for m in PATHS},
                      "选择返回码": rec["选择返回码"],
                      "订阅装进来": rec["订阅装进来（秒；两个手动层里都有了要选的节点，控制口读到的）"],
                      "对账": {kk: v for kk, v in summ.items() if kk in ("符合", "切换期间失败", "证据不完整", "不符")}},
                     ensure_ascii=False), flush=True)

PAIR_KEY = "首次连着两次到手选的（秒，从这条路第一个请求发出算：第一次开始、第一次完成、第二次完成）"


def path_view(t, m):
    """一回里一条路的结果"""
    p, rs = PATHS[m], t["请求"][m]
    want = "node=" + p["want"]
    codes = t["选择返回码"]
    accepted = None if isinstance(codes, str) else (codes[m] == 204 and codes[p["biz"]] == 204)
    first = rs[0] if rs else None
    pair = next((i for i in range(len(rs) - 1) if rs[i]["结果"] == rs[i + 1]["结果"] == want), None)
    t_first = first["开始"] if first else 0
    after = rs[pair + 2:] if pair is not None else []
    other_local = {"node=" + n for n in p["local"]} - {want}
    return {
        "接受": accepted,
        "首个请求": first["结果"] if first else None,
        "首个请求到手选的": bool(first) and first["结果"] == want,
        PAIR_KEY: None if pair is None else [round(rs[pair]["开始"] - t_first, 2), round(rs[pair]["结束"] - t_first, 2),
                                            round(rs[pair + 1]["结束"] - t_first, 2)],
        "之后又偏离的请求数": sum(1 for r in after if r["结果"] != want),
        "到本地区别的节点的请求数": sum(1 for r in rs if r["结果"] in other_local),
        "到本地区以外的请求数（不含直连）": sum(1 for r in rs if r["结果"].startswith("node=") and r["结果"] != "node=direct"
                                    and r["结果"][5:] not in p["local"]),
        "直连的请求数": sum(1 for r in rs if r["结果"] == "node=direct"),
        "失败的请求（按种类）": {f: sum(1 for r in rs if r["结果"] == f)
                         for f in sorted({r["结果"] for r in rs if not r["结果"].startswith("node=")})},
        "没到手选的请求（开始秒、结果、发出时各组最后一次测完的结果）": [
            [r["开始"], r["结果"], r["请求发出时各组最后一次测完的结果"]] for r in rs if r["结果"] != want][:12],
        "请求数": len(rs),
    }


def summarize(trials):
    out = {}
    for m in PATHS:
        v = [path_view(t, m) for t in trials]
        acc = [x for x in v if x["接受"] is not False]
        times = [x[PAIR_KEY] for x in acc]
        out[m] = {
            "回数": len(v),
            "未选上（返回码不是 204）的回数": sum(1 for x in v if x["接受"] is False),
            "选上了（或 replay）的回数": len(acc),
            "其中首个请求没到手选的": sum(1 for x in acc if not x["首个请求到手选的"]),
            "其中窗口内一直没连着两次到手选的": sum(1 for x in times if x is None),
            "其中连着两次以后又偏离的回数": sum(1 for x in acc if x["之后又偏离的请求数"]),
            "最晚的“首次连着两次”（秒：第一次开始、第一次完成、第二次完成）":
                max([x for x in times if x] or [None], key=lambda x: x[2] if x else -1),
            "所有回合计：到本地区别的节点 / 本地区以外 / 直连 的请求数":
                [sum(x["到本地区别的节点的请求数"] for x in v), sum(x["到本地区以外的请求数（不含直连）"] for x in v),
                 sum(x["直连的请求数"] for x in v)],
            "所有回合计：中途失败的请求（按种类）": {f: sum(x["失败的请求（按种类）"].get(f, 0) for x in v)
                                       for f in sorted({f for x in v for f in x["失败的请求（按种类）"]})},
            "所有回合计：请求数": sum(x["请求数"] for x in v),
            "每回": v,
        }
    both = [t for t in trials if all(path_view(t, m)["接受"] is not False for m in PATHS)]
    out["两条路都选上了的回数"] = len(both)
    out["其中任一条路首个请求没到手选的回数"] = sum(1 for t in both if any(not path_view(t, m)["首个请求到手选的"] for m in PATHS))
    out["逐请求对账（所有回合计）"] = {kk: sum(t["逐请求对账"].get(kk, 0) for t in trials)
                             for kk in ("符合", "切换期间失败", "证据不完整", "不符")}
    out["逐请求对账：失败拨号（所有回合计）"] = {}
    for t in trials:
        for h, n in t["逐请求对账"]["失败拨号（按请求对上的行）"].items():
            out["逐请求对账：失败拨号（所有回合计）"][h] = out["逐请求对账：失败拨号（所有回合计）"].get(h, 0) + n
    return out


summary = {"内核": flcore.describe(), "公开稿 sha256": PROFILE_SHA, "做法": MODE, "回数": len(trials),
           "检查间隔（实验值）": INTERVAL, "台湾·手动 点的": A.tw_pick, "窗口（秒）": WINDOW, "settle（秒）": A.settle,
           "stop_after_misses": A.stop_after_misses,
           "说明": "两条路出自同一次启动，不是两份独立样本；回数少，不代表真实频率。“秒”从脚本启动内核算，"
                   "“首次连着两次”从这条路第一个请求发出算；都不是从手机上点开 App 算。",
           **summarize(trials), "trials": trials}
with open(os.path.join(OUT_ROOT, "startup.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print(json.dumps({k: (v if k not in PATHS else {kk: vv for kk, vv in v.items() if kk != "每回"})
                  for k, v in summary.items() if k != "trials"}, ensure_ascii=False))
sys.exit(1 if summary["逐请求对账（所有回合计）"]["不符"] else 0)
