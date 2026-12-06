r22 第三份送审稿（2026-12-06：GPT 对第二份送审稿 3d3d17b 的审核和真机测试、另一个 AI 的第 26 轮，docs/08 第 26、27 轮）的快速检查。
不是出版本时的全套检查（tools/run_checks.sh、变异检查全套 302 类）：全套变异等使用者通知再跑（handoff/README.md 第 21 节第 3 条），
run_checks.sh 会重写 docs/evidence/ 里 r21 正式版的日志，出正式版时才跑。第二份送审稿的快速检查在 handoff/notes/r22_draft2/。

  bash handoff/notes/r22_draft3/run_quick.sh <r21b 的工程目录> <第二份送审稿 3d3d17b 的工程目录>
    （照 handoff/notes/r22_draft2/run_quick.sh 改的：私密产物改成和第二份送审稿比，官方程序核对多一份，另加和第二份送审稿的版本对比、
     规则证据对照上游快照（不带 --write，不改 docs/evidence/）、严格版国内域名清单核对。
     r21b 用的是会话分支 b9a9f14 的检出；第二份送审稿用的是 git archive 3d3d17b 解出来的目录）
【待填：运行时间、提交、各日志一行说明】
日志里本机的仓库目录、临时目录、r21b 目录、第二份送审稿的目录、工作目录换成了 <repo>、<tmp>、<r21b>、<draft2>、<work>；
放官方程序和上游数据的目录（~/proxy-vendor）照原样留着，和 docs/evidence/ 的日志一样。
