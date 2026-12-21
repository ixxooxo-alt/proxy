# 家宽版真机验收报告（2026.12.19-1，提交 9daa3f9）

**分阶段验收进行中。前九节为 08:56 基线，手机续测及状态更正见第十节起。**

验收说明固定于 87bfb04。原版、机场对照与本地诊断副本分开记录。编号未分配处保留空位，未采样不推定通过。

## 一、严重问题

**Loon 家宽原版在本次服务商的节点上大面积无法连接。Mac 五轮原参数网页 0/15，单独删除订阅级 server-dns 后 15/15。用改完的生成器重做三轮，新文件节点 12/12、网页 9/9，单独加回旧参数为 0/12 和 0/9。iPhone 同一条新加坡 12 家宽也能随该设置失败并恢复。**

截至本记录，已核对的家宽版样本未见国外网站走 DIRECT 或 loc=CN。L26 另发现应用自行把外国网址发给国内 DNS 可直连，用户访问的域名可能暴露。三次浏览器 WebRTC 样本均未见国内运营商公网地址。未覆盖项目仍按未测处理。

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
| C06 | 手机蜂窝网有 IPv6 时，国外的 IPv6 连接绕过代理直连 | 没问题 | 中国移动 5G（运营商由用户提供）。Loon 的 Safari 字面量 #235 及 IPv6 网站 #245、#298 均走香港 01，trace 为 HK。Mac 的系统路由缺失。尚未核实 Stash 和非浏览器路径。 |
| C07 | FlClash App 的设置（覆写 DNS、追加系统 DNS）把国外网址交给了国内 DNS | 没测 | 本轮不测这个客户端 |
| C08 | Loon、Stash：Claude 等规则里写了的网址也先问了国内 DNS | 没测 | 手机和 Mac 标准测试均出现国内解析器，被测网站自身是未列入域名规则的检测站。Claude 的分流按域名命中，但仅凭命中和零 DNS 计时无法还原上游。 |
| C09 | 编号保留 | 没测 | 原说明未定义 |
| C10 | Loon（还有 Stash）不认“故障转移组里放选择组”，你点的节点不起作用（2026-12-19：Loon 认；要看的是改选以后多久生效，第 0.10 节第 1 条、R03） | 有问题 | Mac 和 iPhone 都能识别手动组，刚发生故障时上下两层状态会暂时不一致。手机 #1149 前后 04 为 66、63 ms，新请求走 01，上层显示手动 Failed。 |
| C11 | 你点的节点挂了，没有在同地区按档换，或者跨了地区 | 有问题 | 手机第三轮占位后连续七个取样点零字节，至第 185 秒仍未接管，第 221 秒首次看到香港 01。命中 J09 超过两分钟不通过条件。没有见到跨区或直连。 |
| C12 | 节点恢复以后很久都不换回来 | 有问题 | 手机香港自然回切有等待。Mac 香港及新增四地均实测目标节点能用但重选后仍走 01。日本、韩国、美国、新加坡各测一次实际承载的父组后，8 个新连接全部恢复。仍未证明能防止复发。 |
| C13 | 刚启动时你点的节点被跳过，多久回来 | 没问题 | iPhone 退掉前台应用再连，首个取样 #222 是 04，6 分钟 13 次均香港。Mac 隧道重连保留前台程序，带编号的 13 次均为香港 04。未证明每一次启动都不会跳。 |
| C14 | Claude 换到了新加坡的普通节点或别的地区；Claude 组里还有“国外默认”（2026.12.19-1 起不该有） | 有问题 | 两个客户端均只有六项。新连接手机 6/6、Mac 12/12 符合所选地区和档次。手机三组对照证实新标签仍可复用旧出口，无法保证点选后所有页面立即切区。 |
| C15 | 某地区没有家宽节点（或整个连不上）时，Claude 没有连不上，而是走了别处 | 没测 | 还没做 |
| C16 | OpenAI 走了香港；PayPal 走了美国普通节点 | 没问题 | iPhone #104、Mac #480136 均经台湾 01。PayPal iPhone #900、Mac #480363 均经美国 10 家宽。OpenAI 的地理字段 TW 与接入机房 HKG 不矛盾。 |
| C17 | 很久没用的地区，第一次切过去时要等多久、会不会失败很多次 | 没问题 | 两端均未主动使用韩国至少 15 分钟后再选韩国，手机 13 次页面观察，Mac 13 个新请求均为 KR，末级见韩国 01 家宽。不能排除背景测速。 |
| C18 | Stash 导入后默认选中占位，地区组连不上 | 没测 | 还没做 |
| C19 | 名字说不清的节点、“剩余流量”这类提示行被自动用上或混进组里 | 没问题 | Mac 将 3 个歧义样本放进相应的手动组占位之后。流量和到期提示在指定 24 组中全部排除。所测自动组无歧义样本。范围只限已查组。 |
| C20 | 节点分档认错（例如家宽节点进了普通档） | 没问题 | Mac 的 13 个本地样本与指引 24 组表逐一相符。同段内先出现订阅成员，再出现本地样本。 |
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
| C50 | 国内网站没直连，或者比平时用的配置慢 | 没测 | Mac 附录 C 四个国内网址均直连。已记录首字节用时，尚未用原版作三轮可比的浏览器计时。 |
| C51 | 某个服务进错了组 | 没问题 | Mac 实际匿名首页请求 29 项均命中预期。包含按表经国内直连的 Apple 和拒绝访问的广告域。 |
| C52 | Claude 的付款、客服（Stripe 等）没走 Claude 组 | 没问题 | Mac #480148 的 js.stripe.com 进入 Claude 并用新加坡 12 家宽。只访问公开根域，未执行真实支付或客服操作。 |
| C53 | 广告没拦住 | 没问题 | Mac #480478 命中广告拦截组，末级 REJECT，未收到网页。 |
| C54 | 家里的局域网设备（路由器后台、NAS）打不开 | 没问题 | iPhone 看见登录页，Mac HTTP 200 含登录标志。两端未登录，按同一地址筛选未见代理连接。只测用户提供的一处。 |
| C55 | 每 5 分钟测一次，耗电、耗流量太多 | 没测 | 还没做 |
| C56 | 网页用 WebRTC 拿到使用者真实的公网 IP（12-19 复核时加） | 没问题 | 三个无痕浏览器样本均无本地地址、未见国内公网地址。手机 Safari 显示一致，Mac 双浏览器的 HTTP 与 STUN 出口不同但均为香港。Stash 尚待测。 |
| C57 | 浏览器开了“安全 DNS”、程序直接连 IP 时，认不出网址，OpenAI 走了香港（12-19 复核时加） | 没问题 | Mac 三轮指定地址 curl、Chrome 的 Cloudflare、关、系统默认均为 TW。Loon 记录没有误走香港。Stash 仍待测。 |
| C58 | 默认“国内直连”的组改选国外以后，网址仍交给国内 DNS（12-19 复核时加） | 没测 | Apple AI 和 Bilibili 变更后，四个域名规则均不需要解析预判。手机和 Mac 真实访问分别到美国 01 和台湾 01。未得到逐个域名的 DNS 出站记录。 |
| C59 | 家宽版太大，iPhone 上内存超限、经常掉线（12-19 复核时加） | 没测 | 短时样本未覆盖内存峰值和长时间掉线。 |
| C60 | 程序自己向国内 DNS 服务器查国外网址，Loon 不接管（12-19 复核时加） | 有问题 | 判定国内 DNS 接收到了主动发出的国外域名查询。修复副本 #456654、#456664 均 DIRECT 并有 A 回答。访问国外网页本身仍经代理。 |
| C61 | 同一个节点，机场自己的配置里通、家宽版里不通（12-19 复核时加） | 有问题 | Mac 同名 13 条节点机场版两轮均通，家宽版全部失败。另有同节点 Claude 实际请求对照，见 R02。 |
| C62 | 点过的节点没了、断开重连以后，手选丢了（12-19 复核时加） | 有问题 | 已删除样本仍被手动组记为选中。上层组改选 01，故障转移子组未报告所选值。重选 04 并断开重连后手选未丢，和上层组不一致。 |

## 三之二、逐项结果

| 编号 | App 与设备 | 结论 | 看到的 | 证据 |
| --- | --- | --- | --- | --- |
| L00 | Loon iPhone | 通过 | 3.5.4 (1028) 接受导入。首次连接才出现 CA 证书提示。 | L00-Loon-iPhone-1.png 至 -20.png、R01-Loon-iPhone-6.png |
| L00 | Loon Mac | 通过 | 0.6.0 alpha (1030) 接受导入。官方校验 valid 为 true，识别 12 个段落。 | L00-Loon-Mac-1.png、baseline.md、profile section list |
| L01 | Loon iPhone | 通过 | 香港·故障转移和新加坡家宽展开后是手动组、真实成员与占位。空档未显示为 DIRECT。 | L01-Loon-iPhone-1.png 至 -5.png |
| L01 | Loon Mac | 通过 | 79 组逐项取成员。仅国内直连和广告拦截含 DIRECT。CLI 保留筛选名，测速未见空档变成可用节点。 | snapshot-224642.json、bench-224625.json |
| L02 | Loon iPhone | 通过 | 手机断开 Wi-Fi 后显示 5G。关代理时指定站超时，备用站 IPv6 项成功。开启本机测试配置后，Safari 访问指定的 IPv6 字面量，返回 HK / HKG，地址族为 IPv6，#235 走香港 01。仅 AAAA 的 Google 页面也打开，#245 经 Google → 香港 01。 | L02-Loon-iPhone-1.png 至 -8.png、J21-Loon-iPhone-1.png 至 -8.png、L02-control-types.json |
| L02 | Loon Mac | 证据不足 | 家宽修复副本的 IP 栈界面显示「仅 IPv4」「TUN IPv6 配置 关闭」。原版实测全局 IPv6 存在，强制 IPv6 连接退出码 7，无 HTTP 应答。DNS 修复版和日常配置两次本地查询都显示无默认 IPv6 路由和目标路由。 | L02-225543.json、L02-route-*.json、L02-Loon-Mac-1.png 和 -2.png |
| L03 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L03 | Loon Mac | 通过 | 系统代理关，无代理环境变量。#441931 已进入香港 01 但未建连。修复版 #447925 经 FINAL → 国外默认 → 香港 → 香港·手动 → 香港 01，HK。百度 #447915 为 DIRECT 200。 | L03-225553.json、browser-candidate-20261219-234656.json |
| L04 | Loon iPhone | 证据不足 | Safari 无痕三次刷新再补一次，读到的协议均为 HTTP/2，一次截图仅抓到标题。#1306 为 FINAL → 国外默认 → 香港 01，CONNECT。Claude 未登录首页 #1341 是 Claude → 新加坡 12 家宽，CONNECT。两个网址分别按 UDP 过滤均为空。此前 Chrome 也只见 HTTP/2、#668。 | J15-Loon-iPhone-1.png 至 -7.png、L04-Loon-iPhone-1.png 至 -5.png |
| L04 | Loon Mac | 证据不足 | 原参数的 3 个 UDP 探测均失败。修复版香港 01、台湾 08 家宽成功，新加坡 12 家宽失败。Chrome QUIC 页面首次与重复刷新后都显示 HTTP/2。#448424、#448600、#448817 均为 FINAL 香港 01，未见该域名 UDP。Google STUN 另有 4 条 UDP。 | local-test-233533-candidate.json、local-test-233739-matched.json、browser-candidate-20261219-234656.json |
| L05 | Loon iPhone | 证据不足 | 本项指定 Mac。手机交叉样本为已观察的 Claude 请求，缺少逐域 DNS 上游记录。 | R02-Loon-iPhone-4.png 至 -15.png |
| L05 | Loon Mac | 证据不足 | 8 个网址均用 Chrome 无痕请求。Claude 两项、ChatGPT、Google、GitHub 直接按域名匹配，维基百科、DNSLeakTest 和百度需要 DNS。实际策略分别为新加坡 12、台湾 01、香港 01 及百度直连，未从 dnsTime 反推具体解析器。 | browser-candidate-20261219-234656.json |
| L06 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L06 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L07 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L07 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L08 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L08 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L09 | Loon iPhone | 没做 | 原指引未给这个编号分配题目 | — |
| L09 | Loon Mac | 没做 | 原指引未给这个编号分配题目 | — |
| L10 | Loon iPhone | 只记录 | 逐一抽查国外默认、Claude、香港·手动、香港·故障转移、香港。Claude 六项无国外默认。香港上层显示手动组，下面有香港 01、02 等备选，重启前后香港·手动都能用 04。 | L01、L10、R06、J08、R03 手机截图 |
| L10 | Loon Mac | 证据不足 | 取得 79 组。CLI 返回原始筛选标签，隐式选择可能为 null，不可解释成空组。 | snapshot-224642.json |
| L11 | Loon iPhone | 证据不足 | 正常改选即用 04。故障后手选 04 不变，约第 10 秒 #816 和第 44 秒 #836 走 01，第 82 秒 #870 走 04。另一次 #1149 走 01，单测 04 为 66 和 63 ms。上层仍显示手动 Failed，重测香港后约 18 秒 #1268 走 04。 | R03-Loon-iPhone-17.png 至 -50.png、问题单 L-HK-02 |
| L11 | Loon Mac | 只记录 | 两次模拟故障后约 15 秒内均观测到上层改选 01。第一次重选 04 后第 270 秒仍走 01，第 285 秒上层选回手动组，第 300 秒 #453175 走 04。另两次对实际的香港组主动测速约 9 至 12 秒即恢复。未测出两个超时参数谁优先。 另有日本 08、韩国 03、美国 10、新加坡 04 全部在重选后单测成功仍走 01，测各父组后连续两次新连接均恢复。 | timeline-20261219-235435.json、paired-04-*.json、verify-recheck-20261220-000347.json、regional-recheck-20261220-085245.json |
| L12 | Loon iPhone | 证据不足 | 点占位单独测速后约 1.13 秒第一帧可见 Failed，之前也为 Failed，无法精确计时。实际 #509 走占位，记录 20.71 秒，双向零字节。 | L12-Loon-iPhone-1.png 与 -2.png、R03-Loon-iPhone-13.png |
| L12 | Loon Mac | 只记录 | 占位在原参数对照 0.039 秒、修复版 0.042 秒失败。香港 01 对照 0.146 秒失败，修复版 0.607 秒成功。为 CLI 调用耗时，不代表真实网页等待。 | local-test-233739-matched.json 与 local-test-233533-candidate.json |
| L13 | Loon iPhone | 只记录 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 |
| L13 | Loon Mac | 只记录 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 |
| L14 | Loon iPhone | 没做 | 指引的 13 条回环节点操作指定 Mac，授权也仅限该端。手机未增加假节点。 | L14 Mac |
| L14 | Loon Mac | 通过 | 13 个样本在指定 24 组、456 个成员位置的归组全部符合表格。英文 Starlink 和“住宅”归普通，繁体星鏈归星链，“家宽 蜂窝”归蜂窝。真实订阅成员排在同段本地样本前。 | L14-gui-full.json，L14-comparison.json，node-cases-20261220-010453.json |
| L15 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L15 | Loon Mac | 只记录 | 官方四次逐条查询。两份无超时样本中，旧参数 44 条 needs_dns，修复版 42 条，差异为 #254、#255。两个重复轮次各有一次 rule_match_timeout，保留原记录。 | compare-runs.json 和 4 份 loon-snapshot 文件 |
| L16 | Loon iPhone | 证据不足 | 用户通过浏览器另加 MESL，174 个节点。原订阅1仍 0 个，尚未重刷。 | R01-Loon-iPhone-5.png |
| L16 | Loon Mac | 不通过 | 机场版更新后，切回家宽版可见 174 个。家宽版再次刷新报 TLS 错误，仍保有 174 个，未见选择丢失。 | J17-Loon-Mac-1.png 至 -3.png |
| L17 | Loon iPhone | 证据不足 | 手机保持锁屏，通过镜像在约 16 分半前后看仪表，两个端点上下行瞬时均为 0.0 B/s，没有可读的累计值。 | L17-Loon-iPhone-1.png 和 -2.png |
| L17 | Loon Mac | 只记录 | 00:44:15 至 01:00:36，流量统计 7.32 → [容量已隐去]，直连 474.78 → 479.55 MB，代理 6.86 → [容量已隐去]。精确取 00:44:20 到 00:59:20 的 gstatic.com 记录为 0 条。只读取界面，其他联网进程和本次对话仍在运行。 | idle-20261220-004303.json、L17-observation.md |
| L18 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L18 | Loon Mac | 证据不足 | 早期官方接口按名查广告列表为 376 或 0，域名列表为 0。后续界面显示 37,692 条域名。00:09:34 另一独立副本同一批 CLI 查询分别为 376、37,692，均已启用。 | L18-20261220-000934.json、4 份快照、Mac 规则面板现场读数 |
| L19 | Loon iPhone | 没做 | 还没做 | — |
| L19 | Loon Mac | 只记录 | 隧道日志在 23:00 至 23:54:35 未见 Can not find policy。另有 92 条 Policy match failed. Use global first node 提示，均指向香港 01。无业务关联证据，不能断言 Apple AI 或 Apple Push 用了 01。 | log-window.json |
| L20 | Loon iPhone | 通过 | Safari 无痕，Claude 新加坡家宽、国外默认香港。BrowserLeaks 显示 No Leak，远端与 WebRTC 结果均为香港且显示一致，本地栏为空。#811 FINAL 香港 01，#822 Google 的 STUN 香港 01，上下行 20 B / 44 B。 | L20-Loon-iPhone-1.png 至 -3.png |
| L20 | Loon Mac | 通过 | 修复版 Chrome 无痕和 Safari 无痕均显示网页香港 IPv4、WebRTC 香港 IPv6，地址不同，无本地地址。运营商未显示。四个 STUN 记录均为 Google → 国外默认 → 香港 → 香港·手动 → 香港 01。 | L20-Loon-Mac-1.png、-2.png 和 browser-candidate-20261219-234656.json |
| L21 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L21 | Loon Mac | 通过 | Mac 强制给定地址的三次 curl 均 TW。Chrome 无痕依次选 Cloudflare、关闭、恢复系统默认都显示 TW。Cloudflare 时间段 #488277、恢复后 #488923 走台湾 01。关闭首轮没有新增编号。约 5 分钟后再关闭一轮，#490170、#490331、#490356、#490404、#490405 均命中 DOMAIN-SUFFIX,chatgpt.com,OpenAI → 台湾·无港 → 台湾 01。CLI 的 host 字段不回显明文，按域名过滤和规则键可核对。 | dns-checks-*.json、Mac-web-detail.json、web-session-20261220-023940.json |
| L22 | Loon iPhone | 证据不足 | 手机额外对照。Apple AI 改美国，无痕访问 smoot.apple.com，#376、#378、#381 命中 Apple AI → 美国 01，#381 下载 0，未证实网页可用。Bilibili 港澳台改台湾，初次根页面跳到 m.bilibili.com，#808 命中国内后缀 DIRECT。用初始域名的 robots.txt 复测，#1039 命中精确域名规则 → Bilibili 港澳台 → 台湾 01，下载 6.80 KB。两项均已恢复国内直连。 | L22-Loon-iPhone-1.png 至 -11.png，图 8 为第二轮的精确域名记录，图 9 为首轮跳转记录。 |
| L22 | Loon Mac | 只记录 | 默认国内直连的两组改为美国、台湾后，guzzoni、smoot、mask、api.bilibili 四个目标依次按 DOMAIN、DOMAIN-SUFFIX、DOMAIN-SUFFIX、DOMAIN 匹配，均不需要 DNS 预判。smoot 无痕请求均走美国 01，Chrome 报 ERR_CONNECTION_CLOSED。Bilibili #489290 走台湾 01。三轮对照两个可解析的 Apple 域名在默认和美国组均可握手并收到 404，原测试名六次全部失败。已复核恢复。 | web-session-20261220-023940.json、Mac-web-detail.json、L22-apple-dns.json、apple-pair-*.json |
| L23 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L23 | Loon Mac | 只记录 | 界面「查询回落」已开，说明为加密查询失败后使用 DNS over UDP 重试。「包含系统 DNS 地址」关。按指引计时的 9 次查询均报阿里 DoH，real 为 0.03 至 0.44 秒，另外的对照也出现过腾讯 DoH。 | dns-wall-20261220-025511.json、L23-Loon-Mac-1.png、L23-during-timeline.json |
| L24 | Loon iPhone | 证据不足 | 有连续运行约 15 分钟的仪表样本，未取到当前内存值。 | L24-Loon-iPhone-1.png |
| L24 | Loon Mac | 只记录 | 00:43:03 至 01:00:51 的观测中，36 次约半分钟间隔取样，VPN 全部在线，App 均运行，status 无内存字段。采样间隙的短暂掉线不能排除。 | idle-20261220-004303.json |
| L25 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L25 | Loon Mac | 只记录 | 删除并重载后，节点清单已无测试项，香港·手动的 selected 仍为已删名，3 秒后仍然如此。香港·故障转移未给出选择，香港上层选了 01。手选真实 04，断开 5 秒再连，10 秒后手动仍是 04，上层仍报 01。 | node-cases-20261220-010453.json、L14-cleanup.json、L14-reload*.json |
| L26 | Loon iPhone | 没做 | 指引指定 Mac | — |
| L26 | Loon Mac | 不通过 | 修复副本和通配劫持副本，国内两项外部 DNS 均有 DIRECT 并收到真实类型的 A 答案。Google、Quad9 经香港。加拒绝规则的两轮中四项外问共 8 次全被拒绝，夹在中间的还原轮国内两项又直连。 | dns-checks-20261220-000939.json、-001046.json、-001140.json |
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
| R03 改选以后多久生效（问题 1） | Loon iPhone | 只记录 | 正常 #472 即用 04。故障后恢复第 10 和 44 秒走 01，第 82 秒走 04。独立重复 #1149 前后 04 均可用，上层香港仍指向 01，重测上层约 18 秒后 #1268 用 04。 | 问题单 L-HK-02 手机同屏复测、单节点与上层对照 |
| R03 改选以后多久生效（问题 1） | Loon Mac | 只记录 | 等一分钟选 04 的新请求立即走 04。刚发生故障后，手选 04 能用仍走 01。自然恢复在第 270–285 秒间观察到。测香港·故障转移后 #453602 仍为 01，测香港后 #453788 为 04。另一轮独立复现 #454363 为 01、#454558 为 04。 | 问题单 L-HK-02 及独立复测 |
| R04 改选以后旧连接（问题 3） | Loon iPhone | 只记录 | 同一 Chrome 无痕标签，#207 新加坡 12 / SG。切日本后刷新，仍 #207 / SG。关闭该标签，标签数减一，再从图标开新无痕标签访问同一网址，仍 #207 / SG。时间行每次变化，下载 6.15 → 6.62 → 7.10 KB，上传 1.99 → 2.04 → 2.10 KB。 额外只重连隧道，再刷新原标签即为 #225，日本 08，JP/NRT。已恢复新加坡家宽。 | R04-Loon-iPhone-1.png 至 -12.png |
| R04 改选以后旧连接（问题 3） | Loon Mac | 只记录 | 无痕页 #488006 为新加坡 12 家宽 / SG。02:40:21 改选日本，原标签 02:40:28 刷新仍 SG，关闭该标签、再开新标签 02:40:56 仍 SG，期间未见第二个 Claude 编号。02:41:07 独立请求 #488125 已走日本 08 家宽 / JP，02:41:12 Chrome 仍为 SG。时间行有变化。官方接口没有传输字节字段。恢复后 #488162 为 SG。 | web-session-20261220-023940.json、r04-fresh-20261220-024108.json、r04-fresh-20261220-024128.json |
| R05 两个 trace 页的出口是不是同一个（问题 5） | Loon iPhone | 只记录 | 国外默认选香港，Claude 选新加坡家宽。手动 01 时 Claude #181 新加坡 12 家宽 SG/SIN，Cloudflare #223 香港 01 HK/HKG。手动 04 时分别是 #161 新加坡 12 家宽 SG/SIN、#266 香港 04 HK/HKG。两轮均在内存比较，地址均不同。 | R05-Loon-iPhone-1.png、-3.png 至 -12.png |
| R05 两个 trace 页的出口是不是同一个（问题 5） | Loon Mac | 只记录 | 分别将国外默认的香港手动节点选为 01 和 04。两轮 Claude 为 SG/SIN，Cloudflare 为 HK/HKG，地址均不同。 | timeline-20261219-235435.json 内 R05-01、R05-04 |
| R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1） | Loon iPhone | 只记录 | Claude 列表只有五地家宽和其他地区故障转移。六项均获得符合选项的独立新连接，分别为 #658、#1121、#1210、#55、#57、#206。三次证实同一编号流量继续增加，改选后新开无痕标签仍沿用上次出口。美国另有两次显示 JP，缺请求号，不归因。没有全区均不可用的选项。已恢复新加坡家宽。 | R06-Loon-iPhone-1.png 至 -35.png 和 R06-connections.md |
| R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1） | Loon Mac | 只记录 | 用新进程无凭据访问六项，每项两次。12 次均与选项相符。新加坡 12、台湾 05、日本 08、美国 10、韩国 01 家宽及菲律宾 01。 | regions-20261220-002332.json、local-test-002212-candidate.json |
| R07 CA 证书提示（问题 6；先问使用者） | Loon iPhone | 通过 | 手机同一份家宽版不切配置。MitM 开启时有 CA 报错，关闭后断开再连接未弹窗，重新开启再重连又弹出。脚本与复写一直开着，三个开关都已回到原状，未安装或信任证书。 | R07-Loon-iPhone-1.png 至 -5.png |
| R07 CA 证书提示（问题 6；先问使用者） | Loon Mac | 只记录 | 断开重连测试期间 Mac 同样弹出 CA 生成或解析错误。已关闭提示框，没有安装证书，Mac 不自行开启 MITM 或更改该模块。 | 01:41 Mac Loon 警告，手机的开关对照见 R07 iPhone |
| R08 第一轮没做完的 | Loon iPhone | 证据不足 | J21 的 5G Safari 数据已补，已确认 Wi-Fi 恢复。J15 仅见 HTTP/2 和经代理的 STUN。J17 按要求等用户开通，J23 需另确认重填风险。 | L02、L04、J21-Loon-iPhone-9.png |
| R08 第一轮没做完的 | Loon Mac | 证据不足 | J15 有 UDP 经代理的样本，拒绝分支待核。开通期间 J17 测试配置刷新曾报 TLS 错误、原 174 项仍在。J21 为手机专用。 | L04、L16 |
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
| J08 点一个节点马上生效，重启后还在 | Loon iPhone | 通过 | 主动从切换器划掉 Loon 并重新打开。重开前上层为香港·手动 → 香港 04，重开后香港·手动仍为香港 04。前后无痕新请求 #2037、#2105 末级均为香港 04，两次 loc=HK。此轮未主动断开独立的 VPN，完全断开另看 J12。 | J08-Loon-iPhone-1.png 至 -8.png |
| J08 点一个节点马上生效，重启后还在 | Loon Mac | 通过 | 稳定时先确认 04 可用，随后 #451556、#451561、#451594 全走 04。刚故障的场景另列 R03。 | timeline-20261219-235435.json |
| J08 点一个节点马上生效，重启后还在 | Stash iPhone | 没做 | 还没做 | — |
| J09 模拟“你点的节点挂了”：点选占位 | Loon iPhone | 不通过 | 第三轮选占位后第 10、39、66、93、121、149、185 秒新记录都走占位，双向零字节。超过 2 分钟仍未换到可用节点。第 221 秒才观察到香港 01。未观察到跨区。 | R03-Loon-iPhone-28.png 至 -50.png、问题单 L-HK-02 |
| J09 模拟“你点的节点挂了”：点选占位 | Loon Mac | 通过 | 同样步骤各两轮。300 秒设置下故障后 17.01、16.17 秒首次见 01，重选后 210.80、210.23 秒首次见手动 04。只将香港父组改成 60 秒后，备用分别为 16.37、16.55 秒，回到 04 分别为 30.42、30.59 秒。每轮独立连接，前两次模拟请求失败，其后 14/14 走香港。间隔改动缩短回到原首选的等待，未改善初次故障时的失败。 | failover-tables.md，4 份 failover-hk-*.json |
| J09 模拟“你点的节点挂了”：点选占位 | Stash iPhone | 没做 | 还没做 | — |
| J10 Claude 用的家宽组 | Loon iPhone | 只记录 | 首轮 #161 为新加坡 12 家宽，SG。该手动组只有一条真节点，无法指定第二条。重连隧道清掉旧连接后选占位，第 4.8 秒至 124.8 秒每 8 秒刷新一次。16 次均 SG/SIN，时间行逐次变化。在当前日志中只见 #259 新加坡 12 家宽，故只算一条有效连接。重选 12 已复核，同名末级无法证明手动子组何时接回，无全空地区。 另外 Safari 未登录首页 #1341 为 Claude → 新加坡 12 家宽，下载 186.93 KB。 | J10-Loon-iPhone-1.png 至 -22.png、R05-Loon-iPhone-7.png 至 -12.png、J10-phone.md、J15-Loon-iPhone-7.png |
| J10 Claude 用的家宽组 | Loon Mac | 只记录 | 新加坡只有一个真实家宽成员，无法按 b 改选第二条。两次标准间隔，改占位后 8.22、32.47 秒首次成功。第一次只查到相同末级，第二次重选后约 240.34 秒才见手动子组接回。仅新加坡家宽上层改为 60 秒的两轮，备用首次出现在 8.29、0.52 秒，手动组在 60.53、90.82 秒首见。全部成功请求均 SG、末级新加坡 12 家宽。区间受 30 秒取样影响，不保证 60 秒内恢复。 | failover-tables.md，4 份 failover-sg-*.json |
| J10 Claude 用的家宽组 | Stash iPhone | 没做 | 还没做 | — |
| J11 OpenAI 和 PayPal | Loon iPhone | 通过 | OpenAI 为台湾·无港。无痕网页两次均为 TW / HKG，首轮未在日志找到编号。重连后 #104 命中 OpenAI → 台湾 01。HKG 是服务机房标识，不能等同出口。PayPal 匿名首页 #900 命中 PayPal → 美国 10 家宽。 | J11-Loon-iPhone-1.png 至 -6.png |
| J11 OpenAI 和 PayPal | Loon Mac | 通过 | 独立新连接 #480136 走 OpenAI、台湾·无港、台湾 01，loc=TW。PayPal 未登录首页 #480363 走美国 10 家宽。 | sites-20261220-020341.json |
| J11 OpenAI 和 PayPal | Stash iPhone | 没做 | 还没做 | — |
| J12 刚启动时（已知情况 1） | Loon iPhone | 只记录 | 关闭隧道，划掉 Loon，超过 10 秒后重新打开连接。首个刷新指令在 9.3 秒发出。约 6 分钟的 13 次响应均为 HK。#222 为 04，至 269.9 秒累计下载达 13.70 KB。最后三次过滤无行。第 425 秒新标签 #593 仍为 04。 | J12-phone-first.md 和 J12-phone-first.json、手机 J12 截图 1–27 |
| J12 刚启动时（已知情况 1） | Loon Mac | 只记录 | 隧道重启对照。前测 #486116 为香港 04，断开约 10 秒再启动，启动命令返回后约 1.71 秒首个 #486264 已走手动 04，此后每 30 秒一次，至第 360 秒 #487639 共 13/13 均为 HK 且手动 04。保留了 Mac 的图形程序，不等同于完全退出后冷启动。 | boot-20261220-023138.json、failover-tables.md |
| J12 刚启动时（已知情况 1） | Stash iPhone | 没做 | 还没做 | — |
| J13 分流抽查 | Loon Mac | 通过 | 附录 C 的 29 个根域逐一发起匿名 GET，逐条核对实际组与规则，全部符合要求。包含 Apple 按表 直连，广告拦截为 REJECT。页面状态不作分流判定。 | site-table.md、sites-20261220-020341.json |
| J13 分流抽查 | Stash iPhone | 没做 | 还没做 | — |
| J14 国内网站直连、不变慢 | Loon Mac | 只记录 | 百度、Bilibili、知乎、京东四个站均 DIRECT。单次首字节时间列于对照表，尚未以浏览器完整计时比较速度。 | site-table.md |
| J14 国内网站直连、不变慢 | Stash iPhone | 没做 | 还没做 | — |
| J15 UDP（QUIC）不直连 | Loon iPhone | 未取样 | Safari 无痕三次刷新再补一次，读到的协议均为 HTTP/2，一次截图仅抓到标题。#1306 为 FINAL → 国外默认 → 香港 01，CONNECT。Claude 未登录首页 #1341 是 Claude → 新加坡 12 家宽，CONNECT。两个网址分别按 UDP 过滤均为空。此前 Chrome 也只见 HTTP/2、#668。 | J15-Loon-iPhone-1.png 至 -7.png、L04-Loon-iPhone-1.png 至 -5.png |
| J15 UDP（QUIC）不直连 | Loon Mac | 证据不足 | Chrome 私密窗口刷新后仍显示 HTTP/2。香港 01 可转发 Google STUN，未得到 QUIC 拒绝样本。 | browser-candidate-20261219-234656.json |
| J15 UDP（QUIC）不直连 | Stash iPhone | 没做 | 还没做 | — |
| J16 DNS | Loon iPhone | 只记录 | Safari 无痕 Standard test 一轮 6 次，列出 4 个解析器。第 1、2、3 行均为 China Unicom Guangdong IP network / China，第 4 行为 Alibaba / Hong Kong, Hong Kong。网站请求 #1463 经国外默认 → 香港 01。无法由此还原 Claude 域名的实际 DNS 去向。 | J16-Loon-iPhone-1.png 至 -3.png |
| J16 DNS | Loon Mac | 只记录 | 无痕 Standard test 共五行，依次为 China Unicom / Beijing, China；Cloudflare / Hong Kong, Hong Kong 两行；China Unicom Guangdong IP network / China；Alibaba / Hong Kong, Hong Kong。检测站 #489611、#489636、#489640 均经国外默认 → 香港 01。本轮 Chrome 安全 DNS 已回到开、服务商为系统默认。 | Mac-web-detail.json、web-session-20261220-023940.json、第四节人工抄录 |
| J16 DNS | Stash iPhone | 没做 | 还没做 | — |
| J17 订阅更新以后 | Loon iPhone | 没做 | 还没做 | — |
| J17 订阅更新以后 | Loon Mac | 不通过 | 在有效期内测试版刷新提示 TLS 错误，节点数保持 174。 | J17-Loon-Mac-2.png |
| J17 订阅更新以后 | Stash iPhone | 没做 | 还没做 | — |
| J18 FlClash：占多少内存、启动要多久 | Stash iPhone | 没做 | 仅 FlClash，本轮不做 | — |
| J19 FlClash：同一个 UDP 会话先发国内、再发国外（只在电脑上做） | Stash iPhone | 没做 | 仅 FlClash，本轮不做 | — |
| J20 长时间用（可选） | Stash iPhone | 没做 | 还没做 | — |
| J21 手机蜂窝网下的 IPv6 | Loon iPhone | 通过 | 指引站关代理时超时，开启后测得 10/10，IPv6 子域 #298 走香港 01。另做备用站同站对照，关代理时 100/100，开启后 93/100，IPv6 子域 #227 走香港 01。两套量表不可相减。 | J21-Loon-iPhone-1.png 至 -8.png、L02-Loon-iPhone-3.png |
| J21 手机蜂窝网下的 IPv6 | Loon Mac | 没做 | 还没做 | — |
| J21 手机蜂窝网下的 IPv6 | Stash iPhone | 没做 | 还没做 | — |
| J22 切到很久没用的地区 | Loon iPhone | 通过 | 韩国普通组此前 15 分钟以上没有主动选用。切换前是香港，第 4.93 秒按下回车，第 6.76 秒已见 KR / ICN。约 62 秒 13 次有响应，失败 0 次，刷新间隔首段约 6.9 秒，其余约 5 秒。#504 为 FINAL、国外默认、韩国 01 家宽。仅代表本次观察，不排除后台测速，时间包括操作镜像。已切回香港 01。 | J22-Loon-iPhone-1.png 至 -17.png |
| J22 切到很久没用的地区 | Loon Mac | 通过 | 未主动使用韩国 15 分钟后改选，13 个新连接均为 KR，韩国 01 家宽，首个请求用时 0.439 秒，之后已复原。 | cost-20261220-083224.json，#494307 至 #494453 |
| J22 切到很久没用的地区 | Stash iPhone | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Loon iPhone | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Loon Mac | 没做 | 还没做 | — |
| J23 配置从网址更新以后，订阅还在不在 | Stash iPhone | 没做 | 还没做 | — |
| J24 家里的局域网 | Loon iPhone | 通过 | 开着家宽版，Safari 无痕看见指定路由器的登录页，未输入凭证，按该地址过滤当前请求列表为空。测完关闭本次使用的标签。 | J24-Loon-iPhone-1.png，未截图记录筛选词以免留存本地地址 |
| J24 家里的局域网 | Loon Mac | 通过 | 用户指定的私网路由器根页面 HTTP 200，返回 HTML 及登录标志，同一窗口未见此目标的代理记录。未提交凭据。 | sites-20261220-020341.json 最后一项 |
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

- iPhone　正常 #472 即用 04。故障后恢复第 10 和 44 秒走 01，第 82 秒走 04。独立重复 #1149 前后 04 均可用，上层香港仍指向 01，重测上层约 18 秒后 #1268 用 04。 问题单 L-HK-02 手机同屏复测、单节点与上层对照
- Mac　等一分钟选 04 的新请求立即走 04。刚发生故障后，手选 04 能用仍走 01。自然恢复在第 270–285 秒间观察到。测香港·故障转移后 #453602 仍为 01，测香港后 #453788 为 04。另一轮独立复现 #454363 为 01、#454558 为 04。 问题单 L-HK-02 及独立复测

**R04 改选以后旧连接（问题 3）**

- iPhone　同一 Chrome 无痕标签，#207 新加坡 12 / SG。切日本后刷新，仍 #207 / SG。关闭该标签，标签数减一，再从图标开新无痕标签访问同一网址，仍 #207 / SG。时间行每次变化，下载 6.15 → 6.62 → 7.10 KB，上传 1.99 → 2.04 → 2.10 KB。 额外只重连隧道，再刷新原标签即为 #225，日本 08，JP/NRT。已恢复新加坡家宽。 R04-Loon-iPhone-1.png 至 -12.png
- Mac　无痕页 #488006 为新加坡 12 家宽 / SG。02:40:21 改选日本，原标签 02:40:28 刷新仍 SG，关闭该标签、再开新标签 02:40:56 仍 SG，期间未见第二个 Claude 编号。02:41:07 独立请求 #488125 已走日本 08 家宽 / JP，02:41:12 Chrome 仍为 SG。时间行有变化。官方接口没有传输字节字段。恢复后 #488162 为 SG。 web-session-20261220-023940.json、r04-fresh-20261220-024108.json、r04-fresh-20261220-024128.json

**R05 两个 trace 页的出口是不是同一个（问题 5）**

- iPhone　国外默认选香港，Claude 选新加坡家宽。手动 01 时 Claude #181 新加坡 12 家宽 SG/SIN，Cloudflare #223 香港 01 HK/HKG。手动 04 时分别是 #161 新加坡 12 家宽 SG/SIN、#266 香港 04 HK/HKG。两轮均在内存比较，地址均不同。 R05-Loon-iPhone-1.png、-3.png 至 -12.png
- Mac　分别将国外默认的香港手动节点选为 01 和 04。两轮 Claude 为 SG/SIN，Cloudflare 为 HK/HKG，地址均不同。 timeline-20261219-235435.json 内 R05-01、R05-04

**R06 Claude 六个选项重测（第一轮第 2–7 项和 12-19 的追加复测；用 2026.12.19-1）**

- iPhone　Claude 列表只有五地家宽和其他地区故障转移。六项均获得符合选项的独立新连接，分别为 #658、#1121、#1210、#55、#57、#206。三次证实同一编号流量继续增加，改选后新开无痕标签仍沿用上次出口。美国另有两次显示 JP，缺请求号，不归因。没有全区均不可用的选项。已恢复新加坡家宽。 R06-Loon-iPhone-1.png 至 -35.png 和 R06-connections.md
- Mac　用新进程无凭据访问六项，每项两次。12 次均与选项相符。新加坡 12、台湾 05、日本 08、美国 10、韩国 01 家宽及菲律宾 01。 regions-20261220-002332.json、local-test-002212-candidate.json

**R07 CA 证书提示（问题 6；先问使用者）**

- iPhone　手机同一份家宽版不切配置。MitM 开启时有 CA 报错，关闭后断开再连接未弹窗，重新开启再重连又弹出。脚本与复写一直开着，三个开关都已回到原状，未安装或信任证书。 R07-Loon-iPhone-1.png 至 -5.png
- Mac　断开重连测试期间 Mac 同样弹出 CA 生成或解析错误。已关闭提示框，没有安装证书，Mac 不自行开启 MITM 或更改该模块。 01:41 Mac Loon 警告，手机的开关对照见 R07 iPhone

**R08 第一轮没做完的**

- iPhone　J21 的 5G Safari 数据已补，已确认 Wi-Fi 恢复。J15 仅见 HTTP/2 和经代理的 STUN。J17 按要求等用户开通，J23 需另确认重填风险。 L02、L04、J21-Loon-iPhone-9.png
- Mac　J15 有 UDP 经代理的样本，拒绝分支待核。开通期间 J17 测试配置刷新曾报 TLS 错误、原 174 项仍在。J21 为手机专用。 L04、L16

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

Mac 初始对照从同一份已导入的家宽版生成。新文件组和加回原参数组均从生成器产物创建，使用相同的本机订阅。首次原样切换因 CLI 返回 mitm_disabled 未执行，未打开 MITM 权限。其后所有实验统一省略空白 hostname，保留关闭跳过证书校验的原值。先确认这种副本能重现原故障。所有副本均独立命名。实验行只记录已装载且采样完整的轮次。

四条节点按新加坡 12 家宽、台湾 01、台湾 08 家宽、香港 01 顺序测。无凭据 curl 每次单独启动。SG、TW、HK 表示 trace 网页 HTTP 200 并返回相应地区。失败码 35 是 TLS 建连失败，不能单独据此推断证书问题。

| 开始时间 | 与家宽基线的差别 | 节点通数 | Claude | ChatGPT | Cloudflare | 恢复和清理 | 取证 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 12-19 23:04:43 | 原参数 | 0/4 | HTTP 000 / 35 #442135 | HTTP 000 / 35 #442144 | HTTP 000 / 35 #442152 | 已核对 | [local-test-230443-base.json](../../results/local-test-230443-base.json) |
| 12-19 23:05:33 | 去掉节点专用 DNS | 4/4 | SG #442319 | TW #442343 | HK #442361 | 已核对 | [local-test-230533-inherit.json](../../results/local-test-230533-inherit.json) |
| 12-19 23:06:08 | 只换全局 DoH 为机场版 | 0/4 | HTTP 000 / 35 #442380 | HTTP 000 / 35 #442410 | HTTP 000 / 35 #442426 | 已核对 | [local-test-230608-doh.json](../../results/local-test-230608-doh.json) |
| 12-19 23:06:39 | 去掉节点专用 DNS 并换全局 DoH | 4/4 | SG #442571 | TW #442590 | HK #442614 | 已核对 | [local-test-230639-inherit-doh.json](../../results/local-test-230639-inherit-doh.json) |
| 12-19 23:09:11 | 原参数 | 0/4 | HTTP 000 / 35 #442676 | HTTP 000 / 35 #442692 | HTTP 000 / 35 #442699 | 已核对 | [local-test-230911-base.json](../../results/local-test-230911-base.json) |
| 12-19 23:09:44 | 去掉节点专用 DNS | 4/4 | SG #442864 | TW #442890 | HK #442909 | 已核对 | [local-test-230944-inherit.json](../../results/local-test-230944-inherit.json) |
| 12-19 23:10:20 | 只指定阿里，带引号 | 0/4 | HTTP 000 / 35 #442986 | HTTP 000 / 35 #442994 | HTTP 000 / 35 #443001 | 已核对 | [local-test-231020-ali.json](../../results/local-test-231020-ali.json) |
| 12-19 23:10:54 | 只指定腾讯，带引号 | 0/4 | HTTP 000 / 35 #443057 | HTTP 000 / 35 #443081 | HTTP 000 / 35 #443083 | 已核对 | [local-test-231054-tencent.json](../../results/local-test-231054-tencent.json) |
| 12-19 23:11:28 | 只指定阿里，无引号 | 0/4 | HTTP 000 / 35 #443157 | HTTP 000 / 35 #443164 | HTTP 000 / 35 #443186 | 已核对 | [local-test-231128-aliraw.json](../../results/local-test-231128-aliraw.json) |
| 12-19 23:12:06 | 只指定腾讯，无引号 | 0/4 | HTTP 000 / 35 #443256 | HTTP 000 / 35 #443260 | HTTP 000 / 35 #443266 | 已核对 | [local-test-231206-txraw.json](../../results/local-test-231206-txraw.json) |
| 12-19 23:12:42 | 两项倒序 | 0/4 | HTTP 000 / 35 #443331 | HTTP 000 / 35 #443336 | HTTP 000 / 35 #443339 | 已核对 | [local-test-231242-reverse.json](../../results/local-test-231242-reverse.json) |
| 12-19 23:13:18 | 原参数 | 0/4 | HTTP 000 / 35 #443403 | HTTP 000 / 35 #443426 | HTTP 000 / 35 #443427 | 已核对 | [local-test-231318-base.json](../../results/local-test-231318-base.json) |
| 12-19 23:13:51 | 去掉节点专用 DNS | 3/4 | SG #443623 | TW #443645 | HK #443672 | 已核对 | [local-test-231351-inherit.json](../../results/local-test-231351-inherit.json) |
| 12-19 23:14:33 | 只指定系统 DNS | 0/4 | HTTP 000 / 35 #443777 | HTTP 000 / 35 #443802 | HTTP 000 / 35 #443803 | 已核对 | [local-test-231433-sys.json](../../results/local-test-231433-sys.json) |
| 12-19 23:15:28 | 只指定阿里 DoH | 0/4 | HTTP 000 / 35 #443853 | HTTP 000 / 35 #443867 | HTTP 000 / 35 #443870 | 已核对 | [local-test-231528-dohali.json](../../results/local-test-231528-dohali.json) |
| 12-19 23:16:07 | 只指定腾讯 DoH | 0/4 | HTTP 000 / 35 #443991 | HTTP 000 / 35 #443998 | HTTP 000 / 28 #444001 | 已核对 | [local-test-231607-dohtx.json](../../results/local-test-231607-dohtx.json) |
| 12-19 23:16:57 | 去掉 DNS 劫持 | 0/4 | HTTP 000 / 35 #444064 | HTTP 000 / 35 #444078 | HTTP 000 / 35 #444101 | 已核对 | [local-test-231657-nohijack.json](../../results/local-test-231657-nohijack.json) |
| 12-19 23:17:35 | 显式使用标准 DNS 端口 | 0/4 | HTTP 000 / 35 #444176 | HTTP 000 / 35 #444184 | HTTP 000 / 35 #444203 | 已核对 | [local-test-231735-port53.json](../../results/local-test-231735-port53.json) |
| 12-19 23:18:18 | 只换 IPv4 优先 | 0/4 | HTTP 000 / 35 #444274 | HTTP 000 / 35 #444285 | HTTP 000 / 35 #444301 | 已核对 | [local-test-231818-prefer.json](../../results/local-test-231818-prefer.json) |
| 12-19 23:19:06 | 原参数 | 0/4 | HTTP 000 / 35 #444387 | HTTP 000 / 35 #444388 | HTTP 000 / 35 #444409 | 已核对 | [local-test-231906-base.json](../../results/local-test-231906-base.json) |
| 12-19 23:19:54 | 去掉节点专用 DNS | 4/4 | SG #444526 | TW #444540 | HK #444557 | 已核对 | [local-test-231954-inherit.json](../../results/local-test-231954-inherit.json) |
| 12-19 23:30:23 | 指定服务商自带的两项 DNS（值不导出） | 3/4 | SG #444759 | HTTP 000 / 28 #444842 | HK #444848 | 已核对 | [local-test-233023-providerdns.json](../../results/local-test-233023-providerdns.json) |
| 12-19 23:31:18 | 原参数 | 0/4 | HTTP 000 / 35 #444943 | HTTP 000 / 35 #444951 | HTTP 000 / 35 #444954 | 已核对 | [local-test-233118-base.json](../../results/local-test-233118-base.json) |
| 12-19 23:32:01 | 指定服务商自带的两项 DNS（值不导出） | 3/4 | SG #445251 | TW #445276 | HK #445312 | 已核对 | [local-test-233201-providerdns.json](../../results/local-test-233201-providerdns.json) |
| 12-19 23:32:54 | 去掉节点专用 DNS | 4/4 | SG #445469 | TW #445493 | HK #445509 | 已核对 | [local-test-233254-inherit.json](../../results/local-test-233254-inherit.json) |
| 12-19 23:33:53 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #445605 | HTTP 000 / 35 #445609 | HTTP 000 / 35 #445611 | 已核对 | [local-test-233353-matched.json](../../results/local-test-233353-matched.json) |
| 12-19 23:34:35 | 新生成文件 | 4/4 | SG #445814 | TW #445840 | HK #445864 | 已核对 | [local-test-233435-candidate.json](../../results/local-test-233435-candidate.json) |
| 12-19 23:35:33 | 新生成文件 | 4/4 | SG #445999 | TW #446027 | HK #446063 | 已核对 | [local-test-233533-candidate.json](../../results/local-test-233533-candidate.json) |
| 12-19 23:37:39 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #446471 | HTTP 000 / 35 #446510 | HTTP 000 / 35 #446512 | 已核对 | [local-test-233739-matched.json](../../results/local-test-233739-matched.json) |
| 12-19 23:39:05 | 新生成文件 | 4/4 | SG #446789 | TW #446812 | HK #446835 | 已核对 | [local-test-233905-candidate.json](../../results/local-test-233905-candidate.json) |
| 12-19 23:41:17 | 新生成文件加回旧的服务器 DNS | 0/4 | HTTP 000 / 35 #447330 | HTTP 000 / 35 #447342 | HTTP 000 / 35 #447344 | 已核对 | [local-test-234117-matched.json](../../results/local-test-234117-matched.json) |
| 12-19 23:46:03 | 新生成文件 | 4/4 | SG #447751 | TW #447849 | HK #447878 | 已核对 | [local-test-234603-candidate.json](../../results/local-test-234603-candidate.json) |
| 12-19 23:53:56 | 新生成文件 | 4/4 | SG #451335 | TW #451379 | HK #451387 | 已核对 | [local-test-235356-candidate.json](../../results/local-test-235356-candidate.json) |
| 12-20 00:03:05 | 新生成文件 | 4/4 | SG #453989 | TW #454042 | HK #454056 | 已核对 | [local-test-000305-candidate.json](../../results/local-test-000305-candidate.json) |
| 12-20 00:04:53 | 新生成文件 | 4/4 | SG #454850 | TW #454875 | HK #454913 | 已核对 | [local-test-000453-candidate.json](../../results/local-test-000453-candidate.json) |
| 12-20 00:06:34 | 修复副本对照，通配 53 | 4/4 | SG #455240 | TW #455273 | HK #455293 | 已核对 | [local-test-000634-candidate-all53.json](../../results/local-test-000634-candidate-all53.json) |
| 12-20 00:07:25 | 新生成文件 | 4/4 | SG #455503 | TW #455541 | HK #455554 | 已核对 | [local-test-000725-candidate.json](../../results/local-test-000725-candidate.json) |
| 12-20 00:08:11 | 修复副本对照，通配 53 | 4/4 | SG #455803 | TW #455845 | HK #455866 | 已核对 | [local-test-000811-candidate-all53.json](../../results/local-test-000811-candidate-all53.json) |
| 12-20 00:08:56 | 修复副本对照，局域网之后拒绝 53 | 3/4 | SG #456169 | TW #456221 | HK #456233 | 已核对 | [local-test-000856-candidate-guard53.json](../../results/local-test-000856-candidate-guard53.json) |
| 12-20 00:10:01 | 新生成文件 | 3/4 | SG #456495 | TW #456524 | HK #456544 | 已核对 | [local-test-001001-candidate.json](../../results/local-test-001001-candidate.json) |
| 12-20 00:11:00 | 修复副本对照，局域网之后拒绝 53 | 4/4 | SG #456866 | TW #456882 | HK #456892 | 已核对 | [local-test-001100-candidate-guard53.json](../../results/local-test-001100-candidate-guard53.json) |
| 12-20 00:19:04 | 新生成文件 | 4/4 | SG #457318 | TW #457355 | HK #457384 | 已核对 | [local-test-001904-candidate.json](../../results/local-test-001904-candidate.json) |
| 12-20 00:22:12 | 新生成文件 | 3/4 | SG #457607 | TW #457663 | HK #457678 | 已核对 | [local-test-002212-candidate.json](../../results/local-test-002212-candidate.json) |
| 12-20 00:41:42 | 新生成文件 | 4/4 | SG #458278 | TW #458304 | HK #458329 | 已核对 | [local-test-004142-candidate.json](../../results/local-test-004142-candidate.json) |
| 12-20 01:01:29 | 新生成文件 | 4/4 | SG #463423 | TW #463447 | HK #463483 | 已核对 | [local-test-010129-candidate.json](../../results/local-test-010129-candidate.json) |
| 12-20 01:03:46 | 新生成文件 | 4/4 | SG #463852 | TW #463879 | HK #463902 | 已核对 | [local-test-010346-candidate.json](../../results/local-test-010346-candidate.json) |
| 12-20 01:42:32 | 新生成文件 | 4/4 | SG #477550 | TW #477551 | HK #477556 | 已核对 | [local-test-014232-candidate.json](../../results/local-test-014232-candidate.json) |
| 12-20 01:49:49 | 新生成文件 | 4/4 | SG #478150 | TW #478160 | HK #478164 | 已核对 | [local-test-014949-candidate.json](../../results/local-test-014949-candidate.json) |
| 12-20 01:53:07 | 仅香港上层测速改 60 秒 | 3/4 | SG #478624 | TW #478636 | HK #478639 | 已核对 | [local-test-015307-candidate-f60hk.json](../../results/local-test-015307-candidate-f60hk.json) |
| 12-20 01:58:11 | 仅新加坡家宽上层测速改 60 秒 | 4/4 | SG #479256 | TW #479268 | HK #479269 | 已核对 | [local-test-015811-candidate-f60sg.json](../../results/local-test-015811-candidate-f60sg.json) |
| 12-20 02:02:26 | 新生成文件 | 4/4 | SG #479891 | TW #479916 | HK #479944 | 已核对 | [local-test-020226-candidate.json](../../results/local-test-020226-candidate.json) |
| 12-20 02:04:50 | 新生成文件 | 4/4 | SG #480756 | TW #480786 | HK #480823 | 已核对 | [local-test-020450-candidate.json](../../results/local-test-020450-candidate.json) |
| 12-20 02:13:35 | 仅香港上层测速改 60 秒 | 4/4 | SG #482159 | TW #482197 | HK #482208 | 已核对 | [local-test-021335-candidate-f60hk.json](../../results/local-test-021335-candidate-f60hk.json) |
| 12-20 02:17:51 | 新生成文件 | 4/4 | SG #483159 | TW #483199 | HK #483214 | 已核对 | [local-test-021751-candidate.json](../../results/local-test-021751-candidate.json) |
| 12-20 02:25:18 | 仅新加坡家宽上层测速改 60 秒 | 4/4 | SG #484531 | TW #484569 | HK #484600 | 已核对 | [local-test-022518-candidate-f60sg.json](../../results/local-test-022518-candidate-f60sg.json) |
| 12-20 02:30:19 | 新生成文件 | 4/4 | SG #486007 | TW #486029 | HK #486052 | 已核对 | [local-test-023019-candidate.json](../../results/local-test-023019-candidate.json) |
| 12-20 02:38:09 | 新生成文件 | 4/4 | SG #487775 | TW #487794 | HK #487814 | 已核对 | [local-test-023809-candidate.json](../../results/local-test-023809-candidate.json) |
| 12-20 08:30:45 | 新生成文件 | 4/4 | SG #491314 | TW #491349 | HK #491375 | 已核对 | [local-test-083045-candidate.json](../../results/local-test-083045-candidate.json) |
| 12-20 08:31:53 | 新生成文件 | 4/4 | SG #491517 | TW #491543 | HK #491565 | 已核对 | [local-test-083153-candidate.json](../../results/local-test-083153-candidate.json) |
| 12-20 08:51:33 | 新生成文件 | 4/4 | SG #494538 | TW #494549 | HK #494555 | 已核对 | [local-test-085133-candidate.json](../../results/local-test-085133-candidate.json) |
| 12-20 08:52:14 | 新生成文件 | 4/4 | SG #494680 | TW #494696 | HK #494706 | 已核对 | [local-test-085214-candidate.json](../../results/local-test-085214-candidate.json) |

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

L15 使用官方程序，未将网址匹配当成实际联网。四次快照均为相同的 79 组定义与 181 个节点。取未超时的一次修复版和一次旧参数对照，300 项仅有两个广告用例不同。修复版 235 项名称相同，10 项 Copilot 合并到其他 AI，13 项国内直连写成 DIRECT，42 项需要 DNS。旧参数版中另有两项需要 DNS。两轮分别出现的 #30 与 #36 查询和超时详见问题单。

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

### R07 的两次重连

在同一个本机副本上只改变 MitM。关闭后重连正常，恢复开启并重连再次出现“CA 证书生成或解析错误，MitM 功能将无法使用”。中间没有换配置。能说明该提示与 MitM 的可用性有关。它本身不能证明每次换配置都必须安装一张新证书。测试使用请求元数据与出口地区，未解密 HTTPS。

- [原开关](../../screenshots/R07-Loon-iPhone-2.png) · [关闭 MitM 重连](../../screenshots/R07-Loon-iPhone-3.png) · [重新启用后重连](../../screenshots/R07-Loon-iPhone-4.png) · [三个开关均恢复](../../screenshots/R07-Loon-iPhone-5.png)
- [L18 后续同批查询](../../results/L18-20261220-000934.json) 中两项均有数据。前几次读到零的具体原因仍未确定，不能据此宣布规则失效。

### L11、J09、L17 的证据边界

[Loon 官方策略组文档](https://nsloon.app/docs/Policy/policygroup) 说明了嵌套、fallback 按期测速并选列表中第一个可用项，以及 interval 的单位为秒、max-timeout 的单位为毫秒。文档没有承诺手选改变后父组立即重测，也没有给出每次接管的硬时限。香港 01 排在备用序列前面可以解释其被选择的顺序。实际为何绕过健康的 04，要结合本次的父组状态和新请求编号判断。详见 [L-HK-02](../../fix/Loon-HK04-issue.md)。

[L17 记录](../../results/L17-observation.md) 保留了两个设备的读数、观察时间和 CLI 取数边界。后台有流量，不能用差值计算每个组的测速消耗。

### J08 手机应用重开

[重开前香港组](../../screenshots/J08-Loon-iPhone-1.png) · [重开前出口](../../screenshots/J08-Loon-iPhone-2.png) · [请求 #2037](../../screenshots/J08-Loon-iPhone-3.png) · [重开后连接](../../screenshots/J08-Loon-iPhone-4.png) · [国外默认](../../screenshots/J08-Loon-iPhone-5.png) · [手动 04](../../screenshots/J08-Loon-iPhone-6.png) · [重开后出口](../../screenshots/J08-Loon-iPhone-7.png) · [请求 #2105](../../screenshots/J08-Loon-iPhone-8.png)

手机按请求自身的时钟，01:04:41 和 01:07:22 各一次。中间使用应用切换器划掉 Loon 再重开。两次均使用 Chrome 新的无痕测试页和不同查询标记。没有强制停止独立的网络扩展，故不据此判断刚建立隧道时的状态。

### L14 的首次等待超时

[首次实验](../../results/local-test-010129-candidate.json) 添加首项时 50 秒等待已满，临时副本清单已出现测试项。没有在其上重复添加。退出独立副本并移除，核实原配置为 174 项且无测试名称。第二轮只延长等待并检查每次增量，首次耗时 78.4 秒。命令等待超时不能视为没有生效。

### J12 启动时间线

[iPhone 逐次记录与对应截图](../../results/J12-phone-first.md) · [计时数据](../../results/J12-phone-first.json)。首个刷新操作在点连接后第 9.3 秒发出，首个可见请求 #222 使用香港 04。第 301.1、330.2 和 359.4 秒的记录行不可见，保留为空。第 425 秒另开新标签 #593 也走 04。没有看到刚启动必然先用 01 的证据。故障恢复阶段的绕行另见 L-HK-02。

### L14 和 L25　实际成员、重载与选择保留

运行 `node_cases.py` 先核对完整 181 项，再依次增加 13 个回环测试项。第二次尝试按节点核对增量，每个添加耗时 61.5–87.5 秒。第一次尝试在等待操作时超时并回切，复查原配置 174 项且无样本后才重新开始。命令行给出筛选器名时，在 Loon 策略页逐项补取展开成员。指定的 24 组共读到 456 个位置。序号从 1 开始。

| 样本 | 实际组和名次 |
| --- | --- |
| 测试 香港 蜂窝 98 | 香港·手动 #17、香港·故障转移 #18 |
| 测试 HK Starlink 98 | 香港·手动 #13、香港·故障转移 #14 |
| 测试 日本 星鏈 98 | 日本·手动 #14、日本家宽·手动 #6、日本·故障转移 #15、日本家宽 #7 |
| 测试 🇯🇵 东京 98 | 日本·手动 #8、日本·故障转移 #9 |
| 测试 新加坡 家寬 98 | 新加坡·手动 #13、新加坡家宽·手动 #2、新加坡·故障转移 #14、新加坡家宽 #3 |
| 测试 韩国 家宽 蜂窝 98 | 韩国·手动 #5、韩国家宽·手动 #5、韩国·故障转移 #6、韩国家宽 #6 |
| 测试 美国 住宅 98 | 美国·手动 #10、美国·故障转移 #11 |
| 测试 德国 98 | 其他地区·手动 #79、其他地区·故障转移 #80 |
| 测试 深港中转 98 | 香港·手动 #19 |
| 测试 Premium 98 ｜ 解锁美国 | 美国·手动 #18 |
| 测试 台湾 新加坡 98 | 台湾·手动 #13、新加坡·手动 #15 |
| 剩余流量：[容量已隐去] | 所查各组均无 |
| 套餐到期：2027-01-01 | 所查各组均无 |

香港手动组中，普通节点 01–12 后面是英文 Starlink。真实家宽排第 14–16，蜂窝样本第 17，占位第 18，深港中转第 19。没有把这次核对的结果外推到其他组合。

**清理步骤有变化。** 节点页菜单未能执行删除。只在本轮独立、可丢弃的副本内，逐行核对 13 个唯一名称、回环参数及本地段落，移除精确匹配的 13 行，其他字节保持原样。未用被禁止的整份配置替换命令。文件已无样本，但同名切换和仅重连均未能清除 Loon 的缓存。先回原配置再切回该副本，重新读取约 65 秒，清单才回到原 181 项，重载前后不能当成应用内点击删除的完全等价试验。

| 时间（12 月 20 日） | 事件 | 香港·手动 | 香港·故障转移 | 香港 |
| --- | --- | --- | --- | --- |
| 01:28:41 | 选中本地样本 | 测试 香港 蜂窝 98 | 未返回 | 香港·手动 |
| 01:41:10 | 已重载，13 项均无 | 仍为已删名 | 未返回 | 香港 01 |
| 01:41:14 | 再读 | 仍为已删名 | 未返回 | 香港 01 |
| 01:41:15 | 重新选可用真节点 | 香港 04 | 未返回 | 香港 01 |
| 01:41:34 | 完成断开与重连 | 香港 04 | 未返回 | 香港 01 |
| 01:41:35 | 恢复实验前实际默认值 | 香港 01 | 未返回 | 香港 01 |

初值没有显式选择。收尾把实验副本选择恢复到首项 01，然后移除整个临时副本。以上是策略读数。实际请求路径另看 R03、J09，不能用未返回值推断其他组当前选择。

### R06　无痕标签与独立连接

详见 [逐项对照](../../results/R06-connections.md)。手机第一次从新加坡改台湾、美国改韩国、韩国改其他地区，分别看到原 #658、#55、#57 的字节数继续增加。打开新标签不保证重建底层连接。另测真正的新连接时，手机六项、Mac 十二项均走了目标地区。此现象和香港 04 故障时已有新编号仍走 01 的成因不同。

### R04　改选时已有连接的前后对照

| iPhone Chrome 无痕 | 选择 | 请求号 | 出口 | 收到数据 | 上传数据 |
| --- | --- | --- | --- | --- | --- |
| 新开 | 新加坡家宽 | 207 | SG / SIN | 6.15 KB | 1.99 KB |
| 原标签刷新 | 日本家宽 | 207 | SG / SIN | 6.62 KB | 2.04 KB |
| 关闭当前页再开相同网址 | 日本家宽 | 207 | SG / SIN | 7.10 KB | 2.10 KB |
| 只重连隧道，原标签刷新 | 日本家宽 | 225 | JP / NRT | 6.13 KB | 1.99 KB |

改选后两次网页时间行都发生变化，原编号流量增加。关掉单个标签后，其他同站点标签仍可能存在。这条结果只用于判断原有连接何时释放。两次显示 SG，不能判成两条新请求错误进入新加坡。

### 首页、故障与启动明细

- [Mac 逐站记录](../../results/site-table.md) 可查 29 个附录 C 目标的请求号、规则类型、实际组、末级和网页状态。Claude、Stripe、Grok 有 HTTP 403，已命中对应代理组。首页可访问性和路由分别判读。Apple 首页按附录 C 预期走国内直连。另在本地网关取得 HTML 和登录标志，未提交密码。
- [Mac 逐次请求时间表](../../results/failover-tables.md) 按每条新连接记录。基线把新加坡唯一的家宽节点交回上层直接备用后，从末级看与手选相同。缩短周期实验继续读取路径，复原后第 31.2 秒仍跳过手动组，第 60.5 秒 #479797 才明确经过手动组。

### 手动、备用与重新接回的时间

[逐次请求与路径](../../results/failover-tables.md)按发出改选命令开始计时。香港两组交替重复，只有本次经过的父组检查间隔发生变化。发生故障后每 8 秒一个全新进程连接，持续 120 秒。改回后每 30 秒检查一次手动路径。以首次实际见到指定链路的时点作上界。

|上层组|间隔|故障后首次成功|重选后第一次看见手动路径|
|---|---:|---|---|
|香港|300 秒|17.01、16.17 秒|210.80、210.23 秒|
|香港|60 秒|16.37、16.55 秒|30.42、30.59 秒|
|新加坡家宽|300 秒|8.22、32.47 秒|第一轮未继续，第二轮 240.34 秒|
|新加坡家宽|60 秒|8.29、0.52 秒|60.53、90.82 秒|

香港的接管时间相近。更短的间隔在两次观察中都更早回到手动 04，首批失败仍发生。新加坡只有一条家宽节点，实际路径在上层直接挑 12 和通过手动组挑 12 之间变动，末级字样没有变化。短间隔也有超过 60 秒才观察到接回的记录。观察不能证明应用内部计时器的起算点，单靠改间隔不能保证零中断。

手机 Safari 的 QUIC 页使用 HTTP/2。第 2 张截图只显示标题，专门补了一次刷新。首次在后台切回原筛选时曾看到空白，重新进入日志按完整域名过滤查到 #1341。因此没有记录时先重新查询，不直接当成未走代理。

### 新标签能否排除旧连接

Mac 无痕页和 iPhone 新标签都复现沿用旧出口。Mac #488006 是新加坡家宽，02:40:21 已核实 Claude 改选为日本，至 02:40:56 仍只有这个编号。02:41:07 以独立进程访问同一网址立刻得到日本 #488125，而 5 秒后再次刷新原浏览器仍为新加坡。官方 CLI 的 request list 和 request get 均未给该连接的传输字节字段。手机 #207 记录到下载量增长。应按新请求编号、策略路径与出口判定改选结果。没有新编号的页面刷新不足以说明选项失效。原本在用的后台连接仍可能维持旧地区。

### 标准测试显示的解析器

|设备|行号|ISP|Country|
|---|---|---|---|
|iPhone|1–3|China Unicom Guangdong IP network|China|
|iPhone|4|Alibaba|Hong Kong, Hong Kong|
|Mac|1|China Unicom|Beijing, China|
|Mac|2–3|Cloudflare|Hong Kong, Hong Kong|
|Mac|4|China Unicom Guangdong IP network|China|
|Mac|5|Alibaba|Hong Kong, Hong Kong|

Mac 02:47 由测试页读到完成字样和五行，仅抄右侧两列。手机见 J16 图 2。检测域名及其随机子域不代表 Claude，不能把列表当作所有业务的 DNS 上游。

### L22 · 默认组改选后，规则、页面和 DNS 的差别

|目标|策略|匹配方式|needs_dns|额外结果|
|---|---|---|---|---|
|guzzoni.apple.com|Apple AI|DOMAIN|否|美国 01 与默认组均可完成握手|
|smoot.apple.com|Apple AI|DOMAIN-SUFFIX|否|美国 01 和默认组均无法握手|
|mask.icloud.com|Apple AI|DOMAIN-SUFFIX|否|只核对匹配，不推断传输|
|api.bilibili.com|Bilibili 港澳台|DOMAIN|否|Mac #489290、手机 #1039 均走台湾 01|
|api.smoot.apple.com|Apple AI|DOMAIN-SUFFIX|否|与上层域名同一条规则，两个组均可握手|

四个原测试域名的逐域国内 DNS 查询情况均为未知。规则命中和本地是否另发查询是两个观测。按默认设置测试时，Apple AI、Bilibili 港澳台属于使用者指定走国内直连的业务。改成国外后才按新的目标判定路径。

[公共 DNS 对照](../../results/L22-apple-dns.json)中，smoot.apple.com 的 A 和 AAAA 均返回成功状态、空答案、权威区信息。这表示此次查询没有相应的地址记录，不能写成域名不存在。另两个 Apple 测试域名都有 IPv4 地址。按同样参数三次对照，两个选项各 3 次，smoot 根域 6 次均为 curl 35、HTTP 000；api.smoot 与 guzzoni 合计 12 次均握手成功，根路径返回 404。这仅证明能收到服务器响应。美国组 9 次均走美国 01。默认组中，根域失败记录没有策略路径，另两域按 Apple AI 国内直连处理。手机根域 #381 下行零字节也与这一现象相符。优先修订测试用例，当前没有理由仅为此改分流。

### L21 · 目的地址已知与 Chrome 自己解析的对照

|方式|请求核对|匹配及出口|
|---|---|---|
|指定公网解析所得地址，保留 TLS 主机名|#455331、#455583、#455892|OpenAI、台湾·无港、台湾 01，TW|
|Chrome 选择 Cloudflare|#488277；同窗口另有 10 个 Cloudflare 解析服务连接走香港|DOMAIN-SUFFIX,chatgpt.com,OpenAI，台湾 01，TW|
|关闭安全 DNS 第一轮|网页可用，但未出现可独立指认的新编号|TW，不用本次证明新连接|
|恢复系统默认|#488923|DOMAIN-SUFFIX,chatgpt.com,OpenAI，台湾 01，TW|
|关闭安全 DNS 第二轮|02:50:05–02:50:57 范围内 5 条，包含 #490356，浏览器在 02:50:23 附近收到网页|5 条均为相同域名规则和台湾 01，页面 TW|

Loon 命令行的原始主机字段未返回目标明文。依据是域名筛选、规则键和流量策略路径。其他程序也可能访问同一域名，无法把每个编号归给浏览器。操作后开关和服务商均与开测前逐项相符。检测到解析服务连接不代表每个网址都用了它。

### L02 与 L23　系统路由、DNS 回落和实际用时

Mac 在家宽修复副本中显示 TUN IPv6 关闭、仅 IPv4。机身有全局 IPv6 地址。02:55 的修复副本与 08:30 的日常配置分别做只读系统查询，两次均没有目标路由或 IPv6 默认路由。原版的连接失败不能用来证明拦截成功。未变更这两个开关。

L23 在 02:55 按指引运行系统计时器。每次都启动新的命令行进程。以下是命令的 real 秒数，均为 A 查询，命令没有报告缓存命中。

| 目标 | 第一次 | 第二次 | 第三次 | 报告的服务商及协议 |
| --- | ---: | ---: | ---: | --- |
| www.baidu.com | 0.44 | 0.05 | 0.04 | 阿里 DoH |
| www.taobao.com | 0.09 | 0.04 | 0.04 | 阿里 DoH |
| www.qq.com | 0.08 | 0.03 | 0.04 | 阿里 DoH |

界面中的「查询回落」开关为开，「包含系统 DNS 地址」为关。界面文字说明加密查询失败后用普通 UDP 再查。没有故意破坏加密 DNS，也没有直接观测到本组查询触发回落。DNS 的传输路径与网站业务请求的分组须分别判定。见 [分项计时](../../results/dns-wall-20261220-025511.json) 和 L23-Loon-Mac-1.png。

### 12 月 20 日 08:34 至 08:41　iPhone 5G 的 IPv6 对照

手机状态栏显示 5G，用户确认在控制中心断开 Wi-Fi。中国移动由用户说明。Safari 新建无痕页，本轮未登录任何服务。断开 Loon 做基线后重新接上同一份测试版，节点数 181、规则 39,067。重连仍有 CA 提示，只关闭提示。没有更改信任设置。

| 状态与站点 | 结果 | 具体依据 |
| --- | --- | --- |
| 关闭代理，test-ipv6.com | Safari 提示服务器已停止响应，没有可用分数 | L02-Loon-iPhone-2、-3 |
| 关闭代理，testipv6.cn | 100/100，IPv6 HTTP 64 ms，IPv4 对照 52 ms | J21-Loon-iPhone-1 |
| 开启代理，testipv6.cn 原页重新检测 | 93/100，IPv6 HTTP 366 ms，IPv4 对照 48 ms | #227 的 IPv6 子域经 FINAL → 国外默认 → 香港 01。国内双栈 #231 和 IPv4 #224 命中 GEOIP,CN,DIRECT。见 J21-Loon-iPhone-2 至 -4 |
| 开启代理，新无痕标签访问 Cloudflare 指定 IPv6 字面量 | HTTP/2，loc=HK、colo=HKG，出口行只检查地址族 | 08:37:52.969 的 #235 为 CONNECT、FINAL → 国外默认 → 香港 01。见 L02-Loon-iPhone-5、-8 |
| 开启代理，ipv6.google.com | 能打开，无登录操作 | #245 DOMAIN-SUFFIX,google.com,Google → 香港 01。见 L02-Loon-iPhone-6、-7 |
| 开启代理，test-ipv6.com | IPv4 和 IPv6 都有结果，10/10 | #321、#315、#310、#304、#301、#298 均香港 01。#298 的完整路径为 国外默认 → 香港 → 香港·手动 → 香港 01。见 J21-Loon-iPhone-5 至 -8 |

在 Loon 内筛选后，返回再进请求记录页才能看到后来的编号。一度空白的筛选结果没有作为证据。网页得分只反映它能使用 IPv6，代理记录和地区是另外两项独立证据。旁证中公网 DNS 的 A 和 AAAA 查询只保留记录类型，不能当作手机实际 DNS 去向。备用检测站的国内域名和国外业务分别判定。未把两家分数合成一个变化比例。

### 修复适用范围和后续复核

| 问题 | 本次可复现的结论 | 不能据此认定的事 |
|---|---|---|
| 节点专用 DNS | 相同机场的 Loon 双端均可随该项变化而失败和恢复。Mac 新生成的候选文件又做了反向对照。 | 没有把新代码合并到正式分支。原有配置不自动更新。尚无第二家机场和 Stash 的同条件数据。 |
| 香港 04 转到 01 | 04 本身仍可测速时，父组可能继续走 01。手动测父组后可以更快回到 04。新加坡家宽也测到恢复等待。 | 不代表所有地区都会转至 01。只有一个真实家宽节点的组没有第二个同档节点可供比较。 |
| 60 秒间隔 | 只在特定实验副本调整父组健康检查。订阅刷新是另一个动作。 | 当前证据不能给出每月流量。进程活动连接字节数会随连接关闭而回落，不能把两端差值当成累计消耗。 |

### 12 月 20 日上午补测

Mac 的 DNS 修复副本沿用 300 秒设置。在 08:32:24.843 到 08:47:25.139 的 15 分钟内完成 61 次进程计数采样，其中 26 个采样点至少一项回落。因此不把首尾差额换算成纯测速流量。首次统计查询使用了不受支持的条数参数，返回 invalid_arguments，该次零值作废。去掉该参数后在 08:48:35 按测试域名回查 20 分钟，再按原时间范围过滤，gstatic.com 为 0 条。相同查询方式能回查全部 13 个 Cloudflare 对照编号。未见记录不等价于没有测速。

随后将国外默认从香港改为韩国，约每 5 秒发起一次无登录新连接，持续 60 秒。13 次全为 HTTP 200、KR，路径均为「国外默认 → 韩国 → 韩国·手动 → 韩国 01 家宽」。首个请求耗时 0.439 秒，首末编号 #494307、#494453。之后恢复香港并切回日常配置。依据为 [15 分钟与韩国抽样](../../results/cost-20261220-083224.json)、[查询重核](../../results/L17-post-window.json)、[独立配置恢复记录](../../results/local-test-083153-candidate.json)。没有启动新一轮 60 秒间隔的流量实验。

### 普通地区的故障恢复对照

Mac 独立 DNS 修复副本，父组保持 300 秒。全程使用 Cloudflare 无登录新连接。用本机占位模拟手动子组失效，观察上层接管，再选回原测试节点。先只测单个节点并发新请求。若仍有偏差，再测实际承载流量的地区父组，连续发两个新请求。所有有效结果须符合 HTTP 200、对应地区和 Loon 的独立请求编号。

| 地区 | 正常选择 | 模拟故障后 | 重新手选并单测 | 重选后的实际请求 | 测父组耗时 | 测父组后 | 再次确认 |
|---|---|---|---|---|---|---|---|
| 日本 | #494723 🇯🇵 日本 08 家宽 | #494840 🇯🇵 日本 01 [0.3X] | 216ms, 74ms | #494845 🇯🇵 日本 01 [0.3X] | 7.72 秒 | #494959 🇯🇵 日本 08 家宽 | #494960 🇯🇵 日本 08 家宽 |
| 韩国 | #494973 🇰🇷 韩国 03 家宽 | #495115 🇰🇷 韩国 01 家宽 | 159ms, 177ms | #495118 🇰🇷 韩国 01 家宽 | 11.805 秒 | #495231 🇰🇷 韩国 03 家宽 | #495232 🇰🇷 韩国 03 家宽 |
| 美国 | #495234 🇺🇸 美国 10 家宽 | #495365 🇺🇸 美国 01 | 323ms, 156ms | #495380 🇺🇸 美国 01 | 10.148 秒 | #495511 🇺🇸 美国 10 家宽 | #495517 🇺🇸 美国 10 家宽 |
| 新加坡 | #495518 🇸🇬 新加坡 04 | #495634 🇸🇬 新加坡 01 [0.3X] | 147ms, 929ms | #495637 🇸🇬 新加坡 01 [0.3X] | 11.734 秒 | #495765 🇸🇬 新加坡 04 | #495767 🇸🇬 新加坡 04 |

本次同时满足「目标节点原先可用、重新测速成功、手动选择未变、父组和请求都留在另一节点」的地区为日本、韩国、美国、新加坡。其中在父组测速后连续两次回到所选节点的地区为日本、韩国、美国、新加坡。

表中的耗时仅指父组测速命令本身。这种方式能帮助恢复已有的分歧，不能阻止 App 再次标记故障，也未证明自然网络抖动的具体原因。不能用国家代码替代节点名，地区相同仍可能是不同线路。没有在 Mac 制造台湾故障，以免中断这台电脑的 OpenAI 连接。

已记录切回香港并还原手动选择的组数为 4。完整过程见 [新连接和测速记录](../../results/regional-recheck-20261220-085245.json)。

该短测已结束。Mac 已切回 MESL_1.conf，AI 与 Proxy 恢复台湾 08 家宽，临时副本已删除，记录已停止。 结束事件完整。 详见 [本轮恢复记录](../../results/local-test-085214-candidate.json)。首轮 08:51 的准备脚本将过滤器名当作节点名，未进入节点改选便中止并恢复。重试以 L10 的界面清单和实时节点源校验，首轮不计入线路故障。

切回日用机场版 MESL_1.conf 后，用同名日本 08、韩国 03、美国 10、新加坡 04、香港 04 连做两轮单节点对照，10/10 成功。第二轮全部标记 Reused。没有改日用组的选择。这项对照说明节点当时能测通，日用版本没有同构的手动子组加上层选择，不能凭它断言机场正式版绝不会跳节点。 详见 [日用对照](../../results/regional-control-20261220-085445.json) 和 [测试方法](../../device-tools/region_control.py)。


## 五、没做的和原因

手机由用户在控制中心临时断开 Wi-Fi，已获得纯蜂窝 Safari 样本。未打开有账号的通信应用，未观测这类原生应用的 IPv6 连接。L05 说明指定 Mac，iPhone 仅作交叉观察。原版 DNS 故障导致部分请求只在修复副本取数。故障分支与长时项目继续补测。J17 二次刷新按要求留到最后。Stash 等待 Loon 阶段完成及用户自行配置密钥。

## 六、推断

在这两台设备和这家机场的样本上，订阅级 server-dns 是可独立复现的大面积失败触发条件。只换全局 DoH 无效。原参数书写符合 Loon 文档。没有第二家机场的实机样本，无法推出所有机场都会失败，也不能将原因定性为语法错误或机场整体停服。

手机新增 MESL 与占位订阅1是两条记录。手机初测结果不能直接等同于 Mac 在订阅1上覆盖节点 DNS 的结果。仅凭部分节点超时也不能判定机场全部不可用。

## 七、收尾状态

iPhone 正在独立的本机测试副本，测试完切回 MESL.conf。Mac 每轮独立实验结束均验证切回 MESL_1.conf，AI 和 Proxy 均为台湾 08 家宽。

新建时 iCloud 开关已恢复开启，现有同步保留。Mac 系统代理原为关。连接与策略、网络测试、请求记录三个模块仍供本轮使用，每次取数后停记录。未开启 CLI 的 MITM、插件与脚本或 MCP。未改日志级别。L14 的 13 项已全部清理，实验清单回到原 181 项，临时副本删除，日常 174 项无测试名。配置管理已关并复查。Stash 尚未操作。 手机 MitM 开关临时关闭后已恢复，未改变脚本和复写。用户 12 月 20 日更新要求，镜像保留自动认证，不切回每次均询问。 Chrome 安全 DNS 原为开且使用系统默认，临时选 Cloudflare 和关闭后已核对恢复。iPhone 与 Mac 的 Apple AI、Bilibili 港澳台均恢复国内直连。 12 月 20 日 08:45，用户重新加入 Wi-Fi，镜像状态栏已确认。手机自动分流灯亮，181 个节点、39,067 条规则。见 J21-Loon-iPhone-9.png 与 L24-Loon-iPhone-2.png。

本轮按授权更新过订阅，缓存数发生变化。原配置和测试配置保留，未覆盖旧配置。FlClash 备用配置的 MESL 和 AI 均选台湾 08 家宽。

## 八、第 5B 节逐条回答

| 编号与设备 | 问题（原标题） | 回答 | 实测答案 | 依据 | 建议 |
| --- | --- | --- | --- | --- | --- |
| L00 iPhone | 两个版本都认这份配置吗（P0，第一个做） | 知道了 | 3.5.4 (1028) 接受导入。首次连接才出现 CA 证书提示。 | L00-Loon-iPhone-1.png 至 -20.png、R01-Loon-iPhone-6.png | 把启动提示与语法校验分开说明 |
| L00 Mac | 两个版本都认这份配置吗（P0，第一个做） | 知道了 | 0.6.0 alpha (1030) 接受导入。官方校验 valid 为 true，识别 12 个段落。 | L00-Loon-Mac-1.png、baseline.md、profile section list | 单列 Mac 实测版本 |
| L01 iPhone | 空的筛选会不会变成直连（P0） | 知道了 | 香港·故障转移和新加坡家宽展开后是手动组、真实成员与占位。空档未显示为 DIRECT。 | L01-Loon-iPhone-1.png 至 -5.png | 无 |
| L01 Mac | 空的筛选会不会变成直连（P0） | 知道了 | 79 组逐项取成员。仅国内直连和广告拦截含 DIRECT。CLI 保留筛选名，测速未见空档变成可用节点。 | snapshot-224642.json、bench-224625.json | 测速必须查看每个成员 |
| L02 iPhone | IPv6 会不会绕过代理（P0） | 部分知道 | 手机断开 Wi-Fi 后显示 5G。关代理时指定站超时，备用站 IPv6 项成功。开启本机测试配置后，Safari 访问指定的 IPv6 字面量，返回 HK / HKG，地址族为 IPv6，#235 走香港 01。仅 AAAA 的 Google 页面也打开，#245 经 Google → 香港 01。 | L02-Loon-iPhone-1.png 至 -8.png、J21-Loon-iPhone-1.png 至 -8.png、L02-control-types.json | 仅对 Safari 的测试连接下结论。未测试登录账户或直接创建原生套接字的应用。 |
| L02 Mac | IPv6 会不会绕过代理（P0） | 部分知道 | 家宽修复副本的 IP 栈界面显示「仅 IPv4」「TUN IPv6 配置 关闭」。原版实测全局 IPv6 存在，强制 IPv6 连接退出码 7，无 HTTP 应答。DNS 修复版和日常配置两次本地查询都显示无默认 IPv6 路由和目标路由。 | L02-225543.json、L02-route-*.json、L02-Loon-Mac-1.png 和 -2.png | 检查有可用 IPv6 路由的环境。无法证明本次是 Loon 拒绝，勿据此认定所有系统的缺省值。 |
| L03 iPhone | Mac 上不走系统代理的程序会不会绕过（P0，只在 Mac） | 没测 | 指引指定 Mac | — | 无 |
| L03 Mac | Mac 上不走系统代理的程序会不会绕过（P0，只在 Mac） | 知道了 | 系统代理关，无代理环境变量。#441931 已进入香港 01 但未建连。修复版 #447925 经 FINAL → 国外默认 → 香港 → 香港·手动 → 香港 01，HK。百度 #447915 为 DIRECT 200。 | L03-225553.json、browser-candidate-20261219-234656.json | 同一程序的国外和国内请求均被接管 |
| L04 iPhone | 节点不能转发 UDP 时，是不是真的拒绝（P0） | 部分知道 | Safari 无痕三次刷新再补一次，读到的协议均为 HTTP/2，一次截图仅抓到标题。#1306 为 FINAL → 国外默认 → 香港 01，CONNECT。Claude 未登录首页 #1341 是 Claude → 新加坡 12 家宽，CONNECT。两个网址分别按 UDP 过滤均为空。此前 Chrome 也只见 HTTP/2、#668。 | J15-Loon-iPhone-1.png 至 -7.png、L04-Loon-iPhone-1.png 至 -5.png | 没有浏览器 UDP 样本，不能据此说明拒绝参数一定生效。 |
| L04 Mac | 节点不能转发 UDP 时，是不是真的拒绝（P0） | 部分知道 | 原参数的 3 个 UDP 探测均失败。修复版香港 01、台湾 08 家宽成功，新加坡 12 家宽失败。Chrome QUIC 页面首次与重复刷新后都显示 HTTP/2。#448424、#448600、#448817 均为 FINAL 香港 01，未见该域名 UDP。Google STUN 另有 4 条 UDP。 | local-test-233533-candidate.json、local-test-233739-matched.json、browser-candidate-20261219-234656.json | 仍需补证不支持 UDP 的拒绝分支 |
| L05 iPhone | 规则里写了的国外网址，会不会先问国内 DNS（P1） | 部分知道 | 本项指定 Mac。手机交叉样本为已观察的 Claude 请求，缺少逐域 DNS 上游记录。 | R02-Loon-iPhone-4.png 至 -15.png | 暂不能认定在手机不发起上游查询 |
| L05 Mac | 规则里写了的国外网址，会不会先问国内 DNS（P1） | 部分知道 | 8 个网址均用 Chrome 无痕请求。Claude 两项、ChatGPT、Google、GitHub 直接按域名匹配，维基百科、DNSLeakTest 和百度需要 DNS。实际策略分别为新加坡 12、台湾 01、香港 01 及百度直连，未从 dnsTime 反推具体解析器。 | browser-candidate-20261219-234656.json | 结合 DNS 日志单独验证上游 |
| L06 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L06 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L07 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L07 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L08 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L08 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L09 iPhone | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L09 Mac | 未分配 | 没测 | 原指引未给这个编号分配题目 | — | 无 |
| L10 iPhone | 全部 79 个组：成员、顺序、当前选中（P1） | 部分知道 | 逐一抽查国外默认、Claude、香港·手动、香港·故障转移、香港。Claude 六项无国外默认。香港上层显示手动组，下面有香港 01、02 等备选，重启前后香港·手动都能用 04。 | L01、L10、R06、J08、R03 手机截图 | 选中状态和新请求分开核对。 |
| L10 Mac | 全部 79 个组：成员、顺序、当前选中（P1） | 部分知道 | 取得 79 组。CLI 返回原始筛选标签，隐式选择可能为 null，不可解释成空组。 | snapshot-224642.json | 增加 UI 或请求末端节点佐证 |
| L11 iPhone | 故障转移组什么时候重测、多久换回（P1；第 5A 节 R03 的精确版） | 部分知道 | 正常改选即用 04。故障后手选 04 不变，约第 10 秒 #816 和第 44 秒 #836 走 01，第 82 秒 #870 走 04。另一次 #1149 走 01，单测 04 为 66 和 63 ms。上层仍显示手动 Failed，重测香港后约 18 秒 #1268 走 04。 | R03-Loon-iPhone-17.png 至 -50.png、问题单 L-HK-02 | 重新测试生效的上层组。未测出两个超时参数谁优先。 |
| L11 Mac | 故障转移组什么时候重测、多久换回（P1；第 5A 节 R03 的精确版） | 部分知道 | 两次模拟故障后约 15 秒内均观测到上层改选 01。第一次重选 04 后第 270 秒仍走 01，第 285 秒上层选回手动组，第 300 秒 #453175 走 04。另两次对实际的香港组主动测速约 9 至 12 秒即恢复。未测出两个超时参数谁优先。 另有日本 08、韩国 03、美国 10、新加坡 04 全部在重选后单测成功仍走 01，测各父组后连续两次新连接均恢复。 | timeline-20261219-235435.json、paired-04-*.json、verify-recheck-20261220-000347.json、regional-recheck-20261220-085245.json | 保留 300 秒，改选后按需重测实际经过的上层组。 |
| L12 iPhone | 占位节点失败得快不快（P1） | 部分知道 | 点占位单独测速后约 1.13 秒第一帧可见 Failed，之前也为 Failed，无法精确计时。实际 #509 走占位，记录 20.71 秒，双向零字节。 | L12-Loon-iPhone-1.png 与 -2.png、R03-Loon-iPhone-13.png | 把测速、建连、浏览器复用分开。 |
| L12 Mac | 占位节点失败得快不快（P1） | 知道了 | 占位在原参数对照 0.039 秒、修复版 0.042 秒失败。香港 01 对照 0.146 秒失败，修复版 0.607 秒成功。为 CLI 调用耗时，不代表真实网页等待。 | local-test-233739-matched.json 与 local-test-233533-candidate.json | 分别记录测速和实际请求的耗时 |
| L13 iPhone | 没点过的“X·手动”默认选谁（P1） | 知道了 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 | 无 |
| L13 Mac | 没点过的“X·手动”默认选谁（P1） | 知道了 | 六地手动初始均为 01，韩国 01 为家宽。其他地区为菲律宾 01。五地家宽依次为新加坡 12、台湾 05、日本 08、美国 10、韩国 01。 | L13-Loon-iPhone-1.png、L13-Loon-iPhone-2.png、Mac 策略页 | 无 |
| L14 iPhone | 节点名分到哪个地区、哪一档（P1；用假节点测，先问使用者） | 没测 | 指引的 13 条回环节点操作指定 Mac，授权也仅限该端。手机未增加假节点。 | L14 Mac | 无 |
| L14 Mac | 节点名分到哪个地区、哪一档（P1；用假节点测，先问使用者） | 知道了 | 13 个样本在指定 24 组、456 个成员位置的归组全部符合表格。英文 Starlink 和“住宅”归普通，繁体星鏈归星链，“家宽 蜂窝”归蜂窝。真实订阅成员排在同段本地样本前。 | L14-gui-full.json，L14-comparison.json，node-cases-20261220-010453.json | 维护方可把逐组名次作为回归对照。 |
| L15 iPhone | 官方的规则命中结果（P1；用脚本） | 没测 | 指引指定 Mac | — | 无 |
| L15 Mac | 官方的规则命中结果（P1；用脚本） | 知道了 | 官方四次逐条查询。两份无超时样本中，旧参数 44 条 needs_dns，修复版 42 条，差异为 #254、#255。两个重复轮次各有一次 rule_match_timeout，保留原记录。 | compare-runs.json 和 4 份 loon-snapshot 文件 | 分离本地规则、远程加载和需解析结果 |
| L16 iPhone | 订阅更新、配置更新以后（P1；同 J17、J23） | 部分知道 | 用户通过浏览器另加 MESL，174 个节点。原订阅1仍 0 个，尚未重刷。 | R01-Loon-iPhone-5.png | 核对新增订阅是否继承订阅1参数 |
| L16 Mac | 订阅更新、配置更新以后（P1；同 J17、J23） | 部分知道 | 机场版更新后，切回家宽版可见 174 个。家宽版再次刷新报 TLS 错误，仍保有 174 个，未见选择丢失。 | J17-Loon-Mac-1.png 至 -3.png | 区分共享缓存可用和本配置刷新成功 |
| L17 iPhone | 自动测速用了多少流量（P2） | 部分知道 | 手机保持锁屏，通过镜像在约 16 分半前后看仪表，两个端点上下行瞬时均为 0.0 B/s，没有可读的累计值。 | L17-Loon-iPhone-1.png 和 -2.png | 瞬时值不足以推算活动总量或后台测速开销。 |
| L17 Mac | 自动测速用了多少流量（P2） | 部分知道 | 00:44:15 至 01:00:36，流量统计 7.32 → [容量已隐去]，直连 474.78 → 479.55 MB，代理 6.86 → [容量已隐去]。精确取 00:44:20 到 00:59:20 的 gstatic.com 记录为 0 条。只读取界面，其他联网进程和本次对话仍在运行。 | idle-20261220-004303.json、L17-observation.md | 总量受背景活动和显示舍入影响。不能据此断言测速没有发生、是否按节点去重，或把总增量算成测速流量。 |
| L18 iPhone | 广告规则的两个文件加载了多少条（P2） | 没测 | 指引指定 Mac | — | 无 |
| L18 Mac | 广告规则的两个文件加载了多少条（P2） | 部分知道 | 早期官方接口按名查广告列表为 376 或 0，域名列表为 0。后续界面显示 37,692 条域名。00:09:34 另一独立副本同一批 CLI 查询分别为 376、37,692，均已启用。 | L18-20261220-000934.json、4 份快照、Mac 规则面板现场读数 | 按两个集合分别等待读数稳定，初值为 0 时复查加载进度 |
| L19 iPhone | 切换配置的那一刻（P2；`docs/06` 第 24 项） | 没测 | 还没做 | — | 无 |
| L19 Mac | 切换配置的那一刻（P2；`docs/06` 第 24 项） | 知道了 | 隧道日志在 23:00 至 23:54:35 未见 Can not find policy。另有 92 条 Policy match failed. Use global first node 提示，均指向香港 01。无业务关联证据，不能断言 Apple AI 或 Apple Push 用了 01。 | log-window.json | 切换时另记实际请求编号与上层回退。不要把两种故障混在一起。 |
| L20 iPhone | 网页的 WebRTC 会不会露出真实 IP（P0；iPhone 和 Mac；12-19 复核时加） | 知道了 | Safari 无痕，Claude 新加坡家宽、国外默认香港。BrowserLeaks 显示 No Leak，远端与 WebRTC 结果均为香港且显示一致，本地栏为空。#811 FINAL 香港 01，#822 Google 的 STUN 香港 01，上下行 20 B / 44 B。 | L20-Loon-iPhone-1.png 至 -3.png | 本次仅覆盖该页面使用的 STUN 服务 |
| L20 Mac | 网页的 WebRTC 会不会露出真实 IP（P0；iPhone 和 Mac；12-19 复核时加） | 知道了 | 修复版 Chrome 无痕和 Safari 无痕均显示网页香港 IPv4、WebRTC 香港 IPv6，地址不同，无本地地址。运营商未显示。四个 STUN 记录均为 Google → 国外默认 → 香港 → 香港·手动 → 香港 01。 | L20-Loon-Mac-1.png、-2.png 和 browser-candidate-20261219-234656.json | 不同出口地址可关联，未发现国内运营商地址。其他服务器仍需抽查 |
| L21 iPhone | 浏览器自己加密查 DNS、直接连 IP 时，还认不认得出网址（P1；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L21 Mac | 浏览器自己加密查 DNS、直接连 IP 时，还认不认得出网址（P1；Mac；12-19 复核时加） | 知道了 | Mac 强制给定地址的三次 curl 均 TW。Chrome 无痕依次选 Cloudflare、关闭、恢复系统默认都显示 TW。Cloudflare 时间段 #488277、恢复后 #488923 走台湾 01。关闭首轮没有新增编号。约 5 分钟后再关闭一轮，#490170、#490331、#490356、#490404、#490405 均命中 DOMAIN-SUFFIX,chatgpt.com,OpenAI → 台湾·无港 → 台湾 01。CLI 的 host 字段不回显明文，按域名过滤和规则键可核对。 | dns-checks-*.json、Mac-web-detail.json、web-session-20261220-023940.json | 未证实每次均有浏览器上游加密查询，后台流量不能和前台逐条绑定。保留 SNI 设置。 |
| L22 iPhone | 默认“国内直连”的组改选国外以后，网址还交不交给国内 DNS（P1；Mac；12-19 复核时加） | 部分知道 | 手机额外对照。Apple AI 改美国，无痕访问 smoot.apple.com，#376、#378、#381 命中 Apple AI → 美国 01，#381 下载 0，未证实网页可用。Bilibili 港澳台改台湾，初次根页面跳到 m.bilibili.com，#808 命中国内后缀 DIRECT。用初始域名的 robots.txt 复测，#1039 命中精确域名规则 → Bilibili 港澳台 → 台湾 01，下载 6.80 KB。两项均已恢复国内直连。 | L22-Loon-iPhone-1.png 至 -11.png，图 8 为第二轮的精确域名记录，图 9 为首轮跳转记录。 | 跳转页面和原网址应按各自域名判。未得到逐域上游解析器。 |
| L22 Mac | 默认“国内直连”的组改选国外以后，网址还交不交给国内 DNS（P1；Mac；12-19 复核时加） | 部分知道 | 默认国内直连的两组改为美国、台湾后，guzzoni、smoot、mask、api.bilibili 四个目标依次按 DOMAIN、DOMAIN-SUFFIX、DOMAIN-SUFFIX、DOMAIN 匹配，均不需要 DNS 预判。smoot 无痕请求均走美国 01，Chrome 报 ERR_CONNECTION_CLOSED。Bilibili #489290 走台湾 01。三轮对照两个可解析的 Apple 域名在默认和美国组均可握手并收到 404，原测试名六次全部失败。已复核恢复。 | web-session-20261220-023940.json、Mac-web-detail.json、L22-apple-dns.json、apple-pair-*.json | 保留原测试名用于验证分组，另用 api.smoot.apple.com 辅助验证传输。没有逐域上游名单，不能断言不存在国内查询。 |
| L23 iPhone | Loon 查国内网址用的是哪一种 DNS、快不快（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L23 Mac | Loon 查国内网址用的是哪一种 DNS、快不快（P2；Mac；12-19 复核时加） | 知道了 | 界面「查询回落」已开，说明为加密查询失败后使用 DNS over UDP 重试。「包含系统 DNS 地址」关。按指引计时的 9 次查询均报阿里 DoH，real 为 0.03 至 0.44 秒，另外的对照也出现过腾讯 DoH。 | dns-wall-20261220-025511.json、L23-Loon-Mac-1.png、L23-during-timeline.json | 计时包含客户端启动。未人为断开 DoH，不能从开关推断发生过回落。 |
| L24 iPhone | 内存和掉线（P1；iPhone 为主；12-19 复核时加） | 部分知道 | 有连续运行约 15 分钟的仪表样本，未取到当前内存值。 | L24-Loon-iPhone-1.png | 无 |
| L24 Mac | 内存和掉线（P1；iPhone 为主；12-19 复核时加） | 部分知道 | 00:43:03 至 01:00:51 的观测中，36 次约半分钟间隔取样，VPN 全部在线，App 均运行，status 无内存字段。采样间隙的短暂掉线不能排除。 | idle-20261220-004303.json | 持续记录非计划断线。 |
| L25 iPhone | 选中的节点没了、重新连接以后，手选还在不在（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L25 Mac | 选中的节点没了、重新连接以后，手选还在不在（P2；Mac；12-19 复核时加） | 部分知道 | 删除并重载后，节点清单已无测试项，香港·手动的 selected 仍为已删名，3 秒后仍然如此。香港·故障转移未给出选择，香港上层选了 01。手选真实 04，断开 5 秒再连，10 秒后手动仍是 04，上层仍报 01。 | node-cases-20261220-010453.json、L14-cleanup.json、L14-reload*.json | 校验所选节点仍在实际成员中，再用新连接核实。不要只读 selected。 |
| L26 iPhone | 程序自己向别的 DNS 服务器查网址时（P2；Mac；12-19 复核时加） | 没测 | 指引指定 Mac | — | 无 |
| L26 Mac | 程序自己向别的 DNS 服务器查网址时（P2；Mac；12-19 复核时加） | 知道了 | 修复副本和通配劫持副本，国内两项外部 DNS 均有 DIRECT 并收到真实类型的 A 答案。Google、Quad9 经香港。加拒绝规则的两轮中四项外问共 8 次全被拒绝，夹在中间的还原轮国内两项又直连。 | dns-checks-20261220-000939.json、-001046.json、-001140.json | 可选阻断有兼容风险，须先验证局域网与依赖外部 DNS 的程序 |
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
| L02 | 部分知道 / 通过 | 部分知道 / 证据不足 | 两端环境不同。手机 5G 有可用 IPv6，Safari 样本经过代理。Mac 没有 IPv6 默认路由，无法辨别谁拒绝连接。 |
| L03 | 没测 / 没做 | 知道了 / 通过 | 只测了一边 |
| L04 | 部分知道 / 证据不足 | 部分知道 / 证据不足 | 暂不能比较 |
| L05 | 部分知道 / 证据不足 | 部分知道 / 证据不足 | 暂不能比较 |
| L06 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L07 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L08 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L09 | 没测 / 没做 | 没测 / 没做 | 两边都还没做 |
| L10 | 部分知道 / 只记录 | 部分知道 / 证据不足 | 暂不能比较 |
| L11 | 部分知道 / 证据不足 | 部分知道 / 只记录 | 正常选 04 都生效，模拟失效后两端都出现手选仍为 04、实际临时走 01 |
| L12 | 部分知道 / 证据不足 | 知道了 / 只记录 | 暂不能比较 |
| L13 | 知道了 / 只记录 | 知道了 / 只记录 | 两边一样 |
| L14 | 没测 / 没做 | 知道了 / 通过 | 只测了一边 |
| L15 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L16 | 部分知道 / 证据不足 | 部分知道 / 不通过 | 暂不能比较 |
| L17 | 部分知道 / 证据不足 | 部分知道 / 只记录 | 暂不能比较 |
| L18 | 没测 / 没做 | 部分知道 / 证据不足 | 只测了一边 |
| L19 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L20 | 知道了 / 通过 | 知道了 / 通过 | 均未见国内地址，手机 HTTP 和 STUN 显示一致，Mac 两种协议使用不同地址 |
| L21 | 没测 / 没做 | 知道了 / 通过 | 只测了一边 |
| L22 | 部分知道 / 证据不足 | 部分知道 / 只记录 | 手机及 Mac 均能按新地区路由，根测试名有独立的解析问题。均缺逐个域名的上游证据。 |
| L23 | 没测 / 没做 | 知道了 / 只记录 | 只测了一边 |
| L24 | 部分知道 / 证据不足 | 部分知道 / 只记录 | 暂不能比较 |
| L25 | 没测 / 没做 | 部分知道 / 只记录 | 只测了一边 |
| L26 | 没测 / 没做 | 知道了 / 不通过 | 只测了一边 |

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
| [apple_lookup.py](../../device-tools/apple_lookup.py) | L22 两个公开 Apple 测试域名的对照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 apple_lookup.py，参数见文件头 |
| [apple_pair.py](../../device-tools/apple_pair.py) | Mac Loon L22 额外对照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 apple_pair.py，参数见文件头 |
| [batch.py](../../device-tools/batch.py) | Mac 批次调度 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 batch.py，参数见文件头 |
| [boot_watch.py](../../device-tools/boot_watch.py) | J12 Mac 隧道重启时间线 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 boot_watch.py，参数见文件头 |
| [browser_window.py](../../device-tools/browser_window.py) | Mac Loon 指定网页的实测字段，需查询与校验、请求记录、网络测试、连接与策略 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 browser_window.py，参数见文件头 |
| [cases_reader.py](../../device-tools/cases_reader.py) | 仅在本地用 Python 3 标准库读取公开测试集，校验版本、顺序与覆盖值 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 cases_reader.py，参数见文件头 |
| [check_members.py](../../device-tools/check_members.py) | Mac 本轮 L14 证据复核，不访问设备 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 check_members.py，参数见文件头 |
| [compare_runs.py](../../device-tools/compare_runs.py) | 离线复算 Loon DNS 问题单中的首批样本，读取脱敏 JSON，无网络或设备权限，不修改输入 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 compare_runs.py，参数见文件头 |
| [config_compare.py](../../device-tools/config_compare.py) | Mac 只读分析 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 config_compare.py，参数见文件头 |
| [diagnose.py](../../device-tools/diagnose.py) | Mac 版 Loon 独立配置归因 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 diagnose.py，参数见文件头 |
| [dns_checks.py](../../device-tools/dns_checks.py) | Mac Loon L21、L23、L26 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 dns_checks.py，参数见文件头 |
| [dns_wall_time.py](../../device-tools/dns_wall_time.py) | L23 对照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 dns_wall_time.py，参数见文件头 |
| [failover_track.py](../../device-tools/failover_track.py) | Mac Loon J09/J10 故障和恢复时间线 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 failover_track.py，参数见文件头 |
| [idle_window.py](../../device-tools/idle_window.py) | L17 和 L24，Mac 版 Loon 15 分钟观测 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 idle_window.py，参数见文件头 |
| [interval_cost.py](../../device-tools/interval_cost.py) | Mac Loon L17/J22 在未主动访问韩国的 15 分钟内按进程统计收发总量，然后做 13 个韩国新连接 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 interval_cost.py，参数见文件头 |
| [ipv6_route.py](../../device-tools/ipv6_route.py) | L02 附加对照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 ipv6_route.py，参数见文件头 |
| [log_summary.py](../../device-tools/log_summary.py) | Mac 本地只读 Loon 隧道日志和本次已授权订阅缓存，按测试时段统计 DNS 与 L19 三类固定提示 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 log_summary.py，参数见文件头 |
| [loon_snapshot.py](../../device-tools/loon_snapshot.py) | Mac Loon 只读快照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 loon_snapshot.py，参数见文件头 |
| [make_guard.py](../../device-tools/make_guard.py) | L26 可选保护 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 make_guard.py，参数见文件头 |
| [node_cases.py](../../device-tools/node_cases.py) | L14/L25，Mac 版 Loon 独立测试副本 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 node_cases.py，参数见文件头 |
| [paired_probe.py](../../device-tools/paired_probe.py) | Mac Loon 独立测试副本中，短时间内用节点测速包夹全新网页请求 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 paired_probe.py，参数见文件头 |
| [recheck_hk.py](../../device-tools/recheck_hk.py) | Mac Loon 的手动改选核验工具 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 recheck_hk.py，参数见文件头 |
| [region_control.py](../../device-tools/region_control.py) | Mac Loon 仅在已选中的日用机场配置做同名节点可达性对照 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 region_control.py，参数见文件头 |
| [region_probe.py](../../device-tools/region_probe.py) | R06 Mac 独立副本未登录请求对照 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 region_probe.py，参数见文件头 |
| [region_table.py](../../device-tools/region_table.py) | 在 Mac 本地只读取本轮 regional_recheck.py 的已去敏结果，按请求编号复核是否出现手动与上层分歧 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 region_table.py，参数见文件头 |
| [regional_recheck.py](../../device-tools/regional_recheck.py) | Loon Mac 版 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 regional_recheck.py，参数见文件头 |
| [reload_samples.py](../../device-tools/reload_samples.py) | 若 L14 仅删除实验副本指定样本后工具仍读到缓存，可临时重载该副本 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 reload_samples.py，参数见文件头 |
| [retire_samples.py](../../device-tools/retire_samples.py) | L14 后备清理方式 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 retire_samples.py，参数见文件头 |
| [rollup_runs.py](../../device-tools/rollup_runs.py) | J09/J10、J12、J13 已脱敏时间线汇总 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 rollup_runs.py，参数见文件头 |
| [service_matrix.py](../../device-tools/service_matrix.py) | J10、J11、J13、J14、J24 说明附录 C 公开首页及用户指定的私网路由器首页 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 service_matrix.py，参数见文件头 |
| [settled_rules.py](../../device-tools/settled_rules.py) | Mac Loon 只在 --apply 后连接临时副本，跟踪 L15 和 L18 加载进度，最后自动还原 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 settled_rules.py，参数见文件头 |
| [subscription_summary.py](../../device-tools/subscription_summary.py) | 在 Mac 本机只读已授权的 Loon 家宽版、官方配置和本次订阅缓存 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 subscription_summary.py，参数见文件头 |
| [timeline.py](../../device-tools/timeline.py) | Mac Loon L11、R03、R05 实机时间线 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 timeline.py，参数见文件头 |
| [verify_fast.py](../../device-tools/verify_fast.py) | 离线核对 Loon 可选快速回切试验文件，标准库，无需权限 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 verify_fast.py，参数见文件头 |
| [verify_live.py](../../device-tools/verify_live.py) | Mac 真机复测 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 verify_live.py，参数见文件头 |
| [verify_patch.py](../../device-tools/verify_patch.py) | 在 Mac 或装有 Git 的电脑离线复核 9daa3f9 生成器补丁及公开产物 | Mac / Python 3 标准库 | 默认只读，可输出脱敏文件 | python3 verify_patch.py，参数见文件头 |
| [verify_recheck.py](../../device-tools/verify_recheck.py) | Mac Loon 在独立候选副本中复现手选组故障，并验证 recheck_hk.py | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 verify_recheck.py，参数见文件头 |
| [web_session.py](../../device-tools/web_session.py) | Loon Mac 的 R04、L21、L22、J15、J16 取样 | Mac / Python 3 标准库 | 按文件头授权，默认不写设备 | python3 web_session.py，参数见文件头 |

**依据 R01、R02 和单变量对照**　建议维护方在生成 Loon 订阅行时先省略 server-dns，并同步修正第 50 行和说明 4.3 的提示。保持全局 DNS、规则、IP 模式和地区选择不动。再做相同四节点和三个 trace，并验证冷启动、刷新、UDP、IPv6 和手机。副作用是节点域名改由默认机制解析，实际使用的解析器和防泄漏表现需复核。

[问题单 L-DNS-01](../../fix/Loon-DNS-issue.md) · [补丁](../../fix/loon-dns-9daa3f9.patch) · [仅含占位符的候选配置](../../fix/loon-jiakuan-9daa3f9-dns-fix.conf.delta.json) · [正反应用校验](../../results/patch-apply.json) · [生成器自检](../../results/generator-check.json)

本地候选基于 9daa3f9，非正式发布。候选 SHA-256 为 `cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319`。只改 Loon 家宽版的节点 DNS 继承方式，更新第 8、50 行提示。第 51 行去掉订阅末尾的 server-dns。维护方仍须在原项目环境跑全量构建和测试后再发布。10 项专项测试采用系统 YAML 读取器适配公开输入，未安装第三方包。

若已有配置覆盖了服务器 DNS，单独更换订阅地址不会移除这项。请在独立副本中将对应订阅的“服务器 DNS”留空并重新连接，对照同一节点的新请求。仅在订阅没有提供设置时沿用客户端下一层配置。已指定专用解析器但它失效的情况仍可能连接失败。

[问题单 L-HK-02](../../fix/Loon-HK04-issue.md) · [Mac 按需复核工具](../../device-tools/recheck_hk.py) · [实机复测](../../results/verify-recheck-20261220-000347.json)

依据 L11、J08、R03，建议在 Loon 家宽版第 6 行附近及用户说明中写清“手选正常时立即生效。刚发生过故障，若新请求仍走备用节点，请在当前真正经过的地区组上点延迟测试，等结束后再开新连接确认。”不要缩短所有组的间隔，不移除同地区备用节点。副作用是手动测速会额外消耗流量，仅在确实需要时执行。Mac 工具只在明确调用后工作，未装后台任务。

[问题单 L-DNS-03](../../fix/Loon-DNS-guard-issue.md) · [可选源码改动](../../fix/loon-guard53-optional-after-dns.patch) · [离线复核](../../device-tools/make_guard.py) · [静态测试](../../results/guard-static.json)

L26 的两轮实测中，把 `DEST-PORT,53,REJECT` 放到候选第 275 行可阻断 8 次外部明文查询。撤销这行后，国内两个解析器又收到直连查询并返回应答。仅改通配劫持写法没有得到同等效果。建议提供默认关闭的严格选项。使用者需要知道，依赖自有明文 DNS 的程序可能因此无法解析，且此法不能覆盖任意加密 DNS。改后重复四个请求并查对应路径，核对国内网页、国外新请求、节点解析和局域网。

[可选快速回切补丁](../../fix/loon-fast-optional-after-guard.patch) · [试验文件](../../fix/loon-jiakuan-9daa3f9-fast-experimental.conf.delta.json) · [8 组组合检查](../../results/fast-static.json) · [差异复核](../../device-tools/verify_fast.py)

三个补丁按订阅 DNS、外部 DNS 保护、快速回切的顺序应用。第二和第三个功能默认关闭。只有明确传入 `fast_parents=("香港","新加坡家宽")` 才把这两个测试过的父组从 300 秒改为 60 秒。可只开其中一个。校验器也要传相同参数。独立试验文件不启用外部 DNS 保护。生成结果只变更第 211、221 行，其余 77 个组不变。离线检查八种开关组合和十个拒绝样本，官方 CLI 接受试验文件。该选项有额外测速代价，不建议无条件替换默认值。详见第四节与 L11。

### 后续每个异常的验证要求

遇到断联、超时、跳节点或实际出口偏离分流规则，保留当时的规则和实际链路。在同一设备、相同网络、同一节点、同一目标交替复测机场原配置和家宽版。每次只改一个变量，用独立副本编写修复并从生成器重建，重复实测，再加回旧参数做反向对照。随后复查其他常用地区、相关设备及恢复状态。对无法重现的现象保留编号和未证实原因，不按修复完成处理。机场对照只作定位，不改变家宽版的停止条件。

## 十、2026-12-20 续测：iPhone Loon 韩国家宽手动分支
- 样本：iPhone Loon，当前本机配置 `jiakuan-test-20261219.conf`。本次只观察一个地区组的界面与延迟测试，未重核版本、网络上游或其他地区。
- 基线：韩国家宽父组选“韩国家宽·手动”，子组选“韩国01家宽”。约 01:12:45 UTC 将子组切到“韩国·无可用节点”占位，模拟手动分支失效；未制造全区故障。
- 自然观察：约 10、30、60 和 100 秒时，父组界面仍显示手动→无可用节点。没有主动测父组或发业务新连接；因此只能记录界面未见切换，不能推断业务流量或完整自然回退时间。按用户要求提前结束等待。
- 主动测试：约 100 秒后点父组延迟测试，界面先显示- 手动组 Failed，随后选中韩国01家宽（120ms）。这是主动测试后的界面切换，不是自然回退结果。
- 恢复：子组重新选韩国01家宽；再主动测父组，界面选回手动→韩国01家宽，手动和01均显示 107ms。策略链与基线一致，但未验证业务新连接，不能记为端到端通过。
- 截图在 `../../screenshots/`，前缀 `J09-Loon-iPhone-KR-2026-12-20 `，时间后缀依次为 `09.12.54`、`09.13.01`、`09.13.14`、`09.13.24`、`09.13.44`、`09.14.17`、`09.14.55`、`09.15.13`、`09.15.21`，均为 PNG。文件时间是 Mac 本地显示时间；计时使用会话单调时钟。前三张已预览，其余已生成并在目录中核对存在。
- 结论边界：本样本提供界面与主动延迟测试证据；自然回退完整区间、网页和日志/实际出站仍未测。订阅刷新与 Stash 项目仍未完成。
### C40 准备记录（2026-12-20 09:16–09:17，iPhone）
- 样本：Loon，jiakuan-test-20261219.conf；基线策略页显示国外默认经香港手动到香港01，OpenAI 选台湾·无港，Claude 经新加坡家宽手动到新加坡12家宽。已采集区域截图，文件待核对命名。
- 尝试在 iPhone 镜像 App 切换器中上滑结束 Loon，卡片未消失；随后点卡片返回。未证实 App 已退出或重启，因此不能将返回后的选择当作重启保留性结果。C40 仍未测；未改策略、订阅或配置。
- 基线截图：`../../screenshots/C40-Loon-iPhone-baseline-2026-12-20-091656.png`；已快速预览核对为策略页，单张 UI 基线不构成重启后验证。

### S01 准备记录（2026-12-20 09:18–09:20，iPhone）
- 基线：Stash 显示未连接，配置为 TAG，出站模式为规则；没有启动 Stash VPN。模式菜单另列全局和直连，但未切换。
- 暂选 stash-simple 进行准备；未连接时策略组页空白，不能据此判定运行时有无空组。创建临时副本只读查看，其 proxy-provider URL 为占位，未替换或刷新；没有实际节点或业务流量测试，S01–S15 仍未测。
- 未修改或保存副本内容；已恢复 TAG 并删除本次临时副本，列表中原 stash-simple 保留。
- 基线截图：../../screenshots/S01-Stash-iPhone-config-baseline-2026-12-20-091848.png 和 ../../screenshots/S01-Stash-iPhone-mode-baseline-2026-12-20-091919.png；仅证明当时配置列表和模式界面，不证明 S01 通过。

### C40 续测：iPhone Loon App 强制退出后重开（2026-12-20 09:21，设备时间）
- 样本与基线：jiakuan-test-20261219.conf；重启前国外默认选香港，OpenAI 选台湾·无港，Claude 选新加坡家宽。此前 09:16 的未成功退出尝试不作为重启证据。
- 操作：在 iPhone 镜像的 App 切换器将 Loon 卡片上滑至消失；从搜索结果重开，看到 Loon 启动画面。没有刷新订阅或主动修改策略选择。
- 观察：重开后策略页中国外默认仍为香港，展开 OpenAI 仍选台湾·无港，展开 Claude 仍选新加坡家宽；这些是本次三个顶层选择的界面保留样本。香港链随后显示香港·手动→香港01。截图中的 Claude 末端名称被截断，不能仅凭图确认末端节点。
- 证据：重启前 `../../screenshots/C40-Loon-iPhone-baseline-2026-12-20-091656.png`；重开后 `../../screenshots/C40-Loon-iPhone-after-2026-12-20 09.21.52.png`、`09.21.55.png`、`09.21.59.png`（后三者同一前缀）。已快速预览；截图只记录界面，不独立证明退出过程。
- 结论边界：三个顶层选择在本次 App 重启样本中保留；其他组、VPN 进程或系统重启、更新订阅和新业务连接均未验证，不能推广为 C40 全量通过。

### C50 续测：iPhone 百度网页单样本（2026-12-20 09:23，设备时间）
- 设备与配置：iPhone，Loon jiakuan-test-20261219.conf，自动分流；Safari 无痕新标签访问 https://www.baidu.com/，页面显示百度并跳转到 baidu.com。未修改策略、订阅或 VPN 配置。
- 实测：页面可见；Loon 请求记录按 baidu 筛选，09:23:40 的 m.baidu.com:443 两条样本 #2465、#2468 均显示 GEOIP,CN,DIRECT，分别有上下行流量。hm.baidu.com 命中广告拦截 REJECT，不能把这一项当主页面失败。
- 证据：../../screenshots/C50-Loon-iPhone-Baidu-page-2026-12-20-092411.png；../../screenshots/C50-Loon-iPhone-Baidu-log-2026-12-20-092428.png。
- 边界：仅为一次页面和对应日志样本，未计时、未做原配置同条件速度对照，不代表所有国内网站或 C50 全部通过；不据此判断速度是否变慢。

### C01 续测：iPhone Wikipedia 有限样本（2026-12-20 09:26，设备时间）
- 设备与配置：iPhone Loon，jiakuan-test-20261219.conf，自动分流；未切换配置、策略或 VPN，未刷新订阅。
- 操作：Safari 无痕测试标签访问 https://www.wikipedia.org/，页面显示 Wikipedia 首页。
- 观察：Loon 请求记录筛选 wikipedia，09:26:15.365 的 #2545 为 zh.wikipedia.org:443，FINAL,国外默认，节点香港01，CONNECT，上行 1.69KB、下行 6.07KB。
- 证据：../../screenshots/C01-Loon-iPhone-Wikipedia-page-2026-12-20-092645.png；../../screenshots/C01-Loon-iPhone-Wikipedia-log-2026-12-20-092704.png。
- 边界：上述日志是 zh 子域的单条请求，不足以证明首页主文档的实际路径或全部国外流量无直连；未做机场原配置同设备对照，不将 C01 整项记为通过。
- ### C01 续测：iPhone Example Domain 单样本（2026-12-20 09:30–09:31，设备时间）
- 设备与配置：iPhone Loon，jiakuan-test-20261219.conf，自动分流；未切换节点、配置或 VPN，也未刷新订阅。
- 操作：Safari 无痕测试标签访问 [测试地址已隐去]，页面显示 Example Domain 内容，地址栏为 example.com。
- 结果：重新进入 Loon 请求记录后，#2798（09:30:56.077）example.com:443 命中 FINAL,国外默认，节点香港01，CONNECT，上行 2.09KB、下行 8.25KB。此前停留在旧请求记录页时未显示新请求，退出再进入后才看到，不能将旧列表空结果当作无流量证据。
- 证据：../../screenshots/C01-Loon-iPhone-Example-page-2026-12-20-093130.png；../../screenshots/C01-Loon-iPhone-Example-log-2026-12-20-093147.png。
- 边界：这是一个页面及同域连接的有限样本，并非所有国外网站或 App 的结论；未做机场原配置同设备对照，不将 C01 整项标为通过。
- ### L14 续测：iPhone 现有节点的静态组映射样本（2026-12-20 09:33–09:34，设备时间）
- 设备与配置：iPhone Loon，本机 jiakuan-test-20261219.conf，自动分流。只展开/收起策略组和查看节点列表，未切换策略、配置或订阅，未刷新订阅。
- Claude 组界面列出新加坡、台湾、日本、美国、韩国家宽及其他地区故障转移六项，当前选新加坡家宽；未见“国外默认”作为该组子项。这是静态界面样本，不证明后续请求路径或故障转移。
- 新加坡家宽父组列出手动组、新加坡12家宽和无可用节点占位；手动组列出新加坡12家宽及占位，界面选中新加坡12家宽。MESL 节点列表中连续显示新加坡01至11及新加坡12家宽，之后为台湾01；在这一可见编号段中仅12带家宽标记，且父/手动组包含12而未列01–11。显示的延迟仅为界面数值，不作为本次新连接证明。
- 证据：../../screenshots/L14-Loon-iPhone-Claude-baseline-2026-12-20-093324.png、../../screenshots/L14-Loon-iPhone-SG-Parent-2026-12-20-093404.png、../../screenshots/L14-Loon-iPhone-SG-Manual-2026-12-20-093410.png、../../screenshots/L14-Loon-iPhone-SG-Provider-2026-12-20-093425.png。
- 边界：只核对现有新加坡编号段与两个组、Claude 的界面成员；未注入人工节点、未覆盖全部名称与全部组、未重载或做业务连接验证，不将 L14 手机整体记为通过。
### C01 续测：iPhone GitHub 首页单样本（2026-12-20 09:35–09:36，设备时间）
设备与配置：iPhone Loon，本机 jiakuan-test-20261219.conf，自动分流；未切换策略、配置或 VPN，未刷新订阅。
操作：Safari 无痕测试标签访问 [测试地址已隐去]，拒绝可选 Cookie 后显示 GitHub 首页内容，地址栏为 github.com。未登录、未注册。
日志：Loon 请求记录 #3064（09:35:33.582）github.com:443 命中 DOMAIN-SUFFIX,github.com,GitHub，节点香港01，CONNECT 上行 2.40KB、下行 106.08KB。同期 api.github.com 与 collector.github.com 请求也显示 GitHub 规则、香港01及上下行。
证据：../../screenshots/C01-Loon-iPhone-GitHub-page-2026-12-20-093605.png；../../screenshots/C01-Loon-iPhone-GitHub-log-2026-12-20-093621.png。
边界：仅为一次首页与连接样本；未验证登录、操作、其他站点或机场原配置同设备对照，不将 C01 全项标为通过。

### C04：UDP 转发能力有限样本（2026-12-20 09:37，设备时间）
- 设备与配置：iPhone Loon，本机 jiakuan-test-20261219.conf，自动分流；未切换策略、配置、订阅或 VPN。
- 在 MESL 节点列表分别长按香港01和香港13家宽，使用 Loon 内置“UDP 转发测试”。弹窗分别显示成功 98ms、97ms。截图的弹窗未单独标明被测节点名；节点身份依操作上下文记录。
- 证据：../../screenshots/C04-Loon-iPhone-HK01-UDP-2026-12-20-093728.png；../../screenshots/C04-Loon-iPhone-HK13-UDP-2026-12-20-093739.png。
- 边界：仅是内置探测的两个正向样本，目标和协议细节未确认；未测不支持 UDP 的节点、QUIC 业务请求或拒绝/回退路径，不能据此判定 C04 整项通过，也不证明所有节点和业务可用。

### C53：广告域名拦截有限样本（2026-12-20 09:38，设备时间）
- iPhone Loon 本机 jiakuan-test-20261219.conf，自动分流。Safari 无痕测试标签输入 pagead2.googlesyndication.com；页面呈空白。首次输入带协议地址时首字符缺失，Safari 报无效地址，该次不计测试；随后重新输入域名。
- Loon 请求记录：09:38:19 的 #3163、#3165、#3166 为 pagead2.googlesyndication.com:443，命中 DOMAIN-SUFFIX googlesyndication.com、广告拦截，REJECT，0B；09:38:20 的 #3167 页面 GET 与 #3169 favicon GET 也显示同一规则及 REJECT、0B。
- 证据：../../screenshots/C53-Loon-iPhone-Pagead2-REJECT-2026-12-20-093857.png。
- 边界：仅此一个域名的请求记录，不代表所有广告均被拦截，也未比较原配置或真实 App 广告展示；不将 C53 整项标通过或断言广告列表无问题。

### J09 韩国家宽自然回退：未完成，交接复测
本次只观察约100秒的界面状态并另做主动父组延迟测试，未完整测出自然回退或回切时间，也未验证业务新连接。该项按未完成处理；请下一位 GPT 从头复测自然回退，区分主动探测影响，并恢复策略。此前有限观察和截图仍保留，不视为该项通过。

### C50：Bilibili 页面直连有限样本（2026-12-20 09:40，设备时间）
- 设备与配置：iPhone Loon，本机 jiakuan-test-20261219.conf，自动分流；Safari 无痕测试标签访问 Bilibili，首页显示图片及内容。未切换配置、策略或订阅。
- Loon 请求记录筛选 bilibili：09:40:10.342 #3183 www.bilibili.com:443、09:40:10.679 #3186 m.bilibili.com:443，均命中 DOMAIN-SUFFIX bilibili.com、DIRECT，CONNECT 且有上下行。09:40:11.471 #3192 api.bilibili.com:443 命中 DOMAIN api.bilibili.com、Bilibili 港澳台，实际 DIRECT 且有上下行；#3207 data.bilibili.com:443 同样 DIRECT 且有上下行。
- 证据：../../screenshots/C50-Loon-iPhone-Bilibili-page-2026-12-20-094042.png；../../screenshots/C50-Loon-iPhone-Bilibili-log-2026-12-20-094103.png。
- 边界：仅本次页面及所列连接样本；未测视频播放、速度、其他国内网站，未与原机场配置同设备对照，不记 C50 全项通过。

### C51：YouTube 规则命中有限样本（2026-12-20 09:41，设备时间）
- iPhone Loon 本机 jiakuan-test-20261219.conf，自动分流；Safari 无痕测试标签访问 youtube.com，显示 YouTube 首页及“搜索视频，开启 YouTube 之旅”。未登录或播放视频；未切换配置、策略或订阅。
- Loon 记录：09:41:45.576 #3448 www.youtube.com:443 与 09:41:45.951 #3453 m.youtube.com:443 命中 DOMAIN-SUFFIX youtube.com、YouTube，节点香港01，CONNECT 且有上下行；09:41:46.374 #3457 i.ytimg.com:443 命中 DOMAIN-SUFFIX yimg.com、YouTube，香港01，CONNECT 有上下行。
- 证据：../../screenshots/C51-Loon-iPhone-YouTube-page-2026-12-20-094216.png；../../screenshots/C51-Loon-iPhone-YouTube-log-2026-12-20-094229.png。
- 边界：仅一次页面及所列请求，未测视频播放、账号操作、其他服务或原机场配置同设备对照；不能据此宣称 C51 全项通过。

### C08：Claude 请求与 DNS 记录有限样本（2026-12-20 09:42–09:43，设备时间）
- 环境：iPhone Loon 本机 jiakuan-test-20261219.conf 自动分流；Safari 无痕访问 https://claude.ai/，出现 Cloudflare “正在进行安全验证”及真人验证框，未操作验证、未登录。
- Loon 请求记录：09:42:49.740 #3512 claude.ai:443 命中 DOMAIN-SUFFIX claude.ai、Claude，实际新加坡12家宽，CONNECT 上行4.42KB、下行436.15KB；09:42:50.214 #3516 assets-proxy.anthropic.com:443 命中 DOMAIN-SUFFIX anthropic.com、Claude，实际新加坡12家宽，CONNECT 上行1.79KB、下行5.61KB。
- 重新进入 DNS 记录后以 claude 筛选，界面无匹配结果；该结果不能证明没有 DNS 查询，也不能确定上游解析位置或排除国内 DNS。
- 证据：../../screenshots/C08-Loon-iPhone-Claude-log-2026-12-20-094335.png；../../screenshots/C08-Loon-iPhone-Claude-challenge-2026-12-20-094340.png。
- 边界：仅一次请求与界面观察，未验证登录、完整业务、实际 DNS 上游、原机场同设备对照；不判定 C08 整项通过或失败。
- 补充：同一访问中的 09:42:55.715 #3535 hagen.challenges.cloudflare.com:443 命中 FINAL、国外默认→香港01，CONNECT 上行2.15KB、下行7.58KB；对应 Loon DNS 记录显示该域名通过 [测试地址已隐去] 查询，TTL 1、查看时已过期。证据：../../screenshots/C08-Loon-iPhone-Cloudflare-log-2026-12-20-094418.png、../../screenshots/C08-Loon-iPhone-Cloudflare-DNS-2026-12-20-094425.png。此记录只针对该 Cloudflare 验证域名，不证明 claude.ai 本身的 DNS 上游或完整业务可用。

### C51：Google 首页有限样本（2026-12-20 09:44–09:45，设备时间）
- iPhone Loon 本机 jiakuan-test-20261219.conf 自动分流；Safari 无痕访问 [测试地址已隐去]，显示 Google 首页，未登录、未搜索。
- Loon 请求记录：09:44:43.536 #3586 www.google.com:443 命中 DOMAIN-SUFFIX google.com、Google→香港01，CONNECT 上行10.50KB、下行750.18KB；#3591 www.gstatic.com 命中 gstatic.com、Google→香港01，有上下行。
- 证据：../../screenshots/C51-Loon-iPhone-Google-page-2026-12-20-094513.png、../../screenshots/C51-Loon-iPhone-Google-log-2026-12-20-094522.png。仅单次首页及连接样本，未验证搜索、登录、其他业务或原机场同设备对照，不判定 C51 整项通过。
- 访问后重新进入 Loon DNS 记录，以 google 筛选未见匹配项；截图 ../../screenshots/C51-Loon-iPhone-Google-DNS-empty-2026-12-20-094603.png。空结果不能证明未发生 DNS 查询或确定实际上游。

## 十一、2026-12-20 接续核对与实测

### 11.1 接手时的设备与证据边界（2026-12-20 10:22:08，北京时间）

范围固定为 2026.12.19-1（9daa3f9，指引 87bfb04）。1218 仅作历史识别。先读主报告第十、十一节及本文件末尾。保留 09:46 工作目录镜像和 08:56 原压缩包。不要用旧 report23.py 覆盖当前报告。
手机和 Mac 的日用策略不同。当前手机自动分流，174 节点，3584 规则，Proxy 台湾 01，AI 新加坡 12 家宽。09:46 的手机测试状态已变化，须复核配置文件名。Mac 日用 MESL_1，AI 与 Proxy 台湾 08 家宽，保持 OpenAI 连续。未切换配置、未刷新订阅，当前仅加了本轮临时防熄屏。韩国家宽自然接管与回切、独立新请求及同机原版对照待做。

- 交接依据为 08:56 断点、09:27 续测记录、09:46 交接、09:50 修正提示、工作目录报告和三份对话片段。21:53 起有明确任务内容。21:10 至 21:53、角色、折叠段与中间时段覆盖情况未核实。当前账号历史未找到对应原会话，桌面控制工具拒绝读取该应用。页尾草稿不作已发指令。
- 09:46 目录副本与这次接手前的工作目录逐文件一致，排除系统元数据后 570 项，含 375 张图。旧 ZIP 中 545 项清单已验。原始第十节未包含在 08:56 快照中，不能据旧脚本整篇重建。
- Mac Loon 0.6.0（1030），10:16 读取运行状态为已连接，174 节点，含 4 条韩国家宽。请求记录停止，配置、MitM、脚本插件写权限关。连接、网络测试、请求记录三项原遗留授权待验收结束核对恢复。IPv6 有全局地址，无默认或测试目标路由，L02 仍不足。未调整系统设置。
- iPhone 镜像已连接，Wi-Fi、充电。手机策略与首页为接手再观察，不能凭节点总数认定具体文件。C40、L14、C01、C04、C08、C50、C51、C53 继续限于第十节样本。尚无订阅更新许可。Stash 仍待核版本和有效配置。

### 11.2 手机当前文件实核及第十节勘误

10:25–10:28 在原机场版仪表、策略和“配置 → 所有配置文件”核对。勾选 MESL.conf，本地的 jiakuan-test-20261219.conf 与 jiakuan-test-20261218.conf 分列，均为划线云图标。原版 AI 新加坡 12 家宽，Proxy 台湾 01，PayPal 美国 14 家宽，Google 土耳其家宽，Apple、Microsoft、Bilibili 直连。未触碰同步开关。这是本批恢复目标。截图保存在原 screenshots 目录，时间、裁切与校验值见 results/continue_capture.json。首张仅有进程内时钟，不参与任何跨图计时。
- [L00-Loon-iPhone-Original-Dashboard-20261220-102541.png](../../screenshots/L00-Loon-iPhone-Original-Dashboard-20261220-102541.png)
- [L00-Loon-iPhone-Original-Policy-20261220-102605.png](../../screenshots/L00-Loon-iPhone-Original-Policy-20261220-102605.png)
- [L00-Loon-iPhone-Original-Active-20261220-102828.png](../../screenshots/L00-Loon-iPhone-Original-Active-20261220-102828.png)
- [L00-Loon-iPhone-Local-1219-20261220-102828.png](../../screenshots/L00-Loon-iPhone-Local-1219-20261220-102828.png)

对照第十节原图，保留原文便于追溯，以下数值优先。仅更正抄录，不改判定。

| 原连接 | 原文 | 图示 | 原图 |
|---|---|---|---|
| #3457 | yimg.com | ytimg.com，主机 i.ytimg.com | [YouTube 请求](../../screenshots/C51-Loon-iPhone-YouTube-log-2026-12-20-094229.png) |
| #3516 | 上行 1.79 KB | 上行 1.71 KB | [Claude 请求](../../screenshots/C08-Loon-iPhone-Claude-log-2026-12-20-094335.png) |
| #3586 | 上行 10.50 KB | 上行 19.50 KB | [Google 请求](../../screenshots/C51-Loon-iPhone-Google-log-2026-12-20-094522.png) |

### 11.3 C08、C62 扩展观察，原机场版 A 组

同一 iPhone、Wi-Fi，日用 MESL.conf 自动分流，Safari 新建无痕标签访问 https://claude.ai/cdn-cgi/trace ，仅改轮次参数。未登录或做验证。手机请求与服务端时间相近，Mac 截图时钟约快 26 秒，以下按请求编号和手机时间对应，不跨时钟相减。

| 轮次 | 手机连接及路径 | 页面及流量 | 取证 |
|---|---|---|---|
| A01 | 10:29:17.745 #5074，DOMAIN-SUFFIX claude.ai，AI → Proxy → Fallback → ⚠️ → 香港 01 | 10:29:18，YVR，loc=CA，HTTP/2，上行 2.10 KB，下行 9.82 KB | [C08-Loon-iPhone-Original-A01-Exit-20261220-103009.png](../../screenshots/C08-Loon-iPhone-Original-A01-Exit-20261220-103009.png)、[C08-Loon-iPhone-Original-A01-Log-20261220-103122.png](../../screenshots/C08-Loon-iPhone-Original-A01-Log-20261220-103122.png) |
| A02 | 重进请求记录仍为 #5074，仍有警告标记 | 10:31:33，YVR，loc=CA，累计 2.39 / 12.77 KB | [C08-Loon-iPhone-Original-A02-Exit-20261220-103212.png](../../screenshots/C08-Loon-iPhone-Original-A02-Exit-20261220-103212.png)、[C08-Loon-iPhone-Original-A02-Reused-20261220-103312.png](../../screenshots/C08-Loon-iPhone-Original-A02-Reused-20261220-103312.png) |

第二次响应有新时间戳，连接号相同，不能计第二个独立连接。筛选页停留时字节数未更新，重进后才变化。AI 显示新加坡 12 家宽，却只有 Proxy、Auto、Fallback。Proxy 显示台湾 01，却只有 Fallback、Auto。两组均无可选真实节点，见 [C08-Loon-iPhone-Original-Groups-20261220-103332.png](../../screenshots/C08-Loon-iPhone-Original-Groups-20261220-103332.png)。所有节点页面人工核对有两个同名 MESL，分别 174 和 0，后者显示下载失败。该页涉及私人资料，未截图或进入订阅详情。未点击任何更新按钮。

实际连接与保存的选择不符。重复来源名称、映射缺失、失效缓存待排查。节点名和服务端地区不能等同。暂无法从原版 AI 指定韩国 03 或新加坡 12，相同节点条件未满足。此现象在原版观察到，不能归因于 1219。Mac 时间 10:34:21 在“所有配置文件”应用 1219 本地文件，见 [L00-Loon-iPhone-Active-1219-20261220-103503.png](../../screenshots/L00-Loon-iPhone-Active-1219-20261220-103503.png)。文件“刚刚”不作订阅更新成功证据。

### 11.4 R01、J17、L16、C41 手机测试版更新前

同机 Wi-Fi，自动分流，仪表见 [L00-Loon-iPhone-Test-Dashboard-20261220-103542.png](../../screenshots/L00-Loon-iPhone-Test-Dashboard-20261220-103542.png)，181 个节点、39,067 条规则。所有节点页面只读核对，本地 7，MESL 174，订阅1 为 0，显示下载失败。与原版两个同名源不同。选择快照 [R01-Loon-iPhone-1219-Top-Before-20261220-103605.png](../../screenshots/R01-Loon-iPhone-1219-Top-Before-20261220-103605.png)、[R01-Loon-iPhone-1219-Manual-Before-20261220-103635.png](../../screenshots/R01-Loon-iPhone-1219-Manual-Before-20261220-103635.png)。

- 国外默认 → 香港 → 香港·手动 → 香港 01；香港·手动 → 香港 01。
- Claude → 新加坡家宽 → 新加坡家宽·手动，手动项选新加坡 12 家宽。OpenAI 保持台湾·无港。
- 已核对 MESL 单条菜单。客户端配置未更新，未点击全局刷新。仅接受本次用户明确开启的十分钟窗口，按实际有效来源执行。A01 和 A02 为同一无痕标签的连接复用对照，未关页重开，均不计入 J09 切换时间。

### 11.5 R01 六地真实节点，使用已有缓存

2026-12-20 Mac 时间 10:38:30 至 10:39:42。iPhone Loon 自动分流，Wi-Fi 图标持续可见，运营商仅旧记录为联通，未重新确认。窗口尚未收到开启确认，跳过更新。对香港、美国、韩国、新加坡、日本、台湾六个普通手动组分别点一次延迟测试。后四个启动相隔约 1.5 秒，可能相互争用。展开并逐屏交叠留证。手工转录的每个读数、测试发起时间和原图名见 [结果](../../results/continue_R01_iphone.json)。

| 地区 | 真实项有延迟 | 最小 / 中位 / 最大 ms | 截图 |
|---|---:|---|---|
| 香港 | 15/15 | 39 / 68 / 127 | [R01-Loon-iPhone-HK-A-20261220-103838.png](../../screenshots/R01-Loon-iPhone-HK-A-20261220-103838.png)、[R01-Loon-iPhone-HK-B-20261220-103851.png](../../screenshots/R01-Loon-iPhone-HK-B-20261220-103851.png) |
| 台湾 | 11/11 | 54 / 65 / 2714 | [R01-Loon-iPhone-TW-A-20261220-103920.png](../../screenshots/R01-Loon-iPhone-TW-A-20261220-103920.png)、[R01-Loon-iPhone-TW-JP-20261220-103923.png](../../screenshots/R01-Loon-iPhone-TW-JP-20261220-103923.png) |
| 日本 | 12/12 | 56 / 68 / 283 | 见上张及 [R01-Loon-iPhone-JP-A-20261220-103926.png](../../screenshots/R01-Loon-iPhone-JP-A-20261220-103926.png) |
| 新加坡 | 12/12 | 58 / 71 / 1019 | [R01-Loon-iPhone-SG-A-20261220-103933.png](../../screenshots/R01-Loon-iPhone-SG-A-20261220-103933.png)、[R01-Loon-iPhone-SG-KR-20261220-103936.png](../../screenshots/R01-Loon-iPhone-SG-KR-20261220-103936.png) |
| 韩国 | 4/4 | 135 / 140 / 165 | 见上张及 [R01-Loon-iPhone-KR-US-20261220-103939.png](../../screenshots/R01-Loon-iPhone-KR-US-20261220-103939.png) |
| 美国 | 15/15 | 126 / 148 / 265 | 见上张及 [R01-Loon-iPhone-US-A-20261220-103941.png](../../screenshots/R01-Loon-iPhone-US-A-20261220-103941.png) |

合计 69/69 个真实项有数字，六地各一个占位均 Failed，未出现整区无候选。台湾 01–04 为 2710/2710/2711/2714 ms，新加坡 04/09 为 1019/948 ms，须独立复核。韩国家宽 01–04 在韩国普通手动组的值为 135/144/165/136 ms。测速与后续自然回退分开，不是新请求或地区证明。韩国家宽·手动进入时为 01，见 [J09-Loon-iPhone-KR-Initial-20261220-104008.png](../../screenshots/J09-Loon-iPhone-KR-Initial-20261220-104008.png)。

### 11.6 J10a、C08，1219 默认链单次新请求

关闭 A02 测试页，在原无痕分组新建独立标签。测试版默认 Claude，未调整顶层或节点。10:41:28.078（手机）新连接 #5711，claude.ai:443，DOMAIN-SUFFIX claude.ai → Claude，实际新加坡 12 家宽，上行 2.10 KB、下行 9.79 KB。服务端 10:41:28，SIN，loc=SG，HTTP/2。[J10-Loon-iPhone-B01-SG-Exit-20261220-104229.png](../../screenshots/J10-Loon-iPhone-B01-SG-Exit-20261220-104229.png)、[J10-Loon-iPhone-B01-SG-Log-20261220-104310.png](../../screenshots/J10-Loon-iPhone-B01-SG-Log-20261220-104310.png)。与原版同手机、同 Wi-Fi、同主机和同名面板选择，但原版末级不同、间隔超过五分钟。只证明本次匿名 trace 与默认策略相符，不作同节点归因、完整业务或 DNS 结论。见 [脱敏连接表](../../results/continue_requests.json) 与 [复用检查](../../device-tools/continue_assess.py)。

韩国家宽·手动调整前 01 蓝选，03 有延迟读数。[J09-Loon-iPhone-KR-Manual-Before-20261220-104340.png](../../screenshots/J09-Loon-iPhone-KR-Manual-Before-20261220-104340.png)。后续用 03 与首选备用 01 区分，避免把同一个 01 的两条路径当成回切。

### 11.7 韩国家宽 03 独立基线

Mac 时间 10:43:46.189–46.953 选择韩国家宽·手动 03。手动项和父组均显示 03，首个直接备用为 01。见 [J09-Loon-iPhone-KR-Manual-03-20261220-104350.png](../../screenshots/J09-Loon-iPhone-KR-Manual-03-20261220-104350.png)、[J09-Loon-iPhone-KR-Parent-03-20261220-104438.png](../../screenshots/J09-Loon-iPhone-KR-Parent-03-20261220-104438.png)。10:45:36.737–38.071 将手机 Claude 由新加坡家宽切至韩国家宽，见 [J09-Loon-iPhone-Claude-Before-20261220-104531.png](../../screenshots/J09-Loon-iPhone-Claude-Before-20261220-104531.png)、[J09-Loon-iPhone-Claude-KR-20261220-104542.png](../../screenshots/J09-Loon-iPhone-Claude-KR-20261220-104542.png)。未改手机 OpenAI、国外默认或韩国普通手动组。

关闭本轮 B01 测试标签，新建无痕页，访问同一 Claude trace。手机 10:45:49.560 新连接 #5770，Claude → 韩国 03 家宽，上行 2.10 KB、下行 9.82 KB。响应 loc=KR，colo=NRT，HTTP/2。colo 为服务边缘机房代码，不能代替出口地区。前一条 #5711 此时显示结束，241.08 s 为记录时长，不是页面打开时间。见 [J09-Loon-iPhone-B02-KR-Exit-20261220-104631.png](../../screenshots/J09-Loon-iPhone-B02-KR-Exit-20261220-104631.png)、[J09-Loon-iPhone-B02-KR-TS-20261220-104632.png](../../screenshots/J09-Loon-iPhone-B02-KR-TS-20261220-104632.png)、[J09-Loon-iPhone-B02-KR-Log-20261220-104720.png](../../screenshots/J09-Loon-iPhone-B02-KR-Log-20261220-104720.png)。

取证说明：A01、A02 和 B01 的 ts 来自采集时本机只读 OCR 输出，图片为避免 IP 只保留从 colo 起的部分，无法由该图回查原始 ts。自 B02 起另裁时间戳所在窄条。第 11.3 节以末级不符实际观察为限，AI 的显示末级与同层组名不能直接作为同一类 ID 比对。

### 11.8 韩国家宽自然观察 P1，先做无手工探测的界面试验

初始 [J09-Loon-iPhone-P1-KR03-Before-20261220-104814.png](../../screenshots/J09-Loon-iPhone-P1-KR03-Before-20261220-104814.png)。Mac 本地时钟 10:48:23.901 至 10:48:24.891 内仅将“韩国家宽·手动”由 03 切到“韩国·无可用节点”，见 [J09-Loon-iPhone-P1-Placeholder-20261220-104831.png](../../screenshots/J09-Loon-iPhone-P1-Placeholder-20261220-104831.png)。手机 Claude 保持韩国家宽，其余组、VPN、订阅不动。父组事先展开，只滚动到原有的位置。自该切换动作发起计时，截图保存时间取自同一台 Mac，记录每次抓图开始时间及耗时。后缀 t 只用于文件排序，计算取 results/continue_capture.json 的 local_start。该阶段不点击任何测速，不主动发浏览器请求。后台应用和客户端内部周期检查仍可运行。界面试验不替代独立请求试验。

- 超过上轮约 100 秒窗口。+104.132 秒与 +122.5 秒父组仍蓝选手动、摘要仍指向占位，见 [J09-Loon-iPhone-P1-100s-20261220-105008.png](../../screenshots/J09-Loon-iPhone-P1-100s-20261220-105008.png)、[J09-Loon-iPhone-P1-Parent-t122-20261220-105026.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t122-20261220-105026.png)。不能由界面状态断言两分钟业务失败，也未手动测速。

- 中途观察到四个节点的缓存延迟值变化。+24 秒图为 101/142/167/172 ms，+242 秒图为 95/119/204/169 ms。父组“手动”同为 154 ms，摘要仍指向占位。没有点击延迟测试，后台更新来源不明。对照 [J09-Loon-iPhone-P1-Parent-t023-20261220-104848.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t023-20261220-104848.png)、[J09-Loon-iPhone-P1-Parent-t242-20261220-105226.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t242-20261220-105226.png)。
- 备份核查发现 10:51:11 采集与压缩同时进行，压缩包自身文件校验通过，但采集索引的 t166 比图片多一项，原图在工作目录完整。已用同一写锁保护采集与压缩，并加索引、图片和 SHA-256 三方检查。10:51:39、10:51:51 新包均已补齐，以新包为准。

### 11.9 韩国家宽 P1 的无手动测速观察和首次网页请求

从发起切换 +24.202 到 +377.897 秒，共 25 张序列采样图均指向“手动 → 韩国·无可用节点”。最后一帧 [J09-Loon-iPhone-P1-Parent-t377-20261220-105441.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t377-20261220-105441.png)，离开策略页再进入约 +397.9 秒也相同，见 [J09-Loon-iPhone-P1-Reentry-20261220-105501.png](../../screenshots/J09-Loon-iPhone-P1-Reentry-20261220-105501.png)。原始截图索引在 results/continue_capture.json ，分段输入和保守时间窗复算分别在 results/continue_korea_input.json 和 results/continue_korea.json 。采样间隔有变化，未推断帧间行为。

在 Mac 10:55:34.398 至 .956 发起 P101（相对起点 +430.497 秒），关掉本轮 B02 标签后新建无痕页，单次访问同一 Claude trace。[J09-Loon-iPhone-P101-Log-20261220-105748.png](../../screenshots/J09-Loon-iPhone-P101-Log-20261220-105748.png) 显示下列两条手机记录，均为 claude.ai:443 命中 DOMAIN-SUFFIX,claude.ai,Claude。

- 手机 10:55:08.874，#6217，末级为“韩国·无可用节点”，红色 CONNECT，持续 10.01 秒，收发均为 0 B。故障后过了约七分钟，首个受控业务连接仍实际命中占位。
- 手机 10:55:18.888，#6223，末级为韩国 01 家宽，绿色 CONNECT，上行 2.10 KB、下行 9.82 KB。服务端时间为 10:55:19，loc=KR、colo=NRT、HTTP/2、TLS 1.3。见 [J09-Loon-iPhone-P101-TS-20261220-105603.png](../../screenshots/J09-Loon-iPhone-P101-TS-20261220-105603.png)、[J09-Loon-iPhone-P101-Exit-20261220-105602.png](../../screenshots/J09-Loon-iPhone-P101-Exit-20261220-105602.png)。切到占位后 +582.334 秒的截图中父组已蓝选韩国 01，手动行显示 Failed，见 [J09-Loon-iPhone-P1-After-Request-20261220-105806.png](../../screenshots/J09-Loon-iPhone-P1-After-Request-20261220-105806.png)。

两次连接开始相隔 10.014 秒，属于同一次网页操作。无法判断 Safari 与 Loon 谁负责重试。10.01 秒是首条连接的失败时长，不能当作从注入到切换或从恢复到回切的耗时。手机与 Mac 时钟存在约 26 秒差值，各用同一时基作差。只确认一次同区备用落地，未在本轮做每 5 至 10 秒的新连接连续抽样，未验证 Claude 对话功能。

### 11.10 韩国家宽 P2 自然恢复观察起点

中间有操作空档，未经观测的时间不计回切。重新核实手动仍为单占位 [J09-Loon-iPhone-P2-Manual-Before-20261220-110919.png](../../screenshots/J09-Loon-iPhone-P2-Manual-Before-20261220-110919.png)，父组仍蓝选备用 01，见 [J09-Loon-iPhone-P2-Parent-Before-20261220-111022.png](../../screenshots/J09-Loon-iPhone-P2-Parent-Before-20261220-111022.png)。Mac 11:10:49.630 至 11:10:50.092 仅将手动选择恢复到韩国 03，见 [J09-Loon-iPhone-P2-Restore03-20261220-111056.png](../../screenshots/J09-Loon-iPhone-P2-Restore03-20261220-111056.png)。没有重连、切配置或手动测速，父组首帧约 +20 秒仍是 01，见 [J09-Loon-iPhone-P2-Parent-t019-20261220-111109.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t019-20261220-111109.png)。

第 +107.099 秒 [J09-Loon-iPhone-P2-Parent-t106-20261220-111236.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t106-20261220-111236.png)、超过五分钟 [J09-Loon-iPhone-P2-Parent-t302-20261220-111552.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t302-20261220-111552.png)、超过七分半 [J09-Loon-iPhone-P2-Parent-t452-20261220-111822.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t452-20261220-111822.png) 仍显示备用 01，手动为 Failed。+318 秒 [J09-Loon-iPhone-P2-Parent-t317-20261220-111607.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t317-20261220-111607.png) 和 +332 秒 [J09-Loon-iPhone-P2-Parent-t332-20261220-111622.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t332-20261220-111622.png) 之间可见 01 延迟从 118 变成 150 ms。仅说明显示值更新。

补记 P1 的时间界线。除序列图外还有两张中途单采，+94.975、+104.132 秒。四节点缓存变化的相邻观测为 +213.255 秒 [J09-Loon-iPhone-P1-Parent-t212-20261220-105157.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t212-20261220-105157.png) 和 +227.428 秒 [J09-Loon-iPhone-P1-Parent-t227-20261220-105211.png](../../screenshots/J09-Loon-iPhone-P1-Parent-t227-20261220-105211.png)。两条连接在 results/continue_requests.json 里共享导航编号 P101。

### 11.11 P2 十分钟后与新连接对照，用户临时取用手机前保存

未手动测速、未切换配置、未重连。40 帧的父组均蓝选韩国 01，末帧 +603.121 秒 [J09-Loon-iPhone-P2-Parent-t602-20261220-112052.png](../../screenshots/J09-Loon-iPhone-P2-Parent-t602-20261220-112052.png)。重进界面 +623.905 秒 [J09-Loon-iPhone-P2-Reentry-20261220-112113.png](../../screenshots/J09-Loon-iPhone-P2-Reentry-20261220-112113.png) 仍同。以下两次各自关闭前一张测试标签并新建无痕页。时间偏移以同一 Mac 上恢复 03 的动作发起至按回车发起计算。

- +752.158 秒，手机 11:22:56.382 新连接 #7103，Claude → 韩国 01 家宽，上行 2.10 KB、下行 9.82 KB，loc=KR、colo=NRT。[J09-Loon-iPhone-P201-Log-20261220-112450.png](../../screenshots/J09-Loon-iPhone-P201-Log-20261220-112450.png)、[J09-Loon-iPhone-P201-TS-20261220-112345.png](../../screenshots/J09-Loon-iPhone-P201-TS-20261220-112345.png)、[J09-Loon-iPhone-P201-Exit-20261220-112344.png](../../screenshots/J09-Loon-iPhone-P201-Exit-20261220-112344.png)。
- +869.908 秒父组已回手动 03，手动行 143 ms，见 [J09-Loon-iPhone-P2-After-P201-20261220-112519.png](../../screenshots/J09-Loon-iPhone-P2-After-P201-20261220-112519.png)。
- +914.580 秒，手机 11:25:38.875 新连接 #7322，Claude → 韩国 03 家宽，上行 2.10 KB、下行 9.80 KB，loc=KR、colo=KIX。[J09-Loon-iPhone-P202-Log-20261220-112657.png](../../screenshots/J09-Loon-iPhone-P202-Log-20261220-112657.png)、[J09-Loon-iPhone-P202-TS-20261220-112629.png](../../screenshots/J09-Loon-iPhone-P202-TS-20261220-112629.png)、[J09-Loon-iPhone-P202-Exit-20261220-112629.png](../../screenshots/J09-Loon-iPhone-P202-Exit-20261220-112629.png)。

这一轮确认未手动探测情况下出现回切，并有两个新连接分别落在备用与目标。不能把最后一次取样时间当成精确回切耗时，不能区分首次请求唤醒与后台周期性检查。这是先静置再发请求的韩国补测，未代替原 J09 香港与 J10 新加坡连续负载流程。按原矩阵，超过十分钟记实，不据此判定严重故障或整项通过。

### 11.12 原机场与 1219 同机往返，C08、C62、J10a 扩展对照

用户短时取用手机后确认未更改配置。iPhone Wi-Fi，Loon 同一实例。重新打开见父组韩国家宽仍手动 03 [J09-Loon-iPhone-P2-Resume-20261220-113645.png](../../screenshots/J09-Loon-iPhone-P2-Resume-20261220-113645.png)。11:37:02 将韩国家宽·手动 03 恢复 01，见 [C08-Loon-iPhone-AB-KR03-Before-20261220-113655.png](../../screenshots/C08-Loon-iPhone-AB-KR03-Before-20261220-113655.png) 和 [C08-Loon-iPhone-AB-KR01-Restored-20261220-113708.png](../../screenshots/C08-Loon-iPhone-AB-KR01-Restored-20261220-113708.png)。11:37:38 恢复 Claude 的新加坡家宽，见 [C08-Loon-iPhone-AB-Claude-Before-20261220-113733.png](../../screenshots/C08-Loon-iPhone-AB-Claude-Before-20261220-113733.png)、[C08-Loon-iPhone-B03-Group-20261220-113743.png](../../screenshots/C08-Loon-iPhone-B03-Group-20261220-113743.png)。重开上轮无痕测试标签 p202 时已有新时间戳，#8249 11:37:45.205 属于该页，loc=SG，见 [C08-Loon-iPhone-B03-Resume-Exit-20261220-113821.png](../../screenshots/C08-Loon-iPhone-B03-Resume-Exit-20261220-113821.png)、[C08-Loon-iPhone-B03-Resume-TS-20261220-113821.png](../../screenshots/C08-Loon-iPhone-B03-Resume-TS-20261220-113821.png)。该条不纳入三次手工导航。

以下三次均从同一个 iPhone Safari 关闭上轮专用标签再新建无痕页，访问 claude.ai 的同一 trace 路径，仅查询标记不同，没有手动测速、重新加载订阅或改规则。按 iPhone 日志时钟比对。

| 轮次 | 手机时间与编号 | 命中及实际末级 | 出口与边缘机房 | 上行 / 下行 | 截图 |
|---|---|---|---|---|---|
| B03 1219 | 11:38:50.271 #8287 | Claude → 新加坡 12 家宽 | SG / SIN | 1.98 / 6.12 KB | [C08-Loon-iPhone-B03-Log-20261220-113958.png](../../screenshots/C08-Loon-iPhone-B03-Log-20261220-113958.png)、[C08-Loon-iPhone-B03-TS-20261220-113921.png](../../screenshots/C08-Loon-iPhone-B03-TS-20261220-113921.png)、[C08-Loon-iPhone-B03-Exit-20261220-113921.png](../../screenshots/C08-Loon-iPhone-B03-Exit-20261220-113921.png) |
| A03 原机场 | 11:41:19.421 #8340 | AI → Proxy → Fallback → ⚠️ → 香港 01 | CA / YVR | 2.10 / 9.82 KB | [C08-Loon-iPhone-A03-Log-20261220-114212.png](../../screenshots/C08-Loon-iPhone-A03-Log-20261220-114212.png)、[C08-Loon-iPhone-A03-TS-20261220-114150.png](../../screenshots/C08-Loon-iPhone-A03-TS-20261220-114150.png)、[C08-Loon-iPhone-A03-Exit-20261220-114150.png](../../screenshots/C08-Loon-iPhone-A03-Exit-20261220-114150.png) |
| B04 1219 | 11:43:26.053 #8553 | Claude → 新加坡 12 家宽 | SG / SIN | 2.10 / 9.82 KB | [C08-Loon-iPhone-B04-Log-20261220-114419.png](../../screenshots/C08-Loon-iPhone-B04-Log-20261220-114419.png)、[C08-Loon-iPhone-B04-TS-20261220-114357.png](../../screenshots/C08-Loon-iPhone-B04-TS-20261220-114357.png)、[C08-Loon-iPhone-B04-Exit-20261220-114357.png](../../screenshots/C08-Loon-iPhone-B04-Exit-20261220-114357.png) |

Mac 11:40:48 应用原版，见 [C08-Loon-iPhone-A03-Profile-20261220-114055.png](../../screenshots/C08-Loon-iPhone-A03-Profile-20261220-114055.png)、[C08-Loon-iPhone-A03-Groups-20261220-114115.png](../../screenshots/C08-Loon-iPhone-A03-Groups-20261220-114115.png)。AI 面板显示新加坡 12 家宽，列表仅 Proxy、Auto、Fallback。Proxy 面板显示台湾 01，列表仅 Fallback、Auto。两组均未见直接的节点选项。11:42:59 重新应用本地 1219，初图 [C08-Loon-iPhone-B04-Profile-20261220-114304.png](../../screenshots/C08-Loon-iPhone-B04-Profile-20261220-114304.png) 尚无蓝勾，后图 [C08-Loon-iPhone-B04-Active-20261220-114311.png](../../screenshots/C08-Loon-iPhone-B04-Active-20261220-114311.png) 有蓝勾。[C08-Loon-iPhone-B04-Group-20261220-114324.png](../../screenshots/C08-Loon-iPhone-B04-Group-20261220-114324.png) 只能读到新加坡家宽 → 手动及截断的节点名，末级按日志认定。

首尾 275.782 秒，中间分别相隔 149.150 与 126.632 秒。原版 A01 现象在独立的 A03 中重现。异常跟随原版配置，1219 前后两次目标均为新加坡 12，说明该时间附近 1219 上该节点可用。原版无该可见候选，仍不能称同一节点严格 A/B。香港 01 是日志显示名，CA 是服务端国家标记，未证实为什么两者不同。组警告与两个同名来源各自是线索，尚不足以确认因果。切换配置和节点来源同时改变，原服务商与 1219 的规则名也不同。此次未测登录会话或对话功能。

### 11.13 原机场 A04，只读追查 #8340 所经过的组

前提沿用 11.12，Mac 11:47:02.568 在同一 iPhone 重新应用日用 MESL.conf（[C08-Loon-iPhone-A04-Profile-20261220-114708.png](../../screenshots/C08-Loon-iPhone-A04-Profile-20261220-114708.png)）。11:47 至 11:56 逐组长按查看编辑详情、滚到清单底部，再点左上角取消。对 AI 打开一次“添加”下的可用策略列表，再点返回。全程未勾选成员、未保存编辑、未测速或更新来源。只保存测试区域，地址附行不入图。本轮无新的业务请求。

| 组 | 编辑详情中显示的成员，按顺序 | 其他界面信息 | 证据 |
|---|---|---|---|
| AI | Proxy、Auto、Fallback、MESL(0) | 策略首页曾显示新加坡 12 家宽，实际展开无这个候选，见 11.12 | [C08-Loon-iPhone-A04-AI-Title-20261220-114753.png](../../screenshots/C08-Loon-iPhone-A04-AI-Title-20261220-114753.png)、[C08-Loon-iPhone-A04-AI-Members-20261220-114751.png](../../screenshots/C08-Loon-iPhone-A04-AI-Members-20261220-114751.png) |
| Proxy | Fallback、Auto、MESL(0) | 首页曾显示台湾 01，实际展开无这个候选 | [C08-Loon-iPhone-A04-Proxy-Title-20261220-115259.png](../../screenshots/C08-Loon-iPhone-A04-Proxy-Title-20261220-115259.png)、[C08-Loon-iPhone-A04-Proxy-Members-20261220-115256.png](../../screenshots/C08-Loon-iPhone-A04-Proxy-Members-20261220-115256.png) |
| Fallback | MESL(0) | 测试间隔 600、最大超时 3000 | [C08-Loon-iPhone-A04-Fallback-Title-20261220-115454.png](../../screenshots/C08-Loon-iPhone-A04-Fallback-Title-20261220-115454.png)、[C08-Loon-iPhone-A04-Fallback-Members-20261220-115459.png](../../screenshots/C08-Loon-iPhone-A04-Fallback-Members-20261220-115459.png)、[C08-Loon-iPhone-A04-Fallback-Timing-20261220-115457.png](../../screenshots/C08-Loon-iPhone-A04-Fallback-Timing-20261220-115457.png) |
| Auto | MESL(0) | 测试间隔 600、容差 50 | [C08-Loon-iPhone-A04-Auto-Title-20261220-115556.png](../../screenshots/C08-Loon-iPhone-A04-Auto-Title-20261220-115556.png)、[C08-Loon-iPhone-A04-Auto-Members-20261220-115601.png](../../screenshots/C08-Loon-iPhone-A04-Auto-Members-20261220-115601.png)、[C08-Loon-iPhone-A04-Auto-Timing-20261220-115558.png](../../screenshots/C08-Loon-iPhone-A04-Auto-Timing-20261220-115558.png) |

Auto 和 Fallback 均显示 N/A，依次点左侧展开，向下箭头可见，两者均无可见节点。见 [C08-Loon-iPhone-A04-Empty-20261220-115353.png](../../screenshots/C08-Loon-iPhone-A04-Empty-20261220-115353.png)、[C08-Loon-iPhone-A04-Expanded-20261220-115423.png](../../screenshots/C08-Loon-iPhone-A04-Expanded-20261220-115423.png)。原版的间隔数字不能套用在 1219 的 300 秒家宽组上。

AI 的可用策略选择页可以同时看到同名 MESL(174) 与 MESL(0)，两行右侧均有蓝勾。证据是同一静止画面分三次裁取的行标题及右侧标记 [C08-Loon-iPhone-A04-AI-PickerLive-20261220-115148.png](../../screenshots/C08-Loon-iPhone-A04-AI-PickerLive-20261220-115148.png)、[C08-Loon-iPhone-A04-AI-PickerZero-20261220-115150.png](../../screenshots/C08-Loon-iPhone-A04-AI-PickerZero-20261220-115150.png)、[C08-Loon-iPhone-A04-AI-PickerChecks-20261220-115152.png](../../screenshots/C08-Loon-iPhone-A04-AI-PickerChecks-20261220-115152.png)。未取得客户端内部来源标识，无法用蓝勾证明两者都产生了有效节点。

沿 AI → Proxy → Fallback 的实际链，现在可以确认原版这几个组缺少可见的目标叶节点，存在标题、可用成员、实际请求三者不一致的现象。#8340 经警告后到香港 01，提示不能把空组当作已阻断。现有证据不能区分按显示名解析、订阅内容、缓存或选择状态的影响，也无法解释 CA 的出口标记。待用不改原件的单变量试验确认。

### 11.14 J17、L16、C41 订阅窗口 U01，iPhone 1219

用户确认后台已经开启，余 9 分钟。按 Mac 北京时间提前截止到 12:07。只在 1219 本地测试文件的现有有效来源 MESL 上长按 → 更新，未触碰全局刷新、配置更新、原机场和 Mac。矩阵写“订阅1”，本机名为订阅1 的条目是先前留存的 0 节点项并显示下载失败。为测试正在承担业务的来源，本次仅更新有 174 节点的 MESL。不能作为占位项恢复的证据。

1. 11:58:04 为准备本地副本临时关闭“创建时启用 iCloud”。按用户新指示先测订阅，在 11:58:31 恢复开关。未动总同步开关、未建副本。11:58:48.535 应用 1219，[J17-Loon-iPhone-U01-Active-20261220-115856.png](../../screenshots/J17-Loon-iPhone-U01-Active-20261220-115856.png) 尚未出现蓝勾，后续 [J17-Loon-iPhone-U01-Checked-20261220-115911.png](../../screenshots/J17-Loon-iPhone-U01-Checked-20261220-115911.png) 明确有勾、新建同步已复原，1219 本身未启云同步。
2. 先记录选择、核查自动分流。本机 Wi-Fi 图标可见。触发前仪表总计 181 节点，39,067 条规则，来源列表本地 7、MESL 174。R01 前测见 11.5。操作使用 Mac 时间，连接时间用手机本地时间。不能跨时钟直接算操作耗时。
3. 12:00:49.208–49.556 第一次点更新。回看仍为 174，没有在详情中找到可核对的上次成功时刻。有效来源详情中服务器 DNS 显示“可选”，未见强制填值，未改动。12:03:47.106–47.614 第二次点同一条，观察瞬时状态。白名单提取 42 帧，菜单期 6 帧，来源标题出现后 36 帧中 35 帧识别到 174，最早一帧没识别到。此现象也可能来自过渡动画或识别差异，不能证明网络应答。识别到的“下载失败”位于另一条订阅1 下方。有效项无可核验的成功回执、TLS 报错或返回码。未保存来源页面，见[脱敏记录](../../results/continue_subscription.json)。窗口内只做两次上述单条操作，后续查证不再刷新。
4. 12:04:35 仪表仍为 181 和 39,067。四个组没有观察到选择丢失。证据 [J17-Loon-iPhone-U01-AfterDash-20261220-120435.png](../../screenshots/J17-Loon-iPhone-U01-AfterDash-20261220-120435.png)、[J17-Loon-iPhone-U01-Pre-20261220-115948.png](../../screenshots/J17-Loon-iPhone-U01-Pre-20261220-115948.png)、[J17-Loon-iPhone-U01-PreManual-20261220-115959.png](../../screenshots/J17-Loon-iPhone-U01-PreManual-20261220-115959.png)、[J17-Loon-iPhone-U01-PostManual-20261220-120500.png](../../screenshots/J17-Loon-iPhone-U01-PostManual-20261220-120500.png)、[J17-Loon-iPhone-U01-Post-20261220-120514.png](../../screenshots/J17-Loon-iPhone-U01-Post-20261220-120514.png)、[J17-Loon-iPhone-U01-PostFull-20261220-120522.png](../../screenshots/J17-Loon-iPhone-U01-PostFull-20261220-120522.png)。最后一张补充前一张裁切未含的 Claude 行。

| 选择 | 操作前 | 操作后 |
|---|---|---|
| 香港·手动 | 香港 01 | 香港 01 |
| 新加坡家宽·手动 | 新加坡 12 家宽 | 新加坡 12 家宽 |
| 国外默认 | 香港 → 香港·手动 → 香港 01 | 同前 |
| Claude | 新加坡家宽 → 新加坡家宽·手动 | 同前，列表末尾截断，另有手动组图及连接核验 |

5. 关闭本轮 B04 自建无痕页，新建 U01 请求 claude.ai 的 trace。手机 12:05:37.792 新连接 #8905 匹配 DOMAIN-SUFFIX，Claude → 新加坡 12 家宽，上传 2.10 KB、下载 9.79 KB。页面时间 12:05:38，SIN、SG、HTTP/2、TLS 1.3。见 [J17-Loon-iPhone-U01-Log-20261220-120632.png](../../screenshots/J17-Loon-iPhone-U01-Log-20261220-120632.png)、[J17-Loon-iPhone-U01-TS-20261220-120608.png](../../screenshots/J17-Loon-iPhone-U01-TS-20261220-120608.png)、[J17-Loon-iPhone-U01-Exit-20261220-120608.png](../../screenshots/J17-Loon-iPhone-U01-Exit-20261220-120608.png)。只验证一次新请求。未使用任何登录操作。

结论限于这次单条更新操作前后，四组选中项、计数和上述请求均保留或符合预期。能从缓存取到 174 条与服务端实际成功更新是两件事。J17、C41 仍欠成功应答或新内容证据。L16 未覆盖重下配置，也不能据此覆盖先前 Mac 的 TLS 失败。

#### 11.14.1 U01 补充，资源页时间与警告日志

12:08 返回“配置 → 外部资源”，只读。[J17-Loon-iPhone-U01-ResourceTitle-20261220-120856.png](../../screenshots/J17-Loon-iPhone-U01-ResourceTitle-20261220-120856.png)、[J17-Loon-iPhone-U01-ResourceTime-20261220-120853.png](../../screenshots/J17-Loon-iPhone-U01-ResourceTime-20261220-120853.png)、[J17-Loon-iPhone-U01-OtherStatus-20261220-120859.png](../../screenshots/J17-Loon-iPhone-U01-OtherStatus-20261220-120859.png) 仅保留标题、状态和相对时间。有效项显示“4 分钟前”，另一项显示红字“资源异常”。这把结果从“仅看到数量保留”补强到“客户端显示近期更新时间、有效项未标异常且选择和请求保留”。首次打开该页的时刻与第二次单条操作相差约四分钟。相对时间可能按进入页面时计算，有分钟级取整，不能认定两次都成功，无法据此证明重新下载了不同内容。展示下载进度、提示失效资源均关闭，订阅节点自动更新每 24 小时，[J17-Loon-iPhone-U01-ResourceSettings-20261220-120944.png](../../screenshots/J17-Loon-iPhone-U01-ResourceSettings-20261220-120944.png)。保持设置。

手机调试日志等级原为 Warning，未改、未导出。只读当日 08:37:00 起的一份日志，按设备时钟找附近条目。11:59:39.094、12:00:29.202、12:03:27.269 三条 DNS 空响应的下一行经 OCR 小写去空格后相同。第一条在操作前，后两条分别在相应单条操作后约 6 秒。三条均未明确指向有效来源下载。仅在本机内存与外部资源摘要所示手机来源主机、Mac 三份既有配置中的来源主机及缓存的 174 条节点地址作末尾比对。手机有效来源主机与 Mac 来源主机相同，不能据此断言路径、凭据、缓存完全相同。三条警告与其均未匹配，容忍少量识别误差后仍无匹配。另在 12:05:37.799 看见新加坡无可用节点相关的拒绝连接警告，未据此判定同时段的实际 SG12 连接失败。相关输出在[同一份脱敏记录](../../results/continue_subscription.json)。未见可归属本次更新的 HTTP 结果，不能排除截断、识别误差、日志不记成功或警告针对其他资源。未再次刷新。

### 11.15 A05、D01、D02，原机场异常的同机复制与停用对照

Loon iPhone、Wi-Fi、同一台设备、同一目标。每轮只关闭本轮创建的无痕标签，再新开独立标签访问 claude.ai 的 trace。各次都没有刷新订阅。请求编号和手机时间见下，截图及操作时间用 Mac 本地时钟。  

| 操作 | 连接 | 确认路径 | 结果 | 证据 |
|---|---|---|---|---|
| A05 更新窗口后应用原机场 | 12:18:05.413 #9172 | AI → Proxy → Fallback → ⚠️ → 香港 01 | 12:18:05 CA / YVR，上下行 2.10 / 9.82 KB | [C08-Loon-iPhone-A05-Log-20261220-121902.png](../../screenshots/C08-Loon-iPhone-A05-Log-20261220-121902.png)、[C08-Loon-iPhone-A05-TS-20261220-121836.png](../../screenshots/C08-Loon-iPhone-A05-TS-20261220-121836.png)、[C08-Loon-iPhone-A05-Exit-20261220-121836.png](../../screenshots/C08-Loon-iPhone-A05-Exit-20261220-121836.png) |
| D01 仅复制原机场到本地 | 12:22:04.061 #9234 | 同上 | 12:22:04 CA / YVR，2.10 / 9.82 KB | [C08-Loon-iPhone-D01-Log-20261220-122259.png](../../screenshots/C08-Loon-iPhone-D01-Log-20261220-122259.png)、[C08-Loon-iPhone-D01-TS-20261220-122234.png](../../screenshots/C08-Loon-iPhone-D01-TS-20261220-122234.png)、[C08-Loon-iPhone-D01-Exit-20261220-122234.png](../../screenshots/C08-Loon-iPhone-D01-Exit-20261220-122234.png) |
| D02 仅停用 D01 空来源 | 12:26:09.472 #9264 | 同上 | 12:26:10 CA / YVR，2.10 / 9.82 KB | [C08-Loon-iPhone-D02-Log-20261220-122703.png](../../screenshots/C08-Loon-iPhone-D02-Log-20261220-122703.png)、[C08-Loon-iPhone-D02-TS-20261220-122639.png](../../screenshots/C08-Loon-iPhone-D02-TS-20261220-122639.png)、[C08-Loon-iPhone-D02-Exit-20261220-122639.png](../../screenshots/C08-Loon-iPhone-D02-Exit-20261220-122639.png) |

- A05 12:17:16.408 应用原日用配置，AI 仍显示新加坡 12 家宽、Proxy 台湾 01，展开只有前述子组。[C08-Loon-iPhone-A05-Profile-20261220-121723.png](../../screenshots/C08-Loon-iPhone-A05-Profile-20261220-121723.png)、[C08-Loon-iPhone-A05-Groups-20261220-121754.png](../../screenshots/C08-Loon-iPhone-A05-Groups-20261220-121754.png)、[C08-Loon-iPhone-A05-AIChoices-20261220-121759.png](../../screenshots/C08-Loon-iPhone-A05-AIChoices-20261220-121759.png)。前述 1219 有效来源单条更新操作未使原件的症状消失。原件的来源是否随之更新未知。
- D01 获准仅做手机本地副本。12:19:48 关闭“创建时启用 iCloud”、12:20:02 复制当前配置。确认灰云，12:20:29 将新建选项恢复为开，副本命名 audit-1219-source.lcf，12:21:14 应用。总同步开关未动。[C08-Loon-iPhone-D01-LocalOnly-20261220-121954.png](../../screenshots/C08-Loon-iPhone-D01-LocalOnly-20261220-121954.png)、[C08-Loon-iPhone-D01-Created-20261220-122021.png](../../screenshots/C08-Loon-iPhone-D01-Created-20261220-122021.png)、[C08-Loon-iPhone-D01-LocalName-20261220-122105.png](../../screenshots/C08-Loon-iPhone-D01-LocalName-20261220-122105.png)、[C08-Loon-iPhone-D01-Active-20261220-122120.png](../../screenshots/C08-Loon-iPhone-D01-Active-20261220-122120.png)。未改组和来源前，AI 蓝选 Proxy、Proxy 蓝选 Fallback，[C08-Loon-iPhone-D01-Defaults-20261220-122155.png](../../screenshots/C08-Loon-iPhone-D01-Defaults-20261220-122155.png)。复制后没有沿用日用面板两条末级名称，但没有消除备用链警告。文件扩展名不同，未取得副本与原件逐字节相同的证明。
- D02 在副本节点页核实两行均为 MESL，上方 174、下方 0 且显示下载失败。12:24:29.559 只对下方 0 行点“禁用”，复查菜单变为“启用”。未对有效项做更新、停用、删除操作。[C08-Loon-iPhone-D02-Counts-20261220-122503.png](../../screenshots/C08-Loon-iPhone-D02-Counts-20261220-122503.png) 仪表仍 174 个节点、3,584 条规则。[C08-Loon-iPhone-D02-AI-20261220-122547.png](../../screenshots/C08-Loon-iPhone-D02-AI-20261220-122547.png)、[C08-Loon-iPhone-D02-NA-20261220-122600.png](../../screenshots/C08-Loon-iPhone-D02-NA-20261220-122600.png) 仍无 AI 直接叶节点，Auto、Fallback 仍为 N/A。实测未见警告或出口变化。**单独停用同名空项不足以修复本例。** 还需区分名冲突、组引用、重载、原有选择和客户端缓存。三次响应只验证路由，不能以 CA 反推节点实体位置或断言模型会话可用。

### 11.16 D03 中止，保存已禁用来源的别名会触发下载

仅在本地诊断副本，对 D02 下方已禁用、0 节点的同名行试填唯一别名。第一份未保存草稿因识别不一致取消。复核时可见地址文字及六个已识别选项未见文本差异，别名输入框人工核对为 audit0。镜像帧的像素值并不完全相同，不能据像素证明文件等价。12:30:44.024 在该编辑页点保存，Loon 弹出“下载订阅资源失败”及 HTTP 403 Forbidden，见仅裁错误文字的 [C08-Loon-iPhone-D03-Forbidden-20261220-123203.png](../../screenshots/C08-Loon-iPhone-D03-Forbidden-20261220-123203.png)。

**窗口外意外请求。** 先前误以为已禁用且“更新禁用资源”关闭时，只改别名不会引发下载。此处实际发生下载请求并收到拒绝响应。不能据此判定谁返回的 403，不能列为窗口内的第三个刷新样本，也不将它归因到有效来源或上次的 TLS 失败。已告知用户，未重试。关闭提示后点取消、确认放弃编辑，重新核对上下行均仍为 MESL，上 174、下 0。后续在没有新明确窗口时，不在来源编辑页保存任何字段，不重新启用失败行。仅可在未应用的本地副本检查离线文本可编辑性并审查变更边界，不能用重试绕过窗口。

### 11.17 D04、D05，在未应用的本地副本排除来源重名

12:34:22 切回 1219。[C08-Loon-iPhone-D03-Leave-20261220-123430.png](../../screenshots/C08-Loon-iPhone-D03-Leave-20261220-123430.png) 仍在加载，[C08-Loon-iPhone-D03-Left-20261220-123442.png](../../screenshots/C08-Loon-iPhone-D03-Left-20261220-123442.png) 才有 1219 蓝勾。长按未应用的本地 audit-1219-source.lcf → 编辑，仅查看本地配置文本。第 17、18 行分别是启用与停用的两个同名来源。仅选第 18 行等号前四个字符，改为 zero，保留 enabled=false。未重写地址、选项或组引用。12:38:03 保存，确认 1219 仍为当前配置，重新打开文本复核。第 17 行保留 MESL 且启用，第 18 行变为 zero 且停用，第 21、22 行 Proxy、AI 仍指向 MESL。截图只裁行首与组名，未保存地址。OCR 部分字符跨帧有差异，非文件级哈希对照。

- [C08-Loon-iPhone-D04-L17-20261220-123619.png](../../screenshots/C08-Loon-iPhone-D04-L17-20261220-123619.png)、[C08-Loon-iPhone-D04-L18-20261220-123621.png](../../screenshots/C08-Loon-iPhone-D04-L18-20261220-123621.png)、[C08-Loon-iPhone-D04-Changed-20261220-123749.png](../../screenshots/C08-Loon-iPhone-D04-Changed-20261220-123749.png)、[C08-Loon-iPhone-D04-InactiveSaved-20261220-123817.png](../../screenshots/C08-Loon-iPhone-D04-InactiveSaved-20261220-123817.png)、[C08-Loon-iPhone-D04-Confirmed-20261220-123857.png](../../screenshots/C08-Loon-iPhone-D04-Confirmed-20261220-123857.png)、[C08-Loon-iPhone-D04-ProxyRef-20261220-123912.png](../../screenshots/C08-Loon-iPhone-D04-ProxyRef-20261220-123912.png)、[C08-Loon-iPhone-D04-AIRef-20261220-123914.png](../../screenshots/C08-Loon-iPhone-D04-AIRef-20261220-123914.png)。
- 12:39:42 应用副本 [C08-Loon-iPhone-D04-Active-20261220-123949.png](../../screenshots/C08-Loon-iPhone-D04-Active-20261220-123949.png)。Auto 和 Fallback 不再显示 N/A，恢复为香港 01，Fallback 展开有多个真实节点，AI 恢复直接节点，蓝选仍为 Proxy。未主动测速。[C08-Loon-iPhone-D04-Restored-20261220-124011.png](../../screenshots/C08-Loon-iPhone-D04-Restored-20261220-124011.png)、[C08-Loon-iPhone-D04-Members-20261220-124041.png](../../screenshots/C08-Loon-iPhone-D04-Members-20261220-124041.png)、[C08-Loon-iPhone-D04-AI-20261220-124128.png](../../screenshots/C08-Loon-iPhone-D04-AI-20261220-124128.png)。
- D04 保留初始选择，手机 12:41:39.125 #10044，规则 AI，末级香港 01，未见警告。服务端 12:41:39，CA / YVR，上下行 2.10 / 9.80 KB。这个地区标记与香港标签不同，虽警告消失仍不计地区通过。[C08-Loon-iPhone-D04-Log-20261220-124232.png](../../screenshots/C08-Loon-iPhone-D04-Log-20261220-124232.png)、[C08-Loon-iPhone-D04-TS-20261220-124210.png](../../screenshots/C08-Loon-iPhone-D04-TS-20261220-124210.png)、[C08-Loon-iPhone-D04-Exit-20261220-124210.png](../../screenshots/C08-Loon-iPhone-D04-Exit-20261220-124210.png)。
- D05 只在 AI 直接选择新加坡 12 家宽。Mac 12:43:28.825 操作，蓝选及 AI 标题见 [C08-Loon-iPhone-D05-Selected-20261220-124341.png](../../screenshots/C08-Loon-iPhone-D05-Selected-20261220-124341.png)、[C08-Loon-iPhone-D05-AI-20261220-124354.png](../../screenshots/C08-Loon-iPhone-D05-AI-20261220-124354.png)。手机 12:43:58.077 #10062，规则 AI，实际新加坡 12 家宽，无警告，服务端 12:43:58，SG / SIN，上下行 2.10 / 9.80 KB。[C08-Loon-iPhone-D05-Log-20261220-124448.png](../../screenshots/C08-Loon-iPhone-D05-Log-20261220-124448.png)、[C08-Loon-iPhone-D05-TS-20261220-124428.png](../../screenshots/C08-Loon-iPhone-D05-TS-20261220-124428.png)、[C08-Loon-iPhone-D05-Exit-20261220-124428.png](../../screenshots/C08-Loon-iPhone-D05-Exit-20261220-124428.png)。

同一手机、Wi-Fi、同目标、每轮新无痕标签。D02 只停用仍不恢复。改名加重新应用后候选恢复，警告消失，手选新加坡 12 后新请求到预期末级。D02 到 D04 包含重新应用，D04 到 D05 另改了选中项，二者分开记。未证明客户端内部解析算法，下一轮核对现有选择跟随重名和再次改名时的变化。未写回原机场版。

### 11.18 D06、D07，停用来源重名的反向复现与恢复

同台 iPhone、同一 Wi-Fi、同一份本地原机场诊断副本、同一 claude.ai 追踪端点，三次各开独立无痕页。D05 手选新加坡 12 家宽后，D06、D07 均未点选任何节点，未手动测速。每轮先切到 1219，再对未应用副本第 18 行等号前的四个英文字母做单点变更，最后重新应用副本。第 17 行保持启用，第 18 行保持禁用。未改组引用，未在来源详情页保存，未操作更新。未导出含个人订阅的完整配置作二进制对比。

| 样本 | 第 18 行 | AI 面板 | 手机新连接和末级 | 服务端北京时间与地区 | 上行 / 下行 KB |
| --- | --- | --- | --- | --- | --- |
| D05 | zero | 新加坡 12 蓝选 | #10062 12:43:58.077 新加坡 12 | 12:43:58 SG / SIN | 2.10 / 9.80 |
| D06 | MESL，与第 17 行同名 | 标题仍新加坡 12，仅余三个组 | #10310 12:48:21.217 AI → Proxy → Fallback → 警告 → 香港 01 | 12:48:21 CA / YVR | 2.10 / 9.84 |
| D07 | zero | 新加坡 12 蓝选自行恢复 | #10930 12:54:44.939 新加坡 12 | 12:54:45 SG / SIN | 2.10 / 9.80 |

- D06 在 Mac 12:46:18 切至 1219，12:47:28 保存未应用的原版副本，12:47:45 重新应用。[C08-Loon-iPhone-D06-Inactive-20261220-124633.png](../../screenshots/C08-Loon-iPhone-D06-Inactive-20261220-124633.png)、[C08-Loon-iPhone-D06-Alias-20261220-124717.png](../../screenshots/C08-Loon-iPhone-D06-Alias-20261220-124717.png)、[C08-Loon-iPhone-D06-Active-20261220-124750.png](../../screenshots/C08-Loon-iPhone-D06-Active-20261220-124750.png)、[C08-Loon-iPhone-D06-AI-20261220-124817.png](../../screenshots/C08-Loon-iPhone-D06-AI-20261220-124817.png)、[C08-Loon-iPhone-D06-Log-20261220-125147.png](../../screenshots/C08-Loon-iPhone-D06-Log-20261220-125147.png)、[C08-Loon-iPhone-D06-TS-20261220-124852.png](../../screenshots/C08-Loon-iPhone-D06-TS-20261220-124852.png)、[C08-Loon-iPhone-D06-Exit-20261220-124852.png](../../screenshots/C08-Loon-iPhone-D06-Exit-20261220-124852.png)。
- D07 在 Mac 12:52:35 切至 1219。[C08-Loon-iPhone-D07-Inactive-20261220-125241.png](../../screenshots/C08-Loon-iPhone-D07-Inactive-20261220-125241.png) 仍有转圈，[C08-Loon-iPhone-D07-InactiveConfirmed-20261220-125247.png](../../screenshots/C08-Loon-iPhone-D07-InactiveConfirmed-20261220-125247.png) 才见蓝勾。12:53:42 保存，12:53:57 重应用。[C08-Loon-iPhone-D07-Alias-20261220-125333.png](../../screenshots/C08-Loon-iPhone-D07-Alias-20261220-125333.png)、[C08-Loon-iPhone-D07-Active-20261220-125404.png](../../screenshots/C08-Loon-iPhone-D07-Active-20261220-125404.png)、[C08-Loon-iPhone-D07-AI-20261220-125431.png](../../screenshots/C08-Loon-iPhone-D07-AI-20261220-125431.png)、[C08-Loon-iPhone-D07-Selected-20261220-125442.png](../../screenshots/C08-Loon-iPhone-D07-Selected-20261220-125442.png)、[C08-Loon-iPhone-D07-Log-20261220-125535.png](../../screenshots/C08-Loon-iPhone-D07-Log-20261220-125535.png)、[C08-Loon-iPhone-D07-TS-20261220-125514.png](../../screenshots/C08-Loon-iPhone-D07-TS-20261220-125514.png)、[C08-Loon-iPhone-D07-Exit-20261220-125514.png](../../screenshots/C08-Loon-iPhone-D07-Exit-20261220-125514.png)。回车时刻与手机记录相差约 25 秒，归并按手机和服务端时间，保留原始时钟。

**结论及范围。** 同名能在该副本中反复触发直接候选丢失和实际请求错选，停用空行单独无效，改为唯一名称并重应用能在保留既有手选的条件下恢复。本轮可复现、可逆。建议保留有效来源名及其引用，只处理确认无成员且停用的重名来源，先在副本核对新连接。未证明 Loon 内部查表顺序或所有版本行为。原机场日用文件保持原样，恢复日用版可能再次出现该问题。香港 01 的地区偏差另查。仅为 C08 的一次受控对照，未测账号、会话或完整业务。

### 11.19 B05，同目标返回 1219

Mac 12:57:15.569 切回本地 jiakuan-test-20261219.conf，[C08-Loon-iPhone-B05-Active-20261220-125729.png](../../screenshots/C08-Loon-iPhone-B05-Active-20261220-125729.png)。策略页回滚期间第一帧裁到空白，不采信。[C08-Loon-iPhone-B05-GroupVisible-20261220-125815.png](../../screenshots/C08-Loon-iPhone-B05-GroupVisible-20261220-125815.png) 可读国外默认香港 01、OpenAI 台湾·无港、Claude 新加坡家宽 → 新加坡 12。未改选任何一项。另开无痕标签访问同一目标。手机 12:58:23.523 #11173，命中 Claude，末级新加坡 12 家宽，2.10 / 9.81 KB，未见警告。服务端 12:58:23，SG / SIN。图见 [C08-Loon-iPhone-B05-Log-20261220-125913.png](../../screenshots/C08-Loon-iPhone-B05-Log-20261220-125913.png)、[C08-Loon-iPhone-B05-TS-20261220-125853.png](../../screenshots/C08-Loon-iPhone-B05-TS-20261220-125853.png)、[C08-Loon-iPhone-B05-Exit-20261220-125853.png](../../screenshots/C08-Loon-iPhone-B05-Exit-20261220-125853.png)。D07 与 B05 分别由 AI 和 Claude 规则命中，均有同末级同地区的独立样本。未据此扩大覆盖。

### 11.20 韩国家宽 P3，首次超时与连续请求分开

- 1219 仍为本地手机测试版，Claude 于 Mac 13:00:46 由新加坡家宽改韩国家宽，初始 01。13:01:36.810 手动改韩国 03。[J09-Loon-iPhone-P3-Group-20261220-130054.png](../../screenshots/J09-Loon-iPhone-P3-Group-20261220-130054.png)、[J09-Loon-iPhone-P3-Manual03-20261220-130143.png](../../screenshots/J09-Loon-iPhone-P3-Manual03-20261220-130143.png)。未手动测速、重连、改订阅。P300 新无痕页手机 #11197 13:01:47.235 走 03，第一次及三次重载校准的 trace 均 KR / NRT。日志只出现一条成功记录，累计 2.43 / 11.21 KB。[J09-Loon-iPhone-P300-Log-20261220-130453.png](../../screenshots/J09-Loon-iPhone-P300-Log-20261220-130453.png)、[J09-Loon-iPhone-P300-TS-20261220-130216.png](../../screenshots/J09-Loon-iPhone-P300-TS-20261220-130216.png)、[J09-Loon-iPhone-P300-Exit-20261220-130216.png](../../screenshots/J09-Loon-iPhone-P300-Exit-20261220-130216.png)。
- Mac 13:06:30.432–31.063 将该组手动项改为单个占位，13:06:33.064 在预填的新无痕页按回车。未出现可核实的地区行，首个连续刷新计划停止。+56.422 秒仍有加载符号，随后 Safari 提示服务器已停止响应。手机可见 #11434 13:06:18.061–13:07:08.443 命中 Claude → 韩国·无可用节点，失败 50.38 秒，双向 0 B。其开始时间相对回车扣除两端时差后仍晚约 10 秒，未推断此前另有哪条请求。+125.597 秒手动蓝选占位，+141.851 秒父组摘要也仍指占位。[J09-Loon-iPhone-P301-Load-20261220-130726.png](../../screenshots/J09-Loon-iPhone-P301-Load-20261220-130726.png)、[J09-Loon-iPhone-P301-Timeout-20261220-130919.png](../../screenshots/J09-Loon-iPhone-P301-Timeout-20261220-130919.png)、[J09-Loon-iPhone-P301-InitialLog-20261220-130746.png](../../screenshots/J09-Loon-iPhone-P301-InitialLog-20261220-130746.png)、[J09-Loon-iPhone-P301-Timing-20261220-130815.png](../../screenshots/J09-Loon-iPhone-P301-Timing-20261220-130815.png)、[J09-Loon-iPhone-P301-Manual-20261220-130836.png](../../screenshots/J09-Loon-iPhone-P301-Manual-20261220-130836.png)、[J09-Loon-iPhone-P301-Parent-20261220-130852.png](../../screenshots/J09-Loon-iPhone-P301-Parent-20261220-130852.png)。
- 不改变手动项，P302 在 +200.584 秒另开无痕页按回车。手机 #11455 13:09:26.004 占位零字节 10.00 秒，#11462 13:09:36.008 韩国 01 家宽，首个服务端响应 13:09:36。两条连接开始相隔 10.004 秒。谁发起重试未知。首个有效回包后，Mac 13:10:04.403 至 13:12:04.407 做了 16 次同页重载。首尾操作相差 120.004 秒，响应时戳 13:09:39 至 13:11:39，连同首次共 17 个不同时间，均为 KR / NRT。[J09-Loon-iPhone-P302-Log-20261220-131231.png](../../screenshots/J09-Loon-iPhone-P302-Log-20261220-131231.png)、[J09-Loon-iPhone-P302-S01-TS-20261220-131002.png](../../screenshots/J09-Loon-iPhone-P302-S01-TS-20261220-131002.png)、[J09-Loon-iPhone-P302-S01-Exit-20261220-131002.png](../../screenshots/J09-Loon-iPhone-P302-S01-Exit-20261220-131002.png)、[J09-Loon-iPhone-P302-S17-TS-20261220-131205.png](../../screenshots/J09-Loon-iPhone-P302-S17-TS-20261220-131205.png)、[J09-Loon-iPhone-P302-S17-Exit-20261220-131205.png](../../screenshots/J09-Loon-iPhone-P302-S17-Exit-20261220-131205.png)。全部操作及 34 个图名见 [连续响应表](../../results/continue_series_input.json)。
- 日志只有一个可见成功连接，累计上行 3.18、下行 17.44 KB。中间各响应没有独立请求编号，不逐次断言末级。注入起点后最初两分钟未满足持续刷新要求。不得将后来的稳定段挪到最初两分钟，也不得把首条失败写成整个窗口持续失败。此为韩国扩展对照。

### 11.21 韩国 P303，手动恢复后按约三十秒间隔重建无痕页

切回前复核父组已是韩国 01，手动仍为单占位。[J09-Loon-iPhone-P302-Parent-20261220-131352.png](../../screenshots/J09-Loon-iPhone-P302-Parent-20261220-131352.png)、[J09-Loon-iPhone-P303-Pre-20261220-131412.png](../../screenshots/J09-Loon-iPhone-P303-Pre-20261220-131412.png)。Mac 13:15:37.685 至 13:15:38.029点回韩国 03，见 [J09-Loon-iPhone-P303-Restore-20261220-131542.png](../../screenshots/J09-Loon-iPhone-P303-Restore-20261220-131542.png)。未手动测速、未重连、未改配置或其他选择。每次只关闭测试页，再新建无痕页访问同一追踪端点。手机与 Mac 时钟分别计算。动作相对时间均以 Mac 点击开始为零。

| 回车时刻 | 相对秒 | 服务端时间和地区 | 手机连接 |
|---|---:|---|---|
| 13:16:07.701 | 30.016 | 13:15:43 KR / NRT | 缺少编号 |
| 13:16:38.285 | 60.600 | 13:16:13 KR / NRT | 缺少编号 |
| 13:17:11.136 | 93.451 | 13:16:46 KR / NRT | #11892 13:16:46.179 Claude → 韩国 03 家宽，2.10 / 9.82 KB |
| 13:17:37.687 | 120.002 | 13:17:13 KR / KIX | #11895 13:17:12.720 Claude → 韩国 03 家宽，1.99 / 6.15 KB |

- 前两次打开已预筛的日志未显示条目，第一张裁图空白。重新进入筛选后见 [J09-Loon-iPhone-P303-04-Log-20261220-131801.png](../../screenshots/J09-Loon-iPhone-P303-04-Log-20261220-131801.png)。[J09-Loon-iPhone-P303-S01-Exit-20261220-131611.png](../../screenshots/J09-Loon-iPhone-P303-S01-Exit-20261220-131611.png)、[J09-Loon-iPhone-P303-S02-Exit-20261220-131641.png](../../screenshots/J09-Loon-iPhone-P303-S02-Exit-20261220-131641.png)、[J09-Loon-iPhone-P303-S03-TS-20261220-131711.png](../../screenshots/J09-Loon-iPhone-P303-S03-TS-20261220-131711.png)、[J09-Loon-iPhone-P303-S03-Exit-20261220-131711.png](../../screenshots/J09-Loon-iPhone-P303-S03-Exit-20261220-131711.png)、[J09-Loon-iPhone-P303-S04-TS-20261220-131738.png](../../screenshots/J09-Loon-iPhone-P303-S04-TS-20261220-131738.png)、[J09-Loon-iPhone-P303-S04-Exit-20261220-131738.png](../../screenshots/J09-Loon-iPhone-P303-S04-Exit-20261220-131738.png)。13:19:07 另见父组已为手动 03，[J09-Loon-iPhone-P303-After-20261220-131907.png](../../screenshots/J09-Loon-iPhone-P303-After-20261220-131907.png)。
- 最早带新编号的目标样本对应 +93.451 秒发起的操作。该帧采集开始为 +93.687 秒。不能推断精确切换时刻，也不能断定前两次是 01。第三次比计划晚约 3.45 秒。P2 静置与 P303 连续重建连接的结果差异可重复研究，尚不能断言请求唤醒是原因。

### 11.22 D08、D09，同设备原机场副本的韩国单节点对照

原版未经修复时直接成员消失，见 11.13–11.18。维持 D07 唯一别名及停用空行，Mac 13:19:57.517 选原机场本地诊断副本，[J09-Loon-iPhone-D08-Active-20261220-132004.png](../../screenshots/J09-Loon-iPhone-D08-Active-20261220-132004.png)。同一 Wi-Fi、同一 iPhone、同一目标，各次新无痕页。诊断副本使用 AI 直接选中同名真实节点。未在日用原件写入测试结构。

- D08，13:21:31 选韩国 03，手机 #12336 13:21:32.653 命中 AI → 韩国 03，2.10 / 9.79 KB。13:21:33 KR / KIX。与 #11895 手机时间相隔 259.933 秒。[J09-Loon-iPhone-D08-Selected-20261220-132138.png](../../screenshots/J09-Loon-iPhone-D08-Selected-20261220-132138.png)、[J09-Loon-iPhone-D08-Log-20261220-132227.png](../../screenshots/J09-Loon-iPhone-D08-Log-20261220-132227.png)、[J09-Loon-iPhone-D08-TS-20261220-132202.png](../../screenshots/J09-Loon-iPhone-D08-TS-20261220-132202.png)、[J09-Loon-iPhone-D08-Exit-20261220-132202.png](../../screenshots/J09-Loon-iPhone-D08-Exit-20261220-132202.png)。
- D09，13:23:00 选韩国 01，手机 #12347 13:23:00.477 命中 AI → 韩国 01，2.10 / 9.82 KB。13:23:00 KR / NRT。距 P302 超过五分钟。[J09-Loon-iPhone-D09-Selected-20261220-132306.png](../../screenshots/J09-Loon-iPhone-D09-Selected-20261220-132306.png)、[J09-Loon-iPhone-D09-Log-20261220-132359.png](../../screenshots/J09-Loon-iPhone-D09-Log-20261220-132359.png)、[J09-Loon-iPhone-D09-TS-20261220-132330.png](../../screenshots/J09-Loon-iPhone-D09-TS-20261220-132330.png)、[J09-Loon-iPhone-D09-Exit-20261220-132330.png](../../screenshots/J09-Loon-iPhone-D09-Exit-20261220-132330.png)。
- 同名目标和备用此时均可用。来源缓存按显示名匹配，未核内部节点唯一标识。原机场缺少同构的韩国手动嵌套与占位，不能把两条直选成功当成原版故障转移通过，更不能据此归因 50.38 秒。

### 11.23 生成器校验、原版重名修复边界和回归

固定上游 9daa3f92017b82c43df4c361eaca6b7ccad94d10，归档摘要见 [逐阶段输出](../../results/continue_generator.json)。在独立目录使用 Python 3.12、PyYAML 6.0.4，禁止测试进程创建网络或子进程。首次依次运行原版、DNS、可选 53 防护、可选快切、来源校验五阶段的 test_home，分别为 66、68、68、69、70 项，每轮失败、报错和跳过均为零。各阶段共享测试，不加总成不同用例。首次 guard 包装脚本误将生成选项交给常规校验函数，已改为单独的 guard 校验再重跑。另起独立进程，用 [复核脚本](../../device-tools/continue_generator.py) 的 render 模式重放，基准及三个现有配置文件内容和摘要均对应，补丁可逆。

- [候选补丁](../../fix/continue_source_validation.patch) 按原有 DNS、可选 53 防护、可选快切三份补丁顺序之后应用。只增强家宽版 Loon 写盘前检查及单测。校验名称去首尾空白后重复、空名或空地址、缺失或重复启用标志、无明确可用来源。禁用行参与重名检查。报错不附网址。现有生成器按顺序编号，未发现正常多地址会自行生成重名。该校验无法阻止用户之后在客户端改成同名。
- [合成输入与测试](../../device-tools/continue_source_validation_test.py) 和 [31 组结果](../../results/continue_source_validation.json)。原版和前三份补丁后的既有校验均漏掉 15 个负例，包括 D06 型一启一停重名及顺序互换。候选校验保留 10 个正例、拒绝 21 个负例，Loon 模块单独 11 项通过。29 份公开产物逐字节不变，清单中源码摘要随代码变化，反向应用后恢复。显式 enabled 是本生成器既有格式，不推断第三方语法规则。
- [仅在内存产出副本的修复函数](../../device-tools/continue_alias_repair.py) 与 [8 项测试](../../device-tools/continue_alias_repair_test.py)。必须提供同一未应用副本两行的独立观察，上行启用且非空，下行停用且空，引用未改变且只有这一对重名，才替换下行等号前别名。拒绝目标名称已用、两项均开启、状态未知、行号不符及不支持的格式。用合成行验证含等号的地址、其它选项、BOM、换行和结尾均未变。只读回查 [D05–D07 同机记录](../../results/continue_alias_repair.json) 及图证摘要。该代码没有导出、读取或改写私人配置。手机中等价的四字符改动为前述人工操作。不能把别名修复用在两个都需启用的来源。
- 补丁未推送、未覆盖发行配置，未在手机中启用 60 秒实验。生成器注释中关于本机占位“马上失败”的说法与 #11434 不一致，须区别健康检查参数和业务请求等待时间。

### 11.24 R01 追加，单节点延迟高值的两次往返

2026-12-20 同一 iPhone Loon、同一 Wi-Fi 环境，未核上游或内部节点 ID，未刷新订阅或改动节点。动作按 Mac 本地 +08:00 计。各次长按同名节点，单点“延迟测试”，记录随后可见值。每次点击、入口、读数和裁图对应见 [62 次操作明细](../../results/continue_R01_repeat.json)。按组截图时较早的测试会有观察延迟。无法排除客户端后台探测改写读数。被动旧值不算新测试。数字均为毫秒。

| 批次及入口 | 新加坡 09 | 新加坡 01、02 | 台湾 04 | 其它单点 |
|---|---|---|---|---|
| D09 原机场排重副本 AI | 57 | 未测 | 55 | 台 01–03 为 75、72、120，新 04 为 105 |
| B06 1219 两个手动组 | 1006、62、3618 | 101，02 未测 | 2225、61、63 | 台 01–03 为 62、60、97，新 04、03、08 为 63、60、62 |
| A06 日用原机场，所有节点 | 58、104、57 | 43，02 未测 | 76、89、73 | 台 01–03 为 68、72、80，新 03、04、08 为 61、65、65 |
| B07 1219，所有节点 | 3558、971、62 | 1006→1091，1909→62 | 70＊、63、61 | 台 01–03 为 117、76、70，新 03、04、06、08 为 98、59、60、60 |
| A07 日用原机场，所有节点 | 70、105、87 | 57→115，57→57＊→86 | 未测 | 新 03、04、06 为 61、104、59，08 为 426→61 |

＊ 两次点后读数和先前相同，无法独立确认显示更新。原机场 174 这一支直接进入缓存节点，未用受重名影响的 AI 组做代理验证。D09 已先还原 AI 新加坡 12。B06 前新加坡 01 显示 Timeout、03 为 944、08 为 950、09 为 2682。它们仅为进入时状态。

- D09 还原及被动视图 [J09-Loon-iPhone-D09-Restore-20261220-133256.png](../../screenshots/J09-Loon-iPhone-D09-Restore-20261220-133256.png)、[R01-Loon-iPhone-D09-Passive-20261220-133240.png](../../screenshots/R01-Loon-iPhone-D09-Passive-20261220-133240.png)。B06、A06、B07、A07 应用后勾选 [R01-Loon-iPhone-B06-Active-20261220-133554.png](../../screenshots/R01-Loon-iPhone-B06-Active-20261220-133554.png)、[R01-Loon-iPhone-A06-Active-20261220-134119.png](../../screenshots/R01-Loon-iPhone-A06-Active-20261220-134119.png)、[R01-Loon-iPhone-B07-Active-20261220-134856.png](../../screenshots/R01-Loon-iPhone-B07-Active-20261220-134856.png)、[R01-Loon-iPhone-A07-Active-20261220-135356.png](../../screenshots/R01-Loon-iPhone-A07-Active-20261220-135356.png)。
- B06 部分截图 [R01-Loon-iPhone-B06-TW-After-20261220-133735.png](../../screenshots/R01-Loon-iPhone-B06-TW-After-20261220-133735.png)、[R01-Loon-iPhone-B06-SG-Pre-20261220-133841.png](../../screenshots/R01-Loon-iPhone-B06-SG-Pre-20261220-133841.png)、[R01-Loon-iPhone-B06-SG09c-20261220-133948.png](../../screenshots/R01-Loon-iPhone-B06-SG09c-20261220-133948.png)。A06 新加坡 09 首次 58 距 B06 末次 3618 为 352.774 秒，超过五分钟。A06 末次 57 到 B07 首次 3558 为 225.327 秒，台湾 04 末次 73 至 B07 确认变为 63 是 284.557 秒。
- 第二轮同入口。B07 的新加坡 09、01、02 首次秒级读数到 A07 各自首次回测，分别相隔 278.435、266.146、266.009 秒。[R01-Loon-iPhone-B07-SG-Pre-20261220-134957.png](../../screenshots/R01-Loon-iPhone-B07-SG-Pre-20261220-134957.png)、[R01-Loon-iPhone-B07-SG09a-20261220-135011.png](../../screenshots/R01-Loon-iPhone-B07-SG09a-20261220-135011.png)、[R01-Loon-iPhone-B07-SG09b-20261220-135102.png](../../screenshots/R01-Loon-iPhone-B07-SG09b-20261220-135102.png)、[R01-Loon-iPhone-B07-SG09c-20261220-135126.png](../../screenshots/R01-Loon-iPhone-B07-SG09c-20261220-135126.png)、[R01-Loon-iPhone-A07-SG09a-20261220-135457.png](../../screenshots/R01-Loon-iPhone-A07-SG09a-20261220-135457.png)、[R01-Loon-iPhone-A07-SG09b-20261220-135534.png](../../screenshots/R01-Loon-iPhone-A07-SG09b-20261220-135534.png)、[R01-Loon-iPhone-A07-SG09c-20261220-135555.png](../../screenshots/R01-Loon-iPhone-A07-SG09c-20261220-135555.png)。
- 秒级尖峰在 1219 重现，同名原版回测未重现同量级。加载后的时间、目标、解析、后台并发及线路瞬态仍可混杂。未见整区失败，不能据此确定 1219 有缺陷，也不等同 R02 的网页互证或业务通过。

### 11.25 R01 追加，核对真实测试目标和分项延迟

A07 日用原机场在“配置 → 高级配置 → 延迟测试”中显示代理测试目的为 `http://[地址已隐去]/generate_204`，[R01-Loon-iPhone-A07-Target-20261220-135900.png](../../screenshots/R01-Loon-iPhone-A07-Target-20261220-135900.png)。B08 再应用 1219，[R01-Loon-iPhone-B08-Active-20261220-140013.png](../../screenshots/R01-Loon-iPhone-B08-Active-20261220-140013.png)。代理测试栏默认截断，浏览完整条目后返回，不保存编辑，实为 `http://www.gstatic.com/generate_204`，[R01-Loon-iPhone-B08-Target-20261220-140101.png](../../screenshots/R01-Loon-iPhone-B08-Target-20261220-140101.png)、[R01-Loon-iPhone-B08-Target-Exact-20261220-140129.png](../../screenshots/R01-Loon-iPhone-B08-Target-Exact-20261220-140129.png)。均为 HTTP，5 秒超时。13:59 至 14:08 未更改任何测试地址。以上为单点入口的配置，尚无报文证明每条实际请求目标。

本机 14:01 临时打开仅显示用的“显示 TCP 握手延迟”。页面说明开启后同时显示 TCP 握手延时和 Web 请求延时。下表依显示顺序记两项，未做加减，也未假设同一 TCP 连接。先 1219 再原件，全在“所有节点 → 有效来源 174”长按单节点延迟测试。每批按新加坡 03、09、01、02、05，逆序，再按初序三轮。每轮五次点后同屏读一次，后台检测和镜像刷新可能覆盖读数。入口处 B08 已显示的 03 超时未计为新样本。原机场 A08 有效来源首图为空白读数。

| 配置 | 15 次握手最小／中位／最大，ms | 15 次网页最小／中位／最大，ms | 网页 ≥1000 ms | 主动轮次显示超时 |
|---|---:|---:|---:|---:|
| B08 1219 | 79 / 83 / 140 | 57 / 101 / 3605 | 6 | 0 |
| A08 原件 | 79 / 85 / 128 | 56 / 63 / 115 | 0 | 0 |

- B08，[R01-Loon-iPhone-B08-Display-20261220-140145.png](../../screenshots/R01-Loon-iPhone-B08-Display-20261220-140145.png)、[R01-Loon-iPhone-B08-TCP-Pre-20261220-140226.png](../../screenshots/R01-Loon-iPhone-B08-TCP-Pre-20261220-140226.png)、[R01-Loon-iPhone-B08-TCP-a-20261220-140257.png](../../screenshots/R01-Loon-iPhone-B08-TCP-a-20261220-140257.png)、[R01-Loon-iPhone-B08-TCP-b-20261220-140327.png](../../screenshots/R01-Loon-iPhone-B08-TCP-b-20261220-140327.png)、[R01-Loon-iPhone-B08-TCP-c-20261220-140354.png](../../screenshots/R01-Loon-iPhone-B08-TCP-c-20261220-140354.png)。最高一条为新加坡 02，14:03:45.641 点击，84 / 3605 ms。
- A08，[R01-Loon-iPhone-A08-Active-20261220-140442.png](../../screenshots/R01-Loon-iPhone-A08-Active-20261220-140442.png)、[R01-Loon-iPhone-A08-TCP-Pre-20261220-140513.png](../../screenshots/R01-Loon-iPhone-A08-TCP-Pre-20261220-140513.png)、[R01-Loon-iPhone-A08-TCP-a-20261220-140543.png](../../screenshots/R01-Loon-iPhone-A08-TCP-a-20261220-140543.png)、[R01-Loon-iPhone-A08-TCP-b-20261220-140611.png](../../screenshots/R01-Loon-iPhone-A08-TCP-b-20261220-140611.png)、[R01-Loon-iPhone-A08-TCP-c-20261220-140637.png](../../screenshots/R01-Loon-iPhone-A08-TCP-c-20261220-140637.png)。02 同轮 14:06:28.642 点击，101 / 61 ms。复核原版地址和显示状态 [R01-Loon-iPhone-A08-Display-20261220-140815.png](../../screenshots/R01-Loon-iPhone-A08-Display-20261220-140815.png)，14:08:29 确认已还原关闭 [R01-Loon-iPhone-A08-Restore-20261220-140829.png](../../screenshots/R01-Loon-iPhone-A08-Restore-20261220-140829.png)。
- [逐次操作及图名](../../results/continue_R01_components_input.json)、[逐对间隔和原值](../../results/continue_R01_components.json)、[核对程序](../../device-tools/continue_probe_pairs.py)、[13 项回归](../../device-tools/continue_probe_pairs_test.py)。校验索引摘要、操作和取图顺序、节点轮序、分项和目标。15 对相隔 163.001 至 166.166 秒。整秒仅用于描述长尾，5 秒才是设置页的测试超时。目标不同，标记 `different_url`，不输出根因或分流结论。网页项波动在此批重现，无法分解解析、代理转发、请求端点及瞬时网络影响。还需同目标网页新连接核实。
- 同期对 §11.20–11.21 补充 [在线观察转录](../../results/continue_series_input.json)、[离线时间核对](../../device-tools/continue_series.py)、[结果](../../results/continue_series.json) 和 [13 项回归](../../device-tools/continue_series_test.py)。17 个响应时间没有被计为 17 条连接。P303 只连到两个新编号，回切瞬间留空。以上程序核转录和图证关系，未自动识别每张图的文字。

### 11.26 R01 补充，真实新连接与同名普通节点对照

同台 iPhone Loon 自动分流，同一 Wi-Fi 环境，Safari 每次替换当次专用无痕标签，访问 chatgpt.com 同一公开追踪路径，仅测试标记不同。未登录。D 组是日用原件的本地排重副本，停用空行已唯一命名，AI 直选。B 组是 1219 本地手机配置，OpenAI 临时改新加坡·无港，再改新加坡·手动，未在 Mac 操作 OpenAI。两侧节点按地区、编号、普通档和界面名称匹配，未读取私人节点标识。手机日志计时用于配对，Mac 操作计时另记，不跨设备减时间。两轮无手动测速，未刷新订阅。

| 样本 | 手机新连接时刻 | 请求及末级 | 上／下行 KB | 页面 |
|---|---|---|---|---|
| D10b | 14:14:45.405 | #14443 AI → 新加坡 02 | 1.99 / 5.29 | SG / SIN |
| B09 | 14:19:23.010 | #14692 OpenAI → 新加坡 02 | 1.99 / 5.27 | SG / SIN |
| B10 | 14:21:33.080 | #14868 OpenAI → 新加坡 09 | 1.99 / 5.25 | SG / SIN |
| D11 | 14:27:32.889 | #15695 AI → 新加坡 09 | 1.99 / 5.26 | SG / SIN |
| B11 | 14:30:39.916 | #15943 OpenAI → 新加坡 09 | 1.99 / 5.24 | SG / SIN |

- 02 相隔 277.605 秒。D10 的首次页面有 SG 回包，主机筛选及重开列表时空白，未取得连接编号。只按 D10b 的第二个独立无痕页配对。D10 [R01-Loon-iPhone-D10-Active-20261220-141109.png](../../screenshots/R01-Loon-iPhone-D10-Active-20261220-141109.png)、[R01-Loon-iPhone-D10-Baseline-20261220-141132.png](../../screenshots/R01-Loon-iPhone-D10-Baseline-20261220-141132.png)、[R01-Loon-iPhone-D10-Selected-20261220-141218.png](../../screenshots/R01-Loon-iPhone-D10-Selected-20261220-141218.png)、[R01-Loon-iPhone-D10-TS-20261220-141337.png](../../screenshots/R01-Loon-iPhone-D10-TS-20261220-141337.png)、[R01-Loon-iPhone-D10-Exit-20261220-141337.png](../../screenshots/R01-Loon-iPhone-D10-Exit-20261220-141337.png)、[R01-Loon-iPhone-D10-Log-20261220-141405.png](../../screenshots/R01-Loon-iPhone-D10-Log-20261220-141405.png)。D10b [R01-Loon-iPhone-D10b-TS-20261220-141515.png](../../screenshots/R01-Loon-iPhone-D10b-TS-20261220-141515.png)、[R01-Loon-iPhone-D10b-Exit-20261220-141515.png](../../screenshots/R01-Loon-iPhone-D10b-Exit-20261220-141515.png)、[R01-Loon-iPhone-D10b-Log-20261220-141544.png](../../screenshots/R01-Loon-iPhone-D10b-Log-20261220-141544.png)。
- B09 [R01-Loon-iPhone-B09-Active-20261220-141657.png](../../screenshots/R01-Loon-iPhone-B09-Active-20261220-141657.png)、[R01-Loon-iPhone-B09-Baseline-20261220-141721.png](../../screenshots/R01-Loon-iPhone-B09-Baseline-20261220-141721.png)、[R01-Loon-iPhone-B09-Service-20261220-141757.png](../../screenshots/R01-Loon-iPhone-B09-Service-20261220-141757.png)、[R01-Loon-iPhone-B09-Manual-Pre-20261220-141923.png](../../screenshots/R01-Loon-iPhone-B09-Manual-Pre-20261220-141923.png)、[R01-Loon-iPhone-B09-Manual-After-20261220-142043.png](../../screenshots/R01-Loon-iPhone-B09-Manual-After-20261220-142043.png)、[R01-Loon-iPhone-B09-TS-20261220-141952.png](../../screenshots/R01-Loon-iPhone-B09-TS-20261220-141952.png)、[R01-Loon-iPhone-B09-Exit-20261220-141952.png](../../screenshots/R01-Loon-iPhone-B09-Exit-20261220-141952.png)、[R01-Loon-iPhone-B09-Log-20261220-142016.png](../../screenshots/R01-Loon-iPhone-B09-Log-20261220-142016.png)。
- B10 网页发起前 09 显示 941 ms，属于缓存。[R01-Loon-iPhone-B10-Manual-Pre-20261220-142122.png](../../screenshots/R01-Loon-iPhone-B10-Manual-Pre-20261220-142122.png)、[R01-Loon-iPhone-B10-Selected-20261220-142137.png](../../screenshots/R01-Loon-iPhone-B10-Selected-20261220-142137.png)、[R01-Loon-iPhone-B10-TS-20261220-142205.png](../../screenshots/R01-Loon-iPhone-B10-TS-20261220-142205.png)、[R01-Loon-iPhone-B10-Exit-20261220-142205.png](../../screenshots/R01-Loon-iPhone-B10-Exit-20261220-142205.png)、[R01-Loon-iPhone-B10-Log-20261220-142224.png](../../screenshots/R01-Loon-iPhone-B10-Log-20261220-142224.png)。随后手动 01 及 OpenAI 台湾·无港已恢复。[R01-Loon-iPhone-B10-Manual-Restore-20261220-142302.png](../../screenshots/R01-Loon-iPhone-B10-Manual-Restore-20261220-142302.png) 中 02 显示 Timeout，此时未发起验证 02 的网页，不能追溯否定 #14692。[R01-Loon-iPhone-B10-Service-Restore-20261220-142336.png](../../screenshots/R01-Loon-iPhone-B10-Service-Restore-20261220-142336.png)。
- B10 到 D11 相隔 359.809 秒，超窗。手机镜像中途断开，自动重连后复核仍是 B10 页时间戳，重新开页。D11 到 B11 改为反向往返，相隔 187.027 秒。D11 [R01-Loon-iPhone-D11-Active-20261220-142416.png](../../screenshots/R01-Loon-iPhone-D11-Active-20261220-142416.png)、[R01-Loon-iPhone-D11-Selected-20261220-142512.png](../../screenshots/R01-Loon-iPhone-D11-Selected-20261220-142512.png)、[R01-Loon-iPhone-D11-TS-20261220-142802.png](../../screenshots/R01-Loon-iPhone-D11-TS-20261220-142802.png)、[R01-Loon-iPhone-D11-Exit-20261220-142802.png](../../screenshots/R01-Loon-iPhone-D11-Exit-20261220-142802.png)、[R01-Loon-iPhone-D11-Log-20261220-142825.png](../../screenshots/R01-Loon-iPhone-D11-Log-20261220-142825.png)。
- B11 [R01-Loon-iPhone-B11-Active-20261220-142918.png](../../screenshots/R01-Loon-iPhone-B11-Active-20261220-142918.png)、[R01-Loon-iPhone-B11-Service-20261220-142954.png](../../screenshots/R01-Loon-iPhone-B11-Service-20261220-142954.png)、[R01-Loon-iPhone-B11-Selected-20261220-143036.png](../../screenshots/R01-Loon-iPhone-B11-Selected-20261220-143036.png)、[R01-Loon-iPhone-B11-TS-20261220-143108.png](../../screenshots/R01-Loon-iPhone-B11-TS-20261220-143108.png)、[R01-Loon-iPhone-B11-Exit-20261220-143108.png](../../screenshots/R01-Loon-iPhone-B11-Exit-20261220-143108.png)、[R01-Loon-iPhone-B11-Log-20261220-143125.png](../../screenshots/R01-Loon-iPhone-B11-Log-20261220-143125.png)。本轮第二次归位 [R01-Loon-iPhone-B11-Manual-Restore-20261220-143502.png](../../screenshots/R01-Loon-iPhone-B11-Manual-Restore-20261220-143502.png)、[R01-Loon-iPhone-B11-Service-Restore-20261220-143524.png](../../screenshots/R01-Loon-iPhone-B11-Service-Restore-20261220-143524.png)。
- 同名 02、09 在两种配置、同一公开追踪目标上各有五分钟内新连接可用的证据。未证明测速峰值出现的同秒业务也可用，未覆盖登录或完整应用，未证明原始重名状态下的 AI 直选。上节测速网页项的 15 对与这里的新连接分别统计。前两批 62 次单点的整秒读数按入口分别为 B06 新加坡 2/7、台湾 1/6，B07 新加坡 4/11、台湾 0/6，A06、A07、D09 均未见，包含前述两次可能同值的操作。

### 11.27 扩展回归

[独立复跑结果](../../results/continue_generator_extended.json)。核对归档与四个补丁摘要，顺序及反向还原符合 §11.23。五阶段 test_home 分别 66、68、68、69、70 项。最终阶段另跑 test_stash 36 项、test_dns_lan 19 项、test_routing 6 项，均无失败、错误或跳过。Stash 是生成器兼容性单测，未开始真机验收。用户要求本轮先完成 Loon，提交前先汇报并暂停，未上传任何文件。

#### 11.27.1 副本归位

Mac 14:38:15.557 将排重诊断副本 AI 由 09 点回新加坡 12 家宽，[R01-Loon-iPhone-D11-Restore-20261220-143822.png](../../screenshots/R01-Loon-iPhone-D11-Restore-20261220-143822.png)。14:38:49.762 改回 1219，应用后核勾 [J09-Loon-iPhone-P400-Active-20261220-143913.png](../../screenshots/J09-Loon-iPhone-P400-Active-20261220-143913.png)。本地副本暂保留供后续对照，原机场日用文件未改。

### 11.28 J09 韩国 P400，注入前的单向连接与同机往返

12 月 20 日，沿用同一 iPhone、Wi-Fi 和 Loon。手动 03，目标为 `claude.ai` 的公开 trace，每次重建单独无痕标签。原机场使用 §11.18 已排除来源重名的本地副本，未动日用原件。下表用 iPhone 的日志时间计算间隔，Mac 截图时刻只用于核图。各轮均在切占位之前。

| 阶段 | 日志编号及手机起始时间 | 观察 |
| --- | --- | --- |
| 1219 P400 | 未取得编号 | KR/NRT，日志视图空白，不能认定所走节点 |
| 1219 P400B | #16774 14:40:15.777、#16776 14:40:20.807 | 两条均指向韩国 03，前一条 1.50 KB 上行、0 B 下行，显示 5.01 秒。后一条 2.10/9.82 KB，KR/KIX |
| 原机场副本 D12、D12B、D12C | #17198 14:42:42.353、#17209 14:43:29.008、#17216 14:43:50.794 | 韩国 03，分别 KR/KIX、KR/NRT、KR/KIX，三条均见双向流量 |
| 切回 1219 P400C、D、E | #17421 14:46:02.541、#17430 14:46:17.406、#17443 14:47:44.862 | 韩国 03，分别 KR/NRT、KR/KIX、KR/KIX，三条均见双向流量 |

#16774 与 #16776 两条起始时刻相距 5.030 秒，合计只算一次导航。#16774 至首个副本样本相隔 146.576 秒，副本末次至回到 1219 首条相隔 131.747 秒。副本测试后已恢复 AI 新加坡 12 家宽。P400E 有两次菜单核对未通过，在发请求前即已停止，实际只计最后一次。两轮各三次均未复现首条仅上行，无法归因到某个客户端、服务商节点或确定由谁重试。这里只证明指定主机的访问情况，未验收 Claude 对话业务。

已将单向上行与双向零流量分列到 `results/continue_navigation.json`。脚本 `device-tools/continue_navigation_test.py` 的 10 项测试通过，覆盖 #16774、双向为零和流量缺失的区别。14:53 用户临时取用手机，暂停测试，只预填 P401，尚未发出受控请求、切换占位或开始计时。

- 试验前及异常页：[J09-Loon-iPhone-P400-Active-20261220-143913.png](../../screenshots/J09-Loon-iPhone-P400-Active-20261220-143913.png)、[J09-Loon-iPhone-P400-Policy-20261220-143932.png](../../screenshots/J09-Loon-iPhone-P400-Policy-20261220-143932.png)、[J09-Loon-iPhone-P400-TS-20261220-143956.png](../../screenshots/J09-Loon-iPhone-P400-TS-20261220-143956.png)、[J09-Loon-iPhone-P400-Exit-20261220-143956.png](../../screenshots/J09-Loon-iPhone-P400-Exit-20261220-143956.png)、[J09-Loon-iPhone-P400-Log-20261220-144018.png](../../screenshots/J09-Loon-iPhone-P400-Log-20261220-144018.png)、[J09-Loon-iPhone-P400B-TS-20261220-144058.png](../../screenshots/J09-Loon-iPhone-P400B-TS-20261220-144058.png)、[J09-Loon-iPhone-P400B-Exit-20261220-144058.png](../../screenshots/J09-Loon-iPhone-P400B-Exit-20261220-144058.png)、[J09-Loon-iPhone-P400B-Log-20261220-144113.png](../../screenshots/J09-Loon-iPhone-P400B-Log-20261220-144113.png)。
- 副本：[J09-Loon-iPhone-D12-Active-20261220-144156.png](../../screenshots/J09-Loon-iPhone-D12-Active-20261220-144156.png)、[J09-Loon-iPhone-D12-Selected-20261220-144249.png](../../screenshots/J09-Loon-iPhone-D12-Selected-20261220-144249.png)、[J09-Loon-iPhone-D12-TS-20261220-144311.png](../../screenshots/J09-Loon-iPhone-D12-TS-20261220-144311.png)、[J09-Loon-iPhone-D12-Exit-20261220-144311.png](../../screenshots/J09-Loon-iPhone-D12-Exit-20261220-144311.png)、[J09-Loon-iPhone-D12-Log-20261220-144327.png](../../screenshots/J09-Loon-iPhone-D12-Log-20261220-144327.png)、[J09-Loon-iPhone-D12B-TS-20261220-144403.png](../../screenshots/J09-Loon-iPhone-D12B-TS-20261220-144403.png)、[J09-Loon-iPhone-D12B-Exit-20261220-144403.png](../../screenshots/J09-Loon-iPhone-D12B-Exit-20261220-144403.png)、[J09-Loon-iPhone-D12C-TS-20261220-144420.png](../../screenshots/J09-Loon-iPhone-D12C-TS-20261220-144420.png)、[J09-Loon-iPhone-D12C-Exit-20261220-144420.png](../../screenshots/J09-Loon-iPhone-D12C-Exit-20261220-144420.png)、[J09-Loon-iPhone-D12C-Log-20261220-144435.png](../../screenshots/J09-Loon-iPhone-D12C-Log-20261220-144435.png)、[J09-Loon-iPhone-D12-Restore-20261220-144526.png](../../screenshots/J09-Loon-iPhone-D12-Restore-20261220-144526.png)。
- 回到 1219：[J09-Loon-iPhone-P400C-Active-20261220-144607.png](../../screenshots/J09-Loon-iPhone-P400C-Active-20261220-144607.png)、[J09-Loon-iPhone-P400C-TS-20261220-144631.png](../../screenshots/J09-Loon-iPhone-P400C-TS-20261220-144631.png)、[J09-Loon-iPhone-P400C-Exit-20261220-144631.png](../../screenshots/J09-Loon-iPhone-P400C-Exit-20261220-144631.png)、[J09-Loon-iPhone-P400D-TS-20261220-144647.png](../../screenshots/J09-Loon-iPhone-P400D-TS-20261220-144647.png)、[J09-Loon-iPhone-P400D-Exit-20261220-144647.png](../../screenshots/J09-Loon-iPhone-P400D-Exit-20261220-144647.png)、[J09-Loon-iPhone-P400D-Log-20261220-144747.png](../../screenshots/J09-Loon-iPhone-P400D-Log-20261220-144747.png)、[J09-Loon-iPhone-P400E-TS-20261220-144821.png](../../screenshots/J09-Loon-iPhone-P400E-TS-20261220-144821.png)、[J09-Loon-iPhone-P400E-Exit-20261220-144821.png](../../screenshots/J09-Loon-iPhone-P400E-Exit-20261220-144821.png)、[J09-Loon-iPhone-P400E-Log-20261220-144840.png](../../screenshots/J09-Loon-iPhone-P400E-Log-20261220-144840.png)。

### 11.29 用户使用手机后重新核实，韩国家宽 P401

用户 15:07 通知继续，告知曾自行开关抓包并生成、删除证书。15:10–15:13 只读核实 Loon 抓包关、MitM 总开关关、主机列表空，应用仍有 CA 行显示“未安装”。未查系统信任库，不作彻底删除结论，不开抓包、不查看其内容、不改证书。以本次交还状态为准，不能按早期 R07 的开关状态覆盖用户的选择。仍为 1219 本地文件，自动分流，国外默认香港 01、OpenAI 台湾·无港、Claude 韩国家宽手动 03。Safari 已变为用户页面，保留既有标签，新建单独无痕页。

- 现场：[J09-Loon-iPhone-P4-ResumeCaptureOff-20261220-151018.png](../../screenshots/J09-Loon-iPhone-P4-ResumeCaptureOff-20261220-151018.png)、[J09-Loon-iPhone-P4-ResumeMitmOff-20261220-151212.png](../../screenshots/J09-Loon-iPhone-P4-ResumeMitmOff-20261220-151212.png)、[J09-Loon-iPhone-P4-ResumeCertStatus-20261220-151240.png](../../screenshots/J09-Loon-iPhone-P4-ResumeCertStatus-20261220-151240.png)、[J09-Loon-iPhone-P4-ResumeActive-20261220-151309.png](../../screenshots/J09-Loon-iPhone-P4-ResumeActive-20261220-151309.png)、[J09-Loon-iPhone-P4-ResumePolicy-20261220-151333.png](../../screenshots/J09-Loon-iPhone-P4-ResumePolicy-20261220-151333.png)。
- P400F 返回 KR/KIX，稍后筛选为空，不计连接。P400G 紧接着重建无痕页，手机 15:18:10.083 #19469，Claude → 韩国 03 家宽，2.10/9.82 KB，KR/NRT。[J09-Loon-iPhone-P400F-TS-20261220-151540.png](../../screenshots/J09-Loon-iPhone-P400F-TS-20261220-151540.png)、[J09-Loon-iPhone-P400F-Exit-20261220-151540.png](../../screenshots/J09-Loon-iPhone-P400F-Exit-20261220-151540.png)、[J09-Loon-iPhone-P400F-Log-20261220-151751.png](../../screenshots/J09-Loon-iPhone-P400F-Log-20261220-151751.png)、[J09-Loon-iPhone-P400G-TS-20261220-151841.png](../../screenshots/J09-Loon-iPhone-P400G-TS-20261220-151841.png)、[J09-Loon-iPhone-P400G-Exit-20261220-151841.png](../../screenshots/J09-Loon-iPhone-P400G-Exit-20261220-151841.png)、[J09-Loon-iPhone-P400G-Log-20261220-151902.png](../../screenshots/J09-Loon-iPhone-P400G-Log-20261220-151902.png)。
- P401，Mac 15:21:52.777 开始点单个韩国家宽占位，15:21:54.090 控制返回。+5.244 秒提交独立页。手机 #19507 15:21:33.523 占位 10.01 秒双向 0 B，#19519 15:21:43.533 韩国 01 家宽，累计 3.24/17.93 KB，起始时刻相隔 10.010 秒。Mac 15:22:08.724 截得首个 KR/NRT 响应。两台设备时钟偏差明显，只做各自时钟内相减。不能从页面得出内部切换瞬间。[J09-Loon-iPhone-P401-Pre-20261220-152137.png](../../screenshots/J09-Loon-iPhone-P401-Pre-20261220-152137.png)、[J09-Loon-iPhone-P401-Selected-20261220-152736.png](../../screenshots/J09-Loon-iPhone-P401-Selected-20261220-152736.png)、[J09-Loon-iPhone-P401-Log-20261220-152607.png](../../screenshots/J09-Loon-iPhone-P401-Log-20261220-152607.png)、[J09-Loon-iPhone-P401-S01-TS-20261220-152208.png](../../screenshots/J09-Loon-iPhone-P401-S01-TS-20261220-152208.png)、[J09-Loon-iPhone-P401-S01-Exit-20261220-152208.png](../../screenshots/J09-Loon-iPhone-P401-S01-Exit-20261220-152208.png)。
- 初次加载等待和后续页面位置改变使安全核对中止两次。第一次刷新晚于计划，仍为 KR/NRT。15:23:39.019 至 15:25:40.521 另有 16 次同标签刷新，跨度 121.502 秒，16 个不同服务器时间均 KR/NRT。共 18 个响应，日志只确认一个有流量的末级，不能拆成 18 次独立成功。该完整段始于选占位后 +106.242 秒，不覆盖最初两分钟。[J09-Loon-iPhone-P401-S02-TS-20261220-152221.png](../../screenshots/J09-Loon-iPhone-P401-S02-TS-20261220-152221.png)、[J09-Loon-iPhone-P401-S02-Exit-20261220-152221.png](../../screenshots/J09-Loon-iPhone-P401-S02-Exit-20261220-152221.png)、[J09-Loon-iPhone-P401C-S01-TS-20261220-152340.png](../../screenshots/J09-Loon-iPhone-P401C-S01-TS-20261220-152340.png)、[J09-Loon-iPhone-P401C-S01-Exit-20261220-152340.png](../../screenshots/J09-Loon-iPhone-P401C-S01-Exit-20261220-152340.png)、[J09-Loon-iPhone-P401C-S16-TS-20261220-152542.png](../../screenshots/J09-Loon-iPhone-P401C-S16-TS-20261220-152542.png)、[J09-Loon-iPhone-P401C-S16-Exit-20261220-152542.png](../../screenshots/J09-Loon-iPhone-P401C-S16-Exit-20261220-152542.png)。

### 11.30 韩国 P402，恢复 03 后备用 01 至 03 的自然回切

同设备、同一份配置与策略链，核实占位选中后，Mac 15:28:19.318 点击韩国 03，15:28:20.226 控制返回。未主动测速、未重连、未切配置。每条使用单独无痕页。手机日志以当地时钟记录，表内相对时刻统一按 Mac 控制动作开始相减，不能将相对时刻当作内核切换时间。

| 相对秒 | 手机新连接时间和编号 | 实际末级 | 上行/下行 KB | 页面核对 |
|---:|---|---|---|---|
| 30.010 | 无可匹配记录 | 未知 | — | 输入法改写了后缀，回车未形成可证实的测试请求，已排除 |
| 150.001 | 15:30:24.891 #19926 | 韩国 01 家宽 | 2.10 / 9.80 | 15:30:25 KR/NRT |
| 240.002 | 15:31:54.866 #19960 | 韩国 03 家宽 | 2.10 / 9.79 | 仅日志 |
| 270.002 | 15:32:32.314 #19966 | 韩国 03 家宽 | 1.99 / 6.13 | 仅日志，输入操作至界面确认间隔 8.073 秒 |
| 300.001 | 15:32:54.866 #19972 | 韩国 03 家宽 | 1.99 / 6.12 | 15:32:55 KR/NRT，返回同页补存 |

#19926 至 #19960 在手机上相隔 89.975 秒，可确认前者仍用备用，后者已回到 03。后两条也走 03。自动截取进程在换页时遇到旧页时间超限，已停止，故 #19960、#19966 没有逐条出口窄图。不能用末页补证这两条。改用整串录入并核对数字后缀；本轮存在采样缺口，不能宣称每 30 秒完整观测，也不证明登录业务通过。P303 和 P402 的首次观察时间不同，不能认定固定的回切秒数。

- 证据：[J09-Loon-iPhone-P402B-TS-20261220-153054.png](../../screenshots/J09-Loon-iPhone-P402B-TS-20261220-153054.png)、[J09-Loon-iPhone-P402B-Exit-20261220-153054.png](../../screenshots/J09-Loon-iPhone-P402B-Exit-20261220-153054.png)、[J09-Loon-iPhone-P402B-Log-20261220-153120.png](../../screenshots/J09-Loon-iPhone-P402B-Log-20261220-153120.png)、[J09-Loon-iPhone-P402X-Log-20261220-153342.png](../../screenshots/J09-Loon-iPhone-P402X-Log-20261220-153342.png)、[J09-Loon-iPhone-P4025-TS-20261220-153409.png](../../screenshots/J09-Loon-iPhone-P4025-TS-20261220-153409.png)、[J09-Loon-iPhone-P4025-Exit-20261220-153409.png](../../screenshots/J09-Loon-iPhone-P4025-Exit-20261220-153409.png)。
- P401 的两段文件按同一次导航合并，见 `results/continue_series_input.json` 与 `results/continue_series.json`。仅在同一采集进程内相减单调时钟，重启后的时间原点已变化，跨段按系统时间及服务端时间交叉核对。16 项回归通过，含错段、错长度和重复计数检查。P402 逐条见 `results/continue_requests.json`，含动作起止时间和截图索引。

### 11.31 P501，单个韩国家宽占位后的前两分钟

本轮只作为 J09 的韩国扩展。仍用 1219、Claude → 韩国家宽，手动从 03 切向单个本地占位，四个真正的家宽候选持续保留。没有切换配置、重连或主动测速。Mac 15:37:31.839 发起点选，15:37:33.336 控制返回。+5.434 秒提交预填的独立无痕页，之后同页刷新 15 次。动作跨度 121.500 秒，间隔 8.093 至 8.105 秒。下表按 Mac 时间划分观察窗口，服务端时间转北京时间。观察落在哪个窗口不代表响应必由该动作触发。首个 KR 窄图摄于 +17.329 秒。

| 序号 | 动作开始 | 动作前状态 | 窗口内首次观测的响应 | 时间与出口 |
|---:|---:|---|---|---|
| 0 | +5.434 | 提交独立页 | 下一次刷新前未取得响应 | 无 |
| 1 | +13.536 | 上次打开仍在加载 | 15:37:23 KR/NRT | [J09-Loon-iPhone-P501-S01-TS-20261220-153749.png](../../screenshots/J09-Loon-iPhone-P501-S01-TS-20261220-153749.png)、[J09-Loon-iPhone-P501-S01-Exit-20261220-153749.png](../../screenshots/J09-Loon-iPhone-P501-S01-Exit-20261220-153749.png) |
| 2 | +21.636 | 刷新前显示 KR | 15:37:29 KR/NRT | [J09-Loon-iPhone-P501-S02-TS-20261220-153755.png](../../screenshots/J09-Loon-iPhone-P501-S02-TS-20261220-153755.png)、[J09-Loon-iPhone-P501-S02-Exit-20261220-153755.png](../../screenshots/J09-Loon-iPhone-P501-S02-Exit-20261220-153755.png) |
| 3 | +29.741 | 刷新前显示 KR | 15:37:37 KR/NRT | [J09-Loon-iPhone-P501-S03-TS-20261220-153804.png](../../screenshots/J09-Loon-iPhone-P501-S03-TS-20261220-153804.png)、[J09-Loon-iPhone-P501-S03-Exit-20261220-153804.png](../../screenshots/J09-Loon-iPhone-P501-S03-Exit-20261220-153804.png) |
| 4 | +37.834 | 刷新前显示 KR | 15:37:45 KR/NRT | [J09-Loon-iPhone-P501-S04-TS-20261220-153810.png](../../screenshots/J09-Loon-iPhone-P501-S04-TS-20261220-153810.png)、[J09-Loon-iPhone-P501-S04-Exit-20261220-153810.png](../../screenshots/J09-Loon-iPhone-P501-S04-Exit-20261220-153810.png) |
| 5 | +45.935 | 刷新前显示 KR | 15:37:53 KR/NRT | [J09-Loon-iPhone-P501-S05-TS-20261220-153819.png](../../screenshots/J09-Loon-iPhone-P501-S05-TS-20261220-153819.png)、[J09-Loon-iPhone-P501-S05-Exit-20261220-153819.png](../../screenshots/J09-Loon-iPhone-P501-S05-Exit-20261220-153819.png) |
| 6 | +54.035 | 刷新前显示 KR | 15:38:01 KR/NRT | [J09-Loon-iPhone-P501-S06-TS-20261220-153826.png](../../screenshots/J09-Loon-iPhone-P501-S06-TS-20261220-153826.png)、[J09-Loon-iPhone-P501-S06-Exit-20261220-153826.png](../../screenshots/J09-Loon-iPhone-P501-S06-Exit-20261220-153826.png) |
| 7 | +62.135 | 刷新前显示 KR | 15:38:09 KR/NRT | [J09-Loon-iPhone-P501-S07-TS-20261220-153835.png](../../screenshots/J09-Loon-iPhone-P501-S07-TS-20261220-153835.png)、[J09-Loon-iPhone-P501-S07-Exit-20261220-153835.png](../../screenshots/J09-Loon-iPhone-P501-S07-Exit-20261220-153835.png) |
| 8 | +70.235 | 刷新前显示 KR | 15:38:17 KR/NRT | [J09-Loon-iPhone-P501-S08-TS-20261220-153843.png](../../screenshots/J09-Loon-iPhone-P501-S08-TS-20261220-153843.png)、[J09-Loon-iPhone-P501-S08-Exit-20261220-153843.png](../../screenshots/J09-Loon-iPhone-P501-S08-Exit-20261220-153843.png) |
| 9 | +78.335 | 刷新前显示 KR | 15:38:25 KR/NRT | [J09-Loon-iPhone-P501-S09-TS-20261220-153851.png](../../screenshots/J09-Loon-iPhone-P501-S09-TS-20261220-153851.png)、[J09-Loon-iPhone-P501-S09-Exit-20261220-153851.png](../../screenshots/J09-Loon-iPhone-P501-S09-Exit-20261220-153851.png) |
| 10 | +86.435 | 刷新前显示 KR | 15:38:33 KR/NRT | [J09-Loon-iPhone-P501-S10-TS-20261220-153900.png](../../screenshots/J09-Loon-iPhone-P501-S10-TS-20261220-153900.png)、[J09-Loon-iPhone-P501-S10-Exit-20261220-153900.png](../../screenshots/J09-Loon-iPhone-P501-S10-Exit-20261220-153900.png) |
| 11 | +94.536 | 刷新前显示 KR | 15:38:42 KR/NRT | [J09-Loon-iPhone-P501-S11-TS-20261220-153908.png](../../screenshots/J09-Loon-iPhone-P501-S11-TS-20261220-153908.png)、[J09-Loon-iPhone-P501-S11-Exit-20261220-153908.png](../../screenshots/J09-Loon-iPhone-P501-S11-Exit-20261220-153908.png) |
| 12 | +102.635 | 刷新前显示 KR | 15:38:50 KR/NRT | [J09-Loon-iPhone-P501-S12-TS-20261220-153914.png](../../screenshots/J09-Loon-iPhone-P501-S12-TS-20261220-153914.png)、[J09-Loon-iPhone-P501-S12-Exit-20261220-153914.png](../../screenshots/J09-Loon-iPhone-P501-S12-Exit-20261220-153914.png) |
| 13 | +110.735 | 刷新前显示 KR | 15:38:58 KR/NRT | [J09-Loon-iPhone-P501-S13-TS-20261220-153922.png](../../screenshots/J09-Loon-iPhone-P501-S13-TS-20261220-153922.png)、[J09-Loon-iPhone-P501-S13-Exit-20261220-153922.png](../../screenshots/J09-Loon-iPhone-P501-S13-Exit-20261220-153922.png) |
| 14 | +118.835 | 刷新前显示 KR | 15:39:06 KR/NRT | [J09-Loon-iPhone-P501-S14-TS-20261220-153932.png](../../screenshots/J09-Loon-iPhone-P501-S14-TS-20261220-153932.png)、[J09-Loon-iPhone-P501-S14-Exit-20261220-153932.png](../../screenshots/J09-Loon-iPhone-P501-S14-Exit-20261220-153932.png) |
| 15 | +126.934 | 刷新前显示 KR | 15:39:14 KR/NRT | [J09-Loon-iPhone-P501-S15-TS-20261220-153941.png](../../screenshots/J09-Loon-iPhone-P501-S15-TS-20261220-153941.png)、[J09-Loon-iPhone-P501-S15-Exit-20261220-153941.png](../../screenshots/J09-Loon-iPhone-P501-S15-Exit-20261220-153941.png) |

初次导航中 #20223 的手机时间为 15:37:12.899，韩国占位，10.01 秒，上下行 0 B。两次退出重筛只见该条。前 15 个有时间戳的响应均 KR/NRT，末级无法逐条核实，不由失败编号推算，也不能按 15 条独立连接计。追加 P501B 时占位仍选中，另一个新无痕页 #20267 手机 15:40:49.824 经 Claude → 韩国 01 家宽，上下行 2.10/9.80 KB，KR/NRT。这一条只证明它本身的备用节点。

- 开始与结束选择、两次过滤：[J09-Loon-iPhone-P501-Pre-20261220-153709.png](../../screenshots/J09-Loon-iPhone-P501-Pre-20261220-153709.png)、[J09-Loon-iPhone-P501-Selected-20261220-154242.png](../../screenshots/J09-Loon-iPhone-P501-Selected-20261220-154242.png)、[J09-Loon-iPhone-P501-Log-20261220-154005.png](../../screenshots/J09-Loon-iPhone-P501-Log-20261220-154005.png)、[J09-Loon-iPhone-P501-Log2-20261220-154031.png](../../screenshots/J09-Loon-iPhone-P501-Log2-20261220-154031.png)。
- 独立页：[J09-Loon-iPhone-P501B-TS-20261220-154118.png](../../screenshots/J09-Loon-iPhone-P501B-TS-20261220-154118.png)、[J09-Loon-iPhone-P501B-Exit-20261220-154118.png](../../screenshots/J09-Loon-iPhone-P501B-Exit-20261220-154118.png)、[J09-Loon-iPhone-P501B-Log-20261220-154147.png](../../screenshots/J09-Loon-iPhone-P501B-Log-20261220-154147.png)。
- 核对程序和输入：`device-tools/continue_fault_timeline.py`、`results/continue_fault_input.json`、`results/continue_fault_timeline.json`。10 项测试通过，覆盖首窗无响应、错误主机、时序、重复时间、错误配对、地区偏差、主动探测及 P502 五条记录。

### 11.32 P502，自然回切与约百秒两侧独立连接

Mac 15:42:55.619 开始把单个手动占位换回韩国 03，15:42:56.566 控制返回。其他选择不变，延续同一手机、Wi-Fi 环境与同一版配置，未点测速，未重连 VPN。每隔约 30 秒关闭自己的上一个测试页，重建无痕页并发送同主机不同数字编号的公开 trace。每次开始时间以 Mac 计，连接时间用手机本地记录，两个时钟各自相减。第 2 条已经到达 03，继续三次以覆盖约 100 秒及持续性。

| 动作开始 | 手机时间与连接 | 末级 | 上行/下行 KB | 出口 | 同帧时间和出口裁图 |
|---:|---|---|---|---|---|
| +30.003 | 15:43:01.254 #20491 | 韩国 01 家宽 | 2.10 / 9.82 | KR/NRT | [J09-Loon-iPhone-P502-S01-TS-20261220-154327.png](../../screenshots/J09-Loon-iPhone-P502-S01-TS-20261220-154327.png)、[J09-Loon-iPhone-P502-S01-Exit-20261220-154327.png](../../screenshots/J09-Loon-iPhone-P502-S01-Exit-20261220-154327.png) |
| +60.003 | 15:43:31.234 #20504 | 韩国 03 家宽 | 1.99 / 6.12 | KR/KIX | [J09-Loon-iPhone-P502-S02-TS-20261220-154357.png](../../screenshots/J09-Loon-iPhone-P502-S02-TS-20261220-154357.png)、[J09-Loon-iPhone-P502-S02-Exit-20261220-154357.png](../../screenshots/J09-Loon-iPhone-P502-S02-Exit-20261220-154357.png) |
| +90.003 | 15:44:01.227 #20507 | 韩国 03 家宽 | 1.99 / 6.12 | KR/NRT | [J09-Loon-iPhone-P502-S03-TS-20261220-154426.png](../../screenshots/J09-Loon-iPhone-P502-S03-TS-20261220-154426.png)、[J09-Loon-iPhone-P502-S03-Exit-20261220-154426.png](../../screenshots/J09-Loon-iPhone-P502-S03-Exit-20261220-154426.png) |
| +120.001 | 15:44:31.228 #20510 | 韩国 03 家宽 | 1.99 / 6.12 | KR/KIX | [J09-Loon-iPhone-P502-S04-TS-20261220-154456.png](../../screenshots/J09-Loon-iPhone-P502-S04-TS-20261220-154456.png)、[J09-Loon-iPhone-P502-S04-Exit-20261220-154456.png](../../screenshots/J09-Loon-iPhone-P502-S04-Exit-20261220-154456.png) |
| +150.003 | 15:45:01.247 #20659 | 韩国 03 家宽 | 1.99 / 6.13 | KR/NRT | [J09-Loon-iPhone-P502-S05-TS-20261220-154528.png](../../screenshots/J09-Loon-iPhone-P502-S05-TS-20261220-154528.png)、[J09-Loon-iPhone-P502-S05-Exit-20261220-154528.png](../../screenshots/J09-Loon-iPhone-P502-S05-Exit-20261220-154528.png) |

连续 5 个不同连接，5 个不同服务端时间，控制动作间隔 29.998 至 30.002 秒。第 1 条到达备用 01，第 2 条至第 5 条均到 03。首个 03 的动作在 +60.003 秒，页面裁图在 +62.344 秒。手机上 #20491 至 #20504 相隔 29.980 秒。+90、+120 秒均取得新连接和出口证据，可支撑本轮约百秒前后的自然回切观察。不能认定第 60 秒恰好切换，不能证明恢复后从未波动。P303、P402 与本轮观测值不同。这里只验证请求路径及出口，不代替 Claude 登录、对话、流式回复，也不计作香港 J09 或新加坡 J10 整项通过。

- 共同连接图及 03 选中状态：[J09-Loon-iPhone-P502-Log-20261220-154551.png](../../screenshots/J09-Loon-iPhone-P502-Log-20261220-154551.png)、[J09-Loon-iPhone-P502-Selected-20261220-154702.png](../../screenshots/J09-Loon-iPhone-P502-Selected-20261220-154702.png)。逐条对应关系见 `results/continue_series.json` 和 `results/continue_requests.json`。这里 KIX、NRT 是边缘站点，地区取 loc。

### 11.33 韩国专项归位

P502 结束且取证后镜像失去点击响应，只重开镜像并自动接回。先核实手动项仍为 03，再恢复 01，Claude 恢复新加坡家宽。未变更手机证书和抓包，未刷新订阅，未切 Mac 网络。核实测试页的时间与最后一个样本一致才关闭该页，用户原有无痕标签数由 21 回到 20。现为 1219 的仪表盘，仍有 181 个节点。原机场日用配置和 Mac 遗留权限留待整体验收后按交接恢复。

[J09-Loon-iPhone-P5-RestoreKR01-20261220-154904.png](../../screenshots/J09-Loon-iPhone-P5-RestoreKR01-20261220-154904.png)、[J09-Loon-iPhone-P5-RestoreClaude-20261220-154937.png](../../screenshots/J09-Loon-iPhone-P5-RestoreClaude-20261220-154937.png)。

### 11.34 R01 控制变量实现与占位说明修订

本轮新写 `device-tools/continue_probe_variant.py` 与对应单元测试，只接受摘要等于 `cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319` 的公开模板。拒绝本地覆写、多个目标、非预期组和改过的间隔。按 §11.25 的实际测试目的，一次只替换一处 HTTP generate_204 的目标主机，由 www.gstatic.com 换到 [地址已隐去]。General 中的代理测速和单个 fallback 组的定时探测分开，不能互相代替。可逆性按完整配置字节比较，保持节点顺序、规则、DNS、间隔、超时和其他组一致。工具只在内存生成、比对并输出摘要，未加载到真机，也没有请求这些网址。

| 单一替换位置 | 原模板行 | 每个变体的差异 | 逆向还原 |
|---|---:|---:|---|
| General 代理测速 | 25 | 1 字段 | 一致 |
| 香港 | 221 | 1 字段 | 一致 |
| 新加坡 | 227 | 1 字段 | 一致 |
| 新加坡家宽 | 211 | 1 字段 | 一致 |
| 韩国家宽 | 219 | 1 字段 | 一致 |

`fix/continue_probe_docs.patch` 的 SHA-256 为 `a86c5e125f80bcdb5debc3853dbe7ee4dd6207d345a2265f5f7649a2fb927bc0`。接在 §11.27 的四个补丁之后，仅修正生成器注释中“测试和连接都马上失败”的过度断言。手机已有约 10 秒、20.71 秒、50.38 秒的不同记录。对固定归档重放，语法树未变，DNS 修复版、DNS 保护实验版、加速实验版三份产物与原对照逐字节相同，内部校验无错误，撤销补丁后源码一致。详细摘要见 `results/continue_probe_variant.json`。本次不声称改变 Loon 内核，也未解决或认定测速差异的原因。

独立离线复测 9 套，共 124 项，全部通过，见 `results/continue_regressions.json`。包括别名修复 8、DNS 24、首轮时序 10、时间测量 8、导航去重 10、测速配对 13、单变量变体 10、连续时序 16、来源检查 25。这些测试只核程序及证据一致性，不增加真机通过项。自 §11.28 起原报告的 107 处新增截图链接均能在 15:52:14 的备份内找到。

### 11.35 额度预警前断点与下一步

12 月 20 日 15:55:28，备份包自带核验与独立读取均通过，1,176 项、912 张截图，增量索引 537 张。报告、脚本、补丁、结果和进度与工作目录对应。两份接手提示词的当前内容相同，原 08:56 历史副本正文开头有一个空格差异，保留旧文。附加校验程序为 `device-tools/continue_checkpoint_check.py`，默认只读指定包，`--current` 仅在工作目录仍与该包一致时使用。没有把截图或完整断点上传到 GitHub。

为防系统清掉临时文件，另将 §11.23 固定的上游归档只读核对后存入私有进度备份目录 `离线复核/source-9daa3f9.zip`。该包独立于递增断点，SHA-256 为 `32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd`。已从该位置重新执行 §11.34 的验证程序，结果文件与原输出逐字节相同。

| 项目 | 既有证据与下一次操作 |
|---|---|
| J09、C11、L11、R03 | 保留香港手机故障后第 185 秒仍失败、第 221 秒才见 01 的反例。韩国 P501/P502 不覆盖这一结论。优先在相同设备核实香港 04、01 对原目标的独立新请求，做原机场与 1219 往返，之后在本机诊断副本只改“香港”实际父组 300/60 秒。自然恢复和主动测父组各自记录。 |
| R04、R06 | 旧 Chrome 样本 #207 已证明可持续复用，重建标签后依然要核对连接编号。六组各有旧证据，美国另两次 JP 缺编号，只补可归因的新样本。 |
| J10、J15、J17 | 新加坡仅有一个真实家宽时，备用和手动的同名末级不可区分。HTTP/2 不能填作 QUIC。J17 参见 §11.14 的窗口内样本与局限，旧表“没做”仅表示首轮。禁止自行再更新。 |
| C40、L14、C01、C04、C08、C50、C51、C53 | 均按用户要求保留有限样本边界。旧报告内单次的“通过”不得外推。 |
| 设备与交付 | 当前手机停在 1219，临时韩国家宽及 Claude 已归位，原机场日用文件未编辑。Mac 保持联网和防熄屏。整体验收后核对归还日用配置与旧授权。完成 Loon 修复和验证后先汇报，再等用户明确继续。 |

### 11.36 用户指定的额外断点

本轮按用户要求在预计额度切换前加存，15:57:17 的断点由原核验程序和新增独立核对程序共同验证，内容与当时工作目录一致。10:51:51 起至 15:55:28 的 25 个会话断点中最长相邻间隔为 1,710 秒。第 11.35 节列出继续顺序。该断点时手机仍停在 1219，未切回日用原件，本轮临时改动的韩国手动项和 Claude 已归位。没有更改 Mac 网络或开启新订阅窗口，未上传文件，Stash 真机验收未开始。

### 11.37 Claude 接手核对（2026-12-20 17:29:16，北京时间）

本节不含新的真机样本。Claude 从 17:21 起接手，先读交接材料并核查 Mac 进程，没有操作、查看或截取手机，没有切换配置或刷新订阅，没有更改 Mac 网络。

活动监视器的“所有进程”按 caffeinate 过滤无结果，可确认接手时防熄屏未运行。会话内自动备份 16:33:51 之后没有按 1,710 秒周期出包，推定已停止。另有两个父进程为 launchd 的 Python 3.9 进程，用途未核实，未结束。ChatGPT 与 ChatGPT Computer Use 仍在运行，是否仍在操作设备须由用户确认。

Claude 的命令行运行在这台 Mac 上的 Linux 虚拟机内，只能访问用户授权的下载文件夹，不能执行 macOS 上的 caffeinate 或 loon-cli。本节之后的断点由该环境以 TZ=Asia/Shanghai 运行未修改的 `device-tools/continue_checkpoint.py --once`，仍由原 recover23.py 核验。

手机与 Mac 的现场仍以 §11.33、§11.36 及进度文件 15:57:55 记录为准，待下一步 R01 实地复核。§11.35 的继续顺序不变。

### 11.38 R01 现场核对与 R03a 香港正常改选（Claude，2026-12-20 17:32–17:46，北京时间）

**R01 现场。** 17:32 iPhone 镜像由“连接暂停”恢复，用户已确认 GPT 停止操作且其备份与防熄屏进程已结束。iPhone 状态栏为 Wi-Fi。Loon 所有配置文件页勾选 jiakuan-test-20261219.conf，自动分流，181 个节点，39,067 条规则；MitM 灰，脚本、复写为开；“iCloud 同步”“创建时启用 iCloud”均开。国外默认 ▶ 香港 ▶ 香港·手动 ▶ 香港 01；OpenAI ▶ 台湾·无港 ▶ 台湾·手动；Claude 为新加坡家宽；韩国家宽·手动为韩国 01 家宽。“香港”父组蓝选香港·手动（界面 70 ms），香港 01 为 70 ms、04 为 63 ms，均为界面已有读数，不是本次单测。订阅窗口已关，只用缓存。Loon 版本本次未重新查看，沿用 iPhone 3.5.4（1028）的记录。未动 Mac 网络。防熄屏按用户当时“在电脑前，先不管”的指示暂不处理。

- [R01-Loon-iPhone-Claude-Dashboard-20261220-173303.png](../../screenshots/R01-Loon-iPhone-Claude-Dashboard-20261220-173303.png)、[R01-Loon-iPhone-Claude-Policy-20261220-173348.png](../../screenshots/R01-Loon-iPhone-Claude-Policy-20261220-173348.png)、[R01-Loon-iPhone-Claude-Files-20261220-173939.png](../../screenshots/R01-Loon-iPhone-Claude-Files-20261220-173939.png)、[R03-Loon-iPhone-Claude-R03a-Parent-Before-20261220-174134.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Parent-Before-20261220-174134.png)

**R03a 操作。** 按原矩阵只重连手机 VPN：Mac 时间 17:42:14 点 Loon 仪表右上开关断开，17:42:26 再点连接，状态栏出现 VPN。等待超过 1 分钟后，17:44:24 截图确认香港·手动仍为 01，17:44:37 点选香港 04，17:44:38 截图确认 04 蓝选。随即经 iPhone 搜索切回预先新建的独立无痕页（预填 [测试地址已隐去]，未登录）按回车。没有测速，没有动其他组。

| 项目 | 结果 |
|---|---|
| 手机连接 | #242，12-20 17:44:43.231，www.cloudflare.com:443，CONNECT |
| 规则与策略链 | FINAL,国外默认；国外默认 ▶ 香港 ▶ 香港·手动 ▶ 香港 04 |
| 上行 / 下行 | 2.29 KB / 9.00 KB |
| 页面 | ts=1797759883（北京 17:44:43），colo=HKG，loc=HK，http=http/2；ip 行已遮挡 |

**判定。** 本轮 R03a 符合预期：正常状态下改选 04 后，首个独立新连接直接经香港·手动走香港 04。这只是单个样本，不覆盖故障后的 R03b/J09。操作时刻取 Mac 截图时间，连接时刻取手机请求记录，两个时钟没有相减。VPN 重连后请求编号从两三百重新计数，旧 #26xxx 编号不能与之比较。

- [R03-Loon-iPhone-Claude-R03a-Manual-Before-20261220-174424.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Manual-Before-20261220-174424.png)、[R03-Loon-iPhone-Claude-R03a-Selected04-20261220-174438.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Selected04-20261220-174438.png)、[R03-Loon-iPhone-Claude-R03a-Trace-20261220-174446.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Trace-20261220-174446.png)
- [R03-Loon-iPhone-Claude-R03a-Log-20261220-174606.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Log-20261220-174606.png)、[R03-Loon-iPhone-Claude-R03a-Detail-20261220-174620.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Detail-20261220-174620.png)、[R03-Loon-iPhone-Claude-R03a-Chain-20261220-174628.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Chain-20261220-174628.png)

截图为 Claude 屏幕工具取得的 JPEG 转成的 PNG，分辨率 349×769 点，低于 GPT 轮次的 698×1540，必要处另取放大图。提交到 Mac 时文件附加了 ICC 配置，像素与原 PNG 逐点一致，results/continue_capture.json 的 sha256 按 Mac 实际文件登记，原值另存于 container_png_sha256。

**附带观察，只记录。** 重连后 17:45:45.530 的 #263 和 17:45:45.742 的 #267 两条 replace-me.invalid:443 经 FINAL,国外默认 ▶ 香港 04，上行约 1.5 KB，下行 0 B。主机名与 1219 模板第 51 行“订阅1”的占位链接一致，推断是 Loon 重连后尝试拉取占位订阅，请求经代理发出且无响应。真实订阅来源未刷新。是否每次重连都会发生、真实订阅更新是否同样经国外默认出站，需另行观察，暂不归因、不判通过或失败。

**更正 §11.37。** 该节写“运行未修改的 continue_checkpoint.py”。实际情况是：虚拟机挂载不支持硬链接（[域名已隐去] 报 EXDEV），所以用私有包装脚本经 runpy 运行原脚本，只把 [域名已隐去] 换成“独占创建、逐字节复制、比对”。仓库内脚本本身未改，核验仍由原 recover23.py 和 continue_checkpoint_check.py 完成。

### 11.39 R03a 同名香港 01/04 的原机场同机往返（Claude，2026-12-20 17:57–18:11，北京时间）

同一 iPhone、同一 Wi-Fi，目标都是 https://www.cloudflare.com/cdn-cgi/trace，每轮新开无痕页，只改查询标记。没有登录、测速或刷新订阅。切换配置一律用“所有配置文件”的长按菜单“应用”，不单击文件名。每轮开始前先关闭上一轮的测试页，用户原有的 20 个无痕标签没有动。

| 轮次 | 配置与选择 | 手机连接 | 规则与末级 | 服务端时间与地区 | 上行 / 下行 KB |
|---|---|---|---|---|---|
| R03a | 1219，香港·手动 04（§11.38） | #242 17:44:43.231 | FINAL,国外默认 ▶ 香港 ▶ 香港·手动 ▶ 香港 04 | 17:44:43 HK / HKG | 2.29 / 9.00 |
| A1 | 日用原件 MESL.conf，未改任何选择 | #551 17:58:55.597 | FINAL,Final；Final ▶ Proxy ▶ Fallback ▶ ⚠️ ▶ 香港 01 | 17:58:55 HK / HKG | 2.28 / 8.99 |
| D10 | 排重副本 audit-1219-source.lcf，Proxy 临时直选香港 04 | #601 18:01:44.912 | FINAL,Final ▶ 香港 04 | 18:01:45 HK / HKG | 2.29 / 8.96 |
| D11 | 同一副本，Proxy 临时直选香港 01 | #625 18:03:03.706 | FINAL,Final ▶ 香港 01 | 18:03:03 HK / HKG | 2.29 / 9.00 |
| B1 | 1219，香港·手动 04 | #849 18:05:11.748 | FINAL,国外默认 ▶ 香港 04 | 18:05:11 HK / HKG | 2.29 / 8.99 |
| B2 | 1219，香港·手动 改回 01 | 请求记录随后被清空，没有编号 | 无记录 | 18:09:13 HK / HKG | 无记录 |
| B2b | 同 B2，重做 | #1109 18:11:29.829 | FINAL,国外默认 ▶ 香港 01 | 18:11:30 HK / HKG | 2.29 / 8.98 |

出口地址只比较“相同或不同”，不记录地址。末级为香港 04 的 #242、#601、#849 三次 trace 的出口相同；末级为香港 01 的 #551、#625、B2、#1109 四次相同；两组之间不同。

**判定。** 正常状态下，同名香港 01、04 在原机场排重副本和 1219 中都按所选节点出站，同名节点的出口一致，A→B→A 往返没有差异。日用原件的 Proxy 只能选 Fallback、Auto，选不到香港 04，与 §11.3、§11.12 相同。这是原件来源重名造成的，不能归因到 1219。A1 走带警告的备用链落到香港 01，这次 loc=HK，和 §11.3 访问 claude.ai 时的 loc=CA 不同，原因未查。以上只是正常状态的对照，不覆盖 J09/R03b 故障后的行为。

切换时刻：17:57:2x 应用 MESL.conf，18:00:02 应用副本，18:04:30 重新应用 1219（蓝勾、VPN）。副本 Proxy 已于 18:03:46 恢复为 Fallback，1219 的香港·手动已于 18:08:24 恢复为 01。

- 原件：[R03-Loon-iPhone-Claude-A1-Profile-20261220-175725.png](../../screenshots/R03-Loon-iPhone-Claude-A1-Profile-20261220-175725.png)、[R03-Loon-iPhone-Claude-A1-Proxy-20261220-175751.png](../../screenshots/R03-Loon-iPhone-Claude-A1-Proxy-20261220-175751.png)、[R03-Loon-iPhone-Claude-A1-Trace-20261220-175859.png](../../screenshots/R03-Loon-iPhone-Claude-A1-Trace-20261220-175859.png)、[R03-Loon-iPhone-Claude-A1-Log-20261220-175918.png](../../screenshots/R03-Loon-iPhone-Claude-A1-Log-20261220-175918.png)
- 副本：[R03-Loon-iPhone-Claude-D10-Profile-20261220-180002.png](../../screenshots/R03-Loon-iPhone-Claude-D10-Profile-20261220-180002.png)、[R03-Loon-iPhone-Claude-D10-ProxyMembers-20261220-180020.png](../../screenshots/R03-Loon-iPhone-Claude-D10-ProxyMembers-20261220-180020.png)、[R03-Loon-iPhone-Claude-D10-Selected04-20261220-180031.png](../../screenshots/R03-Loon-iPhone-Claude-D10-Selected04-20261220-180031.png)、[R03-Loon-iPhone-Claude-D10-Trace-20261220-180148.png](../../screenshots/R03-Loon-iPhone-Claude-D10-Trace-20261220-180148.png)、[R03-Loon-iPhone-Claude-D10-Log-20261220-180210.png](../../screenshots/R03-Loon-iPhone-Claude-D10-Log-20261220-180210.png)、[R03-Loon-iPhone-Claude-D11-Selected01-20261220-180237.png](../../screenshots/R03-Loon-iPhone-Claude-D11-Selected01-20261220-180237.png)、[R03-Loon-iPhone-Claude-D11-Trace-20261220-180307.png](../../screenshots/R03-Loon-iPhone-Claude-D11-Trace-20261220-180307.png)、[R03-Loon-iPhone-Claude-D11-Log-20261220-180327.png](../../screenshots/R03-Loon-iPhone-Claude-D11-Log-20261220-180327.png)、[R03-Loon-iPhone-Claude-D11-RestoreFallback-20261220-180346.png](../../screenshots/R03-Loon-iPhone-Claude-D11-RestoreFallback-20261220-180346.png)
- 1219：[R03-Loon-iPhone-Claude-B1-Profile-20261220-180430.png](../../screenshots/R03-Loon-iPhone-Claude-B1-Profile-20261220-180430.png)、[R03-Loon-iPhone-Claude-B1-Trace-20261220-180515.png](../../screenshots/R03-Loon-iPhone-Claude-B1-Trace-20261220-180515.png)、[R03-Loon-iPhone-Claude-B1-Log-20261220-180701.png](../../screenshots/R03-Loon-iPhone-Claude-B1-Log-20261220-180701.png)、[R03-Loon-iPhone-Claude-B2-Restore01-20261220-180824.png](../../screenshots/R03-Loon-iPhone-Claude-B2-Restore01-20261220-180824.png)、[R03-Loon-iPhone-Claude-B2-Trace-20261220-180916.png](../../screenshots/R03-Loon-iPhone-Claude-B2-Trace-20261220-180916.png)、[R03-Loon-iPhone-Claude-B2-LogReset-20261220-181014.png](../../screenshots/R03-Loon-iPhone-Claude-B2-LogReset-20261220-181014.png)、[R03-Loon-iPhone-Claude-B2b-Trace-20261220-181133.png](../../screenshots/R03-Loon-iPhone-Claude-B2b-Trace-20261220-181133.png)、[R03-Loon-iPhone-Claude-B2b-Log-20261220-181145.png](../../screenshots/R03-Loon-iPhone-Claude-B2b-Log-20261220-181145.png)
- 重连后的占位订阅请求：[R03-Loon-iPhone-Claude-R03a-Placeholder-20261220-174552.png](../../screenshots/R03-Loon-iPhone-Claude-R03a-Placeholder-20261220-174552.png)

**请求记录被清空，只记录。** B2 发出后，18:10:14 查看时请求记录最早一条是 #926 18:09:38.076 replace-me.invalid:443，之前的 #849 等都不在了。紧接着是 18:09:40 三条到 17.253.114.x:123 的 UDP（时间同步），与 17:42 手动重连后的样子相似。推断 18:09:13 到 18:09:38 之间隧道或请求记录被重置，原因未知；这段时间没有点开关，也没有切换配置。是否是客户端扩展重启或内存原因（对应 C59），需要看调试日志或等下次复现再核对。B2 因此缺请求编号，由 B2b 补上。

**疑似资源更新请求，只记录。** 18:10:11.616 的 #1099 经 FINAL,国外默认 ▶ 香港 01，上行 1.82 KB、下行 5.85 KB，主机名属于机场服务商域名（截图已遮挡）。18:10:11.629 的 #1103 是另一个未知域名，路径相同（截图已遮挡）。两条都在疑似重置后约 33 秒出现。本轮没有手动更新任何订阅或资源，也没有打开来源详情。目前不能确定发起方是 Loon 的资源自动更新、其他 App 还是系统，暂不判定为订阅刷新。如果确认是 Loon 自动更新，需要和“窗口外禁止刷新”的要求一起评估。replace-me.invalid 在 18:09:38 再次出现（#926），说明它不只在手动重连时出现。

**操作失误及恢复，如实记录。** 18:05 从 Safari 切回 Loon 时，界面停在“所有配置文件”页，没有底部标签栏。按仪表标签的坐标点下去，误点中了列表里的一份配置，打开了它的文本编辑页。按点击位置和页头推断是 Loon.conf，不是 1219，也不是 MESL.conf。随后的点击和输入把“cloudflare”10 个字符插到了第 9 行 allow-wifi-access = true 的末尾。发现后选中这段改回 true，用左上返回键退出，没有点保存（✓），退出时没有提示，列表里这份文件的“上次更新”仍为 11-27 08。编辑页截图不保存。此后每次点底部标签前，先确认标签栏在屏上。

### 11.40 J09 / R03b 香港单个占位与自然恢复，iPhone 1219（Claude，2026-12-20 18:14–18:28，北京时间）

同一 iPhone、同一 Wi-Fi，配置 jiakuan-test-20261219.conf，国外默认 ▶ 香港 ▶ 香港·手动。目标都是 https://www.cloudflare.com/cdn-cgi/trace，未登录。全程没有测速，没有重连 VPN，没有动其他组，也没有刷新订阅；主动测速留给 R03c 单列。操作时刻取 Mac 时钟（截图返回时刻或按批内动作推算），连接时刻取手机请求记录。本轮两者对照 #1551 时相差不到 1 秒，但仍不跨时钟精确相减。出口地址只比较“相同或不同”，不记录地址。

**准备。** 18:14:53 香港·手动由 01 改选 04，滚动到 04 与“香港·无可用节点”同屏，之后只点这两行。18:15:53 新页 j09pre 的 trace 为 HKG / HK，出口与 R03a 的香港 04 组相同（这条未截请求记录）。

**第 1–2 步：占位后的前两分钟，同页刷新。** 18:17:05.0 点选“香港·无可用节点”（Mac 截图时刻）。约 18:17:09 在预先新建的无痕页提交 ?c=j09s，此后约每 7–8 秒按一次 ⌘R，到 18:19:18 共刷新约 16 次。18:17:09–18:17:47 页面一直空白加载；约 18:18:00 起显示“Safari 浏览器打不开网页，因为服务器已停止响应”。约 18:19 起地址栏变成 data:text/html，说明之后的 ⌘R 只是重载 Safari 自己的错误页，没有再向目标发请求，这几次不计样本。前两分钟内没有一次取得 trace。

**R03b 第 2 步：之后每约 30 秒新开一页。**

| 样本 | 提交（Mac） | 手机连接 | 末级 | 页面 |
|---|---|---|---|---|
| n1 | 约 18:19:45 | 记录未保留 | 无记录 | 提交后 14 秒仍空白加载 |
| n2 | 约 18:20:28 | #1547 18:20:37.095，29.64 s，0 B / 0 B | 香港·无可用节点 | 空白加载 |
| n3 | 约 18:21:14 | #1551 18:21:13.728，2.29 / 8.98 KB | FINAL,国外默认 ▶ 香港 01 | ts=1797762073，HKG / HK，出口与香港 01 组相同 |

从点选占位起算，+212 秒时开始的 #1547 仍走占位并失败，+248.7 秒的 #1551 才首次观察到经香港 01 接管。这和旧轮“第 185 秒仍失败、第 221 秒才见 01”是同一现象，在同一台手机上复现。n1 前后的请求记录已被列表淘汰，无法补查。

**第 3–4 步：约 18:23:17（±3 秒，按批内动作推算）点回香港 04，之后每约 30 秒新开一页。**

| 样本 | 距点回 | 手机连接或页面时间 | 末级 / 出口 |
|---|---|---|---|
| r1 | 约 +15 s | ts=1797762212（18:23:32） | 出口与香港 01 组相同 |
| r2 | 约 +71 s | ts=1797762268（18:24:28） | 出口与香港 01 组相同 |
| r3 | 约 +113 s | ts=1797762310（18:25:10） | 出口与香港 01 组相同 |
| r4 | 约 +142 s | #1601 18:25:39.694，2.00 / 5.43 KB | 国外默认 ▶ 香港 ▶ 香港 01（绕过香港·手动） |
| r5 | 约 +206 s | #1815 18:26:42.891，2.29 / 8.97 KB | 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 香港 04 |
| r6 | 约 +280 s | ts=1797762477（18:27:57） | 出口与香港 04 组相同 |

r1–r3 的末级只按出口相同推断，r4、r5 有请求记录和策略链。点回 04 后，最后一次观察到 01 在约 +142 秒，首次观察到 04 在约 +206 秒，r6 再次为 04。r4 与 r5 之间因查请求记录相隔 64 秒，不能据此定出精确切换时刻。

**判定。** 按原矩阵，J09 第 2 步“一直失败超过 2 分钟、始终没换到香港别的节点”记**不通过**：前两分钟内所有刷新均失败，约 4 分钟后才由香港 01 接管。没有走别的地区，没有 DIRECT，没有 loc=CN。第 4 步约 3.5 分钟内回到 04，10 分钟内回来，按矩阵只记录。上层“香港”在故障后绕过香港·手动直选香港 01，与 fix/Loon-HK04-issue.md 记录的故障转移状态保留一致。本轮只完成复现，原因和修复要在 R03c 及“只改香港父组间隔 300/60 秒”的诊断副本对照后才能判断，这里不下结论。

- 准备与选择：[J09-Loon-iPhone-Claude-HK-Pre04-20261220-181453.png](../../screenshots/J09-Loon-iPhone-Claude-HK-Pre04-20261220-181453.png)、[J09-Loon-iPhone-Claude-HK-SameScreen-20261220-181502.png](../../screenshots/J09-Loon-iPhone-Claude-HK-SameScreen-20261220-181502.png)、[J09-Loon-iPhone-Claude-HK-Pre-Trace-20261220-181556.png](../../screenshots/J09-Loon-iPhone-Claude-HK-Pre-Trace-20261220-181556.png)、[J09-Loon-iPhone-Claude-HK-Placeholder-20261220-181705.png](../../screenshots/J09-Loon-iPhone-Claude-HK-Placeholder-20261220-181705.png)、[J09-Loon-iPhone-Claude-HK-Reselect04-20261220-182317.png](../../screenshots/J09-Loon-iPhone-Claude-HK-Reselect04-20261220-182317.png)
- 故障段：[J09-Loon-iPhone-Claude-HK-S-Blank-20261220-181718.png](../../screenshots/J09-Loon-iPhone-Claude-HK-S-Blank-20261220-181718.png)、[J09-Loon-iPhone-Claude-HK-S-NoResponse-20261220-181800.png](../../screenshots/J09-Loon-iPhone-Claude-HK-S-NoResponse-20261220-181800.png)、[J09-Loon-iPhone-Claude-HK-S-DataURL-20261220-181904.png](../../screenshots/J09-Loon-iPhone-Claude-HK-S-DataURL-20261220-181904.png)、[J09-Loon-iPhone-Claude-HK-N3-Trace-20261220-182120.png](../../screenshots/J09-Loon-iPhone-Claude-HK-N3-Trace-20261220-182120.png)、[J09-Loon-iPhone-Claude-HK-Log-N2N3-20261220-182200.png](../../screenshots/J09-Loon-iPhone-Claude-HK-Log-N2N3-20261220-182200.png)、[J09-Loon-iPhone-Claude-HK-LogWindow-20261220-182215.png](../../screenshots/J09-Loon-iPhone-Claude-HK-LogWindow-20261220-182215.png)
- 恢复段：[J09-Loon-iPhone-Claude-HK-R1-Trace-20261220-182336.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R1-Trace-20261220-182336.png)、[J09-Loon-iPhone-Claude-HK-R2-Trace-20261220-182432.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R2-Trace-20261220-182432.png)、[J09-Loon-iPhone-Claude-HK-R3-Trace-20261220-182514.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R3-Trace-20261220-182514.png)、[J09-Loon-iPhone-Claude-HK-R4-Trace-20261220-182543.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R4-Trace-20261220-182543.png)、[J09-Loon-iPhone-Claude-HK-R4-Log-20261220-182606.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R4-Log-20261220-182606.png)、[J09-Loon-iPhone-Claude-HK-R4-Chain-20261220-182617.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R4-Chain-20261220-182617.png)、[J09-Loon-iPhone-Claude-HK-R5-Trace-20261220-182647.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R5-Trace-20261220-182647.png)、[J09-Loon-iPhone-Claude-HK-R5-Log-20261220-182718.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R5-Log-20261220-182718.png)、[J09-Loon-iPhone-Claude-HK-R5-Chain-20261220-182732.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R5-Chain-20261220-182732.png)、[J09-Loon-iPhone-Claude-HK-R6-Trace-20261220-182801.png](../../screenshots/J09-Loon-iPhone-Claude-HK-R6-Trace-20261220-182801.png)

**更正 §11.39 的“请求记录被清空”。** 本轮看到请求列表最早只保留到约 1.5–2 分钟前（18:22:15 时最早是 18:20:27 的 #1376），而且编号一直连续增长（849 → 926 → 1551），没有像 17:42 手动重连后那样从两三百重新编号。所以 18:09 的现象更可能是客户端请求列表只保留最近一段，而不是隧道重置；§11.39 中“推断隧道或请求记录被重置”和对应 C59 的猜测撤回。今后每条样本要在发出后约一分钟内查请求记录。

**补充观察，只记录。** replace-me.invalid 在 18:11:49（#1115、#1118）又出现两次，和 17:45:45、18:09:38 一样，都紧跟在 Claude 把 Loon 切回前台之后。推断与 Loon 回到前台时检查远程资源有关，尚未验证。18:10:11 那条机场服务商域名请求也在一次切回前台之后。

**更正截图遮挡。** §11.38、§11.39 中 7 张 trace 截图（R03a、A1、D10、D11、B1、B2、B2b）原先的遮挡框偏下一行，ip 行仍可见。已于 18:3x 重新遮挡并覆盖这 7 个文件，results/continue_capture.json 的 sha256 已同步更新。17:50:16 与 18:14:26 两个私有断点包里仍是旧图，只能本机保存，不得外传或上传；是否删除由用户决定。

### 11.41 R03c 故障后对“香港”父组主动测速，iPhone 1219（Claude，2026-12-20 18:34–18:41，北京时间）

条件同 §11.40，本节单列主动测速，不并入自然恢复。18:34:13 点选“香港·无可用节点”，之后约每 30 秒新开一页。c1–c9（约 +27 至 +276 秒）都停在空白加载；c10（约 +305 秒）取得 trace，ts=1797763158（18:39:18），HKG / HK，出口与香港 01 组相同。这轮从占位到接管的时间比 §11.40 的 +248.7 秒还长，因为没有保留请求编号，只能按页面状态记录。

18:39:45 点回香港 04。滚动到“香港”父组展开后，看到父组仍蓝选香港 01，香港·手动没有被选中。18:40:30 对“香港”父组点“延迟测试”，读数刷新后父组暂时仍显示香港 01。随后新开一页：

| 样本 | 手机连接 | 末级 | 页面 |
|---|---|---|---|
| T1 | #2608 18:40:55.974，2.29 / 8.99 KB | FINAL,国外默认 ▶ 香港 04 | ts=1797763256，HKG / HK，出口与香港 04 组相同 |

18:41:22 再看父组，已显示“香港·手动 ▶ 香港 04”，香港·手动蓝选。从点测速到 T1 约 26 秒（其中包括切换 App、开新页的操作时间），从点回 04 起算约 71 秒。对比 §11.40 自然恢复约 206 秒，以及旧手机样本 #1268 在测速后约 18 秒回到 04、Mac 测父组后 9–12 秒，本轮再次说明：对实际承载流量的父组主动测速，可以让手选节点较快生效。这仍是单个样本，只说明这个操作有效，不能替代修复，也不能说明它能防止再次进入故障转移状态。

- [R03-Loon-iPhone-Claude-R03c-Placeholder-20261220-183414.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-Placeholder-20261220-183414.png)、[R03-Loon-iPhone-Claude-R03c-C9-Blank-20261220-183855.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-C9-Blank-20261220-183855.png)、[R03-Loon-iPhone-Claude-R03c-C10-Trace-20261220-183924.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-C10-Trace-20261220-183924.png)、[R03-Loon-iPhone-Claude-R03c-Reselect04-20261220-183945.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-Reselect04-20261220-183945.png)、[R03-Loon-iPhone-Claude-R03c-Parent-Before-20261220-184024.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-Parent-Before-20261220-184024.png)、[R03-Loon-iPhone-Claude-R03c-ParentTest-20261220-184030.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-ParentTest-20261220-184030.png)、[R03-Loon-iPhone-Claude-R03c-T1-Trace-20261220-184100.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-T1-Trace-20261220-184100.png)、[R03-Loon-iPhone-Claude-R03c-Parent-After-20261220-184122.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-Parent-After-20261220-184122.png)、[R03-Loon-iPhone-Claude-R03c-T1-Log-20261220-184122.png](../../screenshots/R03-Loon-iPhone-Claude-R03c-T1-Log-20261220-184122.png)

### 11.42 占位订阅随 App 回到前台反复下载：复现（Claude，2026-12-20 18:43–18:44）

用户要求查清 §11.38–11.40 记录的 replace-me.invalid 请求并给出修改办法。18:43 只读打开“所有节点”：本地节点 7、MESL 174、订阅1 为 0 且显示“下载失败”。MESL 的副标题是到期日和流量，截图已遮挡；页面顶部的刷新按钮和各条目都没有点。

单变量复现：18:43:59 起从 Loon 切到 Safari，停留约 12 秒，约 18:44:13 切回 Loon，期间没有其他操作。重新打开请求记录，看到 #2638 18:44:19.535、#2642 18:44:20.028 两条 replace-me.invalid:443，都走 FINAL,国外默认 ▶ 香港 04，上行约 1.5 KB，下行 0 B。此前的 17:45:45、18:09:38、18:11:49、18:21:41、18:41:18 也都紧跟在切回 Loon 之后。replace-me.invalid 正是 1219 模板第 51 行“订阅1”的占位地址（enabled=true）。

由此判断：手机测试文件里的“订阅1”仍是启用的占位来源，下载一直失败，Loon 每次回到前台都会重试，重试请求按规则走“国外默认”的代理节点发出。.invalid 是保留域名，不会解析成功，所以没有把真实信息发出去，但每次回前台都会白发两条请求，“订阅1”也一直显示下载失败。这个现象来自生成器写出的启用状态占位行，叠加了“用户在 App 里另加订阅而没有替换占位行”的用法；用户手机上就是这样（订阅加在单独的 MESL 来源里）。18:10:11 那条机场域名请求本次没有再出现，是否是 MESL 按间隔自动更新尚未确认。下一步写修复并在手机上做停用、恢复的正反对照，见下一节。

- [J17-Loon-iPhone-Claude-AllNodes-20261220-184327.png](../../screenshots/J17-Loon-iPhone-Claude-AllNodes-20261220-184327.png)、[J17-Loon-iPhone-Claude-FG-Before-20261220-184342.png](../../screenshots/J17-Loon-iPhone-Claude-FG-Before-20261220-184342.png)、[J17-Loon-iPhone-Claude-FG-After-20261220-184429.png](../../screenshots/J17-Loon-iPhone-Claude-FG-After-20261220-184429.png)

### 11.43 Claude 交接小结（2026-12-20 18:52:54，北京时间）

因为用户的 5 小时额度将用尽，本轮在此停止，交给下一位接手。本节只汇总，细节见 §11.37–11.42。

| 项目 | 状态 | 依据 |
|---|---|---|
| R01 现场核对 | 完成 | §11.38 |
| R03a 正常改选 01→04 | 符合预期，单样本 | §11.38 |
| 同名 01/04 原机场往返 | 正常；日用原件 Proxy 选不到 04（来源重名，不归因 1219） | §11.39 |
| J09 / R03b 香港占位与自然恢复 | **复现旧失败**：+212 s 仍失败，+248.7 s 才见 01；点回 04 后约 +206 s 回到 04。J09 第 2 步记不通过 | §11.40 |
| R03c 故障后测父组 | 测速后约 26 s 回到 04，单样本 | §11.41 |
| 占位订阅反复下载 | 已复现原因：启用状态的“订阅1”占位行，下载失败后每次回前台重试。**修复代码和手机正反验证未完成** | §11.42 |
| 机场域名请求（18:10:11） | 只见一次，未复现，未定性 | §11.39、§11.42 |
| 香港父组 300/60 秒诊断副本对照 | 未做 | §11.35 |
| R04、R06、J10 等 | 未做 | §11.35 |

**占位订阅的修复方案（未实施，留给下一位）。** 在固定源码叠加既有五个补丁（loon-dns、guard53、fast、continue_source_validation、continue_probe_docs）后，emit_loon.py 第 181–185 行对 SUB_PLACEHOLDER 仍写 enabled=true。建议：只在使用占位地址时改写 enabled=false，并在文件头说明“换成自己的网址后改为 true，或在 App 里另加订阅后删除这一行”；verify.check_home_loon 增加一条，占位地址处于启用状态时报错，同时允许“只有一条停用的占位行”的模板通过，真实地址仍要求至少一条启用。tests/test_home.py 第 339、352、376 行和 check_home_vs_simple 的比较需要相应调整。先写能复现的最小测试（原版应失败），再改代码，跑 test_home 等回归。手机端验证：在 1219 测试文件“所有节点”里长按“订阅1”选“禁用”，切后台再回前台，确认不再出现 replace-me.invalid；再启用复核问题回来；最后恢复为启用。Stash、Quantumult X、mihomo 的占位订阅可能有同类问题，未验证。

**现场。** 手机仍为 1219 测试配置，香港·手动 临时为 04（原 01，未恢复）；Safari 无痕组多一个测试页 r03cT1（用户原有 20 个未动）。排重副本 Proxy 已恢复 Fallback，日用 MESL.conf 只应用过一次、未改选择。订阅未刷新，Mac 网络未动。17:50:16、18:14:26 两个私有断点包含未遮挡 ip 的旧截图，不得外传，是否删除由用户决定。

### 11.44 R01 接手核验与香港 01 归位（GPT，2026-12-20 19:12:08，北京时间）

上轮记录确认释放控制。本轮检查未见另一个运行中的代理或接续脚本。Mac Wi-Fi 活跃，macOS 27.0.1、Loon 0.6.0（1030），只读 doctor、status、policy get 确认 MESL_1.conf 已连接，AI 和 Proxy 均台湾 08 家宽。CLI 连接、网络测试、请求记录开启，配置、插件、MitM、MCP 关闭。只为工作时段加临时防熄屏。没有切换 Mac 网络。

自动认证接回手机后，Wi-Fi 图标、自动分流、181 节点。所有配置文件页本地 jiakuan-test-20261219.conf 有蓝勾，iCloud 两项开。MitM 关，脚本及复写沿用开。国外默认 → 香港 → 香港·手动 → 香港 04，OpenAI → 台湾·无港 → 台湾·手动，Claude → 新加坡家宽。未测运营商，未点测速或更新。19:11（Mac）归位香港·手动，截图前为蓝选 04，后为蓝选 01。这里核对选择状态，不作出站判定。

用 replace 过滤到 #3067，手机 19:05:38.149，131 ms，replace-me.invalid，FINAL、国外默认、香港 04，CONNECT 上行 1.51 KB、下行 0 B。只记录可见的一条。尚未做禁用对照，不从单条推断请求次数或服务商更新。订阅窗口关闭，约束同 §11.35。继续核查韩国和上一轮测试页。

本轮证据见 [J17-Loon-iPhone-G6-Resume-20261220-190735.png](../../screenshots/J17-Loon-iPhone-G6-Resume-20261220-190735.png)、[R01-Loon-iPhone-G6-WiFi-20261220-190801.png](../../screenshots/R01-Loon-iPhone-G6-WiFi-20261220-190801.png)、[R01-Loon-iPhone-G6-Profile-20261220-191001.png](../../screenshots/R01-Loon-iPhone-G6-Profile-20261220-191001.png)、[R01-Loon-iPhone-G6-HKParent04-20261220-191026.png](../../screenshots/R01-Loon-iPhone-G6-HKParent04-20261220-191026.png)、[R01-Loon-iPhone-G6-PolicyBefore-20261220-191044.png](../../screenshots/R01-Loon-iPhone-G6-PolicyBefore-20261220-191044.png)、[R01-Loon-iPhone-G6-ManualBefore-20261220-191105.png](../../screenshots/R01-Loon-iPhone-G6-ManualBefore-20261220-191105.png)、[R01-Loon-iPhone-G6-ManualRestore-20261220-191118.png](../../screenshots/R01-Loon-iPhone-G6-ManualRestore-20261220-191118.png)。

### 11.45 R01 两项归位完成与占位请求基线（GPT，2026-12-20 19:15:16，北京时间）

19:12–19:14（Mac）。七个普通手动组依次为香港 01、台湾 01、日本 01、新加坡 01、韩国 01 家宽、美国 01、其他地区菲律宾 01。五个家宽手动组选中新加坡 12、台湾 05、日本 08、美国 10、韩国 01。国外默认 → 香港 → 香港·手动 → 香港 01，OpenAI → 台湾·无港，Claude → 新加坡家宽。只复核本轮相关选项，尚未主动测速。通过无痕地址栏前后段、r03cT1 及时间戳 1797763256 核对上一轮页面，只关闭该页，菜单显示当前无痕页从 21 回到 20。没有保存用户页面截图。

恢复后切回 Loon 并重新用 replace 筛选，见 #3293，手机 19:14:05.007，248 ms，replace-me.invalid，FINAL、国外默认、香港 01，CONNECT 上行 1.50 KB、下行 0 B。对照 §11.44 的香港 04，两节点均有该类请求。Mac 操作时间和手机时间有偏差，不跨时钟相减，不以筛选结果断言每次固定出现两条。未主动更新订阅，未改变 Mac 网络。

本轮证据见 [R01-Loon-iPhone-G6-Regions-20261220-191232.png](../../screenshots/R01-Loon-iPhone-G6-Regions-20261220-191232.png)、[R01-Loon-iPhone-G6-HomeGroups-20261220-191239.png](../../screenshots/R01-Loon-iPhone-G6-HomeGroups-20261220-191239.png)、[R01-Loon-iPhone-G6-PolicyRestore-20261220-191435.png](../../screenshots/R01-Loon-iPhone-G6-PolicyRestore-20261220-191435.png)、[J17-Loon-iPhone-G6-Pre01-20261220-191457.png](../../screenshots/J17-Loon-iPhone-G6-Pre01-20261220-191457.png)。

### 11.46 J17 占位订阅生成器修复与首轮复验（GPT，2026-12-20 19:23:54，北京时间）

固定源归档与 §11.35 一致。按 §11.43 顺序以 patch -p1 -F 0 叠加五补丁，无偏移。旧版模板 enabled=true，单独校验和与简易版对比均会放过启用占位，又拒绝停用占位。先写 3 项测试，旧版 3 项断言均失败。随后在隔离副本修改 generator/emit_loon.py、generator/verify.py 和 tests/test_home.py。只对家宽版的保留占位主机默认停用，文件头说明替换网址后须启用，另加时可删除占位行或保持停用。独立校验仅允许明确停用的单个标准占位作为空模板。混合来源仍至少有一个真实来源启用，拒绝启用占位、重名和矛盾开关。配对检查只按整行末尾转换占位开关，保留真实来源参数、顺序和地址。真实来源用离线假数据测试。

首轮修改后发现测试把注释中的 [General] 误认作节名，改为整行匹配，3 项均通过。`results/continue_placeholder_focused.json` 保留前后结果。第六补丁 `fix/continue_placeholder.patch`，SHA-256 为 `cea84364c7f4569c87f9a29f6d0b83c9f48f4ee834a81830c062c6c18f14ee2e`。已有 Python 3.12 环境执行 `python -I -B device-tools/continue_placeholder.py <固定源归档>`，输出见 `results/continue_placeholder.json`。五个行为断言旧版均不满足、修复版均满足，公开文件结构检查零错。除清单外 29 项只有 Loon 家宽版变化，默认、保护、仅香港 60 秒、双组 60 秒四个变体除说明和占位行以外的有效内容均一致。反向 patch -R -p1 完整还原，未改上游分支。首次四套回归超出 360 秒，已换更长上限重跑，暂不计结果。

现场重新核对，7 个本地节点、真实缓存 174、订阅1 为 0 且下载失败。镜像一度失去点击响应，单独重启镜像后自动认证接回，未操作手机 VPN。用户明确服务商默认关闭更新接口，只有手工开窗才能成功更新。§11.14.1 的 24 小时是客户端设置，不能证明接口可用。18:10 的请求与中午手工操作相隔约 6 小时，未确认是哪类请求。本轮未主动更新，手机正反验证待做。

本轮证据见 [J17-Loon-iPhone-G6-PreSource-20261220-192323.png](../../screenshots/J17-Loon-iPhone-G6-PreSource-20261220-192323.png)、[J17-Loon-iPhone-G6-CacheCounts-20261220-192325.png](../../screenshots/J17-Loon-iPhone-G6-CacheCounts-20261220-192325.png)。

### 11.47 J17 停用零节点占位后的两次回前台（GPT，2026-12-20 19:27:42，北京时间）

用户单独确认仅在 1219 本地测试配置及诊断副本中临时切换零节点占位来源。Mac 19:24:26 选择「禁用」，再次长按出现「启用」。19:25:05 和 19:26:15 从 Loon 仪表经主屏幕、应用切换器返回，分别在 19:25:20.513、19:26:26.051 选择 Loon。每次回前台都打开请求记录，输入 replace，退出筛选再重输。复查完成于 19:25:55.483、19:26:39.590。两次最新均为停用前 #3399，均未出现新的匹配请求。重新进节点页见禁用标记、0 节点和「启用」菜单。旧的下载失败文字仍在，不把历史失败字样当作新请求。

手机 #3396 为 19:20:51.822、454 ms，#3399 为 19:20:52.285、134 ms，均经国外默认、香港 01，分别上行 1.50 和 1.51 KB、下行 0 B。旧 #3293 在本轮仍可见，保留时间超过十分钟。§11.40 的可见时间范围不可当作固定时限。没有点更新、编辑或进入真实来源。本断点待复启空占位并对照。

本轮证据见 [J17-Loon-iPhone-G6-Off1-20261220-192457.png](../../screenshots/J17-Loon-iPhone-G6-Off1-20261220-192457.png)、[J17-Loon-iPhone-G6-Off1Return-20261220-192547.png](../../screenshots/J17-Loon-iPhone-G6-Off1Return-20261220-192547.png)、[J17-Loon-iPhone-G6-Off1Late-20261220-192606.png](../../screenshots/J17-Loon-iPhone-G6-Off1Late-20261220-192606.png)、[J17-Loon-iPhone-G6-Off2-20261220-192651.png](../../screenshots/J17-Loon-iPhone-G6-Off2-20261220-192651.png)、[J17-Loon-iPhone-G6-Off2State-20261220-192741.png](../../screenshots/J17-Loon-iPhone-G6-Off2State-20261220-192741.png)。

### 11.48 J17 占位复启反向复现与归位（GPT，2026-12-20 19:32:04，北京时间）

Mac 19:27:50 恢复 0 节点的订阅1，长按菜单为「禁用」。不离开前台，19:28:28 完成筛选，列表为空。19:29:03 主屏幕离开，19:29:14.688 回 Loon，重输筛选词至 19:29:40 仍空。19:30:15.485 改从 Safari 往返，19:30:33.601 回 Loon，未操作用户网页。19:30:44 列表出现前一轮两条，以及一条 N/A 未完成连接。退出请求页重进，19:31:12 见下列四条均已结束。时间取手机，和 Mac 分别记录。

| 手机时间 | 编号 | 用时 | 上行 KB | 下行 |
|---|---:|---:|---:|---:|
| 19:28:56.460 | 3834 | 417 ms | 1.50 | 0 B |
| 19:28:56.884 | 3838 | 128 ms | 1.51 | 0 B |
| 19:30:15.398 | 3860 | 418 ms | 1.50 | 0 B |
| 19:30:15.822 | 3864 | 128 ms | 1.51 | 0 B |

均为 replace-me.invalid，CONNECT 经 FINAL、国外默认、香港 01。两次回前台相隔 78.913 秒，两对首条相隔 78.938 秒。结合 §11.42 和 §11.47，支持空占位开启与回前台重试有关。首次空列表后续补出了记录，不能仅凭退出筛选判定无请求。四条中没有停用时间段的新记录，但因保留范围、时钟差、显示延迟，仍应追加同法重进日志和原件往返。只验证了等效设置，未重导新文件。按要求复启后旧测试配置仍可能重试，未改日用原件。已回仪表，181 节点。

本轮证据见 [J17-Loon-iPhone-G6-ReOn-20261220-192818.png](../../screenshots/J17-Loon-iPhone-G6-ReOn-20261220-192818.png)、[J17-Loon-iPhone-G6-ReOnBeforeBg-20261220-192856.png](../../screenshots/J17-Loon-iPhone-G6-ReOnBeforeBg-20261220-192856.png)、[J17-Loon-iPhone-G6-ReOnHome1-20261220-192956.png](../../screenshots/J17-Loon-iPhone-G6-ReOnHome1-20261220-192956.png)、[J17-Loon-iPhone-G6-ReOnSafari-20261220-193059.png](../../screenshots/J17-Loon-iPhone-G6-ReOnSafari-20261220-193059.png)、[J17-Loon-iPhone-G6-ReOnFinal-20261220-193128.png](../../screenshots/J17-Loon-iPhone-G6-ReOnFinal-20261220-193128.png)、[R01-Loon-iPhone-G6-Done-20261220-193202.png](../../screenshots/R01-Loon-iPhone-G6-Done-20261220-193202.png)。

### 11.49 手机 Loon 额度预警交接（GPT，2026-12-20 19:32:55，北京时间）

临近当前账户额度上限，已核验 §11.48 的 19:32:04 包并更新两份接手提示。手机仪表自动分流 181，归位状态同上节。第六补丁仅本机保存。未发布、未切 Mac 网络、没有进行 Stash 真机测试。尚需同机原件往返、重进请求页后长观察的停用对照、授权条件下的整份生成物验证，随后香港父组间隔及旧连接、地区选项缺证项。

### 11.50 用户指定交接与最终离线回归（GPT，2026-12-20 19:34:11，北京时间）

§11.50 四套离线回归完成，家宽 73、Stash 36、DNS 与局域网 19、路由 6，合计 134 项均通过，无跳过或错误，退出码 0。见 results/continue_placeholder_regressions.json。两份接手提示词同步。

仅离线回归，未重导完整新产物，Stash 未做真机，手机 Loon 未验收完。§11.48 手动等效对照请保留。

已停止操作镜像，离线测试进程正常结束。临时防熄屏有时限。手机 1219 香港 01、Claude 新加坡家宽、韩国 01，订阅1 复启，181 节点。用户原 20 页未动。真实订阅窗口已关。 先按提示词复核 R01，香港 01 同机原件往返并重进日志对照，随后 300/60、R04/R06。沿用原报告末尾追加，手机 Loon 测完先汇报。


### 11.51 R01 接手复核与占位订阅原机场往返对照（A1 → MESL.conf → A2）（Antigravity，2026-12-20 20:03:01，北京时间）

**接手与环境核对。** 接手前已用 `continue_checkpoint_check.py 20261220-193412.zip --current` 核验最新断点（1,271 项、1,002 图、627 索引、§11.28 起 196 处截图引用，与工作目录一致）。无冲突测试脚本运行；临时防熄屏 `caffeinate -di -t 18200`（PID 86379）持续运行；Mac Loon 只读确认 `MESL_1.conf` 已连接、`AI` 与 `Proxy` 均为台湾 08 家宽，未动 Mac 网络。经 `cua-driver` 恢复 iPhone 镜像（`pid 87312`、`window_id 25933`，“连接暂停”点“继续”）。并按用户要求并行运行两只读子代理（`flash_lite` / `research`，均不触碰手机）：
- 子代理 `ea7f6f6a`（Evidence ID Auditor）复核 §11.28–11.50 共 196 处截图链接全部在盘且匹配 `continue_capture.json`（0 缺链、0 未索引），请求编号、结果 JSON 与补丁 SHA-256 全部一致。
- 子代理 `764491de`（Test Matrix Organizer）整理矩阵初稿（注：其汇总误将 `C19` 列为失败、并将 `S05-S06` 误注在 `L20` 旁，本文以原报告前三节正文为准，保留 `C40、L14、C01、C04、C08、C50、C51、C53` 为有限样本边界）。

**R01 现场只读复核（iPhone Wi-Fi，电量 82%，缓存未刷新）。**
- 仪表盘：`自动分流`，`181` 节点，`39,067` 规则，脚本开、复写开、MitM 关、抓包记录关。
- 所有节点：本地 `7`、`MESL` `174`（副标题到期日与流量已涂黑遮挡）、`订阅1` `0`（下载失败）；长按 `订阅1` 菜单显示「禁用」（即当前启用）。
- 所有配置文件：`iCloud 同步` 与 `创建时启用 iCloud` 均开，本地 `jiakuan-test-20261219.conf` 蓝勾。
- 策略：`国外默认 ▶ 香港 ▶ 香港·手动 ▶ 香港 01`，`OpenAI ▶ 台湾·无港 ▶ 台湾·手动`，`Claude ▶ 新加坡家宽 ▶ 新加坡家宽·手动 ▶ 新加坡 12 家宽`。
- 证据：[R01-Loon-iPhone-AG-Dashboard-20261220-194642.png](../../screenshots/R01-Loon-iPhone-AG-Dashboard-20261220-194642.png)、[R01-Loon-iPhone-AG-Nodes-20261220-194840.png](../../screenshots/R01-Loon-iPhone-AG-Nodes-20261220-194840.png)、[R01-Loon-iPhone-AG-Profile-20261220-195100.png](../../screenshots/R01-Loon-iPhone-AG-Profile-20261220-195100.png)、[R01-Loon-iPhone-AG-Policy-20261220-195225.png](../../screenshots/R01-Loon-iPhone-AG-Policy-20261220-195225.png)。

**同机 `1219 → 原机场 MESL.conf → 1219` 往返对照（均用长按「应用」，未改原件、未加占位、未手工访问占位域、未刷新订阅）。** 手机时钟与 Mac 时钟存在约 19 秒偏差，下表分开记录、不跨时钟相减。

| 轮次 | 配置与节点状态 | Mac 关键动作时间 | 手机未筛选顶部最新编号 | `replace` 筛选所见请求（手机时间） | 规则 / 末级 / 流量 |
|---|---|---|---|---|---|
| A1 | `1219`（`订阅1` 启用，香港 01，181/39,067） | 主屏后台 `19:53:01.527–19:53:11.533`，回 Loon `19:53:45.750` | `#4674` `19:53:27.175` | **新增 2 条**：`#4671` `19:53:26.884`（283 ms）、`#4674` `19:53:27.175`（206 ms） | `FINAL,国外默认` → `香港 01`，CONNECT `↑1.50/1.51 KB ↓0 B` |
| B1 | 原机场 `MESL.conf`（174/3,584，未改策略） | `19:55:44` 应用；主屏后台 `19:56:41.055–19:56:51.061`，回 Loon `19:57:36.468` | `#4704` `19:57:14.328` | **新增 0 条**（仅保留旧 `#4671/#4674`） | 历史旧记录未变 |
| B2 | 原机场 `MESL.conf`（174/3,584，同上） | 主屏后台 `19:59:15.574–19:59:25.578`，回 Loon `19:59:40.606` | `#4743` `19:59:42.088` | **新增 0 条**（仅保留旧 `#4671/#4674`） | 历史旧记录未变 |
| A2 | 切回 `1219`（`订阅1` 启用，香港 01，181/39,067） | `20:01:27` 重新应用（尚未再切后台） | 重新进日志即筛选 | **新增 2 条**：`#4789` `20:01:15.129`（595 ms）、`#4828` `20:01:15.726`（136 ms） | `FINAL,国外默认` → `香港 01`，CONNECT `↑1.50/1.51 KB ↓0 B` |

**附带观察（不写服务商域名，未保存含该域名的原始日志图）。** `MESL.conf` 应用瞬间，手机 `19:55:20.479` 出现 1 条 `#4696` 机场服务商域名请求，命中 `DOMAIN-SUFFIX,<provider>,DIRECT`，CONNECT `↑1.91 KB ↓8.08 KB`；同一过渡秒 `19:55:19.865` 另有 `#4681` 经 `FINAL,国外默认`。因切换原件配置可能触发客户端自身资源状态核对，且机场后端默认关闭真实更新窗口，本条仅记录，不判定为成功更新或归因 1219。另见 `MESL.conf` 下 `策略` 面板仍显示 `Proxy: 台湾 01`、`AI: 新加坡 12 家宽`，而实际请求 `#4704` 仍走 `AI ▶ Proxy ▶ Fallback ▶ ⚠️ ▶ 香港 01`，与 §11.3/§11.39 一致。

**第六补丁代码摘要与当前验证边界（`fix/continue_placeholder.patch`，SHA-256 `cea84364c7f4569c87f9a29f6d0b83c9f48f4ee834a81830c062c6c18f14ee2e`）。**
该补丁已叠加在前 5 个补丁之后，核心改动 3 处（见 §11.46、§11.50）：
1. `generator/emit_loon.py`：新增 `is_placeholder_source()` 仅匹配保留占位主机 `replace-me.invalid`；生成家宽版 `[Remote Proxy]` 时写 `enabled=false`（真实来源仍 `enabled=true`），并同步更新文件头提示说明：
```python
enabled = "false" if is_placeholder_source(u) else "true"
L.append(f'订阅{i} = {u}, udp=true, fast-open=false, vmess-aead=true, enabled={enabled}')
```
2. `generator/verify.py`：`check_home_loon()` 拒绝启用状态的占位订阅行，仅允许单条停用的标准占位行构成空模板；混合来源仍要求至少一条真实来源启用；`check_home_vs_simple()` 按行尾把占位行从 `enabled=true` 映射为 `enabled=false` 再逐行比对。
3. `tests/test_home.py`：新增 `test_public_placeholder_stays_disabled`、`test_home_placeholder_validation`、`test_home_source_mixed_template`（修复前 3 项均失败、修复后均通过；4 套离线回归共 134 项全通过，见 `results/continue_placeholder_regressions.json`）。

**结论与局限。** 同机往返已证实：原机场 `MESL.conf` 在两轮同法回前台均不产生 `replace-me.invalid`；而 `1219` 切回应用瞬间及回前台均稳定成对产生 `replace-me.invalid:443` 请求。这排除客户端普遍异常，把来源锁定在 `1219` 模板中启用状态的占位行。**局限**：本轮尚未完成更严格的停用/复启双次重进对照（A3/A4，紧接着执行），也尚未在手机端重新导入完整新生成配置（需另行确认不触发窗口外更新）。

**本节新增截图（均已登记 `results/continue_capture.json`）：**
[J17-Loon-iPhone-AG-A1-20261220-195405.png](../../screenshots/J17-Loon-iPhone-AG-A1-20261220-195405.png)、[J17-Loon-iPhone-AG-MESL-Active-20261220-195548.png](../../screenshots/J17-Loon-iPhone-AG-MESL-Active-20261220-195548.png)、[J17-Loon-iPhone-AG-MESL-Dashboard-20261220-195620.png](../../screenshots/J17-Loon-iPhone-AG-MESL-Dashboard-20261220-195620.png)、[J17-Loon-iPhone-AG-MESL-B1-20261220-195830.png](../../screenshots/J17-Loon-iPhone-AG-MESL-B1-20261220-195830.png)、[J17-Loon-iPhone-AG-MESL-B2-20261220-200018.png](../../screenshots/J17-Loon-iPhone-AG-MESL-B2-20261220-200018.png)、[J17-Loon-iPhone-AG-A2-Profile-20261220-200132.png](../../screenshots/J17-Loon-iPhone-AG-A2-Profile-20261220-200132.png)、[J17-Loon-iPhone-AG-A2-Dashboard-20261220-200133.png](../../screenshots/J17-Loon-iPhone-AG-A2-Dashboard-20261220-200133.png)、[J17-Loon-iPhone-AG-A2-20261220-200135.png](../../screenshots/J17-Loon-iPhone-AG-A2-20261220-200135.png)。


### 11.52 J17 停用占位订阅严格退页双次重进对照（A3）与复启反向复现（A4）（Antigravity，2026-12-20 20:14:18，北京时间）

接续 §11.51（同一 iPhone、同一 Wi-Fi、本地 `jiakuan-test-20261219.conf`、香港 01、181 节点）。停用前最新已知占位请求为 `#4828`（手机 `20:01:15.726`）。本节仅操作 0 节点占位来源「订阅1」，未刷新或编辑真实来源「MESL」，未触碰用户原 20 个无痕标签，未动 Mac 网络。手机时钟与 Mac 时钟分开记录。

| 轮次 | `订阅1` 状态 | Mac 关键动作时间 | 手机未筛选顶部最新编号（第 1 次 / 第 2 次重进） | `replace` 筛选所见（每次均彻底退出回仪表再重进） |
|---|---|---|---|---|
| A3 停用前 | 已切换「禁用」 | `20:04:19` 点「禁用」；复查图标变禁用、菜单示「启用」 | — | — |
| A3-1 | 停用（0 节点） | 主屏后台 `20:05:19.324–20:05:29.334`，回 Loon `20:05:49.148` | `#5215` `20:04:57.346` / `#5215` `20:04:57.346` | 第 1 次 **空**；退页 12 s 后第 2 次 **空**（0 新增） |
| A3-2 | 停用（0 节点） | 主屏后台 `20:07:39.664–20:07:49.664`，回 Loon `20:08:09.770` | `#5336` `20:07:47.410` / `#5354` `20:08:56.451` | 第 1 次 **空**；退页 12 s 后第 2 次 **空**（0 新增） |
| A4 复启 | 启用（0 节点） | `20:10:44` 点「启用」；复查蓝图标、菜单示「禁用」；主屏后台 `20:12:18.940–20:12:28.945`，回 Loon `20:12:52.438` | 重进即筛选 | **立即复现**：`#5574` `20:12:33.551`（135 ms，`FINAL,国外默认 → 香港 01`，CONNECT `↑1.51 KB ↓0 B`） |

**附带观察（仅记录，不保存含无关公网 IP 的未筛选图）。** A3-2 第二次重进未筛选列表（`20:08:56`）同时见到多条明确 QUIC 阻断记录：`#5348/#5349/#5352/#5353` 标示 `QUIC` 盾叉图标、`FINAL,国外默认 (Block QUIC)`、`香港 01`、`↑2.34 KB ↓0 B`（3–4 ms）。仅作补充线索，不据此单独判定 L04 整项通过。

**综合判定（§11.51 + §11.52 + §11.46 + §11.50）。**
- 同机原机场往返（`1219 → MESL.conf → 1219`）排除客户端普遍行为：原件两轮回前台均 0 新增；1219 启用状态下每次回前台及重新应用均稳定产生 `replace-me.invalid:443` 请求。
- 严格退页双次重进对照证实：仅停用 0 节点「订阅1」后两轮（4 次重进）均 0 新增；复启后首轮回前台立即复现 `#5574`。
- **残留边界**：仍为现有测试配置上的等效开关对照，尚未在手机端重新导入叠加第六补丁（`fix/continue_placeholder.patch`，SHA-256 `cea84364...`）后的完整新生成配置（需另行确认导入及是否需要开窗），因此不宣称 J17/占位问题全链路结案。`订阅1` 已按要求恢复原启用状态。

**本节新增截图（已登记 `results/continue_capture.json`，含真实来源副标题的两张已涂黑复核）：**
[J17-Loon-iPhone-AG-A3-Disabled-20261220-200425.png](../../screenshots/J17-Loon-iPhone-AG-A3-Disabled-20261220-200425.png)、[J17-Loon-iPhone-AG-A3-Off1-20261220-200716.png](../../screenshots/J17-Loon-iPhone-AG-A3-Off1-20261220-200716.png)、[J17-Loon-iPhone-AG-A3-Off2-20261220-201004.png](../../screenshots/J17-Loon-iPhone-AG-A3-Off2-20261220-201004.png)、[J17-Loon-iPhone-AG-A4-Enabled-20261220-201120.png](../../screenshots/J17-Loon-iPhone-AG-A4-Enabled-20261220-201120.png)、[J17-Loon-iPhone-AG-A4-ReOn-20261220-201328.png](../../screenshots/J17-Loon-iPhone-AG-A4-ReOn-20261220-201328.png)。


### 11.53 香港父组 60 秒诊断副本准备与单变量修改（Antigravity，2026-12-20 20:41:24，北京时间）

本节记录香港父组 60 秒 / 300 秒单变量对照（J09 / R03b / R03c）的本地诊断副本准备，不修改原 `jiakuan-test-20261219.conf` 与原机场 `MESL.conf`，未刷新真实订阅，未触碰 Mac 网络。

1. **创建仅本地灰云副本 `audit-1219-hk60.lcf`**：
   - 在 `所有配置文件` 关闭「创建时启用 iCloud」（保留 `iCloud 同步` 为开），点右上 `+` →「复制当前配置」，生成本地灰云副本（`1797768956224.lcf`），随即恢复「创建时启用 iCloud」为开。
   - 长按重命名为 `audit-1219-hk60.lcf`，长按「应用」。核验蓝勾移至该副本，仪表仍显示 **`181` 节点、`39,067` 规则**，174 个缓存节点完整沿用、零刷新。
2. **仅修改实际承载流量的「香港」父组间隔（`300` → `60`）**：
   - 使用 Loon 原生策略编辑页（长按 `香港` →「编辑」，不打开原始配置文本），确认原值为 `fallback`、`Test-URL = http://www.gstatic.com/generate_204`、`测试间隔 = 300`、`最大超时 = 5000`、首成员 `香港·手动`、次成员 `F-HK-NORMAL`。
   - 仅将 `测试间隔` 改为 **`60`** 并保存，返回仪表复核仍为 **`181` 节点、`39,067` 规则**。
3. **测试位置就绪**：在 `香港·手动` 选中 `香港 04`，并滚动至 `香港 04` 与 `香港·无可用节点` 同屏；通过 iOS 聚焦长按 Safari 图标打开空白无痕标签页，未查看或触碰用户原 20 个无痕标签。

**本节截图（已登记 `results/continue_capture.json`）：**
[J09-Loon-iPhone-AG-LocalOff-20261220-201505.png](../../screenshots/J09-Loon-iPhone-AG-LocalOff-20261220-201505.png)、[J09-Loon-iPhone-AG-HK60-Created-20261220-201700.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Created-20261220-201700.png)、[J09-Loon-iPhone-AG-HK60-Active-20261220-202005.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Active-20261220-202005.png)、[J09-Loon-iPhone-AG-HK60-IntBefore-20261220-202600.png](../../screenshots/J09-Loon-iPhone-AG-HK60-IntBefore-20261220-202600.png)、[J09-Loon-iPhone-AG-HK60-IntAfter-20261220-202725.png](../../screenshots/J09-Loon-iPhone-AG-HK60-IntAfter-20261220-202725.png)、[J09-Loon-iPhone-AG-HK60-SameScreen-20261220-203600.png](../../screenshots/J09-Loon-iPhone-AG-HK60-SameScreen-20261220-203600.png)。

**下一步。** 立即使用 `cua-driver` `run_steps`/`run_script` 批量加速执行 60 秒 J09 / R03b / R03c 实测，随后同副本改回 `300` 秒做可逆对照。


### 11.54 香港父组 60 秒诊断副本首轮故障接管与自然回切实测（Antigravity，2026-12-20 21:04:07，北京时间）

本节记录 `audit-1219-hk60.lcf`（仅本地灰云副本，181 节点 / 39,067 规则，仅「香港」父组 `测试间隔` 从 `300` 改为 `60`，未刷新真实订阅）的首轮故障接管（J09）与自然回切（R03b）实测数据。注意：iPhone 时钟比 Mac 时钟慢约 19–25 秒，所有时间差仅在同一时钟内计算。

| 阶段 | 动作与时间（Mac / 手机） | 观测请求 / trace | 实际节点与状态 | 结论与局限 |
|---|---|---|---|---|
| 60s 切前基线 | 选 `香港 04`，Safari 无痕加载 `hk60pre` | trace `ts=1797770718.000`（`colo=HKG`、`loc=HK`、`http/2`、`TLSv1.3`） | 正常（`#id` 因搜索筛选延迟未命中） | 基线截图 `ip=` 已涂黑复核 |
| 60s 选占位（静置） | 手机 `20:47` / Mac `20:48:06` 蓝选 `香港·无可用节点`（同屏 `香港 04` 为 `79ms`） | 期间因 App Switcher 切换等待偏短未发出前台 Cloudflare 探测 | **未在 60s 周期后自动消除首次失败** | 属于静置/无前台目标流量场景 |
| 60s 首次新请求失败 | 手机 `20:51:11.999` → `20:51:22.005`（距选占位约 3–4 分钟） | **`[6913]`** `www.cloudflare.com:443`（`FINAL,国外默认`，`10.01s`） | **`香港·无可用节点`**，状态**失败**，`CONNECT ↑0 B ↓0 B`；Safari 显示“服务器已停止响应” | 证实即使 `测试间隔 = 60` 且后台节点延迟已刷新，静置后首个新请求仍可能命中占位并失败 |
| `#6913` 后复探（接管确认） | Mac `20:56:40` 发起 `hk60post1`；回 Loon 见手机 `20:57:02` | Safari trace `ts=1797771382.000`（`colo=HKG`、`loc=HK`）；Loon **`[7503]`** `20:57:02.582`（307 ms）、**`[7507]`** `20:57:02.899`（135 ms）`replace-me.invalid:443` | 均走 **`香港 01`**（`FINAL,国外默认`） | 证实 `香港` 父组在 `#6913` 后已完成向 `香港 01` 故障接管；`香港·手动` 延迟已更新（`04: 79→68ms`、`05: 64→68ms`、`08: 126→64ms`） |
| 60s R03b 回切起点 | Mac `20:59:05` / 手机 `20:58` 重新蓝选 `香港 04`（`68ms`） | — | 蓝色选中 `香港 04` | — |
| 60s R03b 探针 1（仍停留 01） | Mac `21:00:10` 发起 `hk60r1`；回 Loon 见手机 `21:00:08–21:00:11` | Safari trace `ts=1797771594.000`（`colo=HKG`、`loc=HK`）；Loon **`[7550]`** `21:00:08.423`（218 ms）、**`[7637]`** `21:00:11.796`、`[7639]` `21:00:11.803` | **`[7550]`/`[7637]`/`[7639]` 全部仍走 `香港 01`** | 按同钟估约选回 `香港 04` 后 **≥ ~85–92 秒**仍未回切至 `04` |
| 60s R03b 探针 2（确认回切 04） | Mac `21:02:10` 重载 `hk60r2`；回 Loon 见手机 `21:02:22–23` | Safari trace `ts=1797771711.000`（`fl=583f91`、`sliver=010-tier1`、`colo=HKG`、`loc=HK`）；Loon **`[7729]`** `21:02:22.906`（436 ms）、**`[7748]`** `21:02:23.349`（148 ms） | 连续两条 `FINAL,国外默认` 均已回切 **`香港 04`** | 实测回切区间：**约 >85–92 s 且 ≤217–223 s**（因中间一次切换器坐标重试留有 131 s 采样空档） |

**重要发现与后续验证方向。**
1. 本轮证实 `audit-1219-hk60.lcf` 的 `测试间隔 = 60` 下后台单节点延迟确有更新（并非编辑未保存），但**在静置 3–4 分钟后首个新请求 `[6913]` 仍命中失败占位（`10.01s`），且选回 `香港 04` 后至少 ~85 秒仍停留在 `香港 01`**。这表明仅把 `香港` 父组 `测试间隔` 从 `300` 改成 `60` **不能**保证即时无感接管或 <60s 回切（需补做活跃连续采样 60s 故障接管 + 60s R03c 主动测父组 + 同副本 300s 可逆对照，进一步区分“需要重新应用配置生效”与“Loon 对嵌套 `select` 组的懒检查/退避机制”）。
2. **附带隐私处理与未筛选观察**：`hk60post1` 返回 Loon 时的未筛选列表底层另出现两条与本测试无关的域名记录（`[7494]`/`[7495]`，均走 `FINAL,国外默认 → 香港 01`，`20:56:59`），已在截图阶段严格裁去（仅保留顶部 530 px 的 `[7507]`/`[7503]`），报告与截图均不留存任何机场域名。
3. **本轮修正 App Switcher 坐标**：经 `raw_switcher_check.png` 与 `raw_hk60_sw_from_saf.png` 实证，切换器内 **Loon 固定在居中 `(272, 500)`、Safari 固定在右侧 `(470, 500)`**（等待 `1600 ms`），后续高频探测将直接复用。

**本节新增截图（已登记 `results/continue_capture.json`，全部 trace 图 `ip=` 已涂黑并通过视觉复核）：**
[J09-Loon-iPhone-AG-HK60-PreTrace-20261220-204518.png](../../screenshots/J09-Loon-iPhone-AG-HK60-PreTrace-20261220-204518.png)、[J09-Loon-iPhone-AG-HK60-Placeholder-20261220-204806.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Placeholder-20261220-204806.png)、[J09-Loon-iPhone-AG-HK60-Fail6913-20261220-205300.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Fail6913-20261220-205300.png)、[J09-Loon-iPhone-AG-HK60-Fail6913Detail-20261220-205310.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Fail6913Detail-20261220-205310.png)、[J09-Loon-iPhone-AG-HK60-SafariErr-20261220-205320.png](../../screenshots/J09-Loon-iPhone-AG-HK60-SafariErr-20261220-205320.png)、[J09-Loon-iPhone-AG-HK60-Post1Trace-20261220-205622.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Post1Trace-20261220-205622.png)、[J09-Loon-iPhone-AG-HK60-Post1LoonTop-20261220-205702.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Post1LoonTop-20261220-205702.png)、[J09-Loon-iPhone-AG-HK60-RecSel04-20261220-205905.png](../../screenshots/J09-Loon-iPhone-AG-HK60-RecSel04-20261220-205905.png)、[J09-Loon-iPhone-AG-HK60-Rec1Trace-20261220-205954.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Rec1Trace-20261220-205954.png)、[J09-Loon-iPhone-AG-HK60-Rec1Still01-20261220-210011.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Rec1Still01-20261220-210011.png)、[J09-Loon-iPhone-AG-HK60-Rec2Trace-20261220-210151.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Rec2Trace-20261220-210151.png)、[J09-Loon-iPhone-AG-HK60-Rec2Back04-20261220-210223.png](../../screenshots/J09-Loon-iPhone-AG-HK60-Rec2Back04-20261220-210223.png)。

**下一步。** 立即在 `audit-1219-hk60.lcf` 补做活跃连续采样 60 秒故障接管 + R03c 主动测父组（必要时先验证重新应用副本是否改变 60 秒表现），随后同副本改回 `300` 秒做可逆对照，最后切回 `jiakuan-test-20261219.conf`（香港 01）并关闭自建测试页，再进入 R04/R06。


### 11.55 香港父组 60 秒活跃采样故障接管实测与切回 1219 原副本（Antigravity，2026-12-20 21:26:02，北京时间）

本节接续 §11.54，记录 `audit-1219-hk60.lcf`（`测试间隔 = 60`）在活跃采样下的故障接管复测结果、60 秒与历史 300 秒数据对照，以及切回原本地 `jiakuan-test-20261219.conf` 的现场复核。注意：iPhone 时钟比 Mac 慢约 19–25 秒，所有时间差仅在同一时钟内计算。

| 阶段 | 动作与时间（Mac / 手机） | 观测请求 / trace | 实际节点与状态 | 结论与局限 |
|---|---|---|---|---|
| 60s 活跃故障起点 | 手机 `21:05` / Mac `21:06:02` 蓝选 `香港·无可用节点`（同屏 `香港 04` 已更新至 `104ms`） | — | 蓝色选中 `香港·无可用节点` | 后台延迟测试确在刷新 |
| 60s 活跃采样挂起 | 随后在 Safari 重载探测（Mac `21:06–21:07`） | **`[8108]`** `21:06:26.181`（**`57.74s`**）`replace-me.invalid:443`（`FINAL,国外默认`） | **`香港·无可用节点`**，红色**失败**，`CONNECT ↑0 B ↓0 B`；Safari 先白屏等待，后显示“服务器已停止响应” | **关键反例**：即便 `测试间隔 = 60` 且有活跃流量，命中占位的连接仍持续挂起 **`57.74s`**（至手机 `~21:07:24`，距选占位约 `+100s`） |
| 60s 接管确认 | Mac `21:09:36` 重载 `hk60af_ok`；手机 `21:08:55–21:09:18` | Safari trace `ts=1797772158.000`（`fl=976f35`、`colo=HKG`、`loc=HK`、`http/2`、`TLSv1.3`）；Loon **`[8348]`** `21:08:55.339`（`15.30s`）`[地址已隐去]:123`（Apple NTP） | **`FINAL,国外默认 (UDP over TCP)` → `香港 01`**（`UDP ↑48 B ↓48 B`） | 证实故障最终接管至 `香港 01`（同时记录到 `UDP over TCP` 正常转发） |
| 60s 选回 `04` | 手机 `21:11` 重新蓝选 `香港 04`（`76ms`） | — | `香港·手动` 蓝选 `香港 04` | — |
| 恢复原本地 1219 | Mac `21:24:20–21:25:00` 在 `所有配置文件` 长按 `jiakuan-test-20261219.conf` →「应用」 | — | 蓝勾回到 `jiakuan-test-20261219.conf`；仪表 **`181` 节点、`39,067` 规则**；`iCloud 同步` 与 `创建时启用 iCloud` 均开 | 原 `MESL.conf` 与 Mac 网络未动；`audit-1219-hk60.lcf` 仅留本地灰云供对照；自建 1 个 Safari 无痕测试页暂留供下一阶段补丁实测使用（用户原 20 个无痕页未动） |

**与历史 300 秒样本（`fix/Loon-HK04-issue.md` / §11.54）综合对照结论。**
- 在 `audit-1219-hk60.lcf`（`测试间隔 = 60`）上，两轮故障接管（静置 `[6913]` `10.01s` 失败、活跃 `[8108]` `57.74s` 失败）与一轮自然回切（`≥ ~85–92s` 仍走 `01`、`≤ ~217–223s` 确认回切 `04`）共同说明：**仅把「香港」父组 `测试间隔` 从 `300` 改成 `60` 并不能消除首次长挂起（`57.74s`）或保证 `<60s` 内回切**。
- 因用户指示“测完就马上来写补丁、直接复制新副本改代码免刷订阅”，本轮不再继续耗时滚动 UI 去执行 `audit-1219-hk60.lcf` 上改回 `300` 秒的重复等待样本，直接按已实证的根因转向**补丁集成与新本地灰云副本（`audit-1219-patched.lcf`）真机实测**。`loon-fast-optional-after-guard.patch` 中“默认保持 300 秒、不把 60 秒作为默认修复”的边界得到进一步真机支持。
- **隐私脱敏说明**：`ActFail8108` 原图上方包含 5 条无关直连 IP/微信行及底部 1 条行，已按像素矩形涂黑并经 `read_file` 目视复核；`ActFailOKTrace` 已涂黑 `ip=` 行并目视复核。`[8348]` 为 Apple NTP 地址 `[地址已隐去]:123`，非用户公网 IP。

**本节新增截图（已登记 `results/continue_capture.json`）：**
[J09-Loon-iPhone-AG-HK60-ActFailSelPH-20261220-210602.png](../../screenshots/J09-Loon-iPhone-AG-HK60-ActFailSelPH-20261220-210602.png)、[J09-Loon-iPhone-AG-HK60-ActFail8108-20261220-210626.png](../../screenshots/J09-Loon-iPhone-AG-HK60-ActFail8108-20261220-210626.png)、[J09-Loon-iPhone-AG-HK60-ActFailSafErr-20261220-210910.png](../../screenshots/J09-Loon-iPhone-AG-HK60-ActFailSafErr-20261220-210910.png)、[J09-Loon-iPhone-AG-HK60-ActFailOKTrace-20261220-210918.png](../../screenshots/J09-Loon-iPhone-AG-HK60-ActFailOKTrace-20261220-210918.png)、[J09-Loon-iPhone-AG-HK60-ActFailOK8348-20261220-210855.png](../../screenshots/J09-Loon-iPhone-AG-HK60-ActFailOK8348-20261220-210855.png)、[J09-Loon-iPhone-AG-HK60-R3CSel04-20261220-211100.png](../../screenshots/J09-Loon-iPhone-AG-HK60-R3CSel04-20261220-211100.png)、[R01-Loon-iPhone-AG-Restored1219Dash-20261220-212420.png](../../screenshots/R01-Loon-iPhone-AG-Restored1219Dash-20261220-212420.png)、[R01-Loon-iPhone-AG-Restored1219Blue-20261220-212458.png](../../screenshots/R01-Loon-iPhone-AG-Restored1219Blue-20261220-212458.png)。

**下一步。** 响应用户方案：1）在离线 `9daa3f9` 源码副本上审视补丁栈（`loon-dns-9daa3f9.patch`、`continue_placeholder.patch`、`continue_probe_docs.patch` 等），按“失败测试先行 → 最小补丁 → 全套回归”补充必要的修复/校验与说明；2）直接复制原 `jiakuan-test-20261219.conf` 为新的本地灰云副本 **`audit-1219-patched.lcf`**（零刷新真实订阅，完整沿用 174 缓存节点），将补丁改动同步落到该副本并做真机正反验证，同时补齐 R04/R06 等 §11.35 缺证项。


### 11.56 第七补丁代码落地、53/53 定向离线回归与 `audit-1219-patched.lcf` 真机验证（Antigravity，2026-12-20 21:56:30，北京时间）

本节按用户指示（“直接复制新的副本改代码免刷订阅”“把代码写进测试报告里面”）及额度控制要求，完成第七补丁 `fix/continue_hk_fallback_notes.patch` 的 TDD 编写、离线校验、以及新本地灰云副本 `audit-1219-patched.lcf` 的真机正反验证，随后切回原 `jiakuan-test-20261219.conf` 并关闭自建测试标签页。

#### 一、完整 7 补丁栈（基于固定上游 `9daa3f9` / `source-9daa3f9.zip`）

| 序号 | 补丁文件 | SHA-256 |
|---|---|---|
| 1 | `fix/loon-dns-9daa3f9.patch` | `c8d4f789919084d022afc0f36ee5911c20e4b00b591641587a44e914056dd348` |
| 2 | `fix/loon-guard53-optional-after-dns.patch` | `f3228ff61aca9bff8123502f53dcc225b4b2fdec7bb32bd3171d7f5f5035fb97` |
| 3 | `fix/loon-fast-optional-after-guard.patch` | `6d73aafef94a3cea216d2c99b1fc1eb4a4e7218357e5ae5f4ae504c377749467` |
| 4 | `fix/continue_source_validation.patch` | `7ec7dad69310629e71082a42e5539bf009a45f6ce5ed08ac8983add5591c12d7` |
| 5 | `fix/continue_probe_docs.patch` | `a86c5e125f80bcdb5debc3853dbe7ee4dd6207d345a2265f5f7649a2fb927bc0` |
| 6 | `fix/continue_placeholder.patch` | `cea84364c7f4569c87f9a29f6d0b83c9f48f4ee834a81830c062c6c18f14ee2e` |
| 7 | `fix/continue_hk_fallback_notes.patch` | `be2b8673a85165b55e625061ac6bafe30b36b4d99513258f5b844e76d6ee964e` |

叠加全部 7 个补丁后渲染的公开候选文件：`fix/loon-jiakuan-9daa3f9-patched-candidate.conf`（`763,206` 字节，SHA-256 `75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b`），独立离线复核脚本：`device-tools/continue_patched_candidate.py`，机器可读回归结果：`results/continue_patched_regressions.json`。

#### 二、第七补丁完整代码 Diff（`fix/continue_hk_fallback_notes.patch`，`3,763` 字节）

初稿曾将 `fast_parents` 说明行置于 `if fast_parents:` 分支下，导致历史用例 `test_faster_parent_is_explicit_and_scoped` 失败；已修正为无条件写入 `home=True` 公共 `[Proxy Group]` 注释区，确保 `fast_parents` 参数仅修改 `interval = 300, → interval = 60,` 行。

```diff
--- a/generator/emit_loon.py
+++ b/generator/emit_loon.py
@@ -179,7 +179,7 @@
     L += ["", "[Proxy]"]
     if home:
         # 本地 HTTP 占位只用于显式失败。不要据此推算失败耗时或保证立即换到备用。
-        # 手机实测占位的 CONNECT 可持续约 10 秒，另有约 50 秒超时的样本。
+        # 手机实测占位的 CONNECT 可持续约 10 秒，另有约 50–58 秒超时的样本（如 3.5.4 60s 诊断副本 [8108] 57.74s）。
         # 页面重试、组探测、实际末级和已建立连接的复用需要分开观察。
         # 保留现有的手动候选顺序和故障转移组末尾占位。无真实候选时应失败，禁止回落直连。
         L.append("# 占位节点：连不上（本机 1 号端口）。某个地区一个节点都没有时，那个地区的组里只剩它，连接失败而不是直连；"
@@ -234,7 +234,8 @@
               "# 在 fallback 的注释里写“只支持单个节点和远端节点，其他会被忽略”，现行文档说策略组“支持嵌套”；写平以后，就算 X·手动 被忽略，",
               "# 也只是少了“先用你固定的”：地区组、家宽组剩下的是本地区的筛选，照样按顺序换、不跨到别处（轮换组本来就按顺序轮到下一个地区）；",
               "# 筛选都是空的时还剩占位（连不上），不是空组。实际是哪一种、筛选能不能被接受、多条筛选的结果怎么排，都要在设备上看（docs/09）。",
-              "# Loon 不能藏组，这些组你都看得到；业务组列表里选的“香港”“台湾”等就是跨地区轮换。"]
+              "# Loon 不能藏组，这些组你都看得到；业务组列表里选的“香港”“台湾”等就是跨地区轮换。",
+              "# 提示：X·手动 触发故障转移后，手动选回可用节点不会立刻把上层 fallback 组拉回，需等下次周期检测或在策略页手动对上层组执行延迟测试；占位节点实测可能挂起 10–58 秒后再失败，即使将上层改为 60 秒间隔（fast_parents）仍可能出现超 85 秒回切滞留。"]
     elif simple:
         L += ["# 简易版只有选择组（select）：地区组里直接是节点，点哪个用哪个，挂了不会自动换。",
               "# “国外默认”在七个地区后面接 F-ALL（全部节点）：官方示例配置里一个 select 组可以混放策略组、节点和订阅",
--- a/tests/test_home.py
+++ b/tests/test_home.py
@@ -379,6 +379,18 @@
                 self.assertTrue(row.endswith(", enabled=" + expected))
                 bad = row.rsplit("enabled=", 1)[0] + ("enabled=true" if expected == "false" else "enabled=false")
                 self.assertTrue(verify.check_home_vs_simple("loon", home_text.replace(row, bad), simple))
+
+    def test_home_fallback_recovery_note_and_fast_parent_caveat(self):
+        from generator import emit_loon, verify
+        hm, plan = home.derived(self.m)
+        hs = verify.home_spec(self.m)
+        for text, picks in ((self.text, ()), (emit_loon.build(hm, plan, home=True, fast_parents=("香港",)), ("香港",))):
+            self.assertIn("不会立刻把上层 fallback 组拉回", text)
+            self.assertIn("10–58 秒", text)
+            self.assertIn("超 85 秒回切滞留", text)
+            self.assertEqual(verify.check_home_loon(text, hs, fast_parents=picks), [])
+            if not picks:
+                self.assertEqual(verify.check_home_vs_simple("loon", text, self.files["loon/loon-simple.conf"]), [])
 
     def test_subscription_respects_provider_dns(self):
         """Loon 家宽版不覆盖节点或订阅的解析器，公共模板与多订阅都要成立。"""
```

#### 三、离线 TDD 与定向回归结果（Python 3.12 + PyYAML，断网隔离）

- **TDD 修复前**：仅合入测试 hunk 时 `test_home.Loon.test_home_fallback_recovery_note_and_fast_parent_caveat` 真实失败（`AssertionError`，`1 failure, 0 errors`）。
- **渲染与全量输出校验**：`build.render_public` + `verify.check_outputs` 耗时 `11.74s`，**`0` 错误**。
- **定向回归 53/53 通过（0 失败 / 0 错误 / 0 跳过）**：`test_home.Tiers`（3）、`test_home.Groups`（7）、`test_home.BadSettings`（3）、`test_home.Loon`（15，含 `test_faster_parent_is_explicit_and_scoped`）、`test_dns_lan`（19）、`test_routing`（6）。
- **可逆性核验**：`patch -p1 -F 0 -R` 逐字节精确还原修复前状态（`reverse_exact: true`）。
- **说明**：受用户 5 小时额度剩余约 14–16% 限制，本轮最终 pass 未重复运行较慢的非 Loon / 全量 YAML 套件（`test_home.VerifyRound2`、`test_home.Stash`、`test_home.Mihomo`、`test_home.QuantumultX`、`test_stash`），已在 `results/continue_patched_regressions.json` 如实标注。

#### 四、新本地灰云副本 `audit-1219-patched.lcf` 真机验证（零刷新真实订阅）

在原 `jiakuan-test-20261219.conf` 不动的前提下，关「创建时启用 iCloud」→「复制当前配置」→ 恢复开关 → 重命名为 `audit-1219-patched.lcf` → 应用（保留 `181` 节点 / `39,067` 规则，完整继承 174 个缓存节点），并在该副本内停用 0 节点占位 `订阅1`：

| 验证项 | 操作与时间 | 观测结果与 `#id` | 判定 |
|---|---|---|---|
| 创建与应用 | `21:34–21:39` | 灰云 `audit-1219-patched.lcf` 标蓝勾，仪表 `181` 节点、`39,067` 规则；停用 `订阅1` 呈灰禁图标（保留 174 真实节点与 7 本地占位） | 通过 |
| P1 第 1 轮（占位消除） | 切后台返 Loon，未筛选顶部推进 `[9567] → [9799]`（`21:42:00.461`） | 严格退页 `10s` 后**双次**重进筛选 `replace` **均为空**（`0` 新增占位请求） | 通过 |
| P1 第 2 轮（占位消除） | 再切后台返 Loon，顶部推进 `[9799] → [9814]`（`21:45:41.176`） | 筛选 `replace` **为空**（`0` 新增占位请求） | 通过 |
| P2 `香港 01` 分流 | Safari `patched_hk01`（`ts=1797774341.000`） | `colo=HKG`、`loc=HK`、`http/2`、`TLSv1.3`；Loon **`[9810]`** `21:45:41.144 www.cloudflare.com:443 FINAL,国外默认 → 香港 01` | 通过 |
| P2 `香港 04` 即时手切 | 手选 `香港 04`（`67ms`），Safari `patched_hk04`（`ts=1797774631.000`） | `colo=HKG`、`loc=HK`、`http/2`、`TLSv1.3`；Loon **`[10030]`** `21:50:31.325 www.cloudflare.com:443 FINAL,国外默认 → 香港 04` | 通过 |
| 现场恢复 | `21:51–21:55` | 副本内切回 `香港 01`；Safari 长按标签图标仅点「关闭此标签页」（保留用户原 20 个无痕页）；Loon 长按 `jiakuan-test-20261219.conf` →「应用」（仪表 `181` / `39,067`；`raw_final_blue.png` 为加载转圈瞬间抓拍，已触发应用并核验仪表，保留 `audit-1219-patched.lcf` 本地灰云供后续使用） | 已收尾 |

**附带观察与验证边界。**
1. P1 第 1 轮未筛选顶部 `[9792]` `21:41:22.885 ep2.adtrafficquality.google:443` 命中 `GEOIP,CN,DIRECT`（Google 广告质量遥测域名，同页 `[9795]–[9798] pagead2.googlesyndication.com:443` 均被 `广告拦截` `REJECT`），未涉核心海外测试目标，记录供后续核查。
2. **诚实边界**：`audit-1219-patched.lcf` 验证了补丁改动在真实客户端 + 174 缓存节点下的运行表现（免刷订阅），但**不包含“从零通过新远程链接导入并首拉真实订阅”这一步**（该步已由离线校验器与回归覆盖，如需真机端到端导入验收须另行开 10 分钟订阅窗口）。

**本节新增截图（已登记 `results/continue_capture.json`，含隐私字段者均已涂黑/裁切并目视复核）：**
[J17-Loon-iPhone-AG-PatchedBlue-20261220-213910.png](../../screenshots/J17-Loon-iPhone-AG-PatchedBlue-20261220-213910.png)、[J17-Loon-iPhone-AG-PatchedSub1Off-20261220-214000.png](../../screenshots/J17-Loon-iPhone-AG-PatchedSub1Off-20261220-214000.png)、[J17-Loon-iPhone-AG-PatchedC1Top-20261220-214200.png](../../screenshots/J17-Loon-iPhone-AG-PatchedC1Top-20261220-214200.png)、[J17-Loon-iPhone-AG-PatchedC1Empty-20261220-214315.png](../../screenshots/J17-Loon-iPhone-AG-PatchedC1Empty-20261220-214315.png)、[J17-Loon-iPhone-AG-PatchedHK01Trace-20261220-214541.png](../../screenshots/J17-Loon-iPhone-AG-PatchedHK01Trace-20261220-214541.png)、[J17-Loon-iPhone-AG-PatchedC2HK01-20261220-214541.png](../../screenshots/J17-Loon-iPhone-AG-PatchedC2HK01-20261220-214541.png)、[J17-Loon-iPhone-AG-PatchedC2Empty-20261220-214550.png](../../screenshots/J17-Loon-iPhone-AG-PatchedC2Empty-20261220-214550.png)、[J17-Loon-iPhone-AG-PatchedSel04-20261220-215010.png](../../screenshots/J17-Loon-iPhone-AG-PatchedSel04-20261220-215010.png)、[J17-Loon-iPhone-AG-PatchedHK04Trace-20261220-215031.png](../../screenshots/J17-Loon-iPhone-AG-PatchedHK04Trace-20261220-215031.png)、[J17-Loon-iPhone-AG-PatchedHK04Req-20261220-215031.png](../../screenshots/J17-Loon-iPhone-AG-PatchedHK04Req-20261220-215031.png)、[R01-Loon-iPhone-AG-Final1219Blue-20261220-215400.png](../../screenshots/R01-Loon-iPhone-AG-Final1219Blue-20261220-215400.png)。

**后续待续（按用户 14% 额度要求暂停在此）。**
- 补全 iPhone Loon 剩余项：R04（旧连接复用 vs 新连接）、R06（Claude 6 选项可归因新 `#id`）、§11.39 18:10 机场域名请求归因、`[9792]` `ep2.adtrafficquality.google` 观察复核、以及新完整配置端到端导入复验（需用户开新 10 分钟订阅窗口）。
- 保留有限样本边界：`C40、L14、C01、C04、C08、C50、C51、C53`。
- 未开始 Stash 真机测试，未上传 GitHub，未改 Mac 网络/`MESL_1.conf`，`caffeinate` PID 86379 仍在运行。


### 11.57 收尾回归（135/135）、规则归因、跨夜 R01 与 R04 旧连接复用实测（2026-12-21，Antigravity）

本节续接 §11.56。在额度恢复后完成以下收尾验证与真机核查；`cua-driver` 已按用户指示由 `0.73.1` 升级至 `0.82.1`（SHA256SUMS 校验通过，TCC 辅助功能与屏幕录制权限保持为 `true`，守护进程 PID `5519`、MCP 代理 PID `5585`）。Mac 侧已重新启动 `caffeinate -di -t 18000` 临时防熄屏。

#### 一、全套离线 4 组 135/135 回归与独立校验器复核

使用既有 Python 3.12 + PyYAML 环境（断网临时工作区），基于固定源码包 `source-9daa3f9.zip`（SHA-256 `32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd`）叠加全部 7 个补丁复跑：

1. **独立校验器 `device-tools/continue_patched_candidate.py`**：退出码 `0`；TDD 修复前 `test_home.Loon.test_home_fallback_recovery_note_and_fast_parent_caveat` 失败（`0 1 0`）；修复后 `check_outputs_errors: 0`、定向 `53/53` 通过；产物 `fix/loon-jiakuan-9daa3f9-patched-candidate.conf` SHA-256 精确匹配 `75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b`；`patch -R` 精确可逆（`reverse_exact: true`）。
2. **全量 4 组回归（零跳过，覆盖 §11.56 曾略过的 `VerifyRound2` 与非 Loon 套件）**：

| 测试套件 | 用例数 | 结果 | 跳过 | 耗时（秒） |
|---|---:|---|---:|---:|
| `test_home`（含 `VerifyRound2`、`Stash`、`Mihomo`、`QuantumultX`、`Loon` 等） | 74 | 全部通过 | 0 | 465.99 |
| `test_stash` | 36 | 全部通过 | 0 | 9.64 |
| `test_dns_lan` | 19 | 全部通过 | 0 | 17.24 |
| `test_routing` | 6 | 全部通过 | 0 | 19.32 |
| **合计** | **135** | **135/135 通过** | **0** | **512.19** |

结果已更新至 [continue_patched_regressions.json](../../results/continue_patched_regressions.json)（`all_passed: true`、`skipped_suites: []`、`check_outputs_errors: 0`、`reverse_exact: true`）。

**7 补丁完整叠栈校验（磁盘 `shasum -a 256` 实核）：**
- `loon-dns-9daa3f9.patch`：`c8d4f789919084d022afc0f36ee5911c20e4b00b591641587a44e914056dd348`
- `loon-guard53-optional-after-dns.patch`：`f3228ff61aca9bff8123502f53dcc225b4b2fdec7bb32bd3171d7f5f5035fb97`
- `loon-fast-optional-after-guard.patch`：`6d73aafef94a3cea216d2c99b1fc1eb4a4e7218357e5ae5f4ae504c377749467`
- `continue_source_validation.patch`：`7ec7dad69310629e71082a42e5539bf009a45f6ce5ed08ac8983add5591c12d7`
- `continue_probe_docs.patch`：`a86c5e125f80bcdb5debc3853dbe7ee4dd6207d345a2265f5f7649a2fb927bc0`
- `continue_placeholder.patch`：`cea84364c7f4569c87f9a29f6d0b83c9f48f4ee834a81830c062c6c18f14ee2e`
- `continue_hk_fallback_notes.patch`：`be2b8673a85165b55e625061ac6bafe30b36b4d99513258f5b844e76d6ee964e`

#### 二、`[9792] ep2.adtrafficquality.google:443` 离线规则命中归因

对 [loon-jiakuan-9daa3f9-patched-candidate.conf](../../fix/loon-jiakuan-9daa3f9-patched-candidate.conf.delta.json) 全文检索：
- **未命中**任何 `adtrafficquality`、`DOMAIN-SUFFIX,google,`（裸 `.google` 顶级域）、`DOMAIN-KEYWORD,google` 或 `DOMAIN-SUFFIX,goog` 规则。
- 生成规则包含 `google.com`、`google.dev`、`google.cn`、`google.co.*` 及各国家顶级域 `google.<ccTLD>`（归入 `Google`），以及显式列出的 `gemini.google`、`antigravity.google`、`notebook.google`、`jules.google`、`labs.google`、`flow.google`、`opal.google`、`deepmind.google`（归入 `Google AI`）；但**未覆盖**泛 `.google` 顶级域或 `ep2.adtrafficquality.google`。
- 因此 `[9792] ep2.adtrafficquality.google:443` 落至尾部 `L1349: GEOIP,CN,DIRECT`；而同页 `[9795]–[9798] pagead2.googlesyndication.com:443` 命中了 `L332: DOMAIN-SUFFIX,googlesyndication.com,广告拦截` 并被 `REJECT`。此项属上游规则集覆盖范围差异（非 7 补丁回归）。

#### 三、2026-12-20 收尾蓝勾补录与 2026-12-21 R01 跨夜实时核对

1. **补录 2026-12-20 最终蓝勾**：§11.56 的 `Final1219Blue` 抓拍时处于切换转圈帧；后续已核实干净蓝勾截图 [R01-Loon-iPhone-AG-Final1219BlueOK-20261220-220600.png](../../screenshots/R01-Loon-iPhone-AG-Final1219BlueOK-20261220-220600.png)（SHA-256 `338867b86f32c9203d20efed9f7b66592add97b7244d54b6c05c777e5b09e043`），确认 `jiakuan-test-20261219.conf` 激活、两个 iCloud 开关保持开启，三个本地灰云诊断副本（`audit-1219-patched.lcf`、`audit-1219-hk60.lcf`、`audit-1219-source.lcf`）均完整保留。
2. **2026-12-21 19:15–19:17（手机时钟）R01 跨夜复核**：Wi-Fi 在线、电量 `83%`、VPN 开启（`自动分流`）、`节点 181`、`规则 39,067`、`jiakuan-test-20261219.conf` 标蓝勾（`上次更新：21小时前`）。策略页实核：`Claude = 新加坡家宽 ▶ 新加坡家宽·手动 ▶ 新加坡 1...`；用户隔夜自行将 `国外默认` 调至 `台湾 ▶ 台湾·手动`（`OpenAI = 台湾·无港 ▶ 台湾·手动`），本轮保持用户选择未改动。

#### 四、R04（Safari `新加坡家宽 → 日本家宽`）旧连接复用实测与 R06 / `iPhone镜像` 边界

在 1 个新建 Safari 无痕标签页（通过聚焦长按 Safari 图标新建，不碰用户原有 20 个无痕页）对 `https://claude.ai/cdn-cgi/trace` 进行同标签页改选对照（截图均已裁切并涂黑 `ip=` 行，本文不记录任何 IP）：

| 阶段 | 手机时间 | `Claude` 策略选择 | `fl` | `ts` | `colo` / `loc` | `http` / `tls` | 说明 |
|---|---|---|---|---|---|---|---|
| R04 基线 1（`r04_sg`） | `19:18` | `新加坡家宽`（`969ms`） | `1426f65` | `1797851879.000` | `SIN` / `SG` | `http/2` / `TLSv1.3` | 出口 SG（与后续 2 次同 IP） |
| R04 基线 2（`r04_sg2`） | `19:21` | `新加坡家宽` | `1426f117` | `1797852113.000` | `SIN` / `SG` | `http/2` / `TLSv1.3` | 同边缘机房 `1426`、同 IP |
| R04 同标签切换（`r04_jp1`） | `19:23` | **`日本家宽`**（`65ms`） | `1426f80` | `1797852185.000` | **`SIN` / `SG`** | `http/2` / `TLSv1.3` | **仍复用旧新加坡 HTTP/2 连接**（同边缘 `1426`、同 IP） |

**Loon `请求记录` 排查（[FilterAllOff](../../screenshots/R04-Loon-iPhone-AG-FilterAllOff-20261221-192130.png) 与 [SGReqTop](../../screenshots/R04-Loon-iPhone-AG-SGReqTop-20261221-191822.png)）：**
- 核实 `筛选器` 内 6 项开关（`UDP` / `HTTP/S` / `Reject` / `Script` / `MITM` / `Rewrite`）均**未勾选**。
- `19:18` 回到 `请求记录` 仅见 `[594592]`、`[594595]`、`[594785]`（三条 `apple.com` 直连）；`19:21–19:22` 筛选 `claude.ai` 与 `claude` 均为空（当时记录编号已运行至 `[595034]`）。结合 `r04_sg`、`r04_sg2`、`r04_jp1` 三次均为同一 Cloudflare 边缘节点 `1426`、同一 `SIN`/`SG` 出口与同一 IP，判定 Safari 复用了早于当前 `请求记录` 缓冲区建立的存量 HTTP/2 长连接——这与历史 Chrome `#207` 改选后仍复用旧连接的结论一致，但本轮 Safari 样本**无法补得新 `#id` 与字节增量**（不强行归因为隧道故障）。

**新建标签页 `r04_jp2` 与 R06（`日本家宽 → 美国家宽`）操作边界（如实保留）：**
- 随后按「关闭此标签页」关闭 `r04_jp1` 并新建空白无痕标签页（确认菜单仍显示 `关闭所有 21个标签页`，用户原 20 页未动）。在 Safari 新建无痕起始页底部搜索/地址栏中，`iPhone镜像` 的 `type_text`（窗口及 `scope:"desktop"`）、`cmd+v`、原生菜单 `编辑 → 粘贴`（呈灰禁）与点击光标均未能将文本写入输入框（`r04_sg`–`r04_jp1` 阶段同一 `cua-driver 0.82.1` 会话中正常输入过网址）。按时间边界（19:30 后进入收尾）跳过 `r04_jp2` 与 R06 的补测加载，**不虚构数据**：R06 `日本 → 美国` 既有记录仍沿用 [R06-connections.md](../../results/R06-connections.md) 第 19 行（两次 JP、过滤无新行；重连后 `#55` 美国 10 家宽）。

#### 五、手机收尾恢复与 iPhone Loon 阶段总结

1. **现场已恢复（19:31 手机时钟）**：
   - 在 Loon `策略 → Claude` 已切回 **`新加坡家宽`**（[D2RestoreSG](../../screenshots/R01-Loon-iPhone-AG-D2RestoreSG-20261221-193100.png)）；保持用户隔夜设置的 `国外默认 = 台湾`、`OpenAI = 台湾·无港` 不动。
   - 在 Safari 通过「关闭此标签页」关闭仅有的 1 个自建空白无痕测试页（用户原 20 个无痕页保留）。
   - Loon 停在 `仪表`（[D2FinalDash](../../screenshots/R01-Loon-iPhone-AG-D2FinalDash-20261221-193115.png)）：Wi-Fi 在线、电量 `82%`、VPN 开启（`自动分流`）、`节点 181`、`规则 39,067`；本地测试配置 `jiakuan-test-20261219.conf` 激活。未动 `MESL.conf`、Mac 网络/`MESL_1.conf`、OpenAI，未刷新真实订阅，未启动 Stash，未上传 GitHub。
2. **本节新增截图（共 12 张，含补录 `Final1219BlueOK`，均已登记 `results/continue_capture.json` 并目视复核脱敏）：**
   [R01-Loon-iPhone-AG-Final1219BlueOK-20261220-220600.png](../../screenshots/R01-Loon-iPhone-AG-Final1219BlueOK-20261220-220600.png)、[R01-Loon-iPhone-AG-D2LiveDash-20261221-191641.png](../../screenshots/R01-Loon-iPhone-AG-D2LiveDash-20261221-191641.png)、[R01-Loon-iPhone-AG-D2LivePolicy-20261221-191641.png](../../screenshots/R01-Loon-iPhone-AG-D2LivePolicy-20261221-191641.png)、[R01-Loon-iPhone-AG-D2LiveBlue-20261221-191641.png](../../screenshots/R01-Loon-iPhone-AG-D2LiveBlue-20261221-191641.png)、[R04-Loon-iPhone-AG-SGTrace1-20261221-191800.png](../../screenshots/R04-Loon-iPhone-AG-SGTrace1-20261221-191800.png)、[R04-Loon-iPhone-AG-SGReqTop-20261221-191822.png](../../screenshots/R04-Loon-iPhone-AG-SGReqTop-20261221-191822.png)、[R04-Loon-iPhone-AG-FilterAllOff-20261221-192130.png](../../screenshots/R04-Loon-iPhone-AG-FilterAllOff-20261221-192130.png)、[R04-Loon-iPhone-AG-SGTrace2-20261221-192153.png](../../screenshots/R04-Loon-iPhone-AG-SGTrace2-20261221-192153.png)、[R04-Loon-iPhone-AG-SelJP-20261221-192300.png](../../screenshots/R04-Loon-iPhone-AG-SelJP-20261221-192300.png)、[R04-Loon-iPhone-AG-JP1ReuseTrace-20261221-192305.png](../../screenshots/R04-Loon-iPhone-AG-JP1ReuseTrace-20261221-192305.png)、[R01-Loon-iPhone-AG-D2RestoreSG-20261221-193100.png](../../screenshots/R01-Loon-iPhone-AG-D2RestoreSG-20261221-193100.png)、[R01-Loon-iPhone-AG-D2FinalDash-20261221-193115.png](../../screenshots/R01-Loon-iPhone-AG-D2FinalDash-20261221-193115.png)（共 12 张：含跨夜前补录 1 张 + 本轮 11 张）。
   *注：排查期间产生的含微信/原始内网 IP/起始页收藏/最近搜索等未脱敏中间截图均已在读取后立即删除，未入库、未入索引。*
3. **iPhone Loon 验收总结与诚实遗留边界（汇报完即停）**：
   - **已验证并完成代码补丁**：L-DNS-01 订阅级专用 DNS 破坏连接（Patches 1–3，未合并上游）、来源重名校验（Patch 4）、探测目标文档说明（Patch 5）、占位订阅 `replace-me.invalid:443` 禁用与校验（Patch 6，真机往返 + `audit-1219-patched.lcf` 2/2 轮零复现）、香港父组 `60s` 反例文档与提示（Patch 7，实测 `10.01s`/`57.74s` 挂起与 `≥85–92s` 回切滞留）；全部 **7 补丁叠栈 135/135 离线全绿、精确可逆**。
   - **仍保留的诚实边界**：
     1. 完整新生成配置「从零通过新远程链接导入并首拉真实订阅」的真机端到端验收尚未执行（须用户另行开启 10 分钟订阅窗口）；当前真机验证均在免刷缓存诊断副本上完成。
     2. R04 `r04_jp2` 新建无痕页与 R06 `日本 → 美国` 新 `#id`/字节增量受本轮 `iPhone镜像` Safari 起始页输入受阻而未补齐（如需，可由用户在手机 Safari 手工访问复核）。
     3. `§11.39` 的 `18:10:11` 机场域名单次请求归因仍未定性。
     4. `C40、L14、C01、C04、C08、C50、C51、C53` 仍为有限样本边界，不得标整项通过。
     5. Stash 真机测试尚未开始，GitHub 尚未上传。


### 11.58 2026-12-21（方案 B 真机端到端验收：7 补丁候选新导、J17 单条刷新、Patch 6/1、Chrome R04、L19 日志与 C40 非默认重启保留）

**说明。** 本节记录按用户指令「方案 B」执行的完整 7 补丁候选文件（`fix/loon-jiakuan-9daa3f9-patched-candidate.conf`，SHA-256 `75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b`，763,206 字节）真机从零导入及端到端验证，并补充 `L19` 调试/日志核查与 `C40` 非默认多组划掉重开保留复测。按用户指示「就留着家宽这个」，结束时保持该新配置激活。本节不含任何原始订阅链接/令牌、机场节点域名、Wi-Fi SSID、内网 IP 或公网出口 IP。

#### 一、方案 B 新导与 Patch 6 原生默认禁用证明

1. **临时局域网 HTTP 托管与导入（已完成并清理）：**
   - 在 Mac 临时目录起 HTTP 服务托管 7 补丁候选文件（`<Mac-LAN-IP>:18765`，日志确认 `GET 200 OK` 于 `19:41:24`），导入完毕后立即终止服务进程并删除临时目录（端口 `18765` 已关闭）。
   - iPhone 端关闭「创建时启用 iCloud」后经「从链接导入」（关闭「托管」）→「作为新配置」导入，随后恢复「创建时启用 iCloud」为开，并长按 **`loon-jiakuan-9daa3f9-patched-candidat...`** 点击「应用」（灰云本地；原 `jiakuan-test-20261219.conf`、`MESL.conf` 均未改动）。
   - 首导状态见 [CandBlue](../../screenshots/J01-Loon-iPhone-AG-CandBlue-20261221-194200.png)、[CandDash7](../../screenshots/J01-Loon-iPhone-AG-CandDash7-20261221-194230.png)（`节点 7`、`规则 39067`）及 [Sub1DefaultOff](../../screenshots/J17-Loon-iPhone-AG-Sub1DefaultOff-20261221-194250.png)：**`订阅1` 首导即呈 `🚫` 禁用态**（节点 `0`），副标题 `下载失败` 为 Loon 对未拉取空占位条目的界面文案。
   - *注：含局域网导入地址/IP 的两张中间过程图已立即删除，未入库。*

#### 二、真实订阅拉取、Stash 中转说明与 J17 单条订阅刷新

1. **真实订阅导入与用户网络环境补充：**
   - 用户于 `19:45:48` 私下完成真实机场订阅拉取（`mesl` 共 `174` 节点，合并本地 `7` 节点后 `仪表` 为 `181/39,067`）。
   - **用户补充关键环境事实：** 机场订阅接口在国内直连不可达；若断开 Loon 后需更新订阅，必须保持 Loon 连接，或先打开 **Stash** 中转代理隧道（本轮用户即通过 Stash 中转完成首拉）。
2. **J17 单条订阅刷新（用户授权「可以做单条这一期刷新测试」）：**
   - 刷新前基线见 [NodesPre](../../screenshots/J17-Loon-iPhone-AG-NodesPre-20261221-194810.png)（已遮盖服务商配额/到期副标题）、[PolicyIcons](../../screenshots/C35-Loon-iPhone-AG-PolicyIcons-20261221-194820.png)（**C35** 策略图标全部正常渲染）、[Claude6](../../screenshots/R06-Loon-iPhone-AG-Claude6-20261221-194830.png)（`Claude` 严格 6 个选项，无 `国外默认`）。默认选择：`国外默认 = 香港`、`OpenAI = 台湾·无港`、`Claude = 新加坡家宽`、`Apple AI = 国内直连`。
   - 仅长按 `mesl` 执行 **1 次**「更新」（未点全局刷新，未碰 `订阅1`）。刷新后见 [NodesPost](../../screenshots/J17-Loon-iPhone-AG-NodesPost-20261221-194850.png) 与 [PolicyPost](../../screenshots/J17-Loon-iPhone-AG-PolicyPost-20261221-194900.png)：
     - `mesl` 配额读数较刷新前增加 **`+[容量已隐去]`**（具体数值及到期日已脱敏），节点数维持 `174`（总 `181`）、规则 `39,067`，4 组默认选择全部保留；
     - `配置 → 外部资源` 实测：**`mesl = 刚刚`**、**`订阅1 = 资源未启用`**（Patch 6 原生禁用直接证据）、`广告拦截-AdvertisingLite`/`-域名` 为 `23小时前`、`GeoIP/ASN 数据库` 为 `21小时前` 超时。
   - **安全处置与提醒：** 查看 `外部资源` 时的原始截图暴露了真实订阅 URL/令牌，**已立即删除（`rm -f`），未入库、未入索引**；请用户尽快在机场后台**轮换重置订阅令牌**。

#### 三、Patch 6 前后台两轮零占位复测与 Patch 1（L-DNS-01）首导实测

1. **开启 Loon VPN（`19:49`）：** [CandVpnOn](../../screenshots/J01-Loon-iPhone-AG-CandVpnOn-20261221-194935.png)（`自动分流`、`181/39,067`）。
2. **Patch 6 P1 两轮严格重进 `replace` 筛查：**
   - 初始请求列表与 `replace` 筛选均为空。
   - 第 1 轮（回主屏 → 聚焦重开 Loon → 退出仪表重进请求记录）：顶部 `[1]`–`[7]` 均为 Apple `DIRECT`（[CandP1C1Top](../../screenshots/J17-Loon-iPhone-AG-CandP1C1Top-20261221-195015.png)），`replace` 为空（[CandP1C1Empty](../../screenshots/J17-Loon-iPhone-AG-CandP1C1Empty-20261221-195030.png)）。
   - 第 2 轮（Chrome 无痕往返后重进请求记录，途中以「不允许粘贴」拒绝 iPad 通用剪贴板弹窗）：顶部推进至 `[326]`（`mtalk.google.com`/`googleapis.com` 均走 `香港 01`，见 [CandP1C2Top](../../screenshots/J17-Loon-iPhone-AG-CandP1C2Top-20261221-195355.png)），`replace` 仍为空（[CandP1C2Empty](../../screenshots/J17-Loon-iPhone-AG-CandP1C2Empty-20261221-195359.png)）。
   - 结论：完整 7 补丁候选从零导入并拉取真实订阅后，两轮前后台往返均 **0 新增 `replace-me.invalid` 占位请求**。
3. **Patch 1（`L-DNS-01`）首导端到端：**
   - 未改任何 DNS 字段，Chrome 无痕访问 `[测试地址已隐去]`（[CandHKTrace](../../screenshots/J01-Loon-iPhone-AG-CandHKTrace-20261221-195320.png)，已遮盖 `ip=`）：`fl=976f101`、`ts=1797854000.000`、`colo=HKG`、`sliver=050-tier1`、`http=http/2`、`loc=HK`、`tls=TLSv1.3`。
   - 对应 Loon `cloudflare` 过滤（[CandHKReq](../../screenshots/J01-Loon-iPhone-AG-CandHKReq-20261221-195405.png)）：`[291]` `12-21 19:53:20.363` `FINAL,国外默认 → 香港 01`（`↑2.23KB ↓7.38KB`）及 `[287]` `19:53:20.019`（`↑2.01KB ↓5.41KB`）。

#### 四、Chrome 无痕 R04（`新加坡家宽 → 日本家宽`）旧连接复用铁证

1. **基线 `b_r04_sg`（`19:55`）：** Chrome 无痕 trace（[ChrSGTrace](../../screenshots/R04-Loon-iPhone-AG-ChrSGTrace-20261221-195501.png)，已遮盖 `ip=`）显示 `fl=963f61`、`ts=1797854101.000`、`colo=SIN`、`loc=SG`；Loon 请求 `[385]`（[ChrSGReq](../../screenshots/R04-Loon-iPhone-AG-ChrSGReq-20261221-195520.png)）：`12-21 19:55:01.250 claude.ai:443 DOMAIN-SUFFIX,claude.ai,Claude → 新加坡 12 家宽`，`CONNECT ↑1.99KB ↓6.13KB`。
2. **切 `Claude → 日本家宽`（[ChrSelJP](../../screenshots/R04-Loon-iPhone-AG-ChrSelJP-20261221-195540.png)）：**
   - 同标签页刷新 `b_r04_jp1`（[ChrJP1Trace](../../screenshots/R04-Loon-iPhone-AG-ChrJP1Trace-20261221-195554.png)，已遮盖 `ip=`）：`fl=963f37`、`ts=1797854154.000`、**仍 `colo=SIN`/`loc=SG`**（同一边缘 `963` 与同出口）；
   - 新建 Chrome 无痕标签页 `b_r04_jp2`（[ChrJP2Trace](../../screenshots/R04-Loon-iPhone-AG-ChrJP2Trace-20261221-195722.png)，已遮盖 `ip=`）：`fl=963f73`、`ts=1797854242.000`、**仍 `colo=SIN`/`loc=SG`**；
   - 复查 Loon `claude` 过滤（[ChrReuseReq](../../screenshots/R04-Loon-iPhone-AG-ChrReuseReq-20261221-195800.png)）：**同一 `[385]` 字节数由 `↑1.99KB ↓6.13KB` 增至 `↑2.06KB ↓6.61KB`（`+0.07KB ↑ / +0.48KB ↓`），仍走 `新加坡 12 家宽`**，未建新连接。与 §11.57 的 Safari 实测共同形成双浏览器 HTTP/2 旧连接复用闭环证据。

#### 五、L19 调试/日志检查与 C40 两轮划掉重开保留复测

1. **L19 `调试` 与日志核查：**
   - [DebugOpts](../../screenshots/L19-Loon-iPhone-AG-DebugOpts-20261221-195850.png) 确认「保留请求记录」默认为 **关**（Loon 仅保留最近 200 条请求记录，VPN 关闭后自动清空；修改此开关会自动重启代理）。
   - [LogList](../../screenshots/L19-Loon-iPhone-AG-LogList-20261221-200630.png) 显示「自动删除日志」开（最多留存 7 天）、「日志等级」为 **`Warning`**，本次会话最新日志为 `2026-12-21 19:49:34.log`（`48.4K`）。
   - 只读目视该日志首尾内容（原始日志截图因含 Wi-Fi SSID、内网 IP 与服务商节点域名，已立即删除未入库）：
     - 启动摘要：`Load 4708 Fake IPs`、`iPhone17,2 27.0.1 3.5.4(1028)`、`Proxy Mode:Mix`、`mitm h2:true rewrite:true script:true dns fallback:true flowModel:1 no default route:false ipmode:0`；**`Load 38868 rules. 0 scripts. 0 rewrites.`**（较仪表 `39067` 少 `199` 条，属加载去重/非加载项差异）；**`Memory Usage: 4.69M`**（可作 L24 辅助参考）。
     - 首尾可见段于 `19:51:37:922–925` 密集出现 **`[Warn] All DNS server response empty in quering domain:<provider-node-host>`**。在已目视的首尾段内未见 `Can not find policy` 或 `Policy match failed`；**因未导出完整原始日志，中段未逐行核查**，此限制如实保留。
2. **C40 两轮 App Switcher 划掉重开保留复测（仅重启 UI，未关断底层 VPN）：**
   - **第 1 轮（默认配置）：** 在多任务划掉 Loon UI 后经聚焦冷启重开，底层 VPN 全程保持连接（橙色气球在线、`181/39,067`），10 个可见默认策略组全部保留（`国外默认 = 香港`、`OpenAI = 台湾·无港`、`Claude = 新加坡家宽 ▶ 新加坡家宽·手动`、`Apple AI = 国内直连`，其余 6 组 `国外默认`）。
   - **第 2 轮（非默认双组复测）：** 将 `Claude` 设为 **`日本家宽 ▶ 日本家宽·手动`**、将 `Grok` 设为 **`韩国`**（[NonDefBefore](../../screenshots/C40-Loon-iPhone-AG-NonDefBefore-20261221-200830.png)）；在多任务确认仅划掉右侧 Loon 卡片（Stash 未动）并确认卡片消失后，经聚焦冷启重开 Loon（`20:11`–`20:13`），VPN 全程保持开启，[NonDefAfter](../../screenshots/C40-Loon-iPhone-AG-NonDefAfter-20261221-201300.png) 确认 **`Claude = 日本家宽 ▶ 日本家宽·手动`** 与 **`Grok = 韩国`** 均完整保留，随后立即还原为 `Claude = 新加坡家宽`、`Grok = 国外默认`（[Restored](../../screenshots/C40-Loon-iPhone-AG-Restored-20261221-201320.png)）。
   - *注：本项仅验证划掉 Loon UI 并冷启 App（VPN 未断开重连），不代表 VPN 开关重启或整机重启后的全部 C40 场景。*

#### 六、最终现场、本节截图清单与诚实遗留边界

1. **最终手机状态：** 停在 Loon `仪表`（[CandFinalDash](../../screenshots/R01-Loon-iPhone-AG-CandFinalDash-20261221-201330.png)，`20:13`）：激活配置为 **`loon-jiakuan-9daa3f9-patched-candidat...`**（按用户要求保留家宽新配置）、VPN 开启（`自动分流`）、`节点 181`、`规则 39,067`、Wi-Fi 在线、电量 `78%`；`Claude = 新加坡家宽`、`Grok = 国外默认`、`国外默认 = 香港`、`OpenAI = 台湾·无港`、`Apple AI = 国内直连`。未动 `MESL.conf` / Mac 网络 / `MESL_1.conf` / OpenAI，未再次刷新订阅，未启动 Stash，未上传 GitHub。Chrome 无痕仍留有 2 个测试 trace 标签页，可由用户自行关闭。
2. **本节新增截图（共 27 张，全部已登记 `results/continue_capture.json`，其中 6 张含敏感行已黑框脱敏并逐张目视复核）：**
   [J01-Loon-iPhone-AG-CandBlue-20261221-194200.png](../../screenshots/J01-Loon-iPhone-AG-CandBlue-20261221-194200.png)、[J01-Loon-iPhone-AG-CandDash7-20261221-194230.png](../../screenshots/J01-Loon-iPhone-AG-CandDash7-20261221-194230.png)、[J17-Loon-iPhone-AG-Sub1DefaultOff-20261221-194250.png](../../screenshots/J17-Loon-iPhone-AG-Sub1DefaultOff-20261221-194250.png)、[J17-Loon-iPhone-AG-NodesPre-20261221-194810.png](../../screenshots/J17-Loon-iPhone-AG-NodesPre-20261221-194810.png)、[J17-Loon-iPhone-AG-NodesPost-20261221-194850.png](../../screenshots/J17-Loon-iPhone-AG-NodesPost-20261221-194850.png)、[C35-Loon-iPhone-AG-PolicyIcons-20261221-194820.png](../../screenshots/C35-Loon-iPhone-AG-PolicyIcons-20261221-194820.png)、[R06-Loon-iPhone-AG-Claude6-20261221-194830.png](../../screenshots/R06-Loon-iPhone-AG-Claude6-20261221-194830.png)、[J17-Loon-iPhone-AG-PolicyPost-20261221-194900.png](../../screenshots/J17-Loon-iPhone-AG-PolicyPost-20261221-194900.png)、[J01-Loon-iPhone-AG-CandVpnOn-20261221-194935.png](../../screenshots/J01-Loon-iPhone-AG-CandVpnOn-20261221-194935.png)、[J17-Loon-iPhone-AG-CandP1C1Top-20261221-195015.png](../../screenshots/J17-Loon-iPhone-AG-CandP1C1Top-20261221-195015.png)、[J17-Loon-iPhone-AG-CandP1C1Empty-20261221-195030.png](../../screenshots/J17-Loon-iPhone-AG-CandP1C1Empty-20261221-195030.png)、[J17-Loon-iPhone-AG-CandP1C2Top-20261221-195355.png](../../screenshots/J17-Loon-iPhone-AG-CandP1C2Top-20261221-195355.png)、[J17-Loon-iPhone-AG-CandP1C2Empty-20261221-195359.png](../../screenshots/J17-Loon-iPhone-AG-CandP1C2Empty-20261221-195359.png)、[J01-Loon-iPhone-AG-CandHKTrace-20261221-195320.png](../../screenshots/J01-Loon-iPhone-AG-CandHKTrace-20261221-195320.png)、[J01-Loon-iPhone-AG-CandHKReq-20261221-195405.png](../../screenshots/J01-Loon-iPhone-AG-CandHKReq-20261221-195405.png)、[R04-Loon-iPhone-AG-ChrSGTrace-20261221-195501.png](../../screenshots/R04-Loon-iPhone-AG-ChrSGTrace-20261221-195501.png)、[R04-Loon-iPhone-AG-ChrSGReq-20261221-195520.png](../../screenshots/R04-Loon-iPhone-AG-ChrSGReq-20261221-195520.png)、[R04-Loon-iPhone-AG-ChrSelJP-20261221-195540.png](../../screenshots/R04-Loon-iPhone-AG-ChrSelJP-20261221-195540.png)、[R04-Loon-iPhone-AG-ChrJP1Trace-20261221-195554.png](../../screenshots/R04-Loon-iPhone-AG-ChrJP1Trace-20261221-195554.png)、[R04-Loon-iPhone-AG-ChrJP2Trace-20261221-195722.png](../../screenshots/R04-Loon-iPhone-AG-ChrJP2Trace-20261221-195722.png)、[R04-Loon-iPhone-AG-ChrReuseReq-20261221-195800.png](../../screenshots/R04-Loon-iPhone-AG-ChrReuseReq-20261221-195800.png)、[L19-Loon-iPhone-AG-DebugOpts-20261221-195850.png](../../screenshots/L19-Loon-iPhone-AG-DebugOpts-20261221-195850.png)、[L19-Loon-iPhone-AG-LogList-20261221-200630.png](../../screenshots/L19-Loon-iPhone-AG-LogList-20261221-200630.png)、[C40-Loon-iPhone-AG-NonDefBefore-20261221-200830.png](../../screenshots/C40-Loon-iPhone-AG-NonDefBefore-20261221-200830.png)、[C40-Loon-iPhone-AG-NonDefAfter-20261221-201300.png](../../screenshots/C40-Loon-iPhone-AG-NonDefAfter-20261221-201300.png)、[C40-Loon-iPhone-AG-Restored-20261221-201320.png](../../screenshots/C40-Loon-iPhone-AG-Restored-20261221-201320.png)、[R01-Loon-iPhone-AG-CandFinalDash-20261221-201330.png](../../screenshots/R01-Loon-iPhone-AG-CandFinalDash-20261221-201330.png)。
3. **诚实遗留边界：**
   - **安全事项：** 因查看 `外部资源` 原始画面曾暴露订阅 URL/令牌（原图已立即删除），请用户务必重置订阅令牌。
   - **未测/有限样本：** `J23`（整份重填/重建）未测；R06 `日本 → 美国` 沿用既有 `R06-connections.md` 第 19 行 `#55`；C40 仅覆盖划掉 UI 重开（未测 VPN 开关重启）；L19 日志 `48.4K` 中段未逐行核查，且 `19:51:37` 有 DNS 空响应告警突发；`§11.39` 的 `18:10:11` 机场域名单次请求归因仍未定性；`L14/C01/C04/C08/C50/C51/C53` 仍为有限样本。
   - **未启动项：** Stash 真机验收尚未开始，GitHub 尚未上传。Chrome 无痕留有 2 个 trace 测试标签页待用户关闭。


### 11.59 2026-12-21（补测第一批：C08 DNS 记录、C40 VPN 开关持久化、J08 香港 04 与 R06 日本→美国闭环）

**说明。** 按用户要求补测剩余可测项，本节记录第一批（`20:22–20:44`）于激活的 7 补丁候选配置 `loon-jiakuan-9daa3f9-patched-candidat...` 上的实测结果；未包含任何原始订阅 URL/令牌、机场节点域名、DoH 服务器地址、Wi-Fi SSID、内网 IP 或公网出口 IP。

1. **C08 / J16（Loon `DNS 记录` 核查 `claude.ai`）：**
   - 初始打开 `DNS 记录`（原始列表截图含服务商节点域名/IP 与订阅自带 DoH 解析器地址，已立即删除未入库）确认：Apple 直连域名走 `[地址已隐去]`/`[地址已隐去]`，机场节点域名由订阅自带的 DoH 解析器解析（侧面证实 Patch 1 省略 `server-dns` 后客户端自动回退订阅解析路径生效）。
   - 访问 `claude.ai` 前（[DNSClaudePre](../../screenshots/C08-Loon-iPhone-AG-DNSClaudePre-20261221-202300.png)）及刚访问 `claude.ai` 后（[DNSClaudePost](../../screenshots/C08-Loon-iPhone-AG-DNSClaudePost-20261221-203600.png)），在 `DNS 记录` 筛选 `claude` 均返回**完全为空**，未见 `claude.ai` 被发往 `[地址已隐去]`/`[地址已隐去]`/`[地址已隐去]` 等国内 DNS。
2. **C40（VPN 开关断开重连持久化）与 J08（`香港 04` 非首节点）：**
   - 在 `策略` 设为 `Claude = 日本家宽 ▶ 日本家宽·手动`、`Grok = 韩国`（[VpnPre](../../screenshots/C40-Loon-iPhone-AG-VpnPre-20261221-202340.png)）以及 `香港·手动 = 香港 04`（`63ms`，[HK04Pre](../../screenshots/J08-Loon-iPhone-AG-HK04Pre-20261221-202800.png)）。
   - 在 `仪表` 断开 VPN（[VpnOff](../../screenshots/C40-Loon-iPhone-AG-VpnOff-20261221-202815.png)，灰色气球）后重连（[VpnOn](../../screenshots/C40-Loon-iPhone-AG-VpnOn-20261221-202825.png)，橙色气球 + `VPN` 标、`181/39,067`）。
   - 核验全部保留：`香港·手动 = 香港 04`（[HK04Post](../../screenshots/J08-Loon-iPhone-AG-HK04Post-20261221-202835.png)）、`Claude = 日本家宽`、`Grok = 韩国`（[VpnPost](../../screenshots/C40-Loon-iPhone-AG-VpnPost-20261221-202900.png)）。随后将 `Grok` 还原为 `国外默认`。
   - Chrome 无痕访问 `j08_hk04` trace（[HK04Trace](../../screenshots/J08-Loon-iPhone-AG-HK04Trace-20261221-203413.png)，已遮盖 `ip=`）：`fl=1176f107`、`colo=HKG`、`loc=HK`。Loon 请求记录顶部实证（[HK04ReqTop](../../screenshots/J08-Loon-iPhone-AG-HK04ReqTop-20261221-203700.png)）：`[485] FINAL,国外默认 → 香港 04`、`[483] facebook.com → 香港 04`、`[479–482] googleapis.com → 香港 04`（`20:34` 条目因默认 200 条环缓冲滚动已被挤出，但实时后续流量均命中手选 `香港 04`）。
3. **R06（`日本家宽 → 美国家宽` 新编号与连接复用闭环）：**
   - 基线 `r06_jp0b`（[JP0bTrace](../../screenshots/R06-Loon-iPhone-AG-JP0bTrace-20261221-203946.png)，已遮盖 `ip=`）：`fl=966f6`、`colo=NRT`、`loc=JP`；即时回查 Loon（[JP0bReq](../../screenshots/R06-Loon-iPhone-AG-JP0bReq-20261221-203950.png)）：`[501] 20:39:46.021 claude.ai:443 DOMAIN-SUFFIX,claude.ai,Claude → 日本 08 家宽`（`↑2.00KB ↓6.13KB`）。
   - 切 `Claude → 美国家宽`（[SelUS](../../screenshots/R06-Loon-iPhone-AG-SelUS-20261221-204100.png)）：
     - 新建无痕页 `r06_us1`（[US1Trace](../../screenshots/R06-Loon-iPhone-AG-US1Trace-20261221-204108.png)，已遮盖 `ip=`）：主 trace 仍返回 `fl=966f49`、`colo=NRT`、`loc=JP`（同 IP 旧连接复用）；但同期 Loon 出现新连接 `[632] 20:41:09.011 5.25s claude.ai:443 → 美国 10 家宽`（`↑2.12KB ↓8.30KB`，[US1Req](../../screenshots/R06-Loon-iPhone-AG-US1Req-20261221-204115.png)）；
     - 再刷 `r06_us2`（[US2Trace](../../screenshots/R06-Loon-iPhone-AG-US2Trace-20261221-204214.png)，已遮盖 `ip=`）：主 trace 仍复用 `966` 边缘返回 `fl=966f58`、`loc=JP`（说明 Chrome HTTP/2 复用可持续 >2 分钟）；
     - 断开重连 VPN 清空旧连接后访问 `r06_us3`（[US3Trace](../../screenshots/R06-Loon-iPhone-AG-US3Trace-20261221-204341.png)，已遮盖 `ip=`）：`fl=465f119`、**`colo=SJC`、`loc=US`**；即时回查 Loon（[US3Req](../../screenshots/R06-Loon-iPhone-AG-US3Req-20261221-204350.png)）：新连接 **`[114] 20:43:40.072 claude.ai:443 DOMAIN-SUFFIX,claude.ai,Claude → 美国 10 家宽`（`↑1.99KB ↓6.15KB`）**。

4. **停测前已抓取的 Batch 3a 实证（C50/J14、J13 Apple 与 C53 广告拦截）：**
   - `bilibili`（[BiliDirect](../../screenshots/J14-Loon-iPhone-AG-BiliDirect-20261221-204610.png)）：`[272]/[275]/[293]/[303]` `DOMAIN-SUFFIX,bilibili.com,DIRECT` → `DIRECT`，`[290]` `api.bilibili.com` 命中 `Bilibili 港澳台` → `DIRECT`。
   - `zhihu`（[ZhihuDirect](../../screenshots/J14-Loon-iPhone-AG-ZhihuDirect-20261221-204612.png)）：`[306]` `www.zhihu.com` 等全部 `GEOIP,CN,DIRECT` → `DIRECT`。
   - `jd.com`（[JDDirect](../../screenshots/J14-Loon-iPhone-AG-JDDirect-20261221-204617.png)）：`[418]` `m.jd.com` 等全部 `GEOIP,CN,DIRECT` → `DIRECT`。
   - `apple.com`（[AppleDirect](../../screenshots/J13-Loon-iPhone-AG-AppleDirect-20261221-204620.png)）：`[442]/[460]` `www.apple.com` 等全部 `Apple` → `DIRECT`。
   - `app-measurement.com`（[AppMeasReject](../../screenshots/C53-Loon-iPhone-AG-AppMeasReject-20261221-204623.png)）：`[462]–[468]` 全部 `广告拦截` → **`REJECT 0B`**（**C53 iPhone 实证**）。
   - `hm.baidu.com`（[HmBaiduReject](../../screenshots/C53-Loon-iPhone-AG-HmBaiduReject-20261221-204611.png)）：`[267]–[318]` 全部 `广告拦截` → **`REJECT 0B`**。*注：`www.baidu.com` 主域行因被多条 `hm.baidu.com` 挤在列表下方未单独滚屏确认，按未单独截得主域直连行如实交接。*

**本节新增截图（共 24 张，全部已登记 `results/continue_capture.json`，其中 5 张 Chrome trace 已遮盖 `ip=` 并逐张目视复核）：**
[C08-Loon-iPhone-AG-DNSClaudePre-20261221-202300.png](../../screenshots/C08-Loon-iPhone-AG-DNSClaudePre-20261221-202300.png)、[C08-Loon-iPhone-AG-DNSClaudePost-20261221-203600.png](../../screenshots/C08-Loon-iPhone-AG-DNSClaudePost-20261221-203600.png)、[C40-Loon-iPhone-AG-VpnPre-20261221-202340.png](../../screenshots/C40-Loon-iPhone-AG-VpnPre-20261221-202340.png)、[J08-Loon-iPhone-AG-HK04Pre-20261221-202800.png](../../screenshots/J08-Loon-iPhone-AG-HK04Pre-20261221-202800.png)、[C40-Loon-iPhone-AG-VpnOff-20261221-202815.png](../../screenshots/C40-Loon-iPhone-AG-VpnOff-20261221-202815.png)、[C40-Loon-iPhone-AG-VpnOn-20261221-202825.png](../../screenshots/C40-Loon-iPhone-AG-VpnOn-20261221-202825.png)、[C40-Loon-iPhone-AG-VpnPost-20261221-202900.png](../../screenshots/C40-Loon-iPhone-AG-VpnPost-20261221-202900.png)、[J08-Loon-iPhone-AG-HK04Post-20261221-202835.png](../../screenshots/J08-Loon-iPhone-AG-HK04Post-20261221-202835.png)、[J08-Loon-iPhone-AG-HK04Trace-20261221-203413.png](../../screenshots/J08-Loon-iPhone-AG-HK04Trace-20261221-203413.png)、[J08-Loon-iPhone-AG-HK04ReqTop-20261221-203700.png](../../screenshots/J08-Loon-iPhone-AG-HK04ReqTop-20261221-203700.png)、[R06-Loon-iPhone-AG-JP0bTrace-20261221-203946.png](../../screenshots/R06-Loon-iPhone-AG-JP0bTrace-20261221-203946.png)、[R06-Loon-iPhone-AG-JP0bReq-20261221-203950.png](../../screenshots/R06-Loon-iPhone-AG-JP0bReq-20261221-203950.png)、[R06-Loon-iPhone-AG-SelUS-20261221-204100.png](../../screenshots/R06-Loon-iPhone-AG-SelUS-20261221-204100.png)、[R06-Loon-iPhone-AG-US1Trace-20261221-204108.png](../../screenshots/R06-Loon-iPhone-AG-US1Trace-20261221-204108.png)、[R06-Loon-iPhone-AG-US1Req-20261221-204115.png](../../screenshots/R06-Loon-iPhone-AG-US1Req-20261221-204115.png)、[R06-Loon-iPhone-AG-US2Trace-20261221-204214.png](../../screenshots/R06-Loon-iPhone-AG-US2Trace-20261221-204214.png)、[R06-Loon-iPhone-AG-US3Trace-20261221-204341.png](../../screenshots/R06-Loon-iPhone-AG-US3Trace-20261221-204341.png)、[R06-Loon-iPhone-AG-US3Req-20261221-204350.png](../../screenshots/R06-Loon-iPhone-AG-US3Req-20261221-204350.png)、[J14-Loon-iPhone-AG-BiliDirect-20261221-204610.png](../../screenshots/J14-Loon-iPhone-AG-BiliDirect-20261221-204610.png)、[J14-Loon-iPhone-AG-ZhihuDirect-20261221-204612.png](../../screenshots/J14-Loon-iPhone-AG-ZhihuDirect-20261221-204612.png)、[J14-Loon-iPhone-AG-JDDirect-20261221-204617.png](../../screenshots/J14-Loon-iPhone-AG-JDDirect-20261221-204617.png)、[J13-Loon-iPhone-AG-AppleDirect-20261221-204620.png](../../screenshots/J13-Loon-iPhone-AG-AppleDirect-20261221-204620.png)、[C53-Loon-iPhone-AG-HmBaiduReject-20261221-204611.png](../../screenshots/C53-Loon-iPhone-AG-HmBaiduReject-20261221-204611.png)、[C53-Loon-iPhone-AG-AppMeasReject-20261221-204623.png](../../screenshots/C53-Loon-iPhone-AG-AppMeasReject-20261221-204623.png)。

**停测交接清单（2026-12-21 20:47，因 5 小时额度仅剩约 16%，按用户要求立即停测交接）：**
- **未测 / 未测完项（一律按未测交接，不虚报）：**
  1. `www.baidu.com` 主域直连行及国内 4 站三轮浏览器速度对照（C50/J14 后半）；
  2. Batch 3b 关键服务抽查：`js.stripe.com`（C52）、`paypal.com` / `abema.tv` / `ani.gamer.com.tw`（C51）、`cloudflare-quic.com` 与 `UDP` 筛选（C04/J15）；
  3. L19 新启短日志全文通读（此前 48.4K 日志中段未导出核查）；
  4. J23 / C44（独立临时托管副本从网址更新配置是否冲掉 App 内订阅）；
  5. `L14` 手机端 13 条假节点（指引指定 Mac 且 Mac 已 13/13 通过）；
  6. `§11.39` 的 `18:10:11` 机场域名单次历史请求归因、`C01` 全称逻辑边界；
  7. Stash 真机验收与 GitHub 上传均未开始。
- **交接时手机与环境现场：** 激活配置保持 **`loon-jiakuan-9daa3f9-patched-candidat...`**（VPN 开、`自动分流`、`181/39,067`、Wi-Fi 在线）；`Claude = 新加坡家宽`、`Grok = 国外默认` 已还原；**待恢复：`香港·手动` 尚停留在 `香港 04`（未切回 `香港 01`）**；Loon 停在 `请求记录` 页；Chrome 无痕留有本次测试标签页；Mac 临时防熄屏 `caffeinate -di -t 18000` 运行中。
- **安全提醒：** §11.58 查看 `外部资源` 原始截图曾暴露订阅 URL/令牌（已立即删除未入库），请用户务必在机场后台轮换重置订阅令牌。


### 11.60 2026-12-21（Claude 接手补测：R01 现场、C50/J14 百度主域、C51/C52 关键服务、C04/J15 QUIC 与 UDP、L19 新短日志）

**说明。** Claude 于 `21:03`（Mac 北京时间）接手，`21:05` 起操作 iPhone。手机时钟与 Mac 相差约十几秒，下文请求编号与时间以手机 Loon 为准。全程只在激活的 7 补丁候选配置 `loon-jiakuan-9daa3f9-patched-candidat...` 上测，未切换配置、未刷新任何订阅、未动 `MESL.conf` / Mac 网络 / `MESL_1.conf` / OpenAI。本节 17 张截图均经目视复核，不含订阅链接或令牌、机场节点域名、DoH 服务器地址、Wi-Fi 名称、内网 IP、公网出口 IP；含 Wi-Fi 名称和内网 IP 的日志截图已遮盖后入库，原图读完即删。

0. **接手核对（R01）与操作方式：**
   - `21:04` 对 `20261221-205332.zip` 运行 `continue_checkpoint_check.py --current` 通过（1,391 项、1,119 张截图、744 条索引、`compared_with_live: true`）；候选配置 SHA-256 前缀 `75687dd7` 与交接一致；Antigravity 程序未在运行。
   - `21:05` iPhone镜像 显示“连接暂停”，点“继续”恢复。之后每次切回 Loon 都弹出 iPad 通用剪贴板粘贴询问，一律点“不允许粘贴”，不截图。
   - 现场：`所有配置文件` 蓝勾仍在候选配置；仪表 `自动分流`、`181` 节点、`39067` 规则；策略页 `国外默认 = 香港`、`OpenAI = 台湾·无港`、`Claude = 新加坡家宽 ▶ 新加坡家宽·手动`、`Grok = 国外默认`、`Apple AI = 国内直连`；请求记录实时滚动（`[1054]` 为 `21:09`），VPN 在线，状态栏 Wi-Fi。Mac 活动监视器可见 `caffeinate`（PID 2380）在运行。`香港·手动` 仍为 `香港 04`，留到收尾恢复。
   - 输入方式：iPhone 搜索（⌘3）输入框收不到镜像键盘的任何按键（字母、数字均无效，与 §11.57 的输入受阻一致）；Loon 搜索框与 Chrome 地址栏可以正常输入。所以本节一律用 Chrome 无痕新标签页访问，再用 ⌘3 的 Siri 建议图标切回 Loon；每次先退回仪表、再进请求记录，重新输入筛选词。

1. **C50 / J14 百度主域（补 §11.59 缺的一行）：**
   - Chrome 无痕打开 `www.baidu.com`，首页正常。筛选 `baidu` 时，排在前面的是 `[1294]–[1300]` `hm.baidu.com`（`DOMAIN,hm.baidu.com,广告拦截`）和 `hpd.baidu.com`（`DOMAIN-SUFFIX,hpd.baidu.com,广告拦截`），全部 `REJECT 0B`（[BaiduAllRows](../../screenshots/J14-Loon-iPhone-CL-BaiduAllRows-20261221-211123.png)）。
   - 改筛 `www.baidu.com`：`[1249] 21:10:52.822 www.baidu.com:443`，`GEOIP,CN,DIRECT → DIRECT`，`↑6.04KB ↓47.39KB`（[BaiduMainDirect](../../screenshots/J14-Loon-iPhone-CL-BaiduMainDirect-20261221-211140.png)）。
   - 结论：百度主域直连，通过。命中的是 `GEOIP,CN`：本配置没有百度专用域名规则，和 §11.59 的知乎同属“按 IP 落国内直连”的设计路径。
   - **C50 速度对照未做，如实保留。** 三轮可比计时需要在同一台手机上切到日常 `MESL.conf`，与用户“测完保持候选配置激活、不切回 `MESL.conf`”的要求冲突；镜像下的页面计时误差也大。四站（百度为本节，Bilibili、知乎、京东见 §11.59）均为 `DIRECT`，可比速度数据仍缺，C50 维持“只记录”。

2. **C52 Stripe：** Chrome 无痕打开公开脚本 `https://js.stripe.com/v3/`，只读，无任何支付操作（[StripeJsPage](../../screenshots/C52-Loon-iPhone-CL-StripeJsPage-20261221-211252.png)）。`[1329] 21:12:44.492`（地址栏预连接）与 `[1336] 21:12:52.823` 的 `js.stripe.com:443` 均为 `DOMAIN-SUFFIX,stripe.com,Claude → 新加坡 12 家宽`（[StripeClaudeSG12](../../screenshots/C52-Loon-iPhone-CL-StripeClaudeSG12-20261221-211303.png)），与 `Claude = 新加坡家宽` 一致。**通过（手机样本）。**

3. **C51 关键服务进组抽查：**
   - PayPal 公开首页，未登录（[PayPalHomePage](../../screenshots/C51-Loon-iPhone-CL-PayPalHomePage-20261221-211340.png)）。`[1350]–[1392]` 的 `www.paypal.com`、`ddbm2/t/i.paypal.com`、`www.paypalobjects.com` 均为 `DOMAIN-SUFFIX,…,PayPal → 美国 10 家宽`（[PayPalUS10Home](../../screenshots/C51-Loon-iPhone-CL-PayPalUS10Home-20261221-211347.png)），符合“PayPal 只走美国家宽”。
   - Abema 首页节目列表正常，没有地区拦截页（[AbemaHomePage](../../screenshots/C51-Loon-iPhone-CL-AbemaHomePage-20261221-211422.png)）。`[1470]–[1540]` 的 `abema.tv`、`*.abema-tv.com`、`ds-linear-abematv.akamaized.net` 均命中 Abema 规则 → `日本 01 [0.3X]`（[AbemaJP01](../../screenshots/C51-Loon-iPhone-CL-AbemaJP01-20261221-211430.png)）。Abema 组默认第一项是 `日本`。
   - 巴哈姆特动画疯首页列表正常（[AniGamerHomePage](../../screenshots/C51-Loon-iPhone-CL-AniGamerHomePage-20261221-211505.png)）。`[1693]–[1725]` 的 `ani.gamer.com.tw`（`DOMAIN-SUFFIX,gamer.com.tw,Bahamut`）与 `i2/p2.bahamut.com.tw`（`DOMAIN-SUFFIX,bahamut.com.tw,Bahamut`）→ `台湾 01 [0.3X]`（[BahamutTW01](../../screenshots/C51-Loon-iPhone-CL-BahamutTW01-20261221-211520.png)）。页底“港澳服务上线、条款更新”是站点公告，不代表被判定为港澳地区【推断】。
   - 结论：抽查的 4 个服务均进对组，**通过（手机样本）**。只看了公开首页，未测登录、播放或支付。

4. **C04 / J15 QUIC 与 UDP：**
   - Chrome 无痕 `cloudflare-quic.com` 首载显示 `HTTP/2`；在镜像里按 ⌘R 两次后仍为 `HTTP/2`（镜像下是否真正重载无法单独确认）（[QuicPageHTTP2](../../screenshots/J15-Loon-iPhone-CL-QuicPageHTTP2-20261221-211604.png)）。
   - 筛选 `quic` 只见 `[1967] cloudflare-quic.com:443` 与 `[1971] quicwg.org:443`，均为 `FINAL,国外默认 → 香港 04` 的 TCP `CONNECT`（[QuicTcpHK04](../../screenshots/J15-Loon-iPhone-CL-QuicTcpHK04-20261221-211614.png)）；`UDP` 筛选为空（[UdpFilterEmpty](../../screenshots/C04-Loon-iPhone-CL-UdpFilterEmpty-20261221-211631.png)）。
   - 结论：本轮环形缓冲（约 200 条）内没有任何 UDP 会话，所以“没有 UDP 直连”成立；但“节点转发不了 UDP 时被拒绝”的分支仍然没有样本，因为 iOS Chrome 没有发起 QUIC。C04 维持“证据不足”，J15 维持“未取样”。配置 `[General]` 的 `udp-fallback-mode = REJECT` 已离线确认。

5. **L19 iPhone（VPN 断开重连那一刻的日志）：**
   - `21:17` `配置 → 调试 → 日志`：最新为 `2026-12-21 20:43:32.log`（79.7K），日志等级 `Warning`，自动删除 7 天（[LogListBefore](../../screenshots/L19-Loon-iPhone-CL-LogListBefore-20261221-211745.png)）。
   - 在仪表点灭灯泡（[VpnOff](../../screenshots/L19-Loon-iPhone-CL-VpnOff-20261221-211800.png)），再点亮（[VpnOn](../../screenshots/L19-Loon-iPhone-CL-VpnOn-20261221-211809.png)，`181` 节点、`39067` 规则）。
   - 新日志 `2026-12-21 21:17:45.log` 共 547 字节、7 行，已逐行读完（[NewLogFull547b](../../screenshots/L19-Loon-iPhone-CL-NewLogFull547b-20261221-211835.png)，Wi-Fi 名称与内网 IP 已遮盖）：
     - `Loading tunnel preference`；
     - `Load 4709 Fake IPs`（两次）；
     - 设备型号、iOS 版本、Loon `3.5.4(1028)`；
     - `Net Environment`：`Proxy Mode:Mix`、`mitm/h2/rewrite/script` 均为 true、`dns fallback:true`、`flowModel:1`、`no default route:false`、`ipmode:0`；
     - `Load 38868 rules. 0 scripts. 0 rewrites.`（与 §11.58 记录的 38868 一致）；
     - `Memory Usage:4.69M`。
   - 没有任何 Warning 或 Error，也没有 `Can not find policy`、占位订阅或订阅下载相关的行。
   - 结论：VPN 断开重连这一刻，**L19 iPhone 通过**。
   - 局限：这是“VPN 重连”的时刻，不是“切换配置”的时刻；日志等级为 Warning，Info 级细节不会出现。切换配置那一刻的日志，在下面的 J23 中顺带记录。

**本节截图：** 共 17 张，均已登记 `results/continue_capture.json`（sha256 按 Mac 实际文件）。


### 11.61 2026-12-21（J23/C44 临时托管副本；切回候选配置后 mesl 订阅清零，已停下等用户）

**说明。** 本节先写结论：J23 的核心问题（“从网址更新配置会不会冲掉 App 里填的订阅”）**还没有答案**；测试中出现一个由本轮操作引起的现场问题，手机暂时只剩占位节点，已停止操作并告知用户。所有截图经目视复核；一张含机场订阅域名的请求记录原图已读后即删，下文只用文字描述。

1. **建测试副本（不碰真实订阅）：**
   - 列表中原本没有同名文件（[ProfilesBefore](../../screenshots/J23-Loon-iPhone-CL-ProfilesBefore-20261221-212338.png)）。为不让副本同步到 iCloud，临时关闭“创建时启用 iCloud”（`iCloud 同步` 保持开），**收尾需改回开**。
   - `+ → 从链接导入`，URL 用固定提交 9daa3f9 的公开 raw 地址 `…/9daa3f92017b82c43df4c361eaca6b7ccad94d10/dist/loon/loon-jiakuan.conf`（容器侧下载 SHA-256 `379870de…`，与报告第 27 行固定配置相同），开启“托管”（[ImportManagedForm](../../screenshots/J23-Loon-iPhone-CL-ImportManagedForm-20261221-212445.png)）。
   - **新发现（Loon 3.5.4 界面实测）：** 托管配置有“更新频率”（默认每隔 7 天）和“全覆盖更新”（默认开）。界面说明写的是“关闭此项，本地配置文件的节点、证书将不会被覆盖”。这正是 C44 的关键开关：默认开着时，从网址更新可能覆盖本地改动【推断，未完成验证】。
   - 选“作为新配置”，没有选“替换使用中的配置”。新文件 `loon-jiakuan.conf` 带链接标（[ImportedLinked](../../screenshots/J23-Loon-iPhone-CL-ImportedLinked-20261221-212500.png)）。长按菜单有 更新、更新策略、应用、编辑、重命名、启用 iCloud、导出、删除（[LongPressMenu](../../screenshots/J23-Loon-iPhone-CL-LongPressMenu-20261221-212510.png)）。
2. **在测试副本上加假订阅：**
   - 长按“应用”临时启用测试副本（[TestApplied](../../screenshots/J23-Loon-iPhone-CL-TestApplied-20261221-212535.png)）：节点 7、规则 39067（[TestDash7Nodes](../../screenshots/J23-Loon-iPhone-CL-TestDash7Nodes-20261221-212545.png)）；所有节点只有本地 7 个占位和“订阅1 0 下载失败”（[TestNodesBefore](../../screenshots/J23-Loon-iPhone-CL-TestNodesBefore-20261221-212552.png)）。
   - App 内“添加订阅”填 `https://example.com/j23.txt`、别名 `j23-dummy`（[AddDummySub](../../screenshots/J23-Loon-iPhone-CL-AddDummySub-20261221-212605.png)，表单默认“UDP 开、拦截 QUIC 开”），保存时报“下载订阅资源失败：请求超时”，订阅没有加进去（[DummyTimeout](../../screenshots/J23-Loon-iPhone-CL-DummyTimeout-20261221-212630.png)）。**实测：Loon 的“添加订阅”要求首次下载成功。**
   - 改用 App 内文本编辑：Loon 已把模板的“订阅1”行改写成自己的参数形式（多出 `block-quic=true`、`skip-cert-verify=default`、`flexible-sni=false`）（[EditorRemoteProxyBefore](../../screenshots/J23-Loon-iPhone-CL-EditorRemoteProxyBefore-20261221-212815.png)）。在 `[Remote Proxy]` 段末加 `j23-dummy = https://example.com/j23.txt, enabled=false` 并保存（[EditorDummyLine](../../screenshots/J23-Loon-iPhone-CL-EditorDummyLine-20261221-212835.png)），所有节点随即出现停用的 `j23-dummy`（[NodesWithDummy](../../screenshots/J23-Loon-iPhone-CL-NodesWithDummy-20261221-212850.png)）。
3. **从网址更新：两次都没下载成功，J23 未完成。**
   - 测试副本激活时长按“更新”，约 18 秒后提示“配置文件下载失败”（[UpdateWhileActiveFail](../../screenshots/J23-Loon-iPhone-CL-UpdateWhileActiveFail-20261221-212930.png)）。请求记录显示 `raw.githubusercontent.com:443` 命中 `DOMAIN-SUFFIX,githubusercontent.com,GitHub`，落到 `香港·无可用节点`，0B。原因是副本里没有真节点，所以这是预期中的“失败即拒绝”。
   - 随后长按候选配置“应用”切回（[CandidateReapplied](../../screenshots/J23-Loon-iPhone-CL-CandidateReapplied-20261221-212955.png)，其“上次更新”变为“刚刚”），再对未激活的副本点“更新”，仍失败（[UpdateInactiveFail](../../screenshots/J23-Loon-iPhone-CL-UpdateInactiveFail-20261221-213020.png)），原因见第 4 条。
4. **现场问题（本轮操作引起，如实记录）：**
   - 切回候选配置后，仪表节点为 7，不是 181（[CandidateBack7Nodes](../../screenshots/J23-Loon-iPhone-CL-CandidateBack7Nodes-20261221-213030.png)）。所有节点显示 `mesl 0 下载失败`、`订阅1` 停用 0、本地节点 7（[MeslZeroAfterReapply](../../screenshots/J23-Loon-iPhone-CL-MeslZeroAfterReapply-20261221-213050.png)）。
   - 请求记录 `[300] 21:29:41.620`：Loon 在“应用”那一刻自动访问机场订阅域名（端口 443），`FINAL,国外默认 → 香港·无可用节点`，0B。原图含机场域名，读后即删。同一时刻还有 `gitlab.com`、`graph.facebook.com` 等境外请求，全部落到占位节点，0B。
   - 判断：
     - 切换配置时，Loon 会重新下载新激活配置的订阅。那一刻境外只能走占位节点，下载失败后没有沿用缓存的 181 个节点【实测现象；“未沿用缓存”的内部机制为推断】。
     - 请求止于本机占位节点（[地址已隐去]:1），没有发到机场，所以不算一次真实的订阅刷新。
   - 影响：手机境外连接全部失败，失败即拒绝，没有直连泄漏；国内直连正常。
   - 与以前往返的差别：§11.39 的往返（1219 ↔ MESL.conf）两头都有可用节点。本轮的测试副本没有节点，所以切回时没有可用通道。
   - 教训，写给后来者：**不要把手机切到没有可用节点的配置再切回来**；J23 这类测试要用带有可用节点的副本做，或者等用户开好订阅窗口再做。
   - 已停止一切手机操作，21:31 告知用户，请用户决定怎样恢复。用户之前的做法是：开订阅窗口，用 Stash 中转，在 Loon 里只更新 mesl 一条。
5. **待收尾：**
   - 恢复 mesl 的 181 个节点（需要用户开窗口）；
   - 删除测试副本 `loon-jiakuan.conf`；
   - 把“创建时启用 iCloud”改回开；
   - 把 `香港·手动` 改回 `香港 01`；
   - 关闭 Chrome 无痕里的本轮测试页。
   - J23/C44 结论待定：恢复后可以在有可用节点的条件下，分“全覆盖更新 开 / 关”两组再测；或者按用户意见只记录。

**本节截图：** 共 17 张，均已登记 `results/continue_capture.json`。


### 11.62 2026-12-21（经用户授权恢复 mesl；J23/C44 两组补完；收尾与 iPhone Loon 本轮汇总）

**说明。** 21:34 用户回复：“我已经开启订阅了，有 10 分钟，你去操作吧：先打开 Stash 当中转，再去更新订阅，最后打开 loon”。下面的恢复全部在这个窗口内按用户指示完成，只更新了 mesl 一条订阅。之后的 J23 补测没有再切换激活配置，只从 GitHub 下载配置文件，不访问机场。

1. **恢复 mesl（J17 式单条更新，用户授权）：**
   - `21:35` 在 iOS 设置 → VPN 里选 Stash，打开 VPN 状态（显示“已连接”），Loon VPN 随之断开（[StashRelayOn](../../screenshots/J17-Loon-iPhone-CL-StashRelayOn-20261221-213538.png)）。设置首页截图含 Wi-Fi 名称和 Apple 账户名，读后即删。
   - `21:36` Loon 所有节点长按 `mesl` → 更新：回到 174 个节点（[MeslRestored174](../../screenshots/J17-Loon-iPhone-CL-MeslRestored174-20261221-213620.png)，到期日与流量配额已遮盖）；仪表显示 181（[Dash181VpnOff](../../screenshots/J17-Loon-iPhone-CL-Dash181VpnOff-20261221-213630.png)）。
   - 点亮灯泡，Loon VPN 恢复，Stash 断开（[LoonVpnBackOn](../../screenshots/J17-Loon-iPhone-CL-LoonVpnBackOn-20261221-213640.png)）。
   - 验证：Google 首页正常（[GooglePageRestored](../../screenshots/J17-Loon-iPhone-CL-GooglePageRestored-20261221-213735.png)）；`[207]/[211] www.google.com:443` 为 `DOMAIN-SUFFIX,google.com,Google → 香港 04`，`↓899.60KB`（[GoogleHK04Restored](../../screenshots/J17-Loon-iPhone-CL-GoogleHK04Restored-20261221-213745.png)）。
   - 操作偏差，如实记录：一次从 Siri 建议点 Loon 时，图标顺序变了，误开了 X，只打开没有操作，截图已删。一次打开 Chrome 时显示的是普通标签页网格，随后的键入没有落到任何标签上，用户的普通标签未变；截图含用户标签，已删。
2. **J23 / C44 补完（候选配置保持激活，只更新未激活的测试副本）：**
   - **组 1，“全覆盖更新”开（默认）：** 点“更新”无报错，副本显示“刚刚”，候选配置不变（[UpdateInactiveOK](../../screenshots/J23-Loon-iPhone-CL-UpdateInactiveOK-20261221-213820.png)）。副本的 `[Remote Proxy]` 回到远程原样，只剩模板的“订阅1”行，Loon 先前改写的参数也没了；App 内加的 `j23-dummy` 行**消失**（[FullOverwriteDummyGone](../../screenshots/J23-Loon-iPhone-CL-FullOverwriteDummyGone-20261221-213835.png)）。
   - **组 2，“全覆盖更新”关：**
     - 重新加 `j23-dummy`（[EditorDummyLine2](../../screenshots/J23-Loon-iPhone-CL-EditorDummyLine2-20261221-213900.png)），在“更新策略”里关闭全覆盖更新（[FullOverwriteOff](../../screenshots/J23-Loon-iPhone-CL-FullOverwriteOff-20261221-213910.png)）。
     - “更新”无报错，`j23-dummy` **仍在**（[NoOverwriteDummyKept](../../screenshots/J23-Loon-iPhone-CL-NoOverwriteDummyKept-20261221-214015.png)）。
     - 补充对照：在第 50 行注释末加本地标记 `J23MARK`（[LocalMarkerAdded](../../screenshots/J23-Loon-iPhone-CL-LocalMarkerAdded-20261221-214030.png)），再更新后标记与 `j23-dummy` 都还在（[NoOverwriteMarkerKept](../../screenshots/J23-Loon-iPhone-CL-NoOverwriteMarkerKept-20261221-214105.png)）。
   - **结论：**
     - Loon 用“从链接导入 + 托管”时，默认“全覆盖更新”开着，从网址更新会**冲掉在 App 里加的订阅**。C44 在默认设置下成立，按指引 Loon 记“只记录”。
     - 关掉“全覆盖更新”后，订阅与本地改动都保留；但本轮的远程文件没有变化，分不出“只合并节点”和“根本不改动本地文件”【待验证】。
   - **局限：**
     - 测试在未激活的副本上做，为的是不再切换配置；
     - “App 内加订阅”用 App 内编辑器等效完成，因为界面添加要求首次下载成功；
     - 假订阅是停用状态；
     - 没有测“更新频率”触发的自动更新。
   - **代码作者角度的建议（文档，未改生成器）：**
     - `docs/01` 对 Loon 的推荐（本地文件导入；或从网址导入、在 App 里填后不再更新）与本结论一致。
     - 建议在 `docs/01` 和生成文件头注释第 9 行补一句：“若用托管（链接）导入，请在‘更新策略’里关闭‘全覆盖更新’，否则更新时会丢掉在 App 里填的订阅”。
     - 本轮没有改仓库文件，是否采纳由用户决定。
3. **事故复盘与 §11.39 遗留项：**
   - §11.61 的清零发生在“应用”配置那一刻，Loon 立即访问机场订阅域名（`21:29:41`）。可见切换或重新载入配置时，Loon 会下载激活配置的订阅；当时只有占位节点，下载失败后节点清零。
   - §11.39 的 `18:10:11` 机场域名请求，出现在 `18:09` 那次疑似隧道重置之后约 33 秒，上行 1.82 KB、下行 5.85 KB，走香港 01。与本轮机理一致，**很可能也是配置重新载入后的订阅下载**【推断，未单独复现】。
   - **给用户的风险提示：** 手机上切换 Loon 配置（包括“应用”同一份），可能触发订阅下载；在机场窗口关闭或没有可用节点时，可能像本轮一样丢失节点。日常尽量不要切换配置；必须切换时，先准备好订阅窗口或 Stash 中转。
4. **收尾现场：**
   - 已删除测试副本 `loon-jiakuan.conf`，“创建时启用 iCloud”改回开（[CleanupProfilesICloudOn](../../screenshots/J23-Loon-iPhone-CL-CleanupProfilesICloudOn-20261221-214145.png)）。
   - `香港·手动` 由 `香港 04` 改回 `香港 01`（[HKManualBack01](../../screenshots/R01-Loon-iPhone-CL-HKManualBack01-20261221-214245.png)）。
   - Chrome 无痕里本轮 7 个测试页已逐个关闭；前任 AI 留下的测试页（claude.ai、app-measurement 等）未动（[ChromeOwnTabsClosed](../../screenshots/R01-Loon-iPhone-CL-ChromeOwnTabsClosed-20261221-214420.png)）。
   - 最终状态：激活 7 补丁候选配置，VPN 开，`自动分流`，`181` 节点，`39067` 规则（[FinalDash181](../../screenshots/R01-Loon-iPhone-CL-FinalDash181-20261221-214445.png)）；`Claude = 新加坡家宽`、`Grok = 国外默认`、`国外默认 = 香港`、`OpenAI = 台湾·无港`。
   - 未动 `MESL.conf`、Mac 网络、`MESL_1.conf`、OpenAI；Stash 只按用户指示作了一次中转，没有做 Stash 验收；未上传 GitHub。
5. **本轮（§11.60–§11.62）iPhone Loon 补测结论汇总（以本节为准，覆盖交接中的“未测”）：**
   - C50/J14：百度主域 `DIRECT`（GEOIP,CN），通过；三轮速度对照未做，只记录。
   - C52：Stripe → Claude → 新加坡 12 家宽，通过（手机样本）。
   - C51：PayPal → 美国 10 家宽、Abema → 日本 01、巴哈姆特 → 台湾 01，通过（手机样本）。
   - C04/J15：没有 UDP 直连；拒绝分支仍无样本，证据不足。
   - L19 iPhone：VPN 重连新日志无告警，通过；切换配置那一刻会触发订阅下载，见第 3 条。
   - J23/C44：全覆盖更新开时冲掉 App 内订阅，关时保留，只记录，附文档建议。
   - 仍保留的边界：L14 手机端假节点（指引指定 Mac，Mac 已 13/13）、C01 全称逻辑边界、Stash 真机验收、GitHub 上传。

**本节截图：** 共 17 张，均已登记 `results/continue_capture.json`。


### 11.63 2026-12-21（按用户要求补文档：第八补丁 `fix/continue_loon_managed_update_docs.patch`；更正 §11.62 一处说法）

**说明。** 21:48 用户对 §11.62 的文档建议回复“加”。本节把建议写成第八个补丁，只改说明文档，不改生成器、不改生成的配置。

1. **补丁内容。** `fix/continue_loon_managed_update_docs.patch`（6,219 字节，SHA-256 `02aa9b835f100653e5142b84cfb712a35e3d609fce538c4be5ff1a2627117cbd`），只改 `docs/01-导入、更新、诊断与回滚.md` 一个文件：
   - “先分清两样东西”中的配置条：括号里的 Loon 由“推断”改为 2026-12-21 iPhone 实测结论（托管导入且“全覆盖更新”开着时会被冲掉）。
   - 对照表 Loon 行：推荐做法补一句“用链接托管导入的，要在更新策略里关掉全覆盖更新”；“配置更新以后，订阅还在不在”一栏由“官方文档没写，没试”改为实测结论。
   - Loon 小节“事实”条：补充托管的“更新频率 / 全覆盖更新”两个选项和两组实测结果，并注明“关掉后是只保留节点还是整份不动，没有分出来”。
   - Loon 小节新增两条：
     - 用户原话：“**用链接托管导入时，要在更新策略里关掉全覆盖更新，否则会丢掉在 App 里填的订阅**”，并附操作路径；
     - 切换到另一份配置时，Loon 会马上下载新配置里的订阅，下不来时节点可能清零（实测一次）。
2. **验证。**
   - 在固定上游 `source-9daa3f9.zip` 的全新副本上，依次叠加 7 个补丁（`patch -p1 -F 0 -N`，无 fuzz、无偏移），再叠加本补丁。结果与编辑后的文件逐字节相同；反向 `--dry-run` 通过。
   - 生成器与 `build.py` 不读 `docs/01`（`build.py` 只写 `docs/04`），所以生成的配置、7 补丁候选文件（SHA-256 `75687dd7…`）和 135 项离线回归不受影响【按代码依据推断，未重跑回归】。
   - 本补丁没有提交到仓库，等用户决定是否随审核材料上传。
3. **更正 §11.62 第 3 条。** 那里写的“切换或重新载入配置时……（包括‘应用’同一份）”说多了。本轮实测只有“从另一份配置切回来”这一种情形；对同一份配置再点“应用”是否会触发订阅下载，**没有测**。文档补丁按实测范围写成“切换到另一份配置时”。


### 11.64 2026-12-21（C50 三轮速度对照；额度将尽停测交接）

**说明。** 用户 21:58 同意“断网了就继续测，测到完成为止”。22:00–22:07 在 iPhone Chrome 无痕里，对候选配置和 MESL.conf 各测 4 站 × 3 轮。方法：按回车后连续截小图，约 0.55 秒一帧（20 帧实测 11.65 秒，含调用开销），记录“首次出现页面内容”的帧号。分辨率约 ±0.5 秒，只能看出明显差异。

| 网站 | 候选配置（3 轮帧号） | MESL.conf（3 轮帧号） |
|---|---|---|
| 百度 | 3, 2, 2 | 2, 2, 1 |
| Bilibili | 3, 3, 3 | 3, 3, 3 |
| 知乎 | 3, 3, 2 | 2, 2, 4 |
| 京东 | 4, 3, 2 | 3, 2, 2 |
| 平均 | 2.75 帧 ≈ 1.5 秒 | 2.42 帧 ≈ 1.3 秒 |

- 结论：两份配置下 4 站首屏都在 1–2 秒内出现，差距约 1/3 帧，在测量误差之内；**没有看到候选配置明显变慢**。C50 由“只记录”改记**通过（粗测）**。百度在 MESL 下略快约 1 帧，样本太少不作结论。
- 截图：[FramesCandBiliR1](../../screenshots/C50-Loon-iPhone-CL-FramesCandBiliR1-20261221-220030.png)、[FramesMeslBiliR1](../../screenshots/C50-Loon-iPhone-CL-FramesMeslBiliR1-20261221-220320.png)。
- 切换过程：
  - 长按应用 MESL.conf（[MeslConfApplied](../../screenshots/C50-Loon-iPhone-CL-MeslConfApplied-20261221-220215.png)），174 节点、3584 规则，节点直接可用（[MeslDash174](../../screenshots/C50-Loon-iPhone-CL-MeslDash174-20261221-220225.png)）；MESL 下京东为 `DOMAIN-SUFFIX,jd.com,DIRECT`（[MeslJdDirect](../../screenshots/C50-Loon-iPhone-CL-MeslJdDirect-20261221-220540.png)）。
  - 切回候选配置后 **181 节点没有清零**（[CandidateBack181](../../screenshots/C50-Loon-iPhone-CL-CandidateBack181-20261221-220650.png)）；请求记录里看不到订阅下载请求（[NoMeslRequestAfterSwitch](../../screenshots/C50-Loon-iPhone-CL-NoMeslRequestAfterSwitch-20261221-220655.png)）；`香港·手动` 仍为 01（[HKManual01Kept](../../screenshots/C50-Loon-iPhone-CL-HKManual01Kept-20261221-220700.png)）。
  - 应用时 Loon 把 MESL.conf 的“上次更新”改成了“刚刚”。这是 Loon 应用配置时的行为，没有手动编辑该文件。
- **更正 §11.62 / §11.63：** “切换配置会马上下载订阅”只在“从没有节点的副本切回”时出现过一次；从 MESL.conf 切回时没有出现，节点也保留。第八补丁 `fix/continue_loon_managed_update_docs.patch` 中那句话要改成“有时会”，并写明这两种实测情形【**未改，交给下一位**】。
- Chrome 无痕里留有本节 24 个测试页和前任的测试页，都是测试页，用户在无痕锁屏页点“关闭无痕式标签页”即可一次关掉。
- 额度将尽，按用户指示停测交接。

### 11.65 2026-12-21 22:21:16（北京时间，GPT）第八补丁修订及离线验证

**结论。** [第八补丁](../../fix/continue_loon_managed_update_docs.patch) 已把 §11.63 中“切换就会下载”的表述改为“有时会马上尝试下载”，并补入 §11.64 的反例。只改 `docs/01-导入、更新、诊断与回滚.md` 的切换提示，保留 §11.62 托管配置“全覆盖更新”的提醒。补丁由 6,219 字节改为 6,473 字节，旧 SHA-256 为 `02aa9b835f100653e5142b84cfb712a35e3d609fce538c4be5ff1a2627117cbd`，新 SHA-256 为 `cb2f97f5a2d4e543f0208118f25bc583c1cb7502bdc80c592f74054069dd5320`。

**依据来自同一台 iPhone 既有实测（Loon 3.5.4），本轮未在手机上重做切换。**

| 切回同一七补丁候选配置前 | 当时结果 | 证据位置 |
|---|---|---|
| 测试副本没有可用节点 | 订阅下载失败，174 个订阅节点清零，只剩 7 个本地占位节点。§11.62 已恢复。 | §11.61 的 TestNodesBefore、CandidateBack7Nodes、MeslZeroAfterReapply |
| `MESL.conf` 有 174 个可用节点 | 切回后 181 个节点保留，当时请求列表未见订阅下载。 | §11.64 的 MeslDash174、CandidateBack181、NoMeslRequestAfterSwitch |

两组共 10 张既有截图的 SHA-256 与 `results/continue_capture.json` 一致。没有新增截图。请求列表中未见下载，不能排除未记录的请求。两次观察无法确定触发条件或缓存机制，未测对同一配置再次点“应用”。本节只纠正文档，不宣称消除了清零风险。

**本轮离线实测。** Mac 本地使用 Python 3.12.13、PyYAML 6.0.3、固定源码 `9daa3f9`（归档 SHA-256 为 `32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd`），不读取个人配置。在原工作目录以该解释器运行 `python -I -B device-tools/continue_managed_docs_check.py <固定源码 ZIP>`。可查看[核验脚本](../../device-tools/continue_managed_docs_check.py)及[机器可读结果](../../results/continue_managed_docs_check.json)。

1. 先对原补丁检查，旧句因绝对断言且缺少保留节点的反例而失败。修订后同一检查通过。把新句换回旧句可以重建旧补丁的完整哈希。
2. 从固定源码解到私有临时目录，依 §11.57 顺序核对并应用前七个补丁。分别叠加旧、新第八补丁，未出现上下文模糊匹配或偏移。两版生成的文档只相差这一段，其他文件不变。
3. 重新生成公开配置，`check_outputs` 检查 30 份输出，0 错误。家宽版 Loon 输出与 `fix/loon-jiakuan-9daa3f9-patched-candidate.conf` 逐字节相同，SHA-256 为 `75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b`。
4. 反向预检后实际撤销新第八补丁，临时目录中 54 个文件的路径和 SHA-256 全部回到七补丁状态。四组离线回归另以 `--full` 复跑，结果待补记。

现场沿用 §11.64 的末次记录，未实时复查。iPhone Loon 仍以七补丁候选配置为交接基线，VPN 开，181 节点、39067 规则，香港·手动为香港 01，Claude 为新加坡家宽。上一轮已恢复服务商订阅，临时托管副本已清理。本轮未连接镜像、未切配置、未刷新订阅，未改 Mac 网络或新增待恢复项。勿切到无可用节点的配置。 按用户要求先汇报第八补丁，C01 等用户选 A（只说明）/ B（离线逐条核对直连路径）/ C（B 加手机样本），尚未开始。Mac 网络补测需先问，Stash 真机未开始，上传 GitHub 需另行同意。不得自行刷新订阅、修改 MESL.conf 或 MESL_1.conf、影响 Mac OpenAI。

**2026-12-21 22:31:21（北京时间）追加核验。** 上述四组离线回归已经结束。在全新临时目录按相同顺序叠加八个补丁，以同一核验脚本加 `--full` 运行。**135/135 通过，0 跳过**。生成文件校验、候选配置逐字节比对及实际回滚再次通过。详见[本轮回归和独立复核数据](../../results/continue_managed_docs_regressions.json)。

| 套件 | 执行 | 失败 | 错误 | 跳过 | 耗时（秒） |
|---|---:|---:|---:|---:|---:|
| `test_home` | 74 | 0 | 0 | 0 | 564.92 |
| `test_stash` | 36 | 0 | 0 | 0 | 22.82 |
| `test_dns_lan` | 19 | 0 | 0 | 0 | 31.61 |
| `test_routing` | 6 | 0 | 0 | 0 | 37.64 |

- **独立叠加。** 另取固定归档全部 1,236 个源码文件，依序对每个补丁执行 `git apply --whitespace=error --check` 和实际应用，再逆序预检和撤销。没有偏移或报错。七到八仅 `docs/01-导入、更新、诊断与回滚.md` 变化，结果 SHA-256 与 `patch` 路径一致。撤第八后全部文件校验值与七补丁快照一致，全部撤销后与固定源码一致。
- **截图复核。** 本地复看既有脱敏截图的节点计数区域。TestDash7Nodes 为 7，MeslDash174 为 174，CandidateBack181 为 181。文字识别漏读 CandidateBack7Nodes 的单个数字，对照两张仪表盘的计数区字形，切回时总数为 7。订阅节点为 0、下载失败见 §11.61，不能把订阅节点数当成总数。
- **结论范围。** §11.64 留下的文档修订已完成。未重做真机切换，未验证清零触发机制，也未改变 Loon 的运行行为。没有新截图或新增待恢复事项。C01 待用户选择，其他有限样本和真机验收结论不变。下一独立节为 §11.66。

### 11.66 2026-12-21 22:40:27（北京时间，GPT）给原配置维护者的调试交接

**范围。** 第八补丁和对应的 135 项离线回归已完成，证据见 §11.65。C01 直连路径审核与 C04/J15 手机 UDP 取证暂缓。Mac 专项和 Stash 真机验收也未在本节启动。以下内容依据官方资料和本机只读检查，未连接任何 MCP 服务，未变更 VPN、网络、策略、录制开关、证书或订阅。MCP 可减少逐页点击和人工抄录，实际节省时间尚未测量。

#### 可用接口与适用设备

**Loon for Mac。** 官方从 0.6.0（1029）起提供 CLI 与本机 MCP。本机只读检查显示已安装 0.6.0（1030），应用包内 `loon-cli --help` 列出 `mcp`、`doctor`、`rule match`、`request list` 和 `rule explain`。检查时标准安装路径没有该命令，未安装或启用。没有证据表明这条 Mac 接口能读取 iPhone 的 Loon 记录。[官方使用指南](https://nsloon.app/blog/loon-cli/) · [版本记录](https://nsloon.app/Loon4Mac/changelog.html)

1. 获准接入时，在 Mac 的 Loon 内到“更多 → Loon CLI”安装正式命令，再到“更多 → MCP”开启本机服务。使用客户端内显示的接入方式，例如 Codex 的 `codex mcp add loon -- /usr/local/bin/loon-cli mcp`。先调用 `loon_status`、`loon_doctor`，核对运行的是哪台设备、配置版本和允许的模块。按实际工具列表选只读操作。
2. 下列为等价 CLI 示例，供核对参数。规则模拟不会发起 DNS 请求，需 VPN 已连接。得到 `needs_dns` 时保留未决。不要为了消掉未决而默认调用系统解析器。请求模块获准、已有记录时，按目标和时间筛选，选出匹配的 **新** 请求编号再解释。记录为空时先核对记录状态、时间窗和旧连接复用，不能自行开启抓包。[参数说明](https://nsloon.app/blog/loon-cli/)

```sh
loon-cli rule match example.com --protocol tcp --port 443
loon-cli request status
loon-cli request list --domain example.com --since 5m --limit 20
# 将 REQUEST_ID 换为上一步查到的请求编号
loon-cli rule explain --request REQUEST_ID
```

**Stash。** 官方 MCP 文档标明 iOS、tvOS、macOS 5.1 及以上。尚未核实本机 iPhone 上的版本。获准后，在 iPhone“设置 → 外部访问”中按官方说明设置 API 密钥，启用外部控制及 MCP 服务。使用应用显示的地址，HTTP 路径为 `/mcp`，采用 Bearer 认证。凭据仅通过本地安全输入传递，服务仅限可信网络。密钥拥有完整控制权，Agent 端按只读白名单工作。退出前恢复原开关及临时授权。遇到 403 先检查服务、访问条件和认证，保留现状。[Stash 官方 MCP](https://stash.wiki/features/mcp)

- 连接后先列工具，核对版本和状态。优先读取目标策略组，按域名与端口模拟匹配，明确设置传输协议。需要避免主动解析时使用 `resolve=false`。若工具不提供该参数，保留限制，不要将默认匹配称为离线。
- 如需核对字段，官方 HTTP API 中 `GET /rules/match` 返回规则、出口及代理链预测，`GET /connections` 和 `GET /connections/{id}` 可核对实际连接。先准备观察再发起新请求，短连接关闭后会从活动列表消失。上述路径是 HTTP API，MCP 工具名以当次服务声明为准。HTTP GET 也可能主动测速，勿把所有 GET 放行。[官方 HTTP API](https://stash.wiki/en/features/http-api)

**Quantumult X（圈叉）。** 本机安装信息为 1.9.0（973）。截至 2026-12-21，检查开发者公开仓库、官方示例和商店版本记录后，尚未核实官方 MCP 入口。若后续版本出现该入口，先登记版本、厂商说明、权限与工具列表。现阶段可从请求历史查看实际策略路径。获准使用脚本时，只读查询 `$configuration.sendMessage` 的 `get_policy_state`，在设备内筛选目标组。当前策略仅表明观察时的选择，不能倒推早先请求的出口。不运行整份示例，不调用切换策略、更新资源或清缓存的动作。[开发者仓库](https://github.com/crossutility/Quantumult-X) · [策略查询示例](https://github.com/crossutility/Quantumult-X/blob/master/sample-configuration-api.js) · [商店版本记录](https://apps.apple.com/us/app/quantumult-x/id1443988620)

如看到 `/v1/mcp` 的说明，核对产品名。[Surge 官方手册](https://manual.nssurge.com/tools/http-api.html)将它列为 Surge 的接口，不能套用到圈叉。本轮没有新增 Surge 验收工作。

#### 维护者复测顺序

1. **先定环境。** 同一时间只有一名操作者。记设备、客户端版本、配置指纹、模式和选组。使用脱敏代号。先取只读基线，不改 Mac 网络，不中断 OpenAI，不开未授权的端口。禁止刷新真实订阅、切到无可用节点的配置或制造全区故障。
2. **区分三种证据。** 规则预判回答“理论上命中哪条”。真实请求的编号、协议、当时规则与策略链回答“这条连接交给谁”。同一新连接的脱敏出口地区或目标端结果才可支持出口或业务结论。记录只有组名时保留缺口。对照用同设备、同网络、同节点、同目标和相近时间，按原机场版、测试版、原机场版往返。故障先保存现场，任何切换都要满足有可用节点及恢复条件。
3. **后续 C01。** 用户决定继续且选择 B 时，从固定版本离线枚举直连规则、默认选项、可切换到直连的组及上游引用，核对规则顺序、例外、DNS 依赖和末条兜底。分别标记预期直连、可选直连、疑似误放行、无法确定。远程规则缺快照时记为缺证，不自动更新。MCP 抽查只能佐证特定输入。
4. **后续 C04/J15。** 依原指引，由同台 iPhone 上的 Safari 访问指定 QUIC 测试页及 Claude，分别取实际 UDP 行、末级节点或明确拒绝原因。核对前者是否走国外默认，后者是否走 Claude 指定策略。若 UDP 走直连，或 Claude UDP 绕到国外默认，立即保留失败证据。只有 TCP 记未取样，超时、空列表、普通 STUN 成功均不能证明拒绝。要验证不支持 UDP 的分支，先证明有实际 UDP 输入和节点能力，再做单变量正反对照。没有可控条件时保留证据不足。
5. **失败处理。** 先记录失败，再写能复现的测试。仅在能定位到生成器时改相应代码，跑回归并做真机正反验证。自然回切的计时段内不发主动测速、不强制重选。恢复界面、恢复真实连接、业务成功分别记录。完成后恢复所有临时设置。

**交给下一位 Agent 的只读指令。** 请先列出当前已连接的客户端、对应设备及获准工具。只针对指定目标返回一行脱敏摘要，包含相对时间、请求编号、协议、匹配规则、策略链、末级节点代号或拒绝原因、独立出口地区、结果与局限。把模拟匹配和实际连接分栏。没有记录时写明缺了什么，停止推断。不要自行测速、刷新订阅、开抓包或切换配置。发现异常先保全证据。

**交付状态。** 用户要求待测试完成后再由原代码维护者读取整套材料。本轮只读核对了原公开仓库和路径，模拟推送因缺少 Git 登录态未写入远端，后续按用户指示停止。正式报告沿用 `docs/evidence/Loon-Stash-20261219.md`，目标为 `audit/loon-stash-9daa3f9-20261219`，不推主分支或维护分支。交付前逐项核验报告、八个补丁、复现和回归脚本、结果及所有截图的脱敏和引用完整性。截图索引校验仅证明文件未变，不能替代隐私复核。凭据、未经脱敏的图、设备私有配置、聊天记录及整份本机备份包不得公开。

### 11.67 2026-12-21 22:46:42（北京时间，GPT）交付范围和本地备份核对

用户已将 §11.66 的暂缓上传改为先交付现有审核资料。范围包括正式报告、经脱敏的交接和进度、复现脚本、结果、截图以及全部八个补丁。C01 和手机 C04/J15 暂缓，后续操作交接保留在本机。两项均未因本次交付改判，Mac 未完成项与 Stash 真机状态不变。本节没有新增网络或手机测试。

核对旧包 `20261221-224027.zip` 与原目录后发现，`fix/loon-jiakuan-9daa3f9-patched-candidate.conf` 存在于本地，旧增量规则未将其收入，旧核验器也未比较该文件。现将 §11.65 重生成核对过的公开候选模板按指定路径及 SHA-256 纳入本机备份和现场核验。该模板没有用户的真实订阅。原文件与前任断点包均原样保留。远端发布结果以实际分支和后续核验为准。

**2026-12-21 22:53:03（北京时间）第一批远端校验。** 第一批已推送至指定审核分支，远端读回确认提交 `e4069251ea700ddbea26913dbbf53cc3005f421c`。新增八个补丁和四份结果。第 1、6 补丁在发布副本中用摘要核对固定公开测试样例，避免显示解析器地址，生成逻辑不变。其余六个原样发布。详见 `results/continue_public_patch_index.json`。在固定上游独立预检、应用及反向撤销公开版八个补丁，八个涉及文件均可精确还原。§11.65 的 135 项回归指本机原版。

**2026-12-21 22:59:00（北京时间）报告及测试记录已上传。** 审核分支第二次提交 8ecb81fa34b35cc45137fc48f13f6f2e1aa8db7f 已经由远端回读核实，含正式报告、交接、里程碑、问题记录和测试结果。截图及工具将在脱敏复核后补齐。

**2026-12-21 23:01:22（北京时间）脱敏截图上传完成。** 审核分支 579a12ca102b3f4ffcd828c2a7297b1b8e08c7d5 已经远端回读，含 1,178 张公开截图及两份公开索引。全部重新编码去元数据，304 张追加遮挡，保留本地原图和原始采集索引。公开 SHA-256 只校验公开副本。
