#!/usr/bin/env python3
"""把“共同.md”和每个软件自己的那一份拼成能直接交出去的真机提示词，写到上一级目录。

- {{要求}}、{{修复}}、{{绝对不要}}、{{交回}}：换成“共同.md”里同名的一节；FlClash 的三份另外还用“FlClash-共同.md”，
  两台电脑的再加“FlClash-电脑.md”；名字带“最终版”的用自己的共同部分（都写在 APPS 的 shared 里）；
- {VERSION}、{COMMIT}、{URL_HOME}、{SHA_HOME} 这类：下面 APPS 里填的，SHA-256 从写死的那个提交里现算，不手抄；
- Loon 最终版的两个小插件：正式的那两份指向 main，main 更新以前用不了，所以测试用的是 ../loon-two/ 里把地址固定到提交的副本
  （--plugins 重写它们；改完要先提交，再把那个提交填进 PLUGINS）；
- 配置文件头的版本号对不上（dist/ 里的才查，小工具没有版本号）、还剩没换掉的占位、共同的节没用上，都直接停下。

用法（仓库根目录）：
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py                  # 全部重写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py FlClash-Windows  # 只重写写出来的这几份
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

LOON = {
    "commit": "112ad1722951018a7f1c0cca1fe5cf9662601b12",
    "version": "2026.12.22-1",
    "files": {"HOME": "dist/loon/loon-jiakuan.conf", "SIMPLE": "dist/loon/loon-simple.conf"},
    "APP": "Loon", "EMITTER": "`generator/emit_loon.py`",
    "MODE": "Loon 的模式不是“自动分流”，而是全局直连或全局代理。",
}
PLUGINS = "399c2d21a0959e4fca12ae400db1cf1c0ef4efc5"  # 放着 ../loon-two/ 那两份副本的提交
LOON_FINAL = {
    "commit": "8a93fe00a6fbf6ecfa6414f319d918fb620c5902",
    "version": "2026.12.22-10",
    "files": {"HOME": "dist/loon/loon-jiakuan.conf", "SIMPLE": "dist/loon/loon-simple.conf",
              "ONE": (PLUGINS, "handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-1.plugin"),
              "TWO": (PLUGINS, "handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-2.plugin")},
    "shared": ["Loon-最终版-共同.md"],
}
STASH = {
    "commit": "289c1fbabace594ab706e7765203a73ac6bdae69",
    "version": "2026.12.22-2",
    "files": {"HOME": "dist/stash/stash-jiakuan.yaml", "SIMPLE": "dist/stash/stash-simple.yaml",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py"},
    "APP": "Stash", "EMITTER": "`generator/emit_stash.py`（家宽版的组在 `generator/home.py`）",
    "MODE": "Stash 的模式不是“规则”（`look` 第一行会显示）。",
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
FLCLASH = {
    "commit": "38dc0ca48bb305836565b385bf26e96d12408341",
    "version": "2026.12.22-3",
    "files": {"HOME": "dist/mihomo/mihomo-jiakuan-profile.yaml", "SIMPLE": "dist/mihomo/mihomo-simple-profile.yaml",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py"},
    "shared": ["共同.md", "FlClash-共同.md"],
    "APP": "FlClash", "EMITTER": "`generator/emit_mihomo.py`（家宽版的组在 `generator/home.py`）",
    "MODE": "FlClash 的出站模式不是“规则”（`look` 第一行会显示）。",
    "PY": "python3", "API": "http://127.0.0.1:9090", "PROXY": "http://127.0.0.1:7890",
}
QX = {
    "commit": "b6119b5b07fb13726d02412a59c28c3a2a2529f8",
    "version": "2026.12.22-5",
    "files": {"HOME": "dist/quantumultx/quantumultx-jiakuan.conf", "SIMPLE": "dist/quantumultx/quantumultx-simple.conf",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/qx_probe.py",
              "BRIDGE": "handoff/notes/r23_design/device-2026-12-22/probe/qx_bridge.js"},
    "APP": "Quantumult X", "EMITTER": "`generator/emit_qx.py`（家宽版的组在 `generator/home.py`）",
    "MODE": "圈叉的模式不是“规则分流”（`look` 第一行会显示）。",
}
COMPUTER = dict(
    FLCLASH, shared=FLCLASH["shared"] + ["FlClash-电脑.md"], DEVICE="电脑", CLAUDES="（桌面版、网页、Claude Code）", SOFTWARE="软件",
    T03REAL="选其中一个地区，运行 `pages`，再用浏览器的无痕窗口打开一次，看 `loc`。`regions` 走的是 7890 端口，这里看的是虚拟网卡。做完恢复原来的选择。",
    T11PRE="“系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。", T12BOOT="重启电脑", T15="FlClash 占的内存有没有越来越大")
APPS = {
    "Loon-iPhone": dict(LOON, TITLE="Loon（iPhone）", SHOT="Loon-iPhone", BRANCH="audit/loon-iphone-20261222"),
    "Loon-Mac": dict(LOON, TITLE="Loon（Mac）", SHOT="Loon-Mac", BRANCH="audit/loon-mac-20261222"),
    "Loon-iPhone-最终版": dict(LOON_FINAL, TITLE="Loon（iPhone）", BRANCH="audit/loon-final-iphone-20261223"),
    "Loon-Mac-最终版": dict(LOON_FINAL, TITLE="Loon（Mac）", BRANCH="audit/loon-final-mac-20261223"),
    "Stash-iPhone-最终版": dict(STASH_FINAL, TITLE="Stash（iPhone）", BRANCH="audit/stash-iphone-20261223"),
    "Stash-iPhone": dict(STASH, TITLE="Stash（iPhone）", SHOT="Stash", BRANCH="audit/stash-iphone-20261222"),
    "QX-iPhone": dict(QX, TITLE="Quantumult X（iPhone）", SHOT="QX", BRANCH="audit/quantumultx-iphone-20261222"),
    "FlClash-Windows": dict(
        COMPUTER, TITLE="FlClash（Windows）", SHOT="FlClash-Windows", BRANCH="audit/flclash-windows-20261222", PY="python",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6；没接管的时候，“严格路由”会把 IPv6 整个挡住，见 T07",
        BROWSER="'chrome|msedge|firefox'", ROUTER="路由器地址在 `ipconfig` 里看，物理网卡那一段的“默认网关”。",
        T06NO="看“严格路由”是不是被覆写关掉了。",
        T10RUN="Start-Process python -ArgumentList 'clash_probe.py gap 1800' -RedirectStandardOutput gap.txt -WindowStyle Hidden",
        T10NET="断开网络再连上（关 Wi-Fi 再开，或者拔插网线）", LOGIN="Windows 设置 → 应用 → 启动"),
    "FlClash-Mac": dict(
        COMPUTER, TITLE="FlClash（Mac）", SHOT="FlClash-Mac", BRANCH="audit/flclash-mac-20261222",
        A4="电脑有 IPv6 时，虚拟网卡也接管 IPv6。Mac 上没有“严格路由”兜底，全看 App 里的开关，见 T07",
        BROWSER="'Chrome|WebKit|firefox'", ROUTER="路由器地址用 `networksetup -getinfo Wi-Fi` 看“Router”那一行（用网线的，换成那块网卡的名字）。",
        T06NO="只有“第 4 台”（路由器）拿到真地址的，是已经想到的一种：FlClash 默认不管去局域网的连接，专门去问路由器的程序就会这样。"
              "系统平常不这样问，看“程序平常的查法”那一行就知道。记下来，再试一次：关掉“绕过私有路由地址”重测，同时看局域网里的打印机、投屏还能不能用。",
        T10RUN="nohup python3 clash_probe.py gap 1800 > gap.txt 2>&1 &", T10NET="关 Wi-Fi 再打开", LOGIN="系统设置 → 通用 → 登录项"),
    "FlClash-Android": dict(
        FLCLASH, TITLE="FlClash（安卓）", SHOT="FlClash-Android", BRANCH="audit/flclash-android-20261222", DEVICE="手机",
        API="http://127.0.0.1:19090", PROXY="http://127.0.0.1:17890", CLAUDES="（App 从后台划掉，网页关掉）", SOFTWARE=" App",
        A4="FlClash 的 VPN 默认只管 IPv4，IPv6 由安卓系统挡住，见 T07",
        T03REAL="选其中一个地区，在手机的无痕标签页里再看一次 `loc`。做完恢复原来的选择。",
        T11PRE="“工具 → 进阶配置 → 网络”里的“系统代理”开着时，浏览器不走 UDP，先请使用者关掉它，测完恢复。", T12BOOT="重启手机",
        T15="VPN 图标消失过几次、FlClash 有没有被系统关掉、耗不耗电"),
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
    for key, body in shared(app.get("shared", ["共同.md"])).items():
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
