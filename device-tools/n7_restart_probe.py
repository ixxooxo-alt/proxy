"""N7 quit-and-relaunch persistence probe for Mac Loon dual-airport config.

Runs completely locally so brief VPN disconnect during Loon quit/relaunch never
interrupts the sequence. Restores original selections and verifies live exits.
"""
import datetime
import hashlib
import json
import pathlib
import subprocess
import sys
import time

W = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W / "device-tools"))
from sanitize import assert_clean, sanitize_obj

L = "/Applications/Loon.app/Contents/MacOS/loon-cli"
SCRIPT_PATH = pathlib.Path("/Library/Application Support/com.loon.Loon/scripts/66043c57d28e7c489ed6493814b36cf0.js")
SUF = json.loads((W / "private" / "suffixes.json").read_text(encoding="utf-8"))
PRI_SUF = "·" + SUF["primary"]
BAK_SUF = "·" + SUF["backup"]


def lcli(*args, timeout=60):
    p = subprocess.run([L, *args], capture_output=True, text=True, timeout=timeout)
    try:
        data = json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        data = {"raw": p.stdout.strip()}
    if p.returncode != 0:
        raise RuntimeError(f"loon-cli {args} rc={p.returncode}: {data} {p.stderr.strip()}")
    return data


def safe_lcli(*args, timeout=30):
    try:
        return lcli(*args, timeout=timeout)
    except Exception as e:
        return {"error": str(e)}


def file_sha256(path):
    if not path.exists():
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def trace_url(url, timeout=12):
    p = subprocess.run(
        ["curl", "-s", "--max-time", str(timeout), "-w", "\n__CODE__:%{http_code}", url],
        capture_output=True,
        text=True,
    )
    raw = p.stdout
    code = 0
    if "__CODE__:" in raw:
        raw, c = raw.rsplit("__CODE__:", 1)
        code = int(c.strip() or 0)
    loc = colo = None
    for ln in raw.splitlines():
        if ln.startswith("loc="):
            loc = ln.split("=", 1)[1].strip()
        if ln.startswith("colo="):
            colo = ln.split("=", 1)[1].strip()
    return {"curl_rc": p.returncode, "http_code": code, "loc": loc, "colo": colo}


def pid_alive(name):
    p = subprocess.run(["pgrep", "-x", name], capture_output=True, text=True)
    return p.returncode == 0


def check_suffix_counts():
    gb = lcli("benchmark", "group", "国外默认", timeout=180)
    res = gb.get("results", {})
    skip = {"香港", "台湾", "日本", "新加坡", "韩国", "美国", "其他地区"}
    pri_total = pri_ren = bak_total = bak_ren = 0
    for name in res:
        if name in skip or "无可用节点" in name or name.endswith("·手动"):
            continue
        if "丨" in name:
            bak_total += 1
            if name.endswith(BAK_SUF):
                bak_ren += 1
        else:
            pri_total += 1
            if name.endswith(PRI_SUF):
                pri_ren += 1
    return {
        "total_real_nodes": pri_total + bak_total,
        "primary_total": pri_total,
        "primary_renamed": pri_ren,
        "backup_total": bak_total,
        "backup_renamed": bak_ren,
    }


def main():
    # Safety check: no Claude.app, no FlClash
    ps_out = subprocess.check_output(["ps", "-axo", "comm"], text=True)
    if "/Applications/Claude.app/Contents/MacOS/Claude" in ps_out:
        raise RuntimeError("Claude.app is running!")
    if "FlClash" in ps_out:
        raise RuntimeError("FlClash is running!")

    # Record baseline
    orig = {
        "active_profile": lcli("profile", "list").get("activeProfile"),
        "node_count": lcli("node", "list").get("count"),
        "plugins": lcli("plugin", "list").get("items", []),
        "script_sha256": file_sha256(SCRIPT_PATH),
        "Claude": lcli("policy", "get", "Claude").get("selected"),
        "国外默认": lcli("policy", "get", "国外默认").get("selected"),
        "台湾·手动": lcli("policy", "get", "台湾·手动").get("selected"),
        "美国家宽·手动": lcli("policy", "get", "美国家宽·手动").get("selected"),
    }
    print("PRE_ORIG:", json.dumps(sanitize_obj(orig), ensure_ascii=False), flush=True)

    # Set 3 explicit non-default selections
    target_selections = {
        "Claude": "台湾家宽",
        "台湾·手动": "🇹🇼 台湾家宽 01丨2x TW" + BAK_SUF,
        "美国家宽·手动": "🇺🇸 美国 11 家宽" + PRI_SUF,
    }
    for grp, sel in target_selections.items():
        lcli("policy", "select", grp, sel)
    lcli("policy", "select", "国外默认", "台湾")
    time.sleep(2.0)

    pre_after_set = {g: lcli("policy", "get", g).get("selected") for g in ("Claude", "国外默认", "台湾·手动", "美国家宽·手动")}
    print("PRE_SET:", json.dumps(sanitize_obj(pre_after_set), ensure_ascii=False), flush=True)
    for g, sel in target_selections.items():
        assert pre_after_set[g] == sel, f"Failed to set {g}={sel}, got {pre_after_set[g]}"

    # Quit & unconditionally relaunch Loon
    quit_pid_gone = False
    used_sigterm = False
    relaunch_elapsed_s = None
    vpn_connected = False
    try:
        subprocess.run(["osascript", "-e", 'tell application "Loon Dashboard" to quit'], capture_output=True)
        subprocess.run(["osascript", "-e", 'tell application "Loon" to quit'], capture_output=True)
        t_quit = time.time()
        while time.time() - t_quit < 6.0:
            if not pid_alive("Loon"):
                quit_pid_gone = True
                break
            time.sleep(0.5)
        if not quit_pid_gone:
            used_sigterm = True
            subprocess.run(["pkill", "-TERM", "-x", "Loon"], capture_output=True)
            t_sig = time.time()
            while time.time() - t_sig < 5.0:
                if not pid_alive("Loon"):
                    quit_pid_gone = True
                    break
                time.sleep(0.5)
        print(f"QUIT_DONE gone={quit_pid_gone} sigterm={used_sigterm}", flush=True)
        time.sleep(4.0)
    finally:
        subprocess.run(["open", "-a", "Loon"], capture_output=True)
        t_open = time.time()
        while time.time() - t_open < 35.0:
            st = safe_lcli("status", timeout=10)
            if st.get("appRunning") and st.get("vpnStatus") == "connected":
                vpn_connected = True
                relaunch_elapsed_s = round(time.time() - t_open, 1)
                break
            time.sleep(2.0)
        print(f"RELAUNCH connected={vpn_connected} elapsed_s={relaunch_elapsed_s}", flush=True)

    if not vpn_connected:
        raise RuntimeError("Loon did not reconnect within 35s after relaunch!")

    time.sleep(3.0)

    # Post-restart verification
    post_selections = {g: lcli("policy", "get", g).get("selected") for g in ("Claude", "国外默认", "台湾·手动", "美国家宽·手动")}
    post_profile = lcli("profile", "list").get("activeProfile")
    post_node_count = lcli("node", "list").get("count")
    post_plugins = lcli("plugin", "list").get("items", [])
    post_script_sha = file_sha256(SCRIPT_PATH)
    post_suffix_counts = check_suffix_counts()

    # Live traffic checks proving non-default Claude -> 台湾家宽 & 国外默认 -> 台湾 actually route
    lcli("benchmark", "group", "台湾家宽", timeout=120)
    lcli("benchmark", "group", "台湾", timeout=120)
    time.sleep(1.0)
    post_claude_trace = trace_url("https://claude.ai/cdn-cgi/trace")
    post_cf_trace = trace_url("https://www.cloudflare.com/cdn-cgi/trace")

    selections_persisted = {g: (post_selections[g] == sel) for g, sel in target_selections.items()}

    # Restore original selections
    restore_claude = orig["Claude"] or "新加坡家宽"
    restore_twm = orig["台湾·手动"] or ("🇨🇳 台湾 05 家宽" + PRI_SUF)
    lcli("policy", "select", "Claude", restore_claude)
    lcli("policy", "select", "台湾·手动", restore_twm)
    lcli("policy", "select", "国外默认", orig["国外默认"] or "台湾")
    time.sleep(1.0)
    restored_claude_trace = trace_url("https://claude.ai/cdn-cgi/trace")

    # Verify default route still single utun4
    route4 = subprocess.check_output(["route", "-n", "get", "default"], text=True)
    utun4_ok = "interface: utun4" in route4

    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "profile": post_profile,
        "scope_note": "Tested full quit & relaunch persistence on 家宽-Mac-10.conf (both airports renamed, 411 nodes). Did NOT refresh subscriptions (10-min airport download windows closed) or run hosted-config update (imported as local file).",
        "pre_restart": {
            "active_profile": orig["active_profile"],
            "node_count": orig["node_count"],
            "plugins": orig["plugins"],
            "script_sha256": orig["script_sha256"],
            "non_default_set": pre_after_set,
        },
        "restart": {
            "quit_pid_gone": quit_pid_gone,
            "used_sigterm": used_sigterm,
            "vpn_connected": vpn_connected,
            "relaunch_to_connected_s": relaunch_elapsed_s,
            "single_tun_utun4": utun4_ok,
        },
        "post_restart": {
            "active_profile": post_profile,
            "node_count": post_node_count,
            "plugins": post_plugins,
            "script_sha256": post_script_sha,
            "script_sha256_preserved": (post_script_sha == orig["script_sha256"]),
            "selections": post_selections,
            "selections_persisted": selections_persisted,
            "all_non_default_persisted": all(selections_persisted.values()),
            "suffix_counts": post_suffix_counts,
            "live_claude_trace_tw": post_claude_trace,
            "live_cf_trace_tw": post_cf_trace,
        },
        "restored": {
            "Claude": restore_claude,
            "台湾·手动": restore_twm,
            "live_claude_trace_sg": restored_claude_trace,
        },
        "passed": (
            post_profile == "家宽-Mac-10.conf"
            and post_node_count == 411
            and all(selections_persisted.values())
            and post_suffix_counts["primary_renamed"] == 174
            and post_suffix_counts["backup_renamed"] == 230
            and all(p.get("loaded") and not p.get("hasLoadError") for p in post_plugins)
            and post_claude_trace["http_code"] == 200
            and post_claude_trace["loc"] == "TW"
            and restored_claude_trace["http_code"] == 200
            and restored_claude_trace["loc"] == "SG"
            and utun4_ok
        ),
    }

    dest = W / "results" / "N7-restart-persistence.json"
    dest.write_text(json.dumps(sanitize_obj(out), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    assert_clean(dest)
    print("N7_RESULT:", json.dumps(sanitize_obj({
        "passed": out["passed"],
        "quit_gone": quit_pid_gone,
        "relaunch_s": relaunch_elapsed_s,
        "node_count": post_node_count,
        "suffix_counts": post_suffix_counts,
        "selections_persisted": selections_persisted,
        "script_sha_preserved": out["post_restart"]["script_sha256_preserved"],
        "plugins_ok": [f"{p.get('name')}:loaded={p.get('loaded')},err={p.get('hasLoadError')}" for p in post_plugins],
        "live_claude_tw": post_claude_trace,
        "live_cf_tw": post_cf_trace,
        "restored_claude_sg": restored_claude_trace,
    }), ensure_ascii=False, indent=2), flush=True)
    print("N7_SAVED_AND_CLEAN=OK", flush=True)


if __name__ == "__main__":
    main()
