#!/usr/bin/env python3
"""把“给其他 AI 的问题包”打成一个 zip（2026-12-08）。

只从一个 Git 提交里取文件（git archive / git show），工作区里没提交的东西、dist/private/、source/local.yaml 都不会进包。
用法（仓库根目录）：python3 -I handoff/notes/r22_draft4/make_ai_bundle.py <提交号> <输出 zip 路径>
"""
import hashlib, io, subprocess, sys, zipfile

N = "handoff/notes/r22_draft4"
TOP = {  # 包里的名字 -> 仓库里的路径
    "00-先读我.txt": f"{N}/给其他AI的问题包-先读我.txt",
    "01-全部难题汇总.txt": f"{N}/全部难题汇总-给其他AI.txt",
    "02-项目现状与待决问题.txt": f"{N}/项目现状与待决问题-给其他AI.txt",
}
UDP = f"{N}/udp_design"
FORBIDDEN = ("proxy/dist/private/", "proxy/source/local.yaml")
STAMP = (2026, 12, 8, 0, 0, 0)


def git(*args):
    return subprocess.run(["git", *args], check=True, capture_output=True).stdout


def main():
    commit, out = sys.argv[1], sys.argv[2]
    sha = git("rev-parse", "--verify", commit + "^{commit}").decode().strip()
    branch = git("branch", "--contains", sha, "--format=%(refname:short)").decode().split()
    files = {}
    for name, path in TOP.items():
        files[name] = git("show", f"{sha}:{path}")
    for path in filter(None, git("ls-tree", "-r", "-z", "--name-only", sha, UDP + "/").decode().split("\0")):
        files["03-mihomo的UDP换出口/" + path.rsplit("/", 1)[1]] = git("show", f"{sha}:{path}")
    files["SNAPSHOT.txt"] = (f"提交：{sha}\n分支：{', '.join(branch) or '（未知）'}\n"
                             f"仓库：ixxooxo-alt/proxy（公开）\n打包工具：{N}/make_ai_bundle.py\n").encode()
    archive = zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "--prefix=proxy/", sha)))
    root = "ai-bundle-2026-12-08/"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(root + name, STAMP), data, zipfile.ZIP_DEFLATED)
        n = 0
        for info in archive.infolist():
            if info.filename.startswith(FORBIDDEN):
                sys.exit(f"不该进包的文件：{info.filename}")
            if info.is_dir():
                continue
            zi = zipfile.ZipInfo(root + info.filename, STAMP)
            zi.external_attr = info.external_attr
            z.writestr(zi, archive.read(info), zipfile.ZIP_DEFLATED)
            n += 1
    print(f"提交 {sha}：说明 {len(files)} 个文件，仓库快照 {n} 个文件")
    print("SHA-256", hashlib.sha256(open(out, "rb").read()).hexdigest(), out)


if __name__ == "__main__":
    main()
