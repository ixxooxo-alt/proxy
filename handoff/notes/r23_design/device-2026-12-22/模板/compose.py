#!/usr/bin/env python3
"""把“共同.md”和每个软件自己的那一份拼成能直接交出去的真机提示词，写到上一级目录。

- {{要求}}、{{修复}}、{{绝对不要}}、{{交回}}：换成“共同.md”里同名的一节；
- {VERSION}、{COMMIT}、{URL_HOME}、{SHA_HOME} 这类：下面 APPS 里填的，SHA-256 从写死的那个提交里现算，不手抄；
- 配置文件头的版本号对不上（dist/ 里的才查，小工具没有版本号）、还剩没换掉的占位、共同的节没用上，都直接停下。

用法（仓库根目录）：
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py          # 全部重写
  python3 handoff/notes/r23_design/device-2026-12-22/模板/compose.py --check  # 只核对，不写"""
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
STASH = {
    "commit": "289c1fbabace594ab706e7765203a73ac6bdae69",
    "version": "2026.12.22-2",
    "files": {"HOME": "dist/stash/stash-jiakuan.yaml", "SIMPLE": "dist/stash/stash-simple.yaml",
              "TOOL": "handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py"},
    "APP": "Stash", "EMITTER": "`generator/emit_stash.py`（家宽版的组在 `generator/home.py`）",
    "MODE": "Stash 的模式不是“规则”（`look` 第一行会显示）。",
}
APPS = {
    "Loon-iPhone": dict(LOON, TITLE="Loon（iPhone）", SHOT="Loon-iPhone", BRANCH="audit/loon-iphone-20261222"),
    "Loon-Mac": dict(LOON, TITLE="Loon（Mac）", SHOT="Loon-Mac", BRANCH="audit/loon-mac-20261222"),
    "Stash-iPhone": dict(STASH, TITLE="Stash（iPhone）", SHOT="Stash", BRANCH="audit/stash-iphone-20261222"),
}


def shared() -> dict:
    with open(os.path.join(HERE, "共同.md"), encoding="utf-8") as f:
        parts = re.split(r"^<!-- (.+?) -->\n", f.read(), flags=re.M)
    assert parts[0] == "", "共同.md 开头应该就是 <!-- 名字 -->"
    return {k: v.strip("\n") for k, v in zip(parts[1::2], parts[2::2])}


def build(name: str) -> str:
    app = APPS[name]
    with open(os.path.join(HERE, name + ".md"), encoding="utf-8") as f:
        t = f.read()
    for key, body in shared().items():
        assert t.count("{{%s}}" % key) == 1, f"{name}：共同的“{key}”应该正好用一次"
        t = t.replace("{{%s}}" % key, body)
    fill = {k: v for k, v in app.items() if k.isupper()}
    fill.update(VERSION=app["version"], COMMIT=app["commit"], COMMIT7=app["commit"][:7])
    for tag, path in app["files"].items():
        blob = subprocess.run(["git", "show", f"{app['commit']}:{path}"], cwd=HERE, capture_output=True, check=True).stdout
        if path.startswith("dist/"):
            assert app["version"] in blob[:4000].decode("utf-8", "ignore"), f"{path} 的文件头里没有 {app['version']}"
        fill["URL_" + tag] = f"{RAW}/{app['commit']}/{path}"
        fill["SHA_" + tag] = hashlib.sha256(blob).hexdigest()
    t = re.sub(r"\{([A-Z][A-Z0-9_]*)\}", lambda m: fill[m.group(1)], t)
    left = re.findall(r"\{\{.+?\}\}|\{[A-Z][A-Z0-9_]*\}", t)
    assert not left, f"{name}：还有没换掉的 {left}"
    return t


def main() -> int:
    check, bad = "--check" in sys.argv[1:], []
    for name in APPS:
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
