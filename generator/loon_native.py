"""Opt-in native subscription output for Mac Loon. No writes to dist or client directories."""
from __future__ import annotations

import argparse
from pathlib import Path

from . import backup, verify
from .model import load


def render(model):
    base = backup.parser(model)
    marker = "$done(inLoon ? made : { content: made });"
    required = ["function loonYamlNames(", "const finish = (made) => inLoon && seen && allNamed"]
    if base.count(marker) != 1 or not all(x in base for x in required):
        raise ValueError("Apply M2 followed by the M4 after-M2 variant first")
    helper = Path(__file__).with_suffix(".js").read_text(encoding="utf-8")
    dispatch = ("const local = inLoon && isNodes && airport ? "
                "attempt(() => loonNativeFormat(made, SUFFIX), made) : made;\n"
                "$done(inLoon ? local : { content: made });")
    text = base.replace(marker, dispatch)
    lines = text.splitlines()
    if not lines[2].startswith("// 两个机场"):
        raise ValueError("Unexpected parser header")
    lines[2] = "// 可选 Loon 版。只有能完整映射的单一 proxies 节点列表才转成原生格式，其他输入沿用改名结果。"
    output = "\n".join(lines) + "\n\n" + helper.rstrip() + "\n"
    if verify.check_backup(backup.PARSER_REL, output):
        raise ValueError("Parser failed static checks")
    return output


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--out", type=Path, required=True, help="new local .js file")
    cli.add_argument("--check", action="store_true")
    opts = cli.parse_args()
    project = Path(__file__).resolve().parents[1]
    dest = opts.out
    if dest.suffix != ".js" or dest.is_symlink() or (project / "dist") in dest.resolve().parents:
        cli.error("choose a new .js file outside dist")
    data = render(load(str(project), include_local=False)).encode("utf-8")
    if opts.check:
        if dest.read_bytes() != data:
            cli.error("generated content differs")
        return
    with dest.open("xb") as output:
        output.write(data)


if __name__ == "__main__":
    main()
