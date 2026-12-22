#!/usr/bin/env python3
"""FlClash 家宽版“整个地区挂了轮到下一个地区”的几种写法，各占多少内存、多久读完（2026-12-22）。只在同一台电脑上互相比。
量法就是 ../../flclash_live/memcost096.py 的 run_one：140 个假节点，只开 lo 的网络命名空间，FlClash 0.9.6 自带内核和官方 mihomo v1.19.31 各跑一遍。

  V0      改之前的写法（取自提交 aec1bed 的 dist）：先列第一个地区四档，后面每个地区再各列四档
  V1      组里先写后面几个地区的组，后面只排第一个地区，一条筛选。不能用：只有一条筛选时内核不重排，第一个地区会排到最后
  V2      只写各个地区的组（组套组）。不能用：正在用的地区刚挂的那几秒，会先跳到后面的地区
  V3      第一个地区四档，后面写地区的组
  V5、V6  把“哪一档”和“哪个地区”拆成两条互相排除的筛选（V6 连地区的组也这样写）。省得最多，但是难读、难检查，没有采用
  V7      选定的：第一个地区写两条（普通档一条、整个地区一条），后面写地区的组
  DIST    现在的 dist 原样；SIMPLE 是简易版

用法（source env.sh 以后，仓库根目录，要 root）：
  python3 -I handoff/notes/r23_design/claude-first-2026-12-22/mem/var.py <新的空目录> <端口> <每份秒数> V0 V7 DIST SIMPLE
秒数要比“就绪”长：V0 在这台电脑上要 17 秒，给 35 秒以上。"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 5))
for p in ("handoff/notes/simple_mihomo/scripts", "handoff/notes/r23_design/flclash_live", ""):
    sys.path.insert(0, os.path.join(REPO, p))
sys.dont_write_bytecode = True
import yaml  # noqa: E402

if os.environ.get("FL_IN_NETNS") != "1":
    os.execvpe("unshare", ["unshare", "-n", sys.executable, "-I", os.path.abspath(__file__)] + sys.argv[1:], dict(os.environ, FL_IN_NETNS="1"))
import flcore  # noqa: E402
import memcost096 as mc  # noqa: E402

flcore.lo_up()
from generator import home, model  # noqa: E402

BEFORE = "aec1bed"
hm = home.derive(model.load(REPO, include_local=False))
strict = dict(hm.node_regexes_strict())
strict.setdefault("other", hm.node_regexes()["other"])
rid = {v: k for k, v in home.Names(hm).region_name.items()}
src = subprocess.run(["git", "-C", REPO, "show", BEFORE + ":dist/mihomo/mihomo-jiakuan-profile.yaml"], capture_output=True, text=True, check=True).stdout
tier = {g["name"]: g["filter"] for g in yaml.safe_load(src)["proxy-groups"] if g["name"].endswith("·故障转移")}
SHORT = [home.PREFIX + home.NO_PLACEHOLDER + home.tier_condition(hm, t) for t in home.tier_ids(hm)]        # 只管哪一档、不管哪个地区


def bare(region):
    return strict[rid[region]][len(home.PREFIX):]


def variant(k):
    if k in ("DIST", "SIMPLE"):
        with open(f"{REPO}/dist/mihomo/mihomo-{'jiakuan' if k == 'DIST' else 'simple'}-profile.yaml", encoding="utf-8") as f:
            return f.read()
    y = yaml.safe_load(src)
    for g in y["proxy-groups"]:
        name, r = g["name"], g["name"].replace("·无港", "")
        if k == "V6" and name in tier:
            g["filter"] = "`".join(SHORT)
            g["exclude-filter"] = home.PREFIX + "(?!" + bare(name.replace("·故障转移", "")) + ")"
            continue
        if not (g["type"] == "fallback" and r in rid) or k == "V0":
            continue
        g.pop("exclude-filter", None)
        if k == "V1":
            g["filter"] = strict[rid[r]]
        elif k == "V2":
            for x in ("filter", "include-all-providers", "empty-fallback", "exclude-type"):
                g.pop(x, None)
        elif k == "V3":
            g["filter"] = tier[r + "·故障转移"]
        elif k in ("V5", "V6"):
            ng = "(?!.*·故障转移$)"
            g["filter"] = "`".join(["^" + r + "·故障转移$"] + [x.replace(home.PREFIX, home.PREFIX + ng, 1) for x in SHORT])
            g["exclude-filter"] = home.PREFIX + ng + "(?!" + bare(r) + ")"
        elif k == "V7":
            g["filter"] = tier[r + "·故障转移"].split("`")[0] + "`" + home.PREFIX + home.NO_PLACEHOLDER + bare(r)
        else:
            sys.exit(f"没有 {k} 这种写法")
    return yaml.safe_dump(y, allow_unicode=True, sort_keys=False, width=1 << 20)


out, mc.PORT, secs = os.path.abspath(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3])
os.makedirs(out, exist_ok=True)
for k in sys.argv[4:]:
    text = variant(k)
    for core in ("concord", "mihomo"):
        r = mc.run_one(core, text, os.path.join(out, f"{k}-{core}"), secs)
        print(k, core, "段", mc.segments(yaml.safe_load(text)), "字节", len(text.encode()), "就绪", r["就绪秒"], "成员", r["成员数之和"],
              "HWM KiB", r["VmHWM_KiB"], "RSS", r["结束时VmRSS_KiB"], flush=True)
