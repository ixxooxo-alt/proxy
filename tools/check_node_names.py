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

只处理节点名称和类型（--clash 时按类型排除订阅里不是代理节点的条目，和 FlClash 配置写的 exclude-type 一样），
不读取也不输出服务器地址、密码等其他字段；输入读不了时只报位置和错误类型，不显示输入原文；不联网。订阅链接不要贴进来，贴节点名就够了。
名称只是初筛：这里判断的是“名字写的是哪里”，不证明节点实际从哪里出去。
退出码：0 正常（有没认出的节点也是 0，这是报告不是校验）；2 输入读不了或统一源有错；3 两种判断方式结果不一致（请反馈）。
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from generator import groups as groupmod, home as homemod, nodes as nodeconv, regions  # noqa: E402
from generator.emit_mihomo import MIHOMO_EXCLUDE_TYPES  # noqa: E402
from generator.model import SourceError, load  # noqa: E402
from generator.util import safe_stdout  # noqa: E402


def read_names(a) -> tuple:
    """返回 (节点名, 按类型排除的条目, 有没有类型信息)。
    --clash：先按类型排除订阅里不是代理节点的条目，再按名字去重（家宽版审核第 2 轮 B01：以前只留名字，类型是 direct、
    名字像“美国 家宽 01”的条目被报成默认节点；FlClash 的配置在订阅上、组上都写了 exclude-type，这种条目进不了组）。
    排除的是 MIHOMO_EXCLUDE_TYPES 里的四种（不分大小写）和没写类型的（开了 exclude-type 的 mihomo 直接略过它们），
    和 mihomo 一样先排除、再去重（同名的直连条目在前时，后面那个真节点仍会进组）。
    纯名字输入没有类型信息，报告只能按名字推测。"""
    excluded = []
    if a.clash:
        with open(a.clash, encoding="utf-8") as f:
            proxies = nodeconv.load_clash_proxies(f.read())
        drop = {t.lower() for t in MIHOMO_EXCLUDE_TYPES.split("|")}
        names = []
        for p in proxies:
            if not isinstance(p, dict) or p.get("name") is None:
                continue
            t = p.get("type")
            if not isinstance(t, str) or t.lower() in drop:
                excluded.append((str(p["name"]), t if isinstance(t, str) else "（没写类型）"))
                continue
            names.append(str(p["name"]))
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
    return out, excluded, bool(a.clash)


def excluded_report(excluded: list) -> list:
    if not excluded:
        return []
    out = [f"== 订阅里按类型排除的条目 {len(excluded)} 个（不算进下面的统计）==",
           f"  FlClash：配置在订阅上、组上都写了 exclude-type: {MIHOMO_EXCLUDE_TYPES}，没写类型的也略过；"
           "Stash：组上写了 exclude-type: Direct（文档标 5.1 起、测试版），dns、reject、rematch 和没写类型的 Stash 怎么处理没核对；"
           "Loon：没核对。"]
    for name, t in excluded[:20]:
        out.append(f"  {regions.shown_name(name)}（类型 {t}）")
    if len(excluded) > 20:
        out.append(f"  …… 共 {len(excluded)} 个")
    return out


def home_report(model, names: list, typed: bool = True) -> list:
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
    out += manual_defaults(manual, names, typed)
    out.append("说明：只看名字（--clash 输入时先按类型排除了上面列的条目）。手动层（X·手动）还收名字说不清落地的节点，"
               "排在占位后面，只有你点了才用。")
    return out


def manual_defaults(manual, names: list, typed: bool = True) -> list:
    """每个手动层没点过时选哪个（2026-12-14，借独立稿“只供手选的节点不能排第一”的检查；手动层的先后见审核第 1 轮 F01）。
    先是严筛选按档选中的（档内按订阅里的先后），再是占位，最后是说不清落地的；这里按规则源算，生成的配置是不是这个先后
    由写盘前检查（generator/verify.py）核对。
    家宽版审核第 2 轮 B01：标题以前写“没点过时用哪个”，说得太肯定。这里是按规则源推算的“排第一的候选”：
    FlClash 没点过时用排第一的（两个内核实测）；Loon 用排第一的是按文档推断，没在 App 上看过；Stash 的手动层只写一条宽筛选，
    占位排在订阅节点前面（按文档的组装顺序），没点过时是占位，订阅节点不按档重排、按订阅里的先后。
    typed=False（纯名字输入）时没有类型信息，订阅里直连类型的条目也会算成候选。"""
    import re
    how = "按名字和类型推算" if typed else "只按名字推测（没有类型信息：订阅里直连类型的条目 FlClash 会排除，这里仍算进来）"
    out = [f"== 家宽版：每个手动层排第一的候选（{how}）==",
           "  FlClash 没点过时用排第一的；Loon 按文档推断也是，没在 App 上看过；"
           "Stash 的手动层占位排在订阅节点前面，没点过时是占位，订阅节点按订阅里的先后、不分档"]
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
        names, excluded, typed = read_names(a)
    except Exception as e:   # noqa: BLE001  家宽版审核第 2 轮 X3：只显示位置、类型，不显示订阅原文（YAML 报错会带出那一行的密码）
        print(f"读不了输入：{nodeconv.safe_reason(e)}", file=sys.stderr)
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
    lines = excluded_report(excluded) + lines
    if a.home:
        lines += home_report(model, names, typed)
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
