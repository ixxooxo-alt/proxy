r22 第四份送审稿（2026-12-08 定稿：第 28 轮简易版审核、第 29 轮 GPT 对问题包的回答、第 30 轮对比 GPT 的重写版，和使用者 12-08 的决定；docs/08 第 28–30 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 352 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第三份送审稿的快速检查在 handoff/notes/r22_draft3/。

  bash handoff/notes/r22_draft4/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录>
    （照 handoff/notes/r22_draft3/run_quick.sh 改的：私密产物改成和第三份送审稿比（private_vs_draft3.py，按 12-08 的写法逐条核对 mihomo 的 UDP 拒绝），
     官方程序核对多三份（r28_probes.py、udp_fallthrough_probe.py、udp_design/udp_dist_probe.py），版本对比改成和 r21b、第三份送审稿比；
     所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。r21b 用的是会话分支 b9a9f14 的检出；第三份送审稿用的是 git archive ff735b4 解出来的目录）
  2026-12-11 14:51–15:09（UTC），提交 9eafd77（代码和产物与提交相同，日志第 3 行；代码状态 4bdd711a…，和定稿提交 6e57ace 相同）：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 441 项通过
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：全部符合预期
                               （样例节点 26 个：转换 23 个、其中改名 3 个，跳过 3 个——跳过的是故意放进样例的不支持的写法；mihomo 实际分组用 2308 个假节点）
    icu-check.log              节点筛选正则在 ICU 上：ICU 与 Python、与手写期望都完全一致，长名字都按时结束
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（20774 个字段 / 取值；含 AND 里的子规则类型、订阅 override 的键）
    icons-check.log            图标地址都在图标仓库里（82 个组名）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write）：域名规则 892 条，社区来源 563 条，检查通过
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log、compare-draft3.log  tools/compare_versions.py，报告是同目录的 与r21b的对比.md、与第三份送审稿的对比.md
                               （报告去掉了注释，所以 12-11 改的那句配置注释不在里面；报告和 12-08 的逐字相同）
    mutations-check-edits.log  352 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，32 项
    private-vs-draft3.log      带本地补充、虚构订阅和节点的私密产物，相对第三份送审稿只差这一轮有意改的地方（24 份；每条 UDP 拒绝都和上一条对得上）
    r28-probes.log             第 28 轮 SFA 的几条，四部分都符合预期
    udp-fallthrough.log        官方 mihomo 上 UDP 去哪（“原样”那几遍没有 UDP 直连，也没有被跳过的组）
    udp-dist-probe.log         生成出来的两份 core 配置原样在官方 mihomo 上核对 UDP，32 项都符合
    review-probes-1206.log、review-probes-r22b.log、singbox-enum-sweep.log  前两份送审稿那几批探针在这一版上重跑：全部符合
  第一次在定稿提交 6e57ace 上跑（14:34 起）时 review-probes-1206 退出：它用的 handoff/notes/r22b_review_probes.py 读 mihomo 的 /providers/proxies，
  碰上了控制接口先于订阅就绪、回 "providers": null 的窗口（AttributeError）。配置和代码没问题，探针改成读到 null 时接着等（9eafd77），整套重跑，上面是重跑的日志
  （docs/08 第 31 轮“我自己的错”第 4 条）。
  另外（不在 run_quick.sh 里）：
    real-routes-snapshot.log   官方内核快照（tests/data/real_sets.json）重新生成的输出（12-11 写进 mihomo 配置的一句说明改了，配置的摘要跟着变）：
                               用例与排除项 336 条、不同的目标 313 个，三个官方内核和模拟器的结果与人工期望全部一致；除了日期和配置摘要，快照内容和 12-08 的相同
    mutations-trial-targeted.log  变异试跑：这一稿新加和改写的 60 类（预设都是测试名），每类只跑预设的那一项测试（先把这 33 项测试在没改的副本上跑一遍当基线）。
                               在 6e57ace 上跑（和 9eafd77 代码状态相同）：基线通过，60/60 被发现
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 352 类等使用者通知再跑。
  第 31 轮的规则计时（udp_design/rule-scan-timing-*.log）在 99ec161 的产物上量的，之后产物只改了一句注释。
日志里本机的仓库目录、临时目录、r21b 目录、第三份送审稿的目录、工作目录换成了 <repo>、<tmp>、<r21b>、<draft3>、<work>；
放官方程序和上游数据的目录（~/proxy-vendor）照原样留着，和 docs/evidence/ 的日志一样。
同目录的其他文件：
  审核提示词-第四份送审稿.txt   给审核方的完整审核提示词（使用者 2026-12-07 要求按“新的 AI”来写）
  mutation_trial.py            变异试跑（这一稿新加和改写的 60 类）
  private_vs_draft3.py         私密产物和第三份送审稿比（按 12-08 的写法）
  r28_probes.py                第 28 轮第一部分第 2–4 条（SFA 的多链接、回显、uuid / 时长、坏节点），官方 sing-box 判断
  udp_fallthrough_probe.py     第 28 轮第一部分第 1 条：官方 mihomo 上 UDP 去哪（12-07 写的，四种组合；“原样”那几遍在 12-08 的写法下仍不应有直连、被跳过的组）
  udp_design/                  12-08 UDP 写法的设计和核对：udp_guard_probe.py（按 GPT 的分段守卫自己拼规则，第 29 轮核实用）、udp_layout_probe.py（几种写法对照）、
                               provider_probe.py（无条件 override.udp 遇到 Snell v1 / v2 时整份订阅读不进来）、udp_dist_probe.py（生成出来的配置原样核对，已加进 run_quick.sh）
  与r21b的对比.md、与第三份送审稿的对比.md   版本对比报告
  给GPT的问题-2026-12-08.txt   我们问 GPT 的四个问题（规则数翻倍的代价、旧内核和客户端带的内核版本、Stash、TUIC 心跳默认值）；
                               回答在 docs/evidence/review-r22-draft4-questions2/，核实在 docs/08 第 31 轮
  udp_design/rule_scan_timing.py   第 31 轮：规则数翻倍以后 TCP 选出口多花多少时间（按 GPT 写的口径自己重写，官方 mihomo v1.19.31）；
                               日志 udp_design/rule-scan-timing-simple.log、rule-scan-timing-full.log（2026-12-11，提交 99ec161 的产物；之后只改了配置里的一句注释）
  全部难题汇总-给其他AI.txt、项目现状与待决问题-给其他AI.txt、给其他AI的问题包-先读我.txt、make_ai_bundle.py
                               2026-12-08 交给其他 AI 的问题包（第 29 轮的来源）；写的是当时的状态（还是 12-07 的 override.udp 写法），留作记录
