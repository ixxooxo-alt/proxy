#!/usr/bin/env python3
"""从统一源生成五个客户端的配置（mihomo、sing-box、Loon、Quantumult X，2026-10-13 起还有 Stash）。
2026-10-21 起每个客户端另有简易版（文件名带 -simple，说明见 docs/10），和完整版并存；2026-12-13 起另有家宽版（-jiakuan，docs/11）。
2026-12-22 起 FlClash 用扩展脚本（dist/flclash/）：机场的订阅直接导入，再挂上脚本（generator/emit_flclash.py）。

用法：
  python3 build.py                         生成公开产物到 dist/（订阅为占位符，可分享）
  python3 build.py --loon-source-order     Loon 家宽、简易版地区手动列表按来源整批排列，完整版不变
  python3 build.py --check                 只检查 dist/ 是否与统一源一致（含 manifest.json，不写文件）
  python3 build.py --sub-url URL [...]     额外生成已填好订阅的私密产物到 dist/private/（勿分享）
  python3 build.py --singbox-nodes 订阅.yaml      把 Clash/mihomo 格式订阅转换成 sing-box 节点，写入 dist/private/
                                                  （同时写出 节点分组报告.txt：每个节点按名称进了哪个地区组）
  python3 build.py --singbox-sub-url URL          同上，直接在本机下载订阅（UA: clash.meta）
                                                  （--singbox-nodes 和 --singbox-sub-url 只能给一个）
订阅链接也可以放在环境变量 SUB_URLS（多个用英文逗号分隔），避免留在命令历史里。
--sub-url 和 --singbox-sub-url 写成 -（一个减号）时，链接不写在命令里，运行以后再粘贴：在终端里运行时输入不显示；
不是终端时（例如用管道交给它）从标准输入逐行读，两个都写 - 时先读 --sub-url 的、再读 --singbox-sub-url 的。
链接写在命令里时，本机别的程序在它运行期间能从进程列表里看到（第 32 轮 R05）。

source/local.yaml（个人覆盖：固定节点、已验证解锁节点、公司内网等）只进入 dist/private/，公开产物始终不含它。

生成是“全部成功才替换”：先在内存里生成全部公开和私密文件并做结构检查，任何一步失败都不改动现有产物；
写入时先写临时文件，全部写好再逐个替换，替换中途出错会把已替换的文件恢复成旧版本。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from generator import backup, emit_flclash, emit_loon, emit_mihomo, emit_qx, emit_singbox, emit_stash, home, nodes as nodeconv, regions, strict, verify  # noqa: E402
from generator.audit import render_audit  # noqa: E402
from generator.model import SourceError, build_plan, load  # noqa: E402
from generator.util import sha256_text  # noqa: E402

GENERATOR_VERSION = "1.38.0"

PUBLIC_OUTPUTS = {
    "mihomo/mihomo-profile.yaml": lambda m, p: emit_mihomo.build(m, p, "profile"),
    "mihomo/mihomo-core.yaml": lambda m, p: emit_mihomo.build(m, p, "core"),
    "sing-box/sing-box-1.14.json": lambda m, p: emit_singbox.build(m, p, "1.14"),
    "sing-box/sing-box-1.12.json": lambda m, p: emit_singbox.build(m, p, "1.12"),
    "loon/loon.conf": lambda m, p: emit_loon.build(m, p),
    "quantumultx/quantumultx.conf": lambda m, p: emit_qx.build(m, p),
    # 严格版（2026-10-06）：Loon / Quantumult X 各多一份，连同它们引用的自有远程规则文件。说明见 generator/strict.py
    "loon/loon-strict.conf": lambda m, p: emit_loon.build(m, p, strict=True),
    "quantumultx/quantumultx-strict.conf": lambda m, p: emit_qx.build(m, p, strict=True),
    # Stash（2026-10-13，r16）：标准版和严格版，都只引用上游数据（GEOSITE、blackmatrix7），不另生成规则文件。说明见 generator/emit_stash.py
    "stash/stash.yaml": lambda m, p: emit_stash.build(m, p),
    "stash/stash-strict.yaml": lambda m, p: emit_stash.build(m, p, strict=True),
    # 简易版（2026-10-21，docs/10）：每个地区一个组、里面直接是节点，自己选，不自动换。和完整版并存，文件名带 -simple；
    # 规则、DNS 和对应的完整版相同（mihomo、sing-box 的境外 DNS 和规则下载另走内部的“境外DNS”组）。
    # 严格版引用的自有规则文件和完整版的严格版共用下面那几个，不另生成
    "mihomo/mihomo-simple-profile.yaml": lambda m, p: emit_mihomo.build(m, p, "profile", simple=True),
    "mihomo/mihomo-simple-core.yaml": lambda m, p: emit_mihomo.build(m, p, "core", simple=True),
    "sing-box/sing-box-simple-1.14.json": lambda m, p: emit_singbox.build(m, p, "1.14", simple=True),
    "sing-box/sing-box-simple-1.12.json": lambda m, p: emit_singbox.build(m, p, "1.12", simple=True),
    "loon/loon-simple.conf": lambda m, p: emit_loon.build(m, p, simple=True),
    "loon/loon-simple-strict.conf": lambda m, p: emit_loon.build(m, p, strict=True, simple=True),
    "quantumultx/quantumultx-simple.conf": lambda m, p: emit_qx.build(m, p, simple=True),
    "quantumultx/quantumultx-simple-strict.conf": lambda m, p: emit_qx.build(m, p, strict=True, simple=True),
    "stash/stash-simple.yaml": lambda m, p: emit_stash.build(m, p, simple=True),
    "stash/stash-simple-strict.yaml": lambda m, p: emit_stash.build(m, p, strict=True, simple=True),
    # Stash 简易版换订阅用的覆写（2026-12-13 使用者定的）：不含订阅，订阅在 App 的“参数”表单里填。说明见 emit_stash.build_sub_override
    "stash/stash-simple-subscription.stoverride": lambda m, p: emit_stash.build_sub_override(m),
    # 盖在机场配置上的覆写（2026-12-22）：机场的配置照常导入，机场给节点用的 DNS 原样留着。说明见 emit_stash.build_on_airport
    "stash/stash-jiakuan.stoverride": lambda m, p: emit_stash.build_on_airport(*home.derived(m), home=True),
    "stash/stash-simple.stoverride": lambda m, p: emit_stash.build_on_airport(m, p),
    # 同上，两个机场同时开的用（2026-12-22 晚）：备用机场的链接、名字在 App 的“参数”里填
    "stash/stash-jiakuan-2.stoverride": lambda m, p: emit_stash.build_on_airport(*home.derived(m), home=True, two=True),
    "stash/stash-simple-2.stoverride": lambda m, p: emit_stash.build_on_airport(m, p, two=True),
    # 家宽版（2026-12-13，generator/home.py、source/home.yaml）：全新的一版，和简易版并存，文件名带 -jiakuan；
    # 规则、DNS 和简易版相同（Copilot 的规则改交给“其他 AI”），只有策略组不同。按 Loon、Stash、FlClash、Quantumult X、sing-box 的顺序做
    "loon/loon-jiakuan.conf": lambda m, p: emit_loon.build(*home.derived(m), home=True),
    "stash/stash-jiakuan.yaml": lambda m, p: emit_stash.build(*home.derived(m), home=True),
    # FlClash 用的只出客户端托管版（profile）：使用者用的三个 App 里只有 FlClash 读 mihomo 配置
    "mihomo/mihomo-jiakuan-profile.yaml": lambda m, p: emit_mihomo.build(*home.derived(m), "profile", home=True),
    # Quantumult X（2026-12-15，总框架第五节 4）：照 Stash 每档一个组；组里放组、写明的成员和筛选混写都没在 App 上看过（docs/09）
    "quantumultx/quantumultx-jiakuan.conf": lambda m, p: emit_qx.build(*home.derived(m), home=True),
    # FlClash 的扩展脚本（2026-12-22，0.9.7 起）：规则、组、DNS 和上面同一版的 mihomo-*-profile.yaml 相同，机场给节点用的 DNS 原样留着
    "flclash/flclash-jiakuan.js": lambda m, p: emit_flclash.build(*home.derived(m), home=True),
    "flclash/flclash-simple.js": lambda m, p: emit_flclash.build(m, p),
    "flclash/" + emit_flclash.FILL_PAGE: lambda m, p: emit_flclash.fill_page(),     # 两个机场同时开的，用它填脚本开头那几行、换新版
    # 两个机场同时开（2026-12-22 傍晚使用者提的）：Loon、Quantumult X 给节点名加后缀用的，家宽版、简易版共用。说明见 generator/backup.py
    backup.PARSER_REL: lambda m, p: backup.parser(m),
    **{rel: lambda m, p, which=which: backup.loon_plugin(m, which) for which, rel in backup.PLUGIN_RELS.items()},
    strict.LOON_CN_REL: strict.loon_cn_list,
    strict.QX_CN_REL: strict.qx_cn_list,
    strict.QX_MAX_REL: strict.qx_max_list,
    strict.QX_FALLBACK_REL: strict.qx_fallback_list,
}
PRIVATE_NOTE = "本目录包含你的订阅链接、节点凭据或个人覆盖（local.yaml），只用于导入自己的设备，不要上传、提交或发给别人。\n"


def render_public(model, plan, root: str = ROOT, *, source_order: bool = False) -> dict:
    outputs = PUBLIC_OUTPUTS.copy()
    if source_order:
        outputs.update({
            "loon/loon-jiakuan.conf": lambda m, p: emit_loon.build(*home.derived(m), home=True, source_order=True),
            "loon/loon-simple.conf": lambda m, p: emit_loon.build(m, p, simple=True, source_order=True),
            "loon/loon-simple-strict.conf": lambda m, p: emit_loon.build(m, p, simple=True, strict=True, source_order=True),
        })
    files = {path: fn(model, plan) for path, fn in outputs.items()}
    manifest = {
        "generator_version": GENERATOR_VERSION,
        "source_version": model.project["project"]["source_version"],
        "simple_version": str(model.simple["version"]),      # 简易版策略组写法的版本（2026-10-21 起）
        "home_version": str(model.home["version"]),          # 家宽版策略组写法的版本（2026-12-13 起）
        "docs_checked": str(model.project["project"]["docs_checked"]),
        "source_sha256": source_digest(root),
        "rule_counts": {
            "lan_and_system": len(plan.lan),
            "ad_exceptions": len(plan.exceptions),
            "ads_local": len(plan.ads_local),
            "product": len(plan.product),
            "service_ip": len(plan.service_ip),
            # 部分服务只写进某些客户端（例如国内常用网站不写进 Loon / QX，原因见 docs/06）
            "product_by_client": {f: len(plan.product_for(f)) for f in ("mihomo", "singbox", "loon", "quantumultx", "stash")},
            # 严格版多出的一段：要真实地址的名单里补的固定直连规则；自有国内域名清单各端实际写出的条数
            "strict_real_ip_direct": len(plan.real_ip_direct),
            "strict_cn_domains": {f: len(strict.cn_entries(model, plan, f)[0]) + len(strict.cn_entries(model, plan, f)[1])
                                  for f in ("loon", "quantumultx")},
            # Quantumult X 严格版的上游大清单副本实际写出的条数（2026-10-07 起）
            "strict_qx_max_domains": len(strict.max_entries(model, plan)[0]) + len(strict.max_entries(model, plan)[1]),
        },
        "outputs": {path: sha256_text(text) for path, text in sorted(files.items())},
        "targets": model.project["targets"],
    }
    files["manifest.json"] = json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
    return files


def _source_files(root: str = ROOT) -> list:
    """统一源 + 生成器 + 本文件，返回按相对路径排序的 [(相对路径, 内容)]。不含 source/local.yaml（个人覆盖）。
    路径统一用 “/”，读文件时换行统一为 LF，所以同一份源在 Windows、macOS、Linux 上得到相同的摘要。
    source/data/ 下的 .txt 是数据文件（严格版的国内域名清单与它的许可全文），generator/ 下的 .js 是 FlClash 脚本里做事的部分，同样算在内。"""
    parts = []
    for base in ("source", "generator"):
        for dirpath, _, names in os.walk(os.path.join(root, base)):
            for n in names:
                if n.endswith((".yaml", ".py", ".txt", ".js")) and not (base == "source" and n == "local.yaml"):
                    fp = os.path.join(dirpath, n)
                    rel = os.path.relpath(fp, root).replace(os.sep, "/")
                    with open(fp, encoding="utf-8") as f:       # 文本模式读取会把 CRLF 转成 LF
                        parts.append((rel, f.read()))
    with open(os.path.abspath(__file__), encoding="utf-8") as f:   # 生成流程与 manifest 也由本文件决定（审核 F10）
        parts.append(("build.py", f.read()))
    return sorted(parts)


def source_digest(root: str = ROOT) -> str:
    return sha256_text("\n".join(rel + "\n" + text for rel, text in _source_files(root)))


def display_path(path: str, root: str = ROOT) -> str:
    """尽量显示相对项目根目录的路径；Windows 上跨盘符时 relpath 会报错，退回绝对路径。"""
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return os.path.abspath(path)


def same_path(a: str, b: str) -> bool:
    return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))


def _private_dir_ready(pdir: str) -> None:
    """私密目录只给自己（GPT 审核 r22 第二份送审稿 A08）：POSIX 上新建时是 0700，已有的去掉同组和其他人的权限。
    以前跟着调用者的 umask，常见是 0755 / 0644，同一台机器上的其他账户能读到带订阅的配置。
    Windows 的 os.chmod 只管只读标志，权限靠用户目录本身的 ACL（docs/01 说明）。"""
    os.makedirs(pdir, mode=0o700, exist_ok=True)
    if os.name != "nt":
        os.chmod(pdir, os.stat(pdir).st_mode & 0o700)


def _tighten_private(pdir: str) -> None:
    """每次生成都把私密目录和里面已有的文件收紧到只给自己（POSIX）：以前只在这一次要写私密产物时才收紧，
    只重新生成公开产物时，旧版本留下的 0755 / 0644 私密文件一直没人管（第 28 轮审核第二部分）。"""
    if os.name == "nt" or not os.path.isdir(pdir) or os.path.islink(pdir):
        return
    failed = []
    for path, mask in [(pdir, 0o700)] + [(os.path.join(dp, n), 0o700 if n in dns else 0o600)
                                         for dp, dns, fns in os.walk(pdir) for n in dns + fns]:
        try:
            if not os.path.islink(path):
                os.chmod(path, os.stat(path).st_mode & mask)
        except OSError:
            failed.append(display_path(path, os.path.dirname(os.path.abspath(__file__))))
    if failed:
        print(f"注意：这些私密文件的权限没能收紧（不是你的文件、或者只读的文件系统），同一台机器上的其他账户可能读得到：{'、'.join(failed)}",
              file=sys.stderr)


def _safe_reason(e: BaseException) -> str:
    """出错时显示什么：只给位置、类型这类信息（第 28 轮审核第一部分第 3 条）。2026-12-14 挪到 generator/nodes.py，
    节点名工具（tools/check_node_names.py）也用它（家宽版审核第 2 轮 X3）。"""
    return nodeconv.safe_reason(e)


def write_all(writes: dict, private_dir: str | None = None) -> None:
    """writes：{绝对路径: 内容}。全部成功才生效（审核 F07）：
    1. 每个文件先写到同目录的临时文件；任何一个写失败，删掉全部临时文件，原文件一个不动。
    2. 全部写好后逐个替换，替换前把旧文件改名备份；中途出错就把已替换的恢复成备份、删掉新增的文件。
    3. 全部替换成功后删除备份。
    进程被强行终止或断电时仍可能留下 .bak / .new 文件，可以手动恢复或删除。
    private_dir 下面的文件（含临时文件、备份）在 POSIX 上建成 0600：已有的文件比这还严，就照它的（A08）。"""
    tag = f"{os.getpid()}"
    staged = []
    private_root = os.path.abspath(private_dir) + os.sep if private_dir else None
    try:
        for path, text in writes.items():
            secret = private_root is not None and os.path.abspath(path).startswith(private_root)
            if secret:
                _private_dir_ready(private_dir)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = f"{path}.new-{tag}"
            staged.append((path, tmp))     # 先登记再写：写到一半出错（例如磁盘写满）时这个半成品也会被删掉（全项目复核 F09）
            mode = 0o666
            if secret:
                mode = 0o600 & (os.stat(path).st_mode if os.path.exists(path) else 0o600)
            with open(tmp, "w", encoding="utf-8", newline="\n", opener=lambda p, fl, m=mode: os.open(p, fl, m)) as f:
                if secret and os.name != "nt":
                    os.fchmod(f.fileno(), mode)          # 不受 umask 影响
                f.write(text)
    except Exception:
        for _, tmp in staged:
            if os.path.exists(tmp):
                os.remove(tmp)
        raise
    done = []      # (path, backup 或 None)
    try:
        for path, tmp in staged:
            backup = None
            if os.path.exists(path):
                backup = f"{path}.bak-{tag}"
                os.replace(path, backup)
            done.append((path, backup))
            os.replace(tmp, path)
    except Exception:
        for path, backup in reversed(done):
            if backup:
                os.replace(backup, path)
            elif os.path.exists(path):
                os.remove(path)
        for _, tmp in staged:
            if os.path.exists(tmp):
                os.remove(tmp)
        raise
    for _, backup in done:
        if backup and os.path.exists(backup):
            os.remove(backup)


def _stale_private(out: str) -> str:
    """生成失败时提醒：私密目录里以前生成的文件还在、没有更新（GPT 审核 r22 第二份送审稿 A02：以前只说“未改动”，
    使用者可能继续导入旧的配置，以为是这一次的）。"""
    pdir = os.path.join(out, "private")
    try:
        old = sorted(f for f in os.listdir(pdir) if not f.startswith("."))
    except OSError:
        return ""
    if not old:
        return ""
    return (f"注意：{display_path(pdir)} 里的 {len(old)} 个文件还是以前生成的，这一次没有更新，"
            "不要当成这一次的结果导入；改好问题再生成一次")


def _not_refreshed(pdir: str, produced: set) -> dict:
    """私密目录里不是这一次生成的文件（全项目复核 F08）。例如上次带节点生成的 sing-box 配置，这次没给节点就不会重新生成；
    以前它们照旧留在目录里、却不在新的清单里，容易被当成这一次的。不删（可能是你自己放的），返回 {文件名: 摘要、修改时间、来源}，
    写进私密产物的 manifest.json，终端也提示。来源按上一次的私密清单判断。"""
    if not os.path.isdir(pdir):
        return {}
    try:
        with open(os.path.join(pdir, "manifest.json"), encoding="utf-8") as f:
            old = json.load(f)
    except (OSError, ValueError):
        old = {}
    old = old if isinstance(old, dict) else {}
    old_out = old.get("outputs") if isinstance(old.get("outputs"), dict) else {}
    old_stale = old.get("not_refreshed") if isinstance(old.get("not_refreshed"), dict) else {}
    out = {}
    for n in sorted(os.listdir(pdir)):
        fp = os.path.join(pdir, n)
        if n in produced or not os.path.isfile(fp):
            continue
        with open(fp, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        prev = old_stale.get(n) if isinstance(old_stale.get(n), dict) else {}
        if n in ("manifest.json", "请勿分享.txt"):
            origin = "上一次生成私密产物时写的（这一次没有生成私密产物）"
        elif old_out.get(n) == sha:
            origin = (f"以前生成的（当时的统一源 {old.get('source_version')}、生成器 {old.get('generator_version')}），"
                      "这一次没有重新生成")
        elif prev.get("sha256") == sha and prev.get("origin"):
            origin = prev["origin"]          # 上一次就没有重新生成、也没改过：来源照上一次清单里记的
        elif n in old_out or prev:
            origin = "上一次的私密清单里有它，之后又被改过"
        elif ".new-" in n or ".bak-" in n:
            origin = "以前生成时中断留下的临时文件，可以删掉"
        else:
            origin = "不在上一次的私密清单里：更早生成的，或者你自己放的"
        out[n] = {"sha256": sha, "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(fp))),
                  "origin": origin}
    return out


def _private_manifest(public_manifest: str, private: dict, root: str, not_refreshed: dict) -> str:
    local_path = os.path.join(root, "source", "local.yaml")
    local_sha = None
    if os.path.exists(local_path):
        with open(local_path, "rb") as f:
            local_sha = hashlib.sha256(f.read()).hexdigest()
    pub = json.loads(public_manifest)
    return json.dumps({
        "generator_version": pub["generator_version"],
        "source_version": pub["source_version"],
        "simple_version": pub["simple_version"],
        "home_version": pub["home_version"],
        "source_sha256": pub["source_sha256"],
        "local_yaml_sha256": local_sha,
        "outputs": {k: sha256_text(v) for k, v in sorted(private.items())},
        # 私密目录里还在、但不是这一次生成的文件（全项目复核 F08，见 _not_refreshed）：照旧留着、不删，这里列出来、终端也提示
        "not_refreshed": not_refreshed,
    }, ensure_ascii=False, indent=2) + "\n"


class EchoUnavailable(Exception):
    """终端关不掉回显：不读订阅链接。"""


def _read_hidden(prompt: str) -> str:
    """读一行订阅链接：终端里用 getpass（输入不显示），不是终端时从标准输入读一行。读不到时抛 EOFError。"""
    if sys.stdin is not None and sys.stdin.isatty():
        import getpass
        import warnings
        # 第 33 轮 F11：getpass 关不掉回显时（有的终端、IDE 里的控制台）会先警告、再照常读——粘贴的链接就显示在屏幕上了。
        # 把那个警告当成错误：不读，让调用处提示换个终端（Python 文档 getpass：“If echo free input is unavailable…”）
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                return getpass.getpass(prompt)
            except getpass.GetPassWarning:
                raise EchoUnavailable() from None
    line = sys.stdin.readline() if sys.stdin is not None else ""
    if not line:
        raise EOFError
    return line.rstrip("\r\n")


def main(argv=None, root: str = ROOT) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--loon-source-order", action="store_true", help="Loon 六个地区的手动列表按订阅顺序排列")
    ap.add_argument("--sub-url", action="append", default=[])
    ap.add_argument("--singbox-nodes")
    ap.add_argument("--singbox-sub-url")
    ap.add_argument("--out", default=os.path.join(root, "dist"))
    a = ap.parse_args(argv)

    # ---------- 1. 公开模型（不含 local.yaml） ----------
    try:
        model = load(root, include_local=False)
        plan = build_plan(model)
    except SourceError as e:
        print(e, file=sys.stderr)
        print("统一源有错误，未改动任何产物。", file=sys.stderr)
        return 2
    files = render_public(model, plan, root, source_order=a.loon_source_order)

    if a.check:
        drift = []
        for rel, text in files.items():          # 含 manifest.json（审核 F10：以前跳过了它）
            path = os.path.join(a.out, rel)
            if not os.path.exists(path):
                drift.append(rel + "（缺失）")
                continue
            with open(path, encoding="utf-8") as f:
                if f.read() != text:
                    drift.append(rel)
        if drift:
            print("以下产物与统一源不一致，需要重新生成：\n  " + "\n  ".join(drift))
            return 1
        print("产物与统一源一致（含 manifest.json）。")
        return 0

    # ---------- 2. 私密产物（订阅、节点、local.yaml），全部在内存里生成 ----------
    # 写成 - 的链接：运行以后再读，不出现在进程列表、命令历史里（第 32 轮 R05）。读到的内容不显示
    if a.sub_url and os.environ.get("SUB_URLS", "").strip():
        # 第 33 轮 F11：以前环境变量里的订阅和 --sub-url 给的悄悄合在一起（环境变量可能是很久以前 export 的、别的机场的）。
        # 不显示两边的内容，只说来源
        print("环境变量 SUB_URLS 里有订阅链接，这次又用 --sub-url 给了订阅：只能用一种，没有合并。没有联网，未改动任何产物。"
              "用 --sub-url 的话先清掉环境变量（macOS / Linux：unset SUB_URLS；PowerShell：Remove-Item Env:SUB_URLS）。",
              file=sys.stderr)
        return 2
    if "-" in a.sub_url or a.singbox_sub_url == "-":
        if a.singbox_nodes is not None and a.singbox_sub_url is not None:
            pass        # 下面报“只能给一个”，不必先读
        else:
            try:
                if "-" in a.sub_url:
                    got = _read_hidden("粘贴订阅链接（几个用英文逗号分开；输入不显示，粘贴完按回车）：")
                    a.sub_url = [u for u in a.sub_url if u != "-"] + [u.strip() for u in got.split(",") if u.strip()]
                    if not got.strip():
                        raise ValueError("--sub-url -")
                if a.singbox_sub_url == "-":
                    a.singbox_sub_url = _read_hidden("粘贴一个订阅链接给 SFA（输入不显示，粘贴完按回车）：").strip()
                    if not a.singbox_sub_url:
                        raise ValueError("--singbox-sub-url -")
            except EchoUnavailable:
                print("这个终端关不掉输入回显，粘贴的订阅链接会显示在屏幕上，所以没有读取。没有联网，未改动任何产物。"
                      "请换系统自带的终端（macOS 的“终端”、Windows 的 PowerShell）再运行。", file=sys.stderr)
                return 2
            except (EOFError, KeyboardInterrupt, ValueError) as e:
                which = str(e) if isinstance(e, ValueError) else "写成 - 的订阅链接"
                print(f"{which}：没有读到订阅链接。没有联网，未改动任何产物。", file=sys.stderr)
                return 2
    if a.singbox_nodes is not None and a.singbox_sub_url is not None:
        # 两个都是 sing-box 节点的来源，只能用一个。以前悄悄只用节点文件、不管链接（2026-12-08，对比另一个 AI 的重写版时发现）。
        # 不显示链接（第 28 轮审核第一部分第 2 条）
        print("--singbox-nodes（节点文件）和 --singbox-sub-url（订阅链接）只能给一个，这次两个都给了。没有联网，未改动任何产物。",
              file=sys.stderr)
        return 2
    if a.singbox_sub_url is not None:
        why = nodeconv.single_url_problem(a.singbox_sub_url)
        if why:       # 联网以前就拒绝，也不显示链接（第 28 轮审核第一部分第 2 条）
            print(f"--singbox-sub-url 只能给一个 Clash / mihomo 格式的订阅链接，这次给的{why}。"
                  "有几个机场时挑一个单独粘贴（README.zh-CN.md“在自己电脑上生成带订阅的版本”）。没有联网，未改动任何产物。",
                  file=sys.stderr)
            return 2
    private = {}
    has_local = os.path.exists(os.path.join(root, "source", "local.yaml"))
    sub_urls = [u for u in a.sub_url if u]
    sub_urls += [u.strip() for u in os.environ.get("SUB_URLS", "").split(",") if u.strip()]
    try:
        pmodel, pplan = model, plan
        if has_local:
            pmodel = load(root, include_local=True)
            pplan = build_plan(pmodel)
        if sub_urls or has_local:
            subs = sub_urls or None
            private["mihomo-profile.yaml"] = emit_mihomo.build(pmodel, pplan, "profile", subs)
            private["mihomo-core.yaml"] = emit_mihomo.build(pmodel, pplan, "core", subs)
            private["loon.conf"] = emit_loon.build(pmodel, pplan, subs)
            private["quantumultx.conf"] = emit_qx.build(pmodel, pplan, subs)
            # 严格版也各出一份带订阅的；它们引用的自有远程规则文件是公开产物里那几个（按 strict.publish_base 的地址）
            private["loon-strict.conf"] = emit_loon.build(pmodel, pplan, subs, strict=True)
            private["quantumultx-strict.conf"] = emit_qx.build(pmodel, pplan, subs, strict=True)
            private["stash.yaml"] = emit_stash.build(pmodel, pplan, subs)
            private["stash-strict.yaml"] = emit_stash.build(pmodel, pplan, subs, strict=True)
            # 简易版（2026-10-21）也各出一份带订阅的
            private["mihomo-simple-profile.yaml"] = emit_mihomo.build(pmodel, pplan, "profile", subs, simple=True)
            private["mihomo-simple-core.yaml"] = emit_mihomo.build(pmodel, pplan, "core", subs, simple=True)
            private["loon-simple.conf"] = emit_loon.build(pmodel, pplan, subs, simple=True, source_order=a.loon_source_order)
            private["loon-simple-strict.conf"] = emit_loon.build(pmodel, pplan, subs, strict=True, simple=True, source_order=a.loon_source_order)
            private["quantumultx-simple.conf"] = emit_qx.build(pmodel, pplan, subs, simple=True)
            private["quantumultx-simple-strict.conf"] = emit_qx.build(pmodel, pplan, subs, strict=True, simple=True)
            private["stash-simple.yaml"] = emit_stash.build(pmodel, pplan, subs, simple=True)
            private["stash-simple-strict.yaml"] = emit_stash.build(pmodel, pplan, subs, strict=True, simple=True)
            # 家宽版（2026-12-13）
            hmodel, hplan = home.derived(pmodel)
            private["loon-jiakuan.conf"] = emit_loon.build(hmodel, hplan, subs, home=True, source_order=a.loon_source_order)
            private["stash-jiakuan.yaml"] = emit_stash.build(hmodel, hplan, subs, home=True)
            private["mihomo-jiakuan-profile.yaml"] = emit_mihomo.build(hmodel, hplan, "profile", subs, home=True)
            private["quantumultx-jiakuan.conf"] = emit_qx.build(hmodel, hplan, subs, home=True)
        if a.singbox_nodes or a.singbox_sub_url:
            if a.singbox_nodes:
                with open(a.singbox_nodes, encoding="utf-8") as f:
                    text = f.read()
            else:
                text = nodeconv.fetch_subscription(a.singbox_sub_url)
            proxies = nodeconv.load_clash_proxies(text)
            share = []
            converted, report, renamed = nodeconv.convert(proxies, emit_singbox.reserved_tags(pmodel), share=share)
            private["sing-box-1.14.json"] = emit_singbox.build(pmodel, pplan, "1.14", converted, renamed)
            private["sing-box-1.12.json"] = emit_singbox.build(pmodel, pplan, "1.12", converted, renamed)
            # 简易版另转换一次：节点避开的是简易版的组名（R20-F02：两版共用一批节点时，完整版的节点也会为简易版的组名改名）
            s_converted, _, s_renamed = nodeconv.convert(proxies, emit_singbox.reserved_tags(pmodel, simple=True))
            private["sing-box-simple-1.14.json"] = emit_singbox.build(pmodel, pplan, "1.14", s_converted, s_renamed, simple=True)
            private["sing-box-simple-1.12.json"] = emit_singbox.build(pmodel, pplan, "1.12", s_converted, s_renamed, simple=True)
            empty = [o["tag"] for o in json.loads(private["sing-box-1.14.json"])["outbounds"]
                     if o.get("type") in ("selector", "urltest") and o.get("outbounds") == [emit_singbox.PLACEHOLDER_TAG]]
            skipped = len(proxies) - len(converted)
            lines = [f"共 {len(proxies)} 个节点，转换 {len(converted)} 个（其中改名 {len(renamed)} 个），跳过 {skipped} 个。"]
            lines += report
            if empty:
                lines.append("")
                lines.append(f"以下组没有匹配到任何节点，已指向“{emit_singbox.PLACEHOLDER_TAG}”（拒绝连接，不会直连）：")
                lines += [f"  {t}" for t in empty]
            lines += emit_singbox.simple_conversion_notes(renamed, s_renamed, json.loads(private["sing-box-simple-1.14.json"]),
                                                          pmodel.simple["foreign_dns_group"])
            # 第 33 轮 F10：上面的报告带着节点名字（名字也可能是私人的）。另写一段不带名字的，要发给别人看时只发这一段
            lines += ["", "==== 以下这段可以整段发给别人看：不含节点名字、密码、地址这类文字（可能有端口、速率这类数字和固定的选项词）====",
                      f"共 {len(proxies)} 个节点，转换 {len(converted)} 个，跳过 {skipped} 个。"]
            lines += share or ["（没有跳过、提示或改名的节点）"]
            private["sing-box-节点转换报告.txt"] = "\n".join(lines) + "\n"
            print(f"sing-box：转换 {len(converted)}/{len(proxies)} 个节点；{len(empty)} 个组没有节点。"
                  "详情见 sing-box-节点转换报告.txt")
            # 这份订阅里每个节点按名称进了哪个地区组（各客户端用的是同一套规则；只用到节点名称）
            # 只收是文字的名字：以前 str() 一下，名字是表、日期这类的也当成名字分组（第 32 轮 R06；SFA 的转换报告里会写跳过了哪一项）
            names = list(dict.fromkeys(p["name"] for p in proxies if isinstance(p, dict) and isinstance(p.get("name"), str)))
            # 第 33 轮 F11：名字有换行、写不成 UTF-8 的，SFA 不收，各客户端的筛选结果也说不准：不算进分组，单独写个数。
            # 以前“香港＋换行＋01”被转换器跳过，却在这份报告里算进香港自动组
            odd = [n for n in names if nodeconv._LINE_BREAKS.search(n) or nodeconv.unencodable(n)]
            names = [n for n in names if n not in odd]
            rep_lines, stats = regions.render_report(pmodel.region_spec, names, show_all=True)
            head = ["这份报告按订阅里的节点名字算（各客户端用同一套筛选规则），是“订阅里的候选”；"
                    "SFA 实际写进配置的节点以 sing-box-节点转换报告.txt 为准。"]
            if odd:
                head.append(f"名字里有换行、或者有写不成 UTF-8 的字符的 {len(odd)} 个条目没有算进下面的分组："
                            "各客户端的筛选正则对这种名字的结果不一定一样，SFA 也不收（转换报告里有）。")
            broken = [i for i, p in enumerate(proxies, 1) if nodeconv.unencodable(p)]
            if broken:
                # 第 33 轮 F09：mihomo 用的 go.yaml.in/yaml/v3 v3.0.5 读到这种转义整份订阅报错，不是只少一个节点
                head.append(f"订阅里有 {len(broken)} 个条目带着写不成 UTF-8 的字符（"
                            + "、".join(f"第 {i} 项" for i in broken[:20]) + ("…" if len(broken) > 20 else "")
                            + "）：Clash 系客户端（mihomo）读这份订阅会整份报错、一个节点都没有，下面的分组在 Clash 系上不成立；"
                              "请让机场改掉。SFA 只跳过这几项（转换报告里有）。")
            special = [(i, p["type"]) for i, p in enumerate(proxies, 1) if isinstance(p, dict)
                       and isinstance(p.get("type"), str) and p["type"].lower() in nodeconv.MIHOMO_NON_PROXY_TYPES]
            if special:
                # 第 33 轮 F07：mihomo 认 direct、dns、reject、rematch 这几种不是代理节点的类型（v1.19.31 adapter/parser.go），
                # 地区组只按名字筛。2026-12-12 起 mihomo 的订阅上写了 exclude-type（使用者选的待决第 30 项 ②），这几种不进任何组；
                # 2026-12-13 起 Stash 简易版直接用订阅的组上写了组级 exclude-type: Direct（使用者选 ②；文档标 5.1+ Beta，
                # 直连类型的协议名是推断）；Stash 完整版随冻结没写。Stash 读不读另外几种不知道
                head.append(f"订阅里有 {len(special)} 个条目的类型不是代理节点："
                            + "、".join(f"第 {i} 项（{t.lower()}）" for i, t in special[:20]) + ("…" if len(special) > 20 else "")
                            + "。Clash 系（mihomo）的订阅上写了 exclude-type，这几种条目不进任何组（docs/06 第 30 项，2026-12-12 定的）；"
                              "Stash 简易版直接用订阅的组上写了 exclude-type: Direct（2026-12-13 定的；Stash 5.1 起才有、标着测试版，"
                              "直连类型在 Stash 里的协议名是推断，真机没有核对），Stash 完整版没写；Stash 读不读别的几种没有核对"
                              "（类型是 direct 的进了地区组，选到它时就是直连）。SFA 不收这几种类型。")
            private["节点分组报告.txt"] = "\n".join(head + [""] + rep_lines) + "\n"
            print(f"节点分组：没认出地区 {stats['unrecognized']} 个，说不清落地 {stats['ambiguous']} 个，"
                  f"当成提示行（不进任何组）{stats['info']} 个。详情见 节点分组报告.txt")
        elif has_local:
            private["sing-box-1.14.json"] = emit_singbox.build(pmodel, pplan, "1.14")
            private["sing-box-1.12.json"] = emit_singbox.build(pmodel, pplan, "1.12")
            private["sing-box-simple-1.14.json"] = emit_singbox.build(pmodel, pplan, "1.14", simple=True)
            private["sing-box-simple-1.12.json"] = emit_singbox.build(pmodel, pplan, "1.12", simple=True)
    except SourceError as e:
        print(e, file=sys.stderr)
        print("local.yaml 有错误，未改动任何产物。" + _stale_private(a.out), file=sys.stderr)
        return 2
    except Exception as e:           # 订阅下载失败、节点文件损坏等
        print(f"生成私密产物失败：{_safe_reason(e)}", file=sys.stderr)
        print("未改动任何产物（公开产物也没有更新）。" + _stale_private(a.out), file=sys.stderr)
        return 3

    # ---------- 3. 写盘前的结构检查（审核 F09） ----------
    own = verify.own_files(model, files)
    problems = verify.check_outputs(files, own, verify.simple_spec(model, source_order=a.loon_source_order)) + \
        verify.check_outputs({f"private/{k}": v for k, v in private.items()}, own, verify.simple_spec(pmodel, source_order=a.loon_source_order))
    if problems:
        print("生成的配置结构有问题，未改动任何产物：\n  - " + "\n  - ".join(problems) + "\n" + _stale_private(a.out), file=sys.stderr)
        return 2

    # ---------- 4. 一次性写入 ----------
    writes = {os.path.join(a.out, rel): text for rel, text in files.items()}
    if same_path(a.out, os.path.join(root, "dist")):
        writes[os.path.join(root, "docs", "04-规则清单与证据.md")] = render_audit(model, plan)
    # 私密目录里不是这一次生成的文件（全项目复核 F08）：不删，在清单和终端上标出来
    pdir = os.path.join(a.out, "private")
    not_refreshed = _not_refreshed(pdir, set(private) | ({"manifest.json", "请勿分享.txt"} if private else set()))
    bad_enc = sorted(rel for rel, text in list(files.items()) + [(f"private/{k}", v) for k, v in private.items()]
                     if nodeconv.unencodable(text))
    if bad_enc:     # 算私密清单的摘要以前先查（摘要要把文字写成 UTF-8）
        print("这些文件里有写不成 UTF-8 的字符，未改动任何产物：\n  " + "\n  ".join(bad_enc) + "\n" + _stale_private(a.out),
              file=sys.stderr)
        return 2
    if private:
        private["manifest.json"] = _private_manifest(files["manifest.json"], private, root, not_refreshed)
        private["请勿分享.txt"] = PRIVATE_NOTE
        writes.update({os.path.join(pdir, rel): text for rel, text in private.items()})
    # 第 33 轮 F09：写盘前确认每个文件都能写成 UTF-8（以前订阅里的孤立代理码位一路带到这里，算摘要时 UnicodeEncodeError，
    # 整次生成直接退出、报错里带着出错的位置和字符）。转换器已经逐个节点跳过这种条目，这里是最后一道：只报文件名
    bad_enc = sorted(display_path(p, root) for p, text in writes.items() if nodeconv.unencodable(text))
    if bad_enc:
        print("这些文件里有写不成 UTF-8 的字符，未改动任何产物：\n  " + "\n  ".join(bad_enc) + "\n" + _stale_private(a.out),
              file=sys.stderr)
        return 2
    try:
        _tighten_private(pdir)
        write_all(writes, pdir)
    except OSError as e:
        print(f"写入失败，已恢复原有产物：{e}", file=sys.stderr)
        return 4
    print(f"已生成 {len(files)} 个公开产物到 {display_path(a.out, root)}（订阅为占位符）")
    if private:
        why = "、".join(x for x, on in (("订阅", bool(sub_urls)), ("节点", bool(a.singbox_nodes or a.singbox_sub_url)),
                                        ("local.yaml", has_local)) if on)
        print(f"私密产物已写入 {display_path(os.path.join(a.out, 'private'), root)}（含{why}，请勿分享）")
    if not_refreshed:
        print(f"注意：{display_path(pdir, root)} 里还有 {len(not_refreshed)} 个文件不是这一次生成的，内容是以前的、可能已经过期："
              f"{'、'.join(not_refreshed)}。没有删它们。常见的原因是这一次没有给相应的参数（例如没给节点，就不会重新生成 sing-box 的）；"
              "要更新就带上参数再生成，不用了可以删掉"
              + ("。私密产物的 manifest.json 里 not_refreshed 一项列着它们的修改时间和来源" if private else "")
              + "（全项目复核 F08）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
