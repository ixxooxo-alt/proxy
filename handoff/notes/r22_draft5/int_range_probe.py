#!/usr/bin/env python3
"""一次性核对（2026-12-11，GPT 审核第四份送审稿的 R07；docs/08 第 32 轮）：sing-box 里是 Go 的 int 的那几个字段，
官方 sing-box 1.14.1、1.12.0 的 check 收不收大数，和这一稿转换器的判断（generator/nodes.py 的 singbox_int_problem）对照。

  第 1 部分：单个出站，字段分别写 2^63、2^63−1、2^31、2^31−1、8、−1，两版 sing-box check 的结果。
            转换器收下的值（singbox_int_problem 返回 None），两版都必须通过；转换器不收、官方收的，列出来（保守多拦的）。
  第 2 部分：审核方的例子——一份订阅里一个好节点，加 VMess alterId、AnyTLS min-idle-session、SS smux.max-connections 各一个 2^63
            的节点。这一稿 build.py --singbox-nodes 生成四份 SFA 配置（完整版、简易版 × 1.14、1.12），两版 sing-box check 都要通过，
            三个坏节点进转换报告、好节点留下（1.14 的配置用 1.14 查，1.12 的用 1.12 查）。

用法（仓库根目录）：python3 -B handoff/notes/r22_draft5/int_range_probe.py <sing-box 1.14.1> <sing-box 1.12.0>
节点、密码都是虚构的，不联网。退出码：有一项不符合预期时为 1。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, ROOT)
from generator import nodes  # noqa: E402

FAILS = []
UUID = "00000000-0000-4000-8000-000000000001"
TLS = {"enabled": True, "server_name": "example.com"}


def _msg(out):
    """报错的最后一行，去掉颜色和临时目录（日志里不留本机路径）。"""
    lines = re.sub(r"\x1b\[[0-9;]*m", "", out).strip().splitlines()
    last = lines[-1] if lines else ""
    return re.sub(r"decode config at \S+?: ", "decode config: ", last)[-140:]


def check(binary, outbounds, work):
    d = tempfile.mkdtemp(dir=work)
    try:
        cfg = os.path.join(d, "c.json")
        with open(cfg, "w", encoding="utf-8") as f:
            json.dump({"outbounds": outbounds}, f)
        p = subprocess.run([binary, "check", "-c", cfg], capture_output=True, text=True, timeout=60)
        return p.returncode == 0, _msg(p.stdout + p.stderr)
    finally:
        shutil.rmtree(d)


def check_file(binary, path):
    p = subprocess.run([binary, "check", "-c", path], capture_output=True, text=True, timeout=60)
    return p.returncode == 0, _msg(p.stdout + p.stderr)


def outbound(field, value):
    base = {"tag": "n", "server": "192.0.2.1", "server_port": 443}
    if field == "alter_id":
        return {**base, "type": "vmess", "uuid": UUID, "security": "auto", "alter_id": value}
    if field == "min_idle_session":
        return {**base, "type": "anytls", "password": "p", "tls": TLS, "min_idle_session": value}
    if field in ("up_mbps", "down_mbps"):
        return {**base, "type": "hysteria2", "password": "p", "tls": TLS, field: value}
    return {**base, "type": "shadowsocks", "method": "aes-128-gcm", "password": "p",
            "multiplex": {"enabled": True, "protocol": "smux", field: value}}


def part1(bins, work):
    print("== 第 1 部分：单个出站，两版 sing-box check（✓ 通过 / ✗ 报错），和这一稿转换器的判断")
    values = [(1 << 63, "2^63"), ((1 << 63) - 1, "2^63−1"), (1 << 31, "2^31"), ((1 << 31) - 1, "2^31−1"), (8, "8"), (-1, "−1")]
    fields = ["alter_id", "min_idle_session", "max_connections", "min_streams", "max_streams", "up_mbps", "down_mbps"]
    conservative = []
    for field in fields:
        print(f"  {field}")
        for value, label in values:
            ours = nodes.singbox_int_problem(value) is None
            res = [check(b, [outbound(field, value)], work) for _, b in bins]
            cells = "；".join(f"{name} {'✓' if ok else '✗ ' + msg}" for (name, _), (ok, msg) in zip(bins, res))
            print(f"    {label:7} 转换器{'收' if ours else '不收'}；{cells}")
            if ours and not all(ok for ok, _ in res):
                FAILS.append(f"第 1 部分 {field}={label}：转换器收下了，官方 sing-box 报错")
            if not ours and all(ok for ok, _ in res):
                conservative.append(f"{field}={label}")
    print(f"  转换器不收、官方两版都收的（按 32 位保守多拦的）：{'、'.join(conservative) or '没有'}")


def part2(bins, work):
    print("\n== 第 2 部分：审核方的例子，这一稿 build.py --singbox-nodes 生成四份 SFA 配置")
    big = 1 << 63
    text = ("proxies:\n"
            "  - {name: good, type: trojan, server: g.example.net, port: 443, password: p}\n"
            f"  - {{name: vm, type: vmess, server: v.example.net, port: 443, uuid: {UUID}, alterId: {big}, cipher: auto}}\n"
            f"  - {{name: at, type: anytls, server: a.example.net, port: 443, password: p, min-idle-session: {big}, udp: true}}\n"
            "  - {name: ss, type: ss, server: s.example.net, port: 443, cipher: aes-128-gcm, password: p,"
            f" smux: {{enabled: true, max-connections: {big}}}}}\n")
    src = os.path.join(work, "nodes.yaml")
    with open(src, "w", encoding="utf-8") as f:
        f.write(text)
    out = os.path.join(work, "out")
    p = subprocess.run([sys.executable, "-B", os.path.join(ROOT, "build.py"), "--out", out, "--singbox-nodes", src],
                       capture_output=True, text=True, cwd=ROOT, timeout=600, env=dict(os.environ, SUB_URLS=""))
    print(f"  build.py 退出码 {p.returncode}")
    if p.returncode != 0:
        FAILS.append("第 2 部分：build.py 应当成功")
        print("  " + (p.stdout + p.stderr)[-400:])
        return
    with open(os.path.join(out, "private", "sing-box-节点转换报告.txt"), encoding="utf-8") as f:
        rep = f.read()
    skipped = [x for x in rep.splitlines() if x.startswith("跳过 ")]
    print("  转换报告里跳过的：")
    for x in skipped:
        print("    " + x)
    if sorted(x.split("（")[0] for x in skipped) != ["跳过 at", "跳过 ss", "跳过 vm"]:
        FAILS.append("第 2 部分：应当正好跳过 vm、at、ss 三个")
    # 1.14 的配置只给 1.14 用（里面有 1.12 不认的 http_clients），1.12 的只给 1.12 用
    for fn in ("sing-box-1.14.json", "sing-box-1.12.json", "sing-box-simple-1.14.json", "sing-box-simple-1.12.json"):
        path = os.path.join(out, "private", fn)
        with open(path, encoding="utf-8") as f:
            tags = [o.get("tag") for o in json.load(f)["outbounds"]]
        name, b = next((n, b) for n, b in bins if fn.endswith(f"-{n}.json"))
        ok, msg = check_file(b, path)
        print(f"  {fn}：好节点{'在' if 'good' in tags else '不在！'}；sing-box {name} check {'✓' if ok else '✗ ' + msg}")
        if "good" not in tags or not ok:
            FAILS.append(f"第 2 部分 {fn}：好节点要在、对应版本的 check 要通过")


def main():
    sb114, sb112 = sys.argv[1:3]
    bins = []
    for name, b in (("1.14", sb114), ("1.12", sb112)):
        v = subprocess.run([b, "version"], capture_output=True, text=True).stdout.splitlines()[0]
        print(f"{name}：{v}")
        bins.append((name, b))
    work = tempfile.mkdtemp(prefix="int-range-")
    try:
        part1(bins, work)
        part2(bins, work)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print()
    if FAILS:
        print("不符合预期：")
        for x in FAILS:
            print("  " + x)
        return 1
    print("全部符合预期。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
