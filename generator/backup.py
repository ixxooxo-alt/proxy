"""两个机场同时开（2026-12-22 傍晚使用者提的：“我要两个机场全部开启导入”；当晚又定：“机场的节点后面可以再加上机场名字的后缀……由我手工
添加两个机场的后缀”）。两个机场的节点名规则一样，甚至完全相同：官方内核上试过（handoff/notes/r23_design/flclash_live/nodedns.py 的
SECOND=1），两边都在、自动换也正常，只是同名的点不准。所以每个机场起个短名字，由使用者填，加在节点名后面（“台湾 05 家宽·A”）：
  FlClash：名字、备用机场的链接都填在扩展脚本开头（emit_flclash.py）；主机场的由脚本加，备用机场的由内核加（additional-suffix）；
  Loon：官方的解析器插件（3.5.0 起，#!type=parser），名字填在插件的参数里；两个机场各装一个插件，再给各自的订阅选上。
    2026-12-26 起顺便把机场自己给节点写的别名和 DNS 补上：Loon 从订阅里只读节点，备用机场的 18–27 个因此连不上（韩国 5 个全在内）；
    同一天起，机场发的是 Clash 格式时换成 Loon、Quantumult X 自己的写法：它们读不了 Clash 格式，以前导入 0 个节点；
  Quantumult X：官方的 resource_parser_url，名字就是订阅的标签（$resource.tag）；和 Loon 用同一个脚本（backup_parser.js）；
  Stash：官方没有改节点名的办法。备用机场的订阅由覆写里的小脚本接过来改名（stash_rename.js；emit_stash.build_on_airport 的 two，单独的
    两份覆写），名字填在覆写的参数里；主机场的写在它自己的配置里，改不了，不加。
名字里不能带地区名、“家宽”这类字：节点是按名字分组的。“·A”“·奶昔”这类后缀不改变分组（tests/test_backup.py 拿两千多个名字比过）。"""
from __future__ import annotations

import os

from .model import Model

NAME = "备用机场"
PARSER_REL = "backup/backup-parser.js"
PLUGIN_RELS = {"一": "backup/backup-loon-1.plugin", "二": "backup/backup-loon-2.plugin"}
HERE = os.path.dirname(os.path.abspath(__file__))


def clash_js(*names: str) -> str:
    """clash_text.js 里的这几个函数（连同上面的说明）。几份产物都要读 Clash 格式的订阅，只写一遍。"""
    with open(os.path.join(HERE, "clash_text.js"), encoding="utf-8") as f:
        blocks = f.read().rstrip("\n").split("\n\n")
    return "\n\n".join(next(b for b in blocks if f"\nfunction {name}(" in b) for name in names)


def parser_url(m: Model) -> str:
    return m.strict["publish_base"] + PARSER_REL


def _made(m: Model, mark: str) -> str:
    return f"{mark} 统一源版本 {m.project['project']['source_version']}；由统一源生成，请勿手工修改。"


def parser(m: Model) -> str:
    with open(os.path.join(HERE, "backup_parser.js"), encoding="utf-8") as f:
        code = f.read()
    return "\n".join([
        "// 节点名后面加上机场的名字（Loon、Quantumult X 共用的解析器）。", _made(m, "//"),
        "// 两个机场的节点名一样时分不清谁是谁：把你填的名字加在后面，“台湾 05 家宽”变成“台湾 05 家宽·A”，别的一个字都不改；没填就不加。",
        "// 有的机场有时发的是 Clash 格式，这两个 App 读不了（一个节点都没有）：换成它们自己的写法。写不出来的节点不带，少了什么写在末尾的注释里。",
        "// 名字里别带地区名、“家宽”这类字（例如“香港云”）：节点是按名字分组的，会分错。",
        "// Loon 从订阅里只读节点：机场自己给节点写的别名、DNS 也在这里补上。为这个会把同一个订阅链接再下载一次，抄到的在这台设备上留一份；",
        "// 除了你的机场，不联系任何人。不含订阅、节点。",
        "// Loon：装同一目录的 backup-loon-1.plugin、backup-loon-2.plugin，用法写在它们的说明里。只有一个机场、发的是 Clash 格式的，也装一个，名字空着。",
        "// Quantumult X：配置里已经写好（[general] 的 resource_parser_url），备用机场那条订阅的标签就是加上去的名字。主机场那条不经过它；",
        "//   主机场发的是 Clash 格式、一个节点都没有时，把那条的 opt-parser 改成 true，它的节点名后面也会加上标签。",
        code, clash_js("splitNodes", "readNode", "section", "hostsIn", "forNodes", "serversFor", "serversAt"), ""])


def loon_plugin(m: Model, which: str) -> str:
    """两份只差“一”“二”：Loon 按地址认插件，同一个地址只能装一个、只有一份参数。写法照官方的解析器插件示例（Plugin_Loon_Parser_Example.plx）。
    不写 #!loon_version（最低版本）：Mac 版另有一套版本号（第三轮真机是 0.6.0），写 3.5.0 可能在 Mac 上装不了；版本要求写在说明里。"""
    return "\n".join([
        f"#!name=机场{which}的名字",
        f"#!desc=两个机场同时开时用：在参数里填机场{which}的名字，再给机场{which}的订阅选上这个解析器，节点名后面就会加上它；"
        "机场自己给节点写的别名和 DNS 也会一起补上（要 Loon 3.5.2 起）。机场发来的是 Clash 格式、Loon 里一个节点都没有时也用它：会换成 Loon 的写法，"
        "只有一个机场的话名字可以空着。要 Loon 3.5.0 起。",
        "#!type=parser",
        _made(m, "#"),
        "",
        "[Argument]",
        "name = input,\"\",tag=机场名字,desc=例如填 A：“台湾 05 家宽”变成“台湾 05 家宽·A”。别带地区名、“家宽”这类字；空着就不加",
        "",
        "[Script]",
        f"generic script-path={parser_url(m)},tag=机场{which}的名字,timeout=30,argument=[{{name}}]",
        ""])
