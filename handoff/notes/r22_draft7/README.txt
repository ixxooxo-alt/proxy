r22 第七份送审稿（2026-12-12：处理 GPT 对第六份送审稿 46ebc96 的审核；docs/08 第 34 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 411 类）：全套变异等代码定下来再跑（2026-12-12 使用者：“代码定下来再跑”，
docs/00 最后一节），run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第六份送审稿的快速检查在 handoff/notes/r22_draft6/。

这一稿 dist/ 整个和第六份送审稿逐字节相同（20 份配置、4 份附属文件、dist/manifest.json；统一源、简易版仍是 2026.12.08-1，生成器仍是 1.19.0）。
改的是检查工具（tools/check_connections.py、tools/check_mutations.py）、测试、这一稿的核对脚本和文档。
范围（2026-12-12 使用者定的）：只维护 FlClash（mihomo 简易版）、Loon 和 Stash 的简易版 / 严格版；完整版、Quantumult X、sing-box / SFA 冻结，
照常生成、照常跑测试和下面的官方核对，它们自己的问题只记录（docs/06“2026-12-12（r22 第七份送审稿）”一节）。

代码定稿提交 06da2b4（06da2b4ead35f49de28871d75721718a80e6da81），代码状态（bash handoff/release/code_state.sh 的输出）
e956f03403bc179fc3d4c1a9e95b7a13106498d99e9467b5480c1c1799880ce4。下面的日志都在这个提交上跑的（日志第 3 行写的提交号就是它），
之后的提交只加了这些日志、这份说明、审核提示词和文档。

  bash handoff/notes/r22_draft7/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第六份送审稿 46ebc96 的工程目录>
    （照 handoff/notes/r22_draft6/run_quick.sh 改的：私密产物改成和第六份送审稿比（private_vs_draft6.py，这一轮没动生成器，24 份应当
     全部逐字节相同，文件名和私密清单的键写死），订阅探针换成这一稿的 mihomo_sub_probe.py，版本对比改成和 r21b、第六份送审稿比；
     第 34 轮 D6-15：每步只认倒数第二行正好是“退出码：0”、最后一行是“结束：步骤名”、全文只有一行“退出码：”；代码状态覆盖这一稿
     调用的全部旧脚本，没加进 Git 的文件连内容一起算；本机路径的检查加上放第三方下载的目录。r28_probes.py 仍拿第三份送审稿对照，
     所以要给三个目录。所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。r21b 用的是会话分支 b9a9f14 的检出；第三、第六份送审稿
     用的是 git archive ff735b4 / 46ebc96 解出来的目录）
  2026-12-12 12:04–12:24（UTC），提交 06da2b4：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 483 项通过（第六份 476 项；tests/test_check_connections.py 加 6 项、tests/test_run_checks.py 加 1 项）
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：20 项全部符合
                               （2308 个假节点、650 个手写期望；简易版：香港 124、日本 109、韩国 30、台湾 42、新加坡 31、美国 187、其他地区 1764，
                               国外默认 2277 项（写明的 7 个 + 节点 2270 个），境外DNS 432 个；样例节点 26 个：转换 23 个、其中改名 3 个，
                               跳过 3 个——跳过的是故意放进样例的不支持的写法；和第六份相同）
    icu-check.log              节点筛选正则在 ICU 74 上：ICU 与 Python、与手写期望都完全一致；全部节点那一条 8352 字节（带本地补充样例 8691 字节）；
                               长名字都按时结束
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（20774 个字段 / 取值）
    icons-check.log            图标地址都在图标仓库里（Apple Push 不在图标仓库的地址清单里，文件本身核对过，和前几稿一样）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write）：检查通过
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft6.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第六份送审稿的对比.md
                               （和第六份送审稿比：20 份配置逐字节相同；2272 个节点名的分组两版完全相同）
    mutations-check-edits.log  411 类变异的改动都能套到当前代码上（M268、M269 改成找现在的代码；改 tools/check_mutations.py 本身的变异，
                               要找的旧代码出现在变异清单以后算没命中——第 34 轮自查，M411）
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft6.log      带本地补充、虚构订阅和节点的私密产物 24 份（文件名写死），相对第六份送审稿：除 manifest.json 以外 23 份逐字节相同，
                               私密 manifest 7 个字段逐个相同（这一轮没动生成器）
    mihomo-sub-probe.log       第 34 轮 D6-12 重写（官方 mihomo v1.19.31，本机 127.0.0.1 上临时起内核）：11/11 项符合——
                               主配置里有孤立代理码位的转义时 -t 整份不通过（对照通过）；订阅里有时整个订阅一个节点都读不进来（对照能读到）；
                               订阅里名为“香港 01”的 type: direct 条目进了按“香港”筛的组而且默认选的正是它；direct、dns、reject、rematch
                               四种逐一试：不加 exclude-type 都进组，加了都进不了组、普通节点还在；rematch 缺目标字段时整个订阅一个节点都读不进来，
                               加了 exclude-type 时这一条在解析之前就被筛掉、普通节点照常读进来；exclude-type 写成大写也排除
    lb-udp-probe.log           第 32 轮 R01：四种情况都符合预期
    int-range-probe.log        第 32 轮 R07：两版官方 sing-box 都符合预期
    udp-dist-probe.log         生成出来的两份 core 配置在官方 mihomo 上核对 UDP：全部符合
    r28-probes.log、udp-fallthrough.log、review-probes-1206.log、review-probes-r22b.log、singbox-enum-sweep.log
                               前几份送审稿那几批探针在这一版上重跑：全部符合
    code-state.log             开始和结束的代码状态相同（2caa569e11b4ee48：这是 run_quick.sh 自己算的，包括 dist 和这一稿调用的核对脚本，
                               和上面 code_state.sh 的值不是同一种算法）
    每一步的日志倒数第二行都是“退出码：0”、最后一行是“结束：步骤名”、全文只有一行“退出码：”（D6-15 的判法）。
  另外（不在 run_quick.sh 里，快速检查结束以后跑；变异都在临时副本里做，不碰仓库）：
    mutations-trial-targeted.log  2026-12-12 12:24–12:27（UTC），提交 06da2b4。变异试跑：这一轮动过的两个工具
                               （tools/check_connections.py、tools/check_mutations.py）上的 31 类——新加的 M400–M411、跟着代码改写的 M354、M374、
                               M377、M378、M268、M269，同一个工具上原有的 M291、M292、M395、M336、M353、M355、M356、M370–M373、M375、M376；
                               每类只跑预设的那一项测试（先把这 25 项测试在没改的副本上跑一遍当基线）：基线通过，31/31 被发现（都是断言失败，
                               失败项里有预设的信息），只有报错、列为待核的 0 类
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 411 类等代码定下来再跑（两边一起跑）。
  定稿前的预跑（未定稿的工作区，30 类，当时还没有 M411）28/30：M268、M269 没被发现，查出它们从第 33 轮起改到的是变异清单里自己那一行
  （docs/08 第 34 轮“我自己的错”第 2 条）；改好以后才定稿。那次预跑不算这一稿的结果，没留日志。
  官方内核结果快照（tests/data/real_sets.json）没有重录：配置没变，快照里记的配置摘要也没变（自动测试里核对快照的几项都通过）。
日志里本机的仓库目录、临时目录、r21b 目录、第三 / 第六份送审稿的目录、工作目录、放官方程序和上游数据的目录、用户目录
换成了 <repo>、<tmp>、<r21b>、<draft3>、<draft6>、<work>、<vendor>、<home>（run_quick.sh 最后扫了一遍，也查了放第三方下载的目录，没有漏的）。
这一稿没有在 macOS、Windows、Python 3.10 上跑；没有真机测试；各 App 带的内核（不是 v1.19.31 的）上的 exclude-type 和坏字符订阅没有核对。

同目录的其他文件：
  审核提示词-第七份送审稿.txt   给审核方的完整审核提示词（按“新的 AI”来写；2026-12-12 起只审 FlClash、Loon、Stash 的简易版，不交压缩包）
  run_quick.sh                 上面的快速检查
  mutation_trial.py            变异试跑（上面那 31 类）；找不到或同名不唯一的预设测试直接退出 2
  mihomo_sub_probe.py          第 34 轮 D6-12：官方 mihomo 上坏字符的订阅、四种特殊类型的条目、exclude-type
  private_vs_draft6.py         私密产物（虚构订阅和节点）相对第六份送审稿逐项比，文件名和私密清单的键写死
  与r21b的对比.md、与第六份送审稿的对比.md   版本对比报告（tools/compare_versions.py）
审核方的反例（D6-01–D6-05、D6-07 的例子；冻结部分 D6-06、D6-08、D6-10 的复现，D6-09 读代码确认）是在第六份送审稿 / 这一稿的代码上交互跑的，没有存成日志；
在范围内的那几条，现在的测试里各有对应的用例（tests/test_check_connections.py）。
