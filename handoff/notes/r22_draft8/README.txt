r22 第八份送审稿（2026-12-12：按使用者 12-12 定的第 25、27、30 项改；docs/08 第 35 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 425 类）：全套变异等 GPT 审不出问题、代码定下来再跑（2026-12-12 使用者：
“代码定下来再跑”，docs/00），run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第七份送审稿的快速检查在 handoff/notes/r22_draft7/。

这一稿配置变了：统一源、简易版 2026.12.08-1 → 2026.12.12-1，生成器 1.19.0 → 1.20.0。有意改的只有三类：
  mihomo 四份配置的每个订阅加 exclude-type: "direct|dns|reject|rematch"（第 30 项 ②）；
  Stash 四份配置的 dns 段加 ipv6: false（第 27 项 ②）；
  Claude 组的 Stripe、Intercom、Sift 从 4 条换成 28 条后缀，相关的放行例外、共享排除跟着去 Claude（第 25 项，五端都变）。
范围（2026-12-12 使用者定的）：只维护 FlClash（mihomo 简易版）、Loon 和 Stash 的简易版 / 严格版；完整版、Quantumult X、sing-box / SFA 冻结，
照常生成、照常跑测试和下面的官方核对；共用的规则和共用的生成段改了，冻结的产物跟着变。

代码定稿提交 〔定稿后填：短号〕（〔定稿后填：完整提交号〕），代码状态（bash handoff/release/code_state.sh 的输出）
〔定稿后填：代码状态〕。下面的日志都在这个提交上跑的（日志第 3 行写的提交号就是它），之后的提交只加了这些日志、这份说明、审核提示词和文档。
例外：real-routes-snapshot.log 是定稿以前跑的（它写出的快照 tests/data/real_sets.json 就在定稿提交里，见下）。

〔定稿后填：快速检查结果〕
