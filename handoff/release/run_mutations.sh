#!/usr/bin/env bash
# 变异检查在后台跑，日志写到工作目录。
# 用法：[MUT_JOBS=4] bash handoff/release/run_mutations.sh [工作目录] [只跑这些编号…]
#   工作目录缺省 ~/proxy-work/mut（在仓库以外）；不带编号时跑全部；MUT_JOBS 是同时跑几个（缺省 4，一个占一个核）。
# 2026-12-22 起每一类只跑说得出预设那句话的测试（tools/check_mutations.py 的 deciding_tests），几个同时跑由它的 --jobs 管；
#   以前每一类跑整套测试，要分三四批、跑六七个小时。先跑一遍基线（全部测试，不改代码）。
# 开始前会记下开始时间（UTC）和代码状态哈希。跑的过程中不要改 build.py、generator/、source/、tests/、tools/：
# 改了，这一轮结果就作废，要重新定稿、从头再跑。只改 docs/、README、PROJECT_STATE.md、00-审核说明.md 没有关系。
#
# 看进度：grep -c '^\[.*\] M' 工作目录/mut-<时间>.log
# 跑完的标志：
#   - pids-<时间>.txt 里登记的进程结束了，日志末尾两行是“合计 N/N 被发现”和“没算发现、只有报错的（待核）M 类…”；
#   - 按编号对：每个编号在各段日志里正好有一行“[发现] / [未发现] / [待核·只有报错] / [超时] 编号…”，一个不少、一个不重；
#   - 全部是“[发现]”、待核是 0 类，开始和结束时的代码状态（code-state-<时间>.txt）、摘要（digest-<时间>.txt）都没变。
#   只看日志尾一行、只数行数、只看启动命令返回成功，都不够。
# 机器被回收时后台进程会消失、日志留着：把已经有结果的编号去掉，带上剩下的编号再运行一次（会另起一段日志），
# 汇总时把各段都列进 segments.json（见 handoff/release/README.md）。
# 要中止：xargs kill < 工作目录/pids-<时间>.txt（只停这一次登记的进程；第 36 轮 D8-11：不按名字扫，免得停掉别的同名进程）。
#   正在跑的测试是它的子进程，会跑完或超时退出；要立刻停，看 ps 的父进程号再停。
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
# 不用 realpath -m：macOS 自带的 realpath 不支持（2026-12-06，和 GPT 的 A06 同一类）
OUT="$(python3 -I -c 'import os, sys; print(os.path.realpath(os.path.expanduser(sys.argv[1])))' "${1:-$HOME/proxy-work/mut}")"
[ -n "$OUT" ] || { echo "工作目录解析成了空字符串" >&2; exit 2; }
[ "$#" -gt 0 ] && shift
case "$OUT/" in "$REPO"/*) echo "工作目录不能在仓库里面：$OUT" >&2; exit 2 ;; esac
mkdir -p "$OUT"
cd "$REPO"

# 编号写错、有变异的改动套不到当前代码上：不开始，原因它自己会说。${@+"$@"}：macOS 自带的 Bash 3.2 在 set -u 下展开空参数会报错
python3 tools/check_mutations.py --check-edits ${@+"$@"} || exit 2

seg="$(date -u +%Y%m%dT%H%M%SZ)"
date -u +"%Y-%m-%d %H:%M:%S" > "$OUT/mut-start-$seg.txt"
bash handoff/release/code_state.sh > "$OUT/code-state-$seg.txt"
python3 -c 'import json; print(json.load(open("dist/manifest.json", encoding="utf-8"))["source_sha256"])' > "$OUT/digest-$seg.txt"
nohup python3 tools/check_mutations.py --jobs "${MUT_JOBS:-4}" ${@+"$@"} > "$OUT/mut-$seg.log" 2>&1 &
echo "$!" > "$OUT/pids-$seg.txt"
echo "已在后台启动 → $OUT/mut-$seg.log"
echo "开始时间（UTC）$(cat "$OUT/mut-start-$seg.txt")；代码状态 $(cat "$OUT/code-state-$seg.txt")"
echo "进程号登记在 $OUT/pids-$seg.txt（要中止：xargs kill < 这个文件）"
