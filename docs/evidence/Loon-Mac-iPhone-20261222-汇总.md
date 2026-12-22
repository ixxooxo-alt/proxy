# Loon Mac + iPhone 2026.12.22-1 真机验收汇总（提交 112ad17）

汇总时间：2026-12-22（北京时间）  
被测配置版本：`2026.12.22-1`（基线提交 `112ad1722951018a7f1c0cca1fe5cf9662601b12`）  
被测客户端：
- **Mac**：macOS `27.0.1（26A434）`，Loon `0.6.0（1030）`（家宽版 + 简易版）
- **iPhone**：iOS `27.0.1`，Loon `3.5.4（1028）`（家宽版 + 简易版）

## 一、一句话结论

**双端核心验收均通过，VPN 开启态 0 次 Claude 直连、0 次走港、0 次跨区，无严重 bug；仅 Mac CLI 发现一处空 `[Mitm] hostname = ` 兼容性问题，已提供 V2 源码补丁并通过 586 项回归（0 失败，仅 1 个未改基线 macOS `Errno 49` 报错）。**

## 二、第一目标 A1–A7 双端对照

| 编号 | 目标 | Mac（0.6.0 / 1030） | iPhone（3.5.4 / 1028） |
|---|---|---|---|
| A1 | Claude 永远不直连 | **通过**（已量化 VPN 断开边界：仅手动 `vpn stop` 10s 暴露 7 次 `loc=CN` 属 §1.4 预期空档；其余 VPN 开启态、配置切换、仅退出主程序、355s 睡眠唤醒均 0 直连） | **通过**（只限 Loon 开着的时候；T02、T03、T04 两版、T05 均无直连；手动断开 VPN 会直连） |
| A2 | 不走香港，不自动跳地区 | **通过**（附 T16 美国 13 首次落到同区美国 10、手动测速后 3/3 恢复的客观备注；T10 仅测 Cloudflare） | **通过**（T02、T03、T04 两版均符合；无节点时停在 `新加坡·无可用节点`，不落到香港） |
| A3 | 网址不交给国内 DNS | **证据不足**（T08 指定外部 53 均 REJECT；T06 两份配置均呈合成地址特征、无真实 TYPE65 答案，但缺独立上游观测） | **证据不足**（T03、T04、T05 后均搜不到 claude/anthropic，对照微信有查询记录；搜不到不等于一定没问过） |
| A4 | IPv6 不泄露 | **证据不足**（家宽对照强制 IPv6 Claude 样本经新加坡 12 返回 SG；不能证明一切网络下均不泄露） | **Wi-Fi 下通过；蜂窝网证据不足**（Wi-Fi 下 IPv6 网页从香港出去；蜂窝网用户看到 HK 但请求记录未留存） |
| A5 | 第三方网址也走 Claude 组 | **通过**（附 2 项线索：桌面版 6/6、网页第一方 11/11、升级/Stripe 结账预览第一方 9/9 + Stripe 23/23 + hCaptcha 13/13 全走 Claude 组；`pay.google.com`×4 走 Google、`*.posthog.com` 与 `static.cloudflareinsights.com` 走 `FINAL,国外默认`；`intercom.io` 未触发） | **通过**（Stripe、hCaptcha、Sift 都走 Claude 组；`pay.google.com` 等走 Google；`intercom.io` 未出现） |
| A6 | Claude 组只有五个选项 | **通过**（两版选项、顺序一致） | **通过**（两版选项、顺序、默认值都对） |
| A7 | 按程序分流 | **通过**（模拟进程 5/5；真实 Claude.app 桌面版 SG12 15/15 + TW08 6/6 = 21/21 命中 `PROCESS-NAME,claude*,Claude`；本机未装 Claude Code） | **iPhone 不适用**（三条规则未加载，GitHub、Google 未被误抓进 Claude 组） |

## 三、双端交叉验证与互补覆盖

- **共同验证**：
  - 手动断开 VPN 会立即直连（`loc=CN`），而退出/划掉主程序（保持后台隧道）以及睡眠/锁屏（Mac 实证 Deep Idle `355s`，iPhone 锁屏 `11m`）均保持 TUN 不中断、`0s CN`。
  - Stripe 与 hCaptcha 均命中 Claude 组，`pay.google.com` 均命中 Google 组（页面提供 Google Pay）。
  - 台湾普通节点接入 Cloudflare `colo=HKG`（`loc=TW`），台湾家宽节点接入 `colo=TPE`（`loc=TW`）。
- **iPhone 互补项**：
  - **T02 零节点配置**（两版）：`claude.ai` 停在 `新加坡·无可用节点`、`0 B`，不落到全局首节点香港。
  - **T08 常用 App**：微信、支付宝、淘宝、B 站、地图、Telegram 可用，0 条 53 端口拒绝。
  - **T10 重启“始终开启”**：开着时两次重启均自动重连；关着时重启不自动连接、一直直连。
- **Mac 互补项**：
  - **T01 CLI 兼容性与 V2 补丁**：复现两版因 `[Mitm] hostname = ` 空行在 CLI 切换时返回 `mitm_disabled`，提供 V2 模板补丁并通过 586 项回归（0 失败）。
  - **T09 `PROCESS-NAME`**：模拟 5/5 + 真实 `Claude.app` 21/21 全命中 Claude 组。
  - **T08 拦 53 端口**：UDP×3 超时 + TCP×1 重置，4/4 解释为 `DEST-PORT,53,REJECT`。
  - **T11 QUIC/UDP**：强制 QUIC Chrome、直连 UDP/443 及 YouTube 样本均命中 `(Block QUIC)`，0 条国外 `DIRECT`。
  - **T16 17 个家宽节点 + 原机场共享 AI 对照**：16 个首测吻合；美国 13 隔离副本与原机场共享 AI 组对照均 `3/3 US`。
  - **T10 全 5 步（仅 Cloudflare）**：含配置往返切换、`vpn stop` 10s、Wi-Fi 关开、仅退出重开 GUI、以及 `pmset` 实证 `355s` Deep Idle 睡眠唤醒（`58/58 TW`，恢复 `0.0s`）。
  - **T15 晚间 5h 通知/日志审计 + 6m 降噪对照**：定位 `台湾 01–04` 同期 `Timeout` 导致严格顺延至 `台湾 05 家宽`，并非跳序或配置 bug。

## 四、补丁建议（唯一待合入）

- **仅应用 `fix/T01-v2-source.patch`**（修改 `generator/emit_loon.py` 去掉 `[Mitm]` 下的空 `hostname = ` 行，并新增 `tests/test_loon_mac_profile.py`）。
- `fix/T01-v2-generated.patch` 为重新生成后的 5 份 Loon 配置及 `dist/manifest.json` 产物对照（按需参考）。
- `fix/T01-loon-empty-hostname.patch` 与 `fix/T01-generated.patch` 仅作为历史首版留档，**严禁与 V2 补丁叠加**。
- 详见 [`fix/README.md`](../../fix/README.md)。

## 五、非阻断维护方参考线索

### Mac 端
1. **T05 窗口未进 Claude 组的域名**：`pay.google.com`×4（Google 组）、`*.posthog.com` 与 `static.cloudflareinsights.com`（`FINAL,国外默认`），供决定是否收入 Claude 组。
2. **占位节点高频测速噪声**：5 小时内 `台湾·无可用节点` 失败测速 `543` 次（中位间隔 `24.6s`，远密于 `300s`），且跨区展开组触发部分冷门节点测速；将 `台湾·手动` 固定至 `台湾 05 家宽` 6 分钟后，通知降为 `0`、占位失败测速降至 `2` 次。
3. **DNS 日志噪声**：`All DNS server response empty` 在 5 小时 `tunnelLog` 中占 `64,043` 行（0 条 Claude 相关）。
4. **T08 对备用代理的兼容性**：两版下 FlClash 本地代理 `CONNECT` 成功但 HTTPS 均失败（每轮伴随 12 条 53 拒绝），切回原机场恢复正常，符合任务书已知代价。

### iPhone 端
1. **广告名单误拦支付宝/淘宝域名**：`amdc.alipay.com`、`sjarvis.taobao.com` 在第三方 `AdvertisingLite` 名单中被拒绝，用户主观反馈“稍微慢一点点”（未做对照）。
2. **PayPal 页面请求命中 Claude 组**：简易版打开 PayPal 时，`browser-intake-us5-datadoghq.com` 走 Claude 组，同时 PayPal 本身走美国 01。
3. **切换配置瞬间的兜底行为**：抓到 1 条 `gitlab.com` 回落到 `香港·无可用节点`（`0 B`），日志为 `Policy match failed. Use global first node:香港·无可用节点`；且切配置时若立即离开 Loon，切换会暂停。
4. **空配置切回后订阅下载失败**：从 T02 零节点配置切回后，节点暂变 `7` 个（仅占位，未漏流量），通过机场窗口 + Stash 中转恢复到 `181` 个。
5. **台湾节点接入机房差异**：简易版台湾普通节点 `loc=TW` 但 Cloudflare 机房为 `HKG`，家宽版 `台湾 05 家宽` 为 `TPE`。

## 六、本分支文件索引与隐私说明

- **汇总报告**：`docs/evidence/Loon-Mac-iPhone-20261222-汇总.md`（本文件）
- **Mac 正式报告**：`docs/evidence/Loon-Mac-20261222.md`
- **iPhone 完整报告**：`docs/evidence/Loon-iPhone-20261222.md`（原样收录）
- **补丁与说明**：`fix/README.md`、`fix/T01-v2-source.patch`、`fix/T01-v2-generated.patch`（以及历史首版留档）
- **Mac 脱敏证据**：`results/`（保留原始文件名，供报告内路径直接解析）
- **iPhone 脱敏记录**：`results/iphone/T02结果-20261222.md`、`results/iphone/逐项结果.md`
- **测试脚本**：`device-tools/`（仅收录 `.py`、`.c`、`.swift` 源码，不含 `__pycache__`、`.pyc` 及编译产物）
- **截图与隐私说明**：`screenshots/` **仅收录经目视核验脱敏的 9 张 Mac 裁剪截图**（`T03-Loon-Mac-1..3.png`、`T06-Loon-Mac-1..2.png`、`T07-Loon-Mac-1..3.png`、`T09-Loon-Mac-1.png`）。**226 张 iPhone 原始截图仍仅保留在本地备份中（`Loon-iPhone-112ad17-20261222/screenshots/`），因未逐张完成脱敏核验，已出于隐私保护刻意排除在公开仓库之外。**
