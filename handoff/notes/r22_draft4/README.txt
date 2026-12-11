r22 第四份送审稿（2026-12-08 定稿：第 28 轮简易版审核、第 29 轮 GPT 对问题包的回答、第 30 轮对比 GPT 的重写版，和使用者 12-08 的决定；docs/08 第 28–30 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 352 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第三份送审稿的快速检查在 handoff/notes/r22_draft3/。

  bash handoff/notes/r22_draft4/run_quick.sh <r21b 的工程目录> <第三份送审稿 ff735b4 的工程目录>
    （照 handoff/notes/r22_draft3/run_quick.sh 改的：私密产物改成和第三份送审稿比（private_vs_draft3.py，按 12-08 的写法逐条核对 mihomo 的 UDP 拒绝），
     官方程序核对多三份（r28_probes.py、udp_fallthrough_probe.py、udp_design/udp_dist_probe.py），版本对比改成和 r21b、第三份送审稿比；
     所有临时文件放在 mktemp -d 新建的目录里，结束时只删它。r21b 用的是会话分支 b9a9f14 的检出；第三份送审稿用的是 git archive ff735b4 解出来的目录）
〔快速检查结果〕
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
