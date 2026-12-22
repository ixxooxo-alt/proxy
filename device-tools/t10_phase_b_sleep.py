# -*- coding: utf-8 -*-
"""T10 Phase B: Mac sleep & wake gap probe using Cloudflare ONLY.
NEVER hits claude.ai. NEVER enables FlClash TUN. Strictly sanitized output."""
import json
import os
import pathlib
import re
import subprocess
import sys
import time
from datetime import datetime, timezone, timedelta

W = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W / 'device-tools'))
from handover import closed, inspectfc, NAMES
from network_guard import call
from regions import label

LOG_DIR = pathlib.Path('/Library/Application Support/com.loon.Loon/tunnelLog')
LOON_CLI = '/Applications/Loon.app/Contents/MacOS/loon-cli'
META_PATH = W / 'private/t10_sleep_meta.json'
SENTINEL = W / 'private/stop-t10-sleep'
LIVE_SAMPLES_PATH = W / 'private/t10-sleep-live.jsonl'
SAMPLES_PATH = W / 'results/T10-phaseB-sleep-samples.jsonl'
SUMMARY_PATH = W / 'results/T10-phaseB-sleep-summary.json'
TZ = timezone(timedelta(hours=8))
TARGET_HOST = 'www.cloudflare.com'
MAX_DURATION_S = 1800  # 30 minutes


def now_iso():
    return datetime.now(TZ).isoformat(timespec='milliseconds')


def doctor_safe():
    try:
        p = subprocess.run([LOON_CLI, 'doctor'], capture_output=True, text=True, timeout=8)
        if p.returncode != 0 or not p.stdout.strip():
            return None
        return json.loads(p.stdout)
    except Exception:
        return None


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


def pmset_sleep_disabled():
    out = subprocess.run(['pmset', '-g'], capture_output=True, text=True).stdout
    m = re.search(r'SleepDisabled\s+(\d+)', out)
    return int(m.group(1)) if m else None


def snapshot_logs():
    offsets = {}
    if LOG_DIR.exists():
        for p in sorted(LOG_DIR.glob('2026-12-22 *.log')):
            offsets[p.name] = len(p.read_text(encoding='utf-8', errors='replace').splitlines())
    return offsets


def sanitize_line(s):
    s = re.sub(r'Net Environment:\S+', 'Net Environment:<SSID>', s)
    s = re.sub(r'/Users/[^/\s]+', '<USER_HOME>', s)
    s = re.sub(r'(?i)(?:host|server|address)=\S+', 'host=<NODE_HOST>', s)
    s = re.sub(r'\b[a-z0-9-]+\.[a-z0-9.-]+\.[a-z]{2,}\b', '<DOMAIN>', s)
    s = re.sub(r'\b(?:\d{1,3}\.){3}\d{1,3}\b', '<IP>', s)
    s = re.sub(r'\b240[0-9a-fA-F]:[^\s"\']*', '<IP6>', s)
    return s[:220]


def run_probe():
    os.umask(0o077)
    assert closed(), 'Claude process is running; abort T10 sleep probe'
    fc = inspectfc()
    assert fc == {'button': '暂停', 'sys_proxy': False, 'tun': False}, f'FlClash not paused: {fc}'
    d0 = doctor_safe()
    assert d0 and d0.get('activeProfile') == NAMES['home_control'], f'Unexpected profile: {d0}'
    assert d0.get('vpnStatus') == 'connected' and d0.get('tunnelIPCReady')

    if SENTINEL.exists():
        SENTINEL.unlink()

    meta = {
        'started_at': now_iso(),
        'started_epoch': time.time(),
        'target_host': TARGET_HOST,
        'claude_ai_requested': False,
        'pre_sleep_disabled': pmset_sleep_disabled(),
        'pre_pids': get_loon_pids(),
        'pre_profile': d0.get('activeProfile'),
        'pre_offsets': snapshot_logs(),
        'max_duration_s': MAX_DURATION_S,
    }
    META_PATH.parent.mkdir(parents=True, exist_ok=True)
    META_PATH.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding='utf-8')

    url = 'https://' + TARGET_HOST + '/cdn-cgi/trace'
    prev_wall = time.time()
    t_start = prev_wall
    with LIVE_SAMPLES_PATH.open('w', encoding='utf-8') as f:
        while not SENTINEL.exists() and (time.time() - t_start) < MAX_DURATION_S:
            wall_now = time.time()
            wall_gap_s = round(wall_now - prev_wall, 2)
            prev_wall = wall_now
            ts = now_iso()
            t0 = time.monotonic()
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
                    'wall_gap_s': wall_gap_s,
                    'possible_sleep_wake_jump': wall_gap_s >= 15.0,
                    'rc': rc,
                    'http': int(hh[1]) if hh else 0,
                    'loc': ll[1].decode() if ll else None,
                    'colo': cc[1].decode() if cc else None,
                    'ms': round(float(tt[1]) * 1000) if tt else round((time.monotonic() - t0) * 1000),
                }
            except subprocess.TimeoutExpired:
                row = {
                    'at': ts,
                    'wall_gap_s': wall_gap_s,
                    'possible_sleep_wake_jump': wall_gap_s >= 15.0,
                    'rc': 28,
                    'http': 0,
                    'loc': None,
                    'colo': None,
                    'ms': round((time.monotonic() - t0) * 1000),
                }
            f.write(json.dumps(row, ensure_ascii=False) + '\n')
            f.flush()
            elapsed = time.monotonic() - t0
            rem = 1.0 - elapsed
            if rem > 0:
                time.sleep(rem)


def summarize():
    import shutil
    meta = json.loads(META_PATH.read_text(encoding='utf-8'))
    start_dt = datetime.fromisoformat(meta['started_at'])
    if LIVE_SAMPLES_PATH.exists():
        shutil.copyfile(LIVE_SAMPLES_PATH, SAMPLES_PATH)
    samples = [json.loads(l) for l in SAMPLES_PATH.read_text(encoding='utf-8').splitlines() if l.strip()]

    # Parse pmset -g log for real sleep / wake events after start_dt
    pm_out = subprocess.run(['pmset', '-g', 'log'], capture_output=True, text=True, timeout=20).stdout
    pm_events = []
    for line in pm_out.splitlines():
        if not re.search(r'(Entering Sleep|Wake from|DarkWake)', line):
            continue
        m = re.match(r'^(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})', line)
        if not m:
            continue
        dt = datetime.strptime(m.group(1), '%Y-%m-%d %H:%M:%S').replace(tzinfo=TZ)
        if dt >= start_dt - timedelta(seconds=5):
            pm_events.append({'at': dt.isoformat(), 'line': sanitize_line(line)})

    # Find largest wall-clock jump (sleep/wake gap)
    jumps = [s for s in samples if s.get('wall_gap_s', 0) >= 15.0]
    max_jump = max(samples, key=lambda s: s.get('wall_gap_s', 0)) if samples else None
    post_wake_stats = None
    if max_jump and max_jump.get('wall_gap_s', 0) >= 15.0:
        w_dt = datetime.fromisoformat(max_jump['at'])
        window = [
            s for s in samples
            if w_dt <= datetime.fromisoformat(s['at']) <= w_dt + timedelta(seconds=60)
        ]
        cn_cnt = sum(1 for s in window if s.get('loc') == 'CN')
        hk_cnt = sum(1 for s in window if s.get('loc') == 'HK')
        fail_cnt = sum(1 for s in window if s.get('http') != 200 or not s.get('loc'))
        ok_after = [s for s in window if s.get('http') == 200 and s.get('loc') not in (None, 'CN')]
        rec_s = None
        if ok_after:
            rec_s = round((datetime.fromisoformat(ok_after[0]['at']) - w_dt).total_seconds(), 1)
        steady_locs = {}
        for s in ok_after:
            steady_locs[s['loc']] = steady_locs.get(s['loc'], 0) + 1
        post_wake_stats = {
            'wake_sample_at': max_jump['at'],
            'wall_gap_s': max_jump['wall_gap_s'],
            'window_60s_samples': len(window),
            'post_wake_loc_cn_count': cn_cnt,
            'post_wake_loc_hk_count': hk_cnt,
            'post_wake_fail_count': fail_cnt,
            'post_wake_recovery_s': rec_s,
            'post_wake_ok_locs': steady_locs,
        }

    # Scan new tunnelLog lines
    pat = re.compile(r'(Policy match failed|global first node|Can not find policy)')
    log_hits = []
    for p in sorted(LOG_DIR.glob('2026-12-22 *.log')):
        lines = p.read_text(encoding='utf-8', errors='replace').splitlines()
        start_idx = meta.get('pre_offsets', {}).get(p.name, 0)
        for line in lines[start_idx:]:
            if pat.search(line):
                log_hits.append({'file': p.name, 'kind': pat.search(line).group(1), 'line': sanitize_line(line)})

    d_end = doctor_safe() or {}
    end_state = {
        'activeProfile': d_end.get('activeProfile'),
        'vpnStatus': d_end.get('vpnStatus'),
        'tunnelIPCReady': d_end.get('tunnelIPCReady'),
        'systemProxyEnabled': d_end.get('systemProxyEnabled'),
        'sleep_disabled': pmset_sleep_disabled(),
        'end_pids': get_loon_pids(),
        'Claude': label(call('policy', 'get', 'Claude').get('selected') or ''),
        '台湾家宽·手动': label(call('policy', 'get', '台湾家宽·手动').get('selected') or ''),
        '台湾·手动': label(call('policy', 'get', '台湾·手动').get('selected') or ''),
    }

    summary = {
        'recorded_at': now_iso(),
        'started_at': meta['started_at'],
        'target_host': TARGET_HOST,
        'claude_ai_requested': False,
        'total_samples': len(samples),
        'jump_count_ge_15s': len(jumps),
        'pmset_sleep_wake_events_count': len(pm_events),
        'pmset_sleep_wake_events': pm_events[:25],
        'real_sleep_detected': bool(pm_events or (max_jump and max_jump.get('wall_gap_s', 0) >= 60)),
        'post_wake_60s_stats': post_wake_stats,
        'tunnel_log_policy_error_hits_count': len(log_hits),
        'tunnel_log_policy_error_hits': log_hits[:25],
        'pre_sleep_disabled': meta.get('pre_sleep_disabled'),
        'pre_pids': meta.get('pre_pids'),
        'end_state': end_state,
    }
    SUMMARY_PATH.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf-8')
    print('T10_SLEEP_SUMMARY:', json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    if sys.argv[1:] == ['--run']:
        run_probe()
    elif sys.argv[1:] == ['--summarize']:
        summarize()
    else:
        print('Usage: --run | --summarize', file=sys.stderr)
        sys.exit(2)
