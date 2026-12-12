r22 第六份送审稿（2026-12-12：处理 GPT 对第五份送审稿 30e94ed 的审核；docs/08 第 33 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 399 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第五份送审稿的快速检查在 handoff/notes/r22_draft5/。

这一稿 20 份配置、4 份附属文件和第四、五份送审稿逐字节相同（统一源、简易版仍是 2026.12.08-1）；公开产物里只有 dist/manifest.json 变了
（生成器版本 1.18.0 → 1.19.0、统一源摘要）。改的是生成器、检查工具、测试和文档。

代码定稿提交 46ebc96（46ebc963ac592a7a6cb2d440aa69507537b46a79），代码状态（bash handoff/release/code_state.sh 的输出）
a530d5618e9355c6ae1022acdae3598999eb8b9ae4d83665edf3aeeba4f3b168。下面的日志都在这个提交上跑的（日志第 3 行写的提交号就是它），
之后的提交只加了这些日志、这份说明、审核提示词和文档。

  bash handoff/notes/r22_draft6/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第五份送审稿 30e94ed 的工程目录>
    （照 handoff/notes/r22_draft5/run_quick.sh 改的：私密产物改成和第五份送审稿逐项比（private_vs_draft5.py），多一步 mihomo_sub_probe.py，
     版本对比改成和 r21b、第五份送审稿比；第 33 轮 F17：开始和结束各记一次代码状态（不同就算失败，见 code-state.log）、每步记真实退出码
     和最后一行“结束：步骤名”、日志里的本机路径换成占位并在最后扫一遍。r28_probes.py 仍拿第三份送审稿对照，所以要给三个目录。
     所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。r21b 用的是会话分支 b9a9f14 的检出；第三、第五份送审稿用的是
     git archive ff735b4 / 30e94ed 解出来的目录）
  2026-12-12 07:01–07:20（UTC），提交 46ebc96：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 476 项通过
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：全部符合预期
                               （样例节点 26 个：转换 23 个、其中改名 3 个，跳过 3 个——跳过的是故意放进样例的不支持的写法；和第五份相同）
    icu-check.log              节点筛选正则在 ICU 上：ICU 与 Python、与手写期望都完全一致，长名字都按时结束
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（20774 个字段 / 取值）
    icons-check.log            图标地址都在图标仓库里（Apple Push 不在图标仓库的地址清单里，文件本身核对过，和前几稿一样）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write；F14 改成按端算以后）：检查通过
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft5.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第五份送审稿的对比.md
                               （和第五份送审稿比：20 份配置逐字节相同；2272 个节点名的分组两版完全相同）
    mutations-check-edits.log  399 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft5.log      带本地补充、虚构订阅和节点的私密产物 24 份，相对第五份送审稿逐项比（F16）：21 份逐字节相同；
                               SFA 转换报告、节点分组报告这两份按写明的方式不同（转换报告多“可以整段发给别人看”的一段等，
                               节点分组报告开头多 1 行说明）；私密 manifest 逐字段比，只有 generator_version、source_sha256
                               和这两份报告的摘要不同
    mihomo-sub-probe.log       F07、F09（官方 mihomo v1.19.31，本机 127.0.0.1 上临时起内核）：5/5 项符合——
                               主配置里有孤立代理码位的转义时 -t 整份不通过（对照通过）；订阅里有时整个订阅一个节点都读不进来
                               （对照能读到）；订阅里名为“香港 01”的 type: direct 条目进了按“香港”筛的组而且默认选它；
                               订阅上加 exclude-type: "direct|dns|reject|rematch" 以后它进不了组、普通节点还在
    lb-udp-probe.log           第 32 轮 R01：四种情况都符合预期（负载均衡原样时 UDP 交给 Claude 组，不直连、不换组；加 disable-udp 时被拒绝）
    int-range-probe.log        第 32 轮 R07：七个字段 × 六个值，转换器收下的两版官方 sing-box 都过；四份 SFA 配置两版都过
    udp-dist-probe.log         生成出来的两份 core 配置在官方 mihomo 上核对 UDP（R12 改严以后的判据）：全部符合
    r28-probes.log、udp-fallthrough.log、review-probes-1206.log、review-probes-r22b.log、singbox-enum-sweep.log
                               前几份送审稿那几批探针在这一版上重跑：全部符合
    code-state.log             开始和结束的代码状态相同（1b9463b512e3b67a：这是 run_quick.sh 自己算的，包括 dist 和这一稿的核对脚本，
                               和上面 code_state.sh 的值不是同一种算法）
  另外（不在 run_quick.sh 里，和它同时开跑；变异都在临时副本里做，不碰仓库）：
    mutations-trial-targeted.log  2026-12-12 07:01–07:04（UTC），提交 46ebc96。变异试跑：这一稿新加的 30 类（M370–M399）、
                               跟着代码改写的 7 类（M315、M339、M353–M356、M365）、预设的那项测试这一轮改过期望的 14 类（M212、M215、M217、
                               M232、M233、M262、M263、M272、M325、M338、M342、M343、M364、M366），共 51 类；每类只跑预设的那一项测试
                               （先把这 33 项测试在没改的副本上跑一遍当基线）：基线通过，51/51 被发现，其中只靠报错发现的 0 类
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 399 类等使用者通知再跑。
  定稿前的预跑（未定稿的工作区，48 类，当时 M399 只靠报错发现、把那项测试改成断言以后才定稿）不算这一稿的结果，没留日志。
  官方内核结果快照（tests/data/real_sets.json）没有重录：配置没变，快照里记的配置摘要也没变（自动测试里核对快照的几项都通过）。
日志里本机的仓库目录、临时目录、r21b 目录、第三 / 第五份送审稿的目录、工作目录、放官方程序和上游数据的目录、用户目录
换成了 <repo>、<tmp>、<r21b>、<draft3>、<draft5>、<work>、<vendor>、<home>（run_quick.sh 最后扫了一遍，没有漏的）。

同目录的其他文件：
  审核提示词-第六份送审稿.txt   给审核方的完整审核提示词（使用者 2026-12-07 要求按“新的 AI”来写）
  run_quick.sh                 上面的快速检查
  mutation_trial.py            变异试跑（上面那 51 类）；找不到或同名不唯一的预设测试直接退出 2
  mihomo_sub_probe.py          F07、F09：官方 mihomo 上坏字符的订阅、direct 条目、exclude-type
  private_vs_draft5.py         私密产物（虚构订阅和节点）相对第五份送审稿逐项比，只允许写明的几处不同
  与r21b的对比.md、与第五份送审稿的对比.md   版本对比报告（tools/compare_versions.py）
审核方的反例（F02、F03 的反例、F04 的两个例子、F09、F10、F11 第 3 点、F12、F13 的三个例子）是在第五份送审稿的代码上交互跑的，
没有存成日志；现在的测试里各有对应的用例。
