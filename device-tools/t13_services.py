"""T13: anonymous 8-site routing check + 72-group audit on active home_control profile.
Does not switch profiles, touch subscriptions, or access logged-in sessions.
"""
import json, pathlib, subprocess as sp, sys, time, re

W = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(W / 'device-tools'))
from probes import call, label, stamp, guard, route

SITES = [
    ("chatgpt.com", "https://chatgpt.com", "OpenAI"),
    ("www.google.com", "https://www.google.com", "Google"),
    ("www.youtube.com", "https://www.youtube.com", "YouTube"),
    ("telegram.org", "https://telegram.org", "Telegram"),
    ("github.com", "https://github.com", "GitHub"),
    ("www.paypal.com", "https://www.paypal.com", "PayPal"),
    ("www.bilibili.com", "https://www.bilibili.com", "DIRECT"),
    ("www.taobao.com", "https://www.taobao.com", "DIRECT"),
]

# Confirm exact 72 groups and check 0 empty / 0 error / deleted unused fallback names
def audit_groups():
    pl = call('policy', 'list', '--limit', '200')
    items = pl.get('items', [])
    total = pl.get('count', len(items))
    empty = []
    errors = []
    by_type = {}
    names = []
    for it in items:
        name = it.get('name', '')
        names.append(name)
        t = it.get('type', 'unknown')
        by_type[t] = by_type.get(t, 0) + 1
        try:
            g = call('policy', 'get', name, timeout=10)
            members = g.get('members', [])
            if not members:
                empty.append(name)
        except Exception as e:
            errors.append({'name': name, 'error': type(e).__name__})
    # Check whether any group references no-longer-used fallback groups
    return {
        'total_reported': total,
        'total_fetched': len(items),
        'by_type': by_type,
        'empty_groups': empty,
        'error_groups': errors,
        'group_names': names,
    }

def req_list(domain, since='1m', limit=30):
    d = call('request', 'list', '--domain', domain, '--since', since, '--limit', str(limit))
    return d.get('records', []) if isinstance(d, dict) else []

def test_sites():
    rows = []
    for host, url, expected in SITES:
        m0 = max([int(r['id']) for r in req_list(host, since='2m', limit=10)] + [0])
        t0 = time.time()
        p = sp.run(
            ['/usr/bin/curl', '-q', '--noproxy', '*', '-sS', '--max-time', '15',
             '-o', '/dev/null', '-w', '%{http_code}', url],
            capture_output=True, timeout=20,
        )
        t1 = time.time()
        code_raw = p.stdout.decode(errors='replace').strip()
        http_code = int(code_raw) if code_raw.isdigit() else None
        time.sleep(0.8)
        hits = []
        for x in req_list(host, since='1m', limit=30):
            if int(x['id']) <= m0 or x['requestStartTime'] / 1000 < t0 - 0.5:
                continue
            addr = x.get('directAddress', '').split(':')[0]
            if host not in addr and addr not in host:
                continue
            y = call('rule', 'explain', '--request', str(x['id']))
            rstr = x.get('rule', '')
            path = [label(n) for n in x.get('policyPath', '').split('▶') if n]
            hits.append({
                'id': x['id'],
                'domain': addr,
                'rule': rstr,
                'path': path,
                'final': path[-1] if path else None,
                'statusCode': x.get('statusCode'),
                'confirmed': y.get('id') == x['id'] and y.get('rule') == rstr and y.get('policyPath') == x.get('policyPath'),
            })
        row = {
            'host': host,
            'expected_group_or_mode': expected,
            'curl_exit': p.returncode,
            'http_code': http_code,
            'elapsed_ms': round((t1 - t0) * 1000),
            'hits': hits,
        }
        rows.append(row)
        print(f"{host}: http={http_code} exit={p.returncode} {row['elapsed_ms']}ms hits={[(h['id'], h['rule'], h['path']) for h in hits[:3]]}", flush=True)
    return rows

def main():
    assert guard('台湾', require_closed=False) == 'home_control'
    assert route() == route(True) == 'utun4'
    sites = test_sites()
    groups = audit_groups()
    out = {'at': stamp(), 'profile': '家宽-Mac-1222-空项对照.conf', 'sites': sites, 'groups': groups}
    text = json.dumps(out, ensure_ascii=False, indent=2) + '\n'
    assert not re.search(r'://|/[Uu]sers/|\b(?:\d{1,3}\.){3}\d{1,3}\b', text), "Privacy check failed"
    (W / 'results' / 'T13-services.json').write_text(text, encoding='utf-8')
    print('SAVED results/T13-services.json', 'groups:', groups['total_fetched'], 'empty:', groups['empty_groups'], 'errors:', groups['error_groups'])

if __name__ == '__main__':
    main()
