需要改

# 家宽版第六份送审稿 · 最后一轮四端独立复审

**按你第十节的门槛，本轮有一项阻塞③：Loon／Stash 沿用标准简易版 DNS，未匹配域名规则、最终走国外出口的连接，仍会先把域名交给国内 DNS 来判断 IP。** 这是正常可触发的**旧取舍**，不是 A′ 引入的回归，也不是实测发现 Claude 泄漏。你已决定不另做严格家宽版，我不替你改。若你明确接受这个例外，Loon、Stash、FlClash 三端目前没有另发现符合本轮定义的确定阻塞，可以继续联合检查；仍不能跳过真机验收。

**FlClash 的 A′ 可以保留。** 四端固定产物已核对；A′ 的地区、档位、无港顺序都对。在维护方保存的两核各五回、5 秒检查间隔的虚构节点故障样本中，未见 H2 跨区成功。派生核有三回首请求 502，不是无缝；300 秒、其它故障、FlClash App 和手机未验证。最新 FlClash 0.9.6 已换核心，不能套用 0.9.5 的实测。

**Quantumult X：按明确禁日用的实验稿计，不阻塞其余三端；按日用计，先不放行。** 查不到 1.9.1 空档和组套组能安全失败的证据。不能宣称它实际发生了②悄悄直连，也不能把没有找到报告当成安全。你可以决定保留实验稿、采用其它写法或暂不出；三种方向见第 4 节。

## 1. 上一轮 E01–E07 逐条复审

对照 [第五轮报告原文](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/review-5/GPT%E5%AE%A1%E6%A0%B8%E6%8A%A5%E5%91%8A-%E5%AE%B6%E5%AE%BD%E7%89%88%E7%AC%AC%E4%BA%94%E4%BB%BD%E9%80%81%E5%AE%A1%E7%A8%BF.md)、[《核实与处理》](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/review-5/%E6%A0%B8%E5%AE%9E%E4%B8%8E%E5%A4%84%E7%90%86.md)。归档文件 50,263 字节，与上一轮已交出的稿件 SHA-256 相同。以下“阻塞”仅按本轮定义；不必为措辞、补测和罕见情况先开新一轮整稿。

| 编号 | 本轮状态 | 事实与剩余 |
|---|---|---|
| E01 | **不阻塞（仅实验）· 说明改好，能力未解决** | 公开稿有明确“确认以前请不要日常使用”，18 处相关说明、占位解释和真机清单已收窄；去掉注释和第五稿逐行相同。仍是 12 个手动 + 28 个档混写，尾部占位挡不住子组可能解析成直连。最新官方与社区证据见 §4；日用不能放行。 |
| E02 | **不阻塞（仅实验）· 说明改好** | 正确改为“手测刷新节点状态，是否令策略恢复没写”。现有 available 不能保证定时五分钟复测和优先节点恢复后自动换回，没找到等价原生写法。不能把“没有官方保证”说成已测得在所有 App 环境永远不回。 |
| E03 | **不阻塞 · 旧结构问题已处理；个别措辞再收窄** | 已删除 H2“最长约 5 分钟”，首区原本没节点也是正常故障链。批准的 A′ 实际已生成、两核旧 5 秒场景未再观察到跨区。当前“各 5 回都直接换”没写首请求 502，还有“下一次检查才回”对已说明的启动/大区恢复略强，见 F02 和 §3。 |
| E04 | **不阻塞 · 已补实用防线，尚有静态解析边角** | QX 七个占位现在按原始行数与 tag 唯一性查；远程订阅查 tag、开关；20 个内存对照须命中各自错误。模拟器已明文说只算规则目标。检查仍看文本，不证订阅取得和实际行为；F06 列边角。 |
| E05 | **不阻塞 · 兼容说明改好** | 家宽 Stash 文件头明确旧版数字只是 DNS 字段下限，家宽排除类型从官方所标 5.1+ Beta 起看；App Store 5.1.0 所说旧版 GLOBAL 在策略不可用时意外直连，不能外推本稿规则模式或所有旧具体版本。 |
| E06 | **不阻塞 · 主流程改好，有边角** | 先判解包工具再下载；下载/摘要失败只跳这项；出版步骤正式分通过、失败、没能执行。保存的第六稿 read 记录和成品摘要对上；归档的数据不是我重跑。仍需留心解包本身失败、路径示例、旧环境变量，见 F07。 |
| E07 | **不阻塞 · 主要修好** | 即时写/flush 已在脱敏保护下；正常报告仍列节点名，仅供本机；参数错误仍可能由 argparse 显示参数，有了提醒。档组“只有 Stash 用”已加 QX。社区记录过度概括另见 F05。 |

**D01–D09 中变化**：D01/D08 的后区成员展开、本次文件头新说法见 §3；D03 的旧段追加了更正指向，不把过去的快照当决策时刻；D09 的 flush 已改。D02/D04/D05/D06 的统计和三方对账脚本仍未修，`live.py` 只改两项旧成员预期；已有计划应在下一次把它们当验收证据时完成（F03）。D07/C09 已定只说明且建议新建配置，别在简易版老条目直接换链接。没有把 X2 的旧实验当作 App 会自动直连的证明。

## 2. 本轮发现与分级

### F01｜阻塞③（按不把国外出口域名交国内 DNS 的要求）· 标准 DNS 的已知取舍仍在

**位置与证据**：[Loon 文件末尾](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/dist/loon/loon-jiakuan.conf#L1345-L1351)、[Stash 文件末尾](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/dist/stash/stash-jiakuan.yaml#L2049-L2055)、[Stash DNS 设置](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/dist/stash/stash-jiakuan.yaml#L16-L26)、[仓库 DNS 决策表](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/docs/03-DNS%E5%86%B3%E7%AD%96%E8%A1%A8.md)。[Loon 官方规则](https://nsloon.app/docs/Rule/) 明示域名规则未命中时解析后匹配 IP；[Stash 官方规则](https://stash.wiki/rules/rule-types#no-resolve) 明示 `GEOIP` 这类 IP 规则在遇到域名时解析，`no-resolve` 才不为它做这次解析。本稿的标准 `GEOIP,CN` 没带该限制；相应默认 DNS 是国内服务。普通网站或 App 的域名若没被前面的域名规则/集合识别，解析结果是境外 IP，就会继续命中国外默认。这时**域名已先给国内 DNS、实际连接再走境外**，即使节点随后还会远端解析，也不能撤回第一次查询。若答国内 CDN IP 而按规则直连，这是旧分流取舍，不是自动组故障后悄悄退直连。QX 标准版也继承同类路径，但本端已标实验。

**边界**：这是现有配置与官方选路语义确定的条件路径，非第六稿新差异，不代表每个国外域名请求如此，更不是抓包确认 claude.ai／anthropic.com 本轮泄漏。已专门命中的服务域名、节点自己服务器的解析、浏览器自带 DoH、App 覆写及手动切换某些默认国内组，是几种不同场景，不能混称。一些已接受的手动选择与 DNS 不联动也另计；没有发现 A′ 改 DNS。

**处理／验收**：不给你擅加严格版。如果确认保留此前标准版的速度／兼容取舍，应在日用说明明确例外，三端可以继续；如果“最终境外时国内 DNS 不能看到目标域名”不允许这个例外，得先按客户端重分**未识别域名**，否则不能宣布该条件通过。替换规则或 resolver 也要同时证明：常用国内网站仍走国内 CDN、同一网络切换前后无明确变慢；受控未入表域名最终走代理时，设备向哪个 DNS 发了查询。仅凭网站 IP、连通或 DNS 泄漏网页的截屏不足；用新测试名避免缓存、同时对照设备 DNS 出站记录及目标出口。

### F02｜不阻塞 · A′ 的结果措辞应改成“首个成功到同区”，不是“无失败”或恢复保证

[文件头](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/dist/mihomo/mihomo-jiakuan-profile.yaml#L8-L13) 和 [生成头](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/home.py#L494-L521) 的“实验里各 5 回都直接换”，即将档案里没有成功走日本表述成没有中断；派生核三次首请求 502。另有恢复 H2 的“秒数”是等地区组状态显示返回手动层，然后才发请求，不是从持续发出的业务请求测出的恢复全过程。建议写“5 秒缩时、拒绝连接样本，各五回首次**成功**均为同区；其中派生核三回首次请求失败，未测发布值”。启动“大区恢复后下一次就换回”宜明确是“下一次成功检测可能换回”，不能把周期当保证。见 §3 原始记录。

### F03｜不阻塞 · 实验判据还不能作为联合验收的红灯

[live.py H2](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/live.py#L374-L391) 仍允许非 DIRECT 的错区成功只被记录、不致失败；短窗口等到连续两次正确就停。归档这 10 回复核确实没出现跨区成功，但不能拿 42/42 字样替代。合并修改后再跑是合理的，**现在不为证据不完整阻止走到下一步；在宣布 H2 与 no-HK 通过前必须换判据**。最少加四项：不同地区但响应成功判红；错误拨号后失败和证据不足单列；同时留齐请求/源站/日志及统一时轴；恢复后持续看，不只两次。下一步只补要回答的问题，不因口径缺口重复全套旧实验。详情 §3.3。

### F04｜不阻塞 · 发行文件、App 合并文件和核心版本是三件事

[FlClash 0.9.5 元数据合并源码](https://github.com/concord-net/FlClash/blob/v0.9.5/core/profile_base.go#L121-L159) 将策略组段交给合并配置；[调用](https://github.com/concord-net/FlClash/blob/v0.9.5/core/profile_base.go#L264-L276) 和 [别名处理](https://github.com/concord-net/FlClash/blob/v0.9.5/core/profile_base.go#L336-L355) 会展开 YAML aliases、去锚点再写运行稿。在不做自定义覆盖的路径上，没有依据说它会因此忽略 A′ 的 `filter` 或 `exclude-filter`；相反，别名展开应保留相同的标量值。**4,421,223 字节只是发行 YAML。** 对固定公开文本只展开这 11 处引用、不做 App 重新序列化，本轮静态推算为 **6,769,591 字节**（多 2,348,368）；不是 App 落地实测，不用该数预测 RSS。

[官方 0.9.6 发行](https://github.com/concord-net/FlClash/releases/tag/v0.9.6) 明示已从 Go 改成 Rust Concord；应用标签 0.9.6 指向固定核心 [1a5fa60](https://github.com/concord-net/FlClash/tree/v0.9.6)。我核到它[读取筛选与排除字段](https://github.com/concord-net/concord/blob/1a5fa60285bc2a864a5cd539c55a81f13b31eba0/crates/config/src/group.rs#L211-L230)、[按反引号编译](https://github.com/concord-net/concord/blob/1a5fa60285bc2a864a5cd539c55a81f13b31eba0/crates/group/src/outbounds/build.rs#L239-L253)、[先重排后排除](https://github.com/concord-net/concord/blob/1a5fa60285bc2a864a5cd539c55a81f13b31eba0/crates/group/src/group.rs#L360-L415)；这不是本稿已经在新核读入、跑过 H2 或 DNS 的证据。它的 [兼容说明](https://github.com/concord-net/concord/blob/1a5fa60285bc2a864a5cd539c55a81f13b31eba0/docs/compatibility.md#L95-L119) 还明示部分正则/配置特性与 Go 版本不同。Clash Meta for Android 则是 [MetaCubeX 的 Android 核分支](https://github.com/MetaCubeX/ClashMetaForAndroid#meta-kernel)，也不是这两个 FlClash 版本同一二进制。发布与真机分别记 APP/核心小版本，不要求你升级或换端。

### F05｜不阻塞 · 圈 X 社区说明改准，证据不够用来担保日用

[社区调查](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/%E5%9C%88X%E7%A4%BE%E5%8C%BA%E5%86%99%E6%B3%95%E8%B0%83%E6%9F%A5-2026-12-16.md) 的主要结论成立（八份中没看到能证明相同可用策略链的事故/实测），但“服务组都用 static”过宽，Semporia 的 PayPal 反例是纯正则 available；Repcz 的显式组混正则是 **static**，不能算“显式本地 HTTP 节点混正则”或 available 父组语义。仓库最后活动日期不是该配置文件的修改日，脚本/截图/配置示范也不等于发布版实跑。社区笔记第 72 行把“筛空按 #119 走直连”写成当前事实，应写“1.0.10 曾记载，1.9.1 未知”。本轮找到片段非空时的旧教程正证及带版本的嵌套自报，见 §4。它们不能替本稿证明安全。

### F06｜不阻塞 · 当前静态测试通过，不要把验证能力说宽

[QX 检查](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/verify.py#L1272-L1316) 用正则找 `enabled=true`／`opt-parser=true` 只验证同一行出现文本，没有结构化拒绝重复／矛盾键，也不校 URL 语义；[策略行解析](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/verify.py#L1317-L1336) 默认每行有等号，行形状彻底坏掉时可能抛通用异常，不是精确的脱敏行号诊断。当前成品没有该问题。实际上传订阅须依客户端判断有无数据。建议在下一次维护时先把行拆字段、拒绝重复、按行安全报错，再测试对应错误。A′ 的 [写盘检查](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/verify.py#L1138-L1169) 用地区标签推算包含关系，保护显式组与锚点解析内容；不可能单靠它证明实际订阅里的每个名字、未来本地词表和不同正则引擎都互斥。普通模型假数据足够做不读私密文件的回归，见 §3.2。

### F07｜不阻塞 · 出版检查和代价脚本的边角仍应收口

[setup_env](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/setup_env.sh#L169-L191) 的解包/移动分支仍可能在 `set -e` 下因坏磁盘、权限等中断整个准备；新代码修了 download/摘要失败，不代表解包失败全覆盖。`env.sh` 在失败时不导出值，旧 shell 若已设变量可能仍保留；内核还会重新校验，据此避免把“用到旧变量”当这次准备成功。建议新 shell、明确缺项以及解包失败都可诊断；发布必须以真实关键项通过为准。[发布 README](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/release/README.md#L24-L38) 中带 `<日期>` 的目录是人工替换示意，不可整行原样粘贴；补成具体新目录变量更稳。[loadcost.py](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/loadcost.py#L37-L73) 用“查询的组数量 >= 预期”判运行就绪、可能把 GLOBAL 算入，只有最后一次新稿读回四条链；建议同时验证应有组名和关键规则与版本。当前样本足以比较电脑上趋势，不足以证明所有链、手机或真实更新都快。



## 3. FlClash A′：写法、证据、代价和要补的验收

### 3.1 是否真按 A′ 写

**是。** 以 A′ 前的 `2b0095f` 和第六稿解析值逐项比：80 个显式策略组里，67 个值完全不变，7 条主链只换 `filter`，6 条无港只换 `filter` 和新增 `exclude-filter`；其他顶层键（含规则、DNS、订阅、占位）相同。核 7 条主链各 **28 段**，等于转圈时逐地区连接其严格普通、家宽、蜂窝、星链四段；49 个主链中显式地区组名第一次被自己地区的普通段匹配，位于该地区从订阅取得的节点前。6 条无港的显式组序是同起点主链扣掉香港；`*chain-xx` 逐一指向同起点定义，共用 `&no-hk` 的严格香港排除式，并且**排不到**剩下的显式地区组。准确说还有不复用的香港主链（自身只有一次、不用锚点），全文件是 6 个主链锚点加 1 个排除锚点。[成品](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/dist/mihomo/mihomo-jiakuan-profile.yaml#L1218-L1612)、[emit_mihomo.py](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/emit_mihomo.py#L269-L322)、[for_mihomo](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/home.py#L667-L747)。

[v1.19.31 GetProxies](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/groupbase.go#L122-L227) 和 [0.9.5 固定派生核](https://github.com/chen08209/Clash.Meta/blob/fea29264f541cba170bb8b7dda84697aa1dbcc3b/adapter/outboundgroup/groupbase.go#L125-L232) 都是先按段筛选、在多来源下整体重排、再排除，余下成员相对顺序不变。首区、后区都排了叶节点，解决的是旧结构只能等父层读到地区组健康才能选同区备选的缝隙；不瞬时刷新所有节点状态。订阅更新/名称改动，来源版本变化时会重算候选，仍按新名与新订阅次序归类，**维持算法不是维持同一个人选**；改名也可能让旧选择失去引用。严格匹配代表“名字只指向该地”，不保证物理出口所在国家，不把同时含香港中转和其它明确落地的一律认作香港。

### 3.2 互斥、本机词表和旧模式

- [地区组合器](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/regions.py#L692-L767) 给严格筛选同时加对手有效旗、文字等排除；本地 `assign` 一项唯一目的地、相同名字不分大小写去重，[解析检查](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/generator/regions.py#L326-L384) 会拒同类词精确跨区重名和部分冲突。本地新增词仍会通过同一互斥结构。六个固定区的严筛与“其它地区”宽筛被本方案一起用，故验证还须守住“其他集合不和固定区交叉”，不能只统计六条严格正则。维护方两项测试确实包括公开枚举两万多和公开／虚构本地词的固定随机样本；本轮单测重跑，包括 `test_regions`。这不是全字符／所有订阅证明。
- 两层保护不完全同一件事：生成器会查 13 链**写明的**组能否在正确段出现、排除有没有吞组；写前检查按同一模型的标签推得顺序，也假设实际目录词表互斥。新单测的区序、层序、假节点期待大部分人工写定，五种改坏逐个匹配相应的检查输出，价值明确。但 `labels` 不是 App 的真实候选；未来词表、本地赋值、同名大小写以及更新顺序都值得有对照。安全补法是同一份人工假名贯穿正则分类、实际候选及回读；不需要真实订阅。
- 这轮另用**内存虚构**的三地区增词和两条赋值重做 A′，结构核对零问题；没读、没猜实际 `source/local.yaml`。常规 + 一组虚构本地增补，两种模型 × 两种 mihomo 产物口味 × 简易/完整 × 0、1、2 条虚构订阅：旧发射器和新发射器非家宽模式 **24/24 文本相同**。旧第九稿 25 个非清单产物逐字节都不变。模型外的真实订阅和用户 App 现用状态不在证明范围。

### 3.3 原始记录讲了什么，没讲什么

重算 [原版 11–15](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/report_run15.json) 和 [派生核 6–10](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/report_flclash_run10.json)，总 **558 条**请求记录（原版 285、派生核 273），含 **40** 条 P 组手动直连正对照，不计为自动直连。两次试跑各 40/42，失败的两项是旧成员次序断言；8 次正式各 42/42。10 回 H2（含试跑）共 **43 条**：故障期同区家宽成功 20、派生核 502 共 3（第 7、9、10 回各一次）、恢复后的台湾成功 20。没有 H2 成功跨到日本或直接直连的记录。按每回 **首个 H2 请求发起 → 首个台湾备选成功响应完成**，约原版 1.06–2.38 秒，派生核 2.20–3.06 秒；不是“0 秒恢复”、从断线精确时刻或切回原普通节点的耗时，也不是长期上限。原版第 13 回在 **I 大区恢复**另有同区普通路线 15 次后才回到手选，这是已有启动/整区恢复时期临时跳过手选的现象，**不是 H2 跨区**。你目前决定只说明。

存档用两个公开稿 SHA-256，前 7 回以 `4807b806…`、后 3 回以 `cd411034…`。维护方称中途仅文件头改变、实验配置除端口相同；档案没逐份存 10 个生成配置，审阅不把这条说成复算过每份完整字节。[新版只读内核记录](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/core_checks_run4.json) 则直接给当前公开成品精确 SHA-256，隔离只开回环、`ok=true`、组 81/81、规则 2,114/2,114、1.2 秒；仅是 FlClashCore 0.9.5 直接读公开 YAML，有证据但没有经过 App 合并、DNS、订阅或真实业务。

**建议台架补测顺序，非本轮阻塞**：

1. **先改判据，再跑最有增量的几条。** 复用已有样本作为“首区死、第二地区普通先坏，家宽还活”的已测基线，补：首区本来没有节点；第二地区真在手选上、再失效；一条无港和一条不同起点；其中至少一条用**发布 300 秒、持续有流量**。用两固定 Go 核分开记；如果用户真机会用 0.9.6，要另跑它的配置候选和故障，而不是混号。原有 N 项仅问首区无节点会不会进下一可用区，没叠加第二地区变坏。
2. 身份、证据和判据前置：同区备选真实还活时，任一新请求确证成功去外区判错；只失败单列，不推断为安全；记录造成错区的失败拨号、请求与日志一对一、落盘完成，入组不等于发出。再让区域全坏才应到下一地区；全部候选都坏、空订阅不可落本机出站。用户手动直连正对照另外标，不算自动退路。还要加**至恢复前后的完整业务窗口**，区分保持老连接和建立新连接。
3. 不要求本稿都跑完才可给结论。正式宣称 300 秒、不同断线相位、其它故障或订阅更新都满足再做这些对照；至少一次更新前后比较 7/6 组顺序和无港、启动/闲置恢复单列。没有实时全窗和双核证据时，只写“当前 5 秒拒绝连接样本没有观察到”，不标“修复已完成全部验收”。Race2、startup 的老口径可以随相关重跑纠正，但不要用缩时 H2 的新报告替代其问题。

启动为何仍可能：A′ 没改手动层、地区组的探测时钟或 App 何时恢复选择表。外层现在更容易直接用同区叶子，可能改变短时**走到哪个同区节点**，不能据此说消除了“手选健康尚未知”。这次没重跑独立 startup，也没有给出恢复硬上限。C09 新建条目建议不变。

### 3.4 代价和有没有等价优化

- [loadcost.py](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/loadcost.py#L37-L73)／[原始耗时](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/handoff/notes/r23_design/flclash_live/loadcost_run1.json)：140 个假节点（每区每档五个），旧新轮流各三次、原版 v1.19.31 进程启动至控制接口回读，**就绪后 2 秒**读取 `VmRSS`，不是峰值内存。原始内存单位是 `/proc` KiB，避免将单位混用。旧样本 1,738,486 B，0.70–0.73 s，103,624–107,032 KiB；A′ 测量样本 4,420,992 B，1.56–1.64 s，144,324–152,076 KiB，正式发行再多 231 B 注释。旧记录提交字段只有字符串 `HEAD`，可核它与中间稿字节数吻合，不能从此找到那次实际完整旧文件/二进制摘要；下次保存明确 commit、成品和内核哈希。只在新稿**最后一次**确认四个候选链，而非 13×3 个。
- 四轮旧 A 的 6.37 MB、1.36–1.44 s、140–141 MB 不同批次、假节点档位配比也不同；“A′ 文件约小 31%”成立，“速度/RSS 近似”只能说粗看同一量级，不能断定 A′ 更省内存或某个百分比更慢。源码 [GroupBase 构造](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/groupbase.go#L56-L79) 每组分别编译，YAML 锚点只减少字符串重复；同一订阅对象和测试 URL 不会为每链再登记同一探测，不等于每链无需重排。`GetProxies` 对来源版本未改变时可复用，更新后重新匹配，A′ 的段数、节点更多会增加工作，至于刷新耗时是否“明显”，无手机或实测比较。
- **没有找到在不改行为下可靠降低运行时间/RSS的现成配置写法。** 做小文件和做低 RSS 是两事；方案 B 改 provider 顺序会影响境外 DNS 候选，不能作为等价。精简地区正则可能降低代价，但要对所有常见输入和两种引擎重验，不把“单位测试几千名”当逻辑等价；核心内共用已编译表达式属于另一个工程，不授权改核心。没找到适用 0.9.5 FlClash／CMFA 的 4.42 MB 配置硬限；Concord 文档的远程资源尺寸限制不是 App 主配置大小。弱机导入、订阅刷新、内存触发重启值得在真机观察，不确认为已发生或国内网页变慢。保持你选的 A′，不擅改。

## 4. Quantumult X：最新官方、社区和甲／乙／丙

### 4.1 已核官方内容

- [官方频道 #119](https://t.me/s/QuanXNews?after=115)（1.0.10 build 291）有两句原文：“当筛选结果为空时，走直连”“不可再混搭节点或其余策略组”。那是这功能刚引入时的说明，不能把当期当现在。后来的 [#128](https://t.me/s/QuanXNews?before=137)（1.0.11）明确为 **static** 正则开放混内置 `direct` 和 `proxy`；不是允许所有静态节点/可用组混写的保证。[#157–158 的时期](https://t.me/s/QuanXNews?before=167) 的“混搭”是几份订阅经正则组合及基于延时组的间隔，不是显式占位与 regex。维护方摘录按这个范围基本正确。收集的 TestFlight 日志是第三方归档，不比官方发布高，也不代表 1.9.1 对四项已实跑。
- 当前美区 [App Store](https://apps.apple.com/us/app/quantumult-x/id1443988620) 是 **1.9.1**，官方 [第 463 条](https://t.me/QuanXNews/463) 说明 2026-12-11 的正式更新删 `reflected_routes` 等，没说明筛空/混写改变。频道的 1.10.0 (975–977) 是 TestFlight，不混作稳定版。官方 [sample.conf](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample.conf#L101-L118) 仍 **1.9.0 build 973**，固定提交样例与维护方 a997b44… 摘要对应；显式成员和纯筛选分开示例。App 内当前帮助我没有安装打开，也未找到更新的官方导出解释本稿四项；没有因此假造它的能力。
- 官方 [配置 API](https://github.com/crossutility/Quantumult-X/blob/093faf010a40c275f33b5b10d4ab6375c54efbbb/sample-configuration-api.js#L5-L39) 显示选择路径可经过另一策略，支持读取策略和节点测速；只可写 `static` 和内置 `proxy`，不是 available 切换 API。旧 [1.0.25 主界面说明](https://t.me/s/QuanXNews/179) 也说到子策略。这是“能有嵌套”的佐证，不等于父为 available 时会正确传播子组选中叶子、空组和恢复。在样例中， `available` 说明只在请求触发且当前结果不可用时测试；未找到能保证主节点一恢复、候补仍健康时就自动换回的纯配置。`url-latency-benchmark` 是按延迟，不是固定档/区排序。样例关于哪些可用 regex 的注释与示例不完全一致，“每行只用一个正则键”应说是当前生成器保守格式。

### 4.2 开源实际写法，不等同故障实测

| 原作者/出处 | 有什么 | 证据边界 |
|---|---|---|
| [Repcz 教程](https://wiki.repcz.link/quantumultx/policy/) / [固定配置](https://github.com/Repcz/Tool/blob/269623f/QuantumultX/QuantumultX.conf) | 教程写“server-tag-regex= 参数无法筛选 [server_local] 下的本地节点”；作者用 static 显式引用其它组、内置 direct 再加正则，说明这样 UI 内不便编辑。 | “筛不到本地”不同于“显式本地成员会被丢弃”；没有 available+显式本地普通节点、更没有无货测试报告。 |
| [Orz-3](https://github.com/Orz-3/QuantumultX/blob/a014cd9f8321cff8c5bd24b3b890b10c0a867499/Orz-3.conf#L34-L38)，配置文件 2026-10-20 有改动 | 五条地区 available 用纯正则。其中最有用的是**可用组可按地区筛**的日常写法。 | 无明确空筛保护、没有地区多档的候选组套组。 |
| [ZacBi](https://github.com/ZacBi/Rules/blob/2dc6cf610a2c0631cb2c50a14f8d7465eea831d7/dist/quantumultx/rules.conf#L10-L17)，配置文件 2026-08-15 有改动；[fmz200](https://github.com/fmz200/wool_scripts/blob/ba0c19e22f5217f010d1e75f15ba74b95970f8ed/QuantumultX/config/QuanX.conf#L100-L118)，配置 12-12 有改动 | ZacBi 是 static 服务／入口 → 子 available（纯正则）；fmz200 的服务手选，地区多用纯正则延迟组。 | 常见的是手选父层挑自动候选，不证明 available 父层接另一 available 以后如何判断。 |
| [Semporia](https://github.com/Semporia/Quantumult-X/blob/c90314408c923fb6e1e1e4c679d75b1604104a8c/Quantumult-X.conf#L72-L83) | 有纯正则 available PayPal，也写 static 混内置 direct。维护方“8 份服务组全 static”须改“多数”。 | 不把内置 direct 当保护节点；repo 活动日期不等于配置更新日。 |
| [erdongchanyo 原教程](https://github.com/erdongchanyo/Rules/blob/42c9065ef6edd919b64fd601d08bae6d502551c5/Quantumult%20X/README.md#L499-L579) | 用本机/iCloud 的**配置片段**作为节点引用导入，再由 static 正则筛出非空节点；作者报告可用。 | 这是对“配置片段可在某环境进入筛选”的弱正证，比只有推荐更强，但教程老，没有 build、空片段、订阅失败或 available 复测。不要当 1.9.1 的合规保证。 |
| [官方仓库 #247](https://github.com/crossutility/Quantumult-X/issues/247) | 1.6.0 用户报告 available 可作为其它策略的子项、首页反而不显示。 | 无维护方确认、父组类型/故障时序/切回日志；比静态示例多一点真实环境证据，但不能替本稿验收。 |

同样检索了公开 Telegram 频道/教程、V2EX、NodeSeek、Reddit 和开源 GitHub 文件；没有通过私有群或联系他人。讨论有订阅、测速、APNs 或策略套组 UI 各种经验，没找到在 **1.9.1** 用同等写法逐请求对照**空筛、显式本地节点混写、多层 available 调度、区域多档回退与恢复**的证据。近期核到的开源组合和作者示范不应被称为安全等价。也没查到 QX 对文件体积、行长、正则或策略组个数的官方硬限；646,468 B 和 107 个声明不是实测导入异常。

### 4.3 甲／乙／丙谁能做到什么（由你定）

| 方向 | 保留的能力 | 缺口、悄悄直连风险及应上机观察 |
|---|---|---|
| **甲 · 现稿，仅隔离试验** | 尽量保住全套已定分组、声明顺序、档位、占位、无港链、默认直连候选和动态更新。 | 40 个混写组的零结果和嵌套仍关键；真机先验空档、全空/全坏及明确出站，再验有节点、实际首选、嵌套和恢复。available 没五分钟这个选项。认定“仅实验”不阻塞其它端。 |
| **乙 · 社区常见：地区纯正则 + 服务 static** | 措辞简洁、近期有人用，可达手选/地区范围；也有地区组用 available 或延迟选择。 | 不能保原来同区四档及跨地区故障转移约定、不能原生定时回手选；也没有空档保护。文件头应写**旧版有筛空直连记录，当前未证实**，不能写成现在一定/一定不直连。选择它要明确降低需求，不当作现稿安全修复。 |
| **丙一 · 用节点配置片段让筛选可选占位** | 旧教程单层、非空 static 有正证，比猜 `[server_local]` 纳入筛选更合理。 | 冷启动、片段没加载/失效、只剩占位、订阅同时失效仍会有空候选；available 未有相同证据。还应验证占位有无被错排为普通优先，且不使用真实外部节点做占位。 |
| **丙二 · static 只混内置 direct** | 官方历史支持这种**混写**。 | 不提供自动 fail-closed；用直连填空明确不是你的目标，不建议把直连加到外部自动路径，手动国内业务组选项照旧。 |
| **丙三 · 本机私密显式节点快照** | 基于同一次节点快照生成显式档内顺序，空档只显式列本地占位，不用空正则或显式节点混正则，保留原分组机会最大。 | 每次订阅更新要同批重新生成且只在本机，不把真实节点信息放进公共仓库、交接或报告。依然要证实 App 的嵌套、占位处理及全挂行为，不能保证自动回首选。比其他丙更值得小样，**不是替你选**。 |

未找到比这些更有证据的公开动态原生方案能同时保证空档不直连、多层组按档、恢复换回。不建议硬改为定时延迟组；依官方 API 新做本机后台控制需要额外授权、调度和维护用户手选状态，并验证睡眠/恢复、活跃连接与安全退路，不是当前简单小改。这轮没在设备上试。



## 5. 四端横审 A–K：本轮有变化或需要保留的边界

- **A/C，说明和分组**：42 个业务组的名单与先后、五个初始国内直连项、12 套地区/家宽手动层和 13 链结构仍与 [规则源](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/source/home.yaml#L8-L66) 相符；PayPal 只有美国家宽，Claude 的指定家宽组限本区，OpenAI 走无港链。不把 Claude 和 OpenAI 手动选择的“国外默认”，或老配置同名选择继续生效，偷换成“所有选法都无港”。Loon、Stash、QX 与第五稿非注释内容逐行相同；FlClash 除指定 13 链没有新的路由变化。QX 是 107 个**声明**，并非已在 App 看见 107 张卡。
- **B，零候选与全挂**：FlClash 包含 `empty-fallback: REJECT` 的组在筛空时指拒绝。组非空却都测不通，[原版 fallback](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/fallback.go#L105-L124) 可能试排第一的成员，这和空组不是一回事。A′ 的叶、显式地区组、占位仍无新增 `DIRECT`，订阅和组类型排除保持。Loon 保留链尾本地无效占位，官方 [组](https://nsloon.app/docs/Policy/policygroup/) 和 [筛选](https://nsloon.app/docs/Node/nodefilter/) 支持相应概念；所有组不可用和设备的处理不能只由文字证明。Stash 每档子组通过 include 和过滤保占位，须在装机版核 `Direct` 排除和父子失效链；额外买流量或跨区的潜在风险不能和确证相提并论。QX 见 §4。
- **D，测速**：Loon fallback 300 秒；[Stash](https://stash.wiki/proxy-protocols/proxy-groups) fallback 300 秒+lazy，静态选择 3600 是该类组的检查/刷新，不是档线自动恢复保证；FlClash 组和提供者 300 秒、lazy、最大失败计数 3 保持；QX 只有按触发检查。5 分钟不是逐连接可用时限。不建议为了掩盖 H2 改回八分钟或关 lazy。
- **E，DNS／IPv6／UDP**：F01 的标准组外溢需要单独决定；copilot 改组外没有改配套 DNS。Claude／PayPal 的主域声明目标保持，旧有按 IP、代理服务器 DNS、本地真实地址名单或默认国内组选出境的限制，见 [已知限制](https://github.com/ixxooxo-alt/proxy/blob/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6/docs/06-%E5%B7%B2%E7%9F%A5%E9%99%90%E5%88%B6%E4%B8%8E%E5%BE%85%E5%86%B3%E4%BA%8B%E9%A1%B9.md)。QX `fallback_udp_policy=reject` 的官方语义是已选代理不能转发 UDP 时拒绝，不是对所有 UDP 的统一禁令；各端 IPv6 的 DNS 应答设置也不等于整个系统 IPv6/TUN 已拦。未运行四端 DNS 或任何真实流量；没有证据判国内站**实际**已变慢（A′ CPU/RSS 测的是启动不是网页时延）。
- **F/G/H，检查与记录**：QX 20 个定点对照、A′ 五个结构对照、独立地区样本预期均保留真实价值；新两个试跑的失败原因及改项已记；5 秒 H2 的观察不同于 300 秒 release gate。命名判断、静态规则路由与实际出站/手机触达不是同一证据。维护方第五轮第 4 节逐条记录了已指出的错误，保留原始历史；新第六稿表述还应按 F02/F05 收窄。docs/11 正式家宽使用、回退和真机清单仍未写。
- **I，共用改动**：第九稿 25 个公开非清单字节一样，合计 30 项；本轮额外旧 mihomo 四组合和虚构订阅对照见 §3.2，未改变旧订阅或验证你的私密产物。三端的 DNS 兼容/现代行为不能从“一个字节没变”推出。
- **J/K，能否导入**：没有发现当前固定公开稿确定导不进对应目标的证据。也没有 App 导入绿灯：Loon 长正则、Stash 5.1+ 类型过滤、QX 混写／节点转换／长行、FlClash 0.9.5 Android App 合并或 0.9.6 新核都是不同层。先检查用户**现有**安装版本，项目基线（Loon 3.5.2+ 的字段、Stash 旧 DNS 与 5.1+ 排除、QX 稳定 1.9.1、mihomo v1.19.31/FlClash 0.9.5）不能写成四端最新都测过。已查 [Loon 3.5.4](https://apps.apple.com/us/app/loon/id1373567447)、[Stash 5.1.0](https://apps.apple.com/us/app/stash-rule-based-proxy/id1596063349)、[QX 1.9.1](https://apps.apple.com/us/app/quantumult-x/id1443988620)、[上游 mihomo 当前稳定 v1.19.35](https://github.com/MetaCubeX/mihomo/releases/tag/v1.19.35)、[FlClash 当前 0.9.6](https://github.com/concord-net/FlClash/releases/tag/v0.9.6)；App Store 版本区域可能不同。

## 6. 极端情况（本轮一律不阻塞）

| 何时出现 | 后果 / 建议 |
|---|---|
| **不阻塞 · 请你决定**：同一订阅异常提供直连类条目，或节点名恰与占位/组保留名冲突；使用未经核对的转换器。一般已知单机场不会这么写，但隐蔽。 | 可能让策略借别名、内置类型或 App 解析直连。FlClash 排除已知类型；Stash 依版本，Loon/QX 不能从标签担保。仅标风险，别为极端修改地区词表；匿名验证纯代理候选。 |
| **不阻塞 · 请你决定**：多个订阅同名。你只用一份，现时极少见。 | 合并、除重可能剩不同真实出口。保持以前决定，不为未使用的多源加实现。 |
| **不阻塞 · 请你决定**：用户手动改全局、空配置、TUN／DNS 覆盖、浏览器启用独立 DoH；或旧 App 存在全局选中策略坏即直连。 | 可能绕过规则、使 DNS/出站与预期不同，正常规则模式和项目不应背同一个结论。验收记录设备是否选规则模式和实际生效稿。 |
| **不阻塞 · 请你决定**：本机占位对应地址恰已有代理监听、远程资源改名、在第三方处理器里改节点类型。 | 占位可能不再等于失败；名字分流可能误标。避免不可信资源，不靠“显示无节点”本身担保。 |
| **不阻塞 · 请你决定**：误把节点名工具正常输出、命令行错误或报告重定向拿来对外分享。 | 可能暴露用户输入；入口及 flush 已加强，正常报告是私有材料。未发现这版把真实凭据写进公开稿。 |

QX 的缺档和冷启动无缓存、FlClash 旧 H2 触发条件、标准 DNS 的 F01 都不属于极端。前两者现在分别作为实验范围隔离、A′ 有缩时实验证据；第三项按你的明文门槛单列阻塞③。

## 7. 真机验收建议，按不见证据就不能放心用的程度

以下是你最后统一做时给维护方写步骤的依据，不是在此刻改设备。不连真实账户作为首轮故障样本、不在老配置条目直接替换、不截图节点详情或真实地址。手机型号、系统/App 版本、有效配置名、规则模式用脱敏记录。

1. **先认生效文件，再观察会不会悄悄从本机走。** 四端新建隔离试验配置，核当前启用的名称、业务组选项及规则，不能只看“导入成功”。在受控假订阅用有节点/某一档空/整份未加载/全部失效四情形，以独立可见的代理目的侧和直连侧看实际新请求。**合格：**正常路由到指定节点；应拒则没有直连观测；只有有意把国内直连业务组选到直连的正对照命中。本步骤 QX 优先，FlClash 要分别标 0.9.5/0.9.6，Stash 记 ≥5.1 支持和规则模式；否则每种后果当未验证或不支持。仅打不开网站不算验收。
2. **核目标域名交给谁，以及国内站有没有被拖慢。** 用可控制且未入规则的测试名，另外挑明确产品规则、国内服务、IPv6/UDP 的对照。记录解析目的与实际出口，换一个新的无缓存测试名；境外出口的目标域名不出现在国内解析侧才满足绝对要求。若采纳 F01 的已知例外，测试报告要逐项写允许例外和保护范围，不能标“全不送国内 DNS”。国内网站用相同网络前后反复看正确出口和实际响应，不拿电脑 RSS 代替。
3. **验证 A′ 不是“能通就行”。** 首区全失效或本来为空；第二地区手选坏但其备选活，日本也活。这时每个成功建立的新连接都得留第二地区；再让该区全不可用才按下一地区。无港链须用“香港确实可用”的正对照确认 OpenAI 无港仍无香港候选。试验完成前把失败/空证据分开，不要清旧配置来遮住迁移；切更新订阅也要再回读候选。Stash 因按档嵌套，另验父组把同区可用档判真的场景。5 分钟、闲置唤醒、开关网络、恢复后首请求/最终稳定分别观察。
4. **QX 若将来考虑日用，另外验证空档、冷开与回切，而非只做方案甲的 UI。** 检查有并已手选的真实测试节点真的进出口（不是在列表里），混写占位在空档仍保留，所有可用候选坏掉的实际出站无直连；嵌套至少验 available → static 和 available → available。恢复时让候补**仍健康**、比较手动测前后是否真的回到原节点，避免误拿候补同时失效解释“会回首选”。看导入是否报错/少组、显示与可选择性。不能满足或观察不到，就继续把 QX 单列实验。
5. **低内存设备、暂时不稳定和迁移。** 分别记录冷启动／更新／切后台与返回有没有长卡、组消失、系统杀进程或加载旧稿；FlClash 看合并版本，Loon 看长筛选实际在列表发挥作用，Stash 看测试组默认占位后是否能用备选；手动看五个国内直连默认、PayPal 美国家宽、选普通/贵档是否一致。不好再用简易版退回，别覆盖用户当前日用条目。

## 8. 本轮版本、检查与下一步

- **环境与时间**：2026-12-16，Dot 云端 Linux x86_64，Git 2.56.1、Python 3.12.16、PyYAML 6.0.3。原主审核员复审，复用两个只读分工：QX 官方/开源与 A′ 固定源码/公开档；我做版本、配置、短测、交叉确认并整合。实际模型推理档、速度、Ultra 没可验证记录；不从用户要求反推。未动 Windows、用户手机和实际订阅。
- [固定 HEAD](https://github.com/ixxooxo-alt/proxy/commit/2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6) `2d52b00f9e3bbcc4be2e2f213f29e5aa2b5a13c6`；[代码、配置和记录基准](https://github.com/ixxooxo-alt/proxy/commit/2754e115aadfb9d69dba77a9b774ab6123f2c17f) `2754e115aadfb9d69dba77a9b774ab6123f2c17f`。两者唯一区别是 642 行提示词；Library 附件及仓库原文 **57,432 B 逐字节相同**；原文以仓库为准。`code_state` `4217a9824c1c87327d244fe8e0a17bc853f0ea3a1e8998fcbcc033536aa2124a`，家宽 `2026.12.16-1`，统一源/简易 `2026.12.13-3`，生成器 `1.24.0`。命令：`git ls-remote`、固定 checkout 只读副本、`git diff`、`bash handoff/release/code_state.sh`、`sha256sum`。16/16 脚本对应；前稿实验只改 `live` 两处成员期望、新增 `loadcost`；`build.py --check` 一致（含 manifest）。
- **成品抽查**：四份哈希和字节均与附件吻合。Loon `ae384f10…6079f` / 762,726；Stash `59411b6c…ddfa` / 658,084；FlClash `cd411034…241ba` / 4,421,223；QX `75e91c2d…12189` / 646,468。公开产物只替身订阅；未读实际私密配置和本机词表。报告未列服务器地址、真实链接或凭据。
- **独立实际运行**：`bash handoff/release/code_state.sh`、`python3 build.py --check`、`bash -n handoff/setup_env.sh`、`python3 tools/check_node_names.py --help`；测试目录中 `python3 -m unittest test_home test_strict test_regions` **175/175**，用时 **287.961 秒**（前两组 101 项，地区 74 项）；`python3 handoff/notes/r23_design/review-1/repro_r1.py` 23 个旧内存对照检出，原件误报 `[]`，退出 0。另有上一版公开成品/已标记实验档的只读复算、YAML 对照和虚构模型兼容对照。此轮没有第十节“短测新失败”这个阻塞。
- **没做／不声称**：没有安装下载任何新程序或数据，没有全套、变异、打包或新跑任何实际内核/客户端/网络，App、手机、真实延时、真实 DNS 流量未验，历史已知 3 项失败没有再跑。维护方的 A′、加载、core_checks 原始档与我的静态再核分列，不能把其中任何一个写成真机通过。工作树核为干净，不开 PR、不上传到 GitHub、不发布 main。

**接下来**：唯一按明文标准阻塞的，是 F01 要你明确现有 DNS 例外可不可以。你若接受，建议先把 QX 留在“仅实验”范围、写明三端的证据边界，按你的顺序对已定内容做联合全套检查，再接 sing-box 与最后的统一真机复验；如果不接受 F01，先由维护方拿出同时覆盖国内速度和目的域名隐私的选择及其验证，不能把“不出严格版”理解成授权撤销 DNS 要求。不替你选择甲／乙／丙，也不改你已选 A′ 或其它固定设置。

