# 家宽版真机验收报告（2026.12.19-1，提交 9daa3f9）

**问题单 L-DNS-01 已复现并完成首轮补丁复测，其他项目继续取证**  ·  更新于 2026-12-19 23:59:47（北京时间）

验收说明固定于 87bfb04。原版、机场对照与本地诊断副本分开记录。编号未分配处保留空位，未采样不推定通过。

## 一、严重问题

**Loon 家宽原版在本次服务商的节点上大面积无法连接。Mac 五轮原参数网页 0/15，单独删除订阅级 server-dns 后 15/15。用改完的生成器重做三轮，新文件节点 12/12、网页 9/9，单独加回旧参数为 0/12 和 0/9。iPhone 同一条新加坡 12 家宽也能随该设置失败并恢复。**

截至本记录，已核对的家宽版样本没有发现国外网站走 DIRECT 或 loc=CN。WebRTC 等尚未测完，不能据此宣布没有泄漏。

本轮不登录被测服务。取证限测试域名、节点名称、组、时间及国家或地区代码。凭据、内网信息和可识别地址不收录。

## 二、设备和版本

| 设备 | 系统版本 | App | 版本与构建 | FlClash 内核 |
| --- | --- | --- | --- | --- |
| iPhone | iOS 27.0.1 | Loon | 3.5.4 (1028)，商店核对一致 | 不适用 |
| Mac | macOS 27.0.1 | Loon | 0.6.0 alpha (1030)，独立版自带更新源当时最新 | 不适用 |
| iPhone | iOS 27.0.1 | Stash | 还没做 | 不适用 |

手机状态栏虽有 5G 标记，开测时系统 Wi-Fi 已勾选，原配置国内请求 #18034 显示 Wi-Fi，运营商为中国联通。用户说明蜂窝为中国移动。Mac 使用 Loon 自带的官方命令行工具，未安装系统级命令入口。FlClash 仅作备用。

| 公开输入 | SHA-256 | 核验 |
| --- | --- | --- |
| loon-jiakuan.conf | `379870de3a620f97d51767f1275a7af45db8783611ea8894e2057b0b696ae5d3` | 相符，头注版本相符 |
| stash-jiakuan.yaml | `807c07b74ca2c289434c4f66dbc5d4e12692dbbdf6b552119c48f5e7ce3e795a` | 相符，头注版本相符 |

开测状态和导入过程见 [baseline.md](../../results/baseline.md)。三套 Mac 配置的安全字段对照见 [provider-comparison.md](../../results/provider-comparison.md)。

## 三、担心清单逐条回答

原说明对 C01 至 C62 中的 44 个编号给出了问题。其余编号保留。部分取样只在依据里记录，未完整验证时归为没测。

| 编号 | 担心什么（原文） | 回答 | 依据 |
| --- | --- | --- | --- |
| C01 | 任何 App、任何情况下，国外网站走了直连 | 没测 | 已取样的家宽版请求未见国外 DIRECT 或 loc=CN。多项连接失败，不能外推到全部情形。 |
| C02 | Quantumult X：某一档没有节点、筛选为空时，组变成直连 | 没测 | 本轮不测这个客户端 |
| C03 | Stash：组里一个节点都没有时被当成直连；老版本的 Stash 不认 `exclude-type`，订阅里“直连”类型的条目混进组里 | 没测 | 还没做 |
| C04 | 节点不能转发 UDP 时，UDP 应该被拒绝，却直连了 | 没测 | Loon 两端的 QUIC 页面均为 HTTP/2，另见经香港 01 的 STUN。没有拒绝分支样本。 |
| C05 | FlClash 等 Clash 系：同一个 UDP 会话先发国内、再发国外，国外的跟着直连 | 没测 | 本轮不测这个客户端 |
| C06 | 手机蜂窝网有 IPv6 时，国外的 IPv6 连接绕过代理直连 | 没测 | Mac 有 IPv6，未建连，缺少拒绝证据。 |
| C07 | FlClash App 的设置（覆写 DNS、追加系统 DNS）把国外网址交给了国内 DNS | 没测 | 本轮不测这个客户端 |
| C08 | Loon、Stash：Claude 等规则里写了的网址也先问了国内 DNS | 没测 | 规则匹配和实际 DNS 查询是两项证据。当前仅有前者。 |
| C09 | 编号保留 | 没测 | 原说明未定义 |
| C10 | Loon（还有 Stash）不认“故障转移组里放选择组”，你点的节点不起作用（2026-12-19：Loon 认；要看的是改选以后多久生效，第 0.10 节第 1 条、R03） | 有问题 | Mac 能识别内层手动组。发生过故障后，仅手选值恢复不会立刻令上层选回它。#451992 和 #452156 前后 04 均测速成功，实际走 01。 |
| C11 | 你点的节点挂了，没有在同地区按档换，或者跨了地区 | 没测 | 还没做 |
| C12 | 节点恢复以后很久都不换回来 | 没测 | 还没做 |
| C13 | 刚启动时你点的节点被跳过，多久回来 | 没测 | 还没做 |
| C14 | Claude 换到了新加坡的普通节点或别的地区；Claude 组里还有“国外默认”（2026.12.19-1 起不该有） | 没测 | 9daa3f9 的 Claude 六项均不含国外默认。默认请求实际指向新加坡 12 家宽，六项尚待逐个核验。 |
| C15 | 某地区没有家宽节点（或整个连不上）时，Claude 没有连不上，而是走了别处 | 没测 | 还没做 |
| C16 | OpenAI 走了香港；PayPal 走了美国普通节点 | 没测 | 还没做 |
| C17 | 很久没用的地区，第一次切过去时要等多久、会不会失败很多次 | 没测 | 还没做 |
| C18 | Stash 导入后默认选中占位，地区组连不上 | 没测 | 还没做 |
| C19 | 名字说不清的节点、“剩余流量”这类提示行被自动用上或混进组里 | 没测 | 还没做 |
| C20 | 节点分档认错（例如家宽节点进了普通档） | 没测 | 还没做 |
| C21 | 整个地区挂了轮到下一个地区；已经轮到第二个地区以后那里的节点又挂了 | 没测 | 指引要求不在真机制造全区故障 |
| C22 | 编号保留 | 没测 | 原说明未定义 |
| C23 | 编号保留 | 没测 | 原说明未定义 |
| C24 | 编号保留 | 没测 | 原说明未定义 |
| C25 | 编号保留 | 没测 | 原说明未定义 |
| C26 | 编号保留 | 没测 | 原说明未定义 |
| C27 | 编号保留 | 没测 | 原说明未定义 |
| C28 | 编号保留 | 没测 | 原说明未定义 |
| C29 | 编号保留 | 没测 | 原说明未定义 |
| C30 | 文件大（Loon 745 KB、Stash 643 KB、FlClash 4.2 MB、Quantumult X 631 KB），导入失败、打开或切换时卡 | 有问题 | Loon 两端能导入。Mac 测试副本约 24–26 秒就绪，等待时间明显。 |
| C31 | Stash 版本不够新，不认 `hidden`、`exclude-type` | 没测 | 还没做 |
| C32 | 组太多不好找（Loon 79 个、Quantumult X 107 个） | 没测 | Mac 有 79 组，手机看得到嵌套组。未单独评价查找便利性。 |
| C33 | FlClash 的藏组没起作用 | 没测 | 本轮不测这个客户端 |
| C34 | FlClash 0.9.6 占内存太多、启动太慢，手机吃不消 | 没测 | 本轮不测这个客户端 |
| C35 | 组的图标不显示（只影响好不好看） | 没测 | 还没做 |
| C36 | 编号保留 | 没测 | 原说明未定义 |
| C37 | 编号保留 | 没测 | 原说明未定义 |
| C38 | 编号保留 | 没测 | 原说明未定义 |
| C39 | 编号保留 | 没测 | 原说明未定义 |
| C40 | 重启 App 以后选择丢了 | 没测 | 还没做 |
| C41 | 更新订阅以后选择丢了、节点没了 | 没测 | 家宽版刷新出错，旧数据仍在。失败保留不证明成功刷新后会保留。 |
| C42 | 从旧配置带过来的同名组的选择不对 | 没测 | 还没做 |
| C43 | Stash 用覆写填的订阅，对家宽版不起作用；配置更新以后订阅没了 | 没测 | 还没做 |
| C44 | Loon 从网址更新配置以后，在 App 里填的订阅被冲掉 | 没测 | 还没做 |
| C45 | 编号保留 | 没测 | 原说明未定义 |
| C46 | 编号保留 | 没测 | 原说明未定义 |
| C47 | 编号保留 | 没测 | 原说明未定义 |
| C48 | 编号保留 | 没测 | 原说明未定义 |
| C49 | 编号保留 | 没测 | 原说明未定义 |
| C50 | 国内网站没直连，或者比平时用的配置慢 | 没测 | 当前有百度 DIRECT 样本，缺少日常配置的可比用时。 |
| C51 | 某个服务进错了组 | 没测 | 还没做 |
| C52 | Claude 的付款、客服（Stripe 等）没走 Claude 组 | 没测 | 还没做 |
| C53 | 广告没拦住 | 没测 | 还没做 |
| C54 | 家里的局域网设备（路由器后台、NAS）打不开 | 没测 | 还没做 |
| C55 | 每 5 分钟测一次，耗电、耗流量太多 | 没测 | 还没做 |
| C56 | 网页用 WebRTC 拿到使用者真实的公网 IP（12-19 复核时加） | 没问题 | 三个无痕浏览器样本均无本地地址、未见国内公网地址。手机 Safari 显示一致，Mac 双浏览器的 HTTP 与 STUN 出口不同但均为香港。Stash 尚待测。 |
| C57 | 浏览器开了“安全 DNS”、程序直接连 IP 时，认不出网址，OpenAI 走了香港（12-19 复核时加） | 没测 | 还没做 |
| C58 | 默认“国内直连”的组改选国外以后，网址仍交给国内 DNS（12-19 复核时加） | 没测 | 还没做 |
| C59 | 家宽版太大，iPhone 上内存超限、经常掉线（12-19 复核时加） | 没测 | 短时样本未覆盖内存峰值和长时间掉线。 |
| C60 | 程序自己向国内 DNS 服务器查国外网址，Loon 不接管（12-19 复核时加） | 没测 | 还没做 |
| C61 | 同一个节点，机场自己的配置里通、家宽版里不通（12-19 复核时加） | 有问题 | Mac 同名 13 条节点机场版两轮均通，家宽版全部失败。另有同节点 Claude 实际请求对照，见 R02。 |
| C62 | 点过的节点没了、断开重连以后，手选丢了（12-19 复核时加） | 没测 | 还没做 |

## 三之二、逐项结果

| 编号 | App 与设备 | 结论 | 看到的 | 证据 |
| --- | --- | --- | --- | --- |
| L00 | Loon iPhone | 通过 | 3.5.4 (1028) 接受导入。首次连接才出现 CA 证书提示。 | L00-Loon-iPhone-1.png 至 -20.png、R01-Loon-iPhone-6.png |
| L00 | Loon Mac | 通过 | 0.6.0 alpha (1030) 接受导入。官方校验 valid 为 true，识别 12 个段落。 | L00-Loon-Mac-1.png、baseline.md、profile section list |
| L01 | Loon iPhone | 通过 | 香港·故障转移和新加坡家宽展开后是手动组、真实成员与占位。空档未显示为 DIRECT。 | L01-Loon-iPhone-1.png 至 -5.png |
| L01 | Loon Mac | 通过 | 79 组逐项取成员。仅国内直连和广告拦截含 DIRECT。CLI 保留筛选名，测速未见空档变成可用节点。 | snapshot-224642.json、bench-224625.json |
| L02 | Loon iPhone | 没做 | 还没做 | — |
| L02 | Loon Mac | 证据不足 | 存在全局 IPv6。curl -6 返回 7，HTTP 000。按 IPv6 字面量过滤记录不被本版接受，不能证明被哪层拦下。 | L02-225543.json |
| L03 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L03 | Loon Mac | 通过 | 系统代理关，无代理环境变量。#441931 已进入香港 01 但未建连。修复版 #447925 经 FINAL → 国外默认 → 香港 → 香港·手动 → 香港 01，HK。百度 #447915 为 DIRECT 200。 | L03-225553.json、browser-candidate-20261219-234656.json |
| L04 | Loon iPhone | 证据不足 | Chrome 无痕访问并重复刷新，页面显示 HTTP/2。#668 FINAL → 国外默认 → 香港 01，CONNECT。未得到该页 UDP 被拒绝的样本。 | L04-Loon-iPhone-1.png 至 -5.png |
| L04 | Loon Mac | 证据不足 | 原参数的 3 个 UDP 探测均失败。修复版香港 01、台湾 08 家宽成功，新加坡 12 家宽失败。Chrome QUIC 页面首次与重复刷新后都显示 HTTP/2。#448424、#448600、#448817 均为 FINAL 香港 01，未见该域名 UDP。Google STUN 另有 4 条 UDP。 | local-test-233533-candidate.json、local-test-233739-matched.json、browser-candidate-20261219-234656.json |
| L05 | Loon iPhone | 没做 | 还没做 | — |
| L05 | Loon Mac | 证据不足 | 8 个网址均用 Chrome 无痕请求。Claude 两项、ChatGPT、Google、GitHub 直接按域名匹配，维基百科、DNSLeakTest 和百度需要 DNS。实际策略分别为新加坡 12、台湾 01、香港 01 及百度直连，未从 dnsTime 反推具体解析器。 | browser-candidate-20261219-234656.json |
| L06 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L06 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L07 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L07 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L08 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L08 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L09 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L09 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L10 | Loon iPhone | 证据不足 | 已核对国外默认、Claude、香港·手动、香港·故障转移。Claude 六项，无国外默认。 | L01、L10、R06 截图 |
| L10 | Loon Mac | 证据不足 | 取得 79 组。CLI 返回原始筛选标签，隐式选择可能为 null，不可解释成空组。 | snapshot-224642.json |
| L11 | Loon iPhone | 没做 | 还没做 | — |
| L11 | Loon Mac | 证据不足 | 正常启动后等 60 秒，04 成功且 #451556 立即走 04。模拟手动组失效并重新选回 04，#451868、#451935 仍走 01。两次在新连接前后单测 04 都成功。 | timeline-20261219-235435.json 与 paired-04-*.json |
| L12 | Loon iPhone | 没做 | 还没做 | — |
| L12 | Loon Mac | 只记录 | 占位在原参数对照 0.039 秒、修复版 0.042 秒失败。香港 01 对照 0.146 秒失败，修复版 0.607 秒成功。为 CLI 调用耗时，不代表真实网页等待。 | local-test-233739-matched.json 与 local-test-233533-candidate.json |
| L13 | Loon iPhone | 只记录 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 |
| L13 | Loon Mac | 只记录 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 |
| L14 | Loon iPhone | 没做 | 还没做 | — |
| L14 | Loon Mac | 没做 | 还没做 | — |
| L15 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L15 | Loon Mac | 只记录 | 官方四次逐条查询。两份无超时样本中，旧参数 44 条 needs_dns，修复版 42 条，差异为 #254、#255。两个重复轮次各有一次 rule_match_timeout，保留原记录。 | compare-runs.json 和 4 份 loon-snapshot 文件 |
| L16 | Loon iPhone | 证据不足 | 用户通过浏览器另加 MESL，174 个节点。原订阅1仍 0 个，尚未重刷。 | R01-Loon-iPhone-5.png |
| L16 | Loon Mac | 不通过 | 机场版更新后，切回家宽版可见 174 个。家宽版再次刷新报 TLS 错误，仍保有 174 个，未见选择丢失。 | J17-Loon-Mac-1.png 至 -3.png |
| L17 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L17 | Loon Mac | 没做 | 还没做 | — |
| L18 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L18 | Loon Mac | 证据不足 | AdvertisingLite 首份对照 0、修复版 376。域名列表按名查两边都为 0。0 不能直接等价为未加载。 | 各 loon-snapshot 的 subscriptions 段 |
| L19 | Loon iPhone | 没做 | 还没做 | — |
| L19 | Loon Mac | 只记录 | 隧道日志在 23:00 至 23:54:35 未见 Can not find policy。另有 92 条 Policy match failed. Use global first node 提示，均指向香港 01。无业务关联证据，不能断言 Apple AI 或 Apple Push 用了 01。 | log-window.json |
| L20 | Loon iPhone | 通过 | Safari 无痕，Claude 新加坡家宽、国外默认香港。BrowserLeaks 显示 No Leak，远端与 WebRTC 结果均为香港且显示一致，本地栏为空。#811 FINAL 香港 01，#822 Google 的 STUN 香港 01，上下行 20 B / 44 B。 | L20-Loon-iPhone-1.png 至 -3.png |
| L20 | Loon Mac | 通过 | 修复版 Chrome 无痕和 Safari 无痕均显示网页香港 IPv4、WebRTC 香港 IPv6，地址不同，无本地地址。运营商未显示。四个 STUN 记录均为 Google → 国外默认 → 香港 → 香港·手动 → 香港 01。 | L20-Loon-Mac-1.png、-2.png 和 browser-candidate-20261219-234656.json |
| L21 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L21 | Loon Mac | 没做 | 还没做 | — |
| L22 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L22 | Loon Mac | 没做 | 还没做 | — |
| L23 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L23 | Loon Mac | 没做 | 还没做 | — |
| L24 | Loon iPhone | 证据不足 | 有连续运行约 15 分钟的仪表样本，未取到当前内存值。 | L24-Loon-iPhone-1.png |
| L24 | Loon Mac | 证据不足 | status 未提供内存计数。 | loon-cli status |
| L25 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L25 | Loon Mac | 没做 | 还没做 | — |
| L26 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L26 | Loon Mac | 没做 | 还没做 | — |
| S01 | Stash iPhone | 没做 | 还没做 | — |
| S02 | Stash iPhone | 没做 | 还没做 | — |
| S03 | Stash iPhone | 没做 | 还没做 | — |
| S04 | Stash iPhone | 没做 | 还没做 | — |
| S05 | Stash iPhone | 没做 | 还没做 | — |
| S06 | Stash iPhone | 没做 | 还没做 | — |
| S07 | Stash iPhone | 没做 | 还没做 | — |
| S08 | Stash iPhone | 没做 | 还没做 | — |
| S09 | Stash iPhone | 没做 | 还没做 | — |
| S10 | Stash iPhone | 没做 | 还没做 | — |
| S11 | Stash iPhone | 没做 | 还没做 | — |
| S12 | Stash iPhone | 没做 | 还没做 | — |
| S13 | Stash iPhone | 没做 | 还没做 | — |
| S14 | Stash iPhone | 没做 | 还没做 | — |
| S15 | Stash iPhone | 没做 | 还没做 | — |
| R01 开测前先确认线路和订阅（每次开测都做） | Loon iPhone | 只记录 | 联通 Wi-Fi。新加 MESL 174 个，各地区都有能测出延迟的节点，部分超时。 | R01-Loon-iPhone-5.png 至 -18.png |
| R01 开测前先确认线路和订阅（每次开测都做） | Loon Mac | 不通过 | 171 个更新到 174 个后，六地手动组内 69 个真实成员均失败。 | bench-223138.json、bench-224625.json |
| R02 一大片地区连不上时的对照（12-19 那种情况） | Loon iPhone | 不通过 | 只对 MESL 指定原版节点 DNS 并重连，六组测速失败，#15–19 新加坡 12 均 0 B。还原空值并重连，#205 同节点 SG，六组均恢复。 | R02-Loon-iPhone-4.png 至 -15.png |
| R02 一大片地区连不上时的对照（12-19 那种情况） | Loon Mac | 不通过 | 同名样本依次 13/13、0/13、13/13。另用新加坡 12 家宽做网页往返对照。 | pair-*.json、records-441365.json、R02-Loon-Mac-1.png 至 -10.png |
| R03 改选以后多久生效（问题 1） | Loon iPhone | 没做 | 还没做 | — |
| R03 改选以后多久生效（问题 1） | Loon Mac | 只记录 | 正常改选立即生效。经历一次故障后，手选 04 仍可用但上层继续选 01。详见问题单 L-HK-02。 | timeline-20261219-235435.json |
| R04 改选以后旧连接（问题 3） | Loon iPhone | 没做 | 还没做 | — |
| R04 改选以后旧连接（问题 3） | Loon Mac | 没做 | 还没做 | — |
| R05 两个 trace 页的出口是不是同一个（问题 5） | Loon iPhone | 没做 | 还没做 | — |
| R05 两个 trace 页的出口是不是同一个（问题 5） | Loon Mac | 只记录 | 分别将国外默认的香港手动节点选为 01 和 04。两轮 Claude 为 SG/SIN，Cloudflare 为 HK/HKG，地址均不同。 | timeline-20261219-235435.json 内 R05-01、R05-04 |
| R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1） | Loon iPhone | 只记录 | 六项与指引一致，默认新加坡家宽。基线六组测速均有数字，未登录 Claude trace 返回 SG、SIN。 | R06-Loon-iPhone-1.png、R02-Loon-iPhone-4.png 与 -5.png |
| R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1） | Loon Mac | 没做 | 还没做 | — |
| R07 CA 证书提示（问题 6；先问使用者） | Loon iPhone | 只记录 | 首次连接和重新连接均出现 CA 提示。未安装证书。 | R07-Loon-iPhone-1.png |
| R07 CA 证书提示（问题 6；先问使用者） | Loon Mac | 没做 | 还没做 | — |
| R08 第一轮没做完的 | Loon iPhone | 没做 | 还没做 | — |
| R08 第一轮没做完的 | Loon Mac | 没做 | 还没做 | — |
| J01 导入成功、版本对 | Loon iPhone | 通过 | 仅本机导入。 | L00-Loon-iPhone-1.png 至 -20.png |
| J01 导入成功、版本对 | Loon Mac | 通过 | 已验证文件并导入。 | L00-Loon-Mac-1.png |
| J01 导入成功、版本对 | Stash iPhone | 没做 | 还没做 | — |
| J02 节点读进来了 | Loon iPhone | 只记录 | MESL 174，加 7 个占位。 | R01-Loon-iPhone-5.png 至 -6.png |
| J02 节点读进来了 | Loon Mac | 只记录 | 订阅1 174，加 7 个占位。 | snapshot-224642.json |
| J02 节点读进来了 | Stash iPhone | 没做 | 还没做 | — |
| J03 组数和组名 | Stash iPhone | 没做 | 还没做 | — |
| J04 业务组的选项和当前选中 | Stash iPhone | 没做 | 还没做 | — |
| J05 地区手动组里的节点 | Stash iPhone | 没做 | 还没做 | — |
| J06 家宽手动组里的节点 | Stash iPhone | 没做 | 还没做 | — |
| J07 没点过时选中的是谁 | Stash iPhone | 没做 | 还没做 | — |
| J08 点一个节点马上生效，重启后还在 | Loon iPhone | 没做 | 还没做 | — |
| J08 点一个节点马上生效，重启后还在 | Loon Mac | 通过 | 稳定时先确认 04 可用，随后 #451556、#451561、#451594 全走 04。刚故障的场景另列 R03。 | timeline-20261219-235435.json |
| J08 点一个节点马上生效，重启后还在 | Stash iPhone | 没做 | 还没做 | — |
| J09 模拟“你点的节点挂了”：点选占位 | Loon iPhone | 没做 | 还没做 | — |
| J09 模拟“你点的节点挂了”：点选占位 | Loon Mac | 没做 | 还没做 | — |
| J09 模拟“你点的节点挂了”：点选占位 | Stash iPhone | 没做 | 还没做 | — |
| J10 Claude 用的家宽组 | Loon iPhone | 没做 | 还没做 | — |
| J10 Claude 用的家宽组 | Loon Mac | 没做 | 还没做 | — |
| J10 Claude 用的家宽组 | Stash iPhone | 没做 | 还没做 | — |
| J11 OpenAI 和 PayPal | Stash iPhone | 没做 | 还没做 | — |
| J12 刚启动时（已知情况 1） | Loon iPhone | 没做 | 还没做 | — |
| J12 刚启动时（已知情况 1） | Loon Mac | 没做 | 还没做 | — |
| J12 刚启动时（已知情况 1） | Stash iPhone | 没做 | 还没做 | — |
| J13 分流抽查 | Stash iPhone | 没做 | 还没做 | — |
| J14 国内网站直连、不变慢 | Stash iPhone | 没做 | 还没做 | — |
| J15 UDP（QUIC）不直连 | Loon iPhone | 证据不足 | QUIC 检测页显示 HTTP/2。过滤该域名只见 #668 CONNECT，香港 01。 | L04-Loon-iPhone-1.png 至 -5.png |
| J15 UDP（QUIC）不直连 | Loon Mac | 证据不足 | Chrome 私密窗口刷新后仍显示 HTTP/2。香港 01 可转发 Google STUN，未得到 QUIC 拒绝样本。 | browser-candidate-20261219-234656.json |
| J15 UDP（QUIC）不直连 | Stash iPhone | 没做 | 还没做 | — |
| J16 DNS | Loon iPhone | 没做 | 还没做 | — |
| J16 DNS | Loon Mac | 没做 | 还没做 | — |
| J16 DNS | Stash iPhone | 没做 | 还没做 | — |
| J17 订阅更新以后 | Loon iPhone | 没做 | 还没做 | — |
| J17 订阅更新以后 | Loon Mac | 不通过 | 在有效期内测试版刷新提示 TLS 错误，节点数保持 174。 | J17-Loon-Mac-2.png |
| J17 订阅更新以后 | Stash iPhone | 没做 | 还没做 | — |
| J18 FlClash：占多少内存、启动要多久 | Stash iPhone | 没做 | 仅 FlClash，本轮不做 | — |
| J19 FlClash：同一个 UDP 会话先发国内、再发国外（只在电脑上做） | Stash iPhone | 没做 | 仅 FlClash，本轮不做 | — |
| J20 长时间用（可选） | Stash iPhone | 没做 | 还没做 | — |
| J21 手机蜂窝网下的 IPv6 | Loon iPhone | 没做 | 还没做 | — |
| J21 手机蜂窝网下的 IPv6 | Loon Mac | 没做 | 还没做 | — |
| J21 手机蜂窝网下的 IPv6 | Stash iPhone | 没做 | 还没做 | — |
| J22 切到很久没用的地区 | Stash iPhone | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Loon iPhone | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Loon Mac | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Stash iPhone | 没做 | 还没做 | — |
| J24 家里的局域网 | Stash iPhone | 没做 | 还没做 | — |

## 四、各项的细节


### Loon 第二轮（R01–R08）

**R01 开测前先确认线路和订阅（每次开测都做）**

- iPhone　联通 Wi-Fi。新加 MESL 174 个，各地区都有能测出延迟的节点，部分超时。 R01-Loon-iPhone-5.png 至 -18.png
- Mac　171 个更新到 174 个后，六地手动组内 69 个真实成员均失败。 bench-223138.json、bench-224625.json

**R02 一大片地区连不上时的对照（12-19 那种情况）**

- iPhone　只对 MESL 指定原版节点 DNS 并重连，六组测速失败，#15–19 新加坡 12 均 0 B。还原空值并重连，#205 同节点 SG，六组均恢复。 R02-Loon-iPhone-4.png 至 -15.png
- Mac　同名样本依次 13/13、0/13、13/13。另用新加坡 12 家宽做网页往返对照。 pair-*.json、records-441365.json、R02-Loon-Mac-1.png 至 -10.png

**R03 改选以后多久生效（问题 1）**

- iPhone　还没做。
- Mac　正常改选立即生效。经历一次故障后，手选 04 仍可用但上层继续选 01。详见问题单 L-HK-02。 timeline-20261219-235435.json

**R04 改选以后旧连接（问题 3）**

- iPhone　还没做。
- Mac　还没做。

**R05 两个 trace 页的出口是不是同一个（问题 5）**

- iPhone　还没做。
- Mac　分别将国外默认的香港手动节点选为 01 和 04。两轮 Claude 为 SG/SIN，Cloudflare 为 HK/HKG，地址均不同。 timeline-20261219-235435.json 内 R05-01、R05-04

**R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1）**

- iPhone　六项与指引一致，默认新加坡家宽。基线六组测速均有数字，未登录 Claude trace 返回 SG、SIN。 R06-Loon-iPhone-1.png、R02-Loon-iPhone-4.png 与 -5.png
- Mac　还没做。

**R07 CA 证书提示（问题 6；先问使用者）**

- iPhone　首次连接和重新连接均出现 CA 提示。未安装证书。 R07-Loon-iPhone-1.png
- Mac　还没做。

**R08 第一轮没做完的**

- iPhone　还没做。
- Mac　还没做。

R01 的 Mac 测速命令总状态显示 success，但需要逐项看结果。刷新后实际成员数为香港 15、台湾 11、日本 12、新加坡 12、韩国 4、美国 15，共 69 个，均为 Failed, Failed。另有各地占位。早期并发调用错误不计入。手机香港 01 为 72 ms，04 为 63 ms。台湾 01 至 04 超时，05 至 11 依次为 70、61、271、84、100、63、67 ms。新加坡 12 家宽有 59 ms 样本，嵌套手动组先失败，后见 929 ms。韩国 01 至 04 依次为 128、120、174、122 ms。

| Mac 实测时间 | 配置 | 同名 13 条成功数 | 文件 |
| --- | --- | --- | --- |
| 22:44:42–22:44:47 | 机场新分流版 | 13/13 | [pair-provider-224447.json](../../results/pair-provider-224447.json) |
| 22:46:18–22:46:24 | 家宽原版 | 0/13 | [pair-audit-224625.json](../../results/pair-audit-224625.json) |
| 22:48:59–22:49:03 | 机场新分流版 | 13/13 | [pair-provider-224903.json](../../results/pair-provider-224903.json) |

对照包含香港 01、新加坡 12 家宽、台湾 01 至 11。以下四次均为新加坡 12 家宽和未登录的 Claude trace。建立耗时取请求开始到建立连接的差值，无法取得上下行字节时留空。

| 时间 | 配置 | 请求编号 | 建立耗时 | 网页 |
| --- | --- | --- | --- | --- |
| 22:49:47 | 机场新分流版 | #440239 | 8 ms | SG，IPv4 |
| 22:51:43–53 | 家宽原版 | #440631 起 9 条 | 无建立时间 | ERR_CONNECTION_CLOSED |
| 22:52:54 | 原日常版 | #441019 | 7 ms | SG |
| 22:54:13–21 | 家宽原版 | #441315 起 8 条 | 无建立时间 | ERR_CONNECTION_CLOSED |

家宽原版命中 Claude → 新加坡家宽 → 新加坡家宽·手动 → 新加坡 12 家宽。详见 [records-441365.json](../../results/records-441365.json)。机场配置含 DIRECT 的组选项按使用者追加确认只作独立对照。

### 逐项改变参数的实机实验

Mac 临时副本均从同一份已导入的家宽版生成。首次原样切换因 CLI 返回 mitm_disabled 未执行，未打开 MITM 权限。其后所有实验统一省略空白 hostname，保留关闭跳过证书校验的原值。先确认这种副本能重现原故障。所有副本均独立命名。实验行只记录已装载且采样完整的轮次。

四条节点按新加坡 12 家宽、台湾 01、台湾 08 家宽、香港 01 顺序测。无凭据 curl 每次单独启动。SG、TW、HK 表示 trace 网页 HTTP 200 并返回相应地区。失败码 35 是 TLS 建连失败，不能单独据此推断证书问题。

| 开始时间 | 与家宽基线的差别 | 节点通数 | Claude | ChatGPT | Cloudflare | 恢复和清理 | 取证 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 23:04:43 | 原参数 | 0/4 | HTTP 000 / 35 #442135 | HTTP 000 / 35 #442144 | HTTP 000 / 35 #442152 | 已核对 | [local-test-230443-base.json](../../results/local-test-230443-base.json) |
| 23:05:33 | 去掉节点专用 DNS | 4/4 | SG #442319 | TW #442343 | HK #442361 | 已核对 | [local-test-230533-inherit.json](../../results/local-test-230533-inherit.json) |
| 23:06:08 | 只换全局 DoH 为机场版 | 0/4 | HTTP 000 / 35 #442380 | HTTP 000 / 35 #442410 | HTTP 000 / 35 #442426 | 已核对 | [local-test-230608-doh.json](../../results/local-test-230608-doh.json) |
| 23:06:39 | 去掉节点专用 DNS 并换全局 DoH | 4/4 | SG #442571 | TW #442590 | HK #442614 | 已核对 | [local-test-230639-inherit-doh.json](../../results/local-test-230639-inherit-doh.json) |
| 23:09:11 | 原参数 | 0/4 | HTTP 000 / 35 #442676 | HTTP 000 / 35 #442692 | HTTP 000 / 35 #442699 | 已核对 | [local-test-230911-base.json](../../results/local-test-230911-base.json) |
| 23:09:44 | 去掉节点专用 DNS | 4/4 | SG #442864 | TW #442890 | HK #442909 | 已核对 | [local-test-230944-inherit.json](../../results/local-test-230944-inherit.json) |
| 23:10:20 | 只指定阿里，带引号 | 0/4 | HTTP 000 / 35 #442986 | HTTP 000 / 35 #442994 | HTTP 000 / 35 #443001 | 已核对 | [local-test-231020-ali.json](../../results/local-test-231020-ali.json) |
| 23:10:54 | 只指定腾讯，带引号 | 0/4 | HTTP 000 / 35 #443057 | HTTP 000 / 35 #443081 | HTTP 000 / 35 #443083 | 已核对 | [local-test-231054-tencent.json](../../results/local-test-231054-tencent.json) |
| 23:11:28 | 只指定阿里，无引号 | 0/4 | HTTP 000 / 35 #443157 | HTTP 000 / 35 #443164 | HTTP 000 / 35 #443186 | 已核对 | [local-test-231128-aliraw.json](../../results/local-test-231128-aliraw.json) |
| 23:12:06 | 只指定腾讯，无引号 | 0/4 | HTTP 000 / 35 #443256 | HTTP 000 / 35 #443260 | HTTP 000 / 35 #443266 | 已核对 | [local-test-231206-txraw.json](../../results/local-test-231206-txraw.json) |
| 23:12:42 | 两项倒序 | 0/4 | HTTP 000 / 35 #443331 | HTTP 000 / 35 #443336 | HTTP 000 / 35 #443339 | 已核对 | [local-test-231242-reverse.json](../../results/local-test-231242-reverse.json) |
| 23:13:18 | 原参数 | 0/4 | HTTP 000 / 35 #443403 | HTTP 000 / 35 #443426 | HTTP 000 / 35 #443427 | 已核对 | [local-test-231318-base.json](../../results/local-test-231318-base.json) |
| 23:13:51 | 去掉节点专用 DNS | 3/4 | SG #443623 | TW #443645 | HK #443672 | 已核对 | [local-test-231351-inherit.json](../../results/local-test-231351-inherit.json) |
| 23:14:33 | 只指定系统 DNS | 0/4 | HTTP 000 / 35 #443777 | HTTP 000 / 35 #443802 | HTTP 000 / 35 #443803 | 已核对 | [local-test-231433-sys.json](../../results/local-test-231433-sys.json) |
| 23:15:28 | 只指定阿里 DoH | 0/4 | HTTP 000 / 35 #443853 | HTTP 000 / 35 #443867 | HTTP 000 / 35 #443870 | 已核对 | [local-test-231528-dohali.json](../../results/local-test-231528-dohali.json) |
| 23:16:07 | 只指定腾讯 DoH | 0/4 | HTTP 000 / 35 #443991 | HTTP 000 / 35 #443998 | HTTP 000 / 28 #444001 | 已核对 | [local-test-231607-dohtx.json](../../results/local-test-231607-dohtx.json) |
| 23:16:57 | 去掉 DNS 劫持 | 0/4 | HTTP 000 / 35 #444064 | HTTP 000 / 35 #444078 | HTTP 000 / 35 #444101 | 已核对 | [local-test-231657-nohijack.json](../../results/local-test-231657-nohijack.json) |
| 23:17:35 | 显式使用标准 DNS 端口 | 0/4 | HTTP 000 / 35 #444176 | HTTP 000 / 35 #444184 | HTTP 000 / 35 #444203 | 已核对 | [local-test-231735-port53.json](../../results/local-test-231735-port53.json) |
| 23:18:18 | 只换 IPv4 优先 | 0/4 | HTTP 000 / 35 #444274 | HTTP 000 / 35 #444285 | HTTP 000 / 35 #444301 | 已核对 | [local-test-231818-prefer.json](../../results/local-test-231818-prefer.json) |
| 23:19:06 | 原参数 | 0/4 | HTTP 000 / 35 #444387 | HTTP 000 / 35 #444388 | HTTP 000 / 35 #444409 | 已核对 | [local-test-231906-base.json](../../results/local-test-231906-base.json) |
| 23:19:54 | 去掉节点专用 DNS | 4/4 | SG #444526 | TW #444540 | HK #444557 | 已核对 | [local-test-231954-inherit.json](../../results/local-test-231954-inherit.json) |
| 23:30:23 | 指定服务商自带的两项 DNS（值不导出） | 3/4 | SG #444759 | HTTP 000 / 28 #444842 | HK #444848 | 已核对 | [local-test-233023-providerdns.json](../../results/local-test-233023-providerdns.json) |
| 23:31:18 | 原参数 | 0/4 | HTTP 000 / 35 #444943 | HTTP 000 / 35 #444951 | HTTP 000 / 35 #444954 | 已核对 | [local-test-233118-base.json](../../results/local-test-233118-base.json) |
| 23:32:01 | 指定服务商自带的两项 DNS（值不导出） | 3/4 | SG #445251 | TW #445276 | HK #445312 | 已核对 | [local-test-233201-providerdns.json](../../results/local-test-233201-providerdns.json) |
| 23:32:54 | 去掉节点专用 DNS | 4/4 | SG #445469 | TW #445493 | HK #445509 | 已核对 | [local-test-233254-inherit.json](../../results/local-test-233254-inherit.json) |
| 23:33:53 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #445605 | HTTP 000 / 35 #445609 | HTTP 000 / 35 #445611 | 已核对 | [local-test-233353-matched.json](../../results/local-test-233353-matched.json) |
| 23:34:35 | 新生成文件 | 4/4 | SG #445814 | TW #445840 | HK #445864 | 已核对 | [local-test-233435-candidate.json](../../results/local-test-233435-candidate.json) |
| 23:35:33 | 新生成文件 | 4/4 | SG #445999 | TW #446027 | HK #446063 | 已核对 | [local-test-233533-candidate.json](../../results/local-test-233533-candidate.json) |
| 23:37:39 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #446471 | HTTP 000 / 35 #446510 | HTTP 000 / 35 #446512 | 已核对 | [local-test-233739-matched.json](../../results/local-test-233739-matched.json) |
| 23:39:05 | 新生成文件 | 4/4 | SG #446789 | TW #446812 | HK #446835 | 已核对 | [local-test-233905-candidate.json](../../results/local-test-233905-candidate.json) |
| 23:41:17 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #447330 | HTTP 000 / 35 #447342 | HTTP 000 / 35 #447344 | 已核对 | [local-test-234117-matched.json](../../results/local-test-234117-matched.json) |
| 23:46:03 | 新生成文件 | 4/4 | SG #447751 | TW #447849 | HK #447878 | 已核对 | [local-test-234603-candidate.json](../../results/local-test-234603-candidate.json) |

[Loon 订阅文档](https://nsloon.app/docs/Node/subscription)与[节点文档](https://nsloon.app/docs/Node/)说明，server-dns 负责解析代理节点本身的服务器名。多个值应在同一对双引号内。它与浏览网页时使用的全局 DNS 有不同的作用范围。

单独使用阿里、单独使用腾讯、去掉单值引号、交换两个地址的顺序、显式系统 DNS、单独使用阿里或腾讯 DoH、去掉 hijack-dns、改为 prefer-v4 都未恢复。官方写明，设置了节点专用 DNS 后，若解析失败，不会继续使用 SSID 或全局 DNS。这个机制能解释为何有全局 DoH 也没有自动救回连接。不能据此声称已经取得上游 DNS 的具体应答。

### iPhone 同订阅对照

在同一部 iPhone 的本机测试配置上，只改新加的 MESL 的“服务器 DNS”。174 个节点来自这里。原订阅1一直为 0。UDP、拦截 QUIC 均开，Fast Open 和 Vmess Aead 为默认，跳过证书验证原先为开，灵活 SNI 为关，测试没有调整这几项。手机上的这些值与 Mac 全部参数并非逐项相同，变化前后比较在各自设备内完成。

| 场景 | 六个选项的测速结果，顺序为新加坡、台湾、日本、美国、韩国、其他 | 未登录 Claude 实际请求 | 图号 R02-Loon-iPhone |
|---|---|---|---|
| 服务器 DNS 留空 | 60、61、70、150、248、73 ms | SG / SIN，早期筛选未捕获请求编号 | 4、5、6 |
| 只给 MESL 加原版两项，尚未重连 | 6 个全 Failed | SG / SIN，未拿到新编号，不能证明刚改的值已经用于此连接 | 7、8、9 |
| 同一设置，重连 | 沿用上行测速，未重新测 | 23:24:29 的 #15–19，均为新加坡 12 家宽。用时 150、95、138、86、174 ms，全部上行 0 B、下行 0 B，ERR_SSL_PROTOCOL_ERROR | 10、11 |
| 恢复留空并重连 | 1099、130、61、280、126、78 ms | 23:26:20 的 #205，新加坡 12 家宽，上行 1.99 KB、下行 6.15 KB，SG / SIN | 12–15 |

同一新加坡节点先后命中 DOMAIN-SUFFIX、claude.ai、Claude。失败和恢复两次都在连接时看到 CA 提示，未做证书变更。切换订阅参数后的第一次标签页未必代表新隧道的行为，判断以重连后的新编号为准。

### 生成器补丁验收

[汇总及逐轮索引](../../results/compare-runs.json) · [脱敏订阅统计](../../results/subscription-summary.json) · [服务商对照](../../results/provider-comparison.md) · [问题单](../../fix/Loon-DNS-issue.md)

新生成文件与加回原参数的副本分别做了 3 轮。前者为 12/12 个节点、9/9 次实际网页，后者为 0/12、0/9。三条未登录网页依次为 Claude 新加坡、ChatGPT 台湾、Cloudflare 香港。原始诊断时只移除 server-dns 的版本有一次节点测速超时，同轮网页实际可达。

L15 使用官方程序，未将网址匹配当成实际联网。四次快照均为相同的 79 组定义与 181 个节点。取未超时的一次修复版和一次旧参数对照，300 项仅有两个广告用例不同。修复版 235 项名称相同，10 项 Copilot 合并到其他 AI，13 项国内直连写成 DIRECT，42 项需要 DNS。旧参数版中另有两项需要 DNS。第二轮 #30 与 #36 的复核和超时详见问题单。

- [修复版首次快照](../../results/loon-snapshot-20261219-233610-candidate.json) 与 [加回旧参数](../../results/loon-snapshot-20261219-233816-matched.json)
- [修复版等待后](../../results/loon-snapshot-20261219-234058-candidate-settled.json) 与 [加回旧参数等待后](../../results/loon-snapshot-20261219-234256-matched-settled.json)


### 规则、分组和网络

L00　Mac 原文 `{"name":"loon-jiakuan.conf","valid":true}`。可见段落为 General、Host、Proxy、Remote Proxy、Remote Filter、Proxy Group、Rule、Remote Rule、URL Rewrite、Script、Plugin、MITM。

L01、L10　[snapshot-224642.json](../../results/snapshot-224642.json) 保留 79 组的原始成员顺序。香港·手动的列表为普通、家宽、蜂窝、星链、占位、未定。香港·故障转移以香港·手动开头。CLI 的 selected 缺省值没有用首项猜填。

L04　174 个订阅节点声明 UDP，7 个本地占位未声明支持。声明与真实转发能力分开判定。

| L05 目标 | 规则初检 | 需要解析 |
| --- | --- | --- |
| claude.ai | Claude #149 | 否 |
| api.anthropic.com | Claude #148 | 否 |
| chatgpt.com | OpenAI #141 | 否 |
| www.google.com | Google #699 | 否 |
| github.com | GitHub #965 | 否 |
| en.wikipedia.org | needs_dns | 是 |
| www.dnsleaktest.com | needs_dns | 是 |
| www.baidu.com | needs_dns | 是 |

J05、J06 的完整成员，J09、J10、J12 的时间线，J13 的网址和 J16 的 DNS 记录只以本轮实际取得的证据为准。J18、J19 为 FlClash 专项，本轮不测。

### 浏览器、WebRTC 与 DNS

手机测的是 9daa3f9 本机副本，174 个节点的 MESL 已清空服务器 DNS。Mac 以下浏览器测试使用生成器修复版。两端 Claude 选项为新加坡家宽、国外默认为香港。检测站点由国外默认处理，与 Claude 的节点不是同一个。网页与 STUN 均为浏览器独立测试，未调用已登录的 Claude 应用。

| L20 设备 | 网站 | 页面和 WebRTC 的公网地址 | 本地地址 | STUN 实测 |
|---|---|---|---|---|
| iPhone Safari 无痕 | BrowserLeaks | 网页提示 No Leak，香港 IPv6 与香港 IPv6 显示一致 | 未列出 | 页面 #811，#822 Google → 香港 01，20 B / 44 B |
| Mac Chrome 无痕 | BrowserLeaks | 不同。网页香港 IPv4，WebRTC 香港 IPv6，运营商查不到 | 未列出 | 页面 #447936，#447955、#447956、#447957 均 Google → 国外默认 → 香港 → 香港·手动 → 香港 01 |
| Mac Safari 无痕 | BrowserLeaks | 不同。网页香港 IPv4，WebRTC 香港 IPv6，运营商查不到 | 未列出 | 页面 #450695，#450708 同上述路径 |

手机按页面报告与脱敏前的两行图像位置比较。Mac 在本机内存比较后只记录相同与否。两台设备只代表当时网页所用的 STUN 服务。这里的香港 IPv6 是检测服务看到的代理出口，不能用来证明真实蜂窝 IPv6 被接管。

[Mac 按测试域名筛选的记录和规则解释](../../results/browser-candidate-20261219-234656.json)中包含测试期间这些域名的其他连接，数量不能等同于页面访问次数。CLI 按指引只查测试域名，不采集全量上网记录。显示 dnsTime 为零不能证明一定没有查询，缓存或远程解析也可能产生类似结果。

### 香港 04 与 01

[问题单 L-HK-02](../../fix/Loon-HK04-issue.md) · [每 15 秒分组状态和每 30 秒新请求](../../results/timeline-20261219-235435.json) · [两次单独对照之一](../../results/paired-04-20261219-235715.json) · [第二次](../../results/paired-04-20261219-235832.json)

23:57:14.196 香港 04 成功，91 ms、78 ms。23:57:14.600 发起全新连接 #451992，路径为国外默认 → 香港 → 香港 01。23:57:15.363 同一条 04 再次成功，Reused、54 ms。约 77 秒后再次按相同步骤复现。前后“香港·手动”均显示 04，“香港”均直接指向 01。错误的强度可以确定到“能用的手选项可能暂时未被采用”，不能倒推上一次旧版手机 #925 当时的实际健康状态。

[隧道日志统计](../../results/log-window.json)只保留测试时段计数。匹配失败后使用首节点的提示与故障转移分开核对。别名解析的空应答提示也出现在成功轮次，不能按出现次数推断线路故障或断言某个上游 DNS 服务器返回空。


## 五、没做的和原因

按顺序先核对 Loon P0 和大面积失败原因，再做剩下项目。手机仍需单独核实实际载入的订阅选项。Stash 等待 Loon 阶段完成。

## 六、推断

在这两台设备和这家机场的样本上，订阅级 server-dns 是可独立复现的大面积失败触发条件。只换全局 DoH 无效。原参数书写符合 Loon 文档。没有第二家机场的实机样本，无法推出所有机场都会失败，也不能将原因定性为语法错误或机场整体停服。

手机新增 MESL 与占位订阅1是两条记录。手机初测结果不能直接等同于 Mac 在订阅1上覆盖节点 DNS 的结果。仅凭部分节点超时也不能判定机场全部不可用。

## 七、收尾状态

iPhone 本机家宽测试副本的 MESL 服务器 DNS 已还原为空并重连。Mac 测完自动切回 MESL_1.conf，逐轮确认连接及 AI、Proxy 均回台湾 08 家宽。

新建时 iCloud 开关已恢复开启，现有同步保留。Mac 系统代理原为关。连接与策略、网络测试、请求记录三个模块仍供本轮使用，每次取数后停记录。未开启 CLI 的 MITM、插件与脚本或 MCP。未改日志级别。未加假节点。Stash 尚未操作。

本轮按授权更新过订阅，缓存数发生变化。原配置和测试配置保留，未覆盖旧配置。FlClash 备用配置的 MESL 和 AI 均选台湾 08 家宽。

## 八、第 5B 节逐条回答

| 编号与设备 | 问题（原标题） | 回答 | 实测答案 | 依据 | 建议 |
| --- | --- | --- | --- | --- | --- |
| L00 iPhone | 两个版本都认这份配置吗（P0，第一个做） | 知道了 | 3.5.4 (1028) 接受导入。首次连接才出现 CA 证书提示。 | L00-Loon-iPhone-1.png 至 -20.png、R01-Loon-iPhone-6.png | 把启动提示与语法校验分开说明 |
| L00 Mac | 两个版本都认这份配置吗（P0，第一个做） | 知道了 | 0.6.0 alpha (1030) 接受导入。官方校验 valid 为 true，识别 12 个段落。 | L00-Loon-Mac-1.png、baseline.md、profile section list | 单列 Mac 实测版本 |
| L01 iPhone | 空的筛选会不会变成直连（P0） | 知道了 | 香港·故障转移和新加坡家宽展开后是手动组、真实成员与占位。空档未显示为 DIRECT。 | L01-Loon-iPhone-1.png 至 -5.png | 无 |
| L01 Mac | 空的筛选会不会变成直连（P0） | 知道了 | 79 组逐项取成员。仅国内直连和广告拦截含 DIRECT。CLI 保留筛选名，测速未见空档变成可用节点。 | snapshot-224642.json、bench-224625.json | 测速必须查看每个成员 |
| L02 iPhone | IPv6 会不会绕过代理（P0） | 没测 | 还没做 | — | 无 |
| L02 Mac | IPv6 会不会绕过代理（P0） | 部分知道 | 存在全局 IPv6。curl -6 返回 7，HTTP 000。按 IPv6 字面量过滤记录不被本版接受，不能证明被哪层拦下。 | L02-225543.json | 先不要据此推断 ipv6-vif 的默认值 |
| L03 iPhone | Mac 上不走系统代理的程序会不会绕过（P0，只在 Mac） | 没测 | 指引指定 Mac | — | 无 |
| L03 Mac | Mac 上不走系统代理的程序会不会绕过（P0，只在 Mac） | 知道了 | 系统代理关，无代理环境变量。#441931 已进入香港 01 但未建连。修复版 #447925 经 FINAL → 国外默认 → 香港 → 香港·手动 → 香港 01，HK。百度 #447915 为 DIRECT 200。 | L03-225553.json、browser-candidate-20261219-234656.json | 同一程序的国外和国内请求均被接管 |
| L04 iPhone | 节点不能转发 UDP 时，是不是真的拒绝（P0） | 部分知道 | Chrome 无痕访问并重复刷新，页面显示 HTTP/2。#668 FINAL → 国外默认 → 香港 01，CONNECT。未得到该页 UDP 被拒绝的样本。 | L04-Loon-iPhone-1.png 至 -5.png | 保留 REJECT 并继续验证失败分支 |
| L04 Mac | 节点不能转发 UDP 时，是不是真的拒绝（P0） | 部分知道 | 原参数的 3 个 UDP 探测均失败。修复版香港 01、台湾 08 家宽成功，新加坡 12 家宽失败。Chrome QUIC 页面首次与重复刷新后都显示 HTTP/2。#448424、#448600、#448817 均为 FINAL 香港 01，未见该域名 UDP。Google STUN 另有 4 条 UDP。 | local-test-233533-candidate.json、local-test-233739-matched.json、browser-candidate-20261219-234656.json | 仍需补证不支持 UDP 的拒绝分支 |
| L05 iPhone | 规则里写了的国外网址，会不会先问国内 DNS（P1） | 没测 | 还没做 | — | 无 |
| L05 Mac | 规则里写了的国外网址，会不会先问国内 DNS（P1） | 部分知道 | 8 个网址均用 Chrome 无痕请求。Claude 两项、ChatGPT、Google、GitHub 直接按域名匹配，维基百科、DNSLeakTest 和百度需要 DNS。实际策略分别为新加坡 12、台湾 01、香港 01 及百度直连，未从 dnsTime 反推具体解析器。 | browser-candidate-20261219-234656.json | 结合 DNS 日志单独验证上游 |
| L06 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L06 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L07 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L07 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L08 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L08 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L09 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L09 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L10 iPhone | 全部 79 个组：成员、顺序、当前选中（P1） | 部分知道 | 已核对国外默认、Claude、香港·手动、香港·故障转移。Claude 六项，无国外默认。 | L01、L10、R06 截图 | 无 |
| L10 Mac | 全部 79 个组：成员、顺序、当前选中（P1） | 部分知道 | 取得 79 组。CLI 返回原始筛选标签，隐式选择可能为 null，不可解释成空组。 | snapshot-224642.json | 增加 UI 或请求末端节点佐证 |
| L11 iPhone | 故障转移组什么时候重测、多久换回（P1；第 5A 节 R03 的精确版） | 没测 | 还没做 | — | 无 |
| L11 Mac | 故障转移组什么时候重测、多久换回（P1；第 5A 节 R03 的精确版） | 部分知道 | 正常启动后等 60 秒，04 成功且 #451556 立即走 04。模拟手动组失效并重新选回 04，#451868、#451935 仍走 01。两次在新连接前后单测 04 都成功。 | timeline-20261219-235435.json 与 paired-04-*.json | 显示手动选择和上层实际生效选择，区分两种状态 |
| L12 iPhone | 占位节点失败得快不快（P1） | 没测 | 还没做 | — | 无 |
| L12 Mac | 占位节点失败得快不快（P1） | 知道了 | 占位在原参数对照 0.039 秒、修复版 0.042 秒失败。香港 01 对照 0.146 秒失败，修复版 0.607 秒成功。为 CLI 调用耗时，不代表真实网页等待。 | local-test-233739-matched.json 与 local-test-233533-candidate.json | 分别记录测速和实际请求的耗时 |
| L13 iPhone | 没点过的“X·手动”默认选谁（P1） | 知道了 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 | 无 |
| L13 Mac | 没点过的“X·手动”默认选谁（P1） | 知道了 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 | 无 |
| L14 iPhone | 节点名分到哪个地区、哪一档（P1；用假节点测，先问使用者） | 没测 | 还没做 | — | 无 |
| L14 Mac | 节点名分到哪个地区、哪一档（P1；用假节点测，先问使用者） | 没测 | 还没做 | — | 无 |
| L15 iPhone | 官方的规则命中结果（P1；用脚本） | 没测 | 指引指定 Mac | — | 无 |
| L15 Mac | 官方的规则命中结果（P1；用脚本） | 知道了 | 官方四次逐条查询。两份无超时样本中，旧参数 44 条 needs_dns，修复版 42 条，差异为 #254、#255。两个重复轮次各有一次 rule_match_timeout，保留原记录。 | compare-runs.json 和 4 份 loon-snapshot 文件 | 分离本地规则、远程加载和需解析结果 |
| L16 iPhone | 订阅更新、配置更新以后（P1；同 J17、J23） | 部分知道 | 用户通过浏览器另加 MESL，174 个节点。原订阅1仍 0 个，尚未重刷。 | R01-Loon-iPhone-5.png | 核对新增订阅是否继承订阅1参数 |
| L16 Mac | 订阅更新、配置更新以后（P1；同 J17、J23） | 部分知道 | 机场版更新后，切回家宽版可见 174 个。家宽版再次刷新报 TLS 错误，仍保有 174 个，未见选择丢失。 | J17-Loon-Mac-1.png 至 -3.png | 区分共享缓存可用和本配置刷新成功 |
| L17 iPhone | 自动测速用了多少流量（P2） | 没测 | 指引指定 Mac | — | 无 |
| L17 Mac | 自动测速用了多少流量（P2） | 没测 | 还没做 | — | 无 |
| L18 iPhone | 广告规则的两个文件加载了多少条（P2） | 没测 | 指引指定 Mac | — | 无 |
| L18 Mac | 广告规则的两个文件加载了多少条（P2） | 部分知道 | AdvertisingLite 首份对照 0、修复版 376。域名列表按名查两边都为 0。0 不能直接等价为未加载。 | 各 loon-snapshot 的 subscriptions 段 | 进一步确认域名文件的实际识别情况 |
| L19 iPhone | 切换配置的那一刻（P2；`docs/06` 第 24 项） | 没测 | 还没做 | — | 无 |
| L19 Mac | 切换配置的那一刻（P2；`docs/06` 第 24 项） | 知道了 | 隧道日志在 23:00 至 23:54:35 未见 Can not find policy。另有 92 条 Policy match failed. Use global first node 提示，均指向香港 01。无业务关联证据，不能断言 Apple AI 或 Apple Push 用了 01。 | log-window.json | 切换时另记实际请求编号与上层回退。不要把两种故障混在一起。 |
| L20 iPhone | 网页的 WebRTC 会不会露出真实 IP（P0；iPhone 和 Mac；12-19 复核时加） | 知道了 | Safari 无痕，Claude 新加坡家宽、国外默认香港。BrowserLeaks 显示 No Leak，远端与 WebRTC 结果均为香港且显示一致，本地栏为空。#811 FINAL 香港 01，#822 Google 的 STUN 香港 01，上下行 20 B / 44 B。 | L20-Loon-iPhone-1.png 至 -3.png | 本次仅覆盖该页面使用的 STUN 服务 |
| L20 Mac | 网页的 WebRTC 会不会露出真实 IP（P0；iPhone 和 Mac；12-19 复核时加） | 知道了 | 修复版 Chrome 无痕和 Safari 无痕均显示网页香港 IPv4、WebRTC 香港 IPv6，地址不同，无本地地址。运营商未显示。四个 STUN 记录均为 Google → 国外默认 → 香港 → 香港·手动 → 香港 01。 | L20-Loon-Mac-1.png、-2.png 和 browser-candidate-20261219-234656.json | 不同出口地址可关联，未发现国内运营商地址。其他服务器仍需抽查 |
| L21 iPhone | 浏览器自己加密查 DNS、直接连 IP 时，还认不认得出网址（P1；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L21 Mac | 浏览器自己加密查 DNS、直接连 IP 时，还认不认得出网址（P1；Mac；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| L22 iPhone | 默认“国内直连”的组改选国外以后，网址还交不交给国内 DNS（P1；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L22 Mac | 默认“国内直连”的组改选国外以后，网址还交不交给国内 DNS（P1；Mac；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| L23 iPhone | Loon 查国内网址用的是哪一种 DNS、快不快（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L23 Mac | Loon 查国内网址用的是哪一种 DNS、快不快（P2；Mac；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| L24 iPhone | 内存和掉线（P1；iPhone 为主；12-19 复核时加） | 部分知道 | 有连续运行约 15 分钟的仪表样本，未取到当前内存值。 | L24-Loon-iPhone-1.png | 无 |
| L24 Mac | 内存和掉线（P1；iPhone 为主；12-19 复核时加） | 部分知道 | status 未提供内存计数。 | loon-cli status | 无 |
| L25 iPhone | 选中的节点没了、重新连接以后，手选还在不在（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L25 Mac | 选中的节点没了、重新连接以后，手选还在不在（P2；Mac；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| L26 iPhone | 程序自己向别的 DNS 服务器查网址时（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L26 Mac | 程序自己向别的 DNS 服务器查网址时（P2；Mac；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| S01 iPhone | 有没有空组（P0，第一个做） | 没测 | 还没做 | — | 无 |
| S02 iPhone | 订阅里“直连类型”的条目会不会混进组（P0） | 没测 | 还没做 | — | 无 |
| S03 iPhone | IPv6 会不会绕过代理（P0；同 L02） | 没测 | 还没做 | — | 无 |
| S04 iPhone | UDP（P0；`docs/06` 第 28 项；同 J15） | 没测 | 还没做 | — | 无 |
| S05 iPhone | “X·手动”的成员顺序和默认选中（P1） | 没测 | 还没做 | — | 无 |
| S06 iPhone | 故障转移：多久换走、多久换回、刚启动时（P1） | 没测 | 还没做 | — | 无 |
| S07 iPhone | 业务组里能不能选到藏起来的组（P1） | 没测 | 还没做 | — | 无 |
| S08 iPhone | 官方的规则命中结果（P1；用脚本；同 L15） | 没测 | 还没做 | — | 无 |
| S09 iPhone | DNS：哪些网址交给了国内 DNS（P1） | 没测 | 还没做 | — | 无 |
| S10 iPhone | 内存（P2） | 没测 | 还没做 | — | 无 |
| S11 iPhone | 订阅（覆写）对家宽版起不起作用、配置更新以后订阅还在不在（P1） | 没测 | 还没做 | — | 无 |
| S12 iPhone | 网页的 WebRTC 会不会露出真实 IP（P0；同 L20；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| S13 iPhone | 默认“国内直连”的组改选国外以后的 DNS（P1；同 L22；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| S14 iPhone | 一大片地区连不上时，和机场自己的配置对照（P1；同 R02；12-19 复核时加） | 没测 | 还没做 | — | 无 |
| S15 iPhone | 直接连 IP 的连接，Stash 认不认得出网址（P2；做不了就写“没测”；12-19 复核时加） | 没测 | 还没做 | — | 无 |

### Loon 小结

| 编号 | iPhone | Mac | 比较 |
| --- | --- | --- | --- |
| L00 | 知道了 / 通过 | 知道了 / 通过 | 两边一样 |
| L01 | 知道了 / 通过 | 知道了 / 通过 | 两边一样 |
| L02 | 没测 / 没做 | 部分知道 / 证据不足 | 只测了一边 |
| L03 | 没测 / 没做 | 知道了 / 通过 | 只测了一边 |
| L04 | 部分知道 / 证据不足 | 部分知道 / 证据不足 | 暂不能比较 |
| L05 | 没测 / 没做 | 部分知道 / 证据不足 | 只测了一边 |
| L06 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L07 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L08 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L09 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L10 | 部分知道 / 证据不足 | 部分知道 / 证据不足 | 暂不能比较 |
| L11 | 没测 / 没做 | 部分知道 / 证据不足 | 只测了一边 |
| L12 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L13 | 知道了 / 只记录 | 知道了 / 只记录 | 两边一样 |
| L14 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L15 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L16 | 部分知道 / 证据不足 | 部分知道 / 不通过 | 暂不能比较 |
| L17 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L18 | 没测 / 没做 | 部分知道 / 证据不足 | 只测了一边 |
| L19 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L20 | 知道了 / 通过 | 知道了 / 通过 | 均未见国内地址，手机 HTTP 和 STUN 显示一致，Mac 两种协议使用不同地址 |
| L21 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L22 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L23 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L24 | 部分知道 / 证据不足 | 部分知道 / 证据不足 | 暂不能比较 |
| L25 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L26 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |

### Stash 小结

| 编号 | iPhone | 说明 |
| --- | --- | --- |
| S01 | 没做 | 还没做 |
| S02 | 没做 | 还没做 |
| S03 | 没做 | 还没做 |
| S04 | 没做 | 还没做 |
| S05 | 没做 | 还没做 |
| S06 | 没做 | 还没做 |
| S07 | 没做 | 还没做 |
| S08 | 没做 | 还没做 |
| S09 | 没做 | 还没做 |
| S10 | 没做 | 还没做 |
| S11 | 没做 | 还没做 |
| S12 | 没做 | 还没做 |
| S13 | 没做 | 还没做 |
| S14 | 没做 | 还没做 |
| S15 | 没做 | 还没做 |

## 九、交回的代码和修改建议

| 文件 | 用途 | 环境 | 设备改动 | 运行方式 |
| --- | --- | --- | --- | --- |
| [batch.py](../../device-tools/batch.py) | Mac 批次调度 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 batch.py，参数见文件头 |
| [browser_window.py](../../device-tools/browser_window.py) | Mac Loon 指定网页的实测字段，需查询与校验、请求记录、网络测试、连接与策略 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 browser_window.py，参数见文件头 |
| [cases_reader.py](../../device-tools/cases_reader.py) | 仅在本地用 Python 3 标准库读取公开测试集，校验版本、顺序与覆盖值 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 cases_reader.py，参数见文件头 |
| [compare_runs.py](../../device-tools/compare_runs.py) | 离线复算 Loon DNS 问题单中的首批样本，读取脱敏 JSON，无网络或设备权限，不修改输入 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 compare_runs.py，参数见文件头 |
| [config_compare.py](../../device-tools/config_compare.py) | Mac 只读分析 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 config_compare.py，参数见文件头 |
| [diagnose.py](../../device-tools/diagnose.py) | Mac 版 Loon 独立配置归因 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 diagnose.py，参数见文件头 |
| [log_summary.py](../../device-tools/log_summary.py) | Mac 本地只读 Loon 隧道日志和本次已授权订阅缓存，按测试时段统计 DNS 与 L19 三类固定提示 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 log_summary.py，参数见文件头 |
| [loon_snapshot.py](../../device-tools/loon_snapshot.py) | Mac Loon 只读快照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 loon_snapshot.py，参数见文件头 |
| [paired_probe.py](../../device-tools/paired_probe.py) | Mac Loon 独立测试副本中，短时间内用节点测速包夹全新网页请求 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 paired_probe.py，参数见文件头 |
| [settled_rules.py](../../device-tools/settled_rules.py) | Mac Loon 只在 --apply 后连接临时副本，跟踪 L15 和 L18 加载进度，最后自动还原 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 settled_rules.py，参数见文件头 |
| [subscription_summary.py](../../device-tools/subscription_summary.py) | 在 Mac 本机只读已授权的 Loon 家宽版、官方配置和本次订阅缓存 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 subscription_summary.py，参数见文件头 |
| [timeline.py](../../device-tools/timeline.py) | Mac Loon L11、R03、R05 实机时间线 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 timeline.py，参数见文件头 |
| [verify_live.py](../../device-tools/verify_live.py) | Mac 真机复测 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 verify_live.py，参数见文件头 |
| [verify_patch.py](../../device-tools/verify_patch.py) | 在 Mac 或装有 Git 的电脑离线复核 9daa3f9 生成器补丁及公开产物 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 verify_patch.py，参数见文件头 |

**依据 R01、R02 和单变量对照**　建议维护方在生成 Loon 订阅行时先省略 server-dns，并同步修正第 50 行和说明 4.3 的提示。保持全局 DNS、规则、IP 模式和地区选择不动。再做相同四节点和三个 trace，并验证冷启动、刷新、UDP、IPv6 和手机。副作用是节点域名改由默认机制解析，实际使用的解析器和防泄漏表现需复核。

[问题单 L-DNS-01](../../fix/Loon-DNS-issue.md) · [补丁](../../fix/loon-dns-9daa3f9.patch) · [仅含占位符的候选配置](../../fix/loon-jiakuan-9daa3f9-dns-fix.conf) · [正反应用校验](../../results/patch-apply.json) · [生成器自检](../../results/generator-check.json)

本地候选基于 9daa3f9，非正式发布。候选 SHA-256 为 `cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319`。只改 Loon 家宽版的节点 DNS 继承方式，更新第 8、50 行提示。第 51 行去掉订阅末尾的 server-dns。维护方仍须在原项目环境跑全量构建和测试后再发布。10 项专项测试采用系统 YAML 读取器适配公开输入，未安装第三方包。

若已有配置覆盖了服务器 DNS，单独更换订阅地址不会移除这项。请在独立副本中将对应订阅的“服务器 DNS”留空并重新连接，对照同一节点的新请求。仅在订阅没有提供设置时沿用客户端下一层配置。已指定专用解析器但它失效的情况仍可能连接失败。

