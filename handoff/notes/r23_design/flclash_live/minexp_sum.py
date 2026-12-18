#!/usr/bin/env python3
"""把 minexp.py 的 report.json 汇总成一张表（2026-12-18）：每一步的判定、断开以后第一个失败和第一个成功的秒数、
恢复以后多久回到原节点、内核内存；可选把报告去掉本机路径后另存（存进仓库当证据用）。
用法：
  python3 -I handoff/notes/r23_design/flclash_live/minexp_sum.py <report.json>... [--save <目录> [--compact]]
--save：每份报告另存为 <目录>/<内核>-<间隔>s-<部分>.json（已经有同名文件就不覆盖、算出错）；报告所在的运行目录（<运行目录>/<部分>/report.json 的 <运行目录>）
换成“<运行目录>”，另存以后再查一遍不含 /root、/tmp、/home。
只读报告、不重新判；表里的秒数都是报告里记的（断开、恢复的秒从改坏或恢复那一刻算，冷启动从内核启动算）。"""
import json
import os
import sys


def core_name(r):
    k = r.get("内核", {})
    return "concord" if "concord" in json.dumps(k, ensure_ascii=False) else "mihomo"


def short(step):
    head = step.split("：", 1)[0]
    return head if len(head) <= 36 else head[:35] + "…"


def row(s):
    d = s.get("detail")
    cells = []
    if isinstance(d, dict):
        if "第一个失败" in d and "第一个成功" in d:
            fs = d["第一个成功"]
            cells.append(f"第一个失败 {d['第一个失败']}")
            cells.append(f"第一个成功 {fs[0]}s→{fs[1]}" if fs else "没有成功")
        for k, v in d.items():
            if k.startswith("回到原节点"):
                cells.append(f"回到原节点 {v}s")
            if k in ("成功到了别处的请求", "不该有的失败或直连", "到了以后又失败或换走", "中途别的") and v:
                cells.append(f"{k} {len(v)} 条")
    return "；".join(cells)


def main():
    args = sys.argv[1:]
    save = None
    compact = "--compact" in args          # 另存时不缩进（300 秒那种几千个请求的报告，缩进以后两 MB 多）
    args = [a for a in args if a != "--compact"]
    if "--save" in args:
        i = args.index("--save")
        save = os.path.abspath(args[i + 1])
        args = args[:i] + args[i + 2:]
    if not args:
        sys.exit(__doc__)
    if save:
        os.makedirs(save, exist_ok=True)
    bad = 0
    for path in args:
        path = os.path.abspath(path)
        with open(path, encoding="utf-8") as f:
            r = json.load(f)
        core, part, iv = core_name(r), r.get("部分"), r.get("检查间隔（秒）")
        n_ok = sum(1 for s in r["steps"] if s["判定"] == "满足")
        n_bad = sum(1 for s in r["steps"] if s["判定"] not in ("满足", "记录（不判）"))
        bad += n_bad
        mem = r.get("内核内存", {})
        print(f"== {core} {part} 间隔 {iv}s：满足 {n_ok}，不满足 {n_bad}，请求 {len(r.get('请求', []))} 个"
              + (f"，内核内存 VmHWM {mem.get('VmHWM')}" if mem else ""))
        for s in r["steps"]:
            extra = row(s)
            print(f"   {s['判定']:<6} {short(s['step'])}" + (f"  {extra}" if extra else ""))
        if save:
            run_dir = os.path.dirname(os.path.dirname(path))
            text = json.dumps(r, ensure_ascii=False, indent=None if compact else 1).replace(run_dir, "<运行目录>")
            dest = os.path.join(save, f"{core}-{iv}s-{part}.json")
            if os.path.exists(dest):
                print(f"   {os.path.basename(dest)} 已经有了，不覆盖")
                bad += 1
                continue
            with open(dest, "w", encoding="utf-8") as f:
                f.write(text + "\n")
            left = [w for w in ("/root", "/tmp", "/home") if w in text]
            if left:
                print(f"   另存的 {os.path.basename(dest)} 里还有 {left}，要手动看")
                bad += 1
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
