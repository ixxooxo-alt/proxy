#!/usr/bin/env python3
"""一次性核对（2026-12-07，第 28 轮审核第一部分第 2–4 条；docs/08 第 28 轮）：同一组输入，在审核对象（第三份送审稿 ff735b4 的
git archive 目录）和这一稿上各跑一遍，sing-box 的结果用官方程序（1.14.1、1.12.0 的 check）判断。

  第 1 部分（第 2 条）：--singbox-sub-url 给两个连在一起的链接。本机起两个 HTTP 服务当“两家机场”，看各自收到了什么请求
  第 2 部分（第 3 条）：节点文件是坏的 YAML、里面有一个假密码。看终端输出里有没有这个密码
  第 3 部分（第 4 条）：TUIC 的 uuid 各种写法、时长的上限，sing-box 认不认；和这一稿转换器的判断（nodes.uuid_problem、_duration）对照
  第 4 部分（第 4 条和第二部分“SFA 能导入、未必能连”）：一份订阅里一个好节点加几个坏节点，生成 SFA 配置，sing-box check 能不能过

用法（仓库根目录）：python3 -B handoff/notes/r22_draft4/r28_probes.py <第三份送审稿的工程目录> <sing-box 1.14.1> <sing-box 1.12.0> <工作目录>
链接、密码、节点都是虚构的；HTTP 服务只在 127.0.0.1 上，不访问外网。
退出码：这一稿有一项不符合预期时为 1（第 1 部分退出码 2、两家都没收到请求；第 2 部分不显示假密码；第 3 部分和两版 sing-box 的判断
0 处不同；第 4 部分退出码 0、两版 sing-box check 都通过），否则为 0。第三份送审稿的结果只记录，不算。
"""
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from generator import nodes  # noqa: E402

SECRET = "pw-FAKE-SECRET-98765"
FAILS = []      # 这一稿不符合预期的地方
UUID = "00000000-0000-4000-8000-000000000001"


def run_build(project, args, cwd_out):
    env = dict(os.environ, no_proxy="127.0.0.1,localhost", NO_PROXY="127.0.0.1,localhost", SUB_URLS="")
    p = subprocess.run([sys.executable, "-B", os.path.join(project, "build.py"), "--out", cwd_out, *args],
                       capture_output=True, text=True, env=env, cwd=project, timeout=600)
    return p.returncode, p.stdout + p.stderr


def part1(projects, work):
    print("== 第 1 部分：--singbox-sub-url 给两个用逗号连在一起的链接")
    seen = []

    class H(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append((self.server.label, self.path))
            body = b"proxies:\n  - {name: a, type: trojan, server: 192.0.2.1, port: 443, password: x}\n"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    servers = []
    for label in ("机场甲", "机场乙"):
        s = http.server.HTTPServer(("127.0.0.1", 0), H)
        s.label = label
        threading.Thread(target=s.serve_forever, daemon=True).start()
        servers.append(s)
    a = f"http://127.0.0.1:{servers[0].server_port}/sub?token=AAAA"
    b = f"http://127.0.0.1:{servers[1].server_port}/sub?token=BBBB"
    for label, project in projects:
        seen.clear()
        rc, out = run_build(project, ["--singbox-sub-url", f"{a},{b}"], os.path.join(work, f"p1-{label}"))
        got = [f"{who} 收到 {path.replace(str(servers[1].server_port), '<乙的端口>')}" for who, path in seen] or ["两家都没收到请求"]
        print(f"  {label}：退出码 {rc}；{'；'.join(got)}")
        print(f"    终端里出现乙的链接：{'是' if 'BBBB' in out else '否'}")
        if label == "这一稿" and (rc != 2 or seen or "BBBB" in out):
            FAILS.append("第 1 部分：这一稿应当联网之前就退出（退出码 2），两家都收不到请求")
    for s in servers:
        s.shutdown()


def part2(projects, work):
    print("\n== 第 2 部分：节点文件是坏的 YAML，里面有一个假密码")
    inputs = [("密码那一行多了一个冒号", f"proxies:\n  - name: a\n    type: ss\n    password: {SECRET}: x\n"),
              ("括号没有收尾", f"proxies:\n  - {{name: a, type: ss, password: {SECRET}, server: [\n"),
              ("密码里有控制字符", f"proxies:\n  - {{name: a, type: ss, password: \"{SECRET}\x01\"}}\n")]
    for i, (what, text) in enumerate(inputs):
        bad = os.path.join(work, f"bad-nodes-{i}.yaml")
        with open(bad, "w", encoding="utf-8") as f:
            f.write(text)
        print(f"  输入：{what}")
        for label, project in projects:
            rc, out = run_build(project, ["--singbox-nodes", bad], os.path.join(work, f"p2-{i}-{label}"))
            lines = [x.replace(SECRET, "<假密码>") for x in out.splitlines() if x.strip() and "未改动任何产物" not in x]
            print(f"    {label}：退出码 {rc}；终端里出现假密码：{'是' if SECRET in out else '否'}；输出：{' ⏎ '.join(lines)[:260]}")
            if label == "这一稿" and (SECRET in out or rc == 0):
                FAILS.append(f"第 2 部分（{what}）：这一稿应当报错、不显示假密码")


def singbox_ok(binary, outbound, work):
    d = tempfile.mkdtemp(dir=work)
    try:
        cfg = os.path.join(d, "c.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"outbounds": [outbound]}, f)
        p = subprocess.run([binary, "check", "-c", cfg], capture_output=True, text=True, timeout=60)
        return p.returncode == 0
    finally:
        shutil.rmtree(d)


def part3(sb114, sb112, work):
    print("\n== 第 3 部分：TUIC 的 uuid、时长上限，官方 sing-box 认不认，和这一稿转换器的判断对照")
    base = {"type": "tuic", "tag": "n", "server": "192.0.2.1", "server_port": 443, "password": "p",
            "tls": {"enabled": True, "server_name": "example.com"}}
    u, h = UUID, UUID.replace("-", "")
    forms = [u, u.upper(), h, h.upper(), "{" + u + "}", "{" + h + "}", "urn:uuid:" + u, "urn:uuid:" + h,
             "URN:UUID:" + u, "urn:uuid:{" + u + "}", "{urn:uuid:" + u + "}", u[:-1], u + "0", h[:-1], "{" + u, u + "}",
             u.replace("-", "_"), " " + u, u[:8] + u[9:], "u", ""]
    mismatch = 0
    for v in forms:
        ok = [singbox_ok(b, dict(base, uuid=v), work) for b in (sb114, sb112)]
        ours = nodes.uuid_problem(v) == ""
        same = ok[0] == ok[1] == ours
        mismatch += not same
        print(f"  uuid {json.dumps(v):48} 1.14.1 {'收' if ok[0] else '拒'}  1.12.0 {'收' if ok[1] else '拒'}  转换器 {'收' if ours else '跳过'}"
              + ("" if same else "  ← 不一致"))
    print(f"  uuid：{len(forms)} 种写法，不一致 {mismatch} 种")
    if mismatch:
        FAILS.append(f"第 3 部分：uuid 有 {mismatch} 种写法和 sing-box 的判断不同")
    lim_s, lim_ms = nodes.INT64_MAX_NS // 10 ** 9, nodes.INT64_MAX_NS // 10 ** 6
    cases = [("anytls", "idle_session_timeout", "s", lim_s), ("anytls", "idle_session_check_interval", "s", lim_s),
             ("tuic", "heartbeat", "ms", lim_ms), ("hysteria2", "hop_interval", "s", lim_s)]
    for t, field, unit, lim in cases:
        ob = {"type": t, "tag": "n", "server": "192.0.2.1", "server_port": 443, "password": "p",
              "tls": {"enabled": True, "server_name": "example.com"}}
        if t == "tuic":
            ob["uuid"] = UUID
        if t == "hysteria2":
            ob["server_ports"] = ["20000:30000"]
        for n in (lim, lim + 1):
            ok = [singbox_ok(b, dict(ob, **{field: f"{n}{unit}"}), work) for b in (sb114, sb112)]
            try:
                nodes._duration(n, unit, field)
                ours = True
            except nodes.Unsupported:
                ours = False
            print(f"  {t}.{field} = {n}{unit:2}  1.14.1 {'收' if ok[0] else '拒'}  1.12.0 {'收' if ok[1] else '拒'}  转换器 {'收' if ours else '跳过'}"
                  + ("" if ok[0] == ok[1] == ours else "  ← 不一致"))
            if not ok[0] == ok[1] == ours:
                FAILS.append(f"第 3 部分：{t}.{field}={n}{unit} 和 sing-box 的判断不同")


def part4(projects, sb114, sb112, work):
    print("\n== 第 4 部分：一个好节点加几个坏节点的订阅，生成 SFA 配置，官方 sing-box check")
    subs = os.path.join(work, "mixed.yaml")
    vm = {"type": "vmess", "server": "192.0.2.1", "port": 443, "uuid": UUID, "cipher": "auto", "alterId": 0}
    proxies = [
        {"name": "好节点", "type": "trojan", "server": "192.0.2.1", "port": 443, "password": "p"},
        {"name": "坏 uuid 的 TUIC", "type": "tuic", "server": "192.0.2.1", "port": 443, "uuid": "0b8a5a2e1d2c-4f7a", "password": "p"},
        {"name": "时长超界的 AnyTLS", "type": "anytls", "server": "192.0.2.1", "port": 443, "password": "p", "udp": True,
         "idle-session-timeout": nodes.INT64_MAX_NS // 10 ** 9 + 1},
        {"name": "空 Host 列表的 HTTP 伪装", **vm, "network": "http", "http-opts": {"path": ["/"], "headers": {"Host": []}}},
        {"name": "HTTP 伪装加 TLS", **vm, "tls": True, "network": "http", "http-opts": {"path": ["/"]}},
        {"name": "ws 加 TLS 没写 servername", **vm, "tls": True, "server": "192.0.2.2", "network": "ws",
         "ws-opts": {"path": "/w", "headers": {"Host": "cdn.example.net"}}},
    ]
    with open(subs, "w", encoding="utf-8") as f:
        json.dump({"proxies": proxies}, f, ensure_ascii=False)
    for label, project in projects:
        out_dir = os.path.join(work, f"p4-{label}")
        rc, out = run_build(project, ["--singbox-nodes", subs], out_dir)
        print(f"  {label}：退出码 {rc}；{next((x for x in out.splitlines() if x.startswith('sing-box：')), out.strip().splitlines()[-1][:160])}")
        if rc != 0:
            if label == "这一稿":
                FAILS.append("第 4 部分：这一稿应当生成成功（只跳过坏节点）")
            continue
        pdir = os.path.join(out_dir, "private")
        for fn, b in (("sing-box-simple-1.14.json", sb114), ("sing-box-simple-1.12.json", sb112)):
            p = subprocess.run([b, "check", "-c", os.path.join(pdir, fn)], capture_output=True, text=True, timeout=60)
            err = (p.stdout + p.stderr).strip().splitlines()
            print(f"    {fn}：sing-box check {'通过' if p.returncode == 0 else '失败：' + (err[-1][:160] if err else '')}")
            if label == "这一稿" and p.returncode != 0:
                FAILS.append(f"第 4 部分：这一稿的 {fn} 没过 sing-box check")
        c = json.load(open(os.path.join(pdir, "sing-box-simple-1.14.json"), encoding="utf-8"))
        tags = [o["tag"] for o in c["outbounds"] if o.get("type") in ("trojan", "tuic", "anytls", "vmess")]
        print(f"    转出来的节点：{tags}")
        ws = next((o for o in c["outbounds"] if o.get("tag") == "ws 加 TLS 没写 servername"), None)
        if ws:
            print(f"    ws 节点的 tls.server_name：{ws['tls'].get('server_name', '（没写，sing-box 用服务器地址 192.0.2.2）')}")
        rep = open(os.path.join(pdir, "sing-box-节点转换报告.txt"), encoding="utf-8").read().splitlines()
        for x in rep:
            if x.startswith(("跳过", "提示")):
                print(f"    报告：{x[:170]}")


def main(argv):
    draft3, sb114, sb112, work = argv
    os.makedirs(work, exist_ok=True)
    work = tempfile.mkdtemp(prefix="r28-probes-", dir=work)
    projects = [("第三份送审稿", os.path.abspath(draft3)), ("这一稿", ROOT)]
    for b in (sb114, sb112):
        print(subprocess.run([b, "version"], capture_output=True, text=True).stdout.splitlines()[0])
    try:
        part1(projects, work)
        part2(projects, work)
        part3(sb114, sb112, work)
        part4(projects, sb114, sb112, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print("\n这一稿：" + ("；".join(FAILS) if FAILS else "四部分都符合预期"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
