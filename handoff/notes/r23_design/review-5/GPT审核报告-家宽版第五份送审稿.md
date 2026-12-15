需要改

# 家宽版第五份送审稿 · 四端独立复审

**这版不能作为四端都通过的日用稿。** Quantumult X 的空档不能证明“只剩占位、不直连”，现有自动组也没有依据保证首选恢复后自动换回。FlClash 的 H2 并未修复，300 秒是检查间隔，不是“最长约 5 分钟”，更不满足“跳一下马上按顺序回来”。建议先纠正保证与测试，再决定 H2 结构和 Quantumult X 上线范围。sing-box 可以并行设计，但不能以本稿已过审为前提，也不要进入最终联合验收。

- **已有实证的分流错误**：第四稿两个内核的隔离实验里，台湾还剩可用家宽备用时，轮换曾成功走日本。第五稿 YAML 与第四稿解析结果相同，没有消除该问题的配置变化；不是本轮重跑实测。
- **未证实的风险**：没有证据确认 Quantumult X 1.9.1 确实会因本稿自动直连，也没有证据证明一定不会。没有发现四端新而确定的整份导入失败。用户选的国内直连分组、旧选项和全局模式不等于自动组自行直连；没有上机不宣称导入成功。
- **DNS**：四端沿用标准简易版。Loon、Quantumult X、Stash 对某些未被域名规则接住、为判断 IP 分类而在本机解析的域名，国内 DNS 可以看见；若最终走代理，仍不满足“不把境外连接的域名交国内 DNS”的绝对说法。这是继承的已知取舍，不是本稿新改 DNS，也不是实测发现 Claude DNS 泄漏。
- 本轮没有改仓库、开 PR、推送、运行真实订阅或操作用户现用设备与网络。下文区分“我实际核对 / 前轮实验 / 维护方记录 / 源码或文档推断 / 未验证”。

## 1. 上一次的 D01–D09 逐条复核

证据是 [第四轮《核实与处理》](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/review-4/%E6%A0%B8%E5%AE%9E%E4%B8%8E%E5%A4%84%E7%90%86.md)、[上轮合并报告](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/review-4/GPT%E5%AE%A1%E6%A0%B8%E6%8A%A5%E5%91%8A-%E5%AE%B6%E5%AE%BD%E7%89%88%E7%AC%AC%E5%9B%9B%E4%BB%BD%E9%80%81%E5%AE%A1%E7%A8%BF.md) 与四稿存入的公开脱敏记录。仓库归档的上轮报告 SHA-256 与我已交的合并报告一致。

| 编号 | 结论 | 证据与处置 |
|---|---|---|
| D01 | **归类、13 条链的说明部分修好；H2 没修，且新加时限误述。** | 配置确实说明只有首区展开；后区单节点挂、同区仍有备用，属于正常故障路径。[home.for_mihomo](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/home.py#L640-L674) 的内部注释仍写“先要整个地区挂掉，少见”，漏了首区本来就没有节点。存档两份正式 live 各见 9、11 个成功返回自日本的请求；300 秒上界无据，见 E03。 |
| D02 | **记录纠正，脚本没改，暂缓重跑理由成立。** | 官方核发布间隔，8 回两路都收到 204：3,442 = 3,439 允许结果 + 3 证据不全；按路分开、17 路次：4,704 = 4,700 + 4；全 10 回：8,488 = 5,961 + 7 + 2,520 不符。2,520 是未选上后的默认路径，不能叫“选上后仍错”。FlClashCore 的 4,564 个允许结果中，2,396 到手选，2,168 同区其它节点；不能统称到手选。[记录](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/startup_300_r3_runs.json) 与《核实与处理》对应；下一轮应由脚本按三种分母出数。 |
| D03 | **承认因果过宽；脚本、历史段落仍有边界。** | 5 秒六组共 5,818：到手选 5,494、到同区其它节点 322、失败 2。300 秒原版第 4 回首请求显示地区组不通却到所选节点；探测日志不能当决策瞬间状态。replay 没逐条回执，旧脚本仍把未知算“接受”。《进度》第三轮旧段的肯定句建议加紧邻更正链接。下一轮留高精度、行身份及“无法判定”。 |
| D04 | **承认缺口，必要修正可随重跑。** | [reqtrace](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/reqtrace.py)、[live](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/live.py) 未改。请求／日志／源站三方还没逐条反向核销；live 未把游离日志纳入闸门，失败拨号白名单比相关步骤应允许的范围宽。没有由此发现历史直连，不是证明没有。重跑计划还应补时间容差、完整落盘窗口、错出口但失败的单列。 |
| D05 | **既有结果仍可审，独立汇总未修。** | [原版 race2](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/race2_r3_runs.json)、[派生版 race2](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/race2_flclash_r3_runs.json) 各 7 种 × 8 回；每核各 3 组退出 0，4 组退出 2（证据不足），不是 56 个全证据绿灯。[汇总脚本](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/race2_sum.py) 仍读已有计数，缺项可当 0。应从逐请求重建，核矩阵、内核、配置指纹和缺项。 |
| D06 | **认账，判据没修；可等重跑，不可先过闸。** | 42/42 是脚本判据：C 等看到目标再点，不是冷启动；I 看最终返回；D/E、J2 连中两次就停；H2 明写跨区成功只记不扣。下一轮应区分首传/首次成功、恢复连续窗口、反复错投与证据完整度。 |
| D07 | **迁移文字改准。** | 派生核按名字保留旧选；业务选择组没有同名候选时，[Selector](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/outboundgroup/selector.go#L94-L112) 退到本组第一项。这与隐藏轮换组被旧名字钉住不同。旧“国外默认”仍同名时可以保留，Claude/OpenAI 仍可能沿明确保留的主链去香港。业务层是源码推断，没跑 App 迁移。 |
| D08 | **大部分改好，部分历史与安全边界还需收窄。** | 迁移不再把家宽、蜂窝、星链说成一概“不在轮换里”；严格的本区各档在首区确实直接排着，头部也增补启动例外与派生核。共享目标行保留 v1.19.31、第 9 行补充派生核能理解；日用说明应直说。H2 时长/覆盖回数、内部“少见”及首个地区也可能本来为空，仍需改。 |
| D09 | **主要问题修好，错误出口仍有小尾巴。** | [节点名工具](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/tools/check_node_names.py#L201-L258) 对列表的空项、缺名/空名、非文本名、重名、类型排除都有归类。纯文本空白行明确定义不算节点；非合法订阅整体报错，不是条目静默少算。正常报告有节点名，只供本机看。即时 stdout 异常已经脱敏，尚未在保护内显式 flush；进程退出才发生的写失败不一定留下自定义退出码，参数解析仍在保护前（维护方已记录），见 E07。 |

**D02–D06 可以合并重跑，但不应延后改清判据，更不能提前过闸。** 不管最终是否改 H2，须用“满足使用要求／违反／证据不足”重列，不能以跨区也能通作“通过”。建议在 [处理记录第 3 节](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/review-4/%E6%A0%B8%E5%AE%9E%E4%B8%8E%E5%A4%84%E7%90%86.md#L102-L118) 补上时钟对齐、掉线后反复、日志完整窗口；同内核/配置/测试模式在逐请求及汇总对齐。第 3 轮原始记录保留，在读到旧数字、因果描述的同位置链接更正。前三轮没有新的凭据、DNS 或 App 证据让 X2、C09 改为已解决；C09 仍建议**新建家宽配置条目**，不要在旧简易版原条目换链接。不要替用户清所有老配置。

## 2. 本轮新问题

### E01｜高优先级 · 可能悄悄直连 / 导入结果未确认：Quantumult X 的 40 个“占位 + 筛选”未证明能安全失败

**位置**：[生成器](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/emit_qx.py#L114-L185)、[组变换](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/home.py#L606-L637)、[QX 成品](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/dist/quantumultx/quantumultx-jiakuan.conf)、[《进度》第 5 步](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/%E8%BF%9B%E5%BA%A6.md#L443-L500)。12 个手动层（static）和 28 个档组（available）都是显式本地占位加一条 server-tag-regex；正则主动排除占位名，不能靠正则把它补回来。25 个非筛选自动组有尾部占位，却首先引用这些混写的子组；若子组已被解析成可用直连，上层尾部占位不能拦它。

| 证据 | 已查实 | 不等于 |
|---|---|---|
| [官方频道 #119 教程](https://t.me/s/QuanXNews?after=115)（1.0.10 build 291） | 两句历史原文确实存在：“当筛选结果为空时，走直连”“不可再混搭节点或其余策略组”。另写 available 可以只有一个成员。 | 不能直接套用到今天。 |
| [官方频道 #128 / 1.0.11 build 330](https://t.me/s/QuanXNews?before=137) | 后来确实放宽一部分：static 的正则能混内置 direct、proxy。“一切都不能混”不能作为今日规范。 | 没覆盖本地普通节点、混写其它组、available，没说筛选为零时哪个成员留下。 |
| [1.0.18 频道说明](https://t.me/s/QuanXNews?before=167)；[1.0.25 子策略界面](https://t.me/s/QuanXNews/179)；[配置 API](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample-configuration-api.js#L5-L39) | 1.0.18 的“混搭”是正则合并多个订阅；频道与 API 表明确有嵌套概念、可返回策略到叶节点的路径。 | 不说明 available→static / available→available 解析、子组健康如何向父组传播、缺项如何处理。 |
| [官方固定 sample.conf](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L101-L118)，1.9.0 build 973；[1.9.1 正式发布说明](https://t.me/QuanXNews/463)、[App Store](https://apps.apple.com/us/app/quantumult-x/id1443988620) | 显式组、正则组都各有示例，普通 HTTP 节点有写法。本轮独立获取的 sample.conf SHA-256 与维护方登记相同。当前 App Store 是 1.9.1，2026-12-11 公告没说明上述机制变化。 | 没有 1.9.1 对实际混写、空档／全坏、组默认项或冷启动的保证。未确认现版直连，也未确认不直连。 |

某地区没有蜂窝、星链、家宽，初装无缓存，刷新失败或节点改名，都可能使匹配为零。条件分支有三类：**占位留下**则可失败封闭（前提是客户端确实拨向占位）；**占位被忽略、沿用旧空结果逻辑**则可能在档组或手动层变直连，如果父组也接纳该结果，可能影响普通轮换、Claude、PayPal 或 OpenAI；**仅占位留下、真节点被整体丢掉或组行无效**则可能无法使用。每项都待验，不报告成已发生。空档不是极端场景，简易版已经写过混写也不是通过证据。

**建议**：公开动态稿先标“实验 / 暂不日用”；改掉文件头和 [server_local] 注释的“空了只剩它/失败而不直连”的确定说法。用不带真实订阅的独立配置验：空档、初装无缓存、更新失败、全坏、显式候选是否留住、父子组是否实际可用及具体出站。看策略列表或网站打不开都不足；必须有正向出口、故障入口和直连侧的可核对证据。第 5 节给出能绕开混写的本机私密替代。

### E02｜确定的能力差异 · Quantumult X 五分钟和手选恢复不能等价实现

[官方样例](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L101-L118) 的 available 按候选顺序取首个可用；有流量、且当前结果不可用时，并行检查；闲置不测。没有此类型的 check-interval 写法。它**没有保证备用仍健康时会主动重测已恢复的手选**。文件头的“手动测一次才会换回来”也太强：样例只明说手动更新**节点状态**，没有像 benchmark 一样写明更新策略结果。建议 [生成头](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/home.py#L473-L542)、[进度真机步骤](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/%E8%BF%9B%E5%BA%A6.md#L443-L500) 改为“可手测刷新状态，是否改变现有选择待测”。新配置中 static 在没有历史选择时先取谁、刚触发时是否会先试占位，无公开保证；静态顺序正确不等同五个国内直连默认已经在 QX 验证。

其它类型并不等价：static 手动，round-robin 轮换，dest-hash 按目的地址，ssid 按网络，url-latency-benchmark 虽有间隔却按延迟而非按手选/档位/地区优先。官方样例注释只列三种正则类型、示例却也列其它两种；本项目“只写一个同名正则键”可以当保守格式，别称官方已说明的解析上限。

### E03｜已实证的错投 + 说明/检查错 · FlClash 的 300 秒不是恢复上限

**依据**：[原版 fallback](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/fallback.go#L105-L124)、[派生 fallback](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/outboundgroup/fallback.go#L105-L124) 按本层直接候选的测速状态找首选；[状态存储](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/adapter.go#L46-L65) 按测速 URL 记。父层看的是“台湾·故障转移”这个候选的缓存，不是逐层重扫台湾叶节点。显式成员有自己的测速来源，[parser](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/parser.go#L132-L185)；[两核的定时例程](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/provider/healthcheck.go#L44-L199)、[派生版本](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/provider/healthcheck.go#L44-L211) 没有父／子相互等待，且有 lazy、并发上限、探测超时。父层可能先测、碰到子层还指向失效候选，于是下一轮仍失败；即便下一轮成功也要完成探测才更新，有请求不等于 300 秒内肯定回来。跨区已成功不会自动触发“该回台湾了”；共享同一对象和测速 URL 的另一次成功测试、故障事件或主动测速可能提前刷新，但不能承诺。对已建立连接也不能承诺无缝换线。

**前轮实测范围**：[原版正式](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/report_run10.json)、[派生版正式](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/report_flclash_run5.json) 末次保存样本分别 9、11 个成功去日本的请求，4.7 / 5.1 秒是从局部故障动作到首个后来命中台湾家宽的请求**开始**，不是端到端上界。[另有原版阶段样本](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/live_run10_second_H2.json) 先 502 再多次走日本，不能仅记最佳那次。记录称两个核各 4 次，但公开内容不能逐条复审全部 8 次；300 秒历史启动试验不是发布间隔 H2。

**改法**：[成品及生成头](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/home.py#L473-L542)、[头部文字测试](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/tests/test_home.py#L617-L631)、[《进度》](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/%E8%BF%9B%E5%BA%A6.md#L506-L529) 同步改为“持续使用中，通常要等待下一次**成功**发现本层候选可用，可能短于也可能超过一个间隔；300 秒未实测，无已证实上限”。[for_mihomo](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/home.py#L640-L674) 去掉旧极端措辞、包含首区原本无节点的正常情况。只写说明是你给过的有条件选择，眼下条件未满足，不应推定为已接受这种偏差。第 5 节给配置取舍，不替你选。



### E04｜测试或检查写错 · QX 静态检查只能证明配置声明，个别格式合同还没校全

[check_home_qx](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/verify.py#L1240-L1321) 值得保留：组类型、声明顺序、组名、写明成员、正则、危险内置策略的图、尾部占位、与简易版差异都检查。9 项 [QX 单测](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/tests/test_home.py#L797-L996) 的地区轮换与核心业务期望有人工独立断言；但正则基础词表仍从当前模型取，不能证明模型本身满足真实节点命名。存在三个可明确补的静态缺口：

1. **占位的“正好七行”**：本地节点先按 tag 写字典，[check_home_qx 1254–1267](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/verify.py#L1254-L1267) 看去重后的键顺序及最后一条，每 tag 多行并不会变成多个键。通用 [check_qx](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/verify.py#L668-L699) 也仅将本地 tag 合进已知引用集合，没查本地重名。当前成品确实七行不同名；修的是防回归：先按原始行数和 tag 唯一性核对，再核内容。公开产物标签和订阅同名冲突是另一个运行时问题，不能用这项通过解决。
2. **发布前检查不等于实际订阅可用**：只验证 [server_remote] 不是空段，不能知道路径是否正确、是否启用、解析后有没有候选；合写组也没有办法从这条推断 App 行为。应将“配置中有有效声明”“订阅取得并解析”“零节点并安全失败”分列；可在正常版本检查中拒绝格式不合法、完全禁用或重复标签的资源行，同时保留公开占位解析无实际订阅这一预期。
3. **漂移与能力分开**：[build.py --check](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/build.py#L345-L368) 比较预期与磁盘内容并提前返回，不单独运行写盘结构检查；已知 15 个坏样本测试的循环只要收到某个问题即过，并不总要求检测到对应字段。建议每项确认目标错误类别及唯一变更，专门补重复 tag、坏策略行以清晰脱敏方式失败、意外失效的订阅等；把模拟器 .qx_route 写成“**规则命中哪个策略名**”，并把“组最终出口/平台行为”另立验收流程。它的 [源码](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/tests/emulate.py#L489-L517) 读了 policies，但选路函数不使用该图，不解析候选优先级、缓存、默认、连接探测或 DNS 出站。

### E05｜文档不符 / 条件性安全风险 · Stash 的兼容头不能把 3.6 / 4.3 当作家宽策略保证

[Stash 成品头](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/dist/stash/stash-jiakuan.yaml#L1-L9) 沿用统一目标的 iOS 3.6 / macOS 4.3，这是旧 DNS 字段的适用范围，不覆盖家宽组依赖的过滤。当前 [官方组文档](https://stash.wiki/proxy-protocols/proxy-groups) 把“排除协议类型”标为 5.1+，且仍标注 Beta；通用协议名匹配不直接证明 `Direct` 在所有平台/订阅格式上的识别名。历史旧版忽略该键、另有非真实节点进入池的可能，应作为安全边界，不要宣称已验排除。**新查到**：[美区 App Store 5.1.0](https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349) 的开发者记录明说修过 GLOBAL 所选策略不可用时意外直连的问题。这是官方证实的**旧版全局模式行为**，不是证实第五稿在规则模式直连，也没有依据断定场景仅限某个老小版本。建议家宽说明分写最低 DNS 字段与要验证的 5.1+ 策略能力，以使用者设备版本记录规则模式和 GLOBAL 的不同，不能用 5.1.0 的更新说明替代自己的安全验收。无需要求用户现在升级或改模式。

### E06｜发布检查可靠性 · 新增的 FlClashCore 检查应该有清晰的“未执行 / 失败 / 通过”

**已经对的部分。** [发布资产 API](https://api.github.com/repos/concord-net/FlClash/releases/tags/v0.9.5) 的官方 Linux amd64 deb 摘要与仓库登记的 `360fee8e…3ffd8` 一致。内核 `000446f7…81fd5` 在 [setup_env](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/setup_env.sh#L166-L185) 与 [flcore.py](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/flcore.py#L29-L41) 两处相同，驱动启动前还重新校验。我没有下载 deb 或提取内核，不把登记的第二个摘要称为本轮从二进制复算。`dpkg-deb -x` 只解包，不安装。 [core_checks.py read](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/notes/r23_design/flclash_live/core_checks.py#L105-L137) 读取公开配置：收到成功、没见默认回退、关键组和占位都在、总组数和规则数相同才过；不做 App/TUN 系统代理、真实订阅、选路和 DNS。维护方记录这稿 81/81、2,114/2,114（含 GLOBAL 的 81 组）、0.6 秒退出 0，原始第五稿读回日志没进仓库，这些是维护方记录，不是我独立重跑。

**应补的边角（不改用户决定）**：

- [setup_env L169–184](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/setup_env.sh#L166-L185) 在检查是否有 dpkg-deb 之前先下载 deb；下载失败／校验不符会因 `set -e` 使**整个环境准备**提前退出，无机会走“这项不能做，其余继续”的分支。没有解包工具时应先判定并跳过 FlClash 专项；另把供应不可用、已取得但校验不符分开，后者不能使用任何包或降级为通过。在可用时再检查/解包建立可重复的结果。
- [release 第 8 步](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/handoff/release/README.md#L24-L31) 给的是手工检查指令，命令末尾 `echo $?` 展示前面的真实码，但顺序命令整体可能返回 `echo` 的成功；不要当 CI 的自动闸门。脚本 `unshare -n` 本身不可用/无权限时实际可能返回 1 或抛错，和“已进入隔离、探测失败后主动返回 2”不同；README 应分别处理，均不可报绿。明确已准备地理数据（脚本会从 `GEODATA_DIR` 复制可用项）与新隔离目录怎么选；不要接受上次同名目录已存在而沿用旧日志。建议记录非零返回和失败阶段、有效配置的 SHA-256、内核 SHA-256，区分无法执行、检查不通过、检查通过。适当增加回读全组名字/类型可防证据不足，仍不要把回读当 App 安全验收。
- 工作里没有执行 setup 全套或核心网络命名空间测试。`bash -n handoff/setup_env.sh` 只证明脚本语法通。

### E07｜建议 / 少见行为 · 节点名工具和公开记录的精确边界

[工具 main](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/tools/check_node_names.py#L201-L258) 在本轮两条写 stdout 分支使用脱敏捕获，覆写报告文件也捕获；[safe_reason](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/generator/nodes.py#L1416-L1441) 对 YAML 取行列而不打印输入原句。仍有两处说明要收窄：命令行未知参数报错可能重显用户自己传入的参数；缓冲输出未显式 flush，写入失败可以在退出阶段才发生。建议入口仅接受本地文件或 stdin、不接受链接值，帮助直接提示别在参数放凭据；将必要的 flush 放到 try 并测试脱敏退出，决不把正常完整报告当可往外发的材料。没有观察到本轮实际泄露。类型按白名单排除后的节点名仍可能含敏感字样，正常报告保留是工具用途，不是日志能分享的授权。

另两处小的文档契约失配：[source/home.yaml](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/source/home.yaml#L27-L46) 写档组“只有 Stash 用”，这稿 QX 也用且不可隐藏；QX 总框架把 107 份声明当“组都能看到”，缺真机/UI 依据。应写“生成 107 个声明，目标可见；App 实际显示待验”。这些本身不构成自动直连。

## 3. 四端总体复核：按 A–K 对照

### A/B/C：策略、空档 / 全挂、优先级

- 声明契约：重核 42 个业务组，默认项规则、地区顺序、12 套手动/家宽范围、13 条轮换声明均符合源设计。QX 是 107 个策略（54 static / 53 available；42 业务 + 12 手动 + 28 档 + 25 自动）、7 个本地占位，40 条正则。其 [filter_local] 999 条，和简易版的差异是 19 条 Copilot 的目标改成“其他 AI”；[general]、[dns]、广告远程规则等与简易版一致。Apple AI、Bilibili 港澳台、Apple、Apple Music/TV、Apple Push 的第一项确为国内直连。Claude/PayPal 正常家宽入口只留相应地区；OpenAI 正常入口是无港链。用户**手动选“国外默认”及持有旧同名选择**是独立例外，不能承诺 Claude/OpenAI 的任何用户选法都绝对不轮香港。
- **Loon** 的正式 [策略组文档](https://nsloon.app/docs/Policy/policygroup/) 明示可嵌套、fallback 按优先顺序；[节点筛选](https://nsloon.app/docs/Node/nodefilter/) 支持定义标签和按名筛选。39 条已写过滤、地区/档按顺序写平，最后显式占位。空档能否正确展开、候补仍在时恢复、长正则是否全部生效和所有源失效后偏好均未验 App。没再找到第五稿相对第四稿的新行为。文件只改版本行。
- **Stash** 的 [组文档](https://stash.wiki/proxy-protocols/proxy-groups) 明示默认的组装顺序是显式成员在先、再拉取其它来源，最后排除；宽筛手动层可导致从占位开始而不是普通档。故障转移和跨地区链声明都按档组排序，但每档仍是一个小组，不是叶节点全展开。如果同区普通档在瞬间被看作坏、有家宽档时可能先用更贵档；如果剩余同区档也未被父组视为健康，不能断言绝不会跨区。后者为推断，不声称现场已发生。自动组没有显式 DIRECT 不是旧内核能过滤未知直连型订阅条目的证据。文件只改版本行。
- **FlClash** 第五稿与第四稿 YAML 对象全部相等，无新结构修复。筛选型组设 `empty-fallback: REJECT` 和类型排除；这是“筛空”的处置。所有候选健康判死**组仍非空**时，[fallback 源码](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/fallback.go#L105-L124) 退到第一个候选，不保证完全不发拨号；看最终规则/叶成员而非把它和空组混称。内置 COMPATIBLE 本身是 [直连语义](https://wiki.metacubex.one/en/config/proxies/built-in/)，不能作为安全占位。温态后区问题 H2、启动健康开窗、老选择表三件事分开测试。
- **Quantumult X** “地域、家宽、轮换最后占位”“不自动直连”“新导入默认系列”皆要结合 E01–E02。官方 [样例](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L101-L118) 的显式本地 HTTP 候选格式支持项目写法，但没有承诺占位地址不会被代理例外或组解析处理成其他方式。剩余候选类型及订阅是否能由 QX 正常解析（特别是只有 Clash 格式、需要转换时）不是有 opt-parser 标记就能保证；只接受经过核对的类型。业务自动图不允许直接通向 direct/reject，但不是 App 层永不走直连的证明。

### D/E：测速、DNS、IPv6 与 UDP

- **测速**：Loon 的 fallback 写 300 秒并按自身文档适用；Stash fallback 写 300 + lazy，手动选择组 3600 是显示/检查配置，不是改成自动切换；FlClash 两一级来源分别有 300，保持 lazy 与 max-failed-times: 3。QX available 没按时测速参数，属于已说明但尚未等价满足固定要求的差异。各端测速地址成功不是业务连接成功，也不是可用直到下一轮的保证。
- **DNS**：[DNS 决策表](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/docs/03-DNS%E5%86%B3%E7%AD%96%E8%A1%A8.md) 与 [已知限制](https://github.com/ixxooxo-alt/proxy/blob/e676269c49426ffa3f9207b57baf355c2f91c03d/docs/06-%E5%B7%B2%E7%9F%A5%E9%99%90%E5%88%B6%E4%B8%8E%E5%BE%85%E5%86%B3%E4%BA%8B%E9%A1%B9.md) 的标准版取舍仍在。设备上没有命中的普通域名如走 GEOIP/IP 规则，Loon/QX/Stash 可以先问国内 DNS；若结果是国内 IP 甚至可能是规则按国内直连，这不是自动候选在故障时退 DIRECT。FlClash 标准版依靠既有 fake-IP/按规则的境外 DNS；境外 DNS 走自己的组不等于和业务线路总同区。没有做设备抓取、节点协议 (TCP/UDP) 的出站观察、浏览器安全 DNS、系统 TUN 或 DNS 路由检查，不能宣称全链无泄漏。保持简易规则与 DNS 和绝对不经国内 DNS 两者有冲突，照实标，不替你选严格版。
- **Claude 相关**：静态可见 claude.ai、anthropic.com 和 paypal.com 的专属组未被改走。本稿 QX 无 no-resolve 风格的逐条开关，未在域名层命中而落到专属 IP/GeoIP 的连接可能触发本机 DNS；这与对某个已命中域名分流的 Claude 请求真实泄漏证据不同。QX [官方的 UDP 兜底](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L32-L44) 明示不支持 UDP 的已选节点时用设置，当前为 reject；但这不是“Claude 所有 UDP 一律挡掉”。FlClash 的 Claude UDP 显式规则与末尾 MATCH 兜底还在，Loon/其余端不能用同一结论一锅端。QX no-ipv6 主要涉 DNS 应答与现有路径，不是系统整个 IPv6/UDP 栈关闭。新 DNS 证据喂给下一轮用外部可观察请求，不能以节点结果或连接成功代替。
- **国内快**：没有真机延时或同网络基线，不能保证快慢；本稿未改变前三端 DNS、直连路由或规则样式，QX 和其简易版也一致，可据此说“没有增加已知分流/DNS 开销”，不是 App 导入或实际瞬时性能结论。

### F/G/H/I/J/K：验证、实验、兼容与记录

- 写盘前图验证与前一简易版对照保留价值，但和本地模拟器不是独立的 QX 运行证明，见 E04。旧脚本 15 项指纹不变。本轮没有为所有客户端另做全量或变异，不把两份维护日志合并成一次绿灯。
- [第九稿比较](https://github.com/ixxooxo-alt/proxy/compare/91a0a77b120b77dabaadeb3f374486e4a9336653...e676269c49426ffa3f9207b57baf355c2f91c03d)：25 个旧非清单公开产物逐字节没变，总计现 30 项（25 旧 + 4 家宽 + 1 manifest）。共享 emit_qx 的旧模式代码分支保持、旧 QX 公开版本完全不变；用公开模型和虚构资源输入做的额外内存对照见验证节。私密家宽版只额外生成 QX 文件，不会在线把供应商节点先分档成显式清单；用户本机额外规则、真订阅内容及日志均未读、未验。
- **体量**：QX 641,715 字节（约 626.67 KiB），40 条正则各 12,020–15,910 UTF-8 字节，最长策略行 16,035 字节；Loon 762,726，Stash 658,008，FlClash 1,738,434。16,000 是仓库的**正则治理值**，不是客户端公布的单行上限；也不要将“最长行稍超 16KB”误报确定导入失败。没有查到 QX 官方配置大小、单行、正则长度、组数量硬限制；40 条在现有 Linux ICU 76 都编译，84 个虚构节点名共 3,360 次匹配结果与 Python 一致，不能外推 App 自身解析和性能。新装 QX 也应核实特殊组名及全成员。相同注意事项对 Loon 长筛选适用。官方 App Store 的安装包大小不是配置上限。
- **版本分开写**：Loon 当前美区 App Store 3.5.4，项目基线 3.5.2 (996)+ 的 DNS/语法；Stash 当前美区 5.1.0，基线写 3.6 / 4.3 是 DNS 字段而非家宽策略支持；Quantumult X 当前 1.9.1，项目头写“1.x”太宽、作为正式家宽目标至少应注明需针对所用版本验；原版 mihomo 官方最新稳定 v1.19.35，本稿核对和历史实验用 v1.19.31；FlClash 官方当前稳定 v0.9.6，但本稿发行检查固定 v0.9.5，submodule 派生核固定 fea29264f541cba170bb8b7dda84697aa1dbcc3b。新旧参数不能互相冒充支持，派生特性不自动传给原版核。这些是公开版本查询，不是用户真机的安装状态。[Loon](https://apps.apple.com/us/app/loon/id1373567447) · [Stash](https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349) · [Quantumult X](https://apps.apple.com/us/app/quantumult-x/id1443988620) · [mihomo](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.35) · [FlClash](https://github.com/concord-net/FlClash/releases/tag/v0.9.6)。
- **文档**：按照范围，docs/11、家宽独立送审说明、真机流程未写，docs/00 未补用户原话；先不对 docs/00 做任何更动。第四轮所报错误已在第 4 节正式记下，仍建议读旧段落时就近标出更正、把时长起止和证据覆盖写齐。正式发布时加一页对照：规则/模拟器、固定内核读入、双核隔离故障、各 App 真机，分别列绿、红、没做的情况和失败时的回退方式。



## 4. 极端场景与正常故障分开看

| 情形 | 多常见 / 后果 | 是否主张这轮改结构 |
|---|---|---|
| QX 缺某档、更新失败、初装还无缓存 | **正常**。有些机场一个地区没有家宽、蜂窝或星链。可能只剩占位、缺候选、掉线，或者取决于 App 行为悄悄直连。后者后果严重且肉眼难察觉。 | 不当极端豁免。先取消安全保证、隔离验证；没有证据前不作公开日用版。 |
| FlClash 后区仍有备用，却先到第三地区 | **正常**：首区挂了或订阅本来为空。实际影响受服务地区限制、IP 变化；已观测错区，不是直连发现。 | 只写说明的条件不满足，结构选项由你决定。 |
| 新配置启动健康未完成、旧条目换链接 | 工具装载的正常阶段，换同名条目才有特定旧选择挂错组的风险；可能几秒到超过一次检查、走同区别的档或掉线。 | 按你已有决定写说明、建议新建不覆写、上机独立验证，不自动改组名。 |
| 单机场把真实直连类项目塞入订阅、标签恰好冒充另一地区/占位/组名 | 普通已知机场不常见，订阅格式或第三方转换器变动时比多订阅同名更值得注意。FlClash 排除已知类型；Stash 受版本和类型名影响；QX、Loon 不能凭名字证明真实代理。**悄悄直连/出口冒名**时后果严重，不建议信任未知订阅来源。 | 记录，针对单源做脱敏验收；不要自动引入多源去重或公开真实订阅。 |
| 多订阅同名、刻意混用全局模式/App 覆写、设备已有监听让占位真实可连 | 多订阅同名对你单源是极端；设备覆写/全局模式需另行设置；占位被同名合法代理覆盖或本机监听也不常见。可能改变候选/直连、防护或 DNS，和报告的规则模式不是同一条件。 | 不为极端加大体积。标注可能的隐蔽后果及平台适用范围；不接触用户现用配置。 |
| 非典型名称、真实落地和标签不符；节点工具参数错误/共享正常报告 | 命名不符会发生但无法仅由词表识别；恶劣标签、用户误把工具输出公开是少见。节点名/参数可能有敏感字样。 | 只对入口作说明与脱敏改进；不把标签审计当 IP 地理真实性或泄露证明。 |
| 正常未命中域名规则后为 GEOIP 走国内 DNS | 这不是极端，标准版规则下会遇到，最终即便走国外出口也可能让国内 DNS 看见。 | 继承的速度/隐私取舍，由你决定是否改变；这轮不擅改规则和 DNS，不新出严格家宽版。 |

## 5. 回答第六节：能落地的办法与代价

### 5.1 H2：没有一个参数能解决；A′ 比 A 小，仍要两核验

**只调 `interval`、`max-failed-times`、`lazy`、`empty-fallback` 不行。** 前两者改变什么时候发起检查，不把父层不健康的子组展开。成功走日本也不会因为这个成功增加拨号失败计数。[组错误触发逻辑](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/groupbase.go#L263-L325) 还区分拒绝连接和需要累加的错误，并发共用检查与慢子组依旧存在。关闭 lazy、改回 8 分钟、删占位都不做。派生核特有的 `use-position` 可以挪动一个 provider 的整体位置，[源码](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/outboundgroup/patch.go#L8-L58)；不是原版的相同接口，不能令同一订阅自动按七个地区插入分段，不能作为通用 H2 修复。

| 候选 | 写法、体量 | 能解决和不能解决什么 |
|---|---|---|
| 当前只作说明 | YAML 不改；纠正“最长 5 分钟”，明确某些波动先到后区。 | 目前没有“马上回来”的保证；条件不成立，不能当成你已接受跨区。 |
| A：第四轮的完整展开 | 每条链内依次放各“X·故障转移”与其严格四档叶节点，再到后区；不动订阅、DNS、占位、300 秒、lazy、业务组。第五稿按同基线推算约 6.41 MB。维护方的上一次电脑实测以另一个加载样本为基线：约 1.74→6.37 MB，就绪 0.61–0.66→1.36–1.44 秒，RSS 98–100→140–141 MB，原版核、140 个假节点、各三次。 | 减少因为只看地区组快照而整区跳过的结构缺口，不保证缓存同时正确。维护方只量加载，没有量断线、FlClash 派生核或手机。 |
| **A′：更小的公开配置候选** | 保留 7 条主链各自的完整展开，使用每条主链的 YAML 锚点；6 条无港链沿用相同起点主链的筛选字符串，显式列表**不含香港地区组**，再用一个共用的香港**严格**排除式删掉香港叶节点。仍是 13 条相同命名的链，不改订阅、DNS、占位、地区池或时间。 | 调的是成员顺序，不依赖降低检查间隔。两固定核 [原版](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/groupbase.go#L169-L210)、[派生](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/outboundgroup/groupbase.go#L173-L213) 初步按多段重排后再按 exclude-filter 删除，删掉香港不会打乱其余地区相对顺序。必须长期保持严格地区互斥，排除式不能匹配 6 条链任何应保留的显式成员；未来词表/本机覆盖有变化时需重验。 |
| B：第四轮的小文件备选 | 提前让唯一的订阅 provider 按档整体排序，然后各链按地区用严格规则；旧估算 ~2.90 MB。 | 会改变订阅同名和顺序合同，特别是“境外DNS”的首项/同延迟顺序，且不能推广到多源。未证实与现用简易 DNS 行为完全等同。不建议为了文件更小选它；没有得到你的授权也不应改。 |

**A′ 的新证据**：只在内存生成/解析，不写配置。按这一稿基线，A 6,407,906 B、A′ 4,420,619 B，少 1,987,287 B（约 **31%**）；13 条链之外的 YAML 对象值相同，13 条内仅筛选和无港排除变化。此处排除的是业务候选，不代表共用订阅的健康检查不再探测该资源里的香港节点。独立抽样一组是 126 个虚构名、9 种样本布置 × 13 链，117/117 候选排序与 A 相同；另一组 3,261 个样本名称、5 种布置 × 6 条无港链，30/30 同序。**仅证明文本体量和排序模型**。两核仍分别为每组编译正则，6 条无港还先处理香港再排除；不能承诺手机速度／内存会按 31% 下降，订阅刷新开销可能反而升。尚未找到只改轮换组同时又能验证明显减小运行内存与耗时的简洁方案。若你的首要偏好是减少错区并保持现有订阅与 DNS，我优先送 A′ 给维护方做小样对照（不是上线），同时量 A 的实际基线；若 A′ 不满足无港和性能门槛，不能因为小就采用。

**最小验收（之后再由获准环境执行）**：

1. 两个固定内核，脱敏/隔离假出口；先确认近期有流量、首区全不可用**及**本来为空两种场景。第二地区先实际走手选，再让它坏、保留该地区家宽正常，日本也保持正常。完整记录新请求；任一已关联的业务请求成功去了日本就标**错区**，不能被“最后回台湾”“全程能通”洗成绿。502/超时独立列，不把缺日志叫正确。首个区/后区、无港各至少覆盖两个起点，同时按档看普通到家宽/蜂窝的预期。
2. 真让第二地区**全部**不可用才允许按顺序到下一地区；所有地区都失效时不得落本机直连；自己手动选“国内直连”做独立正对照（不是自动回退）。订阅更新前后都回读候选和首选，核 no-HK 和现有 DNS 池顺序，不只数成员。手选恢复用新连接与旧连接分开看。
3. 用 5 秒先查设计，再以发布 300 秒、lazy 保持、持续使用/闲置唤醒分开，做覆盖不同断线相位的观察；记录故障动作、首个实际走本区、最后一次错区、完整连续窗口，不预写硬时限。如果坚持“短暂允许跨区后马上回”，上机前请定可接受的秒数，和“同区还有备用时一单都不跨”分开打分。记录所有结果，不只选好的几轮。公开资产导入、RSS/重筛、App 行为另计。

### 5.2 Quantumult X 空档：能绕开混写的是本机私密静态候选，不是公开动态订阅保证

**最窄可落地方案**：在用户本机、隔离且明确授权的流程里，将同一批已核对格式的节点快照转换为显式成员列表，空档只保留显式占位；不在这些组同时写 server-tag-regex。保持既有组名、档位顺序和占位；必要时订阅更新就重新生成，若订阅取不到、重名/条目不支持，保持失败封闭，别指向一个可能不存在的普通节点，更不要补 direct。显式 `static` / `available` 成员写法来自 [官方样例](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L101-L118)，available 一项历史依据见 [#119](https://t.me/s/QuanXNews?after=115)；做法绕过“筛选结果为零、占位被该机制忽略”这个未知，不等同于已经知晓全坏/嵌套/App 缺项语义。

公开配置不知道订阅内容，不能预删空档。一条正则把本地占位名字也纳入的方案尚无法证实 QX 会把本地节点纳入扫描范围；放到远程订阅的话，远程资源本身失效时仍可能筛空。因此没有找到能凭目前公开文档把实时公开方案称作“空档确定失败封闭”的写法。私密静态方案的成本是每次更新需再生成、不能仅热更新远程节点后期待静态名单一致，也要彻底保留本机，不把任何真实地址写进公共产物或共享日志。日用前须覆盖首次没缓存、正常有节点、部分空档、整区全空和选中后全挂。不同出口必须有真实可观测结果（专用假节点和无凭据的观察目标），别仅看策略名称。

### 5.3 Quantumult X 恢复换回：没有官方原生纯配置等价解

不能把 latency benchmark 当主备固定优先。官方 [配置 API](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample-configuration-api.js#L5-L39) 可以测速指定标签、读取选择链；能写的只有 static 和内置 proxy，不能直接替这份 available 重选。另设计一层本地任务、另存用户真实手选意图、按档与地区控制 static，**理论上**有机会实现策略，但调度、休眠、同名更新、连接中断、错误/重启后的安全失败都要重验。官方还注明关闭平滑切换机制时改策略可能中断活跃连接。改的是整个控制架构、不保留当前内核语义，不当作小修，也不擅加脚本或更改你现有偏好。暂时最诚实是明确 QX 的策略限制，或把这端留在非日用范围直至你另作决定。

## 6. 第七节待你决定的事（不擅改）

- **H2**：现在不能承诺“马上恢复”。发布区间恢复时间没测；源码不支持 300 秒硬上界。A′ 有静态支持与清楚的体积优势，A 有历史单核加载代价，均未做实际 H2 发布值验收。只等你确认到底接受文件变大做试验、还是接受恢复时间未保证，不推定你选过后者。
- **QX**：旧原文已查实、继承到 1.9.1 未查实。不能拿 99 项短测判断手机既定出站。公开动态与本机静态两种预期不同，不改订阅和档位、也不要求你现在上机。应先把“只测、不称正式”标清。
- **固定事项不改**：5 分钟和 lazy、占位、回国节点暂不管、X2 仅说明、X3 只报行列与错误种类、C09 仅说明、家宽不出严格版、启动只写说明、发布前加读入检查；合法手动国内直连、OpenAI 无港路径、Claude 的明确例外、PayPal 美国家宽维持。不能把这轮发现转成用户没有批准的动作。

## 7. 版本与独立验证记录

- 2026-12-15 UTC，Dot 云端 Linux x86_64，Git 2.56.1、Python 3.12.16、PyYAML 6.0.3。保留原主审核员，两个独立的只读核证分别做 QX 官方与 H2 源码/精简量测；本报告综合后复核。模型的实际推理档、速度和 Ultra 无可验证的运行证据；不把请求的标签当已配置。未使用用户 Windows。
- 公共分支 `claude/r23-residential-groups`，`git ls-remote` 和 [固定 HEAD](https://github.com/ixxooxo-alt/proxy/commit/e676269c49426ffa3f9207b57baf355c2f91c03d) = `e676269c49426ffa3f9207b57baf355c2f91c03d`；[代码基准](https://github.com/ixxooxo-alt/proxy/commit/ae758f05f92a75629a8df04b49fccb6f9d724241) = `ae758f05f92a75629a8df04b49fccb6f9d724241`。两者只差 535 行本稿提示词，Library 正文和 GitHub 文件 53,641 字节逐字相同。`code_state.sh` = `e1c3a4f72c663b107867455c4d9fd29a3f16dac2473fe367667d43be36bda92b`。公开产物最新家宽 `2026.12.15-2`，统一源与简易 `2026.12.13-3`，生成器 `1.24.0`。15/15 脚本指纹和 [对第四稿比较](https://github.com/ixxooxo-alt/proxy/compare/8e17cc24b75dad00022258b49f86ed8e19808adb...e676269c49426ffa3f9207b57baf355c2f91c03d) 均一致于声明；Loon、Stash 只改版本行，FlClash YAML 解析值完全一样。
- 四文件 SHA-256/字节对得上：Loon `df7c0aa7062e10eb7c1fd8f3140a8c0ce0d018826e871ef4c95858a5812a7b99` / 762,726；Stash `a78a2e44017ae5916efffc337eead1931233a737ff1edaac676c8da865d865f5` / 658,008；FlClash `049b8aeca440fe0ef157d6fa93aa01dd87b158e68a6ff85270088576d5dda3ed` / 1,738,434；QX `6378ac3df80ad701e832afb7e317d56c6cbb401ee284847bfe8138cd5801760e` / 641,715。QX 官方样例 `a997b44f545cfb6f15a20ab93176bff5792f28c17215c6f72f3c188b6975da71`。
- **实际运行（新克隆，只有公开稿）**：`bash handoff/release/code_state.sh`、`sha256sum`、`git diff`、`python3 build.py --check`（“产物与统一源一致（含 manifest.json）。”，0）、`python3 tools/check_node_names.py --help`、`bash -n handoff/setup_env.sh`（0）；在 tests 目录运行 `python3 -m unittest test_home test_strict`，**99/99，191.848 秒，0**。首次受默认只读环境阻止，9 个需要临时目录的测试报环境错误；在隔离副本允许写测试临时文件后全 99 通过，不是修改项目代码让它过。`python3 handoff/notes/r23_design/review-1/repro_r1.py`（原三端样本无误报，23 个旧内存用例均被检出，最后两项 []，0）。另做四端公开成品结构对照及 QX ICU 样本、内存 A/A′ 对照、旧结果抽查；不对真实节点发请求。
- **额外基线**：取第四稿 emit_qx.py 与第五稿 emit_qx.py，使用同一公开模型，四种非家宽组合 × 无显式订阅／1 条／2 条虚构 `.invalid` 订阅，12/12 文本相同；第五稿家宽在 1 条、2 条虚构资源下直接渲染，结构及同端简易对照都 0 项问题。不联网、不写订阅文件。这些仅比较输出/结构，不是带真实机场、受用户本地额外词表影响或 App 处理后的文件。
- **没有运行**：全部测试、全套变异、版本对比总工具、打包验包、setup 下载、官方核或 FlClashCore 新故障、x2、任何 App/真机、真实速度和 DNS 观察。三个早稿已知失败没有在这轮另重跑。没有读 dist/private、source/local.yaml 的实际内容；没有私密订阅、凭据、具体机器目录或服务器出站信息进入报告。Git 工作树复核干净。

