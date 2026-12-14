"""审核第 1 轮：GPT 的内存对照逐个重做，看改过的写盘前检查能不能报出来。只在内存里改，不写盘。"""
import copy, glob, os, re, sys
import yaml
sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "tests"))
import build
from generator import verify
from generator.model import build_plan, load

m = load(os.getcwd()); p = build_plan(m)
files = {os.path.relpath(x, "dist"): open(x, encoding="utf-8").read()
         for x in glob.glob("dist/**/*", recursive=True) if os.path.isfile(x) and "private" not in x}
spec = verify.simple_spec(m)
L, S, H = "loon/loon-jiakuan.conf", "stash/stash-jiakuan.yaml", "mihomo/mihomo-jiakuan-profile.yaml"
rows = []

def run(name, rel, text, fs=None, sp=None):
    f = dict(fs or files); f[rel] = text
    out = [x for x in verify.check_outputs(f, None, sp or spec) if x.startswith(rel)]
    rows.append((name, rel.split("/")[0], len(out)))
    print(f"{name:44s} {rel.split('/')[0]:7s} {len(out):3d}", (out[0][:150] if out else ""))

def ydump(c):
    return yaml.safe_dump(c, allow_unicode=True, sort_keys=False)

for rel in (L, S, H):
    run("原件", rel, files[rel])
# F02 没有订阅
t2 = re.sub(r"(\[Remote Proxy\]\n)(.*?)(\n\[)", lambda mm: mm.group(1) + "\n".join(l for l in mm.group(2).split("\n") if l.startswith("#")) + mm.group(3), files[L], flags=re.S)
run("F02 无订阅", L, t2)
for rel in (S, H):
    c = yaml.safe_load(files[rel]); c["proxy-providers"] = {}
    run("F02 无订阅", rel, ydump(c))
# F03 多出整份来源 / 后置排除
for rel, key in ((S, "include-all"), (H, "include-all-providers"), (H, "use")):
    c = yaml.safe_load(files[rel])
    for g in c["proxy-groups"]:
        if g["name"] == "PayPal":
            g[key] = ["订阅1"] if key == "use" else True
    run(f"F03 PayPal 加 {key}", rel, ydump(c))
c = yaml.safe_load(files[S])
for g in c["proxy-groups"]:
    if g["name"] == "新加坡家宽·手动":
        g["exclude-filter"] = "无可用节点"
run("F03 Stash 新加坡家宽·手动 排除占位", S, ydump(c))
c = yaml.safe_load(files[H])
for g in c["proxy-groups"]:
    if g["name"] == "新加坡家宽·手动":
        g["exclude-filter"] = "无可用节点"
run("F03 mihomo 新加坡家宽·手动 排除占位", H, ydump(c))
# F04 模型里 Grok 多引用 Apple（Apple 默认国内直连），生成、检查都用这个改过的模型
m2 = copy.deepcopy(m)
m2.home["groups"]["Grok"]["members"] = m2.home["groups"]["Grok"]["members"] + ["Apple"]
try:
    f2 = build.render_public(m2, p)
    sp2 = verify.simple_spec(m2)
    for rel in (L, S, H):
        run("F04 模型里 Grok 加 Apple", rel, f2[rel], f2, sp2)
except Exception as e:
    print("F04 生成时就报错：", type(e).__name__, str(e)[:200]); rows.append(("F04 生成时报错", "-", 1))
# F05 规则、UDP、DNS、测速状态码
t2 = files[L].replace("DOMAIN-SUFFIX,claude.ai,Claude", "DOMAIN-SUFFIX,claude.ai,OpenAI", 1)
assert t2 != files[L]
run("F05 claude.ai 改给 OpenAI", L, t2)
run("F05 udp-fallback-mode 改 DIRECT", L, files[L].replace("udp-fallback-mode = REJECT", "udp-fallback-mode = DIRECT"))
for rel in (S, H):
    c = yaml.safe_load(files[rel])
    c["rules"] = [r.replace("DOMAIN-SUFFIX,claude.ai,Claude", "DOMAIN-SUFFIX,claude.ai,OpenAI") for r in c["rules"]]
    run("F05 claude.ai 改给 OpenAI", rel, ydump(c))
c = yaml.safe_load(files[H]); c["dns"]["nameserver-policy"]["+.claude.ai"] = ["system"]
run("F05 Claude 的解析改用系统 DNS", H, ydump(c))
c = yaml.safe_load(files[H])
for g in c["proxy-groups"]:
    if g.get("expected-status"):
        g["expected-status"] = "200"; break
run("F05 一个组的测速状态码改 200", H, ydump(c))
run("F05 Loon 测速地址改别的", L, files[L].replace("url = http://www.gstatic.com/generate_204", "url = http://cp.cloudflare.com/generate_204", 1))
# F06 Loon 故障转移末尾的占位去掉
t = files[L]
mm = re.search(r"^(香港·故障转移 = fallback,.*?),香港·无可用节点(,.*)$", t, flags=re.M)
run("F06 Loon 香港·故障转移去掉末尾占位", L, t.replace(mm.group(0), mm.group(1) + mm.group(2)) if mm else t + "\n#未找到")
# F07 筛选里带等号
t = files[L]; i = t.index('FilterKey = "') + len('FilterKey = "')
run("F07 Loon 一条筛选里带等号", L, t[:i] + "(?i)^(?=.)" + t[i + len("(?i)^"):])
run("F07 Loon 一条筛选 Python 编不过", L, t[:i] + "(?=x)?" + t[i:])
# F01 同类：mihomo 手动层占位挪到最前（没点过时用的是…）/ 说不清落地的挪到占位前
c = yaml.safe_load(files[H])
for g in c["proxy-groups"]:
    if g["name"] == "美国·手动":
        parts = g["filter"].split("`"); g["filter"] = "`".join(parts[:4] + [parts[5], parts[4]])
run("F01 mihomo 美国·手动 说不清落地的挪到占位前", H, ydump(c))
t = files[L]
mm = re.search(r"^(美国·手动 = select,)(.*?)(,img-url.*)$", t, flags=re.M)
items = [x.strip() for x in mm.group(2).split(",")]
items = items[:4] + [items[5], items[4]]
run("F01 Loon 美国·手动 说不清落地的挪到占位前", L, t.replace(mm.group(0), mm.group(1) + ",".join(items) + mm.group(3)))
c = yaml.safe_load(files[S])
for g in c["proxy-groups"]:
    if g["name"] == "美国·手动":
        print("Stash 美国·手动 键：", sorted(g))
print("\n没报出来的：", [r for r in rows if r[0] != "原件" and r[2] == 0])
print("原件有报错的：", [r for r in rows if r[0] == "原件" and r[2] != 0])
