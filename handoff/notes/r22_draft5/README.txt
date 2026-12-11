r22 第五份送审稿（2026-12-11：处理 GPT 对第四份送审稿 289a187 的审核；docs/08 第 32 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 369 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第四份送审稿的快速检查在 handoff/notes/r22_draft4/。

这一稿 20 份配置和第四份送审稿逐字节相同（统一源、简易版仍是 2026.12.08-1）；改的是生成器（1.18.0）、检查工具、测试和文档。

定稿经过（docs/08 第 32 轮“我自己的错”第 5 条）：
  56ee183  第一次定稿。定向变异试跑 19/21（logs/mutations-trial-targeted-first.log）：M363、M365 没被发现
  576304f  补强两项测试，第二次定稿。在它上面开跑的快速检查和试跑半途停掉（发现注释和 M365 的说明文字还写着错的反例），作废，没留日志
  9a85d14  改正 generator/regions.py 的一句注释和 M365 的说明文字，第三次定稿（代码状态 334f5c71211638640e84da96e0520d2e2552e58096a02beba4e18feee5694280）
下面的日志都在第三次定稿以后跑的（日志第 3 行写的是开跑时的提交 1d19d26：它在 9a85d14 之后只改了文档，代码和产物相同）。

  bash handoff/notes/r22_draft5/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录> <第四份送审稿 289a187 的工程目录>
    （照 handoff/notes/r22_draft4/run_quick.sh 改的：私密产物改成和第四份送审稿比（private_vs_draft4.py），官方程序核对多两份
     （lb_udp_probe.py、int_range_probe.py），udp_dist_probe.py 用 R12 改严以后的判据、日志写到这里，版本对比改成和 r21b、第四份送审稿比；
     r28_probes.py 仍拿第三份送审稿对照，所以要给三个目录。所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。
     r21b 用的是会话分支 b9a9f14 的检出；第三、第四份送审稿用的是 git archive ff735b4 / 289a187 解出来的目录）
  2026-12-11 22:34–22:53（UTC），提交 1d19d26（代码和产物与第三次定稿 9a85d14 相同，日志第 3 行；代码状态 334f5c71…）：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 453 项通过
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：全部符合预期
                               （样例节点 26 个：转换 23 个、其中改名 3 个，跳过 3 个——跳过的是故意放进样例的不支持的写法；和第四份相同）
    icu-check.log              节点筛选正则在 ICU 上：ICU 与 Python、与手写期望都完全一致，长名字都按时结束
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（20774 个字段 / 取值）
    icons-check.log            图标地址都在图标仓库里
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write；R11 改成按端读广告例外以后）：检查通过
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft4.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第四份送审稿的对比.md
                               （和第四份送审稿比：20 份配置逐字节相同；2272 个节点名的分组两版完全相同）
    mutations-check-edits.log  369 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft4.log      带本地补充、虚构订阅和节点的私密产物 24 份：23 份和第四份送审稿逐字节相同，私密 manifest 本身核对过
                               （私密配置里不写生成器版本，所以连版本号也没差）
    lb-udp-probe.log           R01：四种情况都符合预期（负载均衡原样时 UDP 交给 Claude 组，不直连、不换组；加 disable-udp 时被拒绝）
    int-range-probe.log        R07：七个字段 × 六个值，转换器收下的两版官方 sing-box 都过；按 32 位保守多拦的是七个字段的 2^31；
                               审核方的例子跳过 vm / at / ss 三个、好节点留下，四份 SFA 配置两版都过
    udp-dist-probe.log         生成出来的两份 core 配置在官方 mihomo 上核对 UDP（R12 改严以后的判据），32 项都符合
    r28-probes.log、udp-fallthrough.log、review-probes-1206.log、review-probes-r22b.log、singbox-enum-sweep.log
                               前几份送审稿那几批探针在这一版上重跑：全部符合
  另外（不在 run_quick.sh 里）：
    mutations-trial-targeted.log  变异试跑：这一稿新加和改写的 21 类（M224、M326、M336、M339、M353–M369；预设都是测试名），
                               每类只跑预设的那一项测试（先把这 17 项测试在没改的副本上跑一遍当基线）：基线通过，21/21 被发现
    mutations-trial-targeted-first.log  第一次定稿 56ee183 上的同一试跑：19/21（见上）
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 369 类等使用者通知再跑。
  官方内核结果快照（tests/data/real_sets.json）没有重录：配置没变，快照里记的配置摘要也没变（自动测试里核对快照的几项都通过）。
日志里本机的仓库目录、临时目录、r21b 目录、第三 / 第四份送审稿的目录、工作目录换成了 <repo>、<tmp>、<r21b>、<draft3>、<draft4>、<work>；
放官方程序和上游数据的目录（~/proxy-vendor）照原样留着，和 docs/evidence/ 的日志一样。

同目录的其他文件：
  审核提示词-第五份送审稿.txt   给审核方的完整审核提示词（使用者 2026-12-07 要求按“新的 AI”来写）
  run_quick.sh                 上面的快速检查
  mutation_trial.py            变异试跑（这一稿新加和改写的 21 类）
  lb_udp_probe.py              R01：完整版的“负载均衡”组和 UDP，官方 mihomo 上四种情况（手动、自动、负载均衡原样、负载均衡加 disable-udp）
  int_range_probe.py           R07：sing-box 里是 Go int 的七个字段 × 六个值，两版官方 sing-box 收不收，和转换器的判断对照；
                               再按审核方的例子跑 build.py --singbox-nodes，四份 SFA 配置两版都要过
  private_vs_draft4.py         私密产物（虚构订阅和节点）相对第四份送审稿只该差生成器版本号
  与r21b的对比.md、与第四份送审稿的对比.md   版本对比报告（tools/compare_versions.py）
审核方的反例（R03 的 6 个、R05、R06、R08、R09、R11）是在第四份送审稿的代码上交互跑的，没有存成日志；现在的测试里各有对应的用例。
