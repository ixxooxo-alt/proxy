#!/usr/bin/env python3
"""看代理断不断：每 5 秒各打开一次国外、国内的网页，记下哪几次打不开、断了多久。只要 Python 3.8 以上和系统里的 curl。

  python3 steady.py 30       在这台电脑上看 30 分钟。代理要接管整台电脑（虚拟网卡）；按 Ctrl-C 提前停，照样有结果
  python3 steady.py page     给手机用：手机和这台电脑连同一个 Wi-Fi，用浏览器打开它写的地址，点“开始”，让网页一直在屏幕上

国外的是 cloudflare 的测试网页（走“国外默认”，不碰 Claude），国内的是百度。只记时间和次数，不记 IP。
怎么看：两边同时打不开，是代理软件停了或者网络本身断了；只有国外打不开，是节点那边的问题。"""
import http.server
import shutil
import socket
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

SITES = {"国外": "https://www.cloudflare.com/cdn-cgi/trace", "国内": "https://www.baidu.com/robots.txt"}
STEP, WAIT, PORT = 5, 8, 8010
PAGE = """<!doctype html>
<html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>断不断</title>
<style>body { font: 17px/1.6 -apple-system, sans-serif; margin: 24px auto; max-width: 36em; padding: 0 16px } button { font-size: 20px; padding: 8px 28px } pre { font: inherit; white-space: pre-wrap }</style>
<h1>断不断</h1>
<p>每 5 秒各打开一次国外、国内的网页。让这一页一直在屏幕上：不要锁屏，不要切到别的 App。离开过也没关系，那一段不算。</p>
<button>开始</button>
<pre>还没开始</pre>
<script>
const SITES = {国外: "https://www.cloudflare.com/cdn-cgi/trace", 国内: "https://www.baidu.com/robots.txt"}, STEP = 5000, WAIT = 8000;
const log = [], say = document.querySelector("pre"), clock = (at) => new Date(at).toTimeString().slice(0, 8);
let away = 0, left = false;
document.addEventListener("visibilitychange", () => { left = true; });

async function opens(url) {
  const stop = new AbortController(), timer = setTimeout(() => stop.abort(), WAIT);
  try { await fetch(url + "?" + Date.now(), { mode: "no-cors", cache: "no-store", signal: stop.signal }); return true; }
  catch (e) { return false; }
  finally { clearTimeout(timer); }
}

async function look() {
  const at = Date.now();
  left = false;
  const got = await Promise.all(Object.values(SITES).map(opens));
  if (left || Date.now() - at > WAIT + STEP) away += 1; // 锁过屏、切走过：手机会把网页停住，这一次不算
  else log.push({ at, end: Date.now(), 国外: got[0], 国内: got[1] });
  say.textContent = report();
  setTimeout(look, Math.max(0, at + STEP - Date.now()));
}

function report() {
  if (!log.length) return "刚开始……";
  const lines = [clock(log[0].at) + " 到 " + clock(log.at(-1).end) + "，各打开了 " + log.length + " 次" + (away ? "（离开过，" + away + " 次不算）" : "") + "。"];
  for (const name of Object.keys(SITES)) {
    const spells = []; // 一段：从第一次打不开，到下一次打得开
    log.forEach((x, i) => {
      if (i && !log[i - 1][name]) spells.at(-1).end = x.at;
      if (x[name]) return;
      if (i && !log[i - 1][name]) spells.at(-1).n += 1;
      else spells.push({ at: x.at, end: x.end, n: 1 });
    });
    lines.push(name + "：" + (spells.length ? "断过 " + spells.length + " 段：" + spells.map((s) => clock(s.at) + " 起 " + s.n + " 次、约 " + Math.round((s.end - s.at) / 1000) + " 秒").join("；") : "一次都没断"));
  }
  lines.push("两边同时打不开的：" + log.filter((x) => !x.国外 && !x.国内).length + " 次");
  return lines.join("\\n");
}

document.querySelector("button").onclick = (e) => { e.target.hidden = true; say.textContent = "刚开始……"; look(); };
</script></html>
"""


def opens(url):
    """像普通程序那样打开一次，不经过代理端口；每次都是新连接。"""
    p = subprocess.run([shutil.which("curl") or "curl", "-s", "-m", str(WAIT), "--noproxy", "*", "-o", "-", "-w", "\nhttp=%{http_code}", url],
                       stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return not p.stdout.endswith(b"http=000")


def clock(at):
    return time.strftime("%H:%M:%S", time.localtime(at))


def report(log, asleep):
    if not log:
        return "一次都没打开过"
    lines = [f"{clock(log[0]['at'])} 到 {clock(log[-1]['end'])}，各打开了 {len(log)} 次" + (f"（电脑睡着过，{asleep} 次不算）" if asleep else "") + "。"]
    for name in SITES:
        spells = []                                             # 一段：从第一次打不开，到下一次打得开
        for i, x in enumerate(log):
            again = i and not log[i - 1][name]
            if again:
                spells[-1]["end"] = x["at"]
            if x[name]:
                continue
            if again:
                spells[-1]["n"] += 1
            else:
                spells.append({"at": x["at"], "end": x["end"], "n": 1})
        lines.append(f"{name}：" + (f"断过 {len(spells)} 段：" + "；".join(f"{clock(s['at'])} 起 {s['n']} 次、约 {s['end'] - s['at']:.0f} 秒" for s in spells)
                                   if spells else "一次都没断"))
    lines.append(f"两边同时打不开的：{sum(not x['国外'] and not x['国内'] for x in log)} 次")
    return "\n".join(lines)


def watch(minutes):
    log, asleep, end = [], 0, time.time() + 60 * minutes
    with ThreadPoolExecutor(len(SITES)) as pool:
        try:
            while time.time() < end:
                at = time.time()
                got = dict(zip(SITES, pool.map(opens, SITES.values())))
                if time.time() - at > WAIT + STEP:              # 电脑睡着过，这一次不算
                    asleep += 1
                    continue
                log.append({"at": at, "end": time.time(), **got})
                if not all(got.values()):
                    print(clock(at), "、".join(k for k, v in got.items() if not v), "打不开", flush=True)
                time.sleep(max(0, at + STEP - time.time()))
        except KeyboardInterrupt:
            pass
    print(report(log, asleep))


def page():
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.0.1", 9))           # 不会真的发东西，只是问系统这台电脑在局域网里的地址
        ip = s.getsockname()[0]
    except OSError:
        ip = "<电脑的地址>"
    finally:
        s.close()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(PAGE.encode("utf-8"))

        def log_message(self, *a):
            pass

    print(f"手机的浏览器打开 http://{ip}:{PORT} ，点“开始”。{ip} 应该是这台电脑在 Wi-Fi 里的地址，不对就换掉。防火墙问要不要允许，选允许。\n"
          "网页打开以后，这边就可以按 Ctrl-C 停掉；手机换成蜂窝网，网页照样能接着看。", flush=True)
    try:
        http.server.ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        print("停了")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")          # Windows 的黑窗口
    if sys.argv[1:] == ["page"]:
        page()
    elif len(sys.argv) == 2 and sys.argv[1].replace(".", "", 1).isdigit():
        watch(float(sys.argv[1]))
    else:
        print(__doc__)
