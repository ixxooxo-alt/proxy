# 给 Antigravity 的交接：r22 第三份送审稿（2026-12-06）

这份是写给审核方 Antigravity 的补充材料。**要转给审核方的是完整的审核提示词 `handoff/notes/r22_draft3/审核提示词-第三份送审稿.txt`**（2026-12-07 使用者要求“相当于重新给一个新的 AI 去审核”，按对方完全不了解这个项目来写；Antigravity、GPT 用同一份）。这份交接和它内容重叠，留着给想看逐项检查结果表的人。

## 1. 审哪一份

- 仓库：`ixxooxo-alt/proxy`（公开）。
- 分支：`claude/r22-draft3-fixes`，从 `60acfa6` 开。
- 要审的提交：这个分支的最新提交。代码和产物停在 `f6c446f`，之后的提交只补日志和文档——可以用 `git diff f6c446f HEAD -- build.py generator source dist tests tools handoff/release` 核对，应该是空的。
- 对照的上一份：第二份送审稿 `3d3d17b`（GPT 审的那份，代码和另一个 AI 审的 `8558a27` 相同）。
- `main` 仍是 r21b，没动。这一版还没定稿：等你和 GPT 审完、改完、真机复验、使用者说可以，才更新 `main`。

先读：`CLAUDE.md`（仓库的约定）、`00-审核说明.md` 前三节（这一稿改了什么、请重点看、请一起想办法的问题）、`docs/08` 第 27 轮（GPT 这次的 A01–A10 和真机测试，逐条核实和处理）。

## 2. 这一稿为什么改、改了什么

来源是 GPT 对第二份送审稿的项目审核和真机测试（iPhone 上的 Loon 3.5.3 (1014)、Stash 5.0.0，Mac 上的 FlClash，用使用者自己的机场）。报告正文在 `docs/evidence/review-r22-gpt-device/`。另一个 AI 对同一份代码的审核（`docs/08` 第 26 轮）当时只核实、没改，这一轮一起改了。

使用者 2026-12-06 定的先后次序，和每一项的处理（详表在 `docs/08` 第 27 轮）：

| 次序 | 问题 | 归类 | 处理 |
|---|---|---|---|
| 1 | SFA 私密配置生成成功、导入失败（A01 UoT 版本 256；A02 带宽无穷大、ALPN 里的日期让整份不生成；A03 h2 的 host 被拆成单个字符、flow 按字符数） | 配置（转换器） | 每个字段按 mihomo 选项结构体的类型读；UoT 只认 1、2，没写按 1；坏节点只跳过一个、报原因；写盘前检查也拦。`generator/nodes.py`、`generator/verify.py` |
| 2 | 分流错误：A04 自己写的 DIRECT IP 段盖住走代理的更小的段，校验放行；A05 “港法-韩国 01”“港歐 新加坡 01”“港德-日本 01”分进了法国 / 欧洲 / 德国以外的地区 | 配置（规则、地区词表） | 固定直连按客户端算一份清单，校验和路由用同一份，局域网后缀、局域网 IP 段、DIRECT IP 段盖住去向不同的规则时报错（`generator/model.py`）；五个专线简称回到国名一级（`generator/regions.py`、`source/regions.yaml`） |
| 3 | Stash 简易版“国外默认”里七个地区不见了（5.0.0） | 配置（Stash 写法） | 从“列七个地区 + `include-all`”改成 `use` 引用订阅 + 筛选；写盘前检查拦“写明了成员又开 `include-all`”。**5.0.0 上这样写对不对，没有真机核对** |
| 4 | 组里有真实节点，仍可以选、默认停在「无可用节点」 | 配置（占位节点）+ 客户端行为（推断） | 使用者选了保留占位，`docs/06` 写了用法（每个地区组手选一次）；“占位单独放一个文件”（方案 C）请审核方评估 |
| 5 | Loon “Can not find policy: 国内直连”、CA 证书提示 | 待复验（推断是两份配置来回切的那一瞬间）；CA 提示是本配置不带证书的预期 | `docs/06` 待决第 24 项，等真机复验再决定改不改；`docs/01` 写了 MitM 开关 |
| 6a | 日本、美国节点间歇不通 | 配置（节点域名的解析）——GPT 的对照：只把节点域名的解析换成机场配置用的 DNS，就恢复 | 使用者定的：mihomo、Stash、Loon、sing-box 上节点服务器域名只用 223.5.5.5、119.29.29.29 这组普通 DNS；节点照旧写域名、不写死 IP。**Quantumult X 没有只管节点的设置，没改**。Loon 最低版本因此是 3.5.2 (996)，Stash 要 iOS 3.6 / macOS 4.3 |
| 6b | 蜂窝网络下 IPv6 打不开（新加坡 12 家宽等） | 机场（机场配置下也一样）；美国 11 的 IPv4 偶尔超时待复验 | 不改配置；`docs/09` 第 0b 节第 10 步纯蜂窝再确认 |

另外（使用者 12-06 定的）：Apple AI 加「国内直连」并默认选它；Apple Push 的直连那一项从 `DIRECT` 换成「国内直连」组（效果不变）。

其余：私密目录 0700、文件 0600（A08）；`source/services/` 里多出没登记的文件时报错（A09）；`docs/07` 按客户端写清哪些是内核确认的（A10）；验包、`run_checks.sh`、`run_mutations.sh` 能在 macOS 自带的 Bash 3.2 上跑（A06、A07，这里没有 macOS，按报告的依据和 Bash 3.2 的已知行为改）；第 26 轮的 F-I、F-R、F-T、F-N、F-D 各条。Claude 组里 Intercom、Stripe 的说明改成有依据的说法（GPT 查到我们说过头了）。

版本：统一源 2026.11.20-1 → 2026.12.06-1，生成器 1.14.0 → 1.15.0，简易版 2026.10.31-2 → 2026.12.06-1。

## 3. 这里跑了什么、结果

环境：云端 Linux 容器；Python 3.13 / 3.12 / 3.11（没有 3.10）；官方程序 mihomo v1.19.31、sing-box v1.14.1 与 v1.12.0（按 `handoff/setup_env.sh` 登记的版本和校验值下载，放在仓库以外）。没有 macOS、Windows、iPhone、Android。

运行时间：2026-12-06（UTC）。除特别注明，都在提交 `f6c446f` 上，命令在仓库根目录、`source ~/proxy-vendor/env.sh` 以后运行；一次跑完的脚本是 `bash handoff/notes/r22_draft3/run_quick.sh <r21b 的工程目录> <第二份送审稿 3d3d17b 的工程目录>`（17:15–17:31，最后一行“快速检查全部通过。”）。

| 检查 | 命令（简写） | 结果 | 日志 |
|---|---|---|---|
| 产物与规则源一致 | `python3 build.py --check` | 一致 | `build-check.log` |
| 全部测试 | `python3.X -B -m unittest discover -s tests -v`（3.13、3.12、3.11） | 各 415 项通过（第二份送审稿 383 项） | `tests-py3.13/3.12/3.11.log` |
| 官方内核检查 | `tools/check_official.py`（mihomo v1.19.31 `-t`，sing-box v1.14.1 / v1.12.0 `check`） | 全部公开配置、带样例节点的私密配置、mihomo 实际分组（2308 个假节点）全部符合 | `official-check.log` |
| 筛选正则在 ICU 上 | `tools/check_icu.py --public --verbose` | 宽、严两套和简易版“全部节点”，ICU 与 Python、手写期望一致；长名字都按时结束 | `icu-check.log` |
| 字段名对照上游源码 | `tools/verify_with_upstream_source.py` | 8,568 个字段 / 取值都在源码里（第一次在 `ee2156d` 上跑时工具崩了，见下） | `upstream-field-check.log` |
| 图标 | `tools/check_icons.py` | 全部在图标仓库里（82 个组名） | `icons-check.log` |
| 规则证据对照上游快照 | `tools/check_upstream_evidence.py`（不带 `--write`） | 通过：域名规则 890 条、社区来源 563 条 | `upstream-evidence-check.log` |
| 严格版国内域名清单 | `tools/update_cn_list.py --check` | 与按固定快照重新生成的逐字节相同 | `cn-list-check.log` |
| 版本对比 | `tools/compare_versions.py`（对 r21b、对第二份送审稿） | 手动组人工样本 645/650 → 650/650（A05 的 5 个名字）；配置里变的只有节点 DNS、Apple 两组、筛选正则、Stash 简易版“国外默认”、mihomo `nameserver-policy` | `compare-*.log`，报告 `与第二份送审稿的对比.md`、`与r21b的对比.md` |
| 私密产物（带虚构订阅和节点） | `handoff/notes/r22c_private_vs_draft2.py` | 24 份私密产物相对第二份送审稿只差这一轮有意改的地方 | `private-vs-draft2.log` |
| A01–A03 等用官方程序核对 | `handoff/notes/r22_gpt1206_probes.py` | 官方 mihomo 用 proxy-providers 读不了的坏节点，转换器也跳过；sing-box 两版拒绝的值，转换器不再写出；42 项符合 | `review-probes-1206.log` |
| 第二份送审稿那一批核对重跑 | `handoff/notes/r22b_review_probes.py` | 全部符合 | `review-probes-r22b.log` |
| sing-box 认哪些取值 | `handoff/notes/r22_singbox_enum_sweep.py` | 对照都被拒绝，结果可用 | `singbox-enum-sweep.log` |
| 打包、验包脚本自测 | `env -u PYTHONUNBUFFERED python3 -B handoff/release/selftest_package.py` | 31 项通过 | `selftest-package.log` |
| 变异的改动都套得上 | `tools/check_mutations.py --check-edits` | 302/302 | `mutations-check-edits.log` |
| 变异试跑（新加和改写的 40 类） | `handoff/notes/r22_draft3/mutation_trial.py`（在 `git archive ee2156d` 解出来的目录里；到 `f6c446f` 只改了字段核对工具） | 预设是测试名的 34 类只跑预设的那一项：34/34 被发现（基线 29 项先通过）；预设是文字的 6 类跑全部测试：6/6 被发现 | `mutations-trial-*.log` |
| 官方内核快照重新生成 | `tools/check_real_routes.py ... --write-snapshot`（写快照之前的工作目录，16:42–16:58） | 333 条用例、310 个目标全部与人工期望一致；逐条扫描 mihomo、sing-box 走代理组的都是 0 个 | `real-routes-snapshot.log` |

快速检查第一次在 `ee2156d` 上跑时，字段核对工具不认识新加的 sing-box `udp` 类型 DNS 服务器（`dns-node`），KeyError 退出。配置没问题，是工具的类型表没跟上；`f6c446f` 补上、不认识的类型改成记错误，整套重跑，上表是重跑的结果。

日志都在 `handoff/notes/r22_draft3/logs/`，每份开头写了运行时间、提交、命令；说明在同目录的 `README.txt`。

## 4. 没跑的、跑不了的

- **变异检查全套（302 类）没跑**：使用者要等他通知再跑。这一稿只试跑了新加和改写的 40 类（见上表），全套跑的时候才知道旧的 262 类在新代码上还是不是都被发现。
- **`tools/run_checks.sh` 全套没跑**：它会重写 `docs/evidence/` 里 r21 正式版的检查日志，出正式版时才跑；快速检查（`run_quick.sh`）跑了其中能分开跑的各步。
- macOS（Bash 3.2、系统的 `realpath`）、Windows、Python 3.10：这里没有，A06、A07、F-T3、F-T4 的修法没有在那些环境实跑。
- Loon、Quantumult X、Stash 没有能在这里运行的官方内核，三端只有按官方文档写的模拟器（`tests/emulate.py`）；模拟器通过不等于真机通过。
- 设备流量观测（是否真的没有泄漏）：没有做，也做不了。
- 外网 DNS：这个环境查不了，节点域名换成 223.5.5.5、119.29.29.29 以后会不会拿到和机场配置一样的入口，只有真机能确认。

## 5. 要在 iPhone、蜂窝网络、Mac 上复验的

完整步骤在 `docs/09` 第 0b 节（11 步），这里是清单：

1. Stash：节点域名的 DNS——同一节点、同一网络，机场配置和这一版各测日本、美国（Google、IPv4 站、IPv6 站各四次）。
2. Loon：同上（**Loon 以前没有这样的对照，最要紧**；Loon 要 3.5.2 (996) 起）。
3. Mac（FlClash / Clash Verge Rev）：同上，用 mihomo 的配置。
4. Stash 简易版“国外默认”：干净导入、重新导入、订阅更新失败再恢复、完整退出重开，每种情况七个地区都在。
5. Stash 的「无可用节点」：第一次默认选中的是谁；手选真实节点以后马上能用、重开还在。
6. Apple AI 默认“国内直连”、Apple Push 显示“国内直连”；直连和切到美国时 Siri 能不能用。
7. Loon：只用这一版配置一两天，日志里有没有“Can not find policy: 国内直连”。
8. Loon 的 CA 提示：MitM 关着时没有提示。
9. 在 App 里换订阅、再“更新”配置以后，订阅还在不在；Loon 订阅行末尾的 `server-dns` 还在不在。
10. 纯蜂窝（关 Wi‑Fi）下的 IPv6：台湾 01、新加坡 12 家宽，和机场配置对照。
11. SFA（只在用 SFA 时）：带订阅重新生成，看节点转换报告，能导入、能启动。

## 6. 请你做的

1. **核对改动**：对照 `docs/08` 第 27 轮的表，看每一条的修法是不是真的解决了 GPT 说的问题，有没有改错、改漏。重点：`generator/nodes.py`（字段类型、坏节点只跳过一个）、`generator/model.py`（`fixed_direct_entries`、盖住检查）、`generator/regions.py` 和 `source/regions.yaml`（五个简称）、四个 `generator/emit_*.py` 里的节点 DNS 和 Apple 两组、`generator/emit_stash.py` 的“国外默认”。
2. **重跑关键用例**：至少 `python3 build.py --check`、`python3 -B -m unittest discover -s tests`、`python3 tools/check_official.py ...`（参数见 `tools/run_checks.sh`）；有条件的话在 macOS 上跑 `bash tools/run_checks.sh` 和 `handoff/release/verify_package.sh`（A06、A07 我们没法实跑）。
3. **指出**：漏修的、修出新问题的（回归）、证据不够却写成“已确认”的。事实、推断、未验证请分开写。
4. **一起想办法**：`00-审核说明.md` 的“请审核方一起想办法的问题”一节有 10 个问题（每家机场的节点 DNS 怎么选、Quantumult X 的节点 DNS、Stash 占位方案 C、Loon 的“国内直连”、长正则、Claude 组的第三方……），使用者希望不只是我们自己想。
5. 报告请写成：每条一个编号、严重程度、依据（文件和行号，或运行的命令和输出）、建议。不要在报告里放订阅链接、节点地址、账号。

## 7. 约定（请一起遵守）

- 不要推送到 `main`，不要改使用者的设备配置、不要装证书。
- 订阅链接、节点信息、密钥不进任何文件、日志、报告。
- 图标只引用 `ixxooxo-alt/icon` 里已有的图。
