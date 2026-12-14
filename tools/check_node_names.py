#!/usr/bin/env python3
"""看一批节点名各自会被分到哪个地区组、为什么（Loon、Quantumult X、Clash、sing-box、Stash 用的是同一套规则）。

用法：
  python3 tools/check_node_names.py 节点名.txt            每行一个节点名
  python3 tools/check_node_names.py --clash 订阅.yaml     Clash / mihomo 格式的订阅文件：只读取节点名称
  python3 tools/check_node_names.py -                      从标准输入读，每行一个节点名
选项：
  --all         列出每一个节点（默认只列需要你看一眼的：没认出的、说不清落地只进手动组的、按中转规则判断的、
                被当成提示行的、名字里有提示行常用的词但仍按节点处理的）
  --public      不读 source/local.yaml（看公开版配置的结果）。默认有 local.yaml 就带上里面的 node_names
  --out 文件    把报告另存一份
  --home        另外列出家宽版（2026-12-13）里每个地区各档有几个节点，和分到家宽、蜂窝、星链档的节点
                （档按名字里的词分：家宽 / 家寬、蜂窝 / 蜂窩、星链 / 星鏈；有几档的词按更贵的那档算）

只处理节点名称，不读取也不输出服务器地址、密码等其他字段；不联网。订阅链接不要贴进来，贴节点名就够了。
名称只是初筛：这里判断的是“名字写的是哪里”，不证明节点实际从哪里出去。
退出码：0 正常（有没认出的节点也是 0，这是报告不是校验）；2 输入读不了或统一源有错；3 两种判断方式结果不一致（请反馈）。
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from generator import groups as groupmod, home as homemod, nodes as nodeconv, regions  # noqa: E402
from generator.model import SourceError, load  # noqa: E402
from generator.util import safe_stdout  # noqa: E402


def read_names(a) -> list:
    if a.clash:
        with open(a.clash, encoding="utf-8") as f:
            proxies = nodeconv.load_clash_proxies(f.read())
        names = [str(p["name"]) for p in proxies if isinstance(p, dict) and p.get("name") is not None]
    else:
        if a.file == "-":
            text = sys.stdin.read()
        else:
            with open(a.file, encoding="utf-8-sig") as f:
                text = f.read()
        names = [line.strip() for line in text.splitlines()]
    seen, out = set(), []
    for n in names:
        if n and n not in seen:
            seen.add(n)
            out.append(n)
    return out


def home_report(model, names: list) -> list:
    """家宽版：每个地区各档的节点数（自动换的那部分，按严的地区判断；其他地区按宽的），和分到贵档的节点。"""
    import re
    hm = homemod.derive(model)
    n = homemod.Names(hm)
    filters = {}
    manual = []
    for g in groupmod.build_groups(hm, [], "home"):
        for f in g.tiered:
            if not f.label.startswith("m-"):
                filters[f.label] = re.compile(f.regex)
        if g.role in ("home_region_manual", "home_manual"):
            manual.append(g)
    tids = homemod.tier_ids(hm)
    order = hm.home["region_order"]
    count = {(r, t): 0 for r in order for t in tids}
    special = []
    for name in names:
        for label, rx in filters.items():
            if rx.search(name):
                r, t = label.rsplit("-", 1)
                count[(r, t)] += 1
                if t != homemod.NORMAL:
                    special.append((r, t, name))
    out = ["", f"== 家宽版：各地区自动换的那部分，每档几个节点（顺序 {' → '.join(n.tier_name[t] for t in tids)}）=="]
    for r in order:
        out.append(f"  {n.region_name[r]}：" + "，".join(f"{n.tier_name[t]} {count[(r, t)]}" for t in tids))
    out.append("== 分到家宽、蜂窝、星链档的节点 ==")
    if not special:
        out.append("  （没有）")
    for r, t, name in special:
        out.append(f"  {n.region_name[r]} · {n.tier_name[t]}：{name}")
    out += manual_defaults(manual, names)
    out.append("说明：只看名字。手动层（X·手动）还收名字说不清落地的节点，排在占位后面，只有你点了才用。")
    return out


def manual_defaults(manual, names: list) -> list:
    """每个手动层没点过时选哪个（2026-12-14，借独立稿“只供手选的节点不能排第一”的检查；手动层的先后见审核第 1 轮 F01）。
    先是严筛选按档选中的（档内按订阅里的先后），再是占位，最后是说不清落地的；这里按规则源算，生成的配置是不是这个先后
    由写盘前检查（generator/verify.py）核对。"""
    import re
    out = ["== 家宽版：每个手动层没点过时用哪个（FlClash、Loon 用排第一的；Stash 的手动层占位排最前，没点过时是占位）=="]
    for g in manual:
        strict = []
        for f in g.tiered:
            strict += [x for x in names if re.search(f.final_regex(), x) and x not in strict]
        unsure = []
        for f in g.after_placeholder:
            unsure += [x for x in names if re.search(f.final_regex(), x) and x not in strict and x not in unsure]
        first = (strict + [g.placeholder])[0]
        line = f"  {g.name}：{first}" + ("（占位，连不上）" if first == g.placeholder else "")
        if unsure:
            line += f"；排在占位后面、只有你点了才用的 {len(unsure)} 个：{'、'.join(unsure[:5])}{' 等' if len(unsure) > 5 else ''}"
        out.append(line)
    return out


def main(argv=None, root: str = ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", help="每行一个节点名的文本文件；- 表示标准输入")
    ap.add_argument("--clash", help="Clash / mihomo 格式的订阅文件（只读取节点名称）")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--public", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--home", action="store_true")
    a = ap.parse_args(argv)
    safe_stdout()
    if bool(a.file) == bool(a.clash):
        ap.error("请给出一个节点名文件（或 -），或者用 --clash 指定订阅文件，二选一")
    try:
        names = read_names(a)
    except (OSError, ValueError, UnicodeDecodeError) as e:
        print(f"读不了输入：{e}", file=sys.stderr)
        return 2
    if not names:
        print("没有读到任何节点名。", file=sys.stderr)
        return 2
    try:
        model = load(root, include_local=not a.public)
    except SourceError as e:
        print(e, file=sys.stderr)
        return 2
    has_local = (not a.public) and os.path.exists(os.path.join(root, "source", "local.yaml"))
    lines, stats = regions.render_report(model.region_spec, names, show_all=a.all)
    if a.home:
        lines += home_report(model, names)
    head = (f"统一源 {model.project['project']['source_version']}，"
            + ("含 source/local.yaml 的补充（对应 dist/private/ 里的配置）" if has_local else "公开版词表（对应 dist/ 里的配置）"))
    text = "\n".join([head] + lines) + "\n"
    sys.stdout.write(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    return 3 if stats["inconsistent"] else 0


if __name__ == "__main__":
    sys.exit(main())
