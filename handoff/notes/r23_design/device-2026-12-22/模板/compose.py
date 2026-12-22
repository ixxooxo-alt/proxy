#!/usr/bin/env python3
"""把几份共同部分和每个软件自己的那一份拼成能直接交出去的真机提示词，写到上一级目录。

- {{要求}}、{{修复}} 这类：换成 APPS 的 shared 里那几份共同部分中同名的一节；
- {VERSION}、{COMMIT}、{URL_HOME}、{SHA_HOME} 这类：下面 APPS 里填的，SHA-256 从写死的那个提交里现算，不手抄；
- Loon 最终版的两个小插件：正式的那两份指向 main，main 更新以前用不了，所以测试用的是 ../loon-two/ 里把地址固定到提交的副本
  （--plugins 重写它们；改完要先提交，再把那个提交填进 PLUGINS）；
- 配置文件头的版本号对不上（dist/ 里的才查，小工具没有版本号）、还剩没换掉的占位、共同的节没用上，都直接停下。

用法（仓库根目录）：
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py                  # 全部重写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py FlClash-Windows-最终版  # 只重写写出来的这几份
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --check          # 只核对，不写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --plugins        # 重写 Loon 两个小插件的测试副本"""
import hashlib
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.dirname(HERE)
RAW = "https://raw.githubusercontent.com/ixxooxo-alt/proxy"

PLUGINS = "399c2d21a0959e4fca12ae400db1cf1c0ef4efc5"  # 放着 ../loon-two/ 那两份副本的提交
LOON_FINAL = {
    "commit": "8a93fe00a6fbf6ecfa6414f319d918fb620c5902",
    "version": "2026.12.22-10",
    "files": {"HOME": "dist/loon/loon-jiakuan.conf", "SIMPLE": "dist/loon/loon-simple.conf",
              "ONE": (PLUGINS, "handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-1.plugin"),
              "TWO": (PLUGINS, "handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-2.plugin")},
    "shared": ["Loon-最终版-共同.md"],
}
STASH_FINAL = {
    "commit": "7cbe33fc9aebcf2803b75516e70b7e989ff2f8fc",
    "version": "2026.12.22-11",
    "files": {"HOME": "dist/stash/stash-jiakuan-2.stoverride", "SIMPLE": "dist/stash/stash-simple-2.stoverride",
              "HOME1": "dist/stash/stash-jiakuan.stoverride", "SIMPLE1": "dist/stash/stash-simple.stoverride",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py"},
    "shared": ["最终版-共同.md"],
    "MODE": "Stash 的模式不是“规则”（`look` 第一行会显示）。",
    "EMITTER": "覆写的写法在 `generator/emit_stash.py`，小脚本是 `generator/stash_rename.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "覆写、脚本",
}
FLCLASH_FINAL = {
    "commit": "927e19110bda3ceb03198a1eb838518a6a2f85d5",
    "version": "2026.12.22-12",
    "files": {"HOME": "dist/flclash/flclash-jiakuan.js", "SIMPLE": "dist/flclash/flclash-simple.js",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py"},
    "shared": ["最终版-共同.md", "FlClash-最终版-共同.md"],
    "MODE": "FlClash 的出站模式不是“规则”（`look` 第一行会显示）。",
    "EMITTER": "脚本由 `generator/emit_flclash.py` 生成，做事的部分是 `generator/flclash_script.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置", "PY": "python3", "API": "http://127.0.0.1:9090", "PROXY": "http://127.0.0.1:7890",
}
QX_FINAL = {
    "commit": "53dd043589db8f50719499ca95d0f046dea5b390",
    "version": "2026.12.22-12",
    "files": {"HOME": "dist/quantumultx/quantumultx-jiakuan.conf", "SIMPLE": "dist/quantumultx/quantumultx-simple.conf",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/qx_probe.py",
              "BRIDGE": "handoff/notes/r23_design/device-2026-12-22/probe/qx_bridge.js"},
    "shared": ["最终版-共同.md"],
    "MODE": "圈叉的模式不是“规则分流”（`look` 第一行会显示）。",
    "EMITTER": "配置的写法在 `generator/emit_qx.py`，加后缀的解析器是 `generator/backup_parser.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。",
    "EXTRA": "脚本、配置",
}
COMPUTER = dict(
    FLCLASH_FINAL, shared=FLCLASH_FINAL["shared"] + ["FlClash-最终版-电脑.md"], DEVICE="电脑", CLAUDES="（桌面版、网页、Claude Code）",
    S3PUSH="", S3PAGES="再运行 `python3 clash_probe.py pages`。", S4MEM="", REBOOT="重启电脑", S16DAY="FlClash 占的内存有没有越来越大",
    S16PRE="“系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。")
APPS = {
    "Loon-iPhone-最终版": dict(LOON_FINAL, TITLE="Loon（iPhone）", BRANCH="audit/loon-final-iphone-20261223"),
    "Loon-Mac-最终版": dict(LOON_FINAL, TITLE="Loon（Mac）", BRANCH="audit/loon-final-mac-20261223"),
    "Stash-iPhone-最终版": dict(STASH_FINAL, TITLE="Stash（iPhone）", BRANCH="audit/stash-iphone-20261223"),
    "QX-iPhone-最终版": dict(QX_FINAL, TITLE="圈叉（iPhone）", BRANCH="audit/quantumultx-iphone-20261223"),
    "FlClash-Windows-最终版": dict(
        COMPUTER, TITLE="FlClash（Windows）", BRANCH="audit/flclash-windows-20261223", PY="python", DOWNLOAD="普通电脑选 Windows 的 x64 安装包",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6；没接管的时候，“严格路由”把 IPv6 整个挡住",
        S3PAGES="再运行 `python clash_probe.py pages`。", MEM="`Get-Process FlClashCore | ForEach-Object { [int]($_.WorkingSet64 / 1MB) }`，单位是 MB",
        BROWSER="'chrome|msedge|firefox'", HOSTS=" `C:\\Windows\\System32\\drivers\\etc\\hosts` ",
        ROUTER="路由器地址在 `ipconfig` 里看，物理网卡那一段的“默认网关”；输出里它会写成“你给的第 4 台”，不要把地址写进报告。",
        ASKNO="没有的话，看“严格路由”是不是被覆写项关掉了。", GAPNET="断开网络再连上（关 Wi-Fi 再开，或者拔插网线）", LOGIN="Windows 设置 → 应用 → 启动",
        GAPRUN="Start-Process python -ArgumentList 'clash_probe.py gap 1800' -RedirectStandardOutput gap.txt -WindowStyle Hidden"),
    "FlClash-Mac-最终版": dict(
        COMPUTER, TITLE="FlClash（Mac）", BRANCH="audit/flclash-mac-20261223",
        DOWNLOAD="苹果芯片选 Apple Silicon，老的选 Intel，要 macOS 12 以上；没有装过的，拖进“应用程序”再打开。它没有经过苹果公证，第一次会被拦住，"
                 "要在“系统设置 → 隐私与安全性”里点“仍要打开”，点不点由使用者决定",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6。Mac 上没有“严格路由”兜底，全看 App 里的开关，见 S11",
        MEM="`ps -axo rss,comm | awk '/FlClashCore/ {print int($1 / 1024) \" MB\"}'`", BROWSER="'Chrome|WebKit|firefox'", HOSTS=" `/etc/hosts` ",
        ROUTER="路由器地址用 `networksetup -getinfo Wi-Fi` 看“Router”那一行（用网线的，换成那块网卡的名字）；输出里它会写成“你给的第 4 台”，不要把地址写进报告。",
        ASKNO="只有路由器那一台拿到真地址的，是已经想到的一种：FlClash 默认不管去局域网的连接，专门去问路由器的程序就会这样。系统平常不这样问，"
              "看“程序平常的查法”那一行就知道。记下来，再关掉“绕过私有路由地址”重测一次，同时看打印机、投屏还能不能用。",
        GAPNET="关 Wi-Fi 再打开", LOGIN="系统设置 → 通用 → 登录项", GAPRUN="nohup python3 clash_probe.py gap 1800 > gap.txt 2>&1 &"),
    "FlClash-安卓-最终版": dict(
        FLCLASH_FINAL, TITLE="FlClash（安卓）", BRANCH="audit/flclash-android-20261223", DEVICE="手机", DOWNLOAD="一般选名字里有 `arm64` 的 APK",
        API="http://127.0.0.1:19090", PROXY="http://127.0.0.1:17890", CLAUDES="（App 从后台划掉，网页关掉）",
        A4="FlClash 的 VPN 默认只管 IPv4，IPv6 由安卓系统挡住，见 S11", MEM="`adb shell dumpsys meminfo com.follow.clash | grep TOTAL`",
        S3PUSH="运行 `adb push to-phone/none.yaml /sdcard/Download/` 传到手机，",
        S3PAGES="再在手机的无痕标签页里依次打开 `https://www.cloudflare.com/cdn-cgi/trace`、`https://chatgpt.com/cdn-cgi/trace`、`https://www.baidu.com`；"
                "前两个都打不开，才打开 `https://claude.ai/cdn-cgi/trace`。",
        S4MEM="锁屏 10 分钟以后再记一次。手机内存小，FlClash 被系统关掉过的话（`adb shell dumpsys activity exit-info com.follow.clash` 里看），写在报告最前面。",
        REBOOT="重启手机", S16PRE="“工具 → 网络 → 系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。",
        S16DAY="VPN 图标消失过几次，FlClash 有没有被系统关掉，耗不耗电"),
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


def pinned(name: str) -> bytes:
    """正式的小插件，只把脚本地址里的 main 换成最终版的那个提交。"""
    text = show(LOON_FINAL["commit"], "dist/backup/" + name).decode("utf-8")
    assert text.count("/proxy/main/") == 1, name
    return text.replace("/proxy/main/", f"/proxy/{LOON_FINAL['commit']}/").encode("utf-8")


def build(name: str) -> str:
    app = APPS[name]
    with open(os.path.join(HERE, name + ".md"), encoding="utf-8") as f:
        t = f.read()
    for key, body in shared(app["shared"]).items():
        assert t.count("{{%s}}" % key) == 1, f"{name}：共同的“{key}”应该正好用一次"
        t = t.replace("{{%s}}" % key, body)
    fill = {k: v for k, v in app.items() if k.isupper()}
    fill.update(VERSION=app["version"], COMMIT=app["commit"], COMMIT7=app["commit"][:7])
    for tag, path in app["files"].items():
        commit, path = path if isinstance(path, tuple) else (app["commit"], path)
        blob = show(commit, path)
        if path.startswith("dist/"):
            assert app["version"] in blob[:4000].decode("utf-8", "ignore"), f"{path} 的文件头里没有 {app['version']}"
        if "/loon-two/" in path:
            assert blob == pinned(os.path.basename(path)), f"{path} 和 {app['commit'][:7]} 里的正式插件对不上，先跑 --plugins"
        fill["URL_" + tag] = f"{RAW}/{commit}/{path}"
        fill["SHA_" + tag] = hashlib.sha256(blob).hexdigest()
    t = re.sub(r"\{([A-Z][A-Z0-9_]*)\}", lambda m: fill[m.group(1)], t)
    left = re.findall(r"\{\{.+?\}\}|\{[A-Z][A-Z0-9_]*\}", t)
    assert not left, f"{name}：还有没换掉的 {left}"
    return t


def main() -> int:
    if sys.argv[1:] == ["--plugins"]:
        os.makedirs(os.path.join(OUT, "loon-two"), exist_ok=True)
        for name in ("backup-loon-1.plugin", "backup-loon-2.plugin"):
            with open(os.path.join(OUT, "loon-two", name), "wb") as f:
                f.write(pinned(name))
        return 0
    check, bad = "--check" in sys.argv[1:], []
    names = [x for x in sys.argv[1:] if x != "--check"]
    if set(names) - set(APPS):
        sys.exit("没有这几份：" + "、".join(sorted(set(names) - set(APPS))))
    for name in names or APPS:
        path, t = os.path.join(OUT, name + "-提示词.md"), build(name)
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
