"""一次性核对（2026-12-08）：订阅（proxy-providers）上不同写法时，官方 mihomo 读进来哪些节点（看“日本”组的成员）。
日志里每个节点那几行都是“没有读进来（HTTPError）”：订阅里的节点不在 /proxies/<名字> 下（在 /providers/proxies/<订阅名> 下），
这几行查错了地方，不说明任何问题；结论只看“日本”组的成员和日志里的错误。
节点：日本 01 HTTP、日本 03 SSH、日本 04 Snell（没写版本，默认 v1）、日本 02 SS（没写 udp）。
用法（仓库根目录，先 source env.sh）：python3 -I handoff/notes/r22_draft4/udp_design/provider_probe.py <仓库根> <mihomo> <简易版 core 配置>"""
import json, os, shutil, subprocess, sys, tempfile, time, urllib.parse, urllib.request
ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "tools"))
import yaml  # noqa: E402
import check_real_routes as crr  # noqa: E402

binary, cfgp = sys.argv[2], sys.argv[3]
orig = yaml.safe_load(open(cfgp, encoding="utf-8"))
VARIANTS = [
    ("不写 override", None, None),
    ("override.udp: true（第四份送审稿进行中的写法）", None, {"udp": True}),
    ("exclude-type: http|ssh + override.udp: true", "http|ssh", {"udp": True}),
    ("exclude-type: http|ssh + override-expr 不改 snell", "http|ssh",
     {"override-expr": ['(select(.type != "snell") | .udp) = true']}),
]
NAMES = ["日本 01", "日本 03", "日本 04", "日本 02"]
for label, excl, override in VARIANTS:
    home = tempfile.mkdtemp(prefix="provider-probe-")
    closed = crr.free_port_tcp_udp()
    nodes = {"proxies": [
        {"name": "日本 01", "type": "http", "server": "127.0.0.1", "port": closed},
        {"name": "日本 03", "type": "ssh", "server": "127.0.0.1", "port": closed, "username": "u", "password": "p"},
        {"name": "日本 04", "type": "snell", "server": "127.0.0.1", "port": closed, "psk": "probe"},
        {"name": "日本 02", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm", "password": "probe"}]}
    with open(os.path.join(home, "nodes.yaml"), "w", encoding="utf-8") as f:
        yaml.safe_dump(nodes, f, allow_unicode=True)
    conf = dict(orig)
    provs = {}
    for n, p in orig["proxy-providers"].items():
        q = {k: v for k, v in p.items() if k not in ("url", "interval", "proxy", "health-check", "override")}
        q.update({"type": "file", "path": "./nodes.yaml"})
        if excl:
            q["exclude-type"] = excl
        if override:
            q["override"] = override
        provs[n] = q
    conf["proxy-providers"] = provs
    dns = dict(orig["dns"]); dns["enable"] = False; conf["dns"] = dns
    ctl = crr.free_port()
    conf.update({"mixed-port": crr.free_port_tcp_udp(), "bind-address": "127.0.0.1", "external-controller": f"127.0.0.1:{ctl}",
                 "geo-auto-update": False, "find-process-mode": "off", "profile": {"store-selected": False}})
    conf.pop("tun", None)
    for src, dst in {"geosite.dat": "GeoSite.dat", "geoip.dat": "GeoIP.dat", "geoip.metadb": "geoip.metadb"}.items():
        shutil.copy(os.path.join(os.environ["GEODATA_DIR"], src), os.path.join(home, dst))
    cfg = os.path.join(home, "c.yaml")
    with open(cfg, "w", encoding="utf-8") as f:
        yaml.safe_dump(conf, f, allow_unicode=True, sort_keys=False, width=100000)
    logp = os.path.join(home, "log.txt")
    with open(logp, "w") as log:
        proc = subprocess.Popen([binary, "-d", home, "-f", cfg], stdout=log, stderr=subprocess.STDOUT)
    print(f"== {label}")
    try:
        crr.wait_port(ctl, proc)
        time.sleep(1)
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        d = json.load(op.open(f"http://127.0.0.1:{ctl}/proxies/" + urllib.parse.quote("日本")))
        print(f"  “日本”组的成员：{d.get('all')}")
        for nm in NAMES:
            try:
                x = json.load(op.open(f"http://127.0.0.1:{ctl}/proxies/" + urllib.parse.quote(nm)))
                print(f"  {nm}：类型 {x.get('type')}，算不算能转发 UDP：{x.get('udp')}")
            except Exception as e:
                print(f"  {nm}：没有读进来（{type(e).__name__}）")
    finally:
        proc.terminate()
        proc.wait(timeout=10)
        errs = [l.strip()[-150:] for l in open(logp, encoding="utf-8", errors="replace") if "level=error" in l]
        print("  日志里的错误：", errs[:2] or "无")
        shutil.rmtree(home, ignore_errors=True)
