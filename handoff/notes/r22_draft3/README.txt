r22 第三份送审稿（2026-12-06：GPT 对第二份送审稿 3d3d17b 的审核和真机测试、另一个 AI 的第 26 轮，docs/08 第 26、27 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 302 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第二份送审稿的快速检查在 handoff/notes/r22_draft2/。

  bash handoff/notes/r22_draft3/run_quick.sh <r21b 的工程目录> <第二份送审稿 3d3d17b 的工程目录>
    （照 handoff/notes/r22_draft2/run_quick.sh 改的：私密产物改成和第二份送审稿比，官方程序核对多一份，另加和第二份送审稿的版本对比、
     规则证据对照上游快照（不带 --write，不改 docs/evidence/）、严格版国内域名清单核对。
     r21b 用的是会话分支 b9a9f14 的检出；第二份送审稿用的是 git archive 3d3d17b 解出来的目录）
  2026-12-06 17:15–17:31（UTC），提交 f6c446f（代码和产物与提交相同，日志第 3 行）：
    build-check.log            python3 build.py --check：产物与统一源一致
    tests-py3.13/3.12/3.11.log 全部测试，各 415 项通过（同时跑的还有变异试跑，所以比平时慢）
    official-check.log         官方 mihomo v1.19.31（-t）、sing-box v1.14.1 / v1.12.0（check），含简易版、带样例节点的私密配置和实际分组：全部符合预期
                               （样例节点 26 个：转换 23 个、其中改名 3 个，跳过 3 个——跳过的是故意放进样例的不支持的写法；mihomo 实际分组用 2308 个假节点）
    icu-check.log              节点筛选正则在 ICU 上：宽、严两套和简易版“全部节点”那一条，ICU 与 Python、与手写期望都完全一致，长名字都按时结束
    upstream-field-check.log   配置里的字段名在 mihomo / sing-box 源码里都有（8568 个字段 / 取值）
    icons-check.log            图标地址都在图标仓库里（82 个组名；Apple Push 的图不在图标仓库公布的地址清单里，文件本身核对过）
    upstream-evidence-check.log  规则证据对照固定的上游快照（不带 --write，不改 docs/evidence/）：域名规则 890 条，社区来源 563 条，检查通过
    cn-list-check.log          严格版用的国内域名清单与按固定快照重新生成的逐字节相同
    compare-r21b.log           tools/compare_versions.py，报告是同目录的 与r21b的对比.md
    compare-draft2.log         同上，报告是同目录的 与第二份送审稿的对比.md（手动组的人工样本：第二份送审稿 645/650，这一稿 650/650，变的就是 A05 的 5 个名字）
    mutations-check-edits.log  302 类变异的改动都能套到当前代码上
    selftest-package.log       打包、验包脚本的自测，31 项（好包、坏包、解包前就拒绝的坏包、对不上时不运行包里的程序……）
    private-vs-draft2.log      handoff/notes/r22c_private_vs_draft2.py：带本地补充、虚构订阅和节点的私密产物，相对第二份送审稿只差这一轮有意改的地方
    review-probes-1206.log     handoff/notes/r22_gpt1206_probes.py：第 1 部分官方 mihomo 用 proxy-providers 读坏节点、和转换器的结果对照（A01–A03、F-I1、F-I2、F-N3），
                               第 2 部分 sing-box check（不合格的值两版都报错，转换器转出来的好节点能过）
    review-probes-r22b.log     handoff/notes/r22b_review_probes.py：第二份送审稿那一批（订阅读法、重复键、SS2022 密钥、QUIC 上的 uTLS），在这一版上重跑
    singbox-enum-sweep.log     handoff/notes/r22_singbox_enum_sweep.py：sing-box 1.14.1、1.12.0 认哪些取值
  第一次在 ee2156d 上跑（17:01 起）时 upstream-field-check 失败：字段核对工具不认识这一稿新加的 udp 类型 DNS 服务器（dns-node），KeyError 退出；
  配置没问题，工具补上这个类型（f6c446f），整套重跑，上面是重跑的日志。
  另外（不在 run_quick.sh 里）：
    real-routes-snapshot.log   官方内核快照（tests/data/real_sets.json）重新生成的输出（节点 DNS、Apple 两组改了规则和配置，按 handoff/release/README.md 第 3 步重新生成）：
                               用例与排除项 333 条、不同的目标 310 个，三个官方内核和模拟器的结果与人工期望全部一致，写入主机 303 个、IP 31 个；
                               逐条扫描：mihomo 名字会交给国内 DNS 的 222360 个，走代理组的 0 个，归默认直连、可以切换的组的 16 个（第二份送审稿是 14 个，
                               多的两个是 Apple AI 默认改成国内直连带来的）；sing-box 17701 个，走代理组的 0 个
    mutations-trial-targeted.log  变异试跑：这一轮新加和改写的 40 类里，预设是测试名的 34 类，每类只跑预设的那一项测试（先把这 29 项测试在没改的副本上跑一遍当基线）。
                               在 git archive ee2156d 解出来的目录里跑（ee2156d 到 f6c446f 只改了字段核对工具，没有测试、变异用到它）：基线通过，34/34 被发现
    mutations-trial-full-a/b.log  另外 6 类（M46、M52、M84、M85、M105、M106）预设是一段文字，要看哪项测试的输出里有它，跑全部测试（同一个 ee2156d 目录，分 a、b 两批同时跑，17:10–17:35）：6/6 被发现，预设的文字都在失败那一项自己的输出里
  只跑预设的那一项测试时，变异让别的测试失败也看不到；这是试跑比全套弱的地方。全部 302 类等使用者通知再跑。
日志里本机的仓库目录、临时目录、r21b 目录、第二份送审稿的目录、工作目录换成了 <repo>、<tmp>、<r21b>、<draft2>、<work>；
放官方程序和上游数据的目录（~/proxy-vendor）照原样留着，和 docs/evidence/ 的日志一样。
同目录的其他文件：审核提示词-第三份送审稿.txt（给 Antigravity、GPT 的完整审核提示词，2026-12-07 使用者要求按“新的 AI”来写）、
给Antigravity的交接.md（补充材料：逐项检查结果表）、mutation_trial.py（变异试跑）、与r21b的对比.md、与第二份送审稿的对比.md（版本对比报告）。
