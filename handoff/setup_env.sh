#!/usr/bin/env bash
# 搭检查环境：下载 mihomo / sing-box 的官方发布程序，按登记的提交号取回上游数据和源码，逐个核对 SHA-256，
# 最后写出一个 env.sh（tools/run_checks.sh 要用的环境变量都在里面）。
#
# 用法：bash handoff/setup_env.sh [目录]
#   目录：放下载内容的地方，缺省 ~/proxy-vendor（也可以用环境变量 PROXY_VENDOR 指定）。必须在仓库以外：
#         下载的程序、数据、第三方源码都不进仓库；也不要把自己写的脚本放进那个目录里运行。
# 可以重复运行：已经在、校验值对的就跳过。全新下载一两分钟，约 900 MB。只支持 Linux x86_64（云端会话的机器就是）。
#
# 这里登记的版本就是 r12（统一源 2026.10.06-1）的全部检查用的那一套，校验值和 r12 的日志里记的相同
# （docs/evidence/real-route-check.log 开头、docs/05-验收记录.md“官方程序检查”一行）。
# 上游的发布分支每天覆盖，登记的那个提交迟早取不到。取不到时脚本改取当天最新的，并在最后明确列出来：
# 那样数据就和 r12 记录的不同，核对结果里的数字会变，文档要按实际用的数据改（见 handoff/README.md 第 3 节）。
# 不要为了让数字对上去找别的来源的旧文件。
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
# 先查系统，再求路径：macOS 的 realpath 不认 -m，以前在 Mac 上先报那个错、看不到下面这句说明（2026-12-06，和 A06 同一类）
if [ "$(uname -s)-$(uname -m)" != "Linux-x86_64" ]; then
  echo "这个脚本只登记了 Linux x86_64 的官方程序；这台机器是 $(uname -s)-$(uname -m)。" >&2
  echo "在别的系统上：照下面登记的版本号到各项目的 GitHub Releases 取对应的文件，核对发布页的 SHA-256，再手写 env.sh。" >&2
  exit 2
fi
V="$(realpath -m "${1:-${PROXY_VENDOR:-$HOME/proxy-vendor}}")"
case "$V/" in
  "$REPO"/*) echo "放下载内容的目录不能在仓库里面：$V" >&2; exit 2 ;;
esac
mkdir -p "$V/bin" "$V/src" "$V/geodata" "$V/srs" "$V/cache"
# 家宽版审核第 6 轮 F07 ①（2026-12-18）：先删掉上一次写的 env.sh。这一次中途停下就没有 env.sh，不会 source 到上一次的；
# 已经 source 过旧 env.sh 的终端里变量还在，所以照最后一行的提示在新开的终端里 source。
rm -f "$V/env.sh"
TODAY="$(date -u +%F)"
DRIFT=()          # 没能按登记的提交取到、改用了最新的那几样

say() { printf '%s\n' "$*"; }
sha() { sha256sum "$1" | cut -d' ' -f1; }

# download 地址 目标文件 期望的SHA-256
download() {
  local url="$1" out="$2" want="$3"
  if [ -f "$out" ] && [ "$(sha "$out")" = "$want" ]; then say "  已有 $(basename "$out")"; return 0; fi
  say "  下载 $url"
  if ! curl -sS -L --fail --retry 3 --retry-delay 2 -o "$out.part" "$url"; then
    rm -f "$out.part"
    cat >&2 <<EOF
下载失败：$url
如果上面显示的是 403：这台机器的网络设置不允许访问这个地址。不要想办法绕过去，也不要换别的来源的文件，
把情况告诉使用者：云端环境的“网络访问”要是默认的 Trusted（要能访问 github.com 和 release-assets.githubusercontent.com）。
官方文档还提到，会话只能取“已经加进这次会话的仓库”的发布文件；这条在写这个脚本的环境里没有遇到，遇到了就照实说。
没有官方程序时，tools/check_official.py 和 tools/check_real_routes.py 这两项做不了，要在验收记录里写明，不能当作通过。
EOF
    return 1
  fi
  if [ "$(sha "$out.part")" != "$want" ]; then
    echo "下载到的文件校验值不对，没有采用：$url" >&2
    echo "  登记的 $want" >&2
    echo "  实际的 $(sha "$out.part")" >&2
    rm -f "$out.part"
    return 1
  fi
  mv "$out.part" "$out"
}

# 家宽版审核第 6 轮 F07 ①：解包、改名失败时说清楚是哪一样，再退出（以前 set -e 直接停下，只看到底层命令的一行报错）
unpack_failed() {
  echo "解包或放进目录失败：$1。多半是磁盘满了或没有写权限；$V/bin 里留下的 .part 可以删掉，腾出空间后重跑。" >&2
  echo "没有这个程序时 tools/run_checks.sh 里用到它的几项做不了，要在记录里写明，不能当作通过。" >&2
  exit 1
}

# check_file 文件 期望的SHA-256
check_file() {
  if [ "$(sha "$1")" != "$2" ]; then
    echo "校验值不对：$1（登记的 $2，实际的 $(sha "$1")）" >&2
    return 1
  fi
}

# fetch_commit 目录 仓库地址 提交号 [只检出这些目录…]
# 整个仓库按一个固定的提交取回（不带历史）；给了目录时只取这些目录里的文件。
fetch_commit() {
  local dir="$1" url="$2" commit="$3"
  shift 3
  if [ -d "$dir/.git" ] && [ "$(git -C "$dir" rev-parse HEAD 2>/dev/null)" = "$commit" ] \
     && [ -z "$(git -C "$dir" status --porcelain 2>/dev/null | head -n 1)" ]; then
    say "  已有 $(basename "$dir") @ ${commit:0:7}"
    return 0
  fi
  say "  取回 $url @ ${commit:0:7}"
  rm -rf "$dir"
  mkdir -p "$dir"
  git -C "$dir" init -q
  git -C "$dir" remote add origin "$url"
  if [ "$#" -gt 0 ]; then
    git -C "$dir" sparse-checkout set "$@"
    git -C "$dir" fetch -q --depth 1 --filter=blob:none origin "$commit"
  else
    git -C "$dir" fetch -q --depth 1 origin "$commit"
  fi
  git -C "$dir" -c advice.detachedHead=false checkout -q --detach FETCH_HEAD
  if [ "$(git -C "$dir" rev-parse HEAD)" != "$commit" ]; then
    echo "取回的提交不是登记的那个：$dir" >&2
    return 1
  fi
}

# fetch_files 名字 仓库地址 登记的提交号 取不到时改取的分支 目标目录 文件…
# 从一个提交里只取几个文件。结果记在全局变量 GOT_COMMIT、GOT_DATE、GOT_PINNED（yes / no）里。
fetch_files() {
  local name="$1" url="$2" commit="$3" branch="$4" outdir="$5"
  shift 5
  local repo="$V/cache/$name.git"
  if [ ! -d "$repo" ]; then
    git init -q --bare "$repo"
    git -C "$repo" remote add origin "$url"
  fi
  GOT_PINNED=yes
  say "  取回 $url @ ${commit:0:7} 里的 $# 个文件"
  if ! git -C "$repo" fetch -q --depth 1 --filter=blob:none origin "$commit" 2>/dev/null; then
    GOT_PINNED=no
    say "  ！登记的提交 ${commit:0:7} 取不到了，改取 $branch 分支现在的内容"
    git -C "$repo" fetch -q --depth 1 --filter=blob:none origin "$branch"
  fi
  GOT_COMMIT="$(git -C "$repo" rev-parse FETCH_HEAD)"
  GOT_DATE="$(git -C "$repo" log -1 --format=%cs FETCH_HEAD)"
  local f
  for f in "$@"; do
    git -C "$repo" cat-file blob "FETCH_HEAD:$f" > "$outdir/$f.part"
    mv "$outdir/$f.part" "$outdir/$f"
  done
  if [ "$GOT_PINNED" = no ]; then DRIFT+=("${name}：登记的是 ${commit:0:7}，实际取到 ${GOT_COMMIT:0:7}（${GOT_DATE}）"); fi
}

say "== 1. 这台机器 =="
say "  $(python3 --version 2>&1)；git $(git --version | cut -d' ' -f3)"
if ! python3 -c 'import yaml' 2>/dev/null; then
  say "  没有 PyYAML，现在安装（只装这一个包）"
  python3 -m pip install --quiet --user pyyaml 2>/dev/null \
    || python3 -m pip install --quiet --user --break-system-packages pyyaml
fi
say "  PyYAML $(python3 -c 'import yaml; print(yaml.__version__)')"
ICU="$(python3 -c 'import ctypes.util; print(ctypes.util.find_library("icui18n") or "")')"
if [ -n "$ICU" ]; then
  say "  ICU 库：$ICU"
else
  say "  ！没有找到 ICU 库（libicui18n）。tools/check_icu.py 会以退出码 2 跳过，那一项就等于没有检查。"
  say "    Ubuntu 上可以装：apt-get install -y libicu-dev。装不了就在验收记录里写明这一项没有做。"
fi
say "  r12 的日志是在 Python 3.11.17 / PyYAML 6.0.1 上跑出来的；这台机器不一样时结果应当相同，但文档里的运行环境要按实际的写。"

say "== 2. 官方发布程序（GitHub Releases；SHA-256 与发布页一致）=="
download "https://github.com/MetaCubeX/mihomo/releases/download/v1.19.31/mihomo-linux-amd64-v1.19.31.gz" \
  "$V/bin/mihomo-linux-amd64-v1.19.31.gz" d5e74bbddbdfff49a1aef7775bf5911da59f0d7196ed509a0ac914b3653dd5f1
download "https://github.com/SagerNet/sing-box/releases/download/v1.14.1/sing-box-1.14.1-linux-amd64.tar.gz" \
  "$V/bin/sing-box-1.14.1-linux-amd64.tar.gz" 12cb2816b52febb356f6a885b740cc8758c3f30b8ae0ca8edba80f0d2d35343f
download "https://github.com/SagerNet/sing-box/releases/download/v1.12.0/sing-box-1.12.0-linux-amd64.tar.gz" \
  "$V/bin/sing-box-1.12.0-linux-amd64.tar.gz" f59b1253ae0143997cb46915af30d14a33431dcbd7e39edacfcde8d73050faaf
# sing-box 1.14.3（2026-10-15 加，r18）：只给一次性核对 handoff/notes/r18_singbox_1143_probes.py 用（待决事项第 22 项，
# 使用者选了 ③）；全部检查（tools/run_checks.sh）仍用上面的 1.14.1 和 1.12.0。压缩包的 SHA-256 与 GPT 审核 r16 报告里写的
# 官方发布摘要相同；GitHub 发布页本身那台机器读不到（接口返回 403），没有直接对照。
download "https://github.com/SagerNet/sing-box/releases/download/v1.14.3/sing-box-1.14.3-linux-amd64.tar.gz" \
  "$V/bin/sing-box-1.14.3-linux-amd64.tar.gz" e2bdf179c15a3652955dc44867e33ca0965c9c9b91b34267dcc5a5d639a5feee
if [ ! -x "$V/bin/mihomo-linux-amd64-v1.19.31" ]; then
  { gzip -dc "$V/bin/mihomo-linux-amd64-v1.19.31.gz" > "$V/bin/mihomo-linux-amd64-v1.19.31.part" &&
    chmod +x "$V/bin/mihomo-linux-amd64-v1.19.31.part" &&
    mv "$V/bin/mihomo-linux-amd64-v1.19.31.part" "$V/bin/mihomo-linux-amd64-v1.19.31"; } || unpack_failed "mihomo v1.19.31"
fi
for sbv in 1.14.1 1.12.0 1.14.3; do
  [ -x "$V/bin/sing-box-$sbv-linux-amd64/sing-box" ] || tar -xzf "$V/bin/sing-box-$sbv-linux-amd64.tar.gz" -C "$V/bin" \
    || unpack_failed "sing-box $sbv"
done
check_file "$V/bin/mihomo-linux-amd64-v1.19.31" 08787faafea19c1ab0f83fa5a1b22363b7d03ea78da18091a4c883aecaaa5979
check_file "$V/bin/sing-box-1.14.1-linux-amd64/sing-box" 9334a1c1fe97234911afaedd37226667ebdb3dab2abe383f2c4ae1387706dad9
check_file "$V/bin/sing-box-1.12.0-linux-amd64/sing-box" 84b23a2304a6c4efa41dc027a78b7226a94ef6c63566b56a5a2721bdfe473446
check_file "$V/bin/sing-box-1.14.3-linux-amd64/sing-box" 768d31fa7f68debc067bb4626539498a1e8751d36a7b99e1a54bee6a23815f93
say "  mihomo v1.19.31、sing-box 1.14.1、sing-box 1.12.0、sing-box 1.14.3（只给一次性核对用）：校验值都对"
# FlClash 0.9.5 的 Linux 安装包（2026-12-15 加）：不安装，只解开、取里面自带的内核 FlClashCore，给出版前
# “用 FlClash 自带内核读一遍家宽版配置”这一步用（handoff/release/README.md 第 8 步；使用者 2026-12-15 定的）。
# 两个校验值是 2026-12-14 下载、解开时记下的（安装包的和发布页对过）；flcore.py 用到内核时还会再核对一次。
FLCLASH_CORE=""
# 家宽版审核第 5 轮 E06：先看有没有 dpkg-deb，没有就不下载；下载失败或校验值不对只让这一项做不了、其余照常
# （download 在校验值不对时删掉下载的文件、不用它）。做不了的这一项要在记录里写明，不能当作通过。
if ! command -v dpkg-deb >/dev/null 2>&1; then
  say "  ！没有 dpkg-deb，解不开 FlClash 的安装包。出版前“FlClash 自带内核读一遍家宽版配置”那一步做不了，要在记录里写明。"
elif ! download "https://github.com/concord-net/FlClash/releases/download/v0.9.5/FlClash-0.9.5-linux-amd64.deb" \
       "$V/bin/FlClash-0.9.5-linux-amd64.deb" 360fee8e12d3434d199e773fa3494d064695bbb6b66f3d10bec503017323ffd8; then
  say "  ！FlClash 0.9.5 的安装包没取到或校验值不对（上面写了是哪一种），没有用它。出版前那一步做不了，要在记录里写明。"
else
  # 审核第 6 轮 F07 ①：解不开、放不进去只让这一项做不了，其余照常
  if [ ! -f "$V/bin/flclash-0.9.5/opt/FlClash/FlClashCore" ] && ! { rm -rf "$V/bin/flclash-0.9.5.part" &&
       mkdir -p "$V/bin/flclash-0.9.5.part" && dpkg-deb -x "$V/bin/FlClash-0.9.5-linux-amd64.deb" "$V/bin/flclash-0.9.5.part" &&
       rm -rf "$V/bin/flclash-0.9.5" && mv "$V/bin/flclash-0.9.5.part" "$V/bin/flclash-0.9.5"; }; then
    say "  ！FlClash 0.9.5 的安装包解不开或放不进目录（磁盘满了、没有写权限？），没有用它。出版前那一步做不了，要在记录里写明。"
  elif check_file "$V/bin/flclash-0.9.5/opt/FlClash/FlClashCore" 000446f706e3199021736c7a82163cc619bd636faf2a3d336bd34f43c8481fd5; then
    FLCLASH_CORE="$V/bin/flclash-0.9.5/opt/FlClash/FlClashCore"
    say "  FlClash 0.9.5 自带的内核 FlClashCore：校验值对"
  else
    say "  ！解出来的 FlClashCore 校验值不对，没有用它。出版前那一步做不了，要在记录里写明。"
  fi
fi

# FlClash 0.9.6（2026-12-18 加；0.9.6 换成 Rust 写的内核 concord 1a5fa60，家宽版审核第 6 轮 F04、6.6，第 7 轮 G01）：
# 同样不安装，只解开、取 FlClashCore，给全套检查“FlClash 0.9.6 内核读配置、断线切换”那几项用（flclash_live/flcore.py）。
# 安装包的校验值：维护方 2026-12-16 下载时算的，和官方发布页“Expanded assets”列的 SHA-256 相同（GPT 第 7 轮读到，G07；
# 维护方这台机器打不开那一页）。FlClashCore 的校验值官方没有单独列，是维护方算的，和安装包里 manifest.json 的 coreSha256 相同。
FLCLASH096_CORE=""
if ! command -v dpkg-deb >/dev/null 2>&1; then
  say "  ！没有 dpkg-deb，解不开 FlClash 0.9.6 的安装包。全套检查里 0.9.6 内核那几项做不了，要在记录里写明。"
elif ! download "https://github.com/concord-net/FlClash/releases/download/v0.9.6/FlClash-0.9.6-linux-amd64.deb" \
       "$V/bin/FlClash-0.9.6-linux-amd64.deb" e5ebe87a9132f01922796ca0c36bebc8f57a669e66c853ec2e5e50afaceed239; then
  say "  ！FlClash 0.9.6 的安装包没取到或校验值不对（上面写了是哪一种），没有用它。0.9.6 内核那几项做不了，要在记录里写明。"
elif [ ! -f "$V/bin/flclash-0.9.6/opt/FlClash/FlClashCore" ] && ! { rm -rf "$V/bin/flclash-0.9.6.part" &&
       mkdir -p "$V/bin/flclash-0.9.6.part" && dpkg-deb -x "$V/bin/FlClash-0.9.6-linux-amd64.deb" "$V/bin/flclash-0.9.6.part" &&
       rm -rf "$V/bin/flclash-0.9.6" && mv "$V/bin/flclash-0.9.6.part" "$V/bin/flclash-0.9.6"; }; then
  say "  ！FlClash 0.9.6 的安装包解不开或放不进目录（磁盘满了、没有写权限？），没有用它。0.9.6 内核那几项做不了，要在记录里写明。"
elif check_file "$V/bin/flclash-0.9.6/opt/FlClash/FlClashCore" 15288884d553803db751a2fbcad40c3c8b815b145f32002c3a4bb86b76a613f6; then
  FLCLASH096_CORE="$V/bin/flclash-0.9.6/opt/FlClash/FlClashCore"
  say "  FlClash 0.9.6 自带的内核 FlClashCore（concord）：校验值对"
else
  say "  ！解出来的 0.9.6 FlClashCore 校验值不对，没有用它。0.9.6 内核那几项做不了，要在记录里写明。"
fi

say "== 3. 上游规则快照、上游源码、图标仓库（按登记的提交）=="
# 规则证据用的两个快照：提交号登记在 source/evidence.yaml，改这里之前先改那里
fetch_commit "$V/src/domain-list-community" https://github.com/v2fly/domain-list-community c1c2cf0d252871e8739747714df06e8d2671f72f
fetch_commit "$V/src/bm7" https://github.com/blackmatrix7/ios_rule_script 51d2e1dd8429a91be575157d6f8ed051c93559f8 \
  rule/Clash rule/Loon/AdvertisingLite rule/Loon/ChinaMax rule/QuantumultX/AdvertisingLite rule/QuantumultX/ChinaMax
# 字段名核对用的上游源码：mihomo v1.19.31、sing-box v1.14.1 两个标签对应的提交
fetch_commit "$V/src/mihomo" https://github.com/MetaCubeX/mihomo ab405bad5beeeac8b003bb01f60f134f6df54471
fetch_commit "$V/src/sing-box" https://github.com/SagerNet/sing-box 1ac1a339cb1223e9c70eae14c44411c75033c02d
# 使用者的图标仓库：只读。提交号登记在 source/icons.yaml 的 checked_commit
fetch_commit "$V/src/icon" https://github.com/ixxooxo-alt/icon f250126f57228b0b32f3445b21078e382e6152e9

say "== 4. mihomo 的地理数据（MetaCubeX/meta-rules-dat 的发布文件）=="
fetch_files meta-rules-dat https://github.com/MetaCubeX/meta-rules-dat f7c0420cdf589312aaf82cf51e061703d2621bca release "$V/geodata" \
  geosite.dat geoip.dat geoip.metadb country.mmdb GeoLite2-ASN.mmdb
if [ "$GOT_PINNED" = yes ]; then
  check_file "$V/geodata/geosite.dat" 79e7a395c57da61aeb3f68db01121c1a0730ab2bd1c8bbe4c0c327786e225134
  check_file "$V/geodata/geoip.dat" 391b522361c52804e486a98b53d97f3d9c1d3e4e4217bb34954774a0b456b9fd
  check_file "$V/geodata/geoip.metadb" 2f9c61b9f261f0a06c2391500d4056d1ab27e738260a5531704c8625234821e2
  check_file "$V/geodata/country.mmdb" b13f10cdb414b8db78a64c432d6cd511668415760ee0fb2d17ac9f42de5aba08
  check_file "$V/geodata/GeoLite2-ASN.mmdb" e16e2db7ed72adc4443e16d7e33a25120ca58bd8d0f2e902b49ac6c50c3f4815
  GEODATA_ORIGIN="MetaCubeX/meta-rules-dat 2026-10-05 的发布文件（release 分支 f7c0420），$TODAY 按提交号取回，SHA-256 与 2026-10-05 下载的相同"
else
  GEODATA_ORIGIN="MetaCubeX/meta-rules-dat $GOT_DATE 的发布文件（release 分支 ${GOT_COMMIT:0:7}），$TODAY 下载"
fi

say "== 5. sing-box 的规则集（SagerNet/sing-geosite、sing-geoip 的 rule-set 分支）=="
fetch_files sing-geosite https://github.com/SagerNet/sing-geosite be94d52ad035da5350a1e5f62515185725034d86 rule-set "$V/srs" \
  geosite-cn.srs 'geosite-geolocation-!cn.srs' geosite-category-ads-all.srs
SITE_PINNED="$GOT_PINNED"; SITE_COMMIT="$GOT_COMMIT"; SITE_DATE="$GOT_DATE"
fetch_files sing-geoip https://github.com/SagerNet/sing-geoip 7fe82a879ad2666526730c195b55a6d8d9147908 rule-set "$V/srs" \
  geoip-cn.srs
IP_PINNED="$GOT_PINNED"; IP_COMMIT="$GOT_COMMIT"; IP_DATE="$GOT_DATE"
if [ "$SITE_PINNED" = yes ]; then
  check_file "$V/srs/geosite-cn.srs" fc4cb8e6db7107783c93ed1c65f81708f07189bc8452667d6bbdf92401fd6a8c
  check_file "$V/srs/geosite-geolocation-!cn.srs" 30b1abf132e955f5770e1939132880fdd30120401907c06ee3b6606973e3d2d6
  check_file "$V/srs/geosite-category-ads-all.srs" a233c2e155fa8f984e8d3c48fd9c5ca9600e47889b91f6fe83e4ad5685ae5324
fi
if [ "$IP_PINNED" = yes ]; then
  check_file "$V/srs/geoip-cn.srs" ebee603fdf402314b44b9f653cdcf6d9cc9c41e84e2b3515e3123c5c920a93bc
fi
SRS_ORIGIN="SagerNet/sing-geosite rule-set 分支 ${SITE_COMMIT:0:7}（${SITE_DATE}）、sing-geoip rule-set 分支 ${IP_COMMIT:0:7}（${IP_DATE}），$TODAY 检出"

say "== 6. 写出 $V/env.sh =="
cat > "$V/env.sh" <<EOF
# 由 handoff/setup_env.sh 于 $TODAY 生成。用法：source 这个文件，然后在仓库根目录运行 bash tools/run_checks.sh
export MIHOMO_BIN="$V/bin/mihomo-linux-amd64-v1.19.31"
export SINGBOX_BIN="$V/bin/sing-box-1.14.1-linux-amd64/sing-box"
export SINGBOX112_BIN="$V/bin/sing-box-1.12.0-linux-amd64/sing-box"
export SINGBOX1143_BIN="$V/bin/sing-box-1.14.3-linux-amd64/sing-box"
export GEODATA_DIR="$V/geodata"
export SRS_DIR="$V/srs"
export BM7_SRC="$V/src/bm7"
export DLC_SRC="$V/src/domain-list-community"
export MIHOMO_SRC="$V/src/mihomo"
export SINGBOX_SRC="$V/src/sing-box"
export ICON_REPO="$V/src/icon"
export GEODATA_ORIGIN="$GEODATA_ORIGIN"
export SRS_ORIGIN="$SRS_ORIGIN"
export BM7_ORIGIN="blackmatrix7/ios_rule_script 固定快照 51d2e1d（2026-09-21）"
EOF
if [ -n "$FLCLASH_CORE" ]; then
  echo "export FLCLASH_CORE_BIN=\"$FLCLASH_CORE\"" >> "$V/env.sh"
fi
if [ -n "$FLCLASH096_CORE" ]; then
  echo "export FLCLASH096_CORE_BIN=\"$FLCLASH096_CORE\"" >> "$V/env.sh"
fi
{
  echo "# $TODAY 取到的文件（handoff/setup_env.sh 生成）"
  (cd "$V" && sha256sum bin/mihomo-linux-amd64-v1.19.31 bin/sing-box-1.14.1-linux-amd64/sing-box bin/sing-box-1.12.0-linux-amd64/sing-box \
     bin/sing-box-1.14.3-linux-amd64/sing-box geodata/* srs/*)
  if [ -n "$FLCLASH_CORE" ]; then (cd "$V" && sha256sum bin/FlClash-0.9.5-linux-amd64.deb bin/flclash-0.9.5/opt/FlClash/FlClashCore); fi
  if [ -n "$FLCLASH096_CORE" ]; then (cd "$V" && sha256sum bin/FlClash-0.9.6-linux-amd64.deb bin/flclash-0.9.6/opt/FlClash/FlClashCore); fi
  for d in domain-list-community bm7 mihomo sing-box icon; do echo "$(git -C "$V/src/$d" rev-parse HEAD)  src/$d"; done
} > "$V/SOURCES.txt"

say ""
if [ "${#DRIFT[@]}" -gt 0 ]; then
  say "注意：下面这些没能按登记的提交取到，用的是今天最新的。数据和 r12 记录的不同："
  printf '  - %s\n' "${DRIFT[@]}"
  say "这种情况下 tools/check_real_routes.py 的数字会和 r12 文档里的不一样，属于正常；做法见 handoff/README.md 第 3 节。"
else
  say "全部按登记的版本取到，校验值都对：和 r12 的检查用的是同一套程序和数据。"
fi
say "下一步（新开一个终端，在仓库根目录）：source \"$V/env.sh\" && bash tools/run_checks.sh"
