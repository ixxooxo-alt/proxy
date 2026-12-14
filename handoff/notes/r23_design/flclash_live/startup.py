#!/usr/bin/env python3
"""家宽版（mihomo / FlClash）：刚启动时，手选的节点会不会被地区组跳过。

起因（2026-12-14，审核第 2 轮重跑 live.py 时看到的）：内核一启动，就给每个故障转移组的成员测一次速；
有几个“X·手动”这一次测成“不通”（65535 ms，前后不到几毫秒），时间上在订阅的节点装进来之前后。
闲着的组（lazy）要等被用到、再过一个间隔才重测；这段时间里地区组跳过“X·手动”，直接用严筛选的第一个。
手动层没点过时它排第一的也是这个节点，看不出差别；点过别的节点时，就是“手选的被跳过”。

做法（每回都重新启动内核，模拟 App 启动后把上次的手选放回去）：
  1. 起实验台和内核，API 一通就把 台湾·手动 点成“台湾 02”、台湾家宽·手动 点成“台湾 家宽 02”（都不是排第一的）；
     国外默认 → 台湾，Claude → 台湾家宽。
  2. 记下内核日志里这两个手动层第一次测速的结果，和当时两个地区组用的是谁。
  3. 每 0.5 秒各发一个请求，直到连着两次都到了手选的节点（或 3 个间隔以后还没到）。记下每个请求的结果。
  只看出口是哪个节点。实验参数：检查间隔 5 秒（发布值 300 秒）、lazy 照发布值、文件来源、本机假节点。

用法：python3 -I startup.py <输出目录> <端口起点（<32768，每回 +100）> <回数>
      CORE=flclash FLCLASH_CORE_BIN=… 时换成 FlClash 0.9.5 自带的内核。
"""
import json
import os
import re
import sys
import time

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mh  # noqa: E402
import flcore  # noqa: E402
import hashlib  # noqa: E402
import yaml  # noqa: E402

OUT_ROOT, BASE0, TRIALS = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
assert BASE0 + 100 * TRIALS < 32768
os.makedirs(OUT_ROOT, exist_ok=True)
INTERVAL = 5
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"
NODES = [("台湾 01", 1, 10), ("台湾 02", 2, 10), ("台湾 家宽 01", 3, 10), ("台湾 家宽 02", 4, 10),
         ("香港 01", 5, 10), ("日本 01", 6, 10), ("新加坡 家宽 01", 7, 10), ("美国 家宽 01", 8, 10)]
PICKS = {"台湾·手动": ("台湾 02", "国外默认", "台湾", "台湾·故障转移", "en.wikipedia.org", "node=n2", "node=n1"),
         "台湾家宽·手动": ("台湾 家宽 02", "Claude", "台湾家宽", "台湾家宽", "claude.ai", "node=n4", "node=n3")}
PROFILE = os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml")
with open(PROFILE, "rb") as f:
    PROFILE_SHA = hashlib.sha256(f.read()).hexdigest()


def build(out, base):
    """和 live.py 同样改法：DNS 换替身、关 TUN、检查地址和间隔换成实验值，订阅换成本机文件。"""
    with open(PROFILE, encoding="utf-8") as f:
        conf = yaml.safe_load(f)
    ddns, sdns = base + 3, base + 4
    dns = conf["dns"]
    foreign, domestic = list(dns["nameserver"]), list(dns["direct-nameserver"])
    assert all(u.endswith("#" + DNS_GROUP) for u in foreign), foreign
    stand_f = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]

    def stand(v):
        if v == foreign:
            return stand_f
        if v == domestic:
            return [f"tcp://127.0.0.1:{ddns}"]
        if v == ["system"]:
            return [f"tcp://127.0.0.1:{sdns}"]
        raise RuntimeError(f"没见过的服务器列表 {v}")

    dns["nameserver"] = stand_f
    dns["direct-nameserver"] = [f"tcp://127.0.0.1:{ddns}"]
    dns["proxy-server-nameserver"] = [f"tcp://127.0.0.1:{ddns}"]
    dns["default-nameserver"] = [f"127.0.0.1:{ddns}"]
    for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
        dns[key] = {k: stand(v) for k, v in dns[key].items()}
    dns["listen"] = f"127.0.0.1:{base + 9}"
    conf.pop("tun", None)
    conf.update({"mixed-port": base + 7, "allow-lan": False, "bind-address": "127.0.0.1",
                 "external-controller": f"127.0.0.1:{base + 8}", "log-level": "debug", "find-process-mode": "off",
                 "geo-auto-update": False, "profile": {"store-selected": False, "store-fake-ip": False}})
    pv = conf["proxy-providers"]["订阅1"]
    hc = dict(pv["health-check"])
    assert hc["interval"] == 300 and hc["lazy"] is True, hc
    hc.update({"url": HURL, "interval": INTERVAL})
    conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                        "exclude-type": pv["exclude-type"], "override": pv["override"]}}
    for g in conf["proxy-groups"]:
        if "url" in g:
            assert g["interval"] == 300 and g.get("lazy") is True, g["name"]
            g["url"] = HURL
            g["interval"] = INTERVAL
    cfg = os.path.join(out, "config.yaml")
    mh.write_yaml(cfg, conf)
    mh.write_yaml(os.path.join(out, "sub1.yaml"), {"proxies": [mh.socks_node(n, base, i, udp=True) for n, i, _ in NODES]})
    mh.copy_geodata(out)
    with open(cfg, "rb") as f:
        return cfg, hashlib.sha256(f.read()).hexdigest()


def first_checks(log, names):
    """内核日志里每个名字第一次测速的结果（alive、delay）和相对内核日志第一行的秒数。"""
    pat = re.compile(r'time="([^"]+)".*Health Checked, proxy: ([^,]+), url: [^,]+, alive: (\w+), delay: (\d+)')
    t0, out = None, {}
    with open(log, encoding="utf-8", errors="replace") as f:
        for ln in f:
            m = re.match(r'time="([^"]+)"', ln)
            if m and t0 is None:
                t0 = m.group(1)
            m = pat.search(ln)
            if m and m.group(2) in names and m.group(2) not in out:
                out[m.group(2)] = {"alive": m.group(3) == "true", "delay": int(m.group(4)), "时刻": m.group(1)[11:23]}
    return out


trials = []
for k in range(TRIALS):
    base = BASE0 + 100 * k
    out = os.path.join(OUT_ROOT, f"t{k}")
    os.makedirs(out, exist_ok=True)
    cfg, cfg_sha = build(out, base)
    lab = mh.Lab(base, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], out)
    rec = {"trial": k}
    mi = None
    try:
        t0 = time.time()
        mi = flcore.make(out, cfg, base + 8)
        rec["内核起来秒"] = round(time.time() - t0, 2)
        sel = {}
        for manual, (pick, biz, choice, region, host, want, first) in PICKS.items():
            sel[manual] = mi.select(manual, pick)[0]
            sel[biz] = mi.select(biz, choice)[0]
        rec["选择返回码"] = sel
        rec["选完秒"] = round(time.time() - t0, 2)
        rec["选完时地区组用的"] = {g: mi.group(g).get("now") for g in ("台湾·故障转移", "台湾家宽", "台湾")}
        res = {m: [] for m in PICKS}
        done = {m: None for m in PICKS}
        while time.time() - t0 < 3 * INTERVAL + 8 and not all(done.values()):
            for manual, (pick, biz, choice, region, host, want, first) in PICKS.items():
                if done[manual]:
                    continue
                t = time.time()
                r, secs = mh.http_via_proxy(base + 7, host, base, timeout=8.0)
                where = [mi.group(region).get("now")]
                if biz == "国外默认":
                    where.append(mi.group(choice).get("now"))       # 跨地区轮换“台湾”当时用的
                res[manual].append([round(t - t0, 2), round(t - t0 + secs, 2), r, where])
                if len(res[manual]) >= 2 and res[manual][-1][2] == res[manual][-2][2] == want:
                    done[manual] = res[manual][-2][0]
            time.sleep(0.5)
        rec["请求（开始、结束秒，结果，当时地区组用的[, 轮换“台湾”用的]）"] = res
        rec["到手选节点的秒（连着两次的第一次开始）"] = done
        rec["第一个请求就到手选的"] = {m: bool(res[m]) and res[m][0][2] == PICKS[m][5] for m in PICKS}
        rec["到了别的节点的请求"] = {m: [x for x in res[m] if x[2] not in (PICKS[m][5],)] for m in PICKS}
        rec["其中不是本地区另一个节点的"] = {m: [x for x in res[m] if x[2] not in (PICKS[m][5], PICKS[m][6])] for m in PICKS}
    finally:
        if mi:
            mi.stop()
        lab.stop()
    rec["手动层第一次测速"] = first_checks(os.path.join(out, "mihomo.log"), set(PICKS) | {"台湾·故障转移"})
    rec["配置 sha256"] = cfg_sha
    trials.append(rec)
    print(json.dumps(rec, ensure_ascii=False)[:600], flush=True)



def summarize(trials):
    """按回汇总。请求结果分三类：到手选的节点、到本地区另一个节点（严筛选第一个）、别的（502 等失败，或到了本地区以外）。"""
    def other(t, m):
        return [x for x in t["其中不是本地区另一个节点的"][m]]
    return {
        "选择没生效（返回不是 204）的回数": {m: sum(1 for t in trials if t["选择返回码"][m] != 204) for m in PICKS},
        "手动层第一次测速不通的回数": {m: sum(1 for t in trials if not t["手动层第一次测速"].get(m, {}).get("alive", True)) for m in PICKS},
        "台湾·故障转移 在轮换“台湾”里第一次测速不通的回数": sum(1 for t in trials if not t["手动层第一次测速"].get("台湾·故障转移", {}).get("alive", True)),
        "第一个请求没到手选节点的回数": {m: sum(1 for t in trials if not t["第一个请求就到手选的"][m]) for m in PICKS},
        "窗口内一直没到手选节点的回数": {m: sum(1 for t in trials if t["到手选节点的秒（连着两次的第一次开始）"][m] is None) for m in PICKS},
        "到了本地区以外的请求数": {m: sum(1 for t in trials for x in other(t, m) if x[2].startswith("node=")) for m in PICKS},
        "失败的请求（502 等）": {m: [[t["trial"]] + x[:3] for t in trials for x in other(t, m) if not x[2].startswith("node=")] for m in PICKS},
        "到了手选节点的回里最晚的秒": {m: max([t["到手选节点的秒（连着两次的第一次开始）"][m] for t in trials
                                    if t["到手选节点的秒（连着两次的第一次开始）"][m] is not None] or [None]) for m in PICKS},
    }


summary = {"内核": flcore.describe(), "公开稿 sha256": PROFILE_SHA, "回数": TRIALS, "检查间隔（实验值）": INTERVAL,
           **summarize(trials), "trials": trials}
with open(os.path.join(OUT_ROOT, "startup.json"), "w", encoding="utf-8") as f:
    json.dump(summary, f, ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in summary.items() if k != "trials"}, ensure_ascii=False))
# 退出码：0 = 跑完了（结果看 startup.json）；不把“第一个请求没到手选节点”当成脚本失败——这是要量的现象
sys.exit(0)
