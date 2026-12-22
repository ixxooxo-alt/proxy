# -*- coding: utf-8 -*-
"""T10 Phase A: Disconnect / reconnect / profile-switch gap test using Cloudflare ONLY.
NEVER hits claude.ai. NEVER enables FlClash TUN. Strictly sanitized output."""
import json
import os
import pathlib
import re
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone, timedelta

W = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W / 'device-tools'))
from handover import closed, inspectfc, NAMES
from network_guard import call
from regions import label

LOG_DIR = pathlib.Path('/Library/Application Support/com.loon.Loon/tunnelLog')
LOON_CLI = '/Applications/Loon.app/Contents/MacOS/loon-cli'
SAMPLES_PATH = W / 'results/T10-phaseA-samples.jsonl'
SUMMARY_PATH = W / 'results/T10-phaseA-summary.json'
TZ = timezone(timedelta(hours=8))
TARGET_HOST = 'www.cloudflare.com'

phase_lock = threading.Lock()
current_phase = 'init'
stop_event = threading.Event()
samples = []


def now_iso():
    return datetime.now(TZ).isoformat(timespec='milliseconds')


def set_phase(name):
    global current_phase
    with phase_lock:
        current_phase = name


def get_phase():
    with phase_lock:
        return current_phase


def cli_raw(*args, timeout=60):
    try:
        p = subprocess.run([LOON_CLI, *args], capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout.strip(), p.stderr.strip()
    except subprocess.TimeoutExpired:
        return -1, '', 'timeout'


def doctor_safe():
    rc, out, _ = cli_raw('doctor', timeout=8)
    if rc != 0 or not out:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


def wifi_device():
    hw = subprocess.run(['networksetup', '-listallhardwareports'], capture_output=True, text=True).stdout
    m = re.search(r'Hardware Port: Wi-Fi\nDevice: (\S+)', hw)
    return m.group(1) if m else 'en0'


def probe_loop():
    url = 'https://' + TARGET_HOST + '/cdn-cgi/trace'
    with SAMPLES_PATH.open('w', encoding='utf-8') as f:
        while not stop_event.is_set():
            t0 = time.monotonic()
            ts = now_iso()
            ph = get_phase()
            try:
                p = subprocess.run(
                    ['/usr/bin/curl', '-q', '--noproxy', '*', '-sS', '-m', '2',
                     '-w', '\nCODE=%{http_code}\nTOTAL=%{time_total}\n', url],
                    capture_output=True, timeout=4
                )
                rc = p.returncode
                ll = re.search(rb'(?m)^loc=([A-Z]{2})\r?$', p.stdout)
                cc = re.search(rb'(?m)^colo=([A-Z]{3})\r?$', p.stdout)
                hh = re.search(rb'(?m)^CODE=(\d{3})', p.stdout)
                tt = re.search(rb'(?m)^TOTAL=([0-9.]+)', p.stdout)
                row = {
                    'at': ts,
                    'phase': ph,
                    'rc': rc,
                    'http': int(hh[1]) if hh else 0,
                    'loc': ll[1].decode() if ll else None,
                    'colo': cc[1].decode() if cc else None,
                    'ms': round(float(tt[1]) * 1000) if tt else round((time.monotonic() - t0) * 1000),
                }
            except subprocess.TimeoutExpired:
                row = {
                    'at': ts,
                    'phase': ph,
                    'rc': 28,
                    'http': 0,
                    'loc': None,
                    'colo': None,
                    'ms': round((time.monotonic() - t0) * 1000),
                }
            with phase_lock:
                samples.append(row)
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
            elapsed = time.monotonic() - t0
            rem = 1.0 - elapsed
            if rem > 0:
                stop_event.wait(rem)


def wait_loon_ready(expected_profile=None, timeout_s=45):
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout_s:
        d = doctor_safe()
        if d and d.get('vpnStatus') == 'connected' and d.get('tunnelIPCReady'):
            if expected_profile is None or d.get('activeProfile') == expected_profile:
                return d
        time.sleep(1.0)
    return doctor_safe()


def get_loon_pids():
    ps = subprocess.run(['ps', '-axo', 'pid,comm'], capture_output=True, text=True).stdout.splitlines()
    out = {}
    for line in ps[1:]:
        parts = line.split(None, 1)
        if len(parts) < 2:
            continue
        pid_s, comm = parts
        base = os.path.basename(comm.strip())
        if base in ('Loon', 'com.loon.Loon.LoonTunnelExtension'):
            out[base] = int(pid_s)
    return out


def sanitize_log_line(s):
    s = re.sub(r'Net Environment:\S+', 'Net Environment:<SSID>', s)
    s = re.sub(r'/Users/[^/\s]+', '<USER_HOME>', s)
    s = re.sub(r'(?i)(?:host|server|address)=\S+', 'host=<NODE_HOST>', s)
    s = re.sub(r'\b[a-z0-9-]+\.[a-z0-9.-]+\.[a-z]{2,}\b', '<DOMAIN>', s)
    s = re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', '<IP>', s)
    s = re.sub(r'\b240[0-9a-fA-F]:[^\s"\']*', '<IP6>', s)
    return s[:220]


def snapshot_logs():
    offsets = {}
    if LOG_DIR.exists():
        for p in sorted(LOG_DIR.glob('2026-12-22 *.log')):
            offsets[p.name] = len(p.read_text(encoding='utf-8', errors='replace').splitlines())
    return offsets


def scan_new_log_lines(pre_offsets):
    hits = []
    if not LOG_DIR.exists():
        return hits
    pat = re.compile(r'(Policy match failed|global first node|Can not find policy)')
    for p in sorted(LOG_DIR.glob('2026-12-22 *.log')):
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
        start_idx = pre_offsets.get(p.name, 0)
        for line in lines[start_idx:]:
            if pat.search(line):
                mt = re.match(r'^(\d{4}/\d{2}/\d{2} \d{2}:\d{2}:\d{2}):(\d{3})', line)
                ts_iso = None
                if mt:
                    dt = datetime.strptime(mt.group(1), '%Y/%m/%d %H:%M:%S').replace(
                        tzinfo=TZ, microsecond=int(mt.group(2)) * 1000
                    )
                    ts_iso = dt.isoformat(timespec='milliseconds')
                hits.append({
                    'file': p.name,
                    'at': ts_iso,
                    'kind': pat.search(line).group(1),
                    'line': sanitize_log_line(line),
                })
    return hits


def main():
    os.umask(0o077)
    assert closed(), 'Claude process is running; abort T10'
    fc = inspectfc()
    assert fc == {'button': '暂停', 'sys_proxy': False, 'tun': False}, f'FlClash not paused: {fc}'
    d0 = doctor_safe()
    assert d0 and d0.get('activeProfile') == NAMES['home_control'], f'Unexpected profile: {d0}'
    assert d0.get('vpnStatus') == 'connected' and d0.get('tunnelIPCReady')

    pre_tw_manual = call('policy', 'get', '台湾·手动').get('selected')
    pre_claude = call('policy', 'get', 'Claude').get('selected')
    pre_tw_home_manual = call('policy', 'get', '台湾家宽·手动').get('selected')
    pre_offsets = snapshot_logs()
    wifi_dev = wifi_device()
    events = {}

    th = threading.Thread(target=probe_loop, daemon=True)
    th.start()

    try:
        # Baseline 10s
        set_phase('baseline')
        events['baseline'] = {'start': now_iso()}
        time.sleep(10)
        events['baseline']['end'] = now_iso()

        # Step 5a: home_control -> simple_control
        set_phase('step5_home_to_simple')
        t_s = now_iso()
        rc, _, err = cli_raw('profile', 'switch', NAMES['simple_control'], timeout=90)
        d_s = wait_loon_ready(NAMES['simple_control'], timeout_s=50)
        t_r = now_iso()
        time.sleep(20)
        events['step5_home_to_simple'] = {
            'start': t_s,
            'ready_at': t_r,
            'end': now_iso(),
            'rc': rc,
            'active_after': d_s.get('activeProfile') if d_s else None,
            'vpn_after': d_s.get('vpnStatus') if d_s else None,
        }

        # Step 5b: simple_control -> home_control
        set_phase('step5_simple_to_home')
        t_s = now_iso()
        rc, _, err = cli_raw('profile', 'switch', NAMES['home_control'], timeout=90)
        d_h = wait_loon_ready(NAMES['home_control'], timeout_s=50)
        t_r = now_iso()
        time.sleep(20)
        events['step5_simple_to_home'] = {
            'start': t_s,
            'ready_at': t_r,
            'end': now_iso(),
            'rc': rc,
            'active_after': d_h.get('activeProfile') if d_h else None,
            'vpn_after': d_h.get('vpnStatus') if d_h else None,
        }

        # Step 3: Loon VPN stop (10s) -> start
        set_phase('step3_vpn_stop_start')
        t_s = now_iso()
        rc_stop, _, _ = cli_raw('vpn', 'stop', timeout=20)
        time.sleep(10)
        rc_start, _, _ = cli_raw('vpn', 'start', timeout=25)
        d_v = wait_loon_ready(NAMES['home_control'], timeout_s=35)
        t_r = now_iso()
        time.sleep(20)
        events['step3_vpn_stop_start'] = {
            'start': t_s,
            'ready_at': t_r,
            'end': now_iso(),
            'rc_stop': rc_stop,
            'rc_start': rc_start,
            'vpn_after': d_v.get('vpnStatus') if d_v else None,
        }

        # Step 1: Wi-Fi off (8s) -> on (only if non-root permitted)
        set_phase('step1_wifi_off_on')
        t_s = now_iso()
        p_off = subprocess.run(['networksetup', '-setairportpower', wifi_dev, 'off'], capture_output=True, text=True)
        if p_off.returncode == 0:
            try:
                time.sleep(8)
            finally:
                subprocess.run(['networksetup', '-setairportpower', wifi_dev, 'on'], capture_output=True, text=True)
            t_on = time.monotonic()
            d_w = None
            while time.monotonic() - t_on < 30:
                pw = subprocess.run(['networksetup', '-getairportpower', wifi_dev], capture_output=True, text=True).stdout
                d_w = doctor_safe()
                if 'On' in pw and d_w and d_w.get('vpnStatus') == 'connected' and d_w.get('tunnelIPCReady'):
                    break
                time.sleep(1.0)
            t_r = now_iso()
            time.sleep(20)
            events['step1_wifi_off_on'] = {
                'start': t_s,
                'ready_at': t_r,
                'end': now_iso(),
                'wifi_device': wifi_dev,
                'wifi_auto_skipped_needs_admin': False,
                'rc_off': 0,
                'vpn_after': d_w.get('vpnStatus') if d_w else None,
            }
        else:
            events['step1_wifi_off_on'] = {
                'start': t_s,
                'ready_at': now_iso(),
                'end': now_iso(),
                'wifi_device': wifi_dev,
                'wifi_auto_skipped_needs_admin': True,
                'rc_off': p_off.returncode,
            }

        # Step 4: Quit Loon (8s) -> relaunch -> check auto-connect -> start if needed
        set_phase('step4_loon_quit_relaunch')
        prior_pids = get_loon_pids()
        t_s = now_iso()
        subprocess.run(['osascript', '-e', 'tell application "Loon" to quit'], capture_output=True, text=True, timeout=15)
        t_q = time.monotonic()
        while time.monotonic() - t_q < 12:
            if 'Loon' not in get_loon_pids():
                break
            time.sleep(0.5)
        time.sleep(8)
        subprocess.run(['open', '-g', '-a', 'Loon'], capture_output=True, text=True)
        time.sleep(5)
        if 'Loon' not in get_loon_pids():
            subprocess.run(['open', '-a', 'Loon'], capture_output=True, text=True)
        t_l = time.monotonic()
        d_launch = None
        while time.monotonic() - t_l < 15:
            d_launch = doctor_safe()
            if d_launch:
                break
            time.sleep(1.0)
        auto_connected = bool(d_launch and d_launch.get('vpnStatus') == 'connected' and d_launch.get('tunnelIPCReady'))
        if not auto_connected:
            cli_raw('vpn', 'start', timeout=25)
        d_final = wait_loon_ready(NAMES['home_control'], timeout_s=30)
        t_r = now_iso()
        time.sleep(20)
        new_pids = get_loon_pids()
        events['step4_loon_quit_relaunch'] = {
            'start': t_s,
            'ready_at': t_r,
            'end': now_iso(),
            'prior_pids': prior_pids,
            'new_pids': new_pids,
            'auto_connected_on_launch': auto_connected,
            'vpn_after': d_final.get('vpnStatus') if d_final else None,
            'active_after': d_final.get('activeProfile') if d_final else None,
        }
    finally:
        # Always restore Wi-Fi, Loon, home_control, and VPN
        subprocess.run(['networksetup', '-setairportpower', wifi_dev, 'on'], capture_output=True, text=True)
        if 'Loon' not in get_loon_pids():
            subprocess.run(['open', '-g', '-a', 'Loon'], capture_output=True, text=True)
            time.sleep(5)
        d_chk = doctor_safe()
        if d_chk and d_chk.get('activeProfile') != NAMES['home_control']:
            cli_raw('profile', 'switch', NAMES['home_control'], timeout=90)
        if not d_chk or d_chk.get('vpnStatus') != 'connected':
            cli_raw('vpn', 'start', timeout=25)
        wait_loon_ready(NAMES['home_control'], timeout_s=30)
        stop_event.set()
        th.join(timeout=6)

    # Verify final state
    d_end = doctor_safe() or {}
    end_state = {
        'activeProfile': d_end.get('activeProfile'),
        'vpnStatus': d_end.get('vpnStatus'),
        'tunnelIPCReady': d_end.get('tunnelIPCReady'),
        'systemProxyEnabled': d_end.get('systemProxyEnabled'),
        'Claude': label(call('policy', 'get', 'Claude').get('selected') or ''),
        '台湾家宽·手动': label(call('policy', 'get', '台湾家宽·手动').get('selected') or ''),
        '台湾·手动': label(call('policy', 'get', '台湾·手动').get('selected') or ''),
        'expected_Claude': label(pre_claude or ''),
        'expected_台湾家宽·手动': label(pre_tw_home_manual or ''),
        'expected_台湾·手动': label(pre_tw_manual or ''),
    }

    # Post-run tunnel log scan
    log_hits = scan_new_log_lines(pre_offsets)

    # Attribute samples & log hits per phase
    phase_names = [
        'baseline', 'step5_home_to_simple', 'step5_simple_to_home',
        'step3_vpn_stop_start', 'step1_wifi_off_on', 'step4_loon_quit_relaunch'
    ]
    phase_stats = {}
    for ph in phase_names:
        rows = [r for r in samples if r['phase'] == ph]
        ev = events.get(ph, {})
        t_start = ev.get('start')
        t_end = ev.get('end')
        p_logs = [h for h in log_hits if h.get('at') and t_start and t_end and t_start <= h['at'] <= t_end]
        cn_rows = [r for r in rows if r.get('loc') == 'CN']
        hk_rows = [r for r in rows if r.get('loc') == 'HK']
        tw_rows = [r for r in rows if r.get('loc') == 'TW']
        other_locs = {}
        for r in rows:
            loc = r.get('loc')
            if loc and loc not in ('CN', 'HK', 'TW'):
                other_locs[loc] = other_locs.get(loc, 0) + 1
        fail_rows = [r for r in rows if r.get('http') != 200 or not r.get('loc')]
        # Compute recovery time from first bad sample (or step start) until steady 200
        recovery_s = None
        if fail_rows:
            t_first_bad = datetime.fromisoformat(fail_rows[0]['at'])
            t_last_bad = datetime.fromisoformat(fail_rows[-1]['at'])
            after_ok = [r for r in rows if datetime.fromisoformat(r['at']) > t_last_bad and r.get('http') == 200 and r.get('loc') not in (None, 'CN')]
            if after_ok:
                recovery_s = round((datetime.fromisoformat(after_ok[0]['at']) - t_first_bad).total_seconds(), 1)
        phase_stats[ph] = {
            'total_samples': len(rows),
            'loc_cn_count': len(cn_rows),
            'loc_hk_count': len(hk_rows),
            'loc_tw_count': len(tw_rows),
            'other_locs': other_locs,
            'fail_count': len(fail_rows),
            'recovery_s': recovery_s,
            'policy_match_failed_count': sum(1 for h in p_logs if h['kind'] == 'Policy match failed'),
            'global_first_node_count': sum(1 for h in p_logs if h['kind'] == 'global first node'),
            'can_not_find_policy_count': sum(1 for h in p_logs if h['kind'] == 'Can not find policy'),
            'event': ev,
        }

    summary = {
        'recorded_at': now_iso(),
        'target_host': TARGET_HOST,
        'claude_ai_requested': False,
        'phase_stats': phase_stats,
        'total_log_hits': len(log_hits),
        'log_hits_sample': log_hits[:40],
        'end_state': end_state,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('T10_PHASE_A_DONE:', json.dumps({
        'phases': {
            k: {m: v[m] for m in ('total_samples', 'loc_cn_count', 'loc_hk_count', 'loc_tw_count', 'other_locs', 'fail_count', 'recovery_s', 'policy_match_failed_count', 'global_first_node_count', 'can_not_find_policy_count')}
            for k, v in phase_stats.items()
        },
        'wifi_skipped': events.get('step1_wifi_off_on', {}).get('wifi_auto_skipped_needs_admin'),
        'auto_connected_on_launch': events.get('step4_loon_quit_relaunch', {}).get('auto_connected_on_launch'),
        'total_log_hits': len(log_hits),
        'end_state': end_state,
    }, ensure_ascii=False))


if __name__ == '__main__':
    main()
