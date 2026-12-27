"""备用机场的订阅平时下不来（403、401、断开、回一张网页）时，内核留不留旧节点；重启、缓存过期以后呢。
用法：python3 -I closedlink.py 内核程序 工作目录 端口；RETRY=1 只看失败以后隔多久再去问（约 90 秒）。"""
import http.server, json, os, shutil, socketserver, subprocess, sys, threading, time, urllib.request
core, work, base = sys.argv[1], sys.argv[2], int(sys.argv[3])
shutil.rmtree(work, ignore_errors=True); os.makedirs(work)
LIST = "proxies:\n" + "".join(f"  - {{name: 台湾 0{i}, type: http, server: 127.0.0.1, port: {i}}}\n" for i in range(1, 6))
mode = {"now": "ok"}; asked = []; stamps = []; FL = "FlClash" in os.path.basename(core)
class H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_HEAD(self): self.do_GET()
    def do_GET(self):
        asked.append(mode["now"]); stamps.append(time.time())
        m = mode["now"]
        if m == "cut": self.connection.close(); return
        code, body = {"ok": (200, LIST), "403": (403, "forbidden"), "401": (401, "no"), "page": (200, "<html>请先登录</html>"), "empty": (200, "")}[m]
        b = body.encode(); self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
class S(socketserver.ThreadingMixIn, http.server.HTTPServer): daemon_threads = True; allow_reuse_address = True
srv = S(("127.0.0.1", base), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
conf = f"""mixed-port: {base+1}
external-controller: 127.0.0.1:{base+2}
mode: rule
log-level: info
proxies:
  - {{name: 占位, type: http, server: 127.0.0.1, port: 1}}
proxy-providers:
  备用:
    type: http
    url: http://127.0.0.1:{base}/sub
    interval: %s
    path: ./backup.yaml
    override: {{additional-suffix: ·B}}
proxy-groups:
  - {{name: 台湾, type: select, proxies: [占位], use: [备用]}}
rules: ["IP-CIDR,127.0.0.0/8,DIRECT,no-resolve", "MATCH,台湾"]
"""
opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def api(path, method="GET", data=None):
    r = urllib.request.Request(f"http://127.0.0.1:{base+2}{path}", method=method, data=json.dumps(data).encode() if data else None, headers={"Content-Type": "application/json"})
    try:
        with opener.open(r, timeout=8) as x: return x.status, x.read().decode()
    except urllib.error.HTTPError as e: return e.code, e.read().decode()[:160]
    except Exception as e: return 0, repr(e)[:160]
from urllib.parse import quote
def cached():
    """内核存下来的那份节点表：里面写着这几个节点的文件（不是我们写的那几个）。"""
    for d, _, names in os.walk(work):
        for n in names:
            f = os.path.join(d, n)
            if n not in ("config.yaml", "sub.yaml", "recipe.yaml", "log.txt") and b"\xe5\x8f\xb0\xe6\xb9\xbe 01" in open(f, "rb").read(): return f
def start(interval=3600):
    open(os.path.join(work, "config.yaml"), "w").write(conf % interval)
    log = open(os.path.join(work, "log.txt"), "ab")
    env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
    env.update(HOME=work, SKIP_SAFE_PATH_CHECK="1")
    cmd = [core, "-d", work, "-f", os.path.join(work, "config.yaml")]
    if FL:      # FlClash 的内核读合成单（同 nodedns.py）
        os.replace(os.path.join(work, "config.yaml"), os.path.join(work, "sub.yaml"))
        recipe = os.path.join(work, "recipe.yaml")
        json.dump({"compose": {"source": {"path": "sub.yaml", "inbounds": True, "system": True}, "providers": "providers",
                               "patch": [{"op": "replace", "path": "/" + k, "value": v} for k, v in {"external-controller": f"127.0.0.1:{base+2}", "mixed-port": base+1, "mode": "rule", "log-level": "info"}.items()]}}, open(recipe, "w"), ensure_ascii=False)
        cmd = [core, "run", "-c", recipe, "-d", work]
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=log, stderr=log, env=env, cwd=work)
    for _ in range(80):
        time.sleep(.1)
        if api("/version")[0] == 200: break
    time.sleep(1.2); return p
def nodes():
    s, b = api("/proxies/" + quote("台湾"))
    return json.loads(b).get("all") if s == 200 else (s, b)
def stop(p): p.terminate(); p.wait(10)
if os.environ.get("RETRY"):      # 存下来的那份放了两天、机场一直 403，80 秒里去问了几次、第几秒（2026-12-27：Stash 是一分钟一次，看这边是不是也这样）
    stop(start()); f = cached(); t = time.time() - 172800; os.utime(f, (t, t))
    mode["now"] = "403"; stamps.clear(); began = time.time(); p = start(86400); time.sleep(80)
    print("FlClash 0.9.7 自带的内核" if FL else "官方 mihomo", "：第", [round(x - began) for x in stamps], "秒去问；还有", len(nodes()) - 1, "个备用节点", flush=True)
    stop(p); sys.exit()
print("内核", "FlClash 0.9.7 自带的" if FL else subprocess.run([core, "-v"], stdin=subprocess.DEVNULL, capture_output=True, text=True).stdout.strip()[:40], flush=True)
p = start(); print("第一次下载成功：", len(nodes()) - 1, "个备用节点")
print("  点“台湾 03·B”：", api("/proxies/" + quote("台湾"), "PUT", {"name": "台湾 03·B"})[0])
for m in ("403", "401", "cut", "page", "empty"):
    mode["now"] = m; n = len(asked)
    r = api("/providers/proxies/" + quote("备用"), "PUT")
    s, b = api("/proxies/" + quote("台湾")); g = json.loads(b)
    print(f"  更新一次（机场回 {m}）：更新的结果 {r[0]} {r[1][:70]!r}；还有 {len(g['all'])-1} 个备用节点；选的还是 {g['now']}；去问了 {len(asked)-n} 次")
stop(p)
for label, m, back in (("重启，机场仍然 403", "403", 0), ("缓存放了两天再重启，机场仍然 403", "403", 172800)):
    mode["now"] = m
    f = cached()
    if back and f: t = time.time() - back; os.utime(f, (t, t))
    p = start(); time.sleep(2); g = nodes(); print(f"{label}：{len(g)-1} 个备用节点；缓存文件 {'在' if f else '不在'}"); stop(p)
mode["now"] = "403"; p = start(2); a = len(asked); time.sleep(7)
print(f"每 2 秒更新一次、一直 403，过 7 秒：{len(nodes())-1} 个备用节点；去问了 {len(asked)-a} 次"); stop(p)
f = cached(); os.remove(f) if f else None
p = start(); print("从来没下载成功过，机场 403：组里是", nodes()); mode["now"] = "ok"; print("  开了窗口再更新：", api("/providers/proxies/" + quote("备用"), "PUT")[0], len(nodes()) - 1, "个"); stop(p)
