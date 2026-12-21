# 同一台 Mac 恢复测试

1. 此包仅供本人和经同意的接手账号。勿直接发布整包。先读「断点说明.md」末尾和「本机续写/续测记忆.md」，在电脑上核对当前状态。保留现场目录和旧包。
2. 请从备份目录直接使用 recover23.py，或从本包本机续写中取出它。先检查脚本内容。用 Mac 现有 Python 3 运行下列第一条可核对清单。需要恢复时选择不存在的新目录。脚本不联网、不控制代理、不运行旧实验。
   
       python3 -B recover23.py "实际备份文件.zip"
       python3 -B recover23.py "实际备份文件.zip" --restore-to "新续测目录"
       cd "新续测目录"
       python3 -B report23.py

3. 只有最后一条才重新生成新目录中的报告。路径为 deliver/docs/evidence/Loon-Stash-20261219.md。可在 addenda23.py 末尾补逐项证据，详述追加到 section-4.md 等。保留原版本，一次只允许一个写入者。恢复到新目录后，checkpoint23.py 的备份路径会跟随新的 deliver 位置，务必在进度中写明，不要把它当成原来的备份目录。
4. 如只阅读，ZIP 顶层的 docs、screenshots、results、fix、device-tools 可直接查看。SHA256.json 用于识别文件损坏。正式公开之前需再次脱敏复核。只读报告不需要开通订阅。不要自动执行任何 --apply 或批量切换命令。
5. 需要 tests/cases.yaml 时使用包里的 cases.yaml。固定基线官网原件为 9daa3f9。需要重新取工程源码时从 ixxooxo-alt/proxy 的完整固定提交取，不依赖旧临时目录或登录态。
