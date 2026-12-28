#!/usr/bin/env python3
"""真机小工具（device-2026-12-22/probe/clash_probe.py）发出去以前，先在假机场上对着 FlClash 0.9.7 的内核跑一遍（2026-12-28）。

机场、节点、内核全用 nodedns.py 的（两个机场，节点名一字不差），只把它的“两个机场”那几项换成运行小工具：look、nodes，
家宽版再加 paypal 的三种情况：节点正常；点着的那个断线（应该停下来，不报“通过”）；恢复以后。
假机场没有证书，所以小工具里 PayPal 的网址换成 http，经代理回答 502 也算打不开；别的一个字不改。
regions、dead、homes 要看真网站回答的国家，这里测不了；它们在 Windows 真机上用过。
用法（先 source env.sh，再 unset 各个 *_proxy）：
  SECOND=1 ONLYPROXY=1 KINDS=扩展脚本家宽版 python3 -I probe_lab.py <结果目录> <FlClash 0.9.7 的 FlClashCore>"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
LAB, PROBE = os.path.join(HERE, "nodedns.py"), os.path.join(os.path.dirname(HERE), "device-2026-12-22", "probe", "clash_probe.py")


def text(path, swaps):
    with open(path, encoding="utf-8") as f:
        s = f.read()
    for a, b in swaps:
        if s.count(a) != 1:
            sys.exit(f"{os.path.basename(path)} 里“{a}”应该正好有一处")
        s = s.replace(a, b)
    return s


lab = {"__name__": "lab", "__file__": LAB}
exec(compile(text(LAB, [("\n\nmain()\n", "\n")]), LAB, "exec"), lab)
OUT = lab["OUT"]
os.makedirs(OUT, exist_ok=True)
TOOL = os.path.join(OUT, "tool.py")
with open(TOOL, "w", encoding="utf-8") as f_tool:
    f_tool.write(text(PROBE, [('"https://www.paypal.com"', '"http://www.paypal.com/hello"'), ('in (b"", b"000")', 'in (b"", b"000", b"502")')]))


def run_tool(case, kind, tun, add):
    home, word = "家宽" in kind, lab["BACKUP"][1:]
    env = {**os.environ, "API": f"http://127.0.0.1:{lab['API']}", "PROXY": f"http://127.0.0.1:{lab['MIX']}"}

    def tool(*c):
        r = subprocess.run([sys.executable, "-I", TOOL, *c], env=env, capture_output=True, text=True, timeout=200)
        print(f"$ clash_probe.py {' '.join(os.path.basename(x) for x in c)}（退出码 {r.returncode}）", *("    " + x[:400] for x in (r.stdout + r.stderr).splitlines()),
              sep="\n", flush=True)
        return r.stdout + r.stderr

    def down(names):
        lab["write"](os.path.join(OUT, "down.json"), names)
        time.sleep(3)
    said = tool("look", os.path.join(lab["SCRIPTS"], "flclash-jiakuan.js" if home else "flclash-simple.js"), word)
    add(lab["ok"](case, "look：组数、先后、地区都对", "没有发现问题" in said, []))
    said = tool("nodes", word)
    add(lab["ok"](case, "nodes：两个机场的节点都连得上", said.count("连得上 81 / 81") == 2, []))
    if not home:
        return add(lab["ok"](case, "paypal：简易版不给用", "只给家宽版用" in tool("paypal", "20"), []))
    add(lab["ok"](case, "paypal：节点正常，报“通过”", "通过：一直打不开" in tool("paypal", "20"), []))
    down('["美国 10 家宽·A"]')
    said = tool("paypal", "20")
    add(lab["ok"](case, "paypal：点着的节点本来就断着，停下来，不报“通过”", "本来就打不开" in said and "通过" not in said, []))
    down("[]")
    add(lab["ok"](case, "paypal：恢复以后，又报“通过”", "通过：一直打不开" in tool("paypal", "20"), []))


lab["two_airports"] = run_tool
lab["main"]()
