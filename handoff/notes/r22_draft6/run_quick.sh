#!/usr/bin/env bash
# r22 第六份送审稿（2026-12-12：GPT 审核第五份送审稿，docs/08 第 33 轮）的快速检查。
# 照 handoff/notes/r22_draft5/run_quick.sh 改：私密产物改成和第五份送审稿逐项比（r22_draft6/private_vs_draft5.py）；版本对比改成和 r21b、
# 第五份送审稿比；第 33 轮 F17 要求的三件事：
#   - 开始和结束各记一次代码状态（提交号，加上 build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本
#     相对提交的改动的摘要），两次不同就算失败——中途有人改了代码，前后几步核对的就不是同一份；
#   - 每一步记真实的退出码，最后一行是“结束：步骤名”；退出码不是 0、或者没有结束那一行，都算这一步失败；
#   - 日志里的本机路径换成占位：临时目录 <work>、仓库 <repo>、三个对照工程 <r21b> <draft3> <draft5>、
#     放官方程序和数据的目录 <vendor>、用户目录 <home>、其余 /tmp 下的 <tmp>。
# r28_probes.py 仍然要第三份送审稿的目录（它拿审核对象和这一稿对照），所以要给三个目录。
# 所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。
# 不是 tools/run_checks.sh：不写 docs/evidence/，输出写到这个目录的 logs/。
# 用法：source ~/proxy-vendor/env.sh 以后，在仓库根目录运行
#   bash handoff/notes/r22_draft6/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第五份送审稿 30e94ed 的工程目录>
# 要求 HEAD 是要审的提交（打包验包自测从 HEAD 打包）。自动测试在 Python 3.13、3.12、3.11 上各跑一遍（并行）；其余各步和 run_checks.sh 里同名的步骤用同样的命令。
set -u
cd "$(dirname "$0")/../../.."
REPO=$(pwd)
OUT=handoff/notes/r22_draft6/logs
OLD=${1:?要给 r21b 的工程目录}
DRAFT3=${2:?要给第三份送审稿的工程目录}
DRAFT5=${3:?要给第五份送审稿的工程目录}
VENDOR=$(cd "$(dirname "$(dirname "${MIHOMO_BIN:?先 source env.sh}")")" && pwd)
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r22f-quick.XXXXXX") || exit 2
trap 'rm -rf "${WORK:?}"' EXIT
mkdir -p "$OUT"
failed=()
NOTES="handoff/notes/r22_draft6 handoff/notes/r22_draft5/lb_udp_probe.py handoff/notes/r22_draft5/int_range_probe.py handoff/notes/r22_draft4/r28_probes.py handoff/notes/r22_draft4/udp_fallthrough_probe.py handoff/notes/r22_draft4/udp_design"
PATHS="build.py generator source dist tests tools handoff/release $NOTES"

# 这次运行自己会写的：日志目录、两份版本对比；还有这一稿的两份说明文字（README.txt、审核提示词，跑完以后要填结果）。都不算进代码状态
EXCL=(":(exclude)$OUT" ":(exclude)handoff/notes/r22_draft6/与r21b的对比.md" ":(exclude)handoff/notes/r22_draft6/与第五份送审稿的对比.md"
      ":(exclude)handoff/notes/r22_draft6/README.txt" ":(exclude)handoff/notes/r22_draft6/审核提示词-第六份送审稿.txt")
code_state() {  # 提交号 + 这些路径相对提交的改动（含没加进 Git 的文件）的摘要
  {
    git rev-parse HEAD
    git status --porcelain --untracked-files=all -- $PATHS "${EXCL[@]}"
    git diff HEAD -- $PATHS "${EXCL[@]}"
  } | sha256sum | cut -c1-16
}
START_STATE=$(code_state)
if [ -z "$(git status --porcelain --untracked-files=all -- $PATHS "${EXCL[@]}")" ]; then
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）与提交相同；代码状态 $START_STATE"
else
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）有未提交的改动；代码状态 $START_STATE"
fi

scrub() {  # 把本机路径换成占位，免得日志里带上这台机器的目录
  sed -e "s#$WORK#<work>#g" -e "s#$REPO#<repo>#g" -e "s#$OLD#<r21b>#g" -e "s#$DRAFT3#<draft3>#g" -e "s#$DRAFT5#<draft5>#g" \
    -e "s#$VENDOR#<vendor>#g" -e "s#$HOME/#<home>/#g" \
    -e 's#\(\.\./\)*\.\./tmp/[A-Za-z0-9_.-]*#<tmp>#g' -e 's#/tmp/[A-Za-z0-9_./-]*#<tmp>#g'
}

check_log() {  # 日志里有“退出码：0”、最后一行是“结束：名字”才算通过
  local name="$1" log="$2"
  grep -q "^退出码：0$" "$log" && [ "$(tail -n 1 "$log")" = "结束：$name" ]
}

step() {  # step 名字 命令...：输出写进 logs/名字.log，保留真实退出码，最后写结束标志
  local name="$1"
  shift
  (
    date -u +"运行时间（UTC）：%Y-%m-%d %H:%M:%S"
    echo "Python：$(python3 --version 2>&1)，PyYAML：$(python3 -c 'import yaml;print(yaml.__version__)' 2>&1)"
    echo "提交：$(git rev-parse --short HEAD)；代码和产物${CODE_STATE}"
    echo "命令：$*"
    echo
    "$@" 2>&1
    echo "退出码：$?"
    echo "结束：$name"
  ) | scrub > "$OUT/$name.log"
  tail -n 2 "$OUT/$name.log" | head -n 1
  check_log "$name" "$OUT/$name.log" || failed+=("$name")
}

step build-check python3 build.py --check

for v in 3.13 3.12 3.11; do
  (
    date -u +"运行时间（UTC）：%Y-%m-%d %H:%M:%S"
    echo "Python：$(python$v --version 2>&1)，PyYAML：$(python$v -c 'import yaml;print(yaml.__version__)' 2>&1)"
    echo "提交：$(git rev-parse --short HEAD)；代码和产物${CODE_STATE}"
    echo "命令：python$v -B -m unittest discover -s tests -v"
    echo
    python$v -B -m unittest discover -s tests -v 2>&1
    echo "退出码：$?"
    echo "结束：tests-py$v"
  ) | scrub > "$OUT/tests-py$v.log" &
done
wait
for v in 3.13 3.12 3.11; do
  tail -n 5 "$OUT/tests-py$v.log" | head -n 3
  check_log "tests-py$v" "$OUT/tests-py$v.log" || failed+=("tests-py$v")
done

step official-check python3 tools/check_official.py --mihomo "$MIHOMO_BIN" --singbox "$SINGBOX_BIN" \
  --singbox-112 "$SINGBOX112_BIN" --geodata-dir "$GEODATA_DIR"
step icu-check python3 tools/check_icu.py --public --verbose
step upstream-field-check python3 tools/verify_with_upstream_source.py --mihomo-src "$MIHOMO_SRC" --singbox-src "$SINGBOX_SRC"
step icons-check python3 tools/check_icons.py --icon-repo "$ICON_REPO"
# 不带 --write：只核对、打印，不改 docs/evidence/（那里仍是 r21 正式版的记录）
step upstream-evidence-check python3 tools/check_upstream_evidence.py --dlc "$DLC_SRC" --bm7 "$BM7_SRC"
step cn-list-check python3 tools/update_cn_list.py --dlc "$DLC_SRC" --bm7 "$BM7_SRC" --check
step compare-r21b python3 tools/compare_versions.py --old "$OLD" --old-label r21b --new-label r22f \
  --write --out handoff/notes/r22_draft6/与r21b的对比.md
step compare-draft5 python3 tools/compare_versions.py --old "$DRAFT5" --old-label 第五份送审稿 --new-label 第六份送审稿 \
  --write --out handoff/notes/r22_draft6/与第五份送审稿的对比.md
step mutations-check-edits python3 tools/check_mutations.py --check-edits
# 打包、验包脚本的自测（好包、坏包、对不上时不运行包里的程序……）；要求 HEAD 是要审的提交；去掉 PYTHONUNBUFFERED 跑（第 25 轮 R22-F02）
step selftest-package env -u PYTHONUNBUFFERED python3 -B handoff/release/selftest_package.py
# 相对第五份送审稿的私密产物（带本地补充、虚构订阅和节点）：逐项写明允许的不同
step private-vs-draft5 python3 -B handoff/notes/r22_draft6/private_vs_draft5.py "$DRAFT5" "$REPO" "$WORK/private-cmp"
# 官方程序核对：这一轮的（第 33 轮 F07、F09：订阅里有写不成 UTF-8 的转义、有 type: direct 的条目时 mihomo 怎么读）
step mihomo-sub-probe python3 -B handoff/notes/r22_draft6/mihomo_sub_probe.py "$MIHOMO_BIN"
# 以前几批（第 32 轮 R01、R07、R12，第 28 轮、12-08 的 UDP 写法、第 27 轮、第 24 / 25 轮）
step lb-udp-probe python3 -I handoff/notes/r22_draft5/lb_udp_probe.py "$REPO" "$MIHOMO_BIN" "$GEODATA_DIR" dist/mihomo/mihomo-core.yaml
step int-range-probe python3 -B handoff/notes/r22_draft5/int_range_probe.py "$SINGBOX_BIN" "$SINGBOX112_BIN"
step udp-dist-probe python3 -I handoff/notes/r22_draft4/udp_design/udp_dist_probe.py "$REPO" "$MIHOMO_BIN" "$GEODATA_DIR" \
  dist/mihomo/mihomo-simple-core.yaml dist/mihomo/mihomo-core.yaml
step r28-probes python3 -B handoff/notes/r22_draft4/r28_probes.py "$DRAFT3" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r28"
step udp-fallthrough python3 -B handoff/notes/r22_draft4/udp_fallthrough_probe.py "$MIHOMO_BIN" "$GEODATA_DIR"
step review-probes-1206 python3 -B handoff/notes/r22_gpt1206_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22c-probes"
step review-probes-r22b python3 -B handoff/notes/r22b_review_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22b-probes"
step singbox-enum-sweep python3 -B handoff/notes/r22_singbox_enum_sweep.py "$SINGBOX_BIN" "$SINGBOX112_BIN"

END_STATE=$(code_state)
{
  echo "开始时的代码状态：$START_STATE"
  echo "结束时的代码状态：$END_STATE"
  if [ "$START_STATE" = "$END_STATE" ]; then echo "前后相同"; else echo "前后不同：中途代码或产物被改过，这次的结果不能用"; fi
  echo "提交：$(git rev-parse --short HEAD)"
} > "$OUT/code-state.log"
cat "$OUT/code-state.log"
[ "$START_STATE" = "$END_STATE" ] || failed+=("code-state")

# 日志里不该还有本机的绝对路径（第 33 轮 F17：第五份送审稿的 25 份日志里 13 份带着放官方程序的目录）
if grep -lE "$VENDOR|$HOME/|$REPO" "$OUT"/*.log >/dev/null 2>&1; then
  echo "这些日志里还有本机路径：$(grep -lE "$VENDOR|$HOME/|$REPO" "$OUT"/*.log | tr '\n' ' ')"
  failed+=("path-scrub")
fi

echo
if [ "${#failed[@]}" -gt 0 ]; then
  echo "以下步骤失败：${failed[*]}"
  exit 1
fi
echo "快速检查全部通过。结束：run_quick"
