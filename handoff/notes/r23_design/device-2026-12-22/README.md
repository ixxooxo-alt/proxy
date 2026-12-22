# 真机提示词（2026-12-22）

| 提示词 | 现在还用不用 |
|---|---|
| `Loon-iPhone-最终版-提示词.md`、`Loon-Mac-最终版-提示词.md` | **用这两份**（配置 2026.12.22-10） |
| `Stash-iPhone-最终版-提示词.md` | **用这份**（配置 2026.12.22-11） |
| `FlClash-Windows-最终版-提示词.md`、`FlClash-Mac-最终版-提示词.md`、`FlClash-安卓-最终版-提示词.md` | **用这三份**（配置 2026.12.22-12） |
| `QX-iPhone-最终版-提示词.md` | **用这份**（圈叉，配置 2026.12.22-12） |
| `Loon-iPhone-提示词.md`、`Loon-Mac-提示词.md` | 不用了。中午那版（2026.12.22-1），已经测完，报告在分支 `audit/loon-mac-20261222` |
| `Stash-iPhone-提示词.md`、`QX-iPhone-提示词.md`、`FlClash-Windows-提示词.md`、`FlClash-Mac-提示词.md`、`FlClash-Android-提示词.md` | 不用了。里面的配置有“导入机场就连不上”的问题，已经改了写法 |

- 提示词由 `模板/compose.py` 拼出来，不要直接改；文件地址都固定在一个提交上。不用了的提示词留着当记录，它们的模板已经删掉（Git 历史里有）。
- `loon-two/`：Loon 两个小插件的测试副本。和 `dist/backup/` 里的只差脚本地址：正式的指向 `main`，`main` 更新以前用不了。
- `probe/`：真机上用的小工具。
