# GPT 对“给 GPT 的问题（2026-12-08）”四问的回答（2026-12-08 交来）

2026-12-08 我们把第四份送审稿查不到、测不了的四件事写成 `handoff/notes/r22_draft4/给GPT的问题-2026-12-08.txt`
（客户端带的 mihomo 版本和旧内核遇到 `override-expr`；规则从一千条左右变成两千条左右会不会变慢；Stash 选中不支持 UDP 的节点；
sing-box 的 TUIC 心跳默认值），交给使用者转给 GPT。GPT 交回一个 ZIP，使用者随消息发来（没有附话）。处理记录在 `docs/08` 第 31 轮。

- ZIP 的文件名：`四问补充-回答与原始实测.zip`；SHA-256：`648f27b36fb22e2e489a2bffdc7ad371751838425d4eae32576dc2fdeceb4c8a`（51 个条目）
- ZIP 自带的 `SHA256SUMS.txt`（50 个文件）在这里逐个核对过，全对
- `ZIP内各文件的SHA256.txt`：解压后逐个算的 SHA-256（不含 ZIP 自带的清单本身），按路径排序，和自带的清单一致

## 收进仓库的

- `回答.md`：GPT 的回答正文（先读这一份）
- `复核说明.md`：它用了哪些官方程序、安装包和数据，怎么量的，日志怎么读
- `logs/`：它在自己的 Linux 环境里跑的原始记录——官方 mihomo v1.19.28 / v1.19.29 读本地假订阅（`compat-summary.log` 等）、
  v1.19.31 上 1050 条和 2066 条规则的计时（`bench-*`、`runs/`、`parse-exact-*`）、sing-box 1.12.0 / 1.14.1 的 `check`（`sing-check.log`）、
  安装包和源码的摘要（`*-receipt.log`、`verge-package.log`、`sing-pins.json`）。节点都是本机回环地址上的假节点，没有真实节点、订阅或凭据；
  日志里的路径只有它机器上的临时目录（收进来之前查过）。它用的 mihomo v1.19.31、sing-box 1.14.1 / 1.12.0、geodata 和 `handoff/setup_env.sh` 登记的逐字节相同。

## 没收进仓库的

- `probes/` 下 6 个 Python 脚本：外来代码，按约定只读、不运行，也不放进仓库。需要复现的，在这里按它的文字描述自己重写
  （规则计时：`handoff/notes/r22_draft4/udp_design/rule_scan_timing.py`）。它们的 SHA-256 在 `ZIP内各文件的SHA256.txt` 里。
- ZIP 自带的 `SHA256SUMS.txt`（内容和上面那份逐个算的相同）。

## 原文没有改过
