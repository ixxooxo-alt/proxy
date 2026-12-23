import collections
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
SUFFIXES = json.loads((W / "private" / "suffixes.json").read_text(encoding="utf-8"))
PRI_KEY = SUFFIXES["primary"].lower()
BAK_KEY = SUFFIXES["backup"].lower()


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


def rp_order(profile_name):
    fp = pathlib.Path("/Library/Application Support/com.loon.Loon/config") / profile_name
    in_rp = False
    order = []
    for ln in fp.read_text(encoding="utf-8").splitlines():
        s = ln.strip()
        if s.startswith("[") and s.endswith("]"):
            in_rp = (s.lower() == "[remote proxy]")
            continue
        if in_rp and s and not s.startswith("#") and "=" in s:
            key = s.split("=", 1)[0].strip()
            kl = key.lower()
            if key == "订阅1":
                label = "订阅1(停用)"
            elif PRI_KEY in kl:
                label = "主机场"
            elif BAK_KEY in kl:
                label = "备用机场"
            else:
                label = "其他订阅"
            order.append({
                "label": label,
                "disabled": "enabled=false" in s.replace(" ", "").lower(),
                "has_parser": ("parser-enabled" in s.lower() or "parser-plugin" in s.lower()),
            })
    return order


def bench_summary(raw_obj, skip_names=()):
    res = raw_obj.get("results", {})
    ok_lats = []
    ok_c = fail_c = 0
    for name, val in res.items():
        if name in skip_names or "无可用节点" in name or name.endswith("·手动"):
            continue
        s = str(val).strip()
        nums = [float(x) for x in re.findall(r"(\d+(?:\.\d+)?)\s*ms", s, re.I)]
        if nums and not any(k in s.lower() for k in ("timeout", "fail", "err")):
            ok_c += 1
            ok_lats.append(min(nums))
        else:
            fail_c += 1
    ok_lats.sort()
    stats = {}
    if ok_lats:
        p90 = ok_lats[min(len(ok_lats) - 1, int(len(ok_lats) * 0.9))]
        stats = {
            "min_ms": round(ok_lats[0], 1),
            "median_ms": round(statistics.median(ok_lats), 1),
            "p90_ms": round(p90, 1),
            "max_ms": round(ok_lats[-1], 1),
        }
    return {
        "raw_entries": len(res),
        "tested_real_nodes": ok_c + fail_c,
        "reachable": ok_c,
        "unreachable": fail_c,
        "latency_stats": stats,
    }


def classify_airport(node_name):
    # Distinguish by naming style purely for counts (backup uses '丨' pipe + multiplier+ISO)
    if "丨" in node_name:
        return "备用机场"
    return "主机场"


def audit_one(profile_name, kind):
    print(f"\n=== N6 STEP 2: {profile_name} ({kind}) ===", flush=True)
    check_safety()
    if lcli("profile", "list").get("activeProfile") != profile_name:
        lcli("profile", "switch", profile_name)
        time.sleep(3.5)
    assert lcli("profile", "list").get("activeProfile") == profile_name

    order = rp_order(profile_name)
    nl = lcli("node", "list")
    items = nl.get("items", [])
    dup_in_400 = [n for n, c in collections.Counter(i.get("name", "") for i in items).items() if c > 1]

    # Benchmark 国外默认 to see ALL expanded real nodes (no 400 truncation)
    t0 = time.time()
    gd_bench_raw = lcli("benchmark", "group", "国外默认")
    gd_bench = bench_summary(gd_bench_raw, skip_names=tuple(REGIONS))
    gd_bench["elapsed_s"] = round(time.time() - t0, 1)
    print(f"GLOBAL_BENCH: {gd_bench}", flush=True)

    # Per-region benchmark to inspect merged node counts & airport presence
    region_stats = {}
    for r in REGIONS:
        rb = lcli("benchmark", "group", r)
        keys = [k for k in rb.get("results", {}).keys() if k != f"{r}·手动" and "无可用节点" not in k]
        pri_nodes = [k for k in keys if classify_airport(k) == "主机场"]
        bak_nodes = [k for k in keys if classify_airport(k) == "备用机场"]
        first_node = keys[0] if keys else None
        region_stats[r] = {
            "total_real_nodes": len(keys),
            "primary_count": len(pri_nodes),
            "backup_count": len(bak_nodes),
            "first_in_dict": classify_airport(first_node) if first_node else None,
            "has_both": bool(pri_nodes and bak_nodes),
        }
        print(f"REGION {r}: total={len(keys)} pri={len(pri_nodes)} bak={len(bak_nodes)} first={region_stats[r]['first_in_dict']}", flush=True)

    # Also check residential / PayPal groups
    extra = {}
    if kind == "jiakuan":
        for g in ("新加坡家宽", "台湾家宽", "日本家宽", "美国家宽", "韩国家宽"):
            gb = lcli("benchmark", "group", g)
            keys = [k for k in gb.get("results", {}).keys() if "·手动" not in k and "无可用节点" not in k]
            extra[g] = {
                "total": len(keys),
                "primary": sum(1 for k in keys if classify_airport(k) == "主机场"),
                "backup": sum(1 for k in keys if classify_airport(k) == "备用机场"),
            }
            print(f"HOME_GROUP {g}: {extra[g]}", flush=True)
    else:
        pb = lcli("benchmark", "group", "PayPal·美国固定")
        keys = [k for k in pb.get("results", {}).keys() if "无可用节点" not in k]
        extra["PayPal·美国固定"] = {
            "total": len(keys),
            "primary": sum(1 for k in keys if classify_airport(k) == "主机场"),
            "backup": sum(1 for k in keys if classify_airport(k) == "备用机场"),
        }
        print(f"PAYPAL_SIMPLE: {extra['PayPal·美国固定']}", flush=True)

    return {
        "profile": profile_name,
        "kind": kind,
        "remote_proxy_order": order,
        "node_list_count": nl.get("count"),
        "node_list_truncated": nl.get("truncated"),
        "exact_duplicates_in_first_400": len(dup_in_400),
        "global_default_benchmark": gd_bench,
        "regions": region_stats,
        "extra_groups": extra,
    }


def main():
    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "jiakuan": audit_one("家宽-Mac-10.conf", "jiakuan"),
        "simple": audit_one("简易-Mac-10.conf", "simple"),
    }
    lcli("profile", "switch", "家宽-Mac-10.conf")
    time.sleep(3.5)
    out["active_after"] = lcli("profile", "list").get("activeProfile")
    dest = W / "results" / "N6-step2-no-plugin.json"
    dest.write_text(json.dumps(sanitize_obj(out), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert_clean(dest)
    print("\nN6_STEP2_SAVED_AND_CLEAN=OK", flush=True)


if __name__ == "__main__":
    main()
