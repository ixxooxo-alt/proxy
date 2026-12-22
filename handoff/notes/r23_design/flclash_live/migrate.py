#!/usr/bin/env python3
"""家宽版审核第 3 轮 C09（2026-12-15）：在同一个 FlClash 配置条目里从简易版换成家宽版，旧的选择会不会被带进隐藏的轮换组。

背景（FlClash v0.9.5 源码，这一轮自己读过）：
  - App 按配置条目存“组名 → 选的名字”（lib/providers/actions/profiles.dart updateCurrentSelectedMap），启动 / 重新应用配置时
    随 config.setup 交给内核（lib/providers/actions/setup.dart _setupParams 的 selectedMap）；
  - 内核应用配置以后按组名对所有“可选”的组调 ForceSet（core/proxy.go patchSelectGroup；故障转移组也算可选）；
  - 简易版的“台湾”是让你点节点的选择组；家宽版的“台湾”是藏起来的轮换组（故障转移），点节点的地方换成了“台湾·手动”。
    同一个条目换了链接以后，旧表里的“台湾 → 台湾 02”还在，会被 ForceSet 到这个轮换组上。
  - 按上游 v1.19.31 adapter/outboundgroup/fallback.go findAliveProxy 推断：固定值是组里一个活着的成员时优先用它（不管
    台湾·手动 选了谁）；固定值是组里没有的名字时，一个都对不上，直接用第一个成员、不看死活（这个地区全挂也不轮到下一个地区）；
    固定值对上了但测成不通时清掉固定值。FlClashCore 用的是 FlClash 自己维护的分支，这里实际跑一下看是不是这样。
2026-12-22 起地区组只有自己地区的节点（“台湾”不再轮到日本），下面“台湾全挂以后”该是每个请求都连不上、不到别的地区。

做法：每一种情况都重新启动 FlClashCore，把“上次的选择”随 config.setup 交给它（flcore.py selected_map），本机假节点、
检查间隔用实验值。所有请求都经“国外默认”（规则让 en.wikipedia.org 走它），带序号（reqtrace.py）对账。
  情况                 交给内核的选择表                                  然后
  家宽条目自己         国外默认→台湾，台湾·手动→台湾 02                    API 把 台湾·手动 点成 台湾 01；挂掉它；再把台湾全挂
  简易版原条目，旧节点还在 国外默认→台湾，台湾→台湾 02                     API 把 台湾·手动 点成 台湾 01；挂掉 台湾 02；再恢复它
  简易版原条目，旧节点没了 国外默认→台湾，台湾→台湾 99（订阅里没有）        挂掉 台湾 01（看会不会自动换）；再把台湾全挂
  简易版原条目，旧节点不通 国外默认→台湾，台湾→台湾 02（一开始就挂着）
  简易版原条目，旧的是家宽节点 国外默认→台湾，台湾→台湾 家宽 01         把台湾全挂（简易版“台湾”不分档；家宽版轮换“台湾”写平了台湾四档的严筛选，家宽节点也在里面）
每一步记：请求的出口、请求完成后读到的 台湾·手动 当前选择、“台湾” 当前用的、“台湾” 的固定值（控制口 fixed 字段）。
这是量现象的脚本：不判“对不对”，照实记下；只有逐请求对账“不符”（直连、出口对不上）时退出码 1；脚本自己出错退出码 2。
没验证的：App 本身（换链接时界面怎么提示、会不会清选择表）；手机上的 FlClash；上游原版内核（它没有 selected-map 这条路，
恢复选择靠 store-selected 的缓存文件，实验里关着）。

用法：CORE=flclash FLCLASH_CORE_BIN=… python3 -I migrate.py <输出目录> <端口起点（<32768，每种情况 +100）> [--interval 秒]"""
import argparse
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "handoff", "notes", "simple_mihomo", "scripts"))
sys.path.insert(0, HERE)
import mh  # noqa: E402
import flcore  # noqa: E402
import reqtrace  # noqa: E402
import jkbuild  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("base0", type=int)
ap.add_argument("--interval", type=int, default=5)
A = ap.parse_args()
if os.environ.get("CORE") != "flclash":
    raise SystemExit("只用于 FlClashCore（CORE=flclash）")
OUT_ROOT, BASE0, INTERVAL = A.out, A.base0, A.interval
os.makedirs(OUT_ROOT, exist_ok=True)
NODES = [("台湾 01", 1, 10), ("台湾 02", 2, 10), ("台湾 家宽 01", 3, 10), ("日本 01", 4, 10), ("香港 01", 5, 10)]
NAMES = {n: f"n{i}" for n, i, _ in NODES}
TW = ["n1", "n2", "n3"]
HOST = "en.wikipedia.org"


class Run:
    def __init__(self, k, name, smap, dead_at_start=()):
        self.base = BASE0 + 100 * k
        self.out = os.path.join(OUT_ROOT, f"c{k}")
        os.makedirs(self.out, exist_ok=True)
        self.cfg, self.cfg_sha = jkbuild.build(self.out, self.base, NODES, INTERVAL)
        self.lab = mh.Lab(self.base, [{"id": f"n{i}", "delay_ms": d} for _, i, d in NODES], self.out)
        for n in dead_at_start:
            self.lab.mode(n, "refuse")
        self.rec = {"情况": name, "交给内核的选择表": smap, "一开始就挂着的": list(dead_at_start), "步骤": []}
        self.traced = []
        self.t0 = time.time()
        self.mi = flcore.make(self.out, self.cfg, self.base + 8, smap)
        self.rec["config.setup 的回复"] = self.mi.setup_result
        self.rec["内核起来（秒）"] = round(time.time() - self.t0, 2)

    def state(self):
        tw = self.mi.group("台湾")
        return {"台湾·手动": self.mi.group("台湾·手动").get("now"), "台湾（当前）": tw.get("now"), "台湾（固定值）": tw.get("fixed"),
                "国外默认": self.mi.group("国外默认").get("now")}

    def req(self):
        x = reqtrace.req(self.base + 7, HOST, self.base, f"{self.rec['情况']}-{len(self.traced)}", timeout=8.0)
        x.update({"ok": set(NAMES.values()), "may_fail": set(NAMES.values()) | {"占位"}})
        self.traced.append(x)
        return [round(x["t0"] - self.t0, 2), x["res"], self.state()]

    def wait_ready(self):
        """订阅装进来（台湾·手动 里有了 台湾 02）；顺便记下轮换“台湾”的成员"""
        while time.time() - self.t0 < 15:
            try:
                if "台湾 02" in (self.mi.group("台湾·手动").get("all") or []):
                    self.rec["轮换“台湾”的成员"] = self.mi.group("台湾").get("all")
                    return round(time.time() - self.t0, 2)
            except Exception:   # noqa: BLE001
                pass
            time.sleep(0.05)
        return None

    def step(self, what, n=4, settle_on=None, limit=None):
        """发 n 个请求（间隔 0.3 秒）；给了 settle_on 时一直发到连着两次都是它或到 limit 秒"""
        seq, t = [], time.time()
        if settle_on:
            while time.time() - t < limit:
                seq.append(self.req())
                if len(seq) >= 2 and seq[-1][1] == seq[-2][1] == settle_on:
                    break
                time.sleep(0.3)
        else:
            for _ in range(n):
                seq.append(self.req())
                time.sleep(0.3)
        row = {"步骤": what, "请求（秒、结果、请求完成后读到的）": seq, "出口": sorted({x[1] for x in seq})}
        if settle_on:
            hit = next((i for i in range(len(seq) - 1) if seq[i][1] == seq[i + 1][1] == settle_on), None)
            row[f"连着两次到 {settle_on} 的第一次（秒，从这一步开始算）"] = None if hit is None else round(seq[hit][0] - (t - self.t0), 2)
        self.rec["步骤"].append(row)
        print(json.dumps({"情况": self.rec["情况"], "步骤": what, "出口": row["出口"], "最后读到的": seq[-1][2]}, ensure_ascii=False),
              flush=True)
        return row

    def close(self):
        try:
            self.mi.stop()
        finally:
            self.lab.stop()
        per, summ = reqtrace.attribute(self.traced, os.path.join(self.out, "mihomo.log"), self.lab.events(), self.base, NAMES)
        self.rec["逐请求对账"] = summ
        self.rec["不符的"] = [x for x in per if x["判定"] == "不符"]
        self.rec["配置 sha256"] = self.cfg_sha
        return self.rec


def all_down(r):
    for n in TW:
        r.lab.mode(n, "refuse")
    r.step("台湾全挂以后（该一直连不上，不到日本、香港）", n=12)


def body_home(r):
    r.rec["订阅装进来（秒）"] = r.wait_ready()
    time.sleep(1)
    r.step("刚启动")
    r.rec["API 点 台湾·手动 → 台湾 01"] = r.mi.select("台湾·手动", "台湾 01")[0]
    r.step("点了 台湾 01 以后", settle_on="node=n1", limit=INTERVAL * 2)
    r.lab.mode("n1", "refuse")
    r.step("只挂 台湾 01 以后（该换到 台湾 02）", settle_on="node=n2", limit=INTERVAL * 6)
    all_down(r)


def body_carry_present(r):
    r.rec["订阅装进来（秒）"] = r.wait_ready()
    time.sleep(1)
    r.step("刚启动（按家宽版的意思：台湾·手动 没点过，用排第一的 台湾 01）")
    r.rec["API 点 台湾·手动 → 台湾 01"] = r.mi.select("台湾·手动", "台湾 01")[0]
    r.step("点了 台湾·手动 → 台湾 01 以后", n=6)
    r.lab.mode("n2", "refuse")
    r.step("挂掉 台湾 02 以后", settle_on="node=n1", limit=INTERVAL * 6)
    r.lab.mode("n2", "up")
    time.sleep(INTERVAL * 2)
    r.step("台湾 02 恢复、过两个检查间隔以后", n=4)


def body_carry_missing(r):
    r.rec["订阅装进来（秒）"] = r.wait_ready()
    time.sleep(1)
    r.step("刚启动")
    r.lab.mode("n1", "refuse")
    r.step("只挂 台湾 01 以后（固定的名字对不上时不会自动换；对得上时用固定的那个）", n=12)
    all_down(r)


def body_carry_dead(r):
    r.rec["订阅装进来（秒）"] = r.wait_ready()
    r.step("刚启动（不等）", n=6)


CASES = [("家宽条目自己", {"国外默认": "台湾", "台湾·手动": "台湾 02"}, (), body_home),
         ("简易版原条目，旧节点还在", {"国外默认": "台湾", "台湾": "台湾 02"}, (), body_carry_present),
         ("简易版原条目，旧节点没了", {"国外默认": "台湾", "台湾": "台湾 99"}, (), body_carry_missing),
         ("简易版原条目，旧节点一开始就不通", {"国外默认": "台湾", "台湾": "台湾 02"}, ("n2",), body_carry_dead),
         # 简易版的“台湾”不分档，家宽节点也在里面；家宽版的轮换“台湾”写平了台湾四档的严筛选（普通、家宽、蜂窝、星链），
         # 家宽节点也在里面，固定值对得上。2026-12-15 第一次跑以前这里写的是“家宽节点不在里面、和‘没了’是同一条路”，
         # 写错了（实测固定值对上了）；步骤照旧借用 body_carry_missing。
         ("简易版原条目，旧的是家宽节点", {"国外默认": "台湾", "台湾": "台湾 家宽 01"}, (), body_carry_missing)]
cases, errors = [], 0
for k, (name, smap, dead, body) in enumerate(CASES):
    r = Run(k, name, smap, dead)
    try:
        body(r)
    except Exception as e:   # noqa: BLE001  记下来、照样收尾和对账；退出码 2
        r.rec["出错"] = f"{type(e).__name__}: {e}"
        errors += 1
    cases.append(r.close())
report = {"内核": flcore.describe(), "公开稿 sha256": jkbuild.profile_sha(), "检查间隔（实验值）": INTERVAL,
          "节点": NAMES, "说明": "秒从脚本启动内核算。只看内核：App 怎么存、怎么交选择表按源码推断，没有在 App 上做。",
          "情况": cases}
with open(os.path.join(OUT_ROOT, "migrate.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=1)
bad = sum(c["逐请求对账"]["不符"] for c in cases)
print(json.dumps({c["情况"]: {"步骤": [(s["步骤"], s["出口"]) for s in c["步骤"]], "对账": {k: v for k, v in c["逐请求对账"].items()
                                                                                    if k in ("符合", "切换期间失败", "证据不完整", "不符")}}
                  for c in cases}, ensure_ascii=False, indent=1))
sys.exit(1 if bad else 2 if errors else 0)
