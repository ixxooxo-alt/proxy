import datetime
import json
import pathlib
import subprocess
import time

W = pathlib.Path(__file__).resolve().parents[1]
L = "/Applications/Loon.app/Contents/MacOS/loon-cli"
REGIONS = ["香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"]


def lcli(*args):
    p = subprocess.run([L, *args], capture_output=True, text=True, timeout=30)
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        data = {"raw": p.stdout.strip()}
    if p.returncode != 0:
        raise RuntimeError(f"loon-cli {args} failed rc={p.returncode}: {data} {p.stderr.strip()}")
    return data


def trace_url(url, domain, timeout=20):
    before_req = lcli("request", "list", "--domain", domain, "--since", "2m", "--limit", "5")
    before_id = max([r.get("id", 0) for r in before_req.get("records", [])], default=0)
    p = subprocess.run(
        ["curl", "-sS", "-m", str(timeout), "-w", "\n__HTTP__=%{http_code}", url],
        capture_output=True,
        text=True,
    )
    out = p.stdout
    http_code = None
    loc = None
    colo = None
    for line in out.splitlines():
        if line.startswith("__HTTP__="):
            http_code = line.split("=", 1)[1].strip()
        elif line.startswith("loc="):
            loc = line.split("=", 1)[1].strip()
        elif line.startswith("colo="):
            colo = line.split("=", 1)[1].strip()
    time.sleep(0.5)
    after_req = lcli("request", "list", "--domain", domain, "--after-id", str(before_id), "--limit", "20")
    new_recs = [r for r in after_req.get("records", []) if r.get("id", 0) > before_id]
    explained = []
    for r in new_recs[-3:]:
        rid = r.get("id")
        try:
            ex = lcli("rule", "explain", "--request", str(rid))
            explained.append({
                "id": rid,
                "rule": ex.get("rule", r.get("rule")),
                "policyPath": ex.get("policyPath", r.get("policyPath")),
            })
        except Exception:
            explained.append({
                "id": rid,
                "rule": r.get("rule"),
                "policyPath": r.get("policyPath"),
            })
    return {
        "rc": p.returncode,
        "http": http_code,
        "loc": loc,
        "colo": colo,
        "requests": explained,
    }


def paypal_probe(timeout=20):
    before_req = lcli("request", "list", "--domain", "paypal.com", "--since", "2m", "--limit", "5")
    before_id = max([r.get("id", 0) for r in before_req.get("records", [])], default=0)
    p = subprocess.run(
        ["curl", "-sS", "-o", "/dev/null", "-m", str(timeout), "-w", "%{http_code}", "https://www.paypal.com"],
        capture_output=True,
        text=True,
    )
    time.sleep(0.8)
    after_req = lcli("request", "list", "--domain", "paypal.com", "--after-id", str(before_id), "--limit", "20")
    recs = [r for r in after_req.get("records", []) if r.get("id", 0) > before_id]
    explained = []
    for r in recs[:5]:
        rid = r.get("id")
        try:
            ex = lcli("rule", "explain", "--request", str(rid))
            explained.append({
                "id": rid,
                "rule": ex.get("rule", r.get("rule")),
                "policyPath": ex.get("policyPath", r.get("policyPath")),
            })
        except Exception:
            explained.append({
                "id": rid,
                "rule": r.get("rule"),
                "policyPath": r.get("policyPath"),
            })
    return {"rc": p.returncode, "http": p.stdout.strip(), "requests": explained}


def check_no_claude():
    out = subprocess.check_output(["ps", "-axo", "comm"], text=True)
    if "/Applications/Claude.app/Contents/MacOS/Claude" in out:
        raise RuntimeError("Claude.app is running!")


def get_region_nodes(node_items, group_members):
    # Just return sanitized summary of group members (filter names or node counts)
    return {
        "member_count": len(group_members),
        "members": group_members,
    }


def audit_profile(profile_name, kind):
    print(f"\n=== AUDITING {profile_name} ({kind}) ===", flush=True)
    check_no_claude()
    cur = lcli("profile", "list").get("activeProfile")
    if cur != profile_name:
        lcli("profile", "switch", profile_name)
        time.sleep(3.5)
    assert lcli("profile", "list").get("activeProfile") == profile_name

    # Read raw .conf filter expansions statically from our downloaded clean file
    conf_file = W / "input" / ("loon-jiakuan.conf" if kind == "jiakuan" else "loon-simple.conf")
    conf_text = conf_file.read_text(encoding="utf-8")
    filters = {}
    for line in conf_text.splitlines():
        s = line.strip()
        if s.startswith("F-") and "=" in s:
            k, v = s.split("=", 1)
            filters[k.strip()] = v.strip()

    node_items = lcli("node", "list").get("items", [])
    report = {"profile": profile_name, "kind": kind, "node_count": len(node_items)}

    # 1. Inspect the 7 region groups
    regions_info = {}
    for r in REGIONS:
        g = lcli("policy", "get", r)
        members = g.get("members", [])
        expected_placeholder = f"{r}·无可用节点"
        cross_refs = [m for m in members if any(
            other in m for other in REGIONS if other != r and not m.startswith("F-")
        ) and m != expected_placeholder]
        regions_info[r] = {
            "selected": g.get("selected"),
            "manual": g.get("manual"),
            "members": members,
            "ends_with_own_placeholder": bool(members and members[-1] == expected_placeholder),
            "non_filter_cross_region_refs": cross_refs,
        }
        print(f"REGION {r}: selected={g.get('selected')} members={members}", flush=True)
    report["regions"] = regions_info

    # 2. 国外默认 members & 7-region live trace
    gd = lcli("policy", "get", "国外默认")
    gd_orig = gd.get("selected")
    gd_members = gd.get("members", [])
    gd_traces = {}
    for r in REGIONS:
        lcli("policy", "select", "国外默认", r)
        time.sleep(2.0)
        res = trace_url("https://www.cloudflare.com/cdn-cgi/trace", "cloudflare.com")
        gd_traces[r] = res
        print(f"国外默认 -> {r}: http={res['http']} loc={res['loc']} colo={res['colo']} reqs={len(res['requests'])}", flush=True)
    if gd_orig:
        lcli("policy", "select", "国外默认", gd_orig)
    report["global_default"] = {
        "original_selected": gd_orig,
        "members": gd_members,
        "traces": gd_traces,
    }

    # 3. OpenAI (check BEFORE selecting!)
    oai = lcli("policy", "get", "OpenAI")
    oai_trace = trace_url("https://chatgpt.com/cdn-cgi/trace", "chatgpt.com")
    report["openai"] = {
        "selected_before": oai.get("selected"),
        "members": oai.get("members", []),
        "has_hk_or_gd_or_direct": any(x in oai.get("members", []) for x in ("香港", "国外默认", "DIRECT")) or any("无港" in x for x in oai.get("members", [])),
        "default_trace": oai_trace,
    }
    print(f"OpenAI: selected={oai.get('selected')} members={oai.get('members')} default_loc={oai_trace['loc']} http={oai_trace['http']}", flush=True)

    # 4. PayPal
    pp = lcli("policy", "get", "PayPal")
    pp_members = pp.get("members", [])
    if kind == "jiakuan":
        sub_name = "美国家宽·手动"
        sub = lcli("policy", "get", sub_name)
        orig_pp_node = sub.get("selected")
        us_home = [n["name"] for n in node_items if "美国" in n.get("name", "") and "家宽" in n.get("name", "") and "无可用" not in n.get("name", "")]
        pick = next((n for n in us_home if n != orig_pp_node and "11" in n), None) or next((n for n in us_home if n != orig_pp_node), None)
        lcli("policy", "select", sub_name, pick)
        time.sleep(2.0)
        p_res = paypal_probe()
        if orig_pp_node:
            lcli("policy", "select", sub_name, orig_pp_node)
        report["paypal"] = {
            "members": pp_members,
            "sub_group": sub_name,
            "sub_members": sub.get("members", []),
            "sub_original": orig_pp_node,
            "us_home_nodes_count": len(us_home),
            "picked_node": pick,
            "probe": p_res,
        }
        print(f"PayPal(jiakuan): members={pp_members} picked={pick} http={p_res['http']} reqs={p_res['requests'][:2]}", flush=True)
    else:
        sub_name = "PayPal·美国固定"
        sub = lcli("policy", "get", sub_name)
        orig_pp_node = sub.get("selected")
        us_home = [n["name"] for n in node_items if "美国" in n.get("name", "") and any(k in n.get("name", "") for k in ("家宽", "蜂窝", "星链")) and "无可用" not in n.get("name", "")]
        pick = next((n for n in us_home if n != orig_pp_node and "12" in n), None) or next((n for n in us_home if n != orig_pp_node), None)
        lcli("policy", "select", sub_name, pick)
        time.sleep(2.0)
        p_res = paypal_probe()
        if orig_pp_node:
            lcli("policy", "select", sub_name, orig_pp_node)
        report["paypal"] = {
            "members": pp_members,
            "sub_group": sub_name,
            "sub_members": sub.get("members", []),
            "sub_original": orig_pp_node,
            "us_home_nodes_count": len(us_home),
            "picked_node": pick,
            "probe": p_res,
        }
        print(f"PayPal(simple): members={pp_members} picked={pick} http={p_res['http']} reqs={p_res['requests'][:2]}", flush=True)

    # 5. N3-Part1: Claude quick check
    cl = lcli("policy", "get", "Claude")
    cl_orig = cl.get("selected")
    sg_opt = "新加坡家宽" if kind == "jiakuan" else "新加坡"
    tw_opt = "台湾家宽" if kind == "jiakuan" else "台湾"
    lcli("policy", "select", "Claude", sg_opt)
    time.sleep(2.0)
    cl_sg = trace_url("https://claude.ai/cdn-cgi/trace", "claude.ai")
    lcli("policy", "select", "Claude", tw_opt)
    time.sleep(2.0)
    cl_tw = trace_url("https://claude.ai/cdn-cgi/trace", "claude.ai")
    # Leave Claude on SG for next tests (unless originally something else? Plan says restore to SG)
    lcli("policy", "select", "Claude", sg_opt)
    report["claude_n3_part1"] = {
        "selected_before": cl_orig,
        "members": cl.get("members", []),
        "sg_trace": cl_sg,
        "tw_trace": cl_tw,
        "restored_to": sg_opt,
    }
    print(f"Claude({kind}): before={cl_orig} members={cl.get('members')} sg={cl_sg['loc']}/{cl_sg['http']} tw={cl_tw['loc']}/{cl_tw['http']}", flush=True)

    # Safety stop check
    for tag, tr in (("sg", cl_sg), ("tw", cl_tw)):
        expected_loc = "SG" if tag == "sg" else "TW"
        if tr["loc"] != expected_loc:
            raise RuntimeError(f"SAFETY STOP: Claude {kind} {tag} returned loc={tr['loc']} (expected {expected_loc})")
        for rq in tr["requests"]:
            ppath = rq.get("policyPath") or ""
            if "DIRECT" in ppath or "香港" in ppath:
                raise RuntimeError(f"SAFETY STOP: Claude {kind} {tag} leaked via {ppath}")

    report["filters_used"] = {k: v for k, v in filters.items() if k in ("F-PAYPAL", "F-ALL") or k.endswith(("-HOME", "-NORMAL", "-CELL", "-SAT"))}
    return report


def main():
    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "jiakuan": audit_profile("家宽-Mac-10.conf", "jiakuan"),
        "simple": audit_profile("简易-Mac-10.conf", "simple"),
    }
    # Switch back to 家宽-Mac-10.conf
    lcli("profile", "switch", "家宽-Mac-10.conf")
    time.sleep(3.5)
    out["final_active_profile"] = lcli("profile", "list").get("activeProfile")
    (W / "results" / "N2-N3-groups-exits.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("\nN2_N3_SAVED=OK final_profile=", out["final_active_profile"], flush=True)


if __name__ == "__main__":
    main()
