"""改名小插件里读节点的函数（generator/clash_text.js）和 PyYAML 逐项对照：随机编各种写法的节点表，比读出来的每一项、比改完名字以后的整份。

用法（要 node、PyYAML，不联网）：python3 readcheck.py 种子 几份
"""
import json, random, subprocess, sys, tempfile, os
import yaml
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), *[".."] * 4))
JS = r'''
const fs = require("fs"), vm = require("vm");
const code = fs.readFileSync(process.argv[2], "utf8") + "\n;out = cases.map((t) => { const s = splitNodes(t); return { nodes: s.nodes.map((x) => x.node ?? null), named: renameNodes(t, '·A') }; });";
const cases = JSON.parse(fs.readFileSync(0, "utf8"));
const box = { cases, out: null };
vm.runInNewContext(code, box);
process.stdout.write(JSON.stringify(box.out));
'''
KEYS = ["type", "password", "cipher", "sni", "udp", "skip-cert-verify", "alpn", "ws-opts", "plugin-opts", "headers", "uuid", "x_y", "Host", "path"]
SCALARS = ["ss", "a b", "a:b", "a#b", "-x", "x-", "a,b", "p@ss", "123456", "0123", "1.5", "true", "2022-01-01", "a'b", 'a"b', "é中文", "🇭🇰 香港 01", "[x", "{x", "x]", "}x", "a\\b", "http://a.example/x?y=1&z=2",
           "a: b", "a #b", "*x", "&x", "!x", "%x", "@x", "`x", "|", ">", "?x", "? x", "- x", "", " a", "a ", "a\tb", "~", "null", ":x", "x:", "=", "<<", "a, name: b", "name: x", "'", '"', "\\", "#x", "::1", "a:b:c", "x'y\"z", "/", "/a?ed=2048"]


def quote(rnd, s, flow, key=False):
    if not key and rnd.random() < .05:
        return rnd.choice(["!<str> ", "!!str ", "&x1 "]) + quote(rnd, s, flow, True)
    kinds = ["double"]
    if "\n" not in s and "\t" not in s:
        kinds.append("single")
    if plain_ok(s, flow):
        kinds += ["plain"] * 3
    k = rnd.choice(kinds)
    if k == "plain":
        return s
    if k == "single":
        return "'" + s.replace("'", "''") + "'"
    if rnd.random() < .3:
        return json.dumps(s)                      # \uXXXX 的写法
    return json.dumps(s, ensure_ascii=False)


def plain_ok(s, flow):
    if not s or s in ("~", "null", "<<", "="):
        return False
    try:
        t = "a: {k: %s}\n" % s if flow else "a:\n  k: %s\n" % s
        got = yaml.load(t, Loader=yaml.BaseLoader)
        return got == {"a": {"k": s}}
    except yaml.YAMLError:
        return False


def value(rnd, depth):
    r = rnd.random()
    if depth and r < .14:
        return {rnd.choice(KEYS + ["name", "server"]) + str(i): value(rnd, depth - 1) for i in range(rnd.randint(0, 3))}
    if depth and r < .24:
        return [value(rnd, depth - 1) for _ in range(rnd.randint(0, 3))]
    return rnd.choice(SCALARS)


GAP = "\n          "


def flow(rnd, v, top=False):
    sp = rnd.choice(["", " "])
    if isinstance(v, dict):
        rows = [quote(rnd, k, True, True) + ": " + flow(rnd, x) for k, x in v.items()]
        tail = "," if rows and rnd.random() < .05 else ""
        return "{" + sp + ("," + rnd.choice([" ", " ", "", GAP])).join(rows) + tail + sp + "}"
    if isinstance(v, list):
        return "[" + sp + ", ".join(flow(rnd, x) for x in v) + sp + "]"
    return quote(rnd, v, True)


def block(rnd, v, pad):
    """交回接在“键:”后面的文字"""
    note = rnd.choice(["", "", "", "  # 说明: 别的", " #name: x"])
    if isinstance(v, dict) and v and rnd.random() < .7:
        deeper = pad + " " * rnd.choice([1, 2, 4])
        return note + "\n" + mapping(rnd, v, deeper)
    if isinstance(v, list) and v and rnd.random() < .7:
        deeper = pad + " " * rnd.choice([0, 0, 2, 4])
        return note + "\n" + "\n".join(item(rnd, x, deeper) for x in v)
    if isinstance(v, (dict, list)):
        return " " + flow(rnd, v) + note
    return " " * rnd.choice([1, 1, 1, 2]) + quote(rnd, v, False) + note


def item(rnd, v, pad):
    if isinstance(v, dict) and v and rnd.random() < .6:
        gap = " " * rnd.choice([1, 1, 1, 3])
        inner = pad + " " + gap
        return pad + "-" + gap + mapping(rnd, v, inner).lstrip(" ")
    if isinstance(v, (dict, list)):
        return pad + "- " + flow(rnd, v)
    return pad + "- " + quote(rnd, v, False)


def mapping(rnd, v, pad):
    rows = []
    for k, x in v.items():
        if rnd.random() < .06:
            rows.append(rnd.choice(["", pad + "# name: 说明", "# 顶格的说明", "   # x: y"]))
        rows.append(pad + quote(rnd, k, False, True) + rnd.choice([":", ":", ":", " :"]) + block(rnd, x, pad))
    return "\n".join(rows)


def node(rnd):
    keys = rnd.sample(KEYS, rnd.randint(1, 7))
    v = {k: value(rnd, 2) for k in keys}
    pos = rnd.randint(0, len(v))
    items = list(v.items())
    items.insert(pos, ("name", rnd.choice(["台湾 05 家宽", "🇭🇰 香港 01", "a 'b' \"c\"", "日本 08 # x", "a, b", "a: b", "x1.5", "[SG] 01", "Türk", "\\n 01"])))
    items.insert(rnd.randint(0, len(items)), ("server", rnd.choice(["a.example", "1.2.3.4", "::1"])))
    return dict(items)


def doc(rnd):
    nodes = [node(rnd) for _ in range(rnd.randint(1, 5))]
    pad = rnd.choice(["", "  ", "    ", " "])
    rows = []
    if rnd.random() < .15:
        return rnd.choice(["", "port: 1\n"]) + "proxies: [" + rnd.choice([", ", ","]).join(flow(rnd, n).replace(GAP, " ") for n in nodes) + "]" + rnd.choice(["", "\n", "\nrules: [a]\n"]), nodes
    for n in nodes:
        if rnd.random() < .1:
            rows.append(rnd.choice(["", pad + "# - {name: 注释掉的}", "# 说明"]))
        rows.append(item(rnd, n, pad))
    head = rnd.choice(["", "port: 7890\n", "# 说明\nmode: rule\ndns:\n  enable: true\n"])
    tail = rnd.choice(["", "\n", "\nproxy-groups:\n  - name: Proxy\n    type: select\n    proxies: [a]\nrules:\n  - MATCH,Proxy\n", "\n# 完\n"])
    return head + "proxies:" + rnd.choice(["", " # 节点", " "]) + "\n" + "\n".join(rows) + tail, nodes


def nulls(v):
    if isinstance(v, dict):
        return {joined(k): nulls(x) for k, x in v.items()}
    if isinstance(v, list):
        return [nulls(x) for x in v]
    return joined(v)


def joined(s):
    """PyYAML 把 \\ud83c\\udded 读成两个半个的字，合起来再比"""
    return s.encode("utf-16", "surrogatepass").decode("utf-16", "replace")


seed, count = int(sys.argv[1]), int(sys.argv[2])
rnd = random.Random(seed)
docs = []
bad = 0
while len(docs) < count:
    t, nodes = doc(rnd)
    try:
        got = yaml.load(t, Loader=yaml.BaseLoader)["proxies"]
    except Exception:
        bad += 1
        continue
    docs.append((t.replace("\n", "\r\n") if rnd.random() < .1 else t, got))
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "r.js")
    open(p, "w").write(JS)
    r = subprocess.run(["node", p, os.path.join(ROOT, "generator", "clash_text.js")], input=json.dumps([t for t, _ in docs]), capture_output=True, text=True)
if r.returncode:
    sys.exit(r.stderr[-3000:])
out = json.loads(r.stdout)
off = unread = 0
shown = 0
for (t, want), got in zip(docs, out):
    miss = sum(x is None for x in got["nodes"])
    unread += miss
    problems = []
    if got["nodes"] != nulls(want):
        problems.append("读出来不一样")
    named = yaml.load(got["named"], Loader=yaml.BaseLoader)["proxies"] if got["named"] else None
    if nulls(named) != [{**x, "name": x["name"] + "·A"} for x in nulls(want)]:
        problems.append("改名以后不一样")
    if problems:
        off += 1
        if shown < 6:
            shown += 1
            print("----", problems, "\n" + t[:900])
            for a, b in zip(nulls(want), got["nodes"]):
                if a != b:
                    print("  应是", json.dumps(a, ensure_ascii=False)[:400], "\n  读成", json.dumps(b, ensure_ascii=False)[:400])
print(f"种子 {seed}：{len(docs)} 份（PyYAML 自己不收的 {bad} 份没算），{sum(len(w) for _, w in docs)} 个节点；不一样 {off} 份，读不懂 {unread} 个节点")
