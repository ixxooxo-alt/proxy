#!/usr/bin/env python3
"""把几次 race2.py 的结果（各自运行目录里的 race2.json）合成一个文件，汇总表从逐请求的记录直接算（家宽版审核第 3 轮 C04，
2026-12-15：以前汇总里的“失败种类”是“多少回出现过这一类”，表上又没标单位，和失败请求数对不上；“几组没通过”也数错了）。
每组一行，单位都写在键名里：按请求数 / 按回数 / 按组；内核日志里的拨号失败行按整组数（一个请求重试几次就有几行，
不等于失败请求数，也不能摊到某个请求上——逐个请求的归属看“逐请求对账”）。
用法：python3 -I race2_sum.py <输出.json> <说明文字> <运行目录> [<运行目录> …]"""
import json
import os
import sys


def row(rep):
    tr = [x for x in rep["trials"] if "无效" not in x]
    kinds, kinds_trials = {}, {}
    for x in tr:
        for k, v in x["失败种类（按请求数）"].items():
            kinds[k] = kinds.get(k, 0) + v
            kinds_trials[k] = kinds_trials.get(k, 0) + 1
    fails = sum(x["失败次数"] for x in tr)
    assert fails == sum(kinds.values()), rep["mode"]          # 各类之和必须等于失败请求数
    lg = rep.get("内核日志", {})
    tri = rep.get("逐请求对账（挂了以后的请求）", {})
    return {"组": f"{rep['mode']} {rep['pin']}", "访问": rep["访问"], "挂": rep["挂"], "应到": rep["应到"],
            "有效回数": len(tr), "无效回数": len(rep["trials"]) - len(tr),
            "请求数": sum(x["请求数"] for x in tr), "失败请求数": fails,
            "失败种类（按请求数）": kinds, "失败种类（按回数：几回里出现过）": kinds_trials,
            "有失败请求的回数": sum(1 for x in tr if x["失败次数"]),
            "跳出本地区（请求数）": sum(x["跳出本地区次数"] for x in tr),
            "跳到本地区别的档（请求数）": sum(x["本地区别的档次数"] for x in tr),
            "直连（请求数，按返回）": sum(x["直连次数"] for x in tr),
            "每回最后都到应到的": all(x["最后"] == rep["应到"] for x in tr),
            "最晚失败开始（秒，从挂掉算）": max([x["最后失败开始"] for x in tr if x["最后失败开始"] is not None] or [None]),
            "最晚失败结束（秒）": max([x["最后失败结束"] for x in tr if x["最后失败结束"] is not None] or [None]),
            "最晚首次正确完成（秒）": max([x["首次正确完成"] for x in tr if x["首次正确完成"] is not None] or [None]),
            "逐请求对账（按请求数）": {k: tri.get(k) for k in ("符合", "切换期间失败", "证据不完整", "不符")},
            "逐请求对上的失败拨号（行数）": tri.get("失败拨号（按请求对上的行）"),
            "挂之前的请求对账（按请求数）": rep.get("逐请求对账（挂之前的请求）"),
            "日志里没对上任何请求的连接行": rep.get("日志里没对上任何请求的连接行"),
            "内核日志：拨号失败的最后一跳（按整组的行数）": lg.get("拨号失败的最后一跳"),
            "内核日志：可疑（按整组的行数）": lg.get("可疑"),
            "退出码": (rep.get("判定") or {}).get("退出码"),
            "公开稿 sha256": rep["公开稿 sha256"][:8], "实验配置 sha256": rep["实验配置 sha256"][:8]}


def main():
    out, note, dirs = sys.argv[1], sys.argv[2], sys.argv[3:]
    reps = []
    for d in dirs:
        with open(os.path.join(d, "race2.json"), encoding="utf-8") as f:
            reps.append(json.load(f))
    rows = [row(r) for r in reps]
    total = {"组": "合计", "组数": len(rows),
             "通过的组数（退出码 0）": sum(1 for r in rows if r["退出码"] == 0),
             "证据不完整的组数（退出码 2）": sum(1 for r in rows if r["退出码"] == 2),
             "看到不该有的组数（退出码 1）": sum(1 for r in rows if r["退出码"] == 1),
             "请求数": sum(r["请求数"] for r in rows), "失败请求数": sum(r["失败请求数"] for r in rows)}
    kinds = {}
    for r in rows:
        for k, v in r["失败种类（按请求数）"].items():
            kinds[k] = kinds.get(k, 0) + v
    total["失败种类（按请求数）"] = kinds
    total["逐请求对账（按请求数）"] = {k: sum((r["逐请求对账（按请求数）"][k] or 0) for r in rows)
                              for k in ("符合", "切换期间失败", "证据不完整", "不符")}
    total["日志里没对上任何请求的连接行"] = sum(r["日志里没对上任何请求的连接行"] or 0 for r in rows)
    for k in ("跳出本地区（请求数）", "跳到本地区别的档（请求数）", "直连（请求数，按返回）"):
        total[k] = sum(r[k] for r in rows)
    doc = {"说明": note, "内核": reps[0]["内核"] if reps else None, "汇总": rows + [total], "runs": reps}
    with open(out, "w", encoding="utf-8") as f:
        json.dump(doc, f, ensure_ascii=False, indent=1)
    print(json.dumps(rows + [total], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
