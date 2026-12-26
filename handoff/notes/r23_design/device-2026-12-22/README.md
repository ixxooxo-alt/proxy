# 真机提示词

**用文件名里带版本号的**（`Stash-iPhone-提示词-版本号.md`）；同一个软件、同一个平台，用版本号最新的那份。名字写着“补测”的，是上次已经测过一遍的平台，只测改过的和上次没做成的。

| 现在用这六份 | 从头测还是补测 | 报告推到 |
|---|---|---|
| `Loon-iPhone-补测-提示词-2026.12.25-1.md` | 补测；用 Loon 自带的 MCP（3.5.5 起） | `audit/loon-iphone-2026.12.25-1` |
| `Loon-Mac-补测-提示词-2026.12.25-1.md` | 补测 | `audit/loon-mac-2026.12.25-1` |
| `QX-iPhone-提示词-2026.12.24-1.md` | 从头，第一次上真机 | `audit/quantumultx-iphone-2026.12.24-1` |
| `Stash-iPhone-提示词-2026.12.26-1.md` | 从头，第一次上真机 | `audit/stash-iphone-2026.12.26-1` |
| `FlClash-Mac-提示词-2026.12.26-1.md` | 从头 | `audit/flclash-mac-2026.12.26-1` |
| `FlClash-安卓-提示词-2026.12.26-1.md` | 从头 | `audit/flclash-android-2026.12.26-1` |

**FlClash 的 Windows 已经测完**（报告在 `audit/flclash-windows-2026.12.24-1`，全部通过），不用再测，`FlClash-Windows-补测-提示词-2026.12.25-2.md` 不用了。
12-26 换新版的是后三份：备用机场给节点写了几个 DNS 的都带上（Stash、FlClash），两份 FlClash 的还多了 12-25 的一处——两个机场同一个编号的节点挨在一起。Loon、圈叉的配置没有变，三份照常用。

| 以前的，都不用了 | |
|---|---|
| Loon 的两份、FlClash 的三份、Stash 的一份 2026.12.24-1；FlClash 的三份 2026.12.25-2 | 换成上面的。已经照旧的测过一部分的，结果照样有用 |
| 名字里有“最终版”的七份（配置 2026.12.22-10 到 -12） | 收到报告的：Loon iPhone（`audit/loon-final-iphone-20261223`）、Loon Mac（`audit/loon-final-mac-20261223`）、FlClash Windows（`audit/flclash-windows-20261224`）。已经照 Stash、圈叉、FlClash Mac、安卓那几份测了一部分的，新提示词里写了哪几项不用重测 |
| 名字里什么都没有的七份（`Loon-iPhone-提示词.md` 这样的） | 中午那版。Loon 的报告在 `audit/loon-mac-20261222`；Stash、圈叉、FlClash 的配置有“导入机场就连不上”的问题，已经改了写法 |

- 提示词由 `模板/compose.py` 拼出来，不要直接改；出一版的步骤写在它开头。文件地址都固定在一个提交上。发出去过的提示词留着当记录，它们的模板看 Git 历史。
- `loon-two/`：Loon 两个小插件的测试副本。和 `dist/backup/` 里的只差脚本地址：正式的指向 `main`，`main` 更新以前用不了。圈叉的小工具里也写死了同一个脚本的地址。
- `probe/`：真机上用的小工具。`loon_probe.py` 连的是 iPhone 上 Loon 自带的 MCP，在电脑上对着假的试过，没有在真手机上跑过。
