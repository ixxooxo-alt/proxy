import datetime
import json
import pathlib
import re
import shutil
import subprocess
import tempfile
import time

W = pathlib.Path(__file__).resolve().parents[1]
L = "/Applications/Loon.app/Contents/MacOS/loon-cli"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"


def lcli(*args):
    p = subprocess.run([L, *args], capture_output=True, text=True, timeout=30)
    try:
        return json.loads(p.stdout) if p.stdout.strip() else {}
    except Exception:
        return {"raw": p.stdout.strip()}


def run_n4():
    print("=== N4: hijack-dns = *:53 ===", flush=True)
    # Record max request id before
    before = lcli("request", "list", "--since", "2m", "--limit", "5")
    before_id = max([r.get("id", 0) for r in before.get("records", [])], default=0)

    queries = [
        ("system", ["dig", "example.com"]),
        ("9.9.9.9", ["dig", "+time=3", "+tries=1", "@9.9.9.9", "example.com"]),
        ("208.67.222.222", ["dig", "+time=3", "+tries=1", "@208.67.222.222", "example.com"]),
        ("114.114.114.114", ["dig", "+time=3", "+tries=1", "@114.114.114.114", "example.com"]),
        ("tcp_9.9.9.9", ["dig", "+tcp", "+time=3", "+tries=1", "@9.9.9.9", "example.com"]),
    ]
    results = []
    for label, cmd in queries:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        txt = p.stdout + ("\n" + p.stderr if p.stderr else "")
        status_m = re.search(r"status:\s*([A-Z]+)", txt)
        ans = re.findall(r"^example\.com\.\s+\d+\s+IN\s+A\s+(\S+)", txt, re.M)
        timed_out = "timed out" in txt.lower()
        reset = "connection reset" in txt.lower() or "end of file" in txt.lower()
        fake_ip = any(a.startswith(("198.18.", "198.19.")) for a in ans)
        entry = {
            "label": label,
            "rc": p.returncode,
            "status": status_m.group(1) if status_m else None,
            "answers": ans if fake_ip else (["<NON_FAKE_IP>"] if ans else []),
            "is_fake_ip": fake_ip,
            "timed_out": timed_out,
            "reset": reset,
        }
        results.append(entry)
        print(f"DIG {label}: {entry}", flush=True)

    time.sleep(1.0)
    # Check Loon request records for the 3 external DNS IPs and port 53
    req_hits = {}
    for ip in ("9.9.9.9", "208.67.222.222", "114.114.114.114"):
        q = lcli("request", "list", "--domain", ip, "--since", "2m", "--limit", "20")
        items = []
        for r in q.get("records", []):
            if r.get("id", 0) > before_id:
                ex = lcli("rule", "explain", "--request", str(r["id"]))
                items.append({
                    "id": r["id"],
                    "proto": r.get("protocol") or r.get("type"),
                    "rule": ex.get("rule", r.get("rule")),
                    "policyPath": ex.get("policyPath", r.get("policyPath")),
                })
        req_hits[ip] = items
        print(f"REQ_HIT {ip}: {items}", flush=True)

    # Check recent 30 records for any :53 or DIRECT on example.com / DNS targets
    recent = lcli("request", "list", "--since", "1m", "--limit", "30")
    port53_hits = []
    for r in recent.get("records", []):
        if r.get("id", 0) <= before_id:
            continue
        da = str(r.get("directAddress", ""))
        rule = str(r.get("rule", ""))
        if ":53" in da or "DEST-PORT,53" in rule or "9.9.9.9" in da or "208.67.222.222" in da or "114.114.114.114" in da:
            port53_hits.append({
                "id": r.get("id"),
                "target": da,
                "rule": rule,
                "policyPath": r.get("policyPath"),
            })
    print(f"PORT53_HITS: {port53_hits}", flush=True)

    # LAN gateway ping check (sanitized IP)
    gw_ip = None
    try:
        out = subprocess.check_output(["ipconfig", "getoption", "en0", "router"], text=True).strip()
        if re.fullmatch(r"\d+\.\d+\.\d+\.\d+", out):
            gw_ip = out
    except Exception:
        pass
    lan_ok = None
    if gw_ip:
        pr = subprocess.run(["ping", "-c", "1", "-W", "1000", gw_ip], capture_output=True, text=True)
        lan_ok = (pr.returncode == 0)
    print(f"LAN_GATEWAY_PING: ok={lan_ok}", flush=True)

    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "dig_results": results,
        "req_hits_by_ip": req_hits,
        "port53_hits_in_recent30": port53_hits,
        "lan_gateway_ping_ok": lan_ok,
    }
    (W / "results" / "N4-dns53.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("N4_SAVED=OK", flush=True)


def run_n5():
    print("=== N5: alipay/taobao DIRECT + clean claude.ai posthog check ===", flush=True)
    alipay = lcli("rule", "match", "amdc.alipay.com", "--protocol", "https", "--port", "443")
    taobao = lcli("rule", "match", "sjarvis.taobao.com", "--protocol", "https", "--port", "443")
    print(f"RULE_MATCH alipay: {alipay}", flush=True)
    print(f"RULE_MATCH taobao: {taobao}", flush=True)

    # Record baseline id before opening isolated Chrome
    before_cl = lcli("request", "list", "--domain", "claude.ai", "--since", "2m", "--limit", "5")
    before_cl_id = max([r.get("id", 0) for r in before_cl.get("records", [])], default=0)
    before_ph = lcli("request", "list", "--domain", "posthog.com", "--since", "2m", "--limit", "5")
    before_ph_id = max([r.get("id", 0) for r in before_ph.get("records", [])], default=0)

    d = pathlib.Path(tempfile.mkdtemp(prefix="n5_chrome_", dir=W / "private"))
    proc = subprocess.Popen(
        [
            CHROME,
            f"--user-data-dir={d}",
            "--incognito",
            "--no-first-run",
            "--disable-sync",
            "--disable-default-apps",
            "--no-default-browser-check",
            "--disable-component-update",
            "--disable-background-networking",
            "--disable-features=SigninInterception",
            "--window-size=1000,730",
            "https://claude.ai",
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        print(f"N5 isolated Chrome launched pid={proc.pid}, waiting 65s...", flush=True)
        time.sleep(65)
        cl_after = lcli("request", "list", "--domain", "claude.ai", "--after-id", str(before_cl_id), "--limit", "30")
        ph_after = lcli("request", "list", "--domain", "posthog.com", "--after-id", str(before_ph_id), "--limit", "30")
        cl_recs = [
            {"id": r.get("id"), "host": str(r.get("directAddress", "")).split(":")[0], "rule": r.get("rule"), "policyPath": r.get("policyPath")}
            for r in cl_after.get("records", []) if r.get("id", 0) > before_cl_id
        ]
        ph_recs = [
            {"id": r.get("id"), "host": str(r.get("directAddress", "")).split(":")[0], "rule": r.get("rule"), "policyPath": r.get("policyPath")}
            for r in ph_after.get("records", []) if r.get("id", 0) > before_ph_id
        ]
        print(f"N5 claude.ai count={len(cl_recs)} posthog.com count={len(ph_recs)}", flush=True)
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except Exception:
            proc.kill()
        shutil.rmtree(d, ignore_errors=True)

    out = {
        "at": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S +0800"),
        "amdc_alipay_match": alipay,
        "sjarvis_taobao_match": taobao,
        "clean_claude_ai_window_s": 65,
        "claude_ai_records_count": len(cl_recs),
        "claude_ai_sample": cl_recs[:10],
        "posthog_records_count": len(ph_recs),
        "posthog_records": ph_recs,
    }
    (W / "results" / "N5-alipay-taobao-posthog.json").write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("N5_SAVED=OK", flush=True)


if __name__ == "__main__":
    import sys
    mode = sys.argv[1] if len(sys.argv) > 1 else "both"
    if mode in ("n4", "both"):
        run_n4()
    if mode in ("n5", "both"):
        run_n5()
