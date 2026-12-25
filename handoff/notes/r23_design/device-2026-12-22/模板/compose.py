#!/usr/bin/env python3
"""把几份共同部分和每个软件自己的那一份拼成能直接交出去的真机提示词，写到上一级目录，文件名里带版本号。

- {{要求}}、{{修复}} 这类：换成 APPS 的 shared 里那几份共同部分中同名的一节。故意不用的，写在模板的第一行 <!-- 不用：… -->；
- {VERSION}、{COMMIT}、{URL_HOME}、{SHA_HOME} 这类：下面填的，SHA-256 从写死的那个提交里现算，不手抄；
- 名字写着“补测”的是上次已经测过一遍的平台，只测改过的和上次没做成的；
- 以前那几份（*-提示词.md，名字里没有版本号）是发出去的记录，不再重写，它们的模板看 Git 历史；
- 配置文件头的版本号对不上（dist/ 里的才查，没写版本号的除外）、还剩没换掉的占位、共同的节没用上，都直接停下。

每个软件用自己那一版（APPS 里的 VERSION），所以可以只给一个软件出新版，别的几份不动。
出一版时：先提交新版 → 改名的脚本变了的话，PINS 里填上那个提交，跑 --pin，再提交 → PINS 里填上这第二个提交、改 VERSION，
写那几份，读一遍写出来的，提交。

用法（仓库根目录）：
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py               # 全部重写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py Stash-iPhone  # 只重写写出来的这几份
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --check       # 只核对，不写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --pin         # 重写固定住脚本的几处（下面 pins），用 PINS 里最后一版的"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
RAW = "https://raw.githubusercontent.com/ixxooxo-alt/proxy"
FOLDER = "handoff/notes/r23_design/device-2026-12-22/"
PARSER = "dist/backup/backup-parser.js"

# 版本 → (改名的脚本取自哪个提交, 提示词里的地址全部固定到哪个提交)。脚本正式的地址指向 main，main 更新以前用不了，测试用的都固定住
PINS = {"2026.12.24-1": ("ce1500e", "13ddbaf"), "2026.12.25-1": ("ce1500e", "48d86cd"), "2026.12.25-2": ("ce1500e", "0f327bf")}

# 看断不断（共同.md 的“断不断”一节）
STEADY = {"STEADY": FOLDER + "probe/steady.py"}
PAGE = ("先问使用者上次断的时候手机用的是 Wi-Fi 还是蜂窝网，就在那种网上看；不记得就用 Wi-Fi。在电脑上运行 `python3 steady.py page`，手机连同一个 Wi-Fi，"
        "用无痕标签页打开它写的地址；要看蜂窝网的，打开以后关掉手机的 Wi-Fi；再点“开始”。这 30 分钟让网页一直在屏幕上，不锁屏，"
        "不切到别的 App（离开过的那几次它不算，会写明）；看完截一张图。")
RUN = "放后台跑：`{0}`，它靠虚拟网卡接管，和普通程序一样；看完换一个文件名再跑下一次。跑的时候电脑不要睡眠。"
MAC = RUN.format("nohup python3 steady.py 30 > steady-1.txt 2>&1 &")
JETSAM = ("iPhone 上看“设置 → 隐私与安全性 → 分析与改进 → 分析数据”里，那个时间有没有 `JetsamEvent` 开头的：有的话用右上角的分享发到电脑上，"
          "搜 `per-process-limit`，看被系统关掉的是不是它。文件不要上传。")
# 手机自带 MCP 的（Loon 3.5.5 起），由小工具让手机自己打开网页，不用一直亮着
BY_MCP = ("在电脑上放后台跑：`nohup python3 loon_probe.py steady 30 \"主机场的另一个节点\" \"备用机场的一个节点\" > steady-1.txt 2>&1 &`"
          "（Windows：`Start-Process python -ArgumentList 'loon_probe.py steady 30' -RedirectStandardOutput steady-1.txt -WindowStyle Hidden`），看完换一个文件名再跑下一次。"
          "它每 10 秒让手机打开一次国外、国内的网页，再从你写的两个节点各走一次，所以分得清是一个节点、一个机场，还是全都断了；在机场自己的配置里也能用（那里没有备用机场的节点，就不写）。"
          "手机照常用，电脑不要睡眠；问不到手机的那几次，它单独数，不算断。断了的，运行 `python3 loon_probe.py log 14:32`（换成断的时间）看前后两分钟的日志。")
ROUNDS = "看每两段之间隔的是不是 5 分钟的倍数，我们每 5 分钟测一轮节点。候选：在副本里把 {0} 全部改成 3600，再看 30 分钟。"

LOON = {
    "VERSION": "2026.12.25-1", "files": {"HOME": "dist/loon/loon-jiakuan.conf", "SIMPLE": "dist/loon/loon-simple.conf",
              "ONE": FOLDER + "loon-two/backup-loon-1.plugin", "TWO": FOLDER + "loon-two/backup-loon-2.plugin"},
    "shared": ["共同.md", "Loon-共同.md"],
    "STEADYBASE": "主机场自己的 Loon 配置（没有的话，请使用者从机场网站导入一份）", "STEADYOURS": ROUNDS.format("`interval = 300`"),
    "MODE": "Loon 的模式不是“自动分流”。",
    "EMITTER": "Loon 的写法在 `generator/emit_loon.py`，家宽版的组在 `generator/home.py`，网址在 `source/`，"
               "小插件在 `generator/backup.py`，它用的脚本是 `generator/backup_parser.js` 加 `generator/clash_text.js`。",
    "EXTRA": "插件、脚本",
}
STASH = {
    "VERSION": "2026.12.24-1", "files": {"HOME": "dist/stash/stash-jiakuan-2.stoverride", "SIMPLE": "dist/stash/stash-simple-2.stoverride",
              "HOME1": "dist/stash/stash-jiakuan.stoverride", "SIMPLE1": "dist/stash/stash-simple.stoverride",
              "TOOL": FOLDER + "probe/clash_probe.py", **STEADY},
    "shared": ["共同.md"], "STEADYNO": "S17", "STEADYP": "P1", "STEADYBASE": "主机场自己的配置（先关掉我们的覆写）", "STEADY": PAGE, "STEADYKILL": JETSAM,
    "STEADYOURS": ROUNDS.format("`interval: 300`"),
    "MODE": "Stash 的模式不是“规则”（`look` 第一行会显示）。",
    "EMITTER": "覆写的写法在 `generator/emit_stash.py`，小脚本是 `generator/stash_rename.js` 加 `generator/clash_text.js`，"
               "家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "覆写、脚本",
}
FLCLASH = {
    "VERSION": "2026.12.25-2", "files": {"HOME": "dist/flclash/flclash-jiakuan.js", "SIMPLE": "dist/flclash/flclash-simple.js", "PAGE": "dist/flclash/flclash-fill.html",
              "TOOL": FOLDER + "probe/clash_probe.py", **STEADY},
    "shared": ["共同.md", "FlClash-共同.md"], "STEADYNO": "S17", "STEADYP": "P1",
    "STEADYBASE": "机场自己的配置（选“主机场-简易”，先把它的扩展脚本换成“无”，看完换回来）", "STEADYOURS": ROUNDS.format("`\"interval\": 300`"),
    "MODE": "FlClash 的出站模式不是“规则”（`look` 第一行会显示）。",
    "EMITTER": "脚本由 `generator/emit_flclash.py` 生成，做事的部分是 `generator/flclash_script.js`，小网页是 `generator/flclash_fill.html` 加 "
               "`generator/clash_text.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置", "PY": "python3", "API": "http://127.0.0.1:9090", "PROXY": "http://127.0.0.1:7890",
}
QX = {
    "VERSION": "2026.12.24-1", "files": {"HOME": "dist/quantumultx/quantumultx-jiakuan.conf", "SIMPLE": "dist/quantumultx/quantumultx-simple.conf",
              "TOOL": FOLDER + "probe/qx_probe.py", "BRIDGE": FOLDER + "probe/qx_bridge.js", **STEADY},
    "shared": ["共同.md"], "STEADYNO": "S16", "STEADYP": "P1", "STEADY": PAGE, "STEADYKILL": JETSAM,
    "STEADYBASE": "使用者原来在用的那份圈叉配置（里面没有主机场的，换成 Loon 或 Stash 里主机场自己的配置）",
    "STEADYOURS": "看断的那一刻，请求记录里走的是哪个节点、是不是刚换过。圈叉不定时测节点，和 5 分钟没有关系。",
    "MODE": "圈叉的模式不是“规则分流”（`look` 第一行会显示）。",
    "EMITTER": "配置的写法在 `generator/emit_qx.py`，加后缀的解析器是 `generator/backup_parser.js` 加 `generator/clash_text.js`，"
               "家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置",
}
COMPUTER = dict(
    FLCLASH, shared=FLCLASH["shared"] + ["FlClash-电脑.md"], DEVICE="电脑", CLAUDES="（桌面版、网页、Claude Code）",
    S3PUSH="", S7PUSH="", S7EMPTY="和“空”两份", CUTS="S1–S3、S5–S7、S13、S15", S3PAGES="再运行 `python3 clash_probe.py pages`。", S4PUT="", S4MEM="", REBOOT="重启电脑", S16DAY="FlClash 占的内存有没有越来越大",
    S4GET="在 FlClash 里，打开“备用机场”那份的菜单，点“更多 → 导出文件”，存到刚才下载脚本的文件夹，名字改成 `backup.yaml`。",
    S16PRE="“系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。", STEADY=MAC,
    STEADYKILL="看内核是不是重新启动过：`ps -axo lstart,comm | grep FlClashCore`。")
APPS = {
    "Loon-iPhone-补测": dict(LOON, files={**LOON["files"], "TOOL": FOLDER + "probe/loon_probe.py"}, TITLE="Loon（iPhone）", BRANCH="audit/loon-iphone",
                          TOOLNAME="连手机的小工具（在电脑上用，要 Python 3.8 以上）", T_MIX="N2、N3", T_PLUGIN="N3", T_ORDER="N2",
                          STEADYNO="N6", STEADYP="P0", STEADY=BY_MCP,
                          STEADYKILL="小工具最后一行写着 VPN 重新启动过几次、内存最多到多少。" + JETSAM),
    "Loon-Mac-补测": dict(LOON, files={**LOON["files"], "TOOL": STEADY["STEADY"]}, TITLE="Loon（Mac）", BRANCH="audit/loon-mac",
                        TOOLNAME="看断不断的小工具（要 Python 3.8 以上）", T_MIX="M3", T_PLUGIN="M1、M4", T_ORDER="M3",
                        STEADYNO="M5", STEADYP="P0", STEADY=MAC,
                        STEADYKILL="看 Loon 是不是重新启动过：`ps -axo lstart,comm | grep -i loon`。"),
    "Stash-iPhone": dict(STASH, TITLE="Stash（iPhone）", BRANCH="audit/stash-iphone"),
    "QX-iPhone": dict(QX, TITLE="圈叉（iPhone）", BRANCH="audit/quantumultx-iphone"),
    "FlClash-Windows-补测": dict(
        COMPUTER, TITLE="FlClash（Windows）", BRANCH="audit/flclash-windows", PY="python", DOWNLOAD="普通电脑选 Windows 的 x64 安装包",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6；没接管的时候，“严格路由”把 IPv6 整个挡住",
        S3PAGES="再运行 `python clash_probe.py pages`。", MEM="`Get-Process FlClashCore | ForEach-Object { [int]($_.WorkingSet64 / 1MB) }`，单位是 MB",
        BROWSER="'chrome|msedge|firefox'", HOSTS=" `C:\\Windows\\System32\\drivers\\etc\\hosts` ",
        ROUTER="路由器地址在 `ipconfig` 里看，物理网卡那一段的“默认网关”；输出里它会写成“你给的第 4 台”，不要把地址写进报告。",
        ASKNO="没有的话，看“严格路由”是不是被覆写项关掉了。", GAPNET="断开网络再连上（关 Wi-Fi 再开，或者拔插网线）", LOGIN="Windows 设置 → 应用 → 启动", S7EMPTY="那一份", CUTS="S1、S4、S5、S7、S13",
        GAPRUN="Start-Process python -ArgumentList 'clash_probe.py gap 1800' -RedirectStandardOutput gap.txt -WindowStyle Hidden",
        STEADY=RUN.format("Start-Process python -ArgumentList 'steady.py 30' -RedirectStandardOutput steady-1.txt -WindowStyle Hidden"), STEADYKILL="看内核是不是重新启动过：`Get-Process FlClashCore | Select-Object StartTime`（看不到就用管理员的 PowerShell）。"),
    "FlClash-Mac": dict(
        COMPUTER, TITLE="FlClash（Mac）", BRANCH="audit/flclash-mac",
        DOWNLOAD="苹果芯片选 Apple Silicon，老的选 Intel，要 macOS 12 以上；没有装过的，拖进“应用程序”再打开。它没有经过苹果公证，第一次会被拦住，"
                 "要在“系统设置 → 隐私与安全性”里点“仍要打开”，点不点由使用者决定",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6。Mac 上没有“严格路由”兜底，全看 App 里的开关，见 S11",
        MEM="`ps -axo rss,comm | awk '/FlClashCore/ {print int($1 / 1024) \" MB\"}'`", BROWSER="'Chrome|WebKit|firefox'", HOSTS=" `/etc/hosts` ",
        ROUTER="路由器地址用 `networksetup -getinfo Wi-Fi` 看“Router”那一行（用网线的，换成那块网卡的名字）；输出里它会写成“你给的第 4 台”，不要把地址写进报告。",
        ASKNO="只有路由器那一台拿到真地址的，是已经想到的一种：FlClash 默认不管去局域网的连接，专门去问路由器的程序就会这样。系统平常不这样问，"
              "看“程序平常的查法”那一行就知道。记下来，再关掉“绕过私有路由地址”重测一次，同时看打印机、投屏还能不能用。",
        GAPNET="关 Wi-Fi 再打开", LOGIN="系统设置 → 通用 → 登录项", GAPRUN="nohup python3 clash_probe.py gap 1800 > gap.txt 2>&1 &"),
    "FlClash-安卓": dict(
        FLCLASH, TITLE="FlClash（安卓）", BRANCH="audit/flclash-android", DEVICE="手机", DOWNLOAD="一般选名字里有 `arm64` 的 APK",
        API="http://127.0.0.1:19090", PROXY="http://127.0.0.1:17890", CLAUDES="（App 从后台划掉，网页关掉）",
        A4="FlClash 的 VPN 默认只管 IPv4，IPv6 由安卓系统挡住，见 S11", MEM="`adb shell dumpsys meminfo com.follow.clash | grep TOTAL`",
        S3PUSH="运行 `adb push to-phone/none.yaml /sdcard/Download/` 传到手机，",
        S7PUSH="运行 `adb push to-phone/maindead.yaml /sdcard/Download/` 传到手机，", S7EMPTY="和“空”两份",
        S3PAGES="再在手机的无痕标签页里依次打开 `https://www.cloudflare.com/cdn-cgi/trace`、`https://chatgpt.com/cdn-cgi/trace`、`https://www.baidu.com`；"
                "前两个都打不开，才打开 `https://claude.ai/cdn-cgi/trace`。",
        S4GET="在手机的 FlClash 里，打开“备用机场”那份的菜单，点“更多 → 导出文件”，存到 Download，名字改成 `backup.yaml`。你在电脑上运行 "
              "`adb pull /sdcard/Download/backup.yaml .`，再运行 `adb shell rm /sdcard/Download/backup.yaml`。",
        S4PUT="运行 `adb push flclash-jiakuan-filled.js flclash-simple-filled.js /sdcard/Download/` 传到手机，再在手机上",
        S4MEM="锁屏 10 分钟以后再记一次。手机内存小，FlClash 被系统关掉过的话（`adb shell dumpsys activity exit-info com.follow.clash` 里看），写在报告最前面。",
        REBOOT="重启手机", S16PRE="“工具 → 网络 → 系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。",
        S16DAY="VPN 图标消失过几次，FlClash 有没有被系统关掉，耗不耗电",
        STEADY=PAGE + "插着数据线的，先运行 `adb reverse tcp:8010 tcp:8010`，手机直接打开 `http://127.0.0.1:8010`，不用同一个 Wi-Fi。",
        STEADYKILL="看它有没有被系统关掉过：`adb shell dumpsys activity exit-info com.follow.clash`。"),
}


def shared(files: list) -> dict:
    out = {}
    for name in files:
        with open(os.path.join(HERE, name), encoding="utf-8") as f:
            parts = re.split(r"^<!-- (.+?) -->\n", f.read(), flags=re.M)
        assert parts[0] == "", f"{name} 开头应该就是 <!-- 名字 -->"
        assert not set(parts[1::2]) & set(out), f"{name} 里有重名的节"
        out.update((k, v.strip("\n")) for k, v in zip(parts[1::2], parts[2::2]))
    return out


def show(commit: str, path: str) -> bytes:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=HERE, capture_output=True, check=True).stdout


def full(commit: str) -> str:
    return subprocess.run(["git", "rev-parse", commit + "^{commit}"], cwd=HERE, capture_output=True, check=True, text=True).stdout.strip()


def pins(script: str) -> dict:
    """固定住脚本的几处：Loon 两个小插件的测试副本（只把正式那份脚本地址里的 main 换掉），圈叉小工具里解析器的地址。"""
    out = {}
    for name in ("backup-loon-1.plugin", "backup-loon-2.plugin"):
        text = show(script, "dist/backup/" + name).decode("utf-8")
        assert text.count("/proxy/main/") == 1, name
        out["loon-two/" + name] = text.replace("/proxy/main/", f"/proxy/{full(script)}/").encode("utf-8")
    with open(os.path.join(OUT, "probe/qx_probe.py"), encoding="utf-8") as f:
        text, n = re.subn(r'^PARSER = ".*"$', f'PARSER = "{RAW}/{full(script)}/{PARSER}"', f.read(), flags=re.M)
    assert n == 1
    out["probe/qx_probe.py"] = text.encode("utf-8")
    return out


def code(commit: str) -> bytes:
    """改名的脚本，不看写着版本号的那一行：别的软件出新版时，它跟着变的只有这一行。"""
    return re.sub(rb"(?m)^// \xe7\xbb\x9f\xe4\xb8\x80\xe6\xba\x90\xe7\x89\x88\xe6\x9c\xac.*$", b"", show(commit, PARSER))


def build(name: str) -> str:
    app = APPS[name]
    version = app["VERSION"]
    script, commit = PINS[version][0], full(PINS[version][1])
    with open(os.path.join(HERE, name + ".md"), encoding="utf-8") as f:
        t = f.read()
    skip = re.match(r"<!-- 不用：(.+?) -->\n", t)
    t, skip = (t[skip.end():], skip.group(1).split()) if skip else (t, [])
    parts = shared(app["shared"])
    assert set(skip) <= set(parts), f"{name}：“不用”里写了没有的节 {set(skip) - set(parts)}"
    for key, body in parts.items():
        assert t.count("{{%s}}" % key) == (key not in skip), f"{name}：共同的“{key}”应该正好用一次（不用的写进第一行）"
        t = t.replace("{{%s}}" % key, body)
    fill = {k: v for k, v in app.items() if k.isupper()}
    fill.update(BRANCH=f"{app['BRANCH']}-{version}", SHORT=version.split(".", 1)[1], COMMIT=commit, COMMIT7=commit[:7])
    assert code(script) == code(commit), f"{script} 和 {commit[:7]} 里改名的脚本不一样"
    pinned = pins(script)
    for tag, path in app["files"].items():
        blob = show(commit, path)
        if path.startswith("dist/") and not path.endswith(".html"):
            assert version in blob[:4000].decode("utf-8", "ignore"), f"{path} 的文件头里没有 {version}"
        if path.replace(FOLDER, "") in pinned:
            assert blob == pinned[path.replace(FOLDER, "")], f"{path} 没有固定到 {script}，先跑 --pin、提交"
        fill["URL_" + tag] = f"{RAW}/{commit}/{path}"
        fill["SHA_" + tag] = hashlib.sha256(blob).hexdigest()
    t = re.sub(r"\{([A-Z][A-Z0-9_]*)\}", lambda m: fill[m.group(1)], t)
    left = re.findall(r"\{\{.+?\}\}|\{[A-Z][A-Z0-9_]*\}|<!--.*?-->", t)
    assert not left, f"{name}：还有没换掉的 {left}"
    return t


def main() -> int:
    if sys.argv[1:] == ["--pin"]:
        for path, blob in pins(list(PINS.values())[-1][0]).items():
            with open(os.path.join(OUT, path), "wb") as f:
                f.write(blob)
        return 0
    check, bad = "--check" in sys.argv[1:], []
    names = [x for x in sys.argv[1:] if x != "--check"]
    if set(names) - set(APPS):
        sys.exit("没有这几份：" + "、".join(sorted(set(names) - set(APPS))))
    for name in names or APPS:
        path, t = os.path.join(OUT, f"{name}-提示词-{APPS[name]['VERSION']}.md"), build(name)
        if check:
            with open(path, encoding="utf-8") as f:
                if f.read() != t:
                    bad.append(name)
        else:
            with open(path, "w", encoding="utf-8") as f:
                f.write(t)
        print(f"{name}：{len(t.splitlines())} 行，{len(t)} 字")
    if bad:
        print("和模板对不上：", "、".join(bad))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
