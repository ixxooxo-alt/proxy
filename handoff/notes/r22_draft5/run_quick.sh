#!/usr/bin/env bash
# r22 第五份送审稿（2026-12-11：GPT 审核第四份送审稿，docs/08 第 32 轮）的快速检查。
# 照 handoff/notes/r22_draft4/run_quick.sh 改：私密产物改成和第四份送审稿比（r22_draft5/private_vs_draft4.py：只该差生成器版本号）；
# 官方程序核对多两份（r22_draft5/lb_udp_probe.py：完整版的负载均衡组和 UDP，R01；r22_draft5/int_range_probe.py：sing-box 的整数字段，R07）；
# udp_design/udp_dist_probe.py 用的是第 32 轮 R12 改严以后的判据；版本对比改成和 r21b、第四份送审稿比。
# r28_probes.py 仍然要第三份送审稿的目录（它拿审核对象和这一稿对照），所以要给三个目录。
# 所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。
# 不是 tools/run_checks.sh：不写 docs/evidence/，输出写到这个目录的 logs/；本机的临时目录、仓库目录在日志里换成 <tmp>、<repo>。
# 用法：source ~/proxy-vendor/env.sh 以后，在仓库根目录运行
#   bash handoff/notes/r22_draft5/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第四份送审稿 289a187 的工程目录>
# 要求 HEAD 是要审的提交（打包验包自测从 HEAD 打包）。自动测试在 Python 3.13、3.12、3.11 上各跑一遍（并行）；其余各步和 run_checks.sh 里同名的步骤用同样的命令。
set -u
cd "$(dirname "$0")/../../.."
REPO=$(pwd)
OUT=handoff/notes/r22_draft5/logs
OLD=${1:?要给 r21b 的工程目录}
DRAFT3=${2:?要给第三份送审稿的工程目录}
DRAFT4=${3:?要给第四份送审稿的工程目录}
WORK=$(mktemp -d "${TMPDIR:-/tmp}/r22e-quick.XXXXXX") || exit 2
trap 'rm -rf "${WORK:?}"' EXIT
mkdir -p "$OUT"
failed=()
NOTES="handoff/notes/r22_draft5/private_vs_draft4.py handoff/notes/r22_draft5/lb_udp_probe.py handoff/notes/r22_draft5/int_range_probe.py handoff/notes/r22_draft5/mutation_trial.py handoff/notes/r22_draft5/run_quick.sh handoff/notes/r22_draft4/r28_probes.py handoff/notes/r22_draft4/udp_fallthrough_probe.py handoff/notes/r22_draft4/udp_design"
if [ -z "$(git status --porcelain -- build.py generator source dist tests tools handoff/release $NOTES)" ]; then
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）与提交相同"
else
  CODE_STATE="（build.py、generator、source、dist、tests、tools、handoff/release、这一稿的核对脚本）有未提交的改动"
fi

scrub() {  # 把本机路径换成占位，免得日志里带上这台机器的目录
  sed -e "s#$WORK#<work>#g" -e "s#$REPO#<repo>#g" -e "s#$OLD#<r21b>#g" -e "s#$DRAFT3#<draft3>#g" -e "s#$DRAFT4#<draft4>#g" \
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
step compare-r21b python3 tools/compare_versions.py --old "$OLD" --old-label r21b --new-label r22e \
  --write --out handoff/notes/r22_draft5/与r21b的对比.md
step compare-draft4 python3 tools/compare_versions.py --old "$DRAFT4" --old-label 第四份送审稿 --new-label 第五份送审稿 \
  --write --out handoff/notes/r22_draft5/与第四份送审稿的对比.md
step mutations-check-edits python3 tools/check_mutations.py --check-edits
# 打包、验包脚本的自测（好包、坏包、对不上时不运行包里的程序……）；要求 HEAD 是要审的提交；去掉 PYTHONUNBUFFERED 跑（第 25 轮 R22-F02）
step selftest-package env -u PYTHONUNBUFFERED python3 -B handoff/release/selftest_package.py
# 相对第四份送审稿的私密产物（带本地补充、虚构订阅和节点）：这批输入上只该差生成器版本号
step private-vs-draft4 python3 -B handoff/notes/r22_draft5/private_vs_draft4.py "$DRAFT4" "$REPO" "$WORK/private-cmp"
# 官方程序核对：这一轮（第 32 轮 R01、R07、R12），和以前几批（第 28 轮、12-08 的 UDP 写法、第 27 轮、第 24 / 25 轮）
step lb-udp-probe python3 -I handoff/notes/r22_draft5/lb_udp_probe.py "$REPO" "$MIHOMO_BIN" "$GEODATA_DIR" dist/mihomo/mihomo-core.yaml
step int-range-probe python3 -B handoff/notes/r22_draft5/int_range_probe.py "$SINGBOX_BIN" "$SINGBOX112_BIN"
step udp-dist-probe python3 -I handoff/notes/r22_draft4/udp_design/udp_dist_probe.py "$REPO" "$MIHOMO_BIN" "$GEODATA_DIR" \
  dist/mihomo/mihomo-simple-core.yaml dist/mihomo/mihomo-core.yaml
step r28-probes python3 -B handoff/notes/r22_draft4/r28_probes.py "$DRAFT3" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r28"
step udp-fallthrough python3 -B handoff/notes/r22_draft4/udp_fallthrough_probe.py "$MIHOMO_BIN" "$GEODATA_DIR"
step review-probes-1206 python3 -B handoff/notes/r22_gpt1206_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22c-probes"
step review-probes-r22b python3 -B handoff/notes/r22b_review_probes.py "$MIHOMO_BIN" "$SINGBOX_BIN" "$SINGBOX112_BIN" "$WORK/r22b-probes"
step singbox-enum-sweep python3 -B handoff/notes/r22_singbox_enum_sweep.py "$SINGBOX_BIN" "$SINGBOX112_BIN"

echo
if [ "${#failed[@]}" -gt 0 ]; then
  echo "以下步骤失败：${failed[*]}"
  exit 1
fi
echo "快速检查全部通过。"
