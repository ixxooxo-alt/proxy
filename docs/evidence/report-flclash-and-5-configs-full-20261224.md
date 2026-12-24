# FlClash（Windows）真机测试与全仓库 5 套配置代码复核总报告（配置 2026.12.22-12）

- **测试与复核基准**：统一源 `2026.12.22-12`（提交 `927e19110bda3ceb03198a1eb838518a6a2f85d5`）
- **汇总日期**：2026-12-24
- **本报告合并内容**：
  - **第一部分**：Windows 真机全量实测结果（FlClash `0.9.7` / Concord 内核，含 S1–S16 全部实测、`国外默认` 411/411 核对与主备双机场 DNS/`hosts` 实锤根因）
  - **第二部分**：全仓库 5 套配置代码横向深度复核（FlClash/Mihomo、Loon、Stash、Quantumult X 圈叉、sing-box/SFA，逐条对照初始需求 `docs/00` 与 `12-22` 最终诉求）
  - **第三部分**：给维护方 AI 的统一修改清单（按 P0 / P1 / P2 + 日常更省事体验优化与代码瘦身排序）

---

## 总览结论（先说结论）

1. **Windows 真机实测核心防线全部过关**：
   - 新版 FlClash 扩展脚本架构相比旧版 YAML 在**防漏、节点兼容、内存和速度**上均大幅改善：单机场 **173/174**（与机场原样一致），内存 **96–98 MB**（双机场 404 节点 **148–163 MB**）；
   - 空节点（S3）、断节点切换与恢复（S6：8 秒切走、200 秒自动回切）、主机场全挂（S7）、按程序分流（S8-1 开/关系统代理均 10/10）、**真实 Claude 桌面版（含自动升级 `18.19841 → 19.56994`）/ Chrome / Edge 5 分钟登录抓包（0 警报、100% 进 `Claude`）**、DNS 探测（S10-2 18/18）、**物理网卡 `pktmon` 53 端口抓包（`claude|anthropic` = 0）**、**`dnsleaktest.com` 对照（备用原样抓到中国电信 ×2，本配置 5/5 全 Cloudflare 香港）**、**S15 全 51 个家宽节点出口核对（0 跨区错标）** 全部通过。
   - **已实测确认 `国外默认` 没有吞节点**：FlClash 内核实时成员正好 **411 项**（7 个地区自动组 + 主机场 174 + 备用机场 230，缺 0 个）；各地区手动组之和也正好是主机场 174 + 备用机场 230。
2. **但对照初始需求与最终诉求，全仓库 5 套配置里查出 6 处必须重视的跨端漏洞/架构问题（建议维护方一次全修）**：
   - **【P0 · 四端家宽版共性 Bug】`Google AI`（Gemini / AI Studio / Antigravity）、`Grok`（Cursor / Grok）、`其他 AI`（含 Copilot）在家宽版里默认全走香港！** 违背初始需求第五节“所有 AI 组默认避开香港（日本）”。
   - **【P0 · 五端共性漏判 · 真机双实锤】家宽识别词表只认“家宽/蜂窝/星链”，漏了“住宅”！** 在使用者真实备用机场订阅中实测看到 `🇷🇸 塞尔维亚住宅丨3x RS` 和 `🇧🇹 不丹住宅丨5x BT·备用`。一旦机场用 `住宅 / Residential / Starlink` 命名美/台/日/新/韩住宅节点，五套配置都会误归为普通机房节点，进不了 `Claude` 和 `PayPal` 组。
   - **【P1 · 主/备双机场底层根因实锤（FlClash + Stash）】两家机场都靠各自的 `hosts`（CNAME 别名）+ 专属 DoH 解析节点入口，不能只保留主机场一份！**
     - 结构核查实锤：**主机场 174 节点共 5 个入口域名**（全靠主机场 5 条 `hosts` CNAME 别名 + 专属 DoH 解析），**备用机场 230 节点共 3 个入口域名**（全靠备用机场 `hosts` 里的 3 条 CNAME 别名 + 专属 DoH 解析）。
     - 当前 FlClash（`proxy-providers`）和 Stash（`stash_rename.js`）都把备用机场自带的 `hosts` 和专属 DNS 扔掉了，导致备用机场在 FlClash 实测 **133/230 超时（含韩国家宽 0/3、美国家宽 3/7 等 15/28 家宽不通）**，且无法靠“主备对调”解决。**FlClash 和 Stash 都需要在双机场方案中同时支持两个机场各自的 `hosts` 别名和各自专属节点 DNS（按域名分流到各自 DoH，互不冲突）**！
   - **【P1 · Loon & 圈叉双机场脚本 3 处缺陷】**：`backup-loon-1/2.plugin` 把脚本地址写死在仓库未发布的 `main` 分支（当前 **HTTP 404**，且国内首次无代理拉 GitHub 易超时）；`backup_parser.js` **完全不支持 Clash YAML 格式订阅**（填 YAML 订阅静默不加后缀），且 Base64 整包 `decodeURIComponent` 遇单字节异常会全包失效。
   - **【P1 · Stash Mac 版 & sing-box 安卓版缺 A7 按程序分流】**：Stash 配置头写着“iPhone / iPad / Mac 相同”，却一条 `PROCESS-` 规则都没写；`sing-box`（12-17 暂缓家宽版）目前缺安卓 `package_name`、缺家宽限制、不支持双机场、节点 DNS 写死 `223.5.5.5`。
   - **【P1/P2 · FlClash App 层 `ipv6`/`strict-route` 覆写（F1）+ 圈叉/iOS DNS 边界】**：Windows FlClash 存在遗留 `ipv6=false` 覆写且 `/configs` 未回显 `strict-route`；圈叉无 53 端口拦截且家宽版缺 `-strict` 严格模式。
3. **日常体验可大幅更省事**：家宽版界面可见组高达 **54（FlClash/Stash）/ 66（Loon）/ 94（圈叉）** 个，最常用的 `X·手动` 却沉在第 43–53 位；只需将高频组置顶、把 `X·手动` 改名为 `X·首选节点`、占位节点改名防误点、清理 FlClash/Mihomo 里 **198 条永远不会触发的 UDP 死规则**，不删任何网站分组就能省事十倍。

---

# 第一部分：Windows FlClash 真机测试完整报告（配置 2026.12.22-12）

## 1.1 测试环境与设置核对

- **系统**：Windows 10 Pro 22H2（Build `19045.6466`），系统与 Chrome/Edge 时区均实测为 `Asia/Taipei`（`UTC+08:00`）。
- **FlClash**：`0.9.7+2026122018`（内置 `Concord` 内核，`/version` 返回 `v0.1.0`）。
- **网络**：本机台式机无公网 IPv6（`HAS_GLOBAL_IPV6=False`），真 IPv6 验收交由安卓端 FlClash 负责。
- **本机其他代理/VPN（测试期间未开启）**：`Clash Verge 2.5.5`（后台服务 `clash-verge-service` 运行中）、主机场自有客户端 `2.0.6`。
- **本机 Claude 客户端**：MSIX 桌面版 `Claude 18.19841.1.0`（测试期间自动升级至 `19.56994.1.0`，包名 `Claude_pzs8sxrjxfjjc`，**开机自启动已关闭 `State: 0`**）；未安装 WSL。
- **校验与设置**：三份下载文件 SHA-256 全部一致；备用机场后缀填为 `备用`。
  - 虚拟网卡：开；出站模式：规则；按需运行：无排除 Wi-Fi；追加系统 DNS：关；DNS 覆写/附加规则/MITM：空/关；服务状态里的 Claude：关；系统代理：开（S8-1 已测开/关两种）；自启动/自动运行：均关；代理页排序：`sortType: 'delay'`（卡片按实时延迟重排，非配置顺序错）。
  - **异常设置（见 F1）**：`general-override-keys` 中遗留 `ipv6: False`；`严格路由` 已在测试期间通过 UI 补加并开启（`tun-override-keys: ['strict-route']`, `strict-route: True`），使用者确认日常软件在开启严格路由后无异常。

## 1.2 需求逐条验收结论（A1–A7 / B1–B8 / C1–C2）

| 编号 | 要求 | 结论 | 实测依据 |
|---|---|---|---|
| A1 | Claude 永远不直连（全挂就打不开） | 通过（断网/睡眠/重启空档待测） | S3 空节点两版、S7 主机场全挂两版、S6 断节点、S8-1 测试程序、**S8-2/S9 真实 Claude 桌面版（含自动升级）/ Chrome / Edge 全部 0 警报**、S13 配置切换空档（0 秒 CN）均未直连。 |
| A2 | Claude 不走香港，也不自动跨地区 | 通过 | S3/S5/S6/S7 全程无香港与跨区；S6 台湾占位后 8 秒切同地区备用节点、200 秒自动回切原手选。 |
| A3 | Claude 网址不交给国内 DNS | 通过 | S10-1（UI DNS `claude` 0/1,022、`anthropic` 0/1,032，对照 `baidu` 命中 `1.12.12.12`）、S10-2（18/18 全通过）、S10-3（对照组「备用机场」抓出 `China Telecom` ×2，本配置 5/5 全 Cloudflare 香港）、S10-4（管理员 `pktmon` 物理网卡 53 端口抓包 `claude|anthropic` = `0`）。 |
| A4 | IPv6 不泄露 | 待真 IPv6 复测（本机无公网 IPv6） | 已开启 `严格路由` 覆写，但 `/configs` 与 `config.yaml` 未输出 `strict-route`，且 `ipv6=false` 覆写需换有 IPv6 宽带时移除（详见 F1）。真 IPv6 由安卓 FlClash 测。 |
| A5 | Claude 第三方网址同走 Claude 组 | 通过 | 真实登录与升级 5 分钟抓包：`claude.ai`、`downloads.claude.ai`、`bridge.claudeusercontent.com`、`api.anthropic.com`、`assets-proxy.anthropic.com`、`s-cdn.anthropic.com`、全部 `hcaptcha.com` 子域及 `cowork-svc.exe` 访问的 `ocsp.digicert.com` **100% 走 `Claude`**，零直连零香港。 |
| A6 | Claude 组仅 5 项且顺序正确、默认第一 | 通过 | 两版脚本选项与顺序完全正确；界面视觉波动源于开启了按延迟排序。 |
| A7 | 按程序分流覆盖 Claude 程序 | 通过（无 WSL） | S8-1（开/关系统代理均 10/10）与 S8-2 真实抓包通过：`claude.exe`（`^claude`）与 `cowork-svc.exe`（`\\WindowsApps\\Claude_`）100% 进 `Claude`；`chrome-native-host.exe` 期间 0 联网（仍建议补 `\\Packages\\Claude_`）。 |
| B1 | 国内网站、App 直连且不变慢 | 通过 | 百度、B 站、知乎、京东、淘宝、`amdc.alipay.com`、`sjarvis.taobao.com` **7/7 命中 `国内直连[DIRECT]`**（0.13–0.44s），`DstPort(53)` 拦截 0 次；严格路由无异常。 |
| B2 | 家宽同地区故障切换与恢复 / 简易全手动 | 通过 | S6 8 秒切走、200 秒自动回切；S7-B 简易版主节点全挂时 5 区均 0.0s 打不开，不自动换。 |
| B3 | 地区组只放本地区节点，国外默认放全部 | 通过 | 家宽 67 组（可见 54）、简易 52 组（可见 51）；**实核 `国外默认` 正好 411 项（7 地区组 + 主 174 + 备 230），0 吞节点、0 重复**，7 地区手动组之和也正好 174 + 230。 |
| B4 | OpenAI 不含香港/国外默认/直连 | 通过 | 家宽默认 `台湾`（6 项）、简易默认 `日本`（6 项），`chatgpt.com` 实测走 `OpenAI[🇨🇳 台湾 01 [0.3X]]`。 |
| B5 | PayPal 只用美国家宽 | 通过 | 家宽仅 `美国家宽`（13 真节点 + 1 占位）、简易仅 `PayPal·美国固定`（13 美国家宽），`www.paypal.com` 走 `PayPal[🇺🇸 美国 10 家宽]`。 |
| B8 | 切换/更新/重启后手选保留 | 切换已通过（其余待测） | 界面手选写入 `database.sqlite`，经 `家宽 → 简易 → 家宽` 切换后手选与 404 节点全部保留。 |
| C1 | 导入机场就能用，连通数与原样一致 | **单机场通过；双机场备用受限** | S2 单机场两版均 **173/174**（与原样完全一致）；S4 双机场下备用机场从原样 **228/230** 跌至 **211–212/230**（实时测延迟 133 个超时，S15 家宽 15/28 不通，详见 F2）。 |
| C2 | 双机场合并同一批组、同名可区分 | 通过 | 主机场在前、备用机场在后带 `·备用` 后缀，共 404 节点无冲突；同地区直点主/备节点均按所选出口通达。 |

## 1.3 逐项真机测试记录（S1–S16）

| 测试项 | 版本 | 结论 | 关键实测数据 |
|---|---|---|---|
| **S1 基准** | 机场原样 | 通过 | 主机场 **173/174**（31 组，内存 **74→75 MB**）；备用机场 **228/230**（14 组，内存 **76→77 MB**）。 |
| **S2 单机场脚本** | 家宽 / 简易 | 通过 | 无报错，`look` 无问题，两版均 **173/174**。家宽 67 组（可见 54）、**0.1s** 可用、**96 MB**；简易 52 组（可见 51）、**0.3s** 可用、**98 MB**。 |
| **S3 零节点** | 家宽 / 简易 | 通过 | 两版 5/5 Claude 地区均 `打不开 (0.0s)`，国外三站全断，百度 `200`；内存 **99 MB**。 |
| **S4 双机场** | 家宽 / 简易 | 结构通过 / 备用受限 | 404 节点无重复，`国外默认` 实核正好 **411 项**；内存 **170→159 MB（家宽）/ 148 MB（简易）**。备用机场连通数降为 211–212/230（延迟测速 133/230 超时，根因见 F2）。15:06 A/B 实测开启 15 分钟开关后代理同步与 `DIRECT` 同步均 `HTTP 204` 成功，**已排除 F3**。 |
| **S5 组与出口** | 家宽 / 简易 | 通过 | 选项顺序与出口均吻合，同地区直点主/备台湾节点均 `loc=TW`。 |
| **S6 节点故障切换** | 家宽 | 通过 | `dead 台湾`：占位 `0s 打不开` → **`8 秒`** 切同地区备用（`loc=TW`）→ 换回 **`200 秒`** 自动回切原手选。 |
| **S7 主机场全挂** | 家宽 / 简易 | 通过 | 家宽 1 分钟（151 MB）TW/US 走 `·备用`，6 分钟（161 MB）JP/US 走 `·备用`，全程 0 CN/HK/跨区；简易 5 区全 `0.0s 打不开`，`homes 台湾` 主 7 个全断、备用 01 返回 `TW`。 |
| **S8 按程序分流** | 家宽 | 通过 | S8-1 开/关系统代理均 **10/10**；S8-2 真实 `claude.exe`（两版）与 `cowork-svc.exe` 全部 100% 进 `Claude[🇨🇳 台湾 05 家宽]`，`chrome-native-host.exe` 0 联网。 |
| **S9 真实用 Claude** | 家宽 | 通过 | 5 分钟真实登录 + 桌面升级全走 `Claude`，0 警报；S9-3 `posthog` 命中 `0`；`brunhild.challenges.cloudflare.com` 走 `国外默认`。 |
| **S10 DNS 防泄** | 家宽 | 通过 | S10-1 UI DNS `claude`/`anthropic` 均 0（`baidu` 命中 `1.12.12.12`）；S10-2 18/18 全通过；S10-3 对照抓到 `China Telecom` ×2，本配置 5/5 `Cloudflare HK`；S10-4 管理员 `pktmon` 物理网卡 53 端口抓包 `claude|anthropic` = `0`。 |
| **S11 IPv6** | 家宽 | 交安卓测 | 台式机无公网 IPv6；发现 App 层 `ipv6=false` 覆写与 `strict-route` 未回显（见 F1）。 |
| **S12 国内与 53/严格路由** | 家宽 | 通过 | 7/7 国内站（含支付宝/淘宝接口）全直连（0.13–0.44s），`DstPort(53)` 0 拦截；严格路由无异常。 |
| **S13 切换空档** | 家宽 / 简易 | 切换已测 | `家宽 ↔ 简易` 切换分别 1.2s / 2.8s 接管，**0 秒 `loc=CN`、0 秒断网**；断网/睡眠/重启空档待测。 |
| **S14 持久化** | 家宽 | 切换已测 | 界面手选写入 DB，跨配置切换后手选与 404 节点全部保留；重启/重导脚本/同步订阅待测。 |
| **S15 全部 51 家宽节点** | 简易 | 通过（0 错标） | 0 跨区错标。**主机场 22/23 通过**（仅 `日本 12 家宽` 不通）；**备用机场 13/28 通过**，15 个不通（SG 2/2、TW 2/4、JP 6/12、US 3/7、KR 0/3，印证 F2）。 |
| **S16 业务/WebRTC** | 家宽 | 业务与 WebRTC 通过 | ChatGPT/TG/Google/YouTube/PayPal 5/5 路由准确；`browserleaks.com/webrtc` 无国内/局域网 IP 泄露（注：`browserleaks.com` 命中 `GeoSite(cn)` 直连；未取到原生 UDP 样本；语音与过一天观察待测）。 |

## 1.4 真机发现记录（F1–F5）

- **F1（App 层 / 高风险）**：FlClash `shared_preferences.json` 的 `general-override-keys` 遗留 `ipv6: False`（盖掉脚本的 `"ipv6": true`）；且开启 UI `严格路由` 覆写后，`/configs` 与磁盘 `config.yaml` 仍未输出 `strict-route` 字段。建议维护方核实 FlClash 0.9.7 是否剥离脚本里的 `tun.strict-route`，并在文档提醒检查遗留 `ipv6=false`。
- **F2（双机场架构核心缺陷 · 底层结构已实锤）**：核查两家机场订阅原文结构发现，**主机场（174 节点 → 5 个入口域名）和备用机场（230 节点 → 3 个入口域名）使用的是完全相同的机制——全部依靠各自 YAML 里的 `hosts`（域名 → CNAME 别名）+ 各自专属 DoH（搭配 `proxy-server-nameserver: udp://127.0.0.1:7874`）才能查出真实入口 IP**。当前 FlClash 用 `proxy-providers` 挂载备用机场，内核只读 `proxies:`、直接丢弃备用机场的 `hosts` 和专属 DoH，导致备用机场 **133/230 节点延迟超时、15/28 家宽不通**；且因主机场同样依赖自己的 5 条 `hosts` + DoH，**无法靠“主备对调”解决**。具体解法见第三部分问题 3。
- **F3（已实测排除）**：15:06 开启备用机场 15 分钟开关后对照实测，走代理同步与脚本 `DIRECT` 同步均 `HTTP 204` 成功，排除 `proxy: "DIRECT"` 触发按 IP 拦截的假设，无需修改。
- **F4（预防性建议 · 实测 0 联网）**：MSIX 版 Claude 桌面版在 `C:\Users\X\AppData\Local\Packages\Claude_pzs8sxrjxfjjc\LocalCache\Roaming\Claude-NativeHost\18.19841.1\chrome-native-host.exe` 有后台桥接进程（5 分钟抓包 0 联网），建议在 `source/project.yaml` 补一条 `PROCESS-PATH-REGEX` 匹配 `\\Packages\\Claude_` 防未来版本改行为。
- **F5（非阻塞细节）**：`brunhild.challenges.cloudflare.com` 因精确 `DOMAIN` 规则未覆盖子域而落入 `GeoSite(geolocation-!cn) → 国外默认`；`browserleaks.com` 命中 `GeoSite(cn)` 直连。
- **收尾状态**：本机 FlClash 保持 `主机场家宽` 正常运行（`Claude=台湾家宽 → 台湾 05 家宽`，`严格路由` 开），`外部控制器` 已关闭（9090 不可连），所有临时测试文件与测试卡片均已清空。

---

# 第二部分：全仓库 5 套配置代码横向深度复核

覆盖全部 5 套客户端生成器、辅助脚本与 39 个产物：**① FlClash/Mihomo、② Loon、③ Stash、④ Quantumult X（圈叉）、⑤ sing-box（SFA 安卓）**。

## 2.1 五端横向体检总表（对照初始与最终需求）

| 需求项 | FlClash（扩展脚本） | Loon | Stash（`.stoverride` 覆写） | Quantumult X（圈叉） | sing-box（SFA 简易版） |
|---|---|---|---|---|---|
| **A1/A2 Claude 五地区、不直连、不走港** | ✅ 已锁死 | ✅ 已锁死 | ✅ 已锁死（首次需手点真节点避开首位占位） | ⚠️ 依赖占位节点防空组直连，未真机实测 | ⚠️ 无家宽版，**Claude 组混入普通机房节点** |
| **A3 Claude 不问国内 DNS + 拦 53 端口** | ✅ Fake-IP + 拦 53 + 严格路由 | ✅ 拦 53（家宽版无 `-strict`，清单外陌生域名走 `GEOIP,CN` 会本机解析） | ✅ 拦 53 + `claude_dns` 强制国外 DoH（清单外同左） | ⚠️ **无拦 53 端口规则**；IP 规则无 `no-resolve` | ✅ Fake-IP + `hijack-dns` + `dns-foreign` |
| **A4 IPv6 不泄露** | ✅ 双栈接管 + `strict-route`（受 F1 App 覆写影响） | ✅ `ip-mode = v4-only` + `ipv6-vif = auto` | ✅ `dns.ipv6: false` | ✅ `[dns] no-ipv6` | ✅ `ipv4_only` |
| **A7 按程序抓 Claude 全流量** | ✅ Win/Mac/安卓全覆盖（建议补 `Packages\Claude_`） | ✅ Mac 生效（iOS 忽略） | ❌ **未写 `PROCESS-`**（文件头却写 Mac 通用） | ❌ 客户端不支持 | ❌ **未写 `package_name` / `process_name`**（内核原生支持） |
| **AI 组默认避开香港（初始需求第五节）** | ❌ **家宽版 `Google AI`/`Grok`/`其他 AI` 默认走香港** | ❌ **同左（默认走香港）** | ❌ **同左（默认走香港）** | ❌ **同左（默认走香港）** | ✅ 简易版默认日本 |
| **家宽词表识别（A6/B2/B5）** | ❌ **漏“住宅”等词** | ❌ **漏“住宅”等词** | ❌ **漏“住宅”等词** | ❌ **漏“住宅”等词** | ❌ **PayPal 漏“住宅”等词** |
| **C1 单机场原生 DNS 兼容** | ✅ 原样保留主机场 `hosts`+DNS | ✅ 12-21 已删 `server-dns`，沿用订阅自带 DNS | ✅ 覆写保留主机场 `hosts`+DNS | ⚠️ 需手改 `[dns]`，更新配置会被冲掉 | ❌ 硬编码 `223.5.5.5`，丢机场私有 `hosts`/DoH |
| **C2 双机场合并与两家独立 DNS/`hosts`** | ❌ **丢备用机场 3 条 `hosts` 别名 + 专属 DoH**（实测 133/230 超时） | ❌ **插件脚本指向 `main` 404**；**解析器不认 Clash YAML 订阅**（注：Loon 订阅本身支持两家自带 DNS） | ❌ **同样丢备用机场 `hosts` 别名 + 专属 DoH**（可在 `stash_rename.js` 里直接补齐）；并发双拉；BOM 报 502 | ⚠️ **解析器不认 Clash YAML 订阅**；缺两家机场私有 DNS | ❌ `--singbox-sub-url` 拒绝双机场 |
| **界面可见策略组数（家宽版）** | 54 个（选节点组沉在 #43–#53） | **66 个**（无法藏组） | 54 个（选节点组沉在 #43–#53） | **94 个**（28 个内部档位组全外露） | 51 个（仅简易版） |

---

# 第三部分：给维护方 AI 的统一修改清单（按优先级排序）

## 问题 1（P0 · 影响 FlClash / Loon / Stash / 圈叉全部家宽版）：`Google AI`、`Grok`、`其他 AI` 默认出口误变为香港

- **代码位置**：`source/home.yaml` L50、L55–66；`generator/home.py` L172–188；`generator/verify.py` L886–892（`HOME_FIXED_MEMBERS`）。
- **原因**：初始需求 `docs/00` 第五节（L110）明确规定所有 AI 业务组默认出口为 **日本**（避开香港），简易版 `source/groups.yaml` 至今也是默认日本。但家宽版把 `国外默认` 改成了默认 **香港**，同时把 `Google AI`（Gemini / AI Studio / Antigravity）、`Grok`（Cursor / Grok）、`其他 AI`（家宽版已将 GitHub Copilot 合并进来）的首项改成了 `国外默认`，导致四端家宽版首次导入不手改时，这些同样限制香港 IP 的 AI 服务全部默认从香港出去。
- **改法**：将家宽版 `Google AI`、`Grok`、`其他 AI` 的第一项（默认出口）改回 **`台湾` 或 `日本`**（例如优先顺序与 `OpenAI` 对齐或至少默认项不落到香港）。

## 问题 2（P0 · 影响全部 5 套配置 · 真机双实锤）：家宽识别词表漏掉 `住宅` 等常见命名

- **代码位置**：`source/home.yaml` L25–30（`tiers`）；`source/project.yaml` L115–117（`paypal_fixed.words`）；`generator/verify.py` L535（`PAYPAL_TAKES`）。
- **实测证据**：使用者真实备用机场订阅中同时存在 `🇷🇸 塞尔维亚住宅丨3x RS` 和 `🇧🇹 不丹住宅丨5x BT·备用`。当前词表只认 `家宽/家寬`、`蜂窝/蜂窩`、`星链/星鏈`，一旦机场用 `住宅`、`Residential`、`Starlink` 命名美/台/日/新/韩住宅节点，五套配置全部会误归入普通机房档，进不了 `Claude` 和 `PayPal` 组。
- **改法**：`home` 档词表补上 `住宅`（及英文词边界 `Residential`），`satellite` 档补上 `Starlink`，同步更新 `paypal_fixed` 与测试用例。

## 问题 3（P1 · 影响 FlClash / Stash / Loon / 圈叉四端双机场）：支持主/备两家机场各自的 `hosts` 别名与专属节点 DNS + 修补脚本漏洞

1. **核心需求（FlClash + Stash 共性根因）**：实测核查两家真实机场订阅均采用完全相同的解析机制——**主机场（5 个入口域名）和备用机场（3 个入口域名）全部靠各自的 `hosts:`（域名 → CNAME 别名）+ 各自的专属 DoH 解析入口**，不能只保留主机场一份，也不能靠主备对调。
   - **FlClash 改法（`generator/flclash_script.js`）**：
     - 方案 A（改脚本）：在脚本顶部增加可选的 `const 备用机场Hosts = {};`（只需填那 3 条）和 `const 备用机场DNS = "";`（填备用机场专属 DoH），脚本将两家 `hosts` 合并，并在 `proxy-server-nameserver-policy` 中按域名分别指向主机场 DNS 和备用机场 DNS（互不打架）；
     - 方案 B（更省事的本机合并工具）：提供一个本机合并命令，直接读取用户本机已导入的主机场 YAML 与备用机场 YAML，自动合并两家的 `proxies`（加后缀）、`hosts`、`proxy-server-nameserver-policy` 后输出完整本地配置，用户连 3 行 `hosts` 都不用手抄。
   - **Stash 改法（`generator/stash_rename.js` + `generator/emit_stash.py`）**：
     - `stash_rename.js` 已经拿到了备用机场订阅的完整 YAML 原文 `String(data)`！可以顺手解析该 YAML 的 `hosts:` 表和 `dns.nameserver`：
       1. 把节点的 `server:` 按备用机场的 `hosts:` 替换为对应 CNAME 别名（或直接返回给 Stash 的别名目标），**同时检查节点是否显式写了 `sni`/`servername`，没写则把原域名补进 `sni`/`servername`** 保持 TLS 握手一致；
       2. 把备用机场的节点域名/别名在 `nameserver-policy` 中交给备用机场专属 DNS（或在覆写参数增加可选 `backup_dns`），避免被主机场 DNS 或 `223.5.5.5` 查废。
     - **顺手修掉 `stash_rename.js` 另 3 处隐患**：
       1. L30 前加 `text = text.replace(/^\uFEFF/, "");` 去 UTF-8 BOM，防止带 BOM 的 YAML 直接报 `502 failed`；
       2. Stash 启动会同时拉 `backup-airport.yaml` 和 `backup-airport-domains.txt`，同一秒对备用机场发起 **2 次并发请求**（限时开关/防刷机场易 429），建议用 `$persistentStore` 缓存 30 秒复用同一次下载；
       3. `emit_stash.py` L640 注释称“自动换先主机场、后备用机场”，但 L662 又引文档说 `include-all` 按节点名排序（按名字排时 `台湾 01·备用` 会插到 `台湾 02` 前面，英文名甚至全排中文名前面），需在 Stash 真机核实 `include-all` 实际顺序。
2. **Loon 双机场插件（`generator/backup.py` L35–42，`dist/backup/backup-loon-1/2.plugin`）**：
   - 插件内写死 `script-path=https://raw.githubusercontent.com/ixxooxo-alt/proxy/main/dist/backup/backup-parser.js`。目前 `main` 分支还是旧版 r21b，该文件在 `main` 上**直接 404**；且国内首次无代理添加订阅时直连拉 GitHub 极易超时。建议核实 Loon 插件是否支持内联脚本，或在测试分支不要硬编码未发布的 `main`。
3. **Loon & 圈叉双机场解析器（`generator/backup_parser.js` L18–71）**：
   - **缺 Clash YAML 格式订阅改名逻辑**：Loon 原生支持直接填 Clash YAML 订阅，但 `changeLine` 只处理 URI、圈叉行、Loon 行，遇到 YAML 订阅会静默跳过、一个后缀都不加。建议合入 `stash_rename.js` 的 YAML `proxies:` 改名逻辑。
   - **Base64 容错脆弱（L64–71）**：`fromBase64` 对整份解码文本一次性调 `decodeURIComponent`，只要几百个节点里 1 个名字含异常字节就整包返回空字符串、全员丢后缀，应改为逐行安全解码。

## 问题 4（P1 · 影响 Stash Mac / sing-box 安卓 / Windows FlClash）：补齐 A7 按程序分流与跨平台一致

1. **Windows FlClash（`source/project.yaml` L158–164）**：追加一条 `PROCESS-PATH-REGEX` 匹配 `\\Packages\\Claude_`（对应 F4）。
2. **Stash（`generator/emit_stash.py` L60、L361、L649；`verify.py` L800）**：文件头写明“iPhone / iPad / Mac 共用同一份配置”，却完全没写 `PROCESS-NAME`/`PROCESS-PATH`。请确认 iOS Stash 是否和 iOS Loon 一样静默忽略进程规则——能忽略就补齐 Mac 的 3 条进程规则，不能忽略就在文件头醒目注明“Mac 缺按程序抓 Claude，Mac 请用 FlClash 或 Loon”。
3. **sing-box / SFA 安卓（`generator/emit_singbox.py`、`build.py`）**：若后续恢复维护 SFA，需补齐：① `route.rules` 加 `"package_name": ["com.anthropic.claude"]` 与 `process_name`；② 补齐家宽版或限制 `Claude` 仅用家宽节点；③ 支持双机场；④ 读取机场订阅自带的 `hosts` 与 DNS，不再写死单个 `223.5.5.5`。

## 问题 5（P2 · 影响圈叉与 iOS 家宽版）：DNS 边界与圈叉更新防冲掉

1. **圈叉（`generator/emit_qx.py` L224）**：缺拦 53 端口规则，且家宽版没有 `-strict` 严格版（全部 31 条 IP 规则无 `no-resolve`，清单外陌生域名会先问本机国内 DNS）。建议文件头明示限制，或补出 `quantumultx-jiakuan-strict.conf`，并在 `build.py` 私密生成时支持从 `source/local.yaml` 注入用户的机场 `[dns]`，防更新冲掉。
2. **Loon / Stash 家宽版**：iPhone 无按程序抓 Claude App 的能力，万一 Claude iOS App 连了名单外新域名，走到第 8 阶段 `GEOIP,CN`（无 `no-resolve`）会问国内 DNS。建议给 `loon-jiakuan` / `stash-jiakuan` 提供 `-strict` 或加上 `no-resolve`（前面已有国内域名清单）。

## 问题 6（强烈建议 · 日常更省事优化 + 代码瘦身）

1. **策略组置顶重排 + 改直观名字（五端通用，不删任何网站分组）**：
   - 将高频组置顶：**`Claude` → `OpenAI` → `Google AI` → `PayPal` → `国外默认` → 5 个 `X家宽·首选节点`（原 `X家宽·手动`）→ 7 个 `X·首选节点`（原 `X·手动`）**，其余 30 多个细分流媒体/社交组沉到底部，不再每次划到第 43–53 位找节点。
   - 占位节点改名防误点：把 `台湾·无可用节点` 改为 `🚫 占位勿点·无节点防直连`。
2. **删掉 FlClash / Mihomo 里 198 条永远不会触发的 UDP 死规则（`emit_mihomo.py` L195、`flclash_script.js` L105）**：
   - `needs_udp_guard` / `withUdpGuard` 漏掉了固定指向 `DIRECT`/`REJECT` 的 **`国内直连`**（99 条）和 **`广告拦截`**（99 条）。内核中 `DIRECT`/`REJECT` 恒支持 UDP，绝不会触发回落，跳过这两组可直接将规则从 2,129 条减至 **1,931 条**，零行为变化。
3. **统一简易版与家宽版的细节分裂（`source/groups.yaml` vs `source/home.yaml`）**：
   - 简易版 `Apple`、`Apple Music/TV`、`Bilibili 港澳台` 默认写英文 `DIRECT` 而另两项写中文 `国内直连` → 建议全部统一成 `国内直连`；
   - 简易版保留独立 `Copilot` 组而家宽版并入 `其他 AI` → 建议两版统一。
4. **降低 FlClash 后续导入与更新的操作门槛（让普通用户不再觉得麻烦）**：
   - **现状痛点**：目前双机场模式下，使用者在 FlClash 里需要先导主机场、再下载导入扩展脚本、再手工打开 JS 代码改顶部三行（未来若加备用机场 `hosts`/DNS 还要多改几行），而且每次规则出新版重新导入脚本都得重新手填一次。
   - **省事化改进方案**：
     1. **正式版发布到 `main` 后支持 URL 订阅脚本 / 一键迁移工具**：提供一个极简本地迁移脚本（或集成进 `build.py`），新版脚本发布时自动把旧脚本头部的备用机场链接、名字（以及可选的 `hosts`/DNS）无痛迁入新脚本，避免每次升级手工打开 JS 代码编辑；
     2. **明确区分“测试期步骤”与“日常使用步骤”**：在 `docs/01` 顶部给出一页纸极简清单——普通日常使用只需要导一次主机场、装一次脚本、填一次备用机场，以后平时点“同步”就行，不需要再折腾空配置、测试脚本或外部控制器。
5. **两条小规则加固 + 清理过时文档与旧产物**：
   - `source/adblock.yaml` L169：`domain: challenges.cloudflare.com` 建议改为 `suffix: challenges.cloudflare.com`；
   - `source/services/misc.yaml`：补充 `suffix: browserleaks.com → 国外默认`（纠正上游 `geosite:cn` 误收）；
   - `docs/01-导入、更新、诊断与回滚.md` 至今还是旧版 YAML 导入教程，未更新 FlClash 扩展脚本和 Stash `-2.stoverride` 双机场覆写用法；同时建议把已淘汰的 `dist/mihomo/*-profile.yaml`（1.73 MB）与冻结完整版归档标明，防止误下载。
