#!/usr/bin/env python3
"""把几份共同部分和每个软件自己的那一份拼成能直接交出去的真机提示词，写到上一级目录，文件名里带版本号。

- {{要求}}、{{修复}} 这类：换成 APPS 的 shared 里那几份共同部分中同名的一节。故意不用的，写在模板的第一行 <!-- 不用：… -->；
- {VERSION}、{COMMIT}、{URL_HOME}、{SHA_HOME} 这类：下面填的，SHA-256 从写死的那个提交里现算，不手抄；
- 名字写着“补测”的是上次已经测过一遍的平台，只测改过的和上次没做成的；
- 以前那几份（*-提示词.md，名字里没有版本号）是发出去的记录，不再重写；已经测完的平台（FlClash 的 Windows，2026-12-26）从 APPS 里拿掉。它们的模板看 Git 历史；
- 配置文件头的版本号对不上、还剩没换掉的占位、共同的节没用上，都直接停下。

每个软件用自己那一版（APPS 里的 VERSION），所以可以只给一个软件出新版，别的几份不动。
出一版时：先提交新版 → PINS 里填上那个提交，跑 --pin qx-two/ 或 --pin loon-two/（圈叉的副本就是整份配置，每次都要重写），再提交 → PINS 里填上
这第二个提交、改 VERSION，写那几份，读一遍写出来的，提交。Loon 多一步：配置里写的是小插件的地址，小插件的副本提交了才有地址可写，
所以 --pin loon-two/ 要跑两次：第一次写小插件，提交；把这个提交填进 PINS 的第三格，第二次写两份配置，再提交。

用法（仓库根目录）：
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py               # 全部重写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py Stash-iPhone  # 只重写写出来的这几份
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --check       # 只核对，不写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --pin qx-two/ # 重写这个文件夹里的测试副本（下面 COPIES），用 PINS 里最后一版的"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
RAW = "https://raw.githubusercontent.com/ixxooxo-alt/proxy"
FOLDER = "handoff/notes/r23_design/device-2026-12-22/"
PARSER = "dist/backup/backup-parser.js"                          # 给备用机场的节点名加后缀的小脚本（Loon、圈叉共用）
SWITCH = "dist/quantumultx/quantumultx-jiakuan.js"               # 圈叉家宽版自动换节点的小脚本
PLUGIN = "dist/backup/backup-loon-"                              # Loon 的两个小插件（-1、-2），配置里写着它们的地址
# 测试副本 → (正式的那份, 里面有几个小脚本、小插件的地址)
COPIES = {"loon-two/backup-loon-1.plugin": ("dist/backup/backup-loon-1.plugin", 1),
          "loon-two/backup-loon-2.plugin": ("dist/backup/backup-loon-2.plugin", 1),
          "loon-two/loon-jiakuan.conf": ("dist/loon/loon-jiakuan.conf", 2),
          "loon-two/loon-simple.conf": ("dist/loon/loon-simple.conf", 2),
          "qx-two/quantumultx-jiakuan.conf": ("dist/quantumultx/quantumultx-jiakuan.conf", 2),
          "qx-two/quantumultx-simple.conf": ("dist/quantumultx/quantumultx-simple.conf", 1)}

# 版本 → (改名的脚本取自哪个提交, 提示词里的地址全部固定到哪个提交, Loon 小插件的副本在哪个提交)。
# 脚本、小插件正式的地址指向 main，main 更新以前用不了，测试用的都固定住
PINS = {"2026.12.24-1": ("ce1500e", "13ddbaf"), "2026.12.25-1": ("ce1500e", "48d86cd"), "2026.12.25-2": ("ce1500e", "0f327bf"),
        "2026.12.26-1": ("ce1500e", "81b9c75"), "2026.12.27-2": ("293631c", "2e98a9d"),
        "2026.12.27-3": ("21ae895", "21ae895"), "2026.12.28-1": ("d7d31d0", "d59602e", "fb180a0"),
        "2026.12.28-3": ("6d31b2e", "6d31b2e")}

# 家宽版的 PayPal 挂了不自动换（2026.12.28-3 起）。Loon、Stash、圈叉发出去的那几份测的是以前的配置，等它们出最后一版时换成 PAYPAL[1]
PAYPAL = "", "；它挂了不自动换，打不开，等使用者自己点别的"
# 看断不断（共同.md 的“断不断”一节）
STEADY = {"STEADY": FOLDER + "probe/steady.py"}
PICK = "香港·手动"             # 两种配置比的时候在哪个组里点节点；圈叉的家宽版没有“·手动”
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
    "PAYPAL": PAYPAL[0], "VERSION": "2026.12.28-1", "files": {"HOME": FOLDER + "loon-two/loon-jiakuan.conf", "SIMPLE": FOLDER + "loon-two/loon-simple.conf"},
    "shared": ["共同.md", "Loon-共同.md"], "STEADYPICK": PICK,
    "STEADYBASE": "主机场自己的 Loon 配置（没有的话，请使用者从机场网站导入一份）", "STEADYOURS": ROUNDS.format("`interval = 300`"),
    "MODE": "Loon 的模式不是“自动分流”。",
    "EMITTER": "Loon 的写法在 `generator/emit_loon.py`，家宽版的组在 `generator/home.py`，网址在 `source/`，"
               "小插件在 `generator/backup.py`，它用的脚本是 `generator/backup_parser.js` 加 `generator/clash_text.js`。",
    "EXTRA": "插件、脚本",
}
STASH = {
    "PAYPAL": PAYPAL[0], "VERSION": "2026.12.27-3", "files": {"HOME": "dist/stash/stash-jiakuan-2.stoverride", "SIMPLE": "dist/stash/stash-simple-2.stoverride",
              "HOME1": "dist/stash/stash-jiakuan.stoverride", "SIMPLE1": "dist/stash/stash-simple.stoverride",
              "NONE": FOLDER + "probe/none.yaml", "TOOL": FOLDER + "probe/clash_probe.py", **STEADY},
    "shared": ["共同.md"], "STEADYPICK": PICK, "STEADYNO": "S19", "STEADYP": "P1", "STEADYBASE": "主机场自己的配置（先关掉我们的覆写）", "STEADY": PAGE, "STEADYKILL": JETSAM,
    "STEADYOURS": ROUNDS.format("`interval: 300`"),
    "MODE": "Stash 的模式不是“规则”；“连接助理”又打开了。",
    "EMITTER": "覆写的写法在 `generator/emit_stash.py`，小脚本是 `generator/stash_rename.js` 加 `generator/clash_text.js`，"
               "家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "覆写、脚本",
}
FLCLASH = {
    "PAYPAL": PAYPAL[1], "VERSION": "2026.12.28-3", "files": {"HOME": "dist/flclash/flclash-jiakuan.js", "SIMPLE": "dist/flclash/flclash-simple.js", "PAGE": "dist/flclash/flclash-fill.html",
              "TOOL": FOLDER + "probe/clash_probe.py", **STEADY},
    "shared": ["共同.md", "FlClash-共同.md"], "STEADYPICK": PICK, "STEADYNO": "S17", "STEADYP": "P1",
    "STEADYBASE": "机场自己的配置（选“主机场-简易”，先把它的扩展脚本换成“无”，看完换回来）", "STEADYOURS": ROUNDS.format("`\"interval\": 300`"),
    "MODE": "FlClash 的出站模式不是“规则”（`look` 第一行会显示）。",
    "EMITTER": "脚本由 `generator/emit_flclash.py` 生成，做事的部分是 `generator/flclash_script.js`，小网页是 `generator/flclash_fill.html` 加 "
               "`generator/clash_text.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置", "PY": "python3", "API": "http://127.0.0.1:9090", "PROXY": "http://127.0.0.1:7890",
}
QX = {
    "PAYPAL": PAYPAL[0], "VERSION": "2026.12.27-2", "files": {"HOME": FOLDER + "qx-two/quantumultx-jiakuan.conf", "SIMPLE": FOLDER + "qx-two/quantumultx-simple.conf", **STEADY},
    "shared": ["共同.md"], "scripts": (PARSER, SWITCH), "STEADYPICK": "香港", "STEADYNO": "S15", "STEADYP": "P1", "STEADY": PAGE, "STEADYKILL": JETSAM,
    "STEADYBASE": "使用者原来在用的那份圈叉配置（里面没有主机场的，换成 Loon 或 Stash 里主机场自己的配置）",
    "STEADYOURS": "看那一刻请求记录里走的是哪个节点，再看“自动换节点”的日志，它是不是刚换过。它每 5 分钟测一轮：每两段之间隔的是 5 分钟的倍数，"
                  "就把计划任务的闹钟关掉，再看 30 分钟。",
    "MODE": "圈叉的模式不是“规则分流”；“连接助理”又打开了。",
    "EMITTER": "配置的写法在 `generator/emit_qx.py`，自动换节点的小脚本是 `generator/qx_switch.js`，加后缀的解析器是 `generator/backup_parser.js` 加 "
               "`generator/clash_text.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置",
}
COMPUTER = dict(
    FLCLASH, shared=FLCLASH["shared"] + ["FlClash-电脑.md"], DEVICE="电脑", CLAUDES="（桌面版、网页、Claude Code）",
    S3PUSH="", S7PUSH="", S7EMPTY="和“空”两份", CUTS="S1–S3、S5–S7、S13、S15", S3PAGES="再运行 `python3 clash_probe.py pages`。", S4PUT="", S4MEM="", REBOOT="重启电脑", S16DAY="FlClash 占的内存有没有越来越大",
    S4GET="在 FlClash 里，打开“备用机场”那份的菜单，点“更多 → 导出文件”，存到刚才下载脚本的文件夹，名字改成 `backup.yaml`。",
    S16PRE="“系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。", STEADY=MAC,
    STEADYKILL="看内核是不是重新启动过：`ps -axo lstart,comm | grep FlClashCore`。")
APPS = {
    "Loon-iPhone": dict(LOON, files={**LOON["files"], "TOOL": FOLDER + "probe/loon_probe.py", **STEADY}, TITLE="Loon（iPhone）", BRANCH="audit/loon-iphone",
                        TOOLNAME="连手机的小工具（在电脑上用，要 Python 3.8 以上）", STEADYNO="N11", STEADYP="P0", STEADY=BY_MCP,
                        STEADYKILL="小工具最后一行写着 VPN 重新启动过几次、内存最多到多少。" + JETSAM),
    "Loon-Mac": dict(LOON, files={**LOON["files"], "TOOL": STEADY["STEADY"]}, TITLE="Loon（Mac）", BRANCH="audit/loon-mac",
                     TOOLNAME="看断不断的小工具（要 Python 3.8 以上）", STEADYNO="M11", STEADYP="P1", STEADY=MAC,
                     STEADYKILL="看 Loon 是不是重新启动过：`ps -axo lstart,comm | grep -i loon`。"),
    "Stash-iPhone": dict(STASH, TITLE="Stash（iPhone）", BRANCH="audit/stash-iphone"),
    "QX-iPhone": dict(QX, TITLE="圈叉（iPhone）", BRANCH="audit/quantumultx-iphone"),
    "FlClash-Mac": dict(
        COMPUTER, TITLE="FlClash（Mac）", BRANCH="audit/flclash-mac", DEVICE_NEW=" Mac ",
        DOWNLOAD="苹果芯片选 Apple Silicon，老的选 Intel，要 macOS 12 以上；没有装过的，拖进“应用程序”再打开。它没有经过苹果公证，第一次会被拦住，"
                 "要在“系统设置 → 隐私与安全性”里点“仍要打开”，点不点由使用者决定",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6。Mac 上没有“严格路由”兜底，全看 App 里的开关，见 S11",
        MEM="`ps -axo rss,comm | awk '/FlClashCore/ {print int($1 / 1024) \" MB\"}'`", BROWSER="'Chrome|WebKit|firefox'", HOSTS=" `/etc/hosts` ",
        ROUTER="路由器地址用 `networksetup -getinfo Wi-Fi` 看“Router”那一行（用网线的，换成那块网卡的名字）；输出里它会写成“你给的第 4 台”，不要把地址写进报告。",
        ASKNO="只有路由器那一台拿到真地址的，是已经想到的一种：FlClash 默认不管去局域网的连接，专门去问路由器的程序就会这样。系统平常不这样问，"
              "看“程序平常的查法”那一行就知道。记下来，再关掉“绕过私有路由地址”重测一次，同时看打印机、投屏还能不能用。",
        GAPNET="关 Wi-Fi 再打开", LOGIN="系统设置 → 通用 → 登录项", GAPRUN="nohup python3 clash_probe.py gap 1800 > gap.txt 2>&1 &"),
    "FlClash-安卓": dict(
        FLCLASH, TITLE="FlClash（安卓）", BRANCH="audit/flclash-android", DEVICE="手机", DEVICE_NEW="安卓", DOWNLOAD="一般选名字里有 `arm64` 的 APK",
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


def copy(pin: tuple, name: str) -> bytes:
    """测试副本：只把正式那份里我们自己的小脚本、小插件的地址，从 main 换成固定的提交（main 更新以前下载不到）。"""
    path, n = COPIES[name]
    text = show(pin[0], path).decode("utf-8")
    assert text.count("/proxy/main/") == n, name
    if path.startswith("dist/loon/"):                            # 配置里写的是小插件的地址，换成小插件的副本
        text = text.replace("/proxy/main/" + PLUGIN, f"/proxy/{full(pin[2])}/{FOLDER}loon-two/backup-loon-")
        assert "/proxy/main/" not in text, name
    return text.replace("/proxy/main/", f"/proxy/{full(pin[0])}/").encode("utf-8")


def code(commit: str, path: str) -> bytes:
    """小脚本，不看写着版本号的那一行：别的软件出新版时，它跟着变的只有这一行。"""
    return re.sub("(?m)^// 统一源版本.*$".encode(), b"", show(commit, path))


def build(name: str) -> str:
    app = APPS[name]
    version = app["VERSION"]
    pin = PINS[version]
    script, commit = pin[0], full(pin[1])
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
    for path in app.get("scripts", (PARSER,)):
        assert code(script, path) == code(commit, path), f"{script} 和 {commit[:7]} 里的 {path} 不一样"
    for tag, path in app["files"].items():
        blob = show(commit, path)
        if path.endswith((".conf", ".stoverride")) or (path.startswith("dist/") and path.endswith(".js")):
            assert version in blob[:4000].decode("utf-8", "ignore"), f"{path} 的文件头里没有 {version}"
        if path.replace(FOLDER, "") in COPIES:
            assert blob == copy(pin, path.replace(FOLDER, "")), f"{path} 没有固定到 {pin}，先跑 --pin、提交"
        fill["URL_" + tag] = f"{RAW}/{commit}/{path}"
        fill["SHA_" + tag] = hashlib.sha256(blob).hexdigest()
    t = re.sub(r"\{([A-Z][A-Z0-9_]*)\}", lambda m: fill[m.group(1)], t)
    left = re.findall(r"\{\{.+?\}\}|\{[A-Z][A-Z0-9_]*\}|<!--.*?-->", t)
    assert not left, f"{name}：还有没换掉的 {left}"
    return t


def main() -> int:
    if sys.argv[1:2] == ["--pin"]:
        pin = list(PINS.values())[-1]
        for name in COPIES:
            if name.startswith(sys.argv[2]) and (len(pin) == 3 or not name.startswith("loon-two/loon-")):
                with open(os.path.join(OUT, name), "wb") as f:
                    f.write(copy(pin, name))
                print("写好了：", name)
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
