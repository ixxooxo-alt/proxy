r22 第八份送审稿（2026-12-12：按使用者 12-12 定的第 24、25、27、30 项改；docs/08 第 35 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 432 类）：全套变异等 GPT 审不出问题、代码定下来再跑（2026-12-12 使用者：
“代码定下来再跑”，docs/00），run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第七份送审稿的快速检查在 handoff/notes/r22_draft7/。

这一稿配置变了：统一源、简易版 2026.12.08-1 → 2026.12.12-2，生成器 1.19.0 → 1.21.0。有意改的只有四类：
  mihomo 四份配置的每个订阅加 exclude-type: "direct|dns|reject|rematch"（第 30 项 ②）；
  Stash 四份配置的 dns 段加 ipv6: false（第 27 项 ②）；
  Claude 组的 Stripe、Intercom、Sift 从 4 条换成 28 条后缀，相关的放行例外、共享排除跟着去 Claude（第 25 项，五端都变）；
  Loon 四份配置里原来交给“国内直连”组的规则直接写 DIRECT：25 条本地国内规则、末尾的 GEOIP,CN、严格版的两份国内域名清单；
  “国内直连”组留着（Apple AI、Apple Push 用），组上面加一行说明（第 24 项 ②）。
第 24 项是第一次交出审核提示词（定稿 108e968，2026.12.12-1，生成器 1.20.0）以后使用者才定的：改完重新定稿、下面的检查全部重跑，
审核提示词原地改写、重新交给使用者。108e968 上的结果记在最后一段。
范围（2026-12-12 使用者定的）：只维护 FlClash（mihomo 简易版）、Loon 和 Stash 的简易版 / 严格版；完整版、Quantumult X、sing-box / SFA 冻结，
照常生成、照常跑测试和下面的官方核对；共用的规则和共用的生成段改了，冻结的产物跟着变。

代码定稿提交 ba522cf（ba522cfb3d245a4f642293778a338faf4db8eb9f），代码状态（bash handoff/release/code_state.sh 的输出）
8b8a262783723d77c7101741f9a1dbf8f47b28d32ba8c0375168206762e13410。下面的日志都在这个提交上跑的（日志第 3 行写的提交号就是它），之后的提交只加了这些日志、这份说明、审核提示词和文档。
例外：real-routes-snapshot.log 是第一次定稿以前跑的（它写出的快照 tests/data/real_sets.json 从那时起没有变，见下）。

  bash handoff/notes/r22_draft8/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第七份送审稿 06da2b4 的工程目录>
    （照 handoff/notes/r22_draft7/run_quick.sh 改的：私密产物改成和第七份送审稿比（private_vs_draft7.py：这一稿有意改了配置，
     只许差版本号、exclude-type 一行、Stash 的 ipv6: false、带 Stripe / Intercom / Sift 域名的行、报告里的说法，和 Loon 里成对的
     “国内直连 → DIRECT”（删掉的一行把去向换成 DIRECT 正好是新增的一行）、“国内直连”组上面那一行说明，文件集合写死，
     开头先跑 12 项自检，确认这种比法查得出别的改动）；版本对比改成和 r21b、第七份送审稿比；订阅探针仍用第七份的 mihomo_sub_probe.py。
     判法和第七份相同：每步只认倒数第二行正好是“退出码：0”、最后一行是“结束：步骤名”、全文只有一行“退出码：”。
     r21b 用的是会话分支 b9a9f14 的检出；第三、第七份送审稿用的是 git archive ff735b4 / 06da2b4 解出来的目录）
  2026-12-12 23:37–23:57（UTC），提交 ba522cf：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 488 项通过（第七份 483 项；tests/test_build_pipeline.py 加 2 项，tests/test_strict.py 加 3 项）
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：20 项全部符合
                               （2308 个假节点、650 个手写期望；简易版：香港 124、日本 109、韩国 30、台湾 42、新加坡 31、美国 187、其他地区 1764，
                               国外默认 2277 项（写明的 7 个 + 节点 2270 个），境外DNS 432 个；和第七份相同。日志里有一行 FATAL，是“HTTP 出站带
                               network 字段”那一项自检故意让 sing-box 报错，预期失败、判为符合）
    icu-check.log              节点筛选正则在 ICU 74 上：ICU 与 Python、与手写期望都完全一致；全部节点那一条 8352 字节（带本地补充样例 8691 字节）；
                               长名字都按时结束（这一稿没动地区词表）
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（21182 个字段 / 取值；第七份 20774 个，多的是 exclude-type 和新规则；
                               第 24 项只改 Loon，这个数不变）
    icons-check.log            图标地址都在图标仓库里（Apple Push 不在图标仓库的地址清单里，文件本身核对过，和前几稿一样）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write）：检查通过；核对域名规则 916 条，社区来源 563 条
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft7.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第七份送审稿的对比.md
                               （和第七份送审稿比：Stripe / Intercom / Sift、exclude-type、Stash 的 dns.ipv6 和 108e968 时相同；Loon 多了第 24 项：
                               标准版 [Rule] 新增 27 条、删除 3 条、改动 28 条（三家的地址，加上 GEOIP,CN 的去向和 25 条国内规则改成 DIRECT），
                               严格版 [Rule] 新增 26 条、删除 2 条、改动 29 条，[Remote Rule] 改动 2 条（两份国内域名清单的 policy）；
                               组上面那一行说明是注释，报告不比注释；2272 个节点名的分组两版完全相同）
    mutations-check-edits.log  432 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft7.log      带本地补充、虚构订阅和节点的私密产物 24 份（文件名写死），相对第七份送审稿：12 项自检都通过；改动的行全部归得进
                               这一稿有意改的几类（Claude 三家 784 行、Loon 国内去向改 DIRECT 216 行、Loon 组说明 4 行、dns.ipv6 4 行、exclude-type 4 行，
                               别的只有版本号）；私密 manifest 的字段相符
    mihomo-sub-probe.log       第七份的探针在这一版上重跑（官方 mihomo v1.19.31，本机 127.0.0.1 上临时起内核）：11/11 项符合
    lb-udp-probe.log、int-range-probe.log、udp-dist-probe.log、r28-probes.log、udp-fallthrough.log、review-probes-1206.log、
    review-probes-r22b.log、singbox-enum-sweep.log
                               前几份送审稿那几批探针在这一版上重跑：全部符合
    code-state.log             开始和结束的代码状态相同（3869b65d59fc3913：这是 run_quick.sh 自己算的，包括 dist 和这一稿调用的核对脚本，
                               和上面 code_state.sh 的值不是同一种算法）
    每一步的日志倒数第二行都是“退出码：0”、最后一行是“结束：步骤名”、全文只有一行“退出码：”。
  另外（不在 run_quick.sh 里）：
    real-routes-snapshot.log   2026-12-12 15:56–16:12（UTC），第一次定稿以前、第 25 项的规则源已经改完的工作区上（日志开头写了）。官方内核结果快照
                               tests/data/real_sets.json 重录：用例与排除项 353 条、不同的目标 326 个（第四份时 313 个）；DNS 去向 sing-box 22 条、
                               mihomo 15 条，拨号解析各 12 条；全部一致。第 24 项以后没有重录：快照记的是 mihomo、sing-box 的规则和 DNS 段的摘要
                               （不含注释和版本号），第 24 项只改 Loon，摘要不变；测试里核对快照的几项在上面三个 Python 版本上都通过
    mutations-trial-targeted.log  2026-12-13 00:00–00:03（UTC），提交 ba522cf，快速检查结束以后。变异试跑 32 类：第一次交出时的 21 类，
                               加上第 24 项新加的 M426–M432、跟着改写的 M76、M78、M87、改了预设文字的 M77；每类只跑预设的那一项测试
                               （先把这 12 项测试在没改的副本上跑一遍当基线）：基线通过，32/32 被发现（都是断言失败，失败项里有预设的信息），
                               只有报错、列为待核的 0 类。（同一提交上先跑过一次，日志开头没写运行时间和提交，结果相同；按第一次定稿时的格式重跑、覆盖）
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 432 类等 GPT 审不出问题、代码定下来再跑。
日志里本机的仓库目录、临时目录、r21b 目录、第三 / 第七份送审稿的目录、工作目录、放官方程序和上游数据的目录、用户目录
换成了 <repo>、<tmp>、<r21b>、<draft3>、<draft7>、<work>、<vendor>、<home>（run_quick.sh 最后扫了一遍，也查了放第三方下载的目录，没有漏的）。
这一稿没有在 macOS、Windows、Python 3.10 上跑；没有真机测试（第 24 项改完以后 Loon 切换配置时还出不出“Can not find policy”，要按 docs/09 第 0b 节第 7 步看）；exclude-type 只在官方 mihomo v1.19.31 的 Linux 程序上核对过（FlClash 带的
v1.19.34、App 上没试）；Stash 的 dns.ipv6: false 没有在 App 上核对；claude.ai 付款、客服实际连哪些地址没有登录账号抓过。

同目录的其他文件：
  审核提示词-第八份送审稿.txt   给审核方的完整审核提示词（按“新的 AI”来写；只审 FlClash、Loon、Stash 的简易版，不交压缩包）
  run_quick.sh                 上面的快速检查
  mutation_trial.py            变异试跑（32 类；第一次交出时 21 类）；找不到或同名不唯一的预设测试直接退出 2
  private_vs_draft7.py         私密产物（虚构订阅和节点）相对第七份送审稿逐行归类，文件名写死，自带 12 项自检
  与r21b的对比.md、与第七份送审稿的对比.md   版本对比报告（tools/compare_versions.py）

第二次定稿 108e968（代码状态 ecfce4d216bb24ee187450f302dd19463fa80207c63ca02546db0219ccbb137e）上的结果（被上面这一次取代，留作记录；
那批快速检查的日志被这次重跑覆盖了，Git 历史里还在，提交 92d4742）：
  2026-12-12 16:59–17:21（UTC），提交 108e968：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 485 项通过（第七份 483 项；tests/test_build_pipeline.py 加 2 项）
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：20 项全部符合
                               （2308 个假节点、650 个手写期望；简易版：香港 124、日本 109、韩国 30、台湾 42、新加坡 31、美国 187、其他地区 1764，
                               国外默认 2277 项（写明的 7 个 + 节点 2270 个），境外DNS 432 个；样例节点 26 个：转换 23 个、其中改名 3 个，
                               跳过 3 个——跳过的是故意放进样例的不支持的写法；和第七份相同）
    icu-check.log              节点筛选正则在 ICU 74 上：ICU 与 Python、与手写期望都完全一致；全部节点那一条 8352 字节（带本地补充样例 8691 字节）；
                               长名字都按时结束（和第七份相同：这一稿没动地区词表）
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（21182 个字段 / 取值；第七份 20774 个，多的是 exclude-type 和新规则）
    icons-check.log            图标地址都在图标仓库里（Apple Push 不在图标仓库的地址清单里，文件本身核对过，和前几稿一样）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write）：检查通过；核对域名规则 916 条（第七份 892 条），社区来源 563 条（和第七份相同；
                               新加的 28 条后缀的依据是三家的官方文档，不是社区来源）
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft7.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第七份送审稿的对比.md
                               （和第七份送审稿比：规则的增删改都是 Stripe / Intercom / Sift 的（例如 Loon、Stash 每份新增 26 条、删除 2 条、改动 3 条；
                               mihomo 的 nameserver-policy、sing-box 合并规则的分组跟着变）；mihomo 四份订阅上多了 exclude-type；Stash 四份 dns 段
                               多了 ipv6: false；2272 个节点名的分组两版完全相同。报告按条拆开比，sing-box 合并在一条里的规则拆开以后会显示成新增 /
                               删除；逐条归类的严格核对是下面的 private-vs-draft7）
    mutations-check-edits.log  425 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft7.log      带本地补充、虚构订阅和节点的私密产物 24 份（文件名写死），相对第七份送审稿：7 项自检都通过；改动的行全部归得进
                               这一稿有意改的几类（Claude 三家 784 行、dns.ipv6 4 行、exclude-type 4 行，别的只有版本号）；私密 manifest 的字段相符
    mihomo-sub-probe.log       第七份的探针在这一版上重跑（官方 mihomo v1.19.31，本机 127.0.0.1 上临时起内核）：11/11 项符合
                               （direct、dns、reject、rematch 四种：不加 exclude-type 都进组，加了都进不了组、普通节点还在；写坏的 rematch 加了
                               exclude-type 时订阅照常读进来；大写也排除）
    lb-udp-probe.log、int-range-probe.log、udp-dist-probe.log、r28-probes.log、udp-fallthrough.log、review-probes-1206.log、
    review-probes-r22b.log、singbox-enum-sweep.log
                               前几份送审稿那几批探针在这一版上重跑：全部符合
    code-state.log             开始和结束的代码状态相同（067a53670a93536b：这是 run_quick.sh 自己算的，包括 dist 和这一稿调用的核对脚本，
                               和上面 code_state.sh 的值不是同一种算法）
    每一步的日志倒数第二行都是“退出码：0”、最后一行是“结束：步骤名”、全文只有一行“退出码：”。
  另外（不在 run_quick.sh 里）：
    real-routes-snapshot.log   2026-12-12 15:56–16:12（UTC），定稿以前、规则源已经改完的工作区上（日志开头写了）。官方内核结果快照 tests/data/real_sets.json
                               重录：用例与排除项 353 条、不同的目标 326 个（第四份时 313 个）；DNS 去向 sing-box 22 条、mihomo 15 条，拨号解析各 12 条；
                               全部一致。快照写进了定稿提交，测试里核对快照的几项在上面三个 Python 版本上都通过
    mutations-trial-targeted-108e968.log  2026-12-12 17:21–17:25（UTC），提交 108e968，快速检查结束以后。变异试跑：这一稿新加的 M412–M425，
                               跟着改写的 M40，同一处代码上原有的 M133、M331、M332、M333、M386、M387，共 21 类；每类只跑预设的那一项测试
                               （先把这 7 项测试在没改的副本上跑一遍当基线）：基线通过，21/21 被发现（都是断言失败，失败项里有预设的信息），
                               只有报错、列为待核的 0 类
    mutations-trial-targeted-d8f066b.log  第一次定稿 d8f066b 上的同一试跑（16:51–16:54）：20/21，M417 只有报错、没有断言失败（待核）。
                               原因在测试（c["dns"]["ipv6"] 取不到键时是报错），改成 .get 以后重新定稿成 108e968、全部重跑（docs/08 第 35 轮）。
                               d8f066b 上的快速检查也全部通过过，那批日志被这次重跑覆盖了（Git 历史里还在）
