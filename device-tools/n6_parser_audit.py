"""Audit dual-airport parser suffix renaming, group counts, order, and benchmark reachability.

Never switches profiles via loon-cli (profiles with plugins refuse CLI switching);
caller must ensure the target profile is active in Loon GUI before running.
"""
import argparse
import datetime
import json
import pathlib
import re
import statistics
import subprocess
import sys
import time

W = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W / "device-tools"))
from sanitize import assert_clean, sanitize_obj

L = "/Applications/Loon.app/Contents/MacOS/loon-cli"
REGIONS = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]
HOME_GROUPS = ["新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"]
SUFFIXES = json.loads((W / "private" / "suffixes.json").read_text(encoding="utf-8"))
PRI_SUF = "·" + SUFFIXES["primary"]
BAK_SUF = "·" + SUFFIXES["backup"]


def lcli(*args, timeout=240):
    p = subprocess.run([L, *args], capture_output=True, text=True, timeout=timeout)
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        data = {"raw": p.stdout.strip()}
    if p.returncode != 0:
        raise RuntimeError(f"loon-cli {args} rc={p.returncode}: {data} {p.stderr.strip()}")
    return data


def check_safety():
    out = subprocess.check_output(["ps", "-axo", "comm"], text=True)
    if "/Applications/Claude.app/Contents/MacOS/Claude" in out:
        raise RuntimeError("Claude.app is running!")
    r4 = subprocess.check_output(["route", "-n", "get", "default"], text=True)
    if "interface: utun4" not in r4:
        raise RuntimeError(f"Unexpected default IPv4 route: {r4}")


def classify_airport(node_name):
    if "丨" in node_name:
        return "备用机场"
    return "主机场"


def bench_bucket(res_dict, skip_names=()):
    buckets = {
        "all": {"ok": 0, "fail": 0, "lats": []},
        "主机场": {"ok": 0, "fail": 0, "lats": []},
        "备用机场": {"ok": 0, "fail": 0, "lats": []},
    }
    renamed_bak = 0
    renamed_pri = 0
    pri_total = 0
    bak_total = 0
    for name, val in res_dict.items():
        if name in skip_names or "无可用节点" in name or name.endswith("·手动"):
            continue
        ap = classify_airport(name)
        if ap == "备用机场":
            bak_total += 1
            if name.endswith(BAK_SUF):
                renamed_bak += 1
        else:
            pri_total += 1
            if name.endswith(PRI_SUF):
                renamed_pri += 1
        s = str(val).strip()
        nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*ms", s, re.I)]
        ok = bool(nums) and not any(k in s.lower() for k in ("timeout", "fail", "err"))
        for key in ("all", ap):
            if ok:
                buckets[key]["ok"] += 1
                buckets[key]["lats"].append(min(nums))
            else:
                buckets[key]["fail"] += 1

    def summarize(b):
        lats = sorted(b["lats"])
        stats = {}
        if lats:
            stats = {
                "min_ms": round(lats[0], 1),
                "median_ms": round(statistics.median(lats), 1),
                "p90_ms": round(lats[min(len(lats) - 1, int(len(lats) * 0.9))], 1),
                "max_ms": round(lats[-1], 1),
            }
        return {
            "tested": b["ok"] + b["fail"],
            "reachable": b["ok"],
            "unreachable": b["fail"],
            "latency_stats": stats,
        }

    return {
        "total_real_nodes": pri_total + bak_total,
        "primary_total": pri_total,
        "primary_renamed": renamed_pri,
        "backup_total": bak_total,
        "backup_renamed": renamed_bak,
        "overall": summarize(buckets["all"]),
        "by_airport": {
            "主机场": summarize(buckets["主机场"]),
            "备用机场": summarize(buckets["备用机场"]),
        },
    }


def policy_order_summary(group_name):
    pg = lcli("policy", "get", group_name)
    members = pg.get("members") or pg.get("policies") or pg.get("options") or []
    names = []
    for m in members:
        names.append(m.get("name", "") if isinstance(m, dict) else str(m))
    real = [n for n in names if "无可用节点" not in n and not n.endswith("·手动")]
    return {
        "selected": pg.get("selected"),
        "member_count": len(names),
        "real_count": len(real),
        "first_5_airports": [classify_airport(n) for n in real[:5]],
        "first_5_names": real[:5],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile", required=True)
    ap.add_argument("--kind", choices=["jiakuan", "simple"], required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    check_safety()
    pl = lcli("profile", "list")
    active = pl.get("activeProfile")
    if active != args.profile:
        raise RuntimeError(f"Active profile is {active!r}, expected {args.profile!r}")

    plugins = lcli("plugin", "list")
    nl = lcli("node", "list")
    t0 = time.time()
    gd_raw = lcli("benchmark", "group", "国外默认")
    gd_summary = bench_bucket(gd_raw.get("results", {}), skip_names=tuple(REGIONS))
    gd_summary["elapsed_s"] = round(time.time() - t0, 1)

    regions = {}
    for r in REGIONS:
        rb = lcli("benchmark", "group", r)
        keys = [k for k in rb.get("results", {}).keys() if k != f"{r}·手动" and "无可用节点" not in k]
        pri = [k for k in keys if classify_airport(k) == "主机场"]
        bak = [k for k in keys if classify_airport(k) == "备用机场"]
        regions[r] = {
            "total_real_nodes": len(keys),
            "primary_count": len(pri),
            "primary_renamed": sum(1 for k in pri if k.endswith(PRI_SUF)),
            "backup_count": len(bak),
            "backup_renamed": sum(1 for k in bak if k.endswith(BAK_SUF)),
            "has_both": bool(pri and bak),
        }

    extra = {}
    member_orders = {}
    if args.kind == "jiakuan":
        for g in HOME_GROUPS:
            gb = lcli("benchmark", "group", g)
            keys = [k for k in gb.get("results", {}).keys() if "·手动" not in k and "无可用节点" not in k]
            pri = [k for k in keys if classify_airport(k) == "主机场"]
            bak = [k for k in keys if classify_airport(k) == "备用机场"]
            extra[g] = {
                "total": len(keys),
                "primary": len(pri),
                "primary_renamed": sum(1 for k in pri if k.endswith(PRI_SUF)),
                "backup": len(bak),
                "backup_renamed": sum(1 for k in bak if k.endswith(BAK_SUF)),
            }
        for og in ("台湾家宽·自动", "新加坡家宽·自动", "台湾·自动"):
            try:
                member_orders[og] = policy_order_summary(og)
            except Exception as e:
                member_orders[og] = {"error": str(e)}
    else:
        pb = lcli("benchmark", "group", "PayPal·美国固定")
        keys = [k for k in pb.get("results", {}).keys() if "无可用节点" not in k]
        pri = [k for k in keys if classify_airport(k) == "主机场"]
        bak = [k for k in keys if classify_airport(k) == "备用机场"]
        extra["PayPal·美国固定"] = {
            "total": len(keys),
            "primary": len(pri),
            "primary_renamed": sum(1 for k in pri if k.endswith(PRI_SUF)),
            "backup": len(bak),
            "backup_renamed": sum(1 for k in bak if k.endswith(BAK_SUF)),
        }
        member_orders["台湾"] = policy_order_summary("台湾")

    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "profile": args.profile,
        "kind": args.kind,
        "plugins": plugins.get("items", []),
        "node_list_count": nl.get("count"),
        "node_list_truncated": nl.get("truncated"),
        "global_default_benchmark": gd_summary,
        "regions": regions,
        "extra_groups": extra,
        "member_orders": member_orders,
    }
    dest = pathlib.Path(args.out)
    dest.write_text(json.dumps(sanitize_obj(out), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert_clean(dest)
    print(json.dumps(sanitize_obj({
        "profile": args.profile,
        "total_real_nodes": gd_summary["total_real_nodes"],
        "primary": f"{gd_summary['primary_renamed']}/{gd_summary['primary_total']}",
        "backup": f"{gd_summary['backup_renamed']}/{gd_summary['backup_total']}",
        "overall": gd_summary["overall"],
        "by_airport": gd_summary["by_airport"],
        "regions": {r: f"{v['total_real_nodes']}(P{v['primary_count']}/B{v['backup_count']},renB={v['backup_renamed']})" for r, v in regions.items()},
        "extra": extra,
    }), ensure_ascii=False, indent=2))
    print(f"SAVED_AND_CLEAN={dest.name}")


if __name__ == "__main__":
    main()
