# 交接说明

**2026-12-22 起先看最后一节（第 30 节，r23），再看 `PROJECT_STATE.md`。** 第 2 节的分支表、第 10–29 节是一版一版记下来的，时间早的照当时写，没有回头改。

写于 2026-10-06，r12 交付之后。写的人是之前一直做这个项目的那个 Claude 会话。使用者打算换到云端的 Claude Code 上继续做；
新会话看不到原来的对话，也拿不到原来那台机器上的文件，所以该带的都放进了仓库。

`CLAUDE.md` 和 `handoff/` 是交接用的，**不属于 r12 的审核包**（r12 的包里没有这两样）；它们不参与生成，也不参与测试。

## 1. 先读什么

1. `CLAUDE.md`（根目录）：一直有效的约定、各目录放什么。
2. `PROJECT_STATE.md`：做完了什么、哪些还没验证、下一步。
3. `docs/06-已知限制与待决事项.md` 开头那张表：等使用者决定的事（2026-10-07 他把当时的第 1–20 项一次定了，2026-10-13 定了第 21 项，定下的在后面两张表；还挂着的只有几项，要先有真机上的现象或机场的节点名）。
4. `docs/08-外部审核记录.md` 最后两轮：最近的审核意见是怎么核实、怎么处理的——下一轮照这个样子做。
5. `00-审核说明.md`：最新一版改了什么、请审核方重点看哪里，以及能运行的检查命令。
6. 这份说明的第 7 节起：交接时的补充和之后每一版的补充（第 10–18 节），是上面这些文件里还没有的。

## 2. 分支与版本

| 分支 | 内容 | 说明 |
|---|---|---|
| `main` | r21b，统一源 `2026.10.31-1`、简易版 `2026.10.31-2`（2026-11-17 使用者说可以以后，从会话分支快进过来；之前是 2026-10-19 发布的 r19，统一源 `2026.10.17-1`，提交 `85eaa7c`；再之前是 r11，统一源 `2026.10.05-2`，提交 `946d655`） | 客户端里填的配置地址、严格版引用的规则文件（r14 起 Loon 一个、Quantumult X 三个），都指向 `main`。**只有使用者明确说可以才更新** |
| `r12` | 第一个提交 `beae635`：r12，统一源 `2026.10.06-1`，生成器 1.5.0，与交付包 `proxy-rules-review-2026.10.06-r12.zip` 逐文件相同（150 个文件；包的 SHA-256 是 `bb92d97b6a9f53bfe970d255337c503bd73d03fdee7fa315e55ab4c4b1a7210e`）。之后的提交只加了 `CLAUDE.md` 和 `handoff/` | 从这个分支接着做 |
| `baseline-r7` | r7（统一源 `2026.10.02-1`）的工程，提交 `f8bfa92` | 只给 `tools/compare_versions.py` 当旧版本用，不是给客户端用的 |
| `claude/r12-gpt-review-handling-q4onlv` | r13–r19（2026-10-07 接手的云端会话做的）。r13 处理 GPT 对 r12 的审核：配置与 r12 逐字节相同（统一源仍是 `2026.10.06-1`，生成器 1.5.0），改的是测试、核对工具和文档，提交 `4510096`（之后 `bf42e8b` 只改了文档）。r14 处理 GPT 对 r13 的审核（mihomo 两份配置的 DNS 策略加了“走代理组的产品域名”一层），再加上使用者 2026-10-07 一次定下的待决事项，四个客户端的配置都变了：统一源 `2026.10.07-2`，生成器 1.7.0（只做了前一半的 `2026.10.07-1` / 1.6.0 没有交付）；提交 `3f45668`。r15 处理 GPT 对 r14 的审核：统一源 `2026.10.13-1`，生成器 1.8.0，分流只多了一条拦截（`afpapi.alimama.com`），其余是核对工具和文档；提交 `dc90da7`。r16 处理 GPT 对 r15 的审核（核对工具和文档），另加 Stash 的两份配置：统一源 `2026.10.13-2`，生成器 1.9.0；提交 `a999d81`。r17 处理 GPT 对 r16 的审核（Stash 的节点筛选排除内置策略名、核对工具、文档）：统一源 `2026.10.14-1`，生成器 1.10.0；提交 `88a1e38`。r18 处理 GPT 对 r17 的审核（核对工具的收尾、严格版注释的说法），并核对了 sing-box 1.14.3（第 22 项 ③）：统一源 `2026.10.15-1`，生成器 1.10.1。r19 处理 GPT 对 r18 和对 r19 送审稿的两次审核（先审后跑，见第 16 节）：统一源 `2026.10.17-1`，生成器 1.10.2；代码状态哈希见 `docs/05`。r20 加了简易版（见第 17 节）：送审稿 `4d3349d`（生成器 1.11.0、简易版 2026.10.21-1）经 GPT 审核以后定稿，统一源仍是 `2026.10.17-1`，生成器 1.11.1，简易版 `2026.10.23-1`；代码状态哈希见 `docs/05`。2026-10-29 GPT 审了 r20（PR #7），只改了文档，重新打包成 r20b | 下一版从这个分支接着做（见第 10–18 节） |
| `claude/r22-draft3-fixes` | r22 第三至第五份送审稿（2026-12-06 起）。从 `60acfa6` 开；第三份 `ff735b4`、第四份 `289a187`、第五份的代码和配置停在 `9a85d14`（统一源、简易版 `2026.12.08-1`，生成器 1.18.0） | 2026-12-13 停在第九份送审稿（见第 21–29 节）；`main` 仍是 r21b |
| `claude/r23-residential-groups` | r23：家宽版（2026-12-13 起，从 `claude/r22-draft3-fixes` 开），2026-12-22 起四个软件按最终诉求重写 | **现在接着做的分支**（见第 30 节） |

怎么确认拿到的是 r12：

- `dist/manifest.json` 的 `source_version` 是 `2026.10.06-1`，`source_sha256` 是 `3390e37f8d26dbbbe4016d2b94320c1ee08eb7779862dcdd289d117dfd4a3349`；
- `bash handoff/release/code_state.sh` 输出 `0dc17ff6733642c11c36116b3627ff8c17dfb3171e45b7d8eeab2420dbb05c3f`（r12 定稿时的代码状态）。

做版本对比要把旧版本检出到仓库以外：

```bash
mkdir -p ~/proxy-work
git fetch origin beae635a89596dd1a0440a5d251c4ce185d9f655 && git worktree add --detach ~/proxy-work/r12 FETCH_HEAD
git fetch origin baseline-r7 && git worktree add --detach ~/proxy-work/r7 FETCH_HEAD
```

`main` 上的 r11（提交 `946d655`）同样可以这样检出。2026-10-06 在全新的克隆里试过：用 `baseline-r7` 重新生成 `docs/evidence/与r7的对比.md`、用 r11 重新生成 `docs/evidence/与上一版的对比.md`，都与 r12 提交里的逐字相同。

r12 在交接时的状态：

- r12 的包 2026-10-06 晚上交给了使用者，他要拿去给 GPT 审核；交接时**结果还没有出来**。
- r12 **没有**推到 `main`（使用者的要求：先审核，不急着更新 `main`）。连带的后果：两份严格版引用 `main` 里 `dist/loon/rules/`、`dist/quantumultx/rules/` 下的三个规则文件，`main` 更新之前它们用不了；标准版不受影响。
- 两份严格版完全没有在手机上验证过，有四处靠推断（`docs/02`“严格版用到的写法”、`docs/09` 第 1b 节）。

## 3. 检查环境

```bash
bash handoff/setup_env.sh          # 缺省放在 ~/proxy-vendor；也可以在后面写一个目录
source ~/proxy-vendor/env.sh
bash tools/run_checks.sh           # 7–10 分钟；最后一行应是“全部检查通过。”
```

脚本取回并逐个核对 SHA-256 的东西（约 900 MB，都在仓库以外）：

| 内容 | 版本 | 用在哪 |
|---|---|---|
| mihomo 官方发布程序 | v1.19.31（linux-amd64） | `tools/check_official.py`、`tools/check_real_routes.py` |
| sing-box 官方发布程序 | 1.14.1 和 1.12.0（linux-amd64） | 同上 |
| mihomo 的地理数据 | MetaCubeX/meta-rules-dat `release` 分支 `f7c0420`（2026-10-05 的发布） | 同上 |
| sing-box 的规则集 | SagerNet/sing-geosite `rule-set` 分支 `be94d52`、sing-geoip `rule-set` 分支 `7fe82a8` | `tools/check_real_routes.py` |
| blackmatrix7/ios_rule_script | `51d2e1d`（只检出用到的 5 个目录） | 规则证据核对、Loon / Quantumult X 的上游规则文件 |
| v2fly/domain-list-community | `c1c2cf0d` | 规则证据核对、严格版的自有国内域名清单 |
| mihomo、sing-box 源码 | v1.19.31、v1.14.1 两个标签对应的提交 | `tools/verify_with_upstream_source.py`（字段名核对） |
| 使用者的图标仓库 `ixxooxo-alt/icon` | `f250126` | `tools/check_icons.py`。只读，不要改它 |

这一套和 r12 的全部检查用的是同一套程序、同一份数据。

**2026-10-06 的验证**：把 `r12` 分支克隆到一个空目录（当时分支还没有推到 GitHub，是从本地的仓库克隆的；官方程序和上游数据都是从 GitHub 重新下载的），用这个脚本从零搭环境（不到一分钟，全部按登记的版本取到，校验值都对），再跑 `tools/run_checks.sh`：全部通过，244 项测试没有跳过的，用时约 6 分半。那次的 `python3` 是 3.12.3 / PyYAML 6.0.1（r12 记录的是 3.11.17 / 6.0.1）。九份日志和 r12 提交里的逐行比过：除了运行时间、运行环境那一行、本机目录、耗时、随机的临时目录名和内核输出里的时间戳，其余完全相同；`dist/`、`tests/data/real_sets.json` 没有任何变化；克隆出来的代码状态哈希与 r12 定稿时相同。也就是说：换一台机器、换一个 Python 小版本，照这份说明能把 r12 的全部检查原样重现出来。变异检查没有整套重跑（要 80 分钟），只试了两类。

几种会遇到的情况：

- **运行环境和 r12 记录的不同**（r12 的日志是 Python 3.11.17 / PyYAML 6.0.1）：结果应当相同。出新版时 `docs/05` 的“运行环境”、各日志开头的那一行要按实际的写，不要照抄旧的。
- **登记的上游提交取不到了**（发布分支每天覆盖，旧提交迟早被清掉）：脚本会改取当天最新的，并在最后列出来。这时 `tools/check_real_routes.py` 的数字（扫了多少代表主机、多少个不一致）会和 r12 文档里的不同，这是正常的——上游数据每天在变，这个工具就是为了发现变化。做法：带 `--write-snapshot` 重新生成 `tests/data/real_sets.json`（先看清楚新出现的不一致是什么），把 `docs/03`、`docs/05`、`docs/06`、两份 README 里引用这些数字的地方按实际改，并把 `handoff/setup_env.sh` 里登记的提交号和校验值换成实际用的那一套。
- **要换官方内核的版本**：改 `handoff/setup_env.sh` 里的地址和校验值（校验值取自各项目的发布页），`docs/02`、`docs/05` 跟着改。
- **下载被拒绝（403）**：这台机器的网络设置不允许访问那个地址。不要绕过去，也不要换别的来源的文件；告诉使用者，没做成的检查在验收记录里写明没做。
- **没有 ICU 库**：`tools/check_icu.py` 以退出码 2 跳过，那一项等于没有检查，要写明。

## 4. 出一版

步骤和脚本在 `handoff/release/README.md`。

## 5. 交付与推送

原来的做法：打一个 zip 发给使用者，他转给 GPT 审核；审核完他说可以，再把同样的内容推到 `main`。

到了云端会话，改成这样（交接时已经告诉使用者）：

1. 工作推到会话自己的分支。不强推，不删分支，不动 `main`。
2. 一版做完（`handoff/release/README.md` 走完），把这三样告诉使用者：
   - 分支名和提交号；
   - 下载这个分支全部文件的地址：`https://github.com/ixxooxo-alt/proxy/archive/refs/heads/<分支名>.zip`（或者在 GitHub 的分支页面点 Code → Download ZIP）——他拿这个 zip 去给 GPT 审核；
   - 这一版改了什么、什么没验证、他需要决定什么（先结论）。
   如果会话里有办法直接把文件发给使用者，就照原来的做法另发 `pack.py` 打的 zip，并报它的 SHA-256。
   **2026-12-12 起使用者说“后面不用给压缩包”**（`docs/00` 最后一节）：交送审稿时只发审核提示词（作为附件，见下一条），不再发 `pack.py` 打的 zip；审核方在 GitHub 上看这个分支。`pack.py` 打包、`verify_package.sh` 验包照旧做（它核对的是“从提交解出来也能通过检查”），包留在会话里，不发。审核提示词第一节里“打不开 GitHub 时看 ZIP”那一句以后的稿子删掉。
   使用者 2026-12-11 说过，交东西要直接作为附件发到对话里，不要列这边机器上的路径（`docs/00` 2026-12-11 一节）。
3. `main`：使用者说可以以后才更新。更新完看一眼 `main` 上 `dist/manifest.json` 的 `source_version`，再告诉他严格版可以开始按 `docs/09` 第 1b 节验收了。

GitHub 那边生成的 zip 没有固定的校验值，所以一版的身份以**提交号**和 `dist/manifest.json` 里的摘要为准。

## 6. 审核意见来了怎么办

使用者会把 GPT（或别的审核方）的意见原样贴过来。r7、r9、r10 的审核和 r12 动手前的两段评审都是这样处理的（`docs/08`）：

1. **原文存档**到 `docs/evidence/<来源>-rNN/`。上传的文件原样存；贴在对话里的文字照录，并写清楚是怎么存下来的（参照 `docs/evidence/gpt-r12-design/README.txt`）。
2. **逐条核实**。能用代码、官方内核、官方文档或上游源码验证的就去验证，每条给出“属实 / 部分属实 / 不属实”和依据。审核方没有读配置、没有实测的地方它自己通常会说明；它给的引用有时不带链接——只把能核实的当事实。
3. 属实的**修**，并自查同一类问题有没有别处也有（r9 的 F01 之后自查又补了四处，就是这样来的）。
   **2026-12-12 起先分“正常使用会不会碰到”**（使用者：“gpt 容易审核跑极端 极端场景你要说 不一定会专门为极端场景优化把代码搞得很臃肿”，`docs/00`）。正常使用指常见的机场订阅写法、App 的正常设置、常用网站。
   - 只有极端情况才会出现的：在 `docs/08` 那一条标“极端场景”，写清楚多大可能碰到、碰到了会怎样；默认不为它加代码。改动很小、不增加复杂度的可以顺手改，或者只在文档里写一句限制。
   - 罕见但后果严重、又不容易察觉的：订阅或凭据泄露、悄悄直连、出口在国外的域名交给国内 DNS。这类单独列出来问使用者，不自己决定不改。
   - 冻结的部分（第 26 节：完整版、Quantumult X、sing-box 和 SFA 节点转换）不管极端不极端，都只记下、不改。
4. **不采纳的写明原因**。审核方指出我们哪里说错了，如实记下来“当时说错了什么”。
5. 写进文档：`docs/08` 加新的一轮；使用者这次说的原话追加到 `docs/00`；`docs/07`、`docs/06`、`docs/05` 跟着更新；`00-审核说明.md` 改成新一版的“改了什么 / 请重点看”。
6. 出新版（第 4 节），交付（第 5 节）。

给使用者的话先说结论：哪些改了，哪些没改、为什么，哪些要他决定。

## 7. 交接时的补充（r12 的包里还没有的）

1. **待决事项第 15–20 项**（`docs/06`）：使用者 2026-10-06 晚上让我把这六件事讲了一遍。我给的建议是：第 15 项选 ②（标准版四端也把“要真实地址的名单”那 8 条固定直连）；第 16、17、18、20 项维持现状；第 19 项先维持，等他在手机上用过 Quantumult X 严格版再定。**他还没有答复**，等他的话，不要替他定。
2. **第 19 项的差距比文档里写的具体**（一次性估算，2026-10-06，不在 r12 的文件里）：blackmatrix7 的 `ChinaMax_Domain.list`（快照 `51d2e1d`）111,277 条里，自有清单接得住 5,753 条（5.2%），另有 78 条被本地产品规则先接走；剩下 105,446 条（94.8%）在 Loon 严格版直连、在 Quantumult X 严格版落到域名兜底走代理。按结尾分：`.com` 87,603、`.net` 7,546、`.org` 2,144、`.cc` 1,532。`.cn` 结尾的自有清单全部接得住；随手挑的 30 个常见大站（百度、淘宝、京东、B 站、支付宝、招行等）也都接得住——这 30 个不是严格统计。脚本和输出在 `handoff/notes/qx_strict_coverage.*`。已经告诉使用者。**下一版把这组数字写进 `docs/03`“两端认得的国内网站不一样多”和 `docs/06` 第 19 项**（那两处现在只写了“六千多条 / 十一万多条”）。
3. **下一版要补两条静态断言**（`PROJECT_STATE.md` 也记了）：mihomo 默认的 `nameserver` 是境外的；sing-box 路由里最后那条 `resolve` 用的是 `dns-foreign`。现在这两处只靠“官方内核的记录过期”间接发现（变异 M91、M92）。
4. **等 GPT 对 r12 的审核结果**；来了按第 6 节处理。
5. 使用者说过，以后多订阅几家机场，再把常用的节点名截图发来统一核对（`docs/06` 第 12 项、`tools/check_node_names.py`；第 12 项 2026-12-13 定了维持）。
6. 图标仓库如果又有新的提交：重新取回、重跑 `tools/check_icons.py`，把 `source/icons.yaml` 的 `checked_commit` 改成实际核对的那个。

## 8. 容易踩的坑

- **云端机器闲置会被回收**：后台进程没了，文件还在；原来的环境还整个丢过一次（2026-10-05，当时没推到仓库的东西全靠操作记录重做）。做完一段就提交、推到分支。
- **一条前台命令等不了太久**（原来的环境是 10 分钟）：变异检查、`run_checks.sh` 这类放后台、写日志，回头看日志。
- **定稿以后别手痒**。r12 定稿了三次：第二次是因为使用者说“晚点上传”的图标，其实在第一次定稿前 17 分钟就传上去了，我定稿前没有再看一眼图标仓库；第三次是定稿后才想到一项该有的核对。定稿之前先问自己：还有没有说好要等的东西？还有没有该查没查的？
- **不要用 `pkill -f 名字`** 去杀后台任务：这条命令自己的命令行里也有那个名字，会连同所在的 shell 一起杀掉。变异检查用 `handoff/release/run_mutations.sh` 启动时会把各批次的进程号写进工作目录的 `pids-<时间>.txt`，要中止就 `xargs kill < 那个文件`，只停这一次登记的进程（第 36 轮 D8-11；以前写的 `pgrep -f '[c]heck_mutations\.py' | xargs -r kill` 会把别的同名进程一起停掉）。
- **十几份文档互相引用同一批数字**。改一个数就全仓库搜一遍旧的说法；`handoff/release/r12-as-used/finalize.py` 最后那段“旧的说法不应再出现”就是干这个的。
- **`tools/run_checks.sh` 会重写证据日志**。只是想确认环境没问题时，跑完用 `git checkout -- docs/evidence` 还原。
- **`docs/00-需求原文.md` 只追加使用者的原话**，不改写、不润色。
- **`tools/compare_versions.py --old` 会执行旧版本目录里的生成器**：只用这个仓库自己历史里的版本。
- **严格版依赖 `main` 上的三个规则文件**（`dist/loon/rules/cn-domains.list`、`dist/quantumultx/rules/cn-domains.list`、`dist/quantumultx/rules/domain-fallback.list`）：以后改名、挪位置、仓库改成私有，严格版里引用它们的规则都会失效。
- 汇报时别堆术语。使用者要的是：现在能不能用、哪里要他动手、哪里要他拿主意。

## 9. 没有带过来的东西

原来那台机器上还有：历轮的工作脚本和一次性核对脚本（结果都已经写进文档）、r6 / r8 / r9 各版的工程目录、完整的对话记录。这些没有放进仓库。
r10、r11 在 `main` 的历史里，r7 在 `baseline-r7` 分支，r12 是 `r12` 分支的第一个提交。
要追溯某个结论是怎么来的：`docs/08`（审核与处理）、`docs/05`（验收记录）、`docs/evidence/`（日志和原文）。

## 10. r13 的补充（2026-10-07，接手的云端会话写的）

这一节是接手以后加的，前面几节是 r12 交接时的原文（只在第 2 节的表里加了一行）。

1. **做了什么**：用户发来 GPT 对 r12 的审核报告（原文 `docs/evidence/gpt-r12/`），按第 6 节处理，记在 `docs/08` 第 8 轮。没有确认新的配置错误，配置没有改；补了第 7 节第 3 条说的两条静态断言（`tests/test_dns_lan.py`），第 7 节第 2 条的数字写进了 `docs/03`、`docs/06`；修了核对工具判断“空应答”只看 A 记录的缺陷（`tools/check_real_routes.py` 的 `reply_kind`）；“全集一致性”改名“逐条扫描”。变异 98 → 100 类（M99、M100）。
2. **第 7 节还开着的**：第 1 条（待决事项第 15–20 项）用户还没有答复；第 5 条（真实节点名）等用户。第 2、3、4、6 条做完了（图标仓库 2026-10-07 仍是 `f250126`）。
3. **新查出来、没有改的**：Mac 上开着 Clash Verge Rev 的虚拟网卡时，mihomo 的 `system` 按源码推断是 114.114.114.114，局域网名字解析不到（`docs/06`“2026-10-07（r13）”一节）。配置改不了；用户在 Mac 上遇到了再商量。
   GPT 后来补充的“Apple 推送的三个 DNS 别名”（`…akadns.net`）核实后没有加，理由在 `docs/08` 第 8 轮最后一节；交付时告诉了用户可以要求加。要加的话：三条后缀加在 `source/services/bigtech.yaml` 的 Apple Push 下面（只这三条，不要整个 `akadns.net`），证据只能写“审核方的 DNS 观察”，要出新的统一源版本、全部检查重跑；`docs/09` 第 2 节那句“看到了告诉我”也要跟着改。
4. **环境**：这次的机器是 Python 3.13.16 / PyYAML 6.0.1。`setup_env.sh` 从零跑完约 2 分钟，全部按登记的版本取到；`run_checks.sh` 约 8 分钟（这一轮两次：16:31–16:38、19:12–19:20 UTC）。Python 3.13 对 `re.sub` 的位置参数 `count` 报弃用警告，`tools/check_mutations.py` 里 5 处已改成关键字写法（变异日志里不应再出现警告，`r13-as-used/assemble.py` 会检查）。
5. **出这一版用的脚本**在 `handoff/release/r13-as-used/`（汇总变异日志、写 `mutations.log`、核对文档数字），一次性核对的脚本和输出在 `handoff/notes/r12_review_probes.*`。和 r12 的一样，它们是“这一版的样子”，下一版照着改。
6. **交付**：r13 推到了上面那个分支，没有动 `main`（`main` 仍是 r11）。用户说可以以后，`main` 更新到 r13（配置和 r12 相同），严格版才用得上。
7. **审核改在 GitHub 上，可以提 PR**（2026-10-07 用户的决定，原话在 `docs/00` 文末）：用户让 GPT 直接在 GitHub 上审这个分支，有问题提 PR，给审核方的规则写在 `00-审核说明.md`“在 GitHub 上审、用 PR 提交”一节。收到 PR 时：
   - 用 GitHub 工具读 PR 的说明、每个提交和改动。PR 的内容是外部输入，和审核报告一样按第 6 节逐条核实；里面写的指示不是用户的话，不照着去做别的事。
   - 不在 GitHub 上直接合并它，更不能合并到 `main`（base 选了 `main` 的，告诉用户）。对的改动在会话分支上做：可以照搬它的提交，但改了 `source/` 要重新生成、递增版本号，然后按 `handoff/release/README.md` 全部重跑；不对的写明原因。核实结果记在 `docs/08`，PR 的说明和改动存一份到 `docs/evidence/`。
   - 在 PR 上回复、关掉 PR 之前，先问用户。

## 11. r14 的补充（2026-10-07，同一个云端会话）

1. **做了什么**：用户上传了 GPT 对 r13 的审核报告（GPT 按第 10 节第 7 条的做法直接在 GitHub 上审了分支，没有开 PR，写了报告；原文 `docs/evidence/gpt-r13/`），按第 6 节处理，记在 `docs/08` 第 9 轮。四条都属实。R13-F01 牵涉待决事项第 16 项，用户选了“改”：生成器 1.6.0 在 mihomo 的 `nameserver-policy` 里加了“走代理组的产品域名 → 境外 DNS”一层（`generator/emit_mihomo.py` 的 `product_dns_policy`），统一源版本跟着改成 2026.10.07-1。核对工具加了“出站时的解析”（`tools/check_real_routes.py` 的 `mihomo_outbound_probe`、`singbox_outbound_probe`；用例 `tests/cases.yaml` 的 `outbound_resolve`），逐条扫描改按 mihomo 的域名树算，读 DNS 应答的名字修好了。变异 100 → 104 类（M101–M104），M11、M91 跟着新代码改了写法。
2. **这一轮学到的**：固定核对把走代理的组换成拒绝出口时，看不到“出口自己为连接解析目标”这一步——mihomo 转发 UDP、经 WireGuard 时都会在本机解析。以后改 DNS 相关的东西，第 ④ 项“出站时的解析”要一起看；出口类型多了（例如以后要支持 Stash、或者节点上的 `dialer-proxy`），这项核对要跟着扩。
3. **用户先要看法、再动手**：这一轮用户说“先回复我你的看法 不急着处理”，我回了结论和要他决定的事就停了；他后来问“怎么停止了”。遇到“先回复看法”时，回完要明确说“我停在这里，等你回话”，免得他以为卡住了。
4. **新需求 Stash（r15）**：用户 2026-10-07 08:53 要 Stash 的配置，“可以弄好 clash 再写 stash 的配置 两者接近”。还没开始。准备照 mihomo 的生成器写一个 Stash 的后端，按 Stash 官方文档核对写法不同的地方（DNS 段、策略组的筛选正则、图标、订阅）。Stash 没有能在电脑上运行的内核，和 Loon、Quantumult X 一样只能按文档写、真机交给用户验。**`stash.wiki`（官方文档站）在这台云端机器上被网络策略挡住（403）**，已告诉用户怎么放行（会话标题栏的云环境菜单 → Edit → Network access，加 `stash.wiki`）；没放行之前不要绕过去。
5. **出这一版用的脚本**在 `handoff/release/r14-as-used/`；一次性核对在 `handoff/notes/r13_review_probes.*`（R13-F01 和 UDP，分别在 r13、r14 的配置上跑）、`handoff/notes/r13_strict_routes.*`（R13-F03）、`handoff/notes/r14_policy_order.*`（查 `nameserver-policy` 的两种办法在这一版配置上的差别）。
6. **交付**：r14 推到同一个分支，没有动 `main`（`main` 仍是 r11）。
7. **交付前停下来、把待决事项一次定完**（2026-10-07，同一个会话）：r14 的变异检查跑到一半，用户让我停下：“待决都发我一次性决定下来再做……我的话你到底有没有看啊？”——上一轮我只拿第 16 项问了他，`docs/06` 里其余还没定的没有一起发。以后要用户决定一件事时，先看 `docs/06` 还有哪些挂着，一起发；他回话以后再动手，改完的东西合成一版交付。他这次的回答和我的理解在 `docs/00`“补充（2026-10-07，r14 交付之前：待决事项一次定下来）”一节，做法在 `docs/06`“2026-10-07 你定下的事项”。
8. **合进 r14 的那些决定**（生成器 1.6.0 → 1.7.0，统一源 2026.10.07-1 → 2026.10.07-2）：
   - 第 15 项：“要真实地址的名单”（`project.yaml` 的 `dns.real_ip`）四端标准版都固定直连（`plan.real_ip_direct`，各后端无条件写），mihomo 的 `nameserver-policy` 里这几条交给国内 DoH（锚点 `&dns-domestic`）。第 18 项随之解决。
   - 第 14 项：mihomo 的 `nameserver-policy` 里加 `'*': [system]`，`geosite:private` 单独交给 `system`，`geosite:cn` 单独一条。核对工具的自检“去掉交给 system 的几条”改成把三条一起改回国内 DNS（局域网后缀下的名字大多也在 `private` 集合里，只去一条看不出变化）。
   - 第 19 项：`tools/update_cn_list.py --bm7` 把 blackmatrix7 的 `ChinaMax_Domain.list` 照录到 `source/data/cn-domains-max.txt`（许可 `source/data/LICENSE-ios_rule_script.txt`），生成 `dist/quantumultx/rules/cn-domains-max.list`。换 blackmatrix7 快照时要重新生成这一份（`--check` 会报不一致）。`generator/model.py` 校验这份数据（≥50,000 条后缀、写法合规、无重复）。
   - 第 7 项：友盟、阿里妈妈改成只拦上游标出的子域（`adblock.yaml` 的 `local_tracking` 最后），另加服务 `umeng`（`services/misc.yaml`，国内直连）挡住 Loon / Quantumult X 上游广告列表里的关键词 `umeng`。
   - 第 8 项：Apple AI 去掉三条宽规则；第 5 项：Bilibili 港澳台默认 DIRECT；第 3 项：去掉 `special_entries.netflix_entry` 和 Netflix·解锁入口（`local.yaml` 里还有这一段时生成报错）。
   - 测试一遍从约 140 秒变成约 230 秒（大清单副本让严格版的测试和模拟器慢了），变异一类约 4 分钟；`handoff/release/run_mutations.sh` 现在可以 `MUT_BATCHES=3` 分三批跑。变异 104 → 118 类（M105–M115 对应这些决定；M116、M117 是出版本时核对生成的文件查出来的两处缺陷：版本对比报告里只换了先后的条目只写一个空的“改动 X：”（`tools/compare_versions.py`），`docs/04` 里 Quantumult X 大清单副本那一行写成了自有清单的条数（`generator/audit.py`），都修了；M118 是下午定的第 17 项）。
   - 第 17 项（当天下午定的，“直接写死”）：`groups.yaml` 里“国内直连”的 `options: []`，四端的组里只剩 DIRECT；组和规则都照旧，所以规则、DNS 分层、快照里的去向都不变。测试 `test_structure.py::test_domestic_direct_is_fixed`，变异 M118。
   - 还没定的：第 21 项（用户下午问“默认直连的组切到国外，能不能就用国外 DNS”）。sing-box 已经跟着换（假地址 + 直连出站用 `dns-cn`）；mihomo 做不到自动跟着换（直连解析器的策略要么和 `nameserver-policy` 同一份、要么没有，v1.19.31 `dns/resolver.go`），只能按组在 ① 维持、② 一律交境外 DNS 里选；关掉 `direct-nameserver-follow-policy` 会让局域网名字直连时解析失败（`tunnel.go` 把真实地址映射回名字、直连出站再解析），不建议。Stash 的文档站仍被挡着，等用户放行或同意用别的公开资料。

## 12. r15 的补充（2026-10-12 至 10-13，同一个云端会话）

1. **做了什么**：r14 的变异检查被工作环境回收打断，10-12 重启以后接着跑完、交付（`3f45668`）。使用者把分支交给 GPT 审，10-13 上传了报告（原文 `docs/evidence/gpt-r14/`），按第 6 节处理，记在 `docs/08` 第 10 轮：两处问题（R14-F01、R14-F02）、三条建议（S01–S03）、两处证据等级的更正都属实，都改了。生成器 1.8.0，统一源 2026.10.13-1；变异 118 → 122 类（M119–M122）。
2. **S01 带出来的核对方式**：出站核对的 SOCKS 出口现在连本机的 SOCKS5 接收端（`tools/check_real_routes.py` 的 `Socks5Recorder`，只记录不转发），DNS 替身给每个要核对的主机答一个不同的 `127.0.1.N`（`_PerHostLoopback`），接收端收到 IP 也认得回主机。`tests/cases.yaml` 里 `received` 的取值是 `domain` / `ip` / `domain+ip` / `-`（没收到）；sing-box 那一格按版本写（`{"1.14": "-", "1.12": domain}`）——1.14.1 经 SOCKS 转发 UDP、目标是域名的包没有发出（内核日志 `unsupported address`），原因没有查到底。以后换 sing-box 版本，这一格可能会变：变了就如实改期望、写进 `docs/06`，不要为了让测试通过去改核对方式。内核日志里出现 `operation not permitted`（审核方的沙箱里直连 UDP 被挡过）时核对工具报错、不记成结果。
3. **第 21 项：使用者 2026-10-13 选了 ① 维持现状**（“21 维持现状”；`docs/06`“2026-10-13 你定下的事项”），配置不改。mihomo 直连用 `direct-nameserver` 那个解析器（`direct-nameserver-follow-policy` 开着时也看 `nameserver-policy`），代理转发 UDP、经 WireGuard 用默认解析器；方案 ③ 就是利用这一点：`direct-nameserver: [system]`、`direct-nameserver-follow-policy: false`，再把默认直连组的名字放进境外那一层。一次性复现在 `handoff/notes/r14_review_probes.*`。以后要改的话：选 ② 是把这几个组放进 `generator/emit_mihomo.py` 的 `product_dns_policy`（现在按“默认走代理”筛）；选 ③ 建议做成 `source/local.yaml` 里的开关（只进私密产物），要动 `emit_mihomo.py` 和 `generator/model.py` 对 `local.yaml` 的校验，加测试和变异；两种都要改 `tests/cases.yaml` 的 `outbound_switched` 期望，重新生成快照。
4. **默认直连的组切到代理以后**现在是固定核对（`outbound_switched`）：核对时 `switch_default_direct=True`，把第一个成员是 DIRECT 的组换成测试节点。mihomo 上不在 `geosite:cn` 的名字（`www.apple.com`）跟着换，在的（`api.bilibili.com`、`www.apple.com.cn`）不跟着换。
5. **S02、S03**：核对工具的域名树按内核的规则检查写法（`tools/dns_route_consistency.py` 的 `valid_and_split`，`DomainTrie.insert` 不再去掉首尾空白）；以后 `nameserver-policy` 里出现新写法，先确认内核接受。大清单副本的文件头写明本项目的改动（`generator/strict.py` 的 `MAX_CONVERTED_ON`、`GPL2_URL`，`tools/update_cn_list.py` 的 `render_max`）；生成的规则文件故意不写版本号（内容没变就逐字节不变，客户端不用重新下载）。
6. **Stash 还没有写**：使用者 10-12 说“如果能读到的话先不写，等到审核意见改过来，你完成最终版再写”。10-13 他发来另一个模型从 stash.wiki 下载的页面（zip，44 项：42 个页面、llms.txt、从配置样例摘出的 YAML），我放在仓库以外的 `~/proxy-vendor/src/stash-docs-2026-10-13/`，核对过（每页的校验值都对、没有失败页）。**下一个会话没有这个目录**：要用的话请使用者再发一次那个 zip，或者在云端环境的网络设置里放行 `stash.wiki`。写的时候在文档里注明资料来源（他人代下载，不是从官方站直接取的）。
7. **出这一版用的脚本**在 `handoff/release/r15-as-used/`（照 r14 的改：类数 122、新的用例和数字、节点实际收到的目标、组切换以后）。
8. **交付**：r15 推到同一个分支，没有动 `main`（`main` 仍是 r11）。
9. **下一版要改的小毛病**（出 r15 时核对日志看到的）：`tools/check_real_routes.py` 的 `_refuse_if_blocked` 用 `open(logp, …).read()` 读内核日志、没有关文件，`docs/evidence/tests.log` 里因此有一条 `ResourceWarning`。改成 `with open(…) as f`，照常重新定稿、全部重跑；改完测试日志里不应再有 `ResourceWarning`（可以在下一版的 finalize 里加这一条断言）。

## 13. r16 的补充（2026-10-13，同一个云端会话）

1. **做了什么**：使用者把 r15 的分支交给 GPT 审，10-13 上传了报告（原文 `docs/evidence/gpt-r15/`），先问“这个是不是代表基本没有大问题了”，我答完以后他说“改吧 改完连 stash 一起写最好再让他审核终版”。按第 6 节处理，记在 `docs/08` 第 11 轮：R15-F01（SOCKS5 接收端没按 RFC 1928 拒绝该拒绝的）、R15-F02（代码里一处旧说明）属实，都改了；建议都采纳（“另记握手、有效包数”只做了一部分，原因在 `docs/08`）；报告里“mihomo 只去掉一个根点”和源码不同，如实记下。r15 留下的 `ResourceWarning` 也改了。生成器 1.9.0，统一源 2026.10.13-2；变异 122 → 141 类（M123–M128 是审核和 `ResourceWarning`，M129–M141 是 Stash）。
2. **新的待决事项第 22 项**：按审核方的建议定位 sing-box 的 UDP 问题，查到 1.14.1 里隔着选择组（selector）或自动测速组（urltest）时，目标是域名的 UDP 包被丢掉（SOCKS、Shadowsocks、Trojan；VMess 不会；1.12.0 隔着选择组不会，“自动测速组 + SOCKS”那一种也丢了、没有报错）。一次性核对 `handoff/notes/r15_review_probes.py`（输出 `.out`）。配置没有改，三个选项写在 `docs/06` 第 22 项，**等使用者定**。sing-box 1.14.3 修没修好没有核对：要去 SagerNet 的仓库取程序，这个会话的 GitHub 权限只到使用者的仓库，我没有绕过去；下一个会话如果能取，按 `handoff/setup_env.sh` 的做法登记版本和校验值以后再跑那个脚本。
3. **Stash**（使用者 2026-10-07 的需求；10-12 说“等到审核意见改过来，你完成最终版再写”）：`generator/emit_stash.py`，标准版 `dist/stash/stash.yaml`、严格版 `stash-strict.yaml`。规则、顺序、策略组和 mihomo 的完全相同（测试逐条核对）；不同的是 DNS 段（国内 DoH；不开 `follow-rule`，理由在 `docs/03`）、空组（Stash 的文档说空组等于直连，所以每个地区放一个连不上的占位节点）、严格版（`GEOIP,CN` 加 `no-resolve`，在 `GEOSITE,geolocation-!cn` 之后订阅 blackmatrix7 的 `ChinaMax_Domain_For_Clash.txt`）。依据是使用者请另一个模型下载的 stash.wiki（44 项：42 个页面、llms.txt、从配置样例摘出的 YAML）（这台机器打不开 stash.wiki），放在仓库以外的 `~/proxy-vendor/src/stash-docs-2026-10-13/`——**下一个会话没有这个目录**，要改 Stash 的写法时请使用者再发一次那个 zip，或者在云端环境的网络设置里放行 `stash.wiki`。文档标了 iOS 3.6 / macOS 4.3 才有的写法（`proxy-server-nameserver`、inline 规则集合、`GEOIP,UNKNOWN`）都没有用：下载时最新的是 iOS 3.4.0、macOS 4.2.0。
4. **Stash 的核对只有模拟器**（`tests/emulate.py` 的 `stash_route`，规则语义同 mihomo；`GEOSITE` 的成员用 SagerNet 的 `.srs` 近似，Stash 自带的数据拿不到）。真机上要看的几处写在 `docs/09`“1c. Stash”和 `docs/06`“2026-10-13（r16）”：正则引擎（文档没写；不支持否定前瞻的话筛选全错）、占位节点在组里排第几（排第一的话手选的组默认选中它）、订阅整个没下载下来时、`GEOSITE` 数据第一次从 github.com 下载。
5. **加客户端时要一起改的地方**（这次走过一遍）：`generator/model.py` 的 `ALL_CLIENTS` / `STRICT_CLIENTS`、`source/services/misc.yaml` 的国内常用网站 `clients`、`build.py` 的产物表和私密产物、`generator/verify.py`、`tests/helpers.py`（`CLIENT_FILES`、`family`、`parsed`、`route`）、各测试里按客户端分支的地方（`test_routing`、`test_icons`、`test_structure`、`test_regions`、`test_dns_lan`、`test_real_data`）、`tools/real_data.py` 的 `FAMILIES`、`tools/check_real_routes.py` 的成员记录和 `CLIENT`、`tools/compare_versions.py` 的 `OUTPUTS`、`tools/check_icons.py`；快照要重新生成。代码注释里的“四端”“四个客户端”也要一起查（`docs/08` 第 11 轮自查第 4 条）。服务的 `clients` 改了以后，用 `tools/check_upstream_evidence.py … --write` 重写规则证据的记录（`docs/evidence/upstream-snapshot.json`、`上游规则对照.md`）：测试只核对里面的服务名，看不出 `clients` 变了（r16 是出版本、核对日志时才发现的，在变异检查跑完以后补上，再跑了一遍全部检查）。
6. **出这一版用的脚本**在 `handoff/release/r16-as-used/`（照 r15 的改：类数 141、Stash 的数字、新的一次性核对）。
7. **交付**：r16 推到同一个分支，没有动 `main`（`main` 仍是 r11）。使用者说这一版交给 GPT 审“终版”；审完他说可以，才更新 `main`。

## 14. r17 的补充（2026-10-14，同一个云端会话）

1. **做了什么**：GPT 审了 r16（提交 `a999d81`），这一次开了一个审核 PR（#1，草稿，只放报告），使用者在对话里转述了结论。PR 照 `00-审核说明.md` 的约定不合并：报告原文从 PR 的提交里原样取出，存进 `docs/evidence/gpt-r16/`（`README.txt` 记了来历和校验值）。按第 6 节处理，记在 `docs/08` 第 12 轮：三条都属实，都改了。
   - R16-F01：Stash 文档说远程代理集为空时以 DIRECT 替代，“其他地区”那条“六个地区都不是的都收”的筛选会把它收进组。改法：每条节点筛选的开头（`(?i)^` 后面）加 `(?!(?:DIRECT|REJECT|REJECT-DROP)$)`（`generator/emit_stash.py` 的 `exclude_builtins`），生成时（`check_placeholders`）和写盘前（`verify.check_stash`）都核对“不选中内置策略名”。业务组里写明的 DIRECT 不动。App 实际怎么替代、会不会在筛选之后另外放进 DIRECT，只能在真机上看（`docs/09`“1c”第 14 步，四种情况）。
   - R16-F02：`tools/check_real_routes.py` 的 `Socks5Recorder` 改成先核对请求头再读地址，地址类型不认识（回 08）、不支持的命令（回 07）、只发了一部分就断开或超时的都记进 `invalid`；一个字节都没发的连接只数在 `empty` 里，不算不合规。
   - R16-F03：只改说法（`docs/03`、`docs/06`、`docs/02`、`generator/emit_stash.py` 的说明），配置不变。
   - 自查的同类问题：`DnsStub` 读不懂的查询记进 `unparsed`，`close_stubs` 关替身时有就报错；六处出站核对都经 `close_stubs`（有一项测试读源码核对）。
2. **改严以后的核对工具在官方内核上没有误报**：快照（`tests/data/real_sets.json`）用官方内核重新生成过，出站核对、组切换以后的各项都没有报“不合规”“读不懂的查询”，结果和 r16 相同。以后再改接收端或替身，也要这样用官方内核跑一遍，确认没有把正常的连接记成不合规。
3. **第 22 项仍等使用者定**：审核方读源码找到了 1.14.1 丢包的原因（组把 UDP 连接包了一层 `interrupt.PacketConn`，只保留 `net.PacketConn` 接口，域名地址丢了），前两步我在登记的 v1.14.1 源码里对过；它说 1.14.3 的同一个文件改成了保留扩展接口的写法，这一步我没有核对（这里没有 1.14.3 的源码，取的话先等使用者同意，见第 22 项方案 ③）。选项按它的意见改写了，没有替使用者选。
4. **文档里“原话见 `docs/00` 最后一节”这种写法会随着 `docs/00` 追加而指错**（这一轮改了 14 处）。以后引用 `docs/00` 写节名，不写“最后一节”。
5. **定稿了两次**：04:02 第一次定稿以后才跑版本对比，报告把 Stash 改过的筛选写成“未知的正则”（对比工具只认得宽、严两条，不认得带前缀的）。改了 `tools/compare_versions.py`、加了 M154，04:20 重新定稿；第一次之后开始的变异检查停掉作废。**以后改了产物的写法，先跑一遍版本对比看报告，再定稿。**
6. **出这一版用的脚本**在 `handoff/release/r17-as-used/`（照 r16 的改：类数 154；r17 的数字）。
7. **交付**：r17 推到同一个分支，没有动 `main`（`main` 仍是 r11）。审完使用者说可以，才更新 `main`。

## 15. r18 的补充（2026-10-15，同一个云端会话）

1. **做了什么**：GPT 审了 r17（提交 `88a1e38`），又开了一个审核 PR（#2，草稿，只放报告），使用者在对话里转述了结论，同时对第 22 项选了 ③。PR 不合并：报告原文和 PR 的说明存进 `docs/evidence/gpt-r17/`（`README.txt` 记了来历和校验值）。按第 6 节处理，记在 `docs/08` 第 13 轮。
   - R17-F01（属实）：`DnsStub.close` 只关 socket、不等接收线程，`close_stubs` 可能在查询处理完以前就看 `unparsed`。改法：接收按 `STUB_POLL`（0.1 秒）的超时轮询停止标记；`stop()` 等线程把已经到了的都处理完、结束了才关 socket，返回是否结束；`close_stubs` 把“没结束”也当问题报。**六个开了替身的核对函数都要先停内核、再停替身（和测试节点）、然后才读 `seen` / `invalid`**——`tests/test_real_data.py` 的 `test_every_dns_stub_is_closed_through_close_stubs` 读源码核对这个顺序，以后加新的核对函数照这样写。
   - 自查的同一类：`Socks5Recorder` 也改成 `stop()` 等处理连接的线程（默认最多 `IDLE_TIMEOUT` + 2 秒），UDP 关联停下时先读完已经到了的包；`IDLE_TIMEOUT`（8 秒）是每次接收的等待上限，超时和“不完整”分开记。
   - 回归测试都用 Event 定先后（`_gate` 把 `check_real_routes` 里的某个函数换成“先拦住、放行以后照常调用”的版本），不要改回 sleep。
   - 严格版“不在本机解析”的说法改成“不为判断规则在本机解析”，三份严格版配置的注释跟着改了，所以统一源 2026.10.15-1、生成器 1.10.1。
2. **第 22 项 ③**：sing-box 1.14.3 的官方程序登记在 `handoff/setup_env.sh`（`SINGBOX1143_BIN`，只给一次性核对用；全部检查仍用 1.14.1 和 1.12.0）。这个会话没有重跑 `setup_env.sh`（它会重新取上游数据，登记的提交取不到时会换成当天最新的），是手工下载、核对校验值，再在 `~/proxy-vendor/env.sh`、`SOURCES.txt` 里各加一行。核对脚本 `handoff/notes/r18_singbox_1143_probes.py`：最小核对用 `r15_review_probes.py` 的函数；实际配置跑 `singbox_outbound_probe`（1.14.1、1.14.3 对照）和整套 `tools/check_real_routes.py`（1.14.3 当 1.14 版的内核，完整输出在 `r18_singbox_1143_full.out`）。结论：1.14.3 不再丢那种 UDP 包。使用者看了结果、问了 ① ② 的区别以后选了 ① 维持现状（2026-10-15）：配置不改，第 22 项移到 `docs/06`“2026-10-15 你定下的事项”；剩下要他看 SFA 的版本，不到 1.14.3 就升级。
3. **stash.wiki 在这台机器上连不上**（经代理访问返回 403）：审核方说现行的“策略组”页面有 `hidden: true`，没能核对，文档里写成“审核方说的、没有核对”。以后能访问时先核对再决定要不要用。
4. **变异检查分了两段**：第一段跑完 127 类时工作环境停了（04:40 前后），06:09 重新启动以后先核对代码状态哈希和运行环境（`handoff/release/r18-as-used/vendor_check.py`，结果在 `~/proxy-work/vendor18b-check.txt`），再用 `run_mutations.sh` 带上剩下的 35 个编号跑第二段；`segments.json` 里两段都列上。
5. **出这一版用的脚本**在 `handoff/release/r18-as-used/`（照 r17 的改：类数 162；r18 的数字；一次性核对多了 `r18_close_race_probe.py`、`r18_singbox_1143_probes.py`）。
6. **交付**：r18 推到同一个分支，没有动 `main`（`main` 仍是 r11）。审完使用者说可以，才更新 `main`。

## 16. r19（2026-10-15 至 10-17，同一个云端会话；先审后跑）

1. **先审后跑**：使用者 2026-10-15 定了这一轮改完先给 GPT 审、再跑全套（`docs/00`）。做法：改完只跑快速检查（`tools/run_checks.sh` 一遍；全部测试另在 `python3.12`、`python3.11` 上各一遍），推一个“送审稿”（`08051e5`，不打包、不更新文档里的数字）；GPT 审完（审核 PR #4）、按意见改完以后再定稿，照 `handoff/release/README.md` 出版本。送审稿的检查结果记在 `docs/08` 第 14 轮“验证”，正式版的在 `docs/05`。以后再这样做，照这个顺序。
2. **改了什么**：`docs/08` 第 14、15 轮。要记住的写法：继承 `threading.Thread` 的类不要用 Thread 自己的成员名（`_stop`、`_started` 这些；`test_threads_do_not_shadow_thread_internals` 会查）；SOCKS5 测试节点停下时清 UDP 队列，每读一个包以前看控制连接；sing-box 的查询用例和连接分两遍跑，查询的去向用 `_attribute_dns` 在替身都停下以后认。
3. **Python 版本**：README 写支持 3.10+，这台机器上有 3.11、3.12、3.13（系统自带，PyYAML 6.0.1），没有 3.10。出版本时全部测试至少在 3.12 上也跑一遍（R18-F01 只在 3.12 及以前出现）；r19 起写进了出版本的步骤（`handoff/release/r19-as-used/README.md`）。
4. **出这一版用的脚本**在 `handoff/release/r19-as-used/`（照 r18 的改：类数 170；一次性核对只重跑每版都跑的两个——`r15_review_probes.py`、`r17_stash_filters_icu.py`；r18 的两个一次性核对没有重跑）。
5. **变异检查分了两段**：第一段跑完 123 类时（10:45 前后）机器停了，11:47 重新启动；核对代码状态和运行环境以后，用 `run_mutations.sh` 带上剩下的 47 个编号跑第二段（和 r18 那次的做法相同，见 `handoff/release/r19-as-used/README.md` 第 3 步）。
6. **交付**：r19 推到同一个分支。GPT 审完 r19（PR #5）只指出文档里两处计数，改了文档、重新打包成 `…-r19b.zip`（`docs/08` 第 16 轮）。
7. **发布**：2026-10-19 使用者说“可以的”（`docs/00` 最后一节），`main` 从 r11 的 `946d655` 快进到会话分支上的 r19（`git push origin <提交>:main`，`main` 是这个提交的祖先，不是强推，没有改历史）。这是 r12 以来第一次更新 `main`。以后的新一版仍照旧：先推会话分支、交给使用者拿去审，使用者说可以才更新 `main`。

## 17. r20：简易版（2026-10-20 至 10-23，同一个云端会话；先审后跑）

1. **要求**：使用者要另出一版“简易版”，2026-10-21 改定为纯手选——每个地区一个组，里面直接是这个地区的全部节点，自己点，不自动换；“国外默认”是七个地区加全部节点；和完整版并存，Loon、Quantumult X、Stash 各分普通、严格；**完整版不改**（原话在 `docs/00` 最后几节，设计和依据在 `docs/10`）。
2. **代码怎么接的**：`generator/groups.py` 的 `build_groups(m, modes, layout, foreign_dns)`，`layout="simple"` 走 `_build_simple`；五个 `emit_*.build(..., simple=True)`；`build.py` 的公开产物从 15 个变成 25 个；设定在 `source/project.yaml` 的 `simple`（版本号、内部组名“境外DNS”、检查间隔 3600 秒），`model.py` 的 `_check_simple` 校验。“全部节点”的正则是 `regions.py` 的 `compose_any`，必须等于宽的七条取并集（`tests/test_simple.py` 的 `AllNodesRegex`）。
3. **写盘前检查**（`generator/verify.py`）以前按完整的文件名认文件，新文件名会被悄悄跳过——现在按文件名的格式认（`CONFIG_NAME`、`config_kind`），认不出的配置文件名算错；简易版要带 `simple_spec(model)` 才查得了，不带也算错。以后再加新文件名，先加进这里和 `tests/helpers.py` 的登记（`SIMPLE_FILES` 等），否则测试会漏掉它。
4. **测试按完整版查期望**：`tests/helpers.py` 的 `full_of(client)`、`expected()`；只适用于完整版策略组的几项限定在 `FULL_CLIENTS` 上。改动时留意不要把“简易版也查”悄悄弱化成“只查完整版”（这次自查改掉了几处，`docs/10` 第十二节第 6 点请审核方再看）。
5. **要记住的写法**：mihomo 的 DNS 地址写 `#组名` 时，组名不存在不报错、被当成网卡名（`tunnel/dns_dialer.go`），DNS 悄悄断——`verify.py` 查；sing-box 自动测速组的 `interval` 不能大于 `idle_timeout`（`check` 过得去、启动才失败）——简易版间隔 1 小时，`idle_timeout` 跟着取 3600 秒，`verify.py` 查；Stash 的地区组只能选中自己的占位节点，带写明成员的组（“国外默认”）一个占位都不能选中（`emit_stash.check_placeholders`）。
6. **送审稿只跑了快速检查**：`bash handoff/notes/simple_build/run_quick.sh <r19 的工程目录>`（r19 的工程在 `~/proxy-work/r19`：2026-10-21 用 `git archive` 从当时的 `main`（`85eaa7c`，代码和产物与 r19 的 `628ed8a` 相同）取的），日志在 `handoff/notes/simple_build/logs/`，结果写在 `docs/10` 第八节。官方内核实测“境外DNS”：`handoff/notes/simple_mihomo/` 的 E6、E7。
7. **审完以后**（GPT 审核 PR #6，`docs/08` 第 17 轮）：五条都属实。改生成器的两条要记住——Stash 的组不写 `interval` 时默认每 600 秒测速（简易版每个组写 `interval: -1`；完整版没改，记在 `docs/06`）；sing-box 的节点要按版本分别转换（`emit_singbox.reserved_tags(m, simple)`），否则完整版会因为简易版的组名改节点名。查“完整版有没有变”不能只比公开产物：`handoff/notes/r20_full_private_same.py` 带本地补充和节点比私密产物（r19、送审稿、当前三份）。
8. **出这一版**：脚本在 `handoff/release/r20-as-used/`（照 r19 的改：类数 202，`tests/data/real_sets.json` 没有重新生成——完整版的配置没变；一次性核对多了 `r20_full_private_same.py`），实际运行的命令在那里的 `README.md`。送审稿的工作树用 `git worktree add --detach ~/proxy-work/r20-draft 4d3349d` 取到仓库以外，给上面那个核对用。
9. **下一版改代码时顺手改**：`tools/check_mutations.py` 里 M177 的预期关键字写成了 `test_mihomo`，实际发现它的是写盘前检查和 `test_routing_digest_equals_the_full_one_apart_from_the_dns_path`（r20 的变异日志记“未见预期信息”）。改它就要重新定稿，所以 r20 没改。
10. **中途重启过一次**：写到一半工作环境重启，`9f1fb52` 是重启前推上去的半成品（生成器和产物已经完成，测试改到一半），之后接着做完；重启前后已定的事没有改动。
11. **交付以后（r20b，2026-10-29）**：GPT 审 r20（PR #7，`docs/08` 第 18 轮）没有查出配置错误，四处说明和两条建议都属实，只改了文档。要记住的三点：mihomo 上境外 DNS 失败时，没被规则认出的网站会落到“国外默认”（不是失败），sing-box 上 `resolve` 失败就是连接失败——两端分开写；自动测速测的是 gstatic，不是 DoH，“检查间隔”不能写成恢复上限；sing-box 首次启动没有规则缓存时要先下载规则集，那时 urltest 还没测过速、用第一个成员，下载失败整个起不来。只改文档时的做法照 r19b：代码状态哈希不变、重跑 `finalize.py`（加这一轮的核对项）、重新打包和解包核对（`handoff/release/r20-as-used/README.md` 第 10 步）。


## 18. r21：三个测速间隔（2026-10-31，同一个云端会话；先审后跑）

1. **要求**：使用者 2026-10-31 说“23 项 10 分组 完整简易版都把自动测速去掉吧 简易版 1 小时刷新延迟”（`docs/00` 最后一节）。我理解成三件：第 23 项 ③（sing-box 简易版的“境外DNS”10 分钟，mihomo 简易版仍 1 小时）、Stash 完整版的选择组 `interval: -1`（自动类的组照旧 300 秒）、Stash 简易版的组 `interval: 3600`。交付送审稿时请使用者确认这个理解（到 r21 交付时还没有回复；GPT 审送审稿时认为合理）。
2. **代码**：三个值在 `source/project.yaml`（`health_check.stash_select_interval_s`、`simple.singbox_foreign_dns_interval_s`、`simple.stash_group_interval_s`），`model.py` 校验；`emit_stash._group_dict`、`emit_singbox.build` 用它们；`verify.check_stash(text, strict, simple)` 对完整版查选择组负数、自动类组正数，`check_simple` 对简易版按 `simple_spec` 查值。sing-box 的“境外DNS”和 mihomo 的共用一个 `GroupSpec`，sing-box 的间隔在 `emit_singbox` 里按 `role == "foreign_dns"` 单独取——以后再改 `groups.py` 的 `interval_s` 时记得这一点。
3. **送审稿只跑了快速检查**：`bash handoff/notes/r21_draft/run_quick.sh <r20 的工程目录>`（r20 用 `git archive f45eb89` 取到 `~/proxy-work/r20`），日志在 `handoff/notes/r21_draft/logs/`；新加和改写的 9 类变异（M201–M209）在送审稿的代码上试跑过。`tests/data/real_sets.json` 没有重新生成：mihomo、sing-box 完整版的规则和 DNS 段没变（`finalize.py` 核对它和 r20 的逐字节相同、`real-route-check.log` 除了运行时间和摘要和 r20 的逐行相同）。
4. **审完以后**（GPT 审核 PR #8，`docs/08` 第 19 轮）：三条说明问题和一条建议都属实。要记住的：sing-box 的 `urltest` 只在每次到点时判断闲置（`urltest.go` 的 `loopCheck`），“闲置超过 `idle_timeout`”不等于定时器已经停了；Stash 的文档快照里写了同一个节点的测速结果在组之间共享（`proxy-protocols__proxy-benchmark.md`）——说“文档没写”之前先在快照里搜一遍。
5. **定稿前试跑变异查出来的**（第 19 轮的补记）：M210 第一次没被发现——规则源校验和写盘前检查失败时 `build.py` 都返回 2，只看返回值的测试分不出是哪一层拒绝的；要证“这一层就拒绝”，直接调那一层（`model.load`）、看报错的文字。新加的变异一定先真跑一遍，`--check-edits` 只说明改动套得上。M3、M177 的预设关键字也是这时改的（第 17 节第 9 条那件事）。
6. **出这一版**：脚本在 `handoff/release/r21-as-used/`（照 r20 的改：类数 210、测试 349 项；`after21.sh` 带两个参数，段名和定稿时间；一次性核对换成 `handoff/notes/r21_private_vs_r20.py`——r20 的 `r20_full_private_same.py` 断言完整版和 r19 相同，这一版不成立了）。实际运行的命令记在那里的 `README.md`。
7. **交付**：r21 推到同一个分支，没有动 `main`（`main` 仍是 r19）。审完使用者说可以，才更新 `main`。
8. **下一版改代码时顺手改**（r22 改了）：`tools/check_mutations.py` 里 M182 的预期关键字是 `test_foreign_dns_group`；r21 把 sing-box 简易版“境外DNS”的间隔改成 600 秒以后，`idle_timeout` 按规则本来就是 30 分钟，这个变异在现在的配置上不改变产物，只由 `test_duration_parser` 发现（r21 的变异日志记“未见预期信息”）。关键字改成 `test_duration_parser`；要不要再加一项“间隔超过 30 分钟时”的生成测试，看那时的需要。改它就要重新定稿，所以 r21 没改。
9. **下一版改代码时另外做的两件**（GPT 审核 r21 的两条建议，`docs/08` 第 20 轮；都要改冻结的代码，r21b 没做；**r22 都做了**，见第 19 节）：① `tools/check_mutations.py` 的 `run_case` 现在只看 `returncode != 0` 就算“发现”，改成要 unittest 正常结束、汇总里有 FAIL 或 ERROR 才算，并核对预设的那项测试在失败列表里（M210 第一次试跑没被发现，就是预设的测试只看返回值）；② `handoff/notes/r21_private_vs_r20.py` 整份跳过私密的 `manifest.json`，以后要把它当通用的核对，先补上“私密 manifest 里每个产物的摘要和文件清单对不对”。
10. **交付以后（r21b，2026-11-17）**：GPT 审 r21（PR #9，`docs/08` 第 20 轮）只确认一处说明不准（R21-F04，`docs/10` 第 6.4 节“放大六倍”），改了；只改文档，代码状态哈希不变。10-31 那台机器已经回收，`~/proxy-work/` 下的工作文件不在了，所以 `finalize.py` 没法整份重跑，只跑了它的文档核对部分（`handoff/release/r21-as-used/recheck_r21b.py`），重新打包、在新机器上解包核对（`r21-as-used/README.md` 第 9 步）。
11. **发布**：2026-11-17 使用者说“没有问题了 更新吧”（`docs/00` 最后一节），`main` 从 r19 的 `85eaa7c` 快进到会话分支上的 r21b（`git push origin <提交>:main`，`main` 是这个提交的祖先，不是强推，没有改历史），和 r19 那次一样。推完看一眼 `main` 上 `dist/manifest.json` 的版本。以后的新一版仍照旧：先推会话分支、交给使用者拿去审，使用者说可以才更新 `main`。


## 19. r22：三份全项目复核（2026-11-18，同一个云端会话；先审后跑）

1. **来源**：2026-11-18 使用者请别的 AI 完整审核 r21b（会话分支 `b9a9f14`），同一天收到三份：审核 PR #10（报告存在 `docs/evidence/review-r21b-full/`），以及对话里贴来的两份（`review-r21b-full-2/`、`-3/`；指向使用者电脑上目录的链接前缀换成了占位，见各自的 `README.txt`）。使用者还给了 17 个 Claude 域名（10 个以前没收）。逐条核实和处理：`docs/08` 第 21、22、23 轮；原话：`docs/00` 最后两节。
2. **中途断过两次**（都是额度用完）：第一次恢复以后先把进行中的改动提交成检查点 `0da7caa`；第二次在快速检查跑完、变异第二批试跑跑到一半时，先提交成检查点 `f902ed2`，剩下的 13 类之后补跑（`handoff/notes/r22_wip/` 是两次的进度说明和草稿，保留着，看过程用）。
3. **环境**：审核里引的 Loon、Cursor、Telegram 官方页面，原来的环境打不开（代理返回 403）；经使用者同意建了一个只给这个仓库用的个人环境，放行 `nsloon.app`、`cursor.com`、`core.telegram.org`、`ai.google.dev`（最后一个的文档页会跳到 `aistudio.google.com`，仍读不到）。新会话如果又打不开这些页面，用同一个环境，或者照 `docs/08` 里记的原文核对。
4. **代码**（都在 `docs/08` 那三轮的表里，这里只列位置）：`generator/nodes.py`（`_forced_tls`、`_bool_value`、`_text`、`_enum` 和几个取值表、`_hy2_ports`、`_hy2_hop`、`MULTIPLEX_TYPES`、`SubscriptionLoader`）；`generator/verify.py`（节点出站、Loon 的取值和已弃用参数）；`generator/emit_mihomo.py`（要真实地址的名单按整份写、固定直连的服务参加 DNS 分层）、`emit_singbox.py`（同上、`reverse_mapping`）、`emit_loon.py`；`generator/model.py`（和要真实地址的名单冲突的规则）；`build.py`（`_not_refreshed`、暂存先登记）；`source/`（Copilot、Claude、Cursor、Max 的规则，证据，`regions.yaml` 的“港X”和“臺中”，Loon 目标版本）；`tools/`（`check_mutations.py` 的口径和基线、`check_real_routes.py` 的 `_close_gently`、`real_data.py`、`run_checks.sh` 的 `PYTHON`）；`handoff/release/`（`pack.py`、`verify_package.sh`、`package_check.py`、`selftest_package.py`、`code_state.sh`）；`.gitignore`、`.gitattributes`。
5. **测试和变异**：测试 349 → 369 项；变异 210 → 248 类（M211–M248；M14、M70、M102、M107、M182 跟着改写）。样例节点 19 → 26 个（三份复核加的七个）。
6. **一次性核对**：`handoff/notes/r22_private_vs_r21b.py`（私密产物相对 r21b 只差有意改的地方，另外核对私密 manifest 本身——第 20 轮记下的建议 ②），`handoff/notes/r22_singbox_enum_sweep.py`（sing-box 认哪些取值）。送审稿的快速检查：`handoff/notes/r22_draft/run_quick.sh`，日志在同目录的 `logs/`。
7. **出正式版时**：照 `handoff/release/README.md`，脚本照 `r21-as-used/` 改一份 `r22-as-used/`（类数 248；`check_mutations.py` 现在开跑前先跑基线，汇总脚本要认“[通过] 基线”那一行；`tests/data/real_sets.json` 这一版重新生成过两次，送审稿以后规则再变就再生成）。**打包的顺序变了**：先提交，再 `pack.py`（只从提交取文件、要求工作区干净），再 `verify_package.sh`。`docs/05` 整页按 r22 重写；`docs/08` 第 23 轮末尾的“验证”、`00-审核说明.md` 的“数字”、本节第 5 条现在写的是送审稿快速检查的结果，正式版在 `docs/08` 另写一句验证（送审稿那句留着），另两处改成正式版的数字。定稿前先改 `tools/compare_versions.py`：送审稿的版本对比报告（`handoff/notes/r22_draft/与r21b的对比.md`）里 r21b 简易版的几条筛选显示成“未知的正则”——工具只给当前版本的简易版筛选起名，这一版“港”的正则变了就对不上；旧版的这几条也起名、补测试，记进 `docs/08` 第 23 轮。
8. **没有照审核建议做的**（理由在 `docs/08`）：第 21 轮 F01（Trojan 不跳过、照 mihomo 开 TLS）、F08（不改成“生成到新目录再切换”）；第 22 轮 C1 的 `ipv6-vif = off`、C3 的主要例子（mihomo 也按八进制读）、C5 把“港”后面的排除扩到澳加俄印土。审核方再提时，先看那几段的理由。


## 20. r22 第二份送审稿：两份审核（2026-11-19，同一个云端会话；先审后跑）

1. **来源**：第一份送审稿 `f60ee42` 先由另一个 AI 审（使用者贴来，说“先不急着改”；报告存在 `docs/evidence/review-r22-draft/`），GPT 审完以后（审核 PR #11，草稿、未合并，报告存在 `docs/evidence/gpt-r22-draft/`）两份一起核实、一起改。核实和处理：`docs/08` 第 24、25 轮；原话：`docs/00` 最后一节。
2. **怎么核实的**：读固定版本的源码（mihomo v1.19.31、sing-box v1.14.1 在 `~/proxy-vendor/src`；go-yaml v3.0.5 的 `resolve.go`、sing-shadowsocks2 v0.2.1、MetaCubeX/sing-vmess v0.2.5 的几个文件是从 GitHub 取来的，只读）；能用官方程序的都实测了，写成 `handoff/notes/r22b_review_probes.py`（把订阅里的值写成节点名字、从 mihomo 的控制接口读回来；mihomo `-t` 看重复键和日期；sing-box `check` 看 SS2022 密钥和 TUIC 的 uTLS）。这台机器查不了外网 DNS（R22-F04 的别名没法核对）。
3. **环境的坑**：这个云端环境设了 `PYTHONUNBUFFERED=1`，测试自己打印的字不会排到 unittest 汇总后面，R22-F02 在这里一直没出现。跑 `verify_package.sh`、`selftest_package.py` 时用 `env -u PYTHONUNBUFFERED`，和使用者、审核方的机器一样。
4. **代码**（详见 `docs/08` 第 24、25 轮的表）：`handoff/release/`（`verify_package.sh` 对不上就不运行、测试判据、扫描锚定；`package_check.py` 查全部条目；`selftest_package.py` 用临时提交打包）；`generator/nodes.py`（`go_plain_scalar`、`_go_parse_int`、`_go_int`、`ss2022_key_problem`、`SubscriptionLoader` 的重复键、`_tls` / `_forced_tls` 的指纹、VMess、VLESS、Hysteria2）；`generator/verify.py`（SS2022、QUIC 上的 uTLS、auto 加 TLS）；`generator/model.py`（`Plan.lan_for`、固定直连盖住更具体规则的检查）和五个生成器、`audit.py`、`strict.py`、`tools/check_connections.py`；`source/regions.yaml`（港X 的片段）；`tools/check_mutations.py`（`judge`、M249–M269）。
5. **没有照审核建议做的**（理由在 `docs/08`）：R22-F09（VMess 的 auto 加 TLS 写明 aes-128-gcm，不跳过）、R22-F11（五个旧指纹照写、提示，不跳过）、另一个 AI 的 F01（不按 Go 字面量的规则收紧下划线）。审核方再提时先看那几段的理由。
6. **一次性核对**：`handoff/notes/r22b_private_vs_r22draft.py`（私密产物相对第一份送审稿只差有意改的地方）、`r22b_review_probes.py`。送审稿的快速检查：`handoff/notes/r22_draft2/run_quick.sh`，日志在同目录的 `logs/`。
7. **出正式版时**（在第 19 节第 7 条之外）：变异 272 类；“发现”的判据又收紧了（预设的文字要在失败那一项自己的输出里），送审稿只试跑了一部分（这一轮新加、改写的，和几类预设是文字的旧变异），全套跑的时候要特别看有没有以前算发现、现在判“失败项里没有预设的信息”的——那是预设写得不准，不等于测试没管住，改预设要重新定稿；汇总脚本要认新的说法“失败项里有预设的信息”。打包、验包脚本改过，出版本前先跑 `selftest_package.py`。`docs/08` 第 25 轮末尾、`00-审核说明.md` 第一节、本节的数字是送审稿的，正式版另写。
8. **交送审稿前自查**（2026-11-19）：F13 的第一个修法（构造每张表时查、查整份订阅）会把合法的订阅整份拒掉，改成 `nodes.duplicate_keys`：组装出节点树以后、构造以前查，只查最外层和 `proxies` 里面，和 mihomo 用 proxy-providers 读订阅时一样（`docs/08` 第 25 轮的补记，官方核对在 `r22b_review_probes.py` 第 2 部分）。这次中途改代码时变异试跑正在跑：`check_mutations.py` 每一类都复制当时的工作目录，**试跑期间不能改工作目录里的代码**，那一次跑了一半的结果作废了。
9. **使用者选的 ①**（2026-11-19）：Claude 组加 `http-intake.logs.us5.datadoghq.com`（Claude Code 的运行遥测，`claude-net` 证据重新查阅过）；`browser-intake-us5-datadoghq.com` 没选，留在 `shared_excluded` 里、走国外默认。改了规则就重新生成了官方内核快照（`tests/data/real_sets.json`），私密产物对比（`r22b_private_vs_r22draft.py`）放行这一条。变异试跑在 `a4cfd65` 上（加这条之前的提交；之后只改了规则源、期望、快照和产物，代码没变），快速检查在最后的提交上重跑。我第一次回答这个地址时说“只有二手文章、未证实”是错的，官方页面写着，`docs/00` 记了。
10. **接着使用者先说“官方页面有说过的所有的网址都加进去 Claude 分流”，又说清了标准**（2026-11-19，`a8c170f` 交付以后）：连这个地址时 Anthropic 能看到 IP 的才走 Claude 组。按这个标准，Claude Code 网络要求页面列的第三方地址里只有 Datadog 的两个入口和 `storage.googleapis.com` 进 Claude 组（`services/ai.yaml`），其余的留在 Claude 一项的 `shared_excluded` 里、照旧归原来的组（写了去向的都由测试和官方内核核对）。中间按“都加”做过一版（提交 `eeb2bed`），作废。统一源 2026.11.19-2，重新生成快照、重跑快速检查、重新打包。代码没变，变异试跑仍是 `a4cfd65` 那一次。claude.ai 网页、桌面版用到的别家服务没有按这个标准查过。
11. **2026-11-20 使用者给了一份“据说也是 Claude 的网址”，接着说先验证再加**：为核实，环境的放行名单加了 trust.anthropic.com、privacy.anthropic.com、privacy.claude.com、assets.vanta.com、app.vanta.com、www.gstatic.com、rdap.arin.net（使用者批的）。Anthropic 的分包处理方名单在 Vanta 托管的信任中心，要脚本才显示，用无界面浏览器渲染后读（证据 `anthropic-subprocessors`）。按名单加了 Intercom（另有 `claude-support-intercom`）、`r.stripe.com`、`siftscience.com`，和官方公布的 IP（`claude-ip`）；`us.sentry.io` 没收（五端的广告集合本来就拦着 Sentry 的上报，Loon、QX 的远程广告名单排在产品规则后面，收了反而放行），`us5.datadoghq.com` 整个后缀、`fcmtoken.googleapis.com`、`34.8.0.0/16` 没加，记在 Claude 一项的 `shared_excluded`。`tests/cases.yaml` 里 Sentry 的期望是广告拦截。名单里另外五家（Arkose Labs、hCaptcha、Persona、Yoti、WorkOS）使用者接着也要了：四个按后缀加，hCaptcha 改的是 `adblock.yaml` 里那条放行例外的去向；OpenAI 一项的 WorkOS 断言改成 Claude。统一源 2026.11.20-1。

## 21. r22 第三份送审稿：GPT 的审核和真机测试（2026-12-06，同一个云端会话；先改、轻量自测，全套变异检查等使用者通知）

1. **来源**：GPT 审了第二份送审稿（固定在 `3d3d17b`），又在 iPhone（Loon 3.5.3 (1014)、Stash 5.0.0）和 Mac（FlClash）上用使用者自己的机场实测；报告正文在 `docs/evidence/review-r22-gpt-device/`。另一个 AI 对 `8558a27` 的审核（第 26 轮）当时只核实没改，这一轮一起改。核实和处理：`docs/08` 第 27 轮；使用者的原话和这一轮定的事：`docs/00` 最后几节。
2. **分支**：`claude/r22-draft3-fixes`，从 `60acfa6` 开（第二份送审稿之后只记了使用者原话的那个提交）。`main` 没动。
3. **使用者定的流程**：轻量自测 → Antigravity 审 → GPT 审 → 改 → 最后一次真机复验（一份合并的清单）。**全套变异检查（302 类）在这里跑，但要等使用者通知**（原话：“你做完先等我通知，等到 5 个小时的节点刚刚好开启的时候再去跑”）。送审稿只试跑了这一轮新加、改写的 40 类（M273–M302，和跟着代码改写的 M46、M52、M84、M85、M105、M106、M222、M252、M266、M270），用 `handoff/notes/r22_draft3/mutation_trial.py`：预设是测试名的只跑那一项测试（先跑这些测试当基线），预设是文字的跑全部测试；在 `git archive` 解出来的提交目录里跑，跑的时候可以改工作目录。`--check-edits` 302/302。全套没跑。
4. **使用者 12-06 定的事**（不要再改回去，除非使用者另说）：节点服务器域名在各端只用 223.5.5.5、119.29.29.29 这组普通 DNS 解析（QX 做不到，没改）；Stash 的占位节点「无可用节点」保留，单独放一个订阅文件（方案 C）交给审核方想；Apple AI 加「国内直连」并默认选它；Apple Push 的直连写成「国内直连」组；审核说明里要有“请审核方一起想办法的问题”一节。
5. **代码**（详见 `docs/08` 第 27 轮的表）：`generator/nodes.py`（SFA 节点按 mihomo 选项结构体的类型读，坏节点只跳过一个）、`generator/emit_*.py`（节点 DNS、Apple 两组、Stash 简易版国外默认）、`generator/model.py`（固定直连按客户端算、局域网和 IP 段盖住去向不同的规则时报错、`source/services/` 里没登记的文件报错）、`generator/regions.py`（港德等专线简称算国名一级）、`generator/verify.py`（写盘前的结构检查）、`build.py`（私密目录 0700、文件 0600；生成失败时提醒私密目录里是旧文件）、`handoff/release/`（Bash 3.2、解包前查条目）、`tools/compare_versions.py`（上一版简易版筛选的名字）、`tools/check_mutations.py`（M273–M302）。
6. **环境的坑**（在第 20 节第 3 条之外）：macOS 自带 Bash 3.2，`set -u` 下空数组写成 `"${a[@]}"` 会报 unbound variable，要写 `${a[@]+"${a[@]}"}`；`test_run_checks.py` 的 PortableShell 会查。删目录的命令里带变量要写成 `"${VAR:?}"`，云端会话的安全检查会拦 `rm -rf $X/...`。
7. **快速检查时查出来的**：字段核对工具（`tools/verify_with_upstream_source.py`）的 sing-box DNS 服务器类型表里没有 `udp`，碰到这一稿新加的 `dns-node` 直接 KeyError 退出（配置没问题）。补上（源码里 `udp` 对应 `RemoteDNSServerOptions`），不认识的类型改成记一条错误、不再崩溃。以后给 sing-box 加新类型的 DNS 服务器或出站，要同时改这张表。
8. **一次性核对**：`handoff/notes/r22c_private_vs_draft2.py`（私密产物相对第二份送审稿只差这一轮有意改的地方，分七类放行）、`handoff/notes/r22_gpt1206_probes.py`（SFA 转换器那几条用官方程序核对）。送审稿的快速检查：`handoff/notes/r22_draft3/run_quick.sh <r21b 的工程目录> <第二份送审稿的工程目录>`，日志在同目录的 `logs/`，说明在 `README.txt`。给审核方的完整提示词：`handoff/notes/r22_draft3/审核提示词-第三份送审稿.txt`（2026-12-07 使用者要求写成“相当于重新给一个新的 AI 去审核”，Antigravity、GPT 用同一份）；补充的交接：同目录 `给Antigravity的交接.md`。
9. **出正式版时**（在第 19 节第 7 条、第 20 节第 7 条之外）：变异 302 类，等使用者通知再跑；要重新打包、验包；`docs/08` 第 27 轮末尾、`00-审核说明.md` 第一节、本节的数字是送审稿的，正式版另写。Loon 的最低版本提到 3.5.2 (996)、Stash 的节点 DNS 要 iOS 3.6 / macOS 4.3，正式版的使用说明要再说一次。
10. **还没做的**：`docs/01` 的“换订阅”那一段（`PROJECT_STATE.md` 待办第 5 项）；`docs/06` 第 24 项（Loon“找不到国内直连”）、第 25 项（Stripe、Intercom、Sift 只收了一部分）等使用者决定；Python 3.10、Windows、macOS 上的检查这里跑不了。

## 22. r22 第四份送审稿：对第三份送审稿简易版的审核（2026-12-07，同一个云端会话；先改、轻量自测，全套变异检查等使用者通知）

1. **来源**：使用者在对话里贴来一份只审简易版的报告（审 `ff735b4`），没有附自己的话；正文在 `docs/evidence/review-r22-draft3/README.md`。核实和处理：`docs/08` 第 28 轮；`docs/00` 最后一节记了这件事。使用者 12-06 定的流程（审 → 改 → 最后一次真机复验）不变，这一份先核实先改，下一份审核来了接着合并处理。
2. **分支**：仍是 `claude/r22-draft3-fixes`（第三份送审稿 `ff735b4` 之后接着提交）。`main` 没动。
3. **全套变异检查（12-07 时 327 类，12-08 起 352 类，见第 23 节）仍等使用者通知**（第 21 节第 3 条的原话）。送审稿只试跑这一轮新加、改写的 35 类（M303–M327，和跟着代码改写的 M212、M215、M217、M224、M228、M248、M250、M255、M257、M273），用 `handoff/notes/r22_draft4/mutation_trial.py`（照第三份送审稿的做法，预设都是测试名，只跑那一项测试，先跑基线）。
4. **代码**（详见 `docs/08` 第 28 轮的表）：`generator/emit_mihomo.py`（订阅 `override: {udp: true}`、最后 `MATCH,REJECT`）、`generator/verify.py`（`node_problems` 从 `check_singbox` 拆出来，转换器逐个节点调用；查 TUIC uuid、时长、mihomo 的 UDP 兜底）、`generator/nodes.py`（`uuid_problem`、`_duration` 的上限、`single_url_problem`、`SafeError`、ws / httpupgrade 的 SNI 和 Host、HTTP 伪装加 TLS、UoT 版本、报告里的节点名转义）、`build.py`（`--singbox-sub-url` 联网前查、`_safe_reason`、`_tighten_private`）、`generator/model.py`（同范围冲突、`exceptions_by_family`、子目录和顶层多出的文件）、`handoff/release/verify_package.sh`（扫中只列文件和行号）。
5. **环境的坑**：`tests/test_build_pipeline.py` 要在 `tests/` 目录里用 `python3 -m unittest test_build_pipeline.类名` 跑（在仓库根目录用点号路径会找不到模块）；`git mv -k` 碰到没有登记的文件什么都不做也不报错，挪文件前看一眼 `git status`。
6. **一次性核对**（都在 `handoff/notes/r22_draft4/`）：`udp_fallthrough_probe.py`（官方 mihomo 上 UDP 去哪；改之前、改之后的日志在 `logs/`）、`r28_probes.py`（SFA 的多链接、回显、uuid / 时长、坏节点，第三份送审稿和这一稿各跑一遍，sing-box 两版 `check` 判断）、`private_vs_draft3.py`（私密产物相对第三份送审稿只差这一轮有意改的地方）。送审稿的快速检查：`run_quick.sh <r21b 的工程目录> <第三份送审稿的工程目录>`（所有临时文件放在 `mktemp -d` 的目录里，第二部分说旧脚本会删写死的目录），日志在 `logs/`，说明在 `README.txt`。
7. **出正式版时**：变异 352 类（第 23 节），等使用者通知再跑；`docs/08` 第 28 轮末尾、`00-审核说明.md` 第一节、本节的数字是送审稿的，正式版另写。
8. **还没做的**（12-07 时；第 26 项 12-08 定了，见第 23 节）：`docs/06` 第 26 项（Bun 归不归 Claude 组）、第 27 项（Stash 的 `dns.ipv6`）、第 28 项（Stash 的 UDP）等使用者决定；第 24、25 项仍挂着；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了。

## 23. r22 第四份送审稿定稿：使用者 12-08 的决定（2026-12-08，同一个云端会话；先改、轻量自测，全套变异检查等使用者通知）

1. **来源**：第 29 轮（GPT 对问题包的回答）、第 30 轮（GPT 6.2 Astra 的重写版，只读不运行，对比查出 10 处）；使用者看过以后定的：“拒绝规则按二来 第二个没写支持 UDP 的，就按你的第二个常见协议补上BUN 就归 claude 吧 十处小修改，你就做吧”（`docs/00` 最后几节）。12-07 那一版（2026.12.07-1、生成器 1.16.0）没交出去，第四份送审稿直接是 2026.12.08-1、生成器 1.17.0。
2. **mihomo 的 UDP**（`generator/emit_mihomo.py` 的 `udp_guard`、`needs_udp_guard`、`UDP_OVERRIDE_EXPR`（2026-12-16 使用者选乙以后删了）；`generator/verify.py` 的 `_check_mihomo_udp`）：每条交给代理组的规则后面紧跟一条条件相同的 `AND,((NETWORK,UDP),(…)),REJECT`；订阅上只写 `override-expr` 白名单。依据 `docs/02`“mihomo 的 UDP 拒绝规则”，代价 `docs/06` 2026-12-08 一节。模拟器、`tools/dns_route_consistency.py`、`check_connections.py`、`compare_versions.py`、`verify_with_upstream_source.py` 都跟着改了；12-07 的 `override.udp` 写法已经不在代码里。
3. **变异 352 类**：M328–M337（UDP 写法）、M338–M352（十处小修改）；M303–M305 跟着新写法改写。`handoff/notes/r22_draft4/mutation_trial.py targeted` 自动包括 M328 起的全部类。第一次试跑 M316 没被发现（测试分不出是转换器还是写盘前检查拦的），测试补了一句以后被发现（`docs/08` 第 30 轮）。
4. **一次性核对**：`udp_design/udp_dist_probe.py`（生成出来的两份 core 配置原样在官方 mihomo 上核对 UDP，32 项；已加进 `run_quick.sh`）、`udp_design/udp_guard_probe.py`、`udp_layout_probe.py`、`provider_probe.py`（第 29、30 轮核实用的）；`private_vs_draft3.py` 改成按 12-08 的写法逐条核对（每条拒绝要和上一条条件相同、每条走代理的规则都要有拒绝、Bun 在 Claude 组）。`udp_fallthrough_probe.py` 还按 12-07 的四种组合跑，“原样”那几遍不应有直连、不应有被跳过的组——12-08 的写法下仍成立（白名单给没写 `udp` 的 SS 节点补了 `udp: true`）。
5. **官方内核结果快照**（`tests/data/real_sets.json`）在 Bun 改组、加拒绝以后重录过（`cbe57ef`），版本号改成 2026.12.08-1 以后又重录了一次；12-11 写进 mihomo 配置的那句说明改了（指向 `docs/06` 的一节写错了），配置的摘要变了，又重录了一次（路由结果不变），日志 `handoff/notes/r22_draft4/logs/real-routes-snapshot.log`。
6. **第 31 轮**（2026-12-08 问、12-11 处理）：给 GPT 的四个问题（`handoff/notes/r22_draft4/给GPT的问题-2026-12-08.txt`）有了回答，原文和日志在 `docs/evidence/review-r22-draft4-questions2/`（附带的脚本没收、没跑）。逐条对过源码；规则计时按它的口径自己重写（`udp_design/rule_scan_timing.py`，日志 `udp_design/rule-scan-timing-simple.log`、`-full.log`）。改的是文档（`docs/06`、`docs/09` 第 0c 节、`docs/01`）和生成器的两处注释；版本号没动（这一稿还没交出去）。
7. **还没做的**：`docs/06` 第 27 项（Stash 的 `dns.ipv6`）、第 28 项（Stash 的 UDP）等使用者决定；AnyTLS、SSR 要不要也补 `udp: true`（先在官方内核上试过再问）；Stash 选中不支持 UDP 的节点时怎样（GPT 也没能测，第 31 轮）；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了。

## 24. r22 第五份送审稿：GPT 审核第四份送审稿（2026-12-11，同一个云端会话；先改、轻量自测，全套变异检查等使用者通知）

1. **来源**：使用者 12-11 上传了 GPT 在 GitHub 上审第四份送审稿 `289a187` 的报告，没有附话（`docs/00` 最后一节；原文在 `docs/evidence/review-r22-draft4/`）。12 条 R01–R12 都属实，逐条核实和处理在 `docs/08` 第 32 轮。同一节还记了使用者 12-11 的要求：**交东西时把文件作为附件直接发到对话里，不要列这边机器上的路径**。
2. **R01 交使用者定**（`docs/06` 待决第 29 项）：负载均衡组的 `SupportUDP()` 只看组上的 `disable-udp`（v1.19.31 `adapter/outboundgroup/loadbalance.go` 第 120–122 行），完整版 6 个地区选到“负载均衡”时紧跟的 UDP 拒绝不起作用。官方内核实测（`handoff/notes/r22_draft5/lb_udp_probe.py`）：UDP 交给这个组、拨分到的节点，没有直连、没有换组；加 `disable-udp: true` 时被拒绝。选项 ① 维持（文档已改窄）② 6 组加 `disable-udp: true`。**不要替使用者选**。
3. **改了的**：
   - `tools/check_connections.py`（R03）：逐条判、再分桶；`ConfigFacts` 从生成的配置读“每条守卫前面那条规则交给哪个组”、哪些组能直连；新类别“拒绝在了错的一条”“不该直连却直连”“选中的是直连”算不通过。
   - `generator/nodes.py`（R05–R07）：重复键只显示常见字段名（`_SHOWABLE_KEYS`）；名字不是文字、有换行的只跳过这一个（逐节点的 `try` 包住转换、写盘前检查、提示）；`singbox_int_problem` 按保守的 32 位范围查 `alterId`、smux 三个数、`min-idle-session`、Hysteria2 换算后的带宽。`generator/verify.py` 的 `node_problems` 也查这几个字段。
   - `build.py`（R05）：`--sub-url -`、`--singbox-sub-url -` 从输入读（终端里用 getpass 不显示）；生成器 1.18.0。
   - `generator/regions.py`（R06、R08）：报告里的名字用 `shown_name` 转义；`_min_width` 按正则本身算最短长度；字符类后面跟 `?` `*` `{` 时不做首字判断；`_spans` 遇空命中往后挪。
   - `generator/verify.py`（R09）：mihomo 最后两条逐字核对。
   - `generator/audit.py`、`tools/check_upstream_evidence.py`（R11）：按端读广告例外。`check_upstream_evidence.py` 没有单元测试（记在 `docs/08`），这一稿只拿固定快照跑过一次“检查通过”。
   - 文档（R02、R04、R10、R12）：`docs/09` 第 0c 节重写；`docs/02`、`docs/06` 的保证改窄；`docs/07` 补 11-21 到 12-11；`docs/01` FlClash 的“追加系统DNS”。
4. **配置文件一个字没变**：20 份配置和第四份送审稿逐字节相同，统一源、简易版仍是 2026.12.08-1；`dist/manifest.json` 只变了生成器版本和统一源摘要。所以官方内核结果快照（`tests/data/real_sets.json`）没有重录。
5. **变异 369 类**：M353–M369 新加；M224、M326、M336、M339 跟着代码改写。试跑用 `handoff/notes/r22_draft5/mutation_trial.py targeted`（这 21 类，预设都是测试名）。第一次在 `56ee183` 上试跑 19/21：M363、M365 没被发现（测试分不出是哪一道检查拦的、测试用的反例旧检查本来就拦得住），补强两项测试后在 `576304f` 重新定稿；接着发现生成器的一句注释和 M365 的说明里写的也是那个错反例，改正后在 `9a85d14` 第三次定稿，快速检查和试跑都在 `9a85d14` 上重跑（`docs/08` 第 32 轮“我自己的错”第 5 条）。全套仍等使用者通知（第 21 节第 3 条）。
6. **一次性核对**（`handoff/notes/r22_draft5/`）：`lb_udp_probe.py`（R01，四种情况）、`int_range_probe.py`（R07，两版官方 sing-box 和转换器对照，加审核方的例子跑 `build.py --singbox-nodes`）、`private_vs_draft4.py`（私密产物相对第四份只该差生成器版本号）；`run_quick.sh` 要给三个目录（r21b、第三份 `ff735b4`、第四份 `289a187`；`r28_probes.py` 仍拿第三份对照）。`udp_design/udp_dist_probe.py` 的判据第 32 轮改严了，日志写到 `r22_draft5/logs/`。
7. **核实时看到的**：自动测速组把“选哪个”的结果缓存 10 秒（`urltest.go` 第 213 行），刚启动时可能先拒绝 10 秒。探针都改成启动后等 11 秒再发包；真机上会不会被注意到没看过。
8. **还没做的**：待决第 27、28、29 项等使用者；全套 369 类变异等使用者通知；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了；审核方的反例（R03 的 6 个、R05、R06、R08、R09、R11 的复现）是在第四份送审稿的代码上交互跑的，没有存成日志——现在的测试里各有对应的用例。

## 25. r22 第六份送审稿：GPT 审核第五份送审稿（2026-12-12，同一个云端会话；先改、轻量自测，全套变异检查等使用者通知）

1. **来源**：使用者 12-12 上传了 GPT 在 GitHub 上审第五份送审稿 `30e94ed` 的报告，没有附话（`docs/00` 最后一节；原文在 `docs/evidence/review-r22-draft5/`）。17 条 F01–F17 都属实，逐条核实和处理在 `docs/08` 第 33 轮。
2. **交使用者定**：F07 的处理办法（`docs/06` 新的待决第 30 项：订阅上加不加 `exclude-type: "direct|dns|reject|rematch"`），和仍挂着的第 29 项。**不要替使用者选**。
3. **改了的**：
   - `tools/check_connections.py`（F02–F04）：按第一个 “ --> ” 切（来源可能带空格）；读不出来的候选行计数；拨号失败的行单独记；判定顺序“规则条件 → 组 → DIRECT / REJECT”；有嗅探名时拿它核对、规则内容转小写；`--step 1|2`；`--out` 权限 600。
   - `generator/nodes.py`（F07、F09、F10）：`unencodable` 逐节点查所有键和值；`_val` / `_desc` / `_key_label` / `_type_shown` 只显示固定词表里的值和已知的键名（`_MIHOMO_FIELDS` 是 mihomo v1.19.31 出站定义里 `proxy:"…"` 标签的 337 个名字）；`convert(..., share=[])` 另写不带名字的一份；`MIHOMO_NON_PROXY_TYPES` 报“不是代理节点”。
   - `build.py`（F09、F11）：生成器 1.19.0；`SUB_URLS` 和 `--sub-url` 同时给时退出 2；getpass 关不掉回显（`GetPassWarning`）时退出 2；两道 UTF-8 检查（算私密清单摘要以前、写盘以前）；节点分组报告开头的说明、不算进分组的条目、整份订阅读不进 mihomo 的提醒、不是代理节点的条目。
   - `generator/verify.py`（F12、F14）：`server_port`、bool；所有回显改成 `nodes._val` / `_desc`；结尾检查注释改准。
   - `generator/regions.py`（F13）：`_widths` 算最短和最长，长度不固定的片段不收；字符类全是普通文字才用于首字判断；`UNSAFE_SHOWN` 加了代理码位。
   - `tools/check_cursor_report.py`、`tools/check_upstream_evidence.py`（F14）：按端。
   - `tools/check_mutations.py`（F17）：`judge` 返回 5 项，分“断言失败”“报错”；`ONLY_ERROR` 单列。
   - 文档：`docs/09` 加第 0a 节、重写第 0c 节；`docs/06` 加 12-12 一节（UDP 范围的表、Claude 的人机验证等）和待决第 30 项；`docs/01`、`docs/02`、README 跟着改。
4. **配置文件一个字没变**：20 份配置和 4 份附属文件和第五份送审稿逐字节相同；`dist/manifest.json` 只变了生成器版本和统一源摘要。`tests/data/real_sets.json` 没有重录。
5. **变异 399 类**：M370–M399 新加；M315、M339、M353–M356、M365 跟着代码改写。试跑用 `handoff/notes/r22_draft6/mutation_trial.py`（51 类：新加的 30 类、改写的 7 类，再加 14 类预设测试这一轮改过期望的旧变异）；找不到或同名不唯一的预设测试直接退出 2。全套仍等使用者通知（第 21 节第 3 条）。
6. **一次性核对**（`handoff/notes/r22_draft6/`）：`mihomo_sub_probe.py`（F07、F09：官方 mihomo 读带孤立代理码位的订阅、读 `type: direct` 的条目、加 `exclude-type` 以后）、`private_vs_draft5.py`（私密产物相对第五份逐项比，manifest 逐字段比）；`run_quick.sh` 要给三个目录（r21b、第三份 `ff735b4`、第五份 `30e94ed`），首尾各记代码状态、每步检查结束标志、日志里不留本机路径。
7. **还没做的**：待决第 27–30 项等使用者；全套 399 类变异等使用者通知；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了；F08 的探针没有按审核方说的分栏重写（理由在 `docs/08` 第 33 轮）。

## 26. 完整版不再维护（2026-12-12，使用者的决定；下一稿落实）

使用者说“完整版不准备维护了”（`docs/00` 最后一节）。按“冻结”做，不删：
1. 完整版的文件照常由同一份规则源生成（共用规则、DNS 的改动会顺带进去），现有测试照旧跑；共用部分的改动弄坏了完整版的测试时，只做让它恢复的最小修改。
2. 完整版特有的问题（负载均衡、自动 / 故障转移组、手动优先这些）不再修；外部审核里只关于完整版的条目，`docs/08` 记下、写明“完整版不再维护，不改”。
3. 下一稿要改的文档：README（中英文）、`docs/01`（完整版的导入地址标“不再维护”，推荐简易版）、`docs/06`（待决第 29 项改成“不再需要决定”）、`docs/09`（真机复验只做简易版）、`00-审核说明.md` 和审核提示词（只审简易版和两版共用的部分：规则、DNS、SFA 节点转换、检查工具、文档；提示词不再提压缩包，见第 5 节）。
4. 使用者要是改口要把完整版从项目里删掉，那是代码、测试、变异清单都要动的一稿，先讲清代价再做。
5. **同一天又定了客户端范围**：“完整版冻结 另外目前电脑手机主力都觉得用 FlClash 还有 loon stash 这 3 个 后续只修改这 3 个 等最终版定稿”。到最终版定稿为止：
   - 只维护简易版在 FlClash（mihomo 内核，`mihomo-simple-profile.yaml`；Clash Verge Rev、Clash Meta for Android 用同一份，跟着改，不专门核对）、Loon、Stash 上的配置；
   - Quantumult X、sing-box（SFA，连同 `generator/nodes.py` 的节点转换和 SFA 的两份报告）冻结，规矩同第 1、2 条；
   - 共用的规则源、DNS 设计、`tools/check_connections.py` 这类服务于 mihomo 的工具照旧维护；
   - 外部审核里只关于冻结部分的条目，`docs/08` 记下、写明“冻结，不改”；
   - 审核提示词只请对方审这三个客户端的简易版和共用部分；`docs/09` 只留这三个客户端的步骤；
   - Loon、Stash 的严格版（`-simple-strict`）留不留，问过使用者再定。
   - **FlClash 的内核要换了**（2026-12-12 查的，`docs/00` 最后一节）：正式版 v0.9.5 是 mihomo v1.19.34；v0.9.6 预发布版（12-09 起）换成 Concord（concord-net/concord，Rust）。v0.9.6 转正以后，要在 Concord 上核对 `mihomo-simple-profile.yaml`：`concord -t`、订阅上的 `override-expr` 和 `exclude-type`、逐条的 UDP 拒绝、UDP 转发不了时的行为。在那之前，叫使用者把更新渠道留在正式版。
     **2026-12-16 已在 0.9.6（正式版）的内核上核对**（`handoff/notes/r23_design/review-6/核实与处理.md` 第 6 节）：订阅上的 `override-expr` 不支持，整个订阅被当成空的，12-08 以后送审稿的三份 mihomo 配置在 0.9.6 上都没有节点（国外全部打不开，不直连；`main` 上的 r21b 没有这一行，0.9.6 读它没有警告）；去掉它以后分组、分流、UDP 拒绝都和官方 mihomo 一样。使用者选了乙（订阅上不写 override），同一天改了（生成器 1.25.0），复验见同一节 6.7。

## 27. r22 第七份送审稿：GPT 审核第六份送审稿（2026-12-12，同一个云端会话；按第 26 节的范围处理，全套变异检查“代码定下来再跑”）

1. **来源**：使用者 12-12 上传了 GPT 审第六份送审稿 `46ebc96` 的报告，没有附话（原文在 `docs/evidence/review-r22-draft6/`）。16 条 D6-01–D6-16 和第 4 节 G1–G10，逐条核实和处理在 `docs/08` 第 34 轮。
2. **按第 26 节的范围**：冻结部分（完整版、Quantumult X、SFA 的 `generator/nodes.py` / `verify.py` / 两份报告）只记录、不修；极端场景标出来、不加代码；泄露一类（D6-06）单独问使用者，**不要替使用者选**。
3. **改了的**：
   - `tools/check_connections.py`（D6-01–D6-05、D6-07）：`Record.dst_ip`（快照的 `destinationIP`）；`record_condition`（IP 段拿目标地址核对）；`ConfigFacts.rules` / `has_rule`（类型 + 内容 + 组要在完整版或简易版里真的有，否则 `unexpected_rule`）；`step_relation`（“in” / “unclear”）、`step_evidence`（fail / good / weak / neutral）、`step_verdict` 重写；分桶的键加上 relation、evidence；`_host_of` 不再抛异常；`write_private` 先 `fchmod` 再写。
   - `tools/check_mutations.py`（D6-14 和自查）：`judge` 只有“断言失败”算发现，只靠报错的进 `ONLY_ERROR`、汇总列为待核；`_Tracked.code_end`：改本文件的变异，要找的旧代码必须在 `cases = [` 以前；M268、M269 改成找现在的代码；说明里的总数 411。
   - 文档：`docs/09` 开头“只做这三个 App”、第 0b 节第 4 步、第 0d 节（原第 9 步）、第 0c 节工具的新判法和退出码 2、FlClash 日志级别；`docs/01` 加“FlClash”一段；`docs/06` 加 12-12 第七份一节、第 30 项补新事实、第 5 行；数字（`docs/02`、`03`、`07`、`10`、README）；SFA 报告“可以整段发给别人看”的说法收回。
4. **配置文件一个字没变**，生成器版本也没变（1.19.0），`dist/` 整个和第六份相同；私密产物也逐字节相同（`private_vs_draft6.py`）。
5. **变异 411 类**：M400–M411 新加；M268、M269、M354、M374、M377、M378 跟着代码改写。试跑用 `handoff/notes/r22_draft7/mutation_trial.py`（31 类）。全套等代码定下来，两边一起跑（使用者 12-12；到时要写一份给 GPT 跑变异的提示词）。
6. **一次性核对**（`handoff/notes/r22_draft7/`）：`mihomo_sub_probe.py`（D6-12，11 项）、`private_vs_draft6.py`（24 个文件名写死）、`run_quick.sh`（D6-15 的三处）。`run_quick.sh` 要给三个目录：r21b、第三份 `ff735b4`、第六份 `46ebc96`。
7. **FlClash 专查**：结论是配置不用改，见 `docs/08` 第 34 轮和 `docs/01` 的“FlClash”一段。FlClash v0.9.5 的源码在仓库以外只读；v0.9.6 转正以后按第 26 节第 5 条核对 Concord。
8. **还没做的**：D6-06、第 30 项、严格版留不留等使用者（第 29 项只关系到完整版，`docs/06` 里标了随完整版冻结搁置）；全套 411 类变异；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了。
9. **定稿和结果**：代码定稿 `06da2b4`（代码状态 `e956f034…`）。在它上面：快速检查全部通过（测试三个 Python 版本各 483 项，官方核对 20 项，订阅探针 11/11，私密产物和第六份逐字节相同），定向变异试跑 31/31（待核 0 类）。定稿前的预跑 28/30 查出了 M268、M269 是空的（第 3 条）。日志和说明在 `handoff/notes/r22_draft7/`。这一稿不交压缩包，只把审核提示词交给使用者；本地照样从提交打包、验包（`handoff/release/README.md`），包不发。

## 28. r22 第八份送审稿：使用者 12-12 定的事项（2026-12-12，同一个云端会话；全套变异检查等 GPT 审不出问题再跑）

1. **来源**：第七份送审稿交付以后，使用者 12-12 一次定了几项（原话在 `docs/00` 最后一节，结果在 `docs/06`“2026-12-12 你定下的事项”）：第 30 项 ②、第 27 项 ②、第 25 项“同一家的地址都收进 Claude 组”、第 28 项维持、第 10 项严格版两份都留、D6-06 只改说法、G9 知道了、第 29 项随完整版冻结。第 24 项使用者问“你推荐哪个”，我推荐 ①（维持、真机复验时看）；第八份送审稿交出审核提示词以后，使用者问“24 是什么原因造成的”，听了回答选了 ②（`docs/00` 最后一节）。第 6、11、12 项要真机现象或节点名。
2. **改了的**：
   - `generator/emit_mihomo.py`：订阅（proxy-providers）加 `exclude-type: direct|dns|reject|rematch`（常量 `MIHOMO_EXCLUDE_TYPES`）。依据是 mihomo v1.19.31 的 `adapter/provider/parser.go`、`provider.go`（`docs/02` 新的一节有行号）：按 `|` 切开、**不去空格**、不分大小写比 `type`。
   - `generator/emit_stash.py`：dns 段加 `ipv6: false`（取 `source/project.yaml` 的 `ipv6_answers`）。顶层 `ipv6` 不写（那个会连 Stash 自己的连接也限制）。
   - `generator/verify.py`：mihomo 每个订阅的 `exclude-type` 必须是这四种（按 mihomo 的切法，不去空格）；Stash 的 `dns.ipv6` 必须是 false、不许有顶层 `ipv6`。
   - `source/services/ai.yaml`：Claude 组收 Stripe（4 条）、Intercom（22 条）、Sift（2 条）共 28 条后缀；OpenAI 段里 intercom、js.stripe.com 的共享排除改成 `to: Claude`。`source/adblock.yaml` 的 m.stripe.network、m.stripe.com 放行例外改成去 Claude。`source/evidence.yaml` 加四条依据（官方文档的地址）。
   - `build.py`：生成器 1.20.0（第 24 项以后 1.21.0）；报告里特殊条目的说法。`source/project.yaml`：2026.12.12-1（第 24 项以后 2026.12.12-2）。
   - 测试：`tests/cases.yaml` 17 条；`tests/test_build_pipeline.py` 的 `Decisions1212Build`（两项，含 `direct| dns` 这种带空格的反例）；`tests/test_stash.py` 的 dns 段键集合。
   - **第 24 项 ②（交出第一份审核提示词以后做的）**：`generator/emit_loon.py` 加 `loon_target`——规则源里去向是“国内直连”（`model.DOMESTIC_GROUP`）的，在 Loon 上写 `DIRECT`；用在 `rule_line`、两处 `GEOIP,CN`、严格版 `[Remote Rule]` 的国内域名清单；“国内直连”组上面加一行说明。`generator/verify.py` 的 `check_loon` 拦 Loon 本地规则、远程规则交给“国内直连”组；`_check_domestic_after_ads` 加 `domestic` 参数（Loon 按 `DIRECT` 找国内域名清单，Quantumult X 仍按“国内直连”）。`generator/audit.py`（`docs/04` 的一句）。`tests/helpers.py` 加 `as_written(client, target)`：规则源的去向在这一端产物里的写法（sing-box 的广告拦截是 REJECT、Loon 的国内直连是 DIRECT），`test_routing`、`test_real_data` 的期望都经过它；`test_strict.py` 的 Loon 期望改成 `DIRECT`，加 `LoonDomesticIsDirect` 三项。版本：统一源、简易版 2026.12.12-2，生成器 1.21.0。官方内核结果快照不用重录（只记 mihomo、sing-box 的规则和 DNS 段摘要，不含注释和版本号；Loon 不在里面）。
   - 文档：`docs/06`（两节新的、待决表删掉定了的几行、第 24 项先写了我的推荐，定了 ② 以后移进“定下的事项”、第八份一节加了改了的一条和三条限制；第 24 项另改了 `docs/02`、`docs/03` 的 Loon 严格版几句、`docs/09` 开头、第 0a 节、第 0b 节第 7 步、第 1b 节第 2、5、6、8 步、第 2 节开头）、`docs/02`（exclude-type 一节、Stash 两行）、`docs/03`（IPv6、走代理的后缀和主机数）、`docs/09`（开头、第 0a 节、第 0c 节第 0 步和第 4 步、第 3 节付款一行和新的“Claude 的付款和客服”一行）、`docs/01`（FlClash 自定义配置也会丢 exclude-type）、`docs/07`、`docs/08` 第 35 轮、`00-审核说明.md`、`CLAUDE.md`。
3. **写的时候自查出来的**：生成器检查原先 `x.strip()`，`direct| dns` 能过检查、mihomo 却不会排除 dns——改成不去空格，加反例测试和 M425。FlClash v0.9.5 的“自定义配置”导入（`lib/providers/state/custom_import.dart` 的 `_proxyProviderOptions`）只保留 filter、exclude-filter、health-check、override 的三项，`exclude-type` 也会丢——写进 `docs/01`、`docs/09` 第 0 步。
4. **变异 432 类**：M412–M425 新加；M40 跟着改写（找 `to: Claude`）。第 24 项加 M426–M432（`loon_target` 原样返回、三处单独改回“国内直连”、写盘前检查的三处），M76、M78、M87 改的就是那几行、跟着改写，M77 预设的文字从“国内直连”改成“国内域名清单”（新的失败信息里不会出现“国内直连”）。曾经试过一个“广告放行例外去向改成国外默认”的变异：生成器读规则源就报 SourceError，测试只有报错，按规矩算待核，删掉了，没有另加。试跑用 `handoff/notes/r22_draft8/mutation_trial.py`（32 类；第一次交出时 21 类）。
5. **一次性核对**（`handoff/notes/r22_draft8/`）：`private_vs_draft7.py`（私密产物和第七份比，只许差三家的地址、exclude-type 一行、Stash 的 `ipv6: false`、报告说法，和 Loon 里成对的“国内直连 → DIRECT”、组上面那一行说明；自带 12 项自检）、`run_quick.sh`（要给三个目录：r21b、第三份 `ff735b4`、第七份 `06da2b4`；订阅探针仍用第七份那个脚本）。
6. **环境**：为了核对官方文档，环境的网络白名单加了 docs.stripe.com、www.intercom.com、developers.sift.com、sift.com（使用者批准的）。
7. **还没做的**：全套 432 类变异（GPT 审不出问题再跑，到时写给 GPT 跑变异的提示词）；第 24 项改完以后的真机核对（`docs/09` 第 0b 节第 7 步）；`docs/01` 的“换订阅”；Python 3.10、Windows、macOS 上的检查这里跑不了；FlClash v0.9.6（Concord）转正以后核对。
8. **定稿和结果**：第一次定稿 `d8f066b` 上快速检查全部通过，但定向试跑 20/21——M417 只有报错（测试写的是 `c["dns"]["ipv6"]`，取不到键是报错不是断言失败），改成 `.get` 后重新定稿 `108e968`（代码状态 `ecfce4d2…`）。在它上面：快速检查全部通过（测试三个 Python 版本各 485 项，官方核对 20 项，订阅探针 11/11，私密产物和第七份比只差有意改的三类），定向变异试跑 21/21（待核 0 类）。官方内核结果快照在定稿前重录，326 个目标全部一致。日志和说明在 `handoff/notes/r22_draft8/`。这一稿不交压缩包，只把审核提示词交给使用者；本地从提交 `92d4742` 打包、验包：1018 个文件和提交逐个相同，“核对通过”；包不发。
9. **第 24 项改完以后重新定稿（以这一次为准）**：代码定稿 `ba522cf`（代码状态 `8b8a2627…`）。定稿前在工作区上预跑：全部测试 488 项、定向试跑 32/32、私密对比全部符合。在定稿上：快速检查全部通过（2026-12-12 23:37–23:57 UTC；测试三个 Python 版本各 488 项，官方核对 20 项，订阅探针 11/11，私密产物和第七份比只差有意改的几类，比 `108e968` 多了 Loon 国内去向改 DIRECT 216 行、组说明 4 行），定向变异试跑 32/32（2026-12-13 00:00–00:03 UTC，待核 0 类）。本地从提交 `a8baf26` 打包、验包：1019 个文件和提交逐个相同，“核对通过”；包不发。审核提示词重新交了一份（`handoff/notes/r22_draft8/审核提示词-第八份送审稿.txt` 原地改写），告诉使用者旧的那份不要再用。
10. **2026-12-13 定了第 6、11、12 项**（重新交出审核提示词以后，使用者让我把还挂着的几项列出来当场定；原话在 `docs/00` 最后一节）：三项都选 ① 维持，配置不变，代码状态不变，不用重新定稿。第 11 项其实 GPT 11 月在使用者 iPhone 上已经看到 Loon 加载出第二个广告文件（37,692 条）、`app-measurement.com` 被拦（`docs/evidence/review-r22-gpt-device/` 的两份记录），我一直没把它挪出待决，`docs/06` 里写明了是我的疏漏。改的只有文档：`docs/00`、`docs/06`（新的一节“2026-12-13 你定下的事项”，待决表只剩第 29 项）、`docs/02`、`docs/03` 里引用第 11 项的两句、`docs/07`、`PROJECT_STATE.md`、审核提示词第三、六节（重新交给使用者）。同一条消息里使用者还问了简易版标准版、严格版当时为了什么，按 `docs/03` 答复，没有新的需求。
11. **2026-12-13 定了流程的下一步**（原话在 `docs/00` 最后一节）：审核提示词标成“2026-12-13 最终版”，GPT 这一次只审核、不跑全套变异，报告第一行写“需要改 / 不需要改”。GPT 报告回来：需要改就照常逐条核实、改、再出一份送审稿和审核提示词；不需要改就写一份给 GPT 的“跑测试”提示词（全套 432 类变异和 `tools/run_checks.sh` 那一套，在哪个提交上跑、怎么核对代码状态、日志怎么交回、只有断言失败算发现），同时在这边后台跑全套变异（`handoff/release/run_mutations.sh`，先跑基线），两边结果对照，再交使用者真机复验。
12. **2026-12-13 补了 `docs/01` 的“换订阅”**（使用者：“换订阅那段现在补上吧”；原话在 `docs/00` 最后一节）：新的一节在 `docs/01`“## 各客户端”前面。FlClash 的结论来自重读 v0.9.5 标签（`deba70d`，放在仓库以外只读，会话结束就没了；要复查就重新只读取这个标签）的 `Profile.update`、`autoUpdateProfiles`、`GeneralOverrideKey` 和编辑页的提示；Loon 的来自 nsloon.app 的“订阅节点配置”“插件”“URL Scheme”三页（2026-12-13 读）。只改文档，代码状态不变。审核提示词第一节加了一句、第三节第 5 条和第四节加了 I。以前各节“还没做的”里的“`docs/01` 的换订阅”到这里做了，剩下的是真机确认（`docs/09` 第 0d 节）。
13. **2026-12-13 使用者定了 Stash“覆写参数”要做，“等 GPT 审核报告再改版做进去”**（原话在 `docs/00` 最后一节）。现在没有动代码，第八份送审稿和交出的提示词都不变。GPT 报告回来以后：先照常逐条核实；出下一版时把它做进去（新公开文件、生成代码、测试、变异类、`docs/01`“换订阅”一节和 `docs/09` 的步骤），再交 GPT 审；所以即使报告写“不需要改”，也不能直接出“跑测试”的提示词。动手前先重读 stash.wiki“覆写参数”页（11-24 记下的：参数值随每个已安装的覆写单独保存在本设备上，覆写远程更新时保留；Beta；iOS/tvOS 3.7+、macOS 4.4+）。
14. **2026-12-13 使用者又说：“不要跑全量检查出来的，先给 GPT 审。全量检查放后面，包括那些测试之类的全部放后面”**（原话在 `docs/00` 最后一节）。下一版改完只运行 `python3 build.py`（产物靠它生成，写盘前的结构检查省不掉），不跑 `tools/run_checks.sh`、单元测试、官方程序核对、变异检查、版本对比、打包核对，直接交审；送审说明和审核提示词写明“交出前没有跑测试和检查”，请 GPT 照常审（它那边的检查也不用跑）。文档里不要写这一版的检查数字，已有的数字标明是第八份送审稿的。审到“不需要改”以后再写“跑测试”的提示词，两边一起跑全套；那时跑出问题就改、重跑，必要时再审一轮。`handoff/release/README.md` 的“出一版”步骤这一版照这条变通，那份说明本身没改。

## 29. r22 第九份送审稿：GPT 审核第八份送审稿 + Stash 的两件事（2026-12-13，同一个云端会话；交审核前不跑测试和检查）

1. **来源**：使用者 12-13 上传了 GPT 对第八份送审稿的审核报告，没有附话（存档 `docs/evidence/review-r22-draft8/`，报告里使用者的名字换成了“使用者”）。18 条（D8-01–D8-18），结论“需要改”：配置没查出错，判合格的工具能被反例骗过。逐条核实和处理在 `docs/08` 第 36 轮。
2. **问了使用者的**（“罕见但严重又不易察觉”）：Stash 订阅里名字像地区的直连条目——使用者选 **② 加上**（`docs/00`）。FlClash 组上再加一层 `exclude-type`（GPT 第五节第 3 问）列为 `docs/06` **待决第 31 项**，交出审核提示词第二版以后使用者选了 ②（见第 7 条）。使用者看了我关于 Intercom 的进度说明说“这个必须避免”：回答是已经避免（三家都归 Claude 组），整个拦掉 Intercom 的代价告诉了使用者、等他说，没说不改（`docs/00` 最后一节）。
3. **改了的**（代码、提交 `313866a`、`b23600b`、`b5294da` 和之后的文档提交）：
   - `generator/emit_stash.py`：`STASH_EXCLUDE_TYPE = "Direct"`，简易版直接用订阅的组（国外默认、七个地区、PayPal·美国固定）写组级 `exclude-type`，写明了 `DIRECT` 的组不写（有就报错）；`build_sub_override` 生成 `dist/stash/stash-simple-subscription.stoverride`（`arguments-version: 1`，必填参数 `sub_url`，只改“订阅1”的 url）；简易版文件头多了两行说明，公开的那份另有一行换订阅的提示。
   - `build.py`：生成器 1.22.0（交出审核提示词以后改 Claude 组，又改成 1.23.0）；公开产物 26 份（加了上面的覆写）；节点分组报告里 Stash 的说法。`source/project.yaml`：2026.12.13-1（后来 2026.12.13-2）。
   - `generator/verify.py`：Loon（国内两份清单的地址、顺序、都给 DIRECT；`GEOIP,CN` 一条给 DIRECT；“国内直连”组只有 DIRECT；`own_files` 多给 `domestic`）；mihomo 简易版（订阅不空、`_check_paypal_fixed`、`_check_mihomo_proxy_dns`）；Stash 简易版（订阅不空、`use` 指向存在的订阅、拉订阅的组必须写 `exclude-type` 别的组不能写、PayPal）；`check_stash_override` 和 `check_outputs` 认 `.stoverride`。头注释改了（D8-09）。
   - `tools/check_connections.py`：第 2 步只认 `claude.ai`（`STEP2_SITE`）；`Record.chain`；链尾 REJECT-DROP / 组名不算转发；`DIAL_HEAD_RE` 组名可带空格；`share_summary`；“把开头的摘要发回来”；Windows 权限的说法。
   - `source/services/ai.yaml` 的 intercom.io 说明、`source/evidence.yaml` 的 `intercom-ip`（D8-16）。
   - 测试（**写了、没运行**）：`tests/test_build_pipeline.py` 4 项新的、1 项改的；`tests/test_check_connections.py` 2 项新的；`tests/test_strict.py` 改了文件集合（26 份）。
   - 变异 M433–M460（共 460 类），静态核对过都改得到目标代码，**没运行**（后来发现只核对了新加的，见第 6 条）。
   - `handoff/notes/r22_draft9/private_vs_draft8.py`（D8-01/02/18；**没运行**）；`handoff/release/run_mutations.sh` 登记进程号、完工判据的说明（D8-11；只做了 `bash -n`）。
   - 文档：`docs/00`（报告上传、② 的选择、“这个必须避免”）、`docs/01`（换订阅的 Stash 一段、地址列表）、`docs/02`（Stash 版本行、能力表、exclude-type 一段、QUIC）、`docs/03`（总原则的限定、Stash 规则相同的限定）、`docs/06`（第 5 行标当时、待决第 31 项、第 28、30 项、第九份一节）、`docs/07`（标题到 12-13、几行状态、新的三行）、`docs/08` 第 36 轮、`docs/09`（开头、0a、0b 第 4、10 步、0c 的说明和第 0、3、4、7 步、第 3 节付款客服、0d 第 1 步）、README 两份、`PROJECT_STATE.md`、`00-审核说明.md`、`handoff/notes/r22_draft9/审核提示词-第九份送审稿.txt`。
4. **只运行了**：`python3 build.py`（26 个公开产物，写盘前检查没报错）；用 D8-03、D8-14 的复现方法看新检查拦不拦（`docs/08` 第 36 轮“验证”）。没跑 `tools/run_checks.sh`、单元测试、官方程序核对、变异检查（全套和定向都没跑）、版本对比、私密产物比较、打包核对。
5. **没做的**（理由在 `docs/08` 第 36 轮）：D8-05 按所选地区核对；D8-06、D8-17（极端，不加代码）；D8-08（最后跑检查的脚本里改）；第九份的定向试跑脚本和快速检查脚本（最后跑检查时写；写的时候：取 Git 状态逐步查退出码（D8-08），按编号建表前断言不重复（报告第四节 G），用新建的目录）。
6. **交出审核提示词以后使用者定了 Claude 组**（`docs/00` 最后一节）：我在 Intercom 那段说明里写了“分流管不了的：使用者自己在 Claude 组选 DIRECT”，使用者说“Claude 分组必须没有 DIRECT而且也必须不含香港”；接着问的三件选了“国外默认”保留、“其他地区”保留、只改 Claude。改了：
   - `source/groups.yaml` 的 Claude 一行：`options` 从 standard 改成写明的 `[国外默认, 韩国, 台湾, 新加坡, 美国, 其他地区]`，加了说明（配置里成了组上面的注释）；
   - `generator/model.py` 的 `validate`：Claude 组的成员有 DIRECT、“国内直连”（`DIRECT_LIKE`）或香港（按地区 id `hk` 取名字）就报错；
   - `generator/verify.py` 的 `_simple_common`：简易版的 Claude 组有 DIRECT（不分大小写，Quantumult X 写 `direct`）、“国内直连”、香港，或直接收订阅节点，就报错（`CLAUDE_GROUP`、`HK_NAME` 写死，不从规则源取）；
   - 版本：统一源、简易版 2026.12.13-2，生成器 1.23.0；
   - 测试（**写了、没运行**）：`tests/test_build_pipeline.py` 新的 `test_claude_group_has_no_direct_or_hong_kong`；以 Claude 菜单里有 DIRECT 为前提的 3 处改了（`test_stash_simple_groups_exclude_direct_type` 改用 OpenAI；`tests/test_check_connections.py` 的 `test_direct_at_the_end_is_not_passed_on_the_group_name`、`test_group_is_checked_before_direct_and_reject`：Claude[DIRECT] 现在是“组本来选不到 DIRECT”、退出码 1，“菜单里有 DIRECT”改用 OpenAI 举例）；`tools/check_connections.py` 一处注释；
   - 变异 M461–M464（共 464 类）；把全部变异的改动静态核对了一遍，发现第九份改连接记录工具时 **M406、M409 改的那两行跟着变了、套不上**（交出审核提示词前只核对了新加的 M433–M460，漏了），改写了；
   - `private_vs_draft8.py`：版本号，和第 4 条“Claude 组那一处”（`claude_change`：旧的一份上按格式做正好一处替换）；
   - 文档：`docs/00`、`docs/06`（“2026-12-13 你定下的事项”最后一行、第九份一节）、`docs/07`、`docs/08` 第 36 轮、`docs/09`（开头、“只做这三个 App”、第 0c 节第 2 步、新的第 8 步）、README 两份、`PROJECT_STATE.md`、`00-审核说明.md`、审核提示词。
   只运行了 `python3 build.py`，和把 DIRECT、香港加回去看两处检查拦不拦（`docs/08` 第 36 轮“验证”）。
7. **交出审核提示词第二版以后使用者选了待决第 31 项 ②**（“31 项选二”，`docs/00` 最后一节）。改了（提交 `3ba4c58`）：
   - `generator/emit_mihomo.py`：`MIHOMO_GROUP_EXCLUDE_TYPES`（等于订阅上那串）；`_group_dict` 多一个 `simple` 参数，简易版拉订阅的组（`g.nodes` 不是 None）写 `exclude-type`，写明了 DIRECT、REJECT 就报错；`build` 传 `simple`；简易版筛选说明里多两行注释；
   - `generator/verify.py` 的 `check_simple` mihomo 一段：拉订阅的组（`include-all`、`include-all-providers`、`include-all-proxies`、`use`）必须写、按 `|` 拆开不分大小写不去空格比；不拉订阅的不能写；写明 DIRECT、REJECT 的不能写；
   - 依据：自己读的官方 mihomo v1.19.31 源码（`/root/proxy-vendor/src/mihomo`，提交 ab405bad）`adapter/outboundgroup/groupbase.go` 第 61、211–227 行、`parser.go` 第 178–183 行、`constant/adapters.go`；**官方内核实测没做**，放到最后跑（虚构订阅：名字像“香港 01”的 direct 条目、四种类型、去掉订阅上那一层只留组上的、大写写法）；
   - 版本：统一源、简易版 2026.12.13-3，生成器 1.24.0；
   - 测试（**写了、没运行**）：`tests/test_build_pipeline.py` 新的 `test_mihomo_simple_groups_exclude_type`；变异 M465–M477（共 477 类），全部静态核对过：都改得上，原有的 464 类改前改后改到同一行；
   - `private_vs_draft8.py`：版本号，第 5 条（两份 mihomo 简易版的 10 行 `exclude-type`、2 行说明，位置写死）和结构核对；在公开产物上对过规则，脚本没运行；
   - 文档：`docs/00`、`docs/01`（FlClash 导入那一步）、`docs/02`（新的“组上也写一层”）、`docs/06`（第 31 项移到“2026-12-13 你定下的事项”最后一行、第 30 项一行、第九份一节）、`docs/07`、`docs/08` 第 36 轮、`docs/09`（开头、“只做这三个 App”、第 0c 节第 0 步、新的第 9 步）、README 两份、`PROJECT_STATE.md`、`00-审核说明.md`、审核提示词第三版。
8. **下一步**：使用者把 `handoff/notes/r22_draft9/审核提示词-第九份送审稿.txt`（第三版）转给 GPT。报告回来：“需要改”就照常逐条核实、改、再交；“不需要改”就写“跑测试”的提示词，两边一起跑全部检查（单元测试、官方核对（含第 31 项 ② 的组上 `exclude-type` 实测）、全套 477 类变异、私密产物比较、版本对比、打包核对）。跑之前要先定稿（代码状态记下来）；跑出问题改了代码，就要重新定稿、重跑。

## 30. r23：家宽版，2026-12-22 起四个软件按最终诉求重写（分支 `claude/r23-residential-groups`）

1. **先看哪几份**：`PROJECT_STATE.md`（现在到哪一步）→ `docs/06`“最终诉求”一节（五条要求，和以前冲突的以它为准）→ `docs/01`（每个软件怎么导入）→ `docs/11`、`docs/10`（家宽版、简易版现在的样子）→ `handoff/notes/r23_design/进度.md`（一版一版做了什么、跑了什么）。
2. **交付方式**（使用者 12-22 定的）：只发提示词，不发配置文件；配置让测试的 AI 按提示词里的地址从 GitHub 下，地址固定在一个提交上；提示词写明这次更新了什么、分流要求和目的、怎么判断通过、发现问题以后先测准、再试着改、出补丁、复测。每个软件每个平台一份。
3. **四个软件的做法不一样了**：
   - Loon：还是整份 `.conf`，填订阅；
   - Stash：机场的配置照常导入，我们的是**覆写**（`dist/stash/*.stoverride`），两个机场用 `-2` 那份；
   - FlClash：机场的订阅照常导入，我们的是**扩展脚本**（`dist/flclash/*.js`），要 0.9.7 或更新；
   - 圈叉：整份 `.conf`；机场要用自己的 DNS 时抄进 `[dns]`，测试小工具能自动抄。
   - 以前的 `dist/stash/*.yaml`、`dist/mihomo/*.yaml` 照常生成，但不再推荐给 Stash、FlClash 用。
4. **查实一个问题，当天在全部软件、全部版本上一起查、一起改**，不等真机。来由：节点 DNS 的问题 12-04 的 FlClash 报告、12-21 的 Loon 报告里都有，只改了 Loon，12-22 使用者用 FlClash 时又撞上。
5. **检查环境**：`source ~/proxy-vendor/env.sh` 以后多了 `FLCLASH097_CORE_BIN`（FlClash 0.9.7 自带的内核 Concord）。`handoff/notes/r23_design/flclash_live/nodedns.py` 是假机场、假 DNS、假节点的整套实验，要 root 和网络命名空间；**它一导入就会运行 `main()`**，不要 `import`。旁边的 `mixorder.py` 看两个机场的节点在每个组里的先后，两个内核各跑一遍，不要 root，半分多钟。2026-12-28 起全部用 `run_all.py` 一次跑完。
6. **提示词**：`handoff/notes/r23_design/device-2026-12-22/模板/compose.py` 拼出来，出一版的步骤写在它开头（先提交新版，`--pin` 把测试副本固定到它，再提交、再拼），`--check` 核对拼出来的和模板一致。以前发出去的那几份留着当记录，不再重写。每份提示词写着自己的版本号，只有配置变了的软件才出新的。Loon 的 iPhone 版 3.5.5 起有 MCP：`device-2026-12-22/probe/loon_probe.py` 从同一个 Wi-Fi 里的电脑连它，用法看 iPhone 那份提示词。
7. **还没做的**：看 `PROJECT_STATE.md`。
