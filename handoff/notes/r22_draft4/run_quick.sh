#!/usr/bin/env bash
# r22 第四份送审稿（2026-12-07：对第三份送审稿简易版的审核，docs/08 第 28 轮）的快速检查。
# 照 handoff/notes/r22_draft3/run_quick.sh 改：私密产物改成和第三份送审稿比（private_vs_draft3.py）；官方程序核对多两份
# （r28_probes.py：SFA 的多链接、回显、uuid / 时长、坏节点；udp_fallthrough_probe.py：mihomo 的 UDP 不再落到直连）；
# 版本对比改成和 r21b、第三份送审稿比。
# 2026-12-08 使用者选定 mihomo 的 UDP 写法（逐条守卫 + override-expr 白名单）以后，加一步 udp_design/udp_dist_probe.py：
# 生成出来的两份 core 配置原样在官方 mihomo 上核对（订阅读得进来、组选到不能转发 UDP 的节点时 UDP 被守卫拒绝、不直连）。
# 第 28 轮第二部分说旧脚本会删 ~/proxy-work 下几个写死的目录：这里所有临时文件都放在 mktemp -d 新建的目录里，结束时只删它。
# 不是 tools/run_checks.sh：不写 docs/evidence/，输出写到这个目录的 logs/；本机的临时目录、仓库目录在日志里换成 <tmp>、<repo>。
# 用法：source ~/proxy-vendor/env.sh 以后，在仓库根目录运行
#   bash handoff/notes/r22_draft4/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录>
# 要求 HEAD 是要审的提交（打包验包自测从 HEAD 打包）。自动测试在 Python 3.13、3.12、3.11 上各跑一遍（并行）；其余各步和 run_checks.sh 里同名的步骤用同样的命令。
set -u
cd "$(dirname "$0")/../../.."
REPO=$(pwd)
OUT=handoff/notes/r22_draft4/logs
OLD=${1:?要给 r21b 的工程目录}
DRAFT3=${2:?要给第三份送审稿的工程目录}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r22d-quick.XXXXXX") || exit 2
trap 'rm -rf "${WORK:?}"' EXIT
mkdir -p "$OUT"
failed=()
NOTES="handoff/notes/r22_draft4/private_vs_draft3.py handoff/notes/r22_draft4/r28_probes.py handoff/notes/r22_draft4/udp_fallthrough_probe.py handoff/notes/r22_draft4/udp_design"
if [ -z "$(git status --porcelain -- build.py generator source dist tests tools handoff/release $NOTES)" ]; then
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）与提交相同"
else
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）有未提交的改动"
fi

scrub() {  # 把本机路径换成占位，免得日志里带上这台机器的目录
  sed -e "s#$WORK#<work>#g" -e "s#$REPO#<repo>#g" -e "s#$OLD#<r21b>#g" -e "s#$DRAFT3#<draft3>#g" \
    -e 's#\(\.\./\)*\.\./tmp/[A-Za-z0-9_.-]*#<tmp>#g' -e 's#/tmp/[A-Za-z0-9_./-]*#<tmp>#g'
}

step() {  # step 名字 命令...：输出写进 logs/名字.log，保留真实退出码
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
  ) | scrub > "$OUT/$name.log"
  tail -n 1 "$OUT/$name.log"
  grep -q "^退出码：0$" "$OUT/$name.log" || failed+=("$name")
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
  ) | scrub > "$OUT/tests-py$v.log" &
done
wait
for v in 3.13 3.12 3.11; do
  tail -n 4 "$OUT/tests-py$v.log" | head -n 3
  grep -q "^退出码：0$" "$OUT/tests-py$v.log" || failed+=("tests-py$v")
done

step official-check python3 tools/check_official.py --mihomo "$MIHOMO_BIN" --singbox "$SINGBOX_BIN" \
  --singbox-112 "$SINGBOX112_BIN" --geodata-dir "$GEODATA_DIR"
step icu-check python3 tools/check_icu.py --public --verbose
step upstream-field-check python3 tools/verify_with_upstream_source.py --mihomo-src "$MIHOMO_SRC" --singbox-src "$SINGBOX_SRC"
step icons-check python3 tools/check_icons.py --icon-repo "$ICON_REPO"
# 不带 --write：只核对、打印，不改 docs/evidence/（那里仍是 r21 正式版的记录）
step upstream-evidence-check python3 tools/check_upstream_evidence.py --dlc "$DLC_SRC" --bm7 "$BM7_SRC"
step cn-list-check python3 tools/update_cn_list.py --dlc "$DLC_SRC" --bm7 "$BM7_SRC" --check
step compare-r21b python3 tools/compare_versions.py --old "$OLD" --old-label r21b --new-label r22d \
  --write --out handoff/notes/r22_draft4/与r21b的对比.md
step compare-draft3 python3 tools/compare_versions.py --old "$DRAFT3" --old-label 第三份送审稿 --new-label 第四份送审稿 \
  --write --out handoff/notes/r22_draft4/与第三份送审稿的对比.md
step mutations-check-edits python3 tools/check_mutations.py --check-edits
# 打包、验包脚本的自测（好包、坏包、对不上时不运行包里的程序……）；要求 HEAD 是要审的提交；去掉 PYTHONUNBUFFERED 跑（第 25 轮 R22-F02）
step selftest-package env -u PYTHONUNBUFFERED python3 -B handoff/release/selftest_package.py
# 相对第三份送审稿的私密产物（带本地补充、虚构订阅和节点）：只差这一轮有意改的地方
step private-vs-draft3 python3 -B handoff/notes/r22_draft4/private_vs_draft3.py "$DRAFT3" "$REPO" "$WORK/private-cmp"
# 官方程序核对：这一轮（第 28 轮第一部分第 1–4 条），和以前两批（第 27 轮、第 24 / 25 轮）
step r28-probes python3 -B handoff/notes/r22_draft4/r28_probes.py "$DRAFT3" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r28"
step udp-fallthrough python3 -B handoff/notes/r22_draft4/udp_fallthrough_probe.py "$MIHOMO_BIN" "$GEODATA_DIR"
step udp-dist-probe python3 -I handoff/notes/r22_draft4/udp_design/udp_dist_probe.py "$REPO" "$MIHOMO_BIN" "$GEODATA_DIR" \
  dist/mihomo/mihomo-simple-core.yaml dist/mihomo/mihomo-core.yaml
step review-probes-1206 python3 -B handoff/notes/r22_gpt1206_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22c-probes"
step review-probes-r22b python3 -B handoff/notes/r22b_review_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22b-probes"
step singbox-enum-sweep python3 -B handoff/notes/r22_singbox_enum_sweep.py "$SINGBOX_BIN" "$SINGBOX112_BIN"

echo
if [ "${#failed[@]}" -gt 0 ]; then
  echo "以下步骤失败：${failed[*]}"
  exit 1
fi
echo "快速检查全部通过。"
