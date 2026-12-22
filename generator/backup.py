"""备用机场（2026-12-22 傍晚使用者提的：“我要两个机场全部开启导入”，两个机场的节点名规则一样，甚至完全相同）。

官方内核上试过（handoff/notes/r23_design/flclash_live/nodedns.py 的 SECOND=1）：两边都在、自动换也正常，只是同名的点不准，所以给备用机场的
节点名前面加“备用·”。各软件怎么加：
  FlClash：链接贴在扩展脚本里，内核的 additional-prefix（emit_flclash.py）；
  Loon：官方的解析器插件（3.5.0 起，#!type=parser），在备用机场那条订阅上选它；
  Quantumult X：官方的 resource_parser_url，只改标签以“备用”开头的订阅；和 Loon 用同一个脚本（backup_parser.js）；
  Stash：官方没有改名的办法（远程代理集只有 filter）。备用机场用覆写接进来，链接在“参数”里填；组里先主机场后备用机场（文档“策略组”的组装
    顺序：配置里的节点在前，远程代理集在后），自动换照样先主后备；同名的手动点会用哪个，官方没写，要在设备上看。"""
from __future__ import annotations

import os

import yaml

from .model import Model

NAME = "备用机场"
PREFIX = "备用·"
PARSER_REL = "backup/backup-parser.js"
PLUGIN_REL = "backup/backup-loon.plugin"
STASH_REL = "backup/backup-stash.stoverride"
STASH_ARG = "backup_url"
HERE = os.path.dirname(os.path.abspath(__file__))


def parser_url(m: Model) -> str:
    return m.strict["publish_base"] + PARSER_REL


def _made(m: Model, mark: str) -> str:
    return f"{mark} 统一源版本 {m.project['project']['source_version']}；由统一源生成，请勿手工修改。"


def parser(m: Model) -> str:
    with open(os.path.join(HERE, "backup_parser.js"), encoding="utf-8") as f:
        code = f.read()
    return "\n".join([
        f"// {NAME}加前缀（Loon、Quantumult X 共用的解析器）。", _made(m, "//"),
        f"// 两个机场的节点名一样时分不清谁是谁：给备用机场的每个节点名前面加上“{PREFIX}”，别的一个字都不改。",
        "// 不联网、不保存、不往外发任何东西；不含订阅、节点。",
        "// Loon：装同一目录的 backup-loon.plugin，再给备用机场那条订阅选上它。",
        f"// Quantumult X：在配置文件的 [general] 里加一行 resource_parser_url={parser_url(m)}，",
        f"//   备用机场的订阅标签写“{NAME}”、打开资源解析器（opt-parser=true）；标签不是“备用”开头的订阅原样不动。",
        code])


def loon_plugin(m: Model) -> str:
    """不写 #!loon_version（最低版本）：Mac 版另有一套版本号（第三轮真机是 0.6.0），写 3.5.0 可能在 Mac 上装不了；版本要求写在说明里。"""
    return "\n".join([
        f"#!name={NAME}加前缀",
        f"#!desc=两个机场的节点名一样时，给备用机场的节点名前面加“{PREFIX}”。只在备用机场那条订阅上选它，主机场的不要选。要 Loon 3.5.0 起。",
        "#!type=parser",
        _made(m, "#"),
        "",
        "[Script]",
        f"generic script-path={parser_url(m)},tag={NAME}加前缀,timeout=30",
        ""])


def stash_override(m: Model) -> str:
    head = {
        "name": f"统一源：{NAME}",
        "desc": "有两个机场、想同时开的才装。主机场照常导入、盖上家宽版或简易版的覆写；这份在“参数”里填备用机场的订阅链接。",
        "arguments-version": 1,
        "arguments": {STASH_ARG: {
            "type": "input", "title": "备用机场的订阅链接",
            "description": "机场给的订阅链接（Clash / Stash 格式）。只存在这台设备上，分享这个覆写时不会带出去。", "required": True}},
    }
    return "\n".join([
        _made(m, "#"),
        "# 每个组里先是主机场的节点，后面接备用机场的：主机场这个地区的都挂了，才用备用机场同一个地区的。",
        "# 没有验证：两个机场的节点名完全一样时，手动点选用的是哪一个（Stash 不能改名）；备用机场的节点域名用主机场配置里的 DNS 查，查不查得到。",
        "",
        yaml.safe_dump(head, allow_unicode=True, sort_keys=False, width=10**6).rstrip(),
        "proxy-providers:",
        f"  {NAME}:",
        f"    url: '${{args.{STASH_ARG}}}'",
        "    interval: 86400",
        f"    benchmark-url: {m.hc['url_http']}",
        f"    benchmark-timeout: {m.hc['timeout_ms'] // 1000}",
        ""])
