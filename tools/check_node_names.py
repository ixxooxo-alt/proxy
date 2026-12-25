#!/usr/bin/env python3
"""看一批节点名各自会被分到哪个地区组、为什么（Loon、Quantumult X、Clash、sing-box、Stash 用的是同一套规则）。

用法：
  python3 tools/check_node_names.py 节点名.txt            每行一个节点名
  python3 tools/check_node_names.py --clash 订阅.yaml     Clash / mihomo 格式的订阅文件：读入整个文件，报告只用节点名称和类型
  python3 tools/check_node_names.py -                      从标准输入读，每行一个节点名
选项：
  --all         列出每一个节点（默认只列需要你看一眼的：没认出的、说不清落地只进手动组的、按中转规则判断的、
                被当成提示行的、名字里有提示行常用的词但仍按节点处理的）
  --public      不读 source/local.yaml（看公开版配置的结果）。默认有 local.yaml 就带上里面的 node_names
  --out 文件    把报告另存一份
  --home        另外列出家宽版（2026-12-13）里每个地区各档有几个节点，和分到家宽、蜂窝、星链档的节点
                （档按名字里的词分：家宽 / 家寬 / 住宅、蜂窝 / 蜂窩、星链 / 星鏈；有几档的词按更贵的那档算）

--clash 时会读入并解析整个订阅文件，报告里只用节点的名称和类型（按类型排除订阅里不是代理节点的条目，和 FlClash 配置写的
exclude-type 一样；名称不是文字的条目也略过，单独计数），不输出服务器地址、密码等其他字段。
出错时（输入、统一源、生成报告、输出和写报告文件，哪一步都一样）只报哪一步、错误类型和行列，不显示输入原文或异常原文；不联网。
这只管出错的时候：正常的报告本身就会列出节点名，只在自己电脑上看。订阅链接不要贴进来，贴节点名就够了。
名称只是初筛：这里判断的是“名字写的是哪里”，不证明节点实际从哪里出去。
退出码：0 正常（有没认出的节点也是 0，这是报告不是校验）；2 输入读不了、没有能进组的节点、统一源有错或写不了报告文件；3 两种判断方式结果不一致（请反馈）。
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
    """返回 (节点名, 按类型排除的条目, 有没有类型信息, 按名称略过的条目数 {原因: 个数})。
    --clash：先按类型排除订阅里不是代理节点的条目，再按名字去重（家宽版审核第 2 轮 B01：以前只留名字，类型是 direct、
    名字像“美国 家宽 01”的条目被报成默认节点；FlClash 的配置在订阅上、组上都写了 exclude-type，这种条目进不了组）。
    排除的是 MIHOMO_EXCLUDE_TYPES 里的四种（不分大小写）和没写类型的（开了 exclude-type 的 mihomo 直接略过它们），
    和 mihomo 一样先排除、再去重（同名的直连条目在前时，后面那个真节点仍会进组）。
    纯名字输入没有类型信息，报告只能按名字推测。
    家宽版审核第 3 轮 C06：名称不是文字的条目（YAML 里没加引号的纯数字名会读成整数）以前被 str() 转成文字算作候选，
    两个内核只认文字的名称，现在略过、单独计数，不列名字。
    家宽版审核第 4 轮 D09（2026-12-15）：不是条目（空值等）、没写名称或名称为空、重名的，以前悄悄略过不计数；现在都分开计数，
    报告里只写个数、不列原文。"""
    excluded, skipped = [], {}

    def skip(why):
        skipped[why] = skipped.get(why, 0) + 1
    if a.clash:
        with open(a.clash, encoding="utf-8") as f:
            proxies = nodeconv.load_clash_proxies(f.read())
        drop = {t.lower() for t in MIHOMO_EXCLUDE_TYPES.split("|")}
        names = []
        for p in proxies:
            if not isinstance(p, dict):
                skip("不是一个条目（空值等）")
                continue
            if p.get("name") is None:
                skip("没写名称或名称为空")
                continue
            if not isinstance(p["name"], str):
                skip("名称不是文字")
                continue
            if not p["name"].strip():
                skip("没写名称或名称为空")
                continue
            t = p.get("type")
            if not isinstance(t, str) or t.lower() in drop:
                excluded.append((p["name"], t if isinstance(t, str) else "（没写类型）"))
                continue
            names.append(p["name"])
    else:
        if a.file == "-":
            text = sys.stdin.read()
        else:
            with open(a.file, encoding="utf-8-sig") as f:
                text = f.read()
        names = [line.strip() for line in text.splitlines()]
    seen, out = set(), []
    for n in names:
        if not n:
            if a.clash:
                skip("没写名称或名称为空")
            continue            # 纯名字输入的空行不算
        if n in seen:
            skip("重名（只算第一个）")
            continue
        seen.add(n)
        out.append(n)
    return out, excluded, bool(a.clash), skipped


def excluded_report(excluded: list, skipped: dict = None) -> list:
    out = []
    skipped = skipped or {}
    if skipped.get("名称不是文字"):
        out.append(f"== 订阅里名称不是文字的条目 {skipped['名称不是文字']} 个：略过，不算进下面的统计（YAML 里没加引号的纯数字名会读成数字；"
                   "两个 mihomo 内核只认文字的名称）==")
    others = [f"{k} {v} 个" for k, v in skipped.items() if k != "名称不是文字" and v]
    if others:
        out.append("== 另外按名称略过的（只写个数，不算进下面的统计）：" + "，".join(others) + " ==")
    if not excluded:
        return out
    out += [f"== 订阅里按类型排除的条目 {len(excluded)} 个（不算进下面的统计）==",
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
    shown = regions.shown_name
    out = ["", f"== 家宽版：各地区自动换的那部分，每档几个节点（顺序 {' → '.join(n.tier_name[t] for t in tids)}）=="]
    for r in order:
        out.append(f"  {n.region_name[r]}：" + "，".join(f"{n.tier_name[t]} {count[(r, t)]}" for t in tids))
    out.append("== 分到家宽、蜂窝、星链档的节点 ==")
    if not special:
        out.append("  （没有）")
    for r, t, name in special:
        out.append(f"  {n.region_name[r]} · {n.tier_name[t]}：{shown(name)}")
    out += manual_defaults(manual, names, typed)
    out.append("说明：只看名字（--clash 输入时先按类型排除了上面列的条目）。手动层（X·手动）还收名字说不清落地的节点，"
               "排在占位后面，只有你点了才用。")
    return out


def manual_defaults(manual, names: list, typed: bool = True) -> list:
    """每个手动层没点过时选哪个（2026-12-14，借独立稿“只供手选的节点不能排第一”的检查；手动层的先后见审核第 1 轮 F01）。
    先是严筛选按档选中的（档内按订阅里的先后），再是占位，最后是说不清落地的；这里按规则源算，生成的配置是不是这个先后
    由写盘前检查（generator/verify.py）核对。
    家宽版审核第 2 轮 B01：标题以前写“没点过时用哪个”，说得太肯定。这里是按规则源推算的“排第一的候选”：
    FlClash 没点过时用排第一的（两个内核实测），Loon 也是（iPhone 2026-12-20、Mac 2026-12-23 真机），但 Loon 的普通节点
    2026-12-25 起按编号排（emit_loon.mix_by_number），排第一的是编号最小的；Stash 的手动层只写一条宽筛选，
    占位排在订阅节点前面（按文档的组装顺序），没点过时是占位，订阅节点不按档重排、按订阅里的先后。
    Quantumult X（2026-12-15）的手动层先写明占位、再写一条宽筛选，没点过时选哪个文档没写，推断是写在最前面的占位。
    typed=False（纯名字输入）时没有类型信息，订阅里直连类型的条目也会算成候选。"""
    import re
    how = ("按名字和 FlClash 的类型排除推算" if typed
           else "只按名字推测（没有类型信息：订阅里直连类型的条目 FlClash 会排除，这里仍算进来）")
    out = [f"== 家宽版：每个手动层排第一的候选（{how}）==",
           "  下面这一列按 FlClash 的写法算：FlClash 没点过时用排第一的（两个内核实测）；"
           "Loon 也用排第一的（真机上看到的），按名字筛、不按类型排除，普通节点按编号排，所以排第一的是编号最小的，可能和这里不同；"
           "Stash 的手动层按文档的组装顺序占位排在订阅节点前面，推断没点过时是占位（没在 App 上看过），订阅节点按订阅里的先后、不分档；"
           "Quantumult X 的手动层占位写在筛选前面，推断没点过时也是占位（文档没写，没在 App 上看过）"]
    for g in manual:
        strict = []
        for f in g.tiered:
            strict += [x for x in names if re.search(f.final_regex(), x) and x not in strict]
        unsure = []
        for f in g.after_placeholder:
            unsure += [x for x in names if re.search(f.final_regex(), x) and x not in strict and x not in unsure]
        first = (strict + [g.placeholder])[0]
        line = f"  {g.name}：{regions.shown_name(first)}" + ("（占位，连不上）" if first == g.placeholder else "")
        if unsure:
            line += (f"；排在占位后面、只有你点了才用的 {len(unsure)} 个：{'、'.join(regions.shown_name(x) for x in unsure[:5])}"
                     f"{' 等' if len(unsure) > 5 else ''}")
        out.append(line)
    return out


def _source_reason(e: BaseException) -> str:
    """读统一源出错时显示什么（家宽版审核第 3 轮 C07）：只给错误类型和行列。统一源的报错文字可能带上 source/local.yaml
    里自己补的词、映射，这里不显示；要看详情，运行 python3 build.py --check。"""
    import yaml
    if isinstance(e, yaml.MarkedYAMLError):
        m = e.problem_mark or e.context_mark
        where = f"（{os.path.basename(m.name)} 第 {m.line + 1} 行第 {m.column + 1} 列附近）" if m else ""
        return "source/ 里有 YAML 写错了" + where
    if isinstance(e, SourceError):
        return "统一源检查没通过（SourceError；为了不显示 source/local.yaml 里的内容，这里不显示详情）"
    return nodeconv.safe_reason(e)


def main(argv=None, root: str = ROOT) -> int:
    # 审核第 5 轮 E07：参数写错时 argparse 会把参数原样显示出来，提醒别把链接、密码写进参数
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog="只给本机的文件名（或 - 表示标准输入）；不要把订阅链接、密码写在参数里："
                                        "参数写错时，报错会把参数原样显示出来。")
    ap.add_argument("file", nargs="?", help="每行一个节点名的文本文件；- 表示标准输入")
    ap.add_argument("--clash", help="Clash / mihomo 格式的订阅文件（读入整个文件，报告只用名称和类型）")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--public", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--home", action="store_true")
    a = ap.parse_args(argv)
    safe_stdout()
    if bool(a.file) == bool(a.clash):
        ap.error("请给出一个节点名文件（或 -），或者用 --clash 指定订阅文件，二选一")
    # 家宽版审核第 2 轮 X3、第 3 轮 C07：每一步出错都只显示哪一步、错误类型和行列，不显示输入原文或异常原文
    # （YAML 报错会带出那一行的密码；统一源的报错可能带上 local.yaml 里的内容）
    try:
        names, excluded, typed, skipped = read_names(a)
    except Exception as e:   # noqa: BLE001
        print(f"读不了输入：{nodeconv.safe_reason(e)}", file=sys.stderr)
        return 2
    if not names:
        # 第 3 轮 C06：全被排除时也把排除的原因列出来（以前只说没读到）
        try:
            sys.stdout.write("".join(x + "\n" for x in excluded_report(excluded, skipped)))
            sys.stdout.flush()   # 审核第 5 轮 E07：写不出去的错在这里报，不留到退出时
        except Exception as e:   # noqa: BLE001
            print(f"输出报告时出错：{nodeconv.safe_reason(e)}", file=sys.stderr)
        print("没有读到任何能进组的节点名" + ("（上面列的条目都按类型或名称略过了）" if excluded or skipped else "") + "。",
              file=sys.stderr)
        return 2
    try:
        model = load(root, include_local=not a.public)
    except Exception as e:   # noqa: BLE001
        print(f"读不了统一源：{_source_reason(e)}", file=sys.stderr)
        return 2
    try:
        has_local = (not a.public) and os.path.exists(os.path.join(root, "source", "local.yaml"))
        lines, stats = regions.render_report(model.region_spec, names, show_all=a.all)
        lines = excluded_report(excluded, skipped) + lines
        if a.home:
            lines += home_report(model, names, typed)
        head = (f"统一源 {model.project['project']['source_version']}，"
                + ("含 source/local.yaml 的补充（对应 dist/private/ 里的配置）" if has_local else "公开版词表（对应 dist/ 里的配置）"))
        text = "\n".join([head] + lines) + "\n"
    except Exception as e:   # noqa: BLE001
        print(f"生成报告时出错：{_source_reason(e)}", file=sys.stderr)
        return 2
    try:
        sys.stdout.write(text)
        sys.stdout.flush()       # 审核第 5 轮 E07：缓冲里的内容写不出去也在这里报，不留到退出时
    except Exception as e:   # noqa: BLE001  审核第 4 轮 D09：输出失败也只报错误种类
        print(f"输出报告时出错：{nodeconv.safe_reason(e)}", file=sys.stderr)
        return 2
    if a.out:
        try:
            with open(a.out, "w", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except Exception as e:   # noqa: BLE001
            print(f"写报告文件时出错：{nodeconv.safe_reason(e)}", file=sys.stderr)
            return 2
    return 3 if stats["inconsistent"] else 0


if __name__ == "__main__":
    sys.exit(main())
