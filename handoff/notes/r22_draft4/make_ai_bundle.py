#!/usr/bin/env python3
"""把“给其他 AI 的问题包”打成两个 zip（2026-12-08；使用者说一个太大，分成说明、仓库快照两个）。

只从一个 Git 提交里取文件（git archive / git show），工作区里没提交的东西、dist/private/、source/local.yaml 都不会进包。
仓库快照去掉 OMIT 里的文件（README 顶上的宣传动图，9 MB 多，和问题无关）。两个包里的东西都在同一个顶层文件夹下，解压到同一处就合在一起。
用法（仓库根目录）：python3 -I handoff/notes/r22_draft4/make_ai_bundle.py <提交号> <输出目录>
"""
import hashlib, io, os, subprocess, sys, zipfile

N = "handoff/notes/r22_draft4"
TOP = {  # 包里的名字 -> 仓库里的路径
    "00-先读我.txt": f"{N}/给其他AI的问题包-先读我.txt",
    "01-全部难题汇总.txt": f"{N}/全部难题汇总-给其他AI.txt",
    "02-项目现状与待决问题.txt": f"{N}/项目现状与待决问题-给其他AI.txt",
}
UDP = f"{N}/udp_design"
FORBIDDEN = ("proxy/dist/private/", "proxy/source/local.yaml")
OMIT = {"proxy/promo.gif": "README 顶上的宣传动图（9 MB 多，和问题无关）"}
ROOT = "ai-bundle-2026-12-08/"
NAMES = ("给其他AI的问题包-1-说明.zip", "给其他AI的问题包-2-仓库快照.zip")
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
    omitted = "".join(f"  {k[len('proxy/'):]}：{v}\n" for k, v in OMIT.items())
    files["SNAPSHOT.txt"] = (f"提交：{sha}\n分支：{', '.join(branch) or '（未知）'}\n"
                             f"仓库：ixxooxo-alt/proxy（公开）\n打包工具：{N}/make_ai_bundle.py\n"
                             f"快照里去掉的文件（其余和这个提交逐个相同）：\n{omitted}").encode()
    archive = zipfile.ZipFile(io.BytesIO(git("archive", "--format=zip", "--prefix=proxy/", sha)))
    out1, out2 = (os.path.join(out, n) for n in NAMES)
    with zipfile.ZipFile(out1, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(zipfile.ZipInfo(ROOT + name, STAMP), data, zipfile.ZIP_DEFLATED)
    n, skipped = 0, []
    with zipfile.ZipFile(out2, "w", zipfile.ZIP_DEFLATED) as z:
        for info in archive.infolist():
            if info.filename.startswith(FORBIDDEN):
                sys.exit(f"不该进包的文件：{info.filename}")
            if info.is_dir():
                continue
            if info.filename in OMIT:
                skipped.append(info.filename)
                continue
            zi = zipfile.ZipInfo(ROOT + info.filename, STAMP)
            zi.external_attr = info.external_attr
            z.writestr(zi, archive.read(info), zipfile.ZIP_DEFLATED)
            n += 1
    if sorted(skipped) != sorted(OMIT):
        sys.exit(f"要去掉的文件在提交里没找到：{sorted(set(OMIT) - set(skipped))}")
    print(f"提交 {sha}：说明 {len(files)} 个文件，仓库快照 {n} 个文件（去掉 {len(skipped)} 个）")
    for p in (out1, out2):
        print("SHA-256", hashlib.sha256(open(p, "rb").read()).hexdigest(), f"{os.path.getsize(p) / 1e6:.2f} MB", p)


if __name__ == "__main__":
    main()
