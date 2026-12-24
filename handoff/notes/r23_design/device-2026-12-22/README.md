# 真机提示词

**下一版出来以后，文件名里带版本号**（`Stash-iPhone-提示词-版本号.md`）；同一个软件、同一个平台，用版本号最新的那份。名字写着“补测”的，是上次已经测过一遍的平台，只测改过的和上次没做成的。

| 现在有的 | 现在还用不用 |
|---|---|
| `Loon-iPhone-最终版-提示词.md`（配置 2026.12.22-10）、`FlClash-Mac-最终版-提示词.md`（-12） | 正在测，等报告 |
| `Loon-Mac-最终版-提示词.md`（-10）、`FlClash-Windows-最终版-提示词.md`（-12） | 测完了，报告在分支 `audit/loon-final-mac-20261223`、`audit/flclash-windows-20261224` |
| `Stash-iPhone-最终版-提示词.md`（-11）、`FlClash-安卓-最终版-提示词.md`、`QX-iPhone-最终版-提示词.md`（-12） | 下一版出来以前用这三份；已经照它测过的，下一版不用从头重测 |
| `Loon-iPhone-提示词.md`、`Loon-Mac-提示词.md` | 不用了。中午那版（2026.12.22-1），已经测完，报告在分支 `audit/loon-mac-20261222` |
| `Stash-iPhone-提示词.md`、`QX-iPhone-提示词.md`、`FlClash-Windows-提示词.md`、`FlClash-Mac-提示词.md`、`FlClash-Android-提示词.md` | 不用了。里面的配置有“导入机场就连不上”的问题，已经改了写法 |

- 提示词由 `模板/compose.py` 拼出来，不要直接改；出一版的步骤写在它开头。文件地址都固定在一个提交上。发出去过的提示词留着当记录，它们的模板看 Git 历史。
- `loon-two/`：Loon 两个小插件的测试副本。和 `dist/backup/` 里的只差脚本地址：正式的指向 `main`，`main` 更新以前用不了。圈叉的小工具里也写死了同一个脚本的地址。
- `probe/`：真机上用的小工具。
