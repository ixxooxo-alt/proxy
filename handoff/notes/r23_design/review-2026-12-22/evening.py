"""Loon Mac 晚上那份候选（分支 wip/loon-r26j-20261226，提交 ea6fd6c）和我们的对照。全部是编的数据，不联网。

用法（要 node、PyYAML，先 git fetch origin wip/loon-r26j-20261226）：python3 evening.py
一、它两份测试里的样本，喂给我们现在的脚本，看名字、密码对不对；判断是这里自己写的，不用它的。
二、同样六个小文件，它的转换和我们的各换出几个节点。它的函数只读一段文字、交回一段文字，运行前通读过。
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]
import yaml  # noqa: E402

import test_backup as tb  # noqa: E402
import test_stash as ts  # noqa: E402

FIX = "server: fixture.invalid, port: 443, cipher: aes-128-gcm"
LONG = "\n    server: fixture.invalid\n    port: 443\n    cipher: aes-128-gcm\n    password: synthetic\n"
THREE = ["台湾 01 试样", "新加坡 02 试样", "日本 03 试样"]
CASES = {   # 说的是什么: (原文, 每个节点的名字和密码；None 是那个样本本来就缺项，换不成 Loon 的写法，只看 Stash 的改名)
    "名字前面的引号里有 name:": ("proxies:\n  - {type: ss, password: 'sample, name: fake', name: 台湾 01, " + FIX + "}\n", [("台湾 01", "sample, name: fake")]),
    "注释里有 name:": ("proxies:\n  - type: ss  # name: example\n    name: 台湾 01" + LONG, [("台湾 01", "synthetic")]),
    "前面的 headers 里先有一个 name": ("proxies:\n  - type: vmess\n    network: ws\n    ws-opts:\n      headers:\n        name: nested\n    name: 台湾 01\n    server: fixture.invalid\n"
                               "    port: 443\n    uuid: 00000000-0000-0000-0000-000000000000\n    cipher: auto\n", [("台湾 01", "00000000-0000-0000-0000-000000000000")]),
    "整张表写在一行": ("proxies: [{type: ss, name: 台湾 01, " + FIX + ", password: synthetic}]\n", [("台湾 01", "synthetic")]),
    "晚上导入 0 个的那种：三个节点": ("# Synthetic\nproxies:\n" + "".join(f'  - name: "{n}"\n    type: ss\n    server: test.invalid\n    port: {44000 + i}\n    cipher: aes-128-gcm\n'
                                                          '    password: "synthetic-only"\n' for i, n in enumerate(THREE)), [(n, "synthetic-only") for n in THREE]),
    "带着 dns、hosts、分组、规则这些段": ("mixed-port: 7890\ndns: {enable: true}\nhosts: {}\nproxies:\n  - {type: ss, name: 台湾 01, " + FIX + ", password: p}\n"
                              "proxy-groups: []\nproxy-providers: {}\nrules: []\n", [("台湾 01", "p")]),
    "230 个": ("proxies:\n" + "".join(f"  - {{type: ss, name: 样本 {i}, {FIX}, password: 'one, name: other'}}\n" for i in range(230)),
              [(f"样本 {i}", "one, name: other") for i in range(230)]),
    "嵌套和三种引号混着": ("proxies:\n- {opts: {name: n}, ports: [1, 2], \"name\": \"台湾, 01\", type: ss}\n- {type: ss, password: \"n, name: x\", 'name': 'it''s 日本 02'}\n"
                  "- type: ss\n  # name: 注释\n  \"name\": 韩国 03  # name: 忽略\nproxy-groups:\n- name: 外面\n  type: select\n", None),
    "一行里两个节点": ("proxies: [ {type: ss, name: '新加坡, 01'}, {name: \"日本 02\", x: [4, 5]} ] # 外部注释\nrules:\n  - MATCH,Proxy\n", None),
    "“-”单独占一行": ("proxies:\n  -\n    options:\n      name: 内层\n    type: ss\n    name: 日本 02\n  -  type: ss\n     name: 台湾 03\n", None),
    "名字里有 #": ("proxies:\n - name: 日本#分组 # 不改这一段\n   type: ss\n - name: '台湾''01'\n   type: ss\n", None),
    "注释里有括号": ("proxies:\n- {name: 台湾 01, x: 'a } # }'} # } name: 例子\n", None),
    "名字不带引号又断成两行": ("proxies:\n  - name: 日本 01\n  - name: 台湾\n      02\n    type: ss\n", None),
}
WAYS = [lambda x: x, tb.b64, lambda x: "\ufeff" + x, lambda x: x.replace("\n", "\r\n")]      # 原样、Base64、开头有看不见的字、Windows 的换行

node = lambda n, kind="ss, cipher: aes-128-gcm", more=", password: p": f"  - {{name: {n}, server: a.example, port: 1, type: {kind}{more}}}\n"  # noqa: E731
A, B = node("台湾 01"), node("日本 01")
FILES = {
    "只有节点这一段": "proxies:\n" + A + B,
    "前面多一行 port: 7890": "port: 7890\nproxies:\n" + A + B,
    "后面还有 rules": "proxies:\n" + A + B + "rules:\n  - MATCH,x\n",
    "一个节点写着 client-fingerprint": "proxies:\n" + A + node("日本 01", "anytls", ", password: p, client-fingerprint: chrome"),
    "一个节点写着 skip-cert-verify: true": "proxies:\n" + A + node("日本 01", "anytls", ", password: p, skip-cert-verify: true"),
    "一个节点是 vless": "proxies:\n" + A + node("日本 01", "vless", ", uuid: 52396e06-041a-4cc2-be5c-8525eb457809"),
}
THEIRS = """
const box = require("vm").createContext({});
const [code, docs] = JSON.parse(require("fs").readFileSync(0, "utf8"));
require("vm").runInContext(code + "\\nthis.f = loonNativeFormat;", box);
console.log(JSON.stringify(docs.map((x) => { try { return box.f(x, "·A"); } catch (e) { return x; } })));
"""


def theirs():
    code = subprocess.run(["git", "show", "ea6fd6c:generator/loon_native.js"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8", check=True).stdout
    docs = [x.replace("01, server", "01·A, server") for x in FILES.values()]       # 它在改完名字以后才转换
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "run.js").write_text(THEIRS, encoding="utf-8")
        run = subprocess.run(["node", "run.js"], cwd=d, input=json.dumps([code, docs]), capture_output=True, text=True, encoding="utf-8", check=True)
    return [max(0, len(x.strip().split("\n")) - 1) if x.startswith("[Proxy]") else 0 for x in json.loads(run.stdout)]


def main():
    print("一、它的样本，我们的脚本\n")
    for what, (text, want) in CASES.items():
        if want:
            made = {x for w in WAYS for x in tb.loon(w(text))}
            rows = [tb.loon_row(x) for x in next(iter(made)).split("\n") if not x.startswith("#")]
            ok = len(made) == 1 and [(name, parts[-1]) for name, parts, _ in rows] == [(n + "·A", p) for n, p in want]
            print(f"Loon   {'对' if ok else '不对'}  {what}（{len(rows)} 个，四种交法结果一样）")
    stash = ts.TwoAirports("test_names")
    for what, got in zip(CASES, stash.rename("stash/stash-simple-2.stoverride", *(t for t, _ in CASES.values()))):
        before = yaml.safe_load(CASES[what][0])["proxies"]
        ok = [stash.nodes(got)[i] == {**p, "name": p["name"] + "·B"} for i, p in enumerate(before)]
        same = [stash.nodes(got)[i] == p for i, p in enumerate(before)]
        print(f"Stash  {'对' if all(ok) else '不全对'}  {what}（{len(before)} 个，名字以外都没动）" + ("" if all(ok) else f"：{sum(same)} 个原样留着，没加上后缀"))
        assert all(a or b for a, b in zip(ok, same))
    print("\n二、同样六个小文件，各有两个节点，换出几个\n\n| 文件 | 晚上那份候选 | 我们的 |\n|---|---|---|")
    for what, a, b in zip(FILES, theirs(), tb.loon(*FILES.values())):
        print(f"| {what} | {a or '0（整份退回 Clash 原文）'} | {sum(not x.startswith('#') for x in b.split(chr(10)))} |")


if __name__ == "__main__":
    main()
