# iPhone 真机：Stash、Loon、圈叉（2026-12-26 晚到 12-27 上午）

设备：iPhone 16 Pro Max，iOS 27.0.1；Stash 5.1.1（1389），Loon 3.5.5，圈叉（Quantumult X，App Store 版）。
测的版本：Stash 2026.12.26-1（81b9c75）、瘦身版（fix/stash-lite-20261227，5ecfd69）；Loon 2026.12.25-1；圈叉 2026.12.27-1（53eaf01）。
看到的事实、推断、没测的分开写。没有打开过 claude.ai；出口只记国家。

## 要修的，按轻重排

| 编号 | 问题 | 有没有修 |
|---|---|---|
| B1 | iPhone 的“连接助理”会绕开 Stash，从手机流量直接出去，loc=CN | 配置里堵不住，要写进说明 |
| B2 | 圈叉家宽版整份导不进去：语法错误 | **这个分支里改了生成器，还没有在手机上重新导入过** |
| B3 | Stash 家宽版一开就“内存告警”，起不来 | 候选在 fix/stash-lite-20261227，手机上能用；生成器还没改 |
| B4 | Stash 的备用机场永远是 0 个节点，小脚本下载全部 403 | 没修好 |
| B5 | Loon 换新配置以后两个小插件会没了 | 这个分支改了 docs/01 |
| B6 | Stash 任务书 S9 的覆写顺序写反了 | 没改，见下面 |

### B1 “连接助理”绕开 Stash（A1，最严重）
- 位置：设置 → Wi-Fi → 最下面“连接助理”。iOS 27 新改的名字，以前叫“无线局域网助理”。测的时候是开着的。
- 事实：
  - 没有节点（空配置 + 家宽版·瘦身），cloudflare 的几个网址、www.kernel.org、www.debian.org 每次都打开，loc=CN；Stash 日志写“国外默认 → 香港·无可用节点 → Connection refused”。
  - Stash 切全局、GLOBAL 选 REJECT 或 REJECT-DROP，照样打开，loc=CN。把“启用 Tunnel IPv6 路由”从 Auto 改成 On 也一样（测完改回）。
  - 有节点也会：国外默认=其他地区，www.glassdoor.com 第一次 CN，再开是 PH，日志里没有失败；Claude 组=美国（268 毫秒），api.hcaptcha.com 两次 CN（一次是 http/3）、withpersona.com CN、accounts.hcaptcha.com US。
  - 看过一次出口地址的开头，是手机流量的段，不是家里 Wi-Fi 的。
  - **同样条件下 Loon 没有漏**：全局选连不上的占位节点，community/radar/dash.cloudflare.com、www.debian.org 都是 ERR_SSL_PROTOCOL_ERROR；有节点时 7 次都对。
- 推断：Stash 直接断开，或者节点回得慢，系统就用手机流量另开一条，不进隧道；Loon 先把连接接住再回一段错误，系统以为连上了。
- 没测：关掉“连接助理”、打开 Stash“隧道 → 包含所有网络”以后还漏不漏。
- 建议：docs/01、docs/09 的 Stash 部分写明先关“连接助理”；占位节点能不能做成“接住再回错误”，不要直接拒绝连接，值得试。

### B2 圈叉家宽版导不进去
- 事实：下载 53eaf01 的 quantumultx-jiakuan.conf，报“无效配置文件 - 下载：配置文件语法错误，line 143”，就是第一条 `available=香港·普通档, 香港·无可用节点, server-tag-regex=…`。它前面的 `static=…` 同样“成员 + 筛选”、正则更长，没有报错。同一版的简易版能导入，导入后列表里有七个占位、Claude、OpenAI 等组（没有逐个数）。
- 依据：官方 sample.conf 的 available 只有两种写法：只写成员，或者只写 resource-tag-regex / server-tag-regex。
- 改法：`generator/emit_qx.py` 里 available 只写筛选，占位靠筛选收；`generator/verify.py` 改成核对“筛选收的正好是本地区那个占位”，并且遇到 available 混写就报错；测试跟着改。只有 quantumultx-jiakuan.conf 和 manifest.json 变了。
- 没做：改动者没有升版本号；改完的文件还没有在圈叉上导入过。组里放组的那几条 available 排在后面，能不能过也不知道。

### B3 Stash 家宽版内存告警
- 事实：两个机场的 4 次、一个机场的 3 次，都是“连接失败：收到系统内存告警，请尝试精简规则数量”；简易版（两个机场）能启动。
- 原因：41 条 filter 共 380,961 个字；在电脑上用 regexp2 量，占 18.8 MB，简易版 4.2 MB。
- 候选：fix/stash-lite-20261227 的 `fix/stash-lite/`。筛选改短，占 1.1 MB；手机上连着 17 分钟没断，七个地区出口都对，停止再启动选择都在。差别和没做的写在那个目录的 README 里。
- 建议：短筛选放进 `generator/emit_stash.py`，再加一条“筛选总长度不超过多少”的测试。

### B4 Stash 备用机场下载全部 403
- 事实：小脚本接得住（Stash 收到的是脚本的 502），但 $httpClient 取订阅，5 种 User-Agent × 照分流/直连，10 种全部 403；12-27 00:25 和 10:22、10:23 三轮都一样，订阅当时是开着的。同一条链接，Stash 自己的“配置文件”更新成功（00:21）。
- 不是身份、也不是线路。推断：机场认的是下载程序本身。
- 下一步：让脚本把 403 的回应正文开头（去掉链接）写进日志，看是谁拦的；或者让 proxy-providers 直接下载真链接，不改名。

### B5 Loon 换新配置以后小插件没了
- 见 `../Loon-iPhone-20261225.md` 的 P02。这个分支把测到的结果写进了 docs/01。

### B6 Stash 任务书 S9 的顺序
- “另建一个覆写，排在我们那份的下面”不生效：我们的覆写整份替换规则，下面那份被盖掉（dnsleaktest.com 命中 MATCH）。排在**上面**才生效。Stash 列表按安装先后排，不能拖。

## 逐项结果

| 项 | 结论 |
|---|---|
| Stash 各地区出口（瘦身版） | 通过：国外默认 HK、TW、JP、SG、KR、US，其他地区 PH；直接点节点也对；Claude 组五个地区都对过一次 |
| Stash 简易版 | 能启动；Claude 组 SG、TW、JP 对，US 见 B1 |
| Stash IPv6 | Wi-Fi 上 `[2606:4700:4700::1111]` 是 JP；蜂窝没测 |
| Stash DNS（A3） | **证据不足**：对照和正式都只看到运营商的 DNS，分不清是不是 B1 那条线，要关掉“连接助理”重测 |
| Stash 国内网站、QUIC、重启后的选择 | 百度、知乎、京东能开；QUIC 被拦后走 TCP；停止再启动，选择都在 |
| Loon 12-25 那轮 | 见 `../Loon-iPhone-20261225.md` |
| 圈叉 | 家宽版导不进去；简易版能导入，其余还没测 |

没测：Stash 真的用 Claude、节点挂了自动换、断开重连、长时间；Loon 一个节点都没有时会不会漏；圈叉除导入以外的全部。
