# r22 第四份送审稿｜GitHub 独立审核

**结论：先修正验收会误判的地方，再统一做真机复验。现在不建议发布到 main。** 截至 2026-12-11，未发现这批公开产物在指定版本上必然导入失败的证据；没有观察到真实流量分错出口或真实 DNS 泄漏。本次没有接入实际设备和订阅，不能反过来说“已证明一定不泄漏”。

- **第四稿核心改法有效，但保证范围要缩小。** 四份 mihomo 配置共 4,062 处相邻 UDP 拒绝，条件均与前一条一致。普通手选、自动、故障转移在规则匹配时报告“不支持 UDP”，会被相邻规则拦住。完整版六个“负载均衡”组有例外：内核判断的是组的能力，不一定是末端节点的能力。不能把“每条都写了拒绝”说成“任何节点都保证命中拒绝”。
- **最容易让你白测一次的地方：** 清单把没看到 UDP 记录也算通过；核对工具会把 Claude 命中最后兜底拒绝判正常，甚至相同两条记录换个先后顺序，退出码就由 0 变 1。
- **有条件的 SFA 问题：** 一个异常节点名仍能拖停整批；三个整数类字段能通过转换和写盘前检查，却超出官方内核的有符号整数范围。后者是转换结果实测、官方源码推断，不是本次拿官方程序复现。
- **隐私：** 没发现已提交的真实订阅或密钥。重复 YAML 键的错误信息仍回显原键名；这和“报错不带出订阅原文”的承诺不一致。
- **修复顺序：** 先改 R01–R04 的保证范围、采样和判据；再修 R05–R08 的错误处理、字段与地区筛选；R09–R12 补验收、校验和文档。不要回退逐条拒绝、Bun 分组、节点 DNS、Apple 两组或 Stash 占位的既定决定。

## 1. 原件、版本与复核范围

我从 GitHub 新克隆了公开分支 [claude/r22-draft3-fixes](https://github.com/ixxooxo-alt/proxy/tree/claude/r22-draft3-fixes)，固定在 [289a187967c75a11ce02428110c5e9bf770b14af](https://github.com/ixxooxo-alt/proxy/commit/289a187967c75a11ce02428110c5e9bf770b14af)。聊天所附文本用于定位及确定问题，不作为项目原件。复查时分支仍指向该提交。

| 核对项 | 自行核对的结果 |
|---|---|
| 代码锚点 | [6e57ace](https://github.com/ixxooxo-alt/proxy/commit/6e57ace211a37e5a39000de8afaf4c7f267980d8) 到 HEAD 仅 2 个提交、27 个变动文件，属于说明、日志及旧探针。两版的 dist 树均为 `3766ab5a9d7c9c4d7f9381b7b96f27a4aa49f96f`。|
| 代码状态 | 在 Linux 用仓库 `bash handoff/release/code_state.sh` 原样计算两次：`4bdd711aee0a50ec92847f1a6c892be1a18d6e7dce2f5e38e8bdae43f8f0fadc`。与送审文本相同。此值不涵盖 dist、说明或交接资料，故另核树和清单。|
| 版本 | 统一源和简易版均为 `2026.12.08-1`，生成器 `1.17.0`；20 份配置、4 份附属规则文件和 1 份清单。独立逐文件 SHA-256：清单列出的 24/24 相符。|
| [第三稿→第四稿](https://github.com/ixxooxo-alt/proxy/compare/f6c446fe76dd6f26397b7ef9998f118eceab1009...6e57ace211a37e5a39000de8afaf4c7f267980d8) | 第三稿 `ff735b4`、代码 `f6c446f`，生成器 1.15.0。按代码状态范围有 33 个文件改动，新增 1,531 行、删除 193 行。产品规则由 884 增至 886。|
| [发布版→第四稿](https://github.com/ixxooxo-alt/proxy/compare/a6671c1...6e57ace211a37e5a39000de8afaf4c7f267980d8) | main 仍为 `a6671c1`，生成器 1.12.1，产品规则 850。GitHub 对比返回领先 86 个提交、文件列表 300 项。本项核对版本、摘要和仓库的对照报告，不把该列表当完整逐行差异。|

**证据标记：**“实跑”表示我在新副本里自行执行或用虚构样本验证；“源码”表示查阅固定版本代码后推断；“已有日志”是仓库维护方的证据，不计入我自己的实测；“待证”不能当成已发生的泄漏。下文仓库相对路径和行号均指上述 HEAD。

## 2. 建议先修的具体问题

### R01｜高 · 分流保证有例外：完整版负载均衡不会逐个检查所选成员的 UDP 标记

**依据：配置实查 + 官方源码；没有实机发包。** [完整版 core](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/dist/mihomo/mihomo-core.yaml#L1056-L1083) 和 profile 各有 6 个地区负载均衡组，地区选择菜单可以进入；简易版没有。例见 core 1140–1152，未设组级 `disable-udp`。默认是手动优先，**并非默认所有连接都有这个问题**。

1. [mihomo v1.19.31 的 match](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/tunnel/tunnel.go#L654-L709) 671 行的内层变量用于检查 Pass、Rematch；684 行的 `SupportUDP()` 仍问原来规则指定的适配器。select、fallback、url-test 分别把问题交给当前成员。
2. [loadbalance.go 108–122](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outboundgroup/loadbalance.go#L108-L122) 则只返回 `!lb.disableUDP`；实际建立 UDP 连接时才取成员并调用它。这个行为也见 [v1.19.33](https://github.com/MetaCubeX/mihomo/blob/v1.19.33/adapter/outboundgroup/loadbalance.go#L158-L160) 和 [v1.19.34](https://github.com/MetaCubeX/mihomo/blob/v1.19.34/adapter/outboundgroup/loadbalance.go#L158-L160)。
3. 因此当选到 UDP 关闭的成员时，原业务规则仍可能被接受，相邻 AND 拒绝就没有执行机会。部分实现可能报错，部分会尝试按原成员发送，例如 [Shadowsocks 发送路径](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/shadowsocks.go#L249-L278) 没有再以该开关作入口判断。**这不是已证实改走别组或直连**，只是不能承诺“写了 false 必被这条守卫拒绝”。
4. `docs/08` 第 29 轮第 1007 行已注意到“负载均衡总报支持”，但只讨论了不采用另一种设计，没把这个结论套回当前六个组。`udp_dist_probe.py:118–120,132–155` 的地区切换走手动组，不覆盖这个分支。

**建议：** 将保证改成“规则匹配阶段，规则指定的组向内核报告不支持 UDP 时拒绝”。单独检查六组。若要求优先保证拒绝，可评估这些组整体禁用 UDP，代价是连支持 UDP 的成员也一起失去 UDP；若要保留可用成员，则需可靠的成员能力过滤，不能直接把组标记当成成员能力。属于取舍，本次未更改。

### R02｜高 · 验收误判：看不到 UDP 记录，不能证明拒绝成功

**依据：** [docs/09 第 0c 节 52–56 行](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/docs/09-真机验收操作清单.md#L52-L56) 第 1 步明确写“没有 UDP 连接也算通过”，第 2 步也允许略过。浏览器可能根本没发 QUIC，或已回退 TCP。四份配置默认日志级别都是 warning；[正常路由记录是 info](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/tunnel/tunnel.go#L635-L651)，不支持 UDP 而跳过的说明是 debug。另见 [REJECT 的无操作连接](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/reject.go#L121-L129)：连接可以很快结束，列表快照不能代替事件日志。

**建议替换通过标准：** 没有对应 UDP 事件、只见 TCP、只见网页打开、日志只有组名而看不到所需证据，都记“未取样/证据不足”。复验时临时使用能看见对应事件的日志级别，结束恢复，仅保留脱敏后的网络类型、目标类别、命中条件、组与最终类型。普通特定业务须命中它自己的组，或同条件的 AND 拒绝；只有真正走到兜底的目标，才应以 Match 拒绝为通过。把“是否按预期拒绝”与“没写 udp 的白名单节点是否实际补上能力”分开判。

### R03｜高 · 日志工具误判：同一份证据换序，退出码会变

**实跑：** 用手写的无地址、无凭据日志交给 [tools/check_connections.py](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/tools/check_connections.py#L168-L229) 的 `main`，每条均被解析。

| 同一个已知 Claude 目标，虚构记录 | 实际退出码 | 预期 |
|---|---:|---|
| UDP 匹配正确的 Claude AND 后拒绝 | 0 | 通过 |
| UDP 匹配其他域名的 AND 后拒绝 | 0 | 应提示条件不符 |
| UDP 落到末尾 Match 后拒绝 | 0 | 应提示业务规则未命中 |
| 同样的 Match 拒绝，先 UDP、再 TCP | 0 | TCP 异常不可忽略 |
| 上一行完全相同的两条记录，先 TCP、再 UDP | 1 | 结果应与顺序无关 |
| 规则进 Claude，末端显示 DIRECT | 0 | 至少应标成需要查明；不能仅按组名通过 |

`is_udp_rejected:168–174` 看前缀或网络类型，`classify:177–191` 比对业务前就返回；`analyze:206–229` 的汇总键不含协议、最终成员或类别，第一条决定整组状态。快照读取 115–124 也没有保留网络类型。这些是**诊断工具的反例，不是本次真实连接日志**。

**建议：** 逐条先判、后汇总。按协议、主机、命中规则及其有效条件、期望组、实际组、最终类型和结论分桶。按实际配置核对上一条守卫的条件和业务组；区分 DNS/地理集合无法离线确定的项，记“待证”，不要猜成“国外默认”。同批日志正序、逆序的异常计数和退出码必须相同。保留已有拒绝的安全结果，也独立报告是否命中了错误的业务阶段。

### R04｜中高 · 复验环境可能另加系统 DNS，不能只核内核版本

**源码，非默认泄漏。** FlClash v0.9.5 [设置模型 418 行](https://github.com/concord-net/FlClash/blob/v0.9.5/lib/models/config.dart#L418) 的 `appendSystemDns` 默认 false，中文名“追加系统DNS”。[运行配置 344–375 行](https://github.com/concord-net/FlClash/blob/v0.9.5/lib/common/task.dart#L344-L375) 会合并 DNS 覆写，若打开该项，会把系统解析器加入主 nameserver 列表。该列表在本稿承担境外默认解析。未命中专门策略的查询可能同时交给系统，系统解析器是否在国内取决于设备和网络。[内核 resolver.go](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/dns/resolver.go#L204-L224) 区分策略匹配与主解析器路径，不能说全部境外规则必受影响。

**建议：** 0c 第 0 步记录实际规则模式、内核、是否转成自定义配置、DNS 覆写和“追加系统DNS”状态；比较本稿与生效配置的默认 DNS、节点 DNS、策略及规则尾部。仅在设备本地看，不要上传整份生效配置。系统未参与也是“该路径未观察到”，不是全设备无泄漏证明。

### R05｜中高 · 重复键会把订阅原文带回终端

**实跑：** 一个空节点列表、两个同名的虚构标签。调用 `build.main` 返回 3，标准错误中出现我设置的原始标签。原因是 [nodes.py:1034–1042](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/generator/nodes.py#L1034-L1042) 记录外来键名，1190–1194 把键名放进 SafeError；[build.py:164–176](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/build.py#L164-L176) 对 SafeError 原样显示。通常键名是普通字段，不等于已泄露密码；但键名可由输入决定，不能称为“不含原文”。

**建议：** 只报告重复行号和首次出现位置，必要时对内置键做白名单。用一个无害标记确认终端、日志都不回显；不要把真实订阅拿来测试。普通 YAML 错误只给行列、下载错误给类别的改动有效。另有独立边界：README.zh-CN 49–68 行的隐藏输入能减少命令历史暴露，却仍把 SFA 链接作为进程参数传入；PowerShell 的普通 Read-Host 也不是隐藏输入。优先采用仓库外的本地节点文件，或新增无回显的标准输入入口。

### R06｜中 · 异常节点名仍可能拖停整批，控制字符只改了一份报告

**实跑：** 用一个正常虚构 HTTP 条目，加一个名称误写成“以日期为键的映射”的条目。转换前格式化名称抛出 TypeError，整次构建退出 3，新输出目录生成 0 份 JSON，正常节点也没有导出。[nodes.py:1247–1254](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/generator/nodes.py#L1247-L1254) 的 `json.dumps` 在逐节点 try 之前，`default=str` 不转换字典键。1266 行的节点检查也在该异常边界之外。

`nodes._shown` 已转义转换报告内大多数节点名，但 `build.py:425–427` 把原名交给 `regions.render_report:1067–1085`。用含一次换行的虚构名称，原换行仍出现在第二份“节点分组报告”，且不一致计数为 1。不是公开产物泄漏，问题在本地报告可读性和单条隔离。

**建议：** 先按序号进入单条错误边界，非字符串名称按“第 N 项、名称类型不对”报告，不序列化原对象。把转换、局部验证、警告格式化都放在该边界。两个报告共用展示转义，分类使用原值；跨行名称若无可靠跨端语义则隔离并提示。

### R07｜中 · SFA 三类整数放行了 Go 无法接收的值

**生成器实跑 + 官方类型推断。** 虚构 YAML 里分别给 VMess `alterId`、AnyTLS `min-idle-session`、启用多路复用的 SS `smux.max-connections` 一个无引号整数 2⁶³。三条均转出，`node_problems` 全为 0；1.12 和 1.14 各自完整、简易四份 JSON 均包含三个超界数，`check_singbox` 四次返回空列表。

`generator/nodes.py:167–181,615–624,703–712,807,969–971,1158–1164` 对已经是整数的值直接取用，JSON 总检查允许到 2⁶⁴−1。目标 [VMess](https://github.com/SagerNet/sing-box/blob/v1.14.1/option/vmess.go#L22)、[AnyTLS](https://github.com/SagerNet/sing-box/blob/v1.14.1/option/anytls.go#L24)、[multiplex](https://github.com/SagerNet/sing-box/blob/v1.14.1/option/multiplex.go#L12-L14) 都是有符号 int；[1.12 的 VMess](https://github.com/SagerNet/sing-box/blob/v1.12.0/option/vmess.go#L22)、[AnyTLS](https://github.com/SagerNet/sing-box/blob/v1.12.0/option/anytls.go#L24)、[multiplex](https://github.com/SagerNet/sing-box/blob/v1.12.0/option/multiplex.go#L12-L14) 同样如此。参见 [出站反序列化](https://github.com/SagerNet/sing-box/blob/v1.14.1/option/outbound.go#L34-L54) 与 [Go JSON 溢出语义](https://pkg.go.dev/encoding/json#Unmarshal)。据此判断会发生读取错误，**本次没有运行 sing-box 二进制**，也不是说正常订阅里常有这么大的数字。

**建议：** 按目标字段校验有符号边界及业务合理范围，尤其检查 `min-streams/max-streams` 同类字段；不要把所有字段一概改为同一范围。让不合格节点单独跳过，正常邻居仍能生成；正式验收用相同四份混合样本再过两个官方版本。

### R08｜中 · 新增可选首字符时，逐步分类与导出筛选仍不同

**实跑，触发条件是以后扩充词表，不是原始公开词表已经写错。** 在隔离副本给台湾 patterns 追加 `[新旧]?宝岛`，节点名为“宝岛 01”。源校验通过；逐步分类的手动、自动均为台湾；导出宽正则却为其他地区，严正则无匹配。另一个例子 `[新舊]?福尔摩沙` 配“福尔摩沙 01”，分类台湾，宽严正则均无匹配。

[regions.py:458–474](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/generator/regions.py#L458-L474) 已修 A|B，但对开头是字符类的片段直接取括号内字符，没有看其后是否可省略；568–589 行把这个不完备的集合放在整个筛选入口。漏一个有效地区，可能连带影响自动组及简易版境外 DNS 候选。

**建议：** 字符类后遇可空量词或无法证明首字符集合完整，直接不做首字优化。另把 199–203 行的五个样本检查当作预筛而非“所有零宽均已排除”；在 `Classifier._spans` 遇零长度匹配或到达字符串结尾时显式停止并报词表问题。现有 A|B 和可空样例回归保留。

### R09｜中 · 规则尾部校验没有锁住“国外默认”

**实跑：** 在内存里只把公开 core 倒数第二条从 `MATCH,国外默认` 换成指向已有的 Claude 组，`verify.check_mihomo` 返回空列表。当前四份实际产物尾部都是对的。[verify.py:114–117](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/generator/verify.py#L114-L117) 只排除前一条是 DIRECT、REJECT，没要求它必须是国外默认。

**建议：** 精确比较结尾两个目标和顺序，并确保前面没有 MATCH。增加“存在、但不是期望组”的负例。相邻守卫缺失、条件错位、OR 误写和无条件 override 等已有检查仍有价值。

### R10｜中 · 真机清单混淆了 AAAA、IPv6 连通性和出口

**依据：** `docs/09:56` 用网页是否显示 IPv6 来回答 Stash 是否返回 AAAA。网页显示的是端到端结果，还可能反映出口侧可用性、浏览器和网络，不直接证明系统向应用返回了哪种记录。四份 Stash 没有显式顶层或 DNS 层 IPv6 开关。[Stash 官方 DNS 文档](https://stash.wiki/features/dns-server) 区分 `dns.ipv6` 与顶层 `ipv6`。

**建议：** 分三栏记录“应用侧 AAAA 查询/响应是否可见、IPv6 连接结果、网页观察的出口协议”。只有网页证据时第一栏填未知。5G 标识本身也不能证明双栈。这里不替使用者决定第 27 项。

### R11｜低至中 · 广告例外生成已经分端，审计说明仍可能将一端写成全部

**实跑：** 公开资料当前十个例外五端一致，五个生成器均用 `exceptions_for`。在临时测试源加入仅适用于 mihomo 的 `s.youtube.com → 国外默认`，其余四端保留 YouTube。渲染出的例外说明只写“国外默认”，没写端。

[generator/audit.py:134–136](https://github.com/ixxooxo-alt/proxy/blob/289a187967c75a11ce02428110c5e9bf770b14af/generator/audit.py#L134-L136) 仍读全局集合；`tools/check_upstream_evidence.py:309–331` 用 Loon 与 QX 产品的并集再求全局例外，涉及目标描述时也会错位。`tools/check_cursor_report.py:112` 用于历史清单核对，若只问“有没有这条”影响小；不能当逐端证明。`strict.py:104` 和审计的严格版部分已经分端。

**建议：** 相同目标合并展示；目标不同则按端列出，或在生成审计报告时明确拒绝把不同值压成单个目标。不是当前公开流量路由错误。

### R12｜中 · 官方探针判定偏宽，交接材料也应标清证据批次

- `handoff/notes/r22_draft4/udp_design/udp_dist_probe.py:44–65,118–120,157–180` 保留规则和订阅覆写，但替换了订阅来源、DNS，移除了 TUN；“原样”应限定在规则和目标覆写字段。32 是 **2 个版本形态 × 16 个指定断言**，并非 32 种独立网络环境。部分格只打印不判；`exp in shown` 会允许同一格既有正常记录又有冲突记录。建议指定格必须有样本、必须没有反向证据；把“交给目标组但拨号失败”和“转发成功”分开。
- 提示词第八节把几批结果放在“9eafd77”下面；仓库 `logs/real-routes-snapshot.log` 标为 99ec161 加未提交的两处注释，计时日志标 99ec161，定向变异记录属于 6e57ace，重跑的快速检查是 9eafd77。没有证据显示因此改变了规则行为，但不应写成同一次运行。
- `docs/07` 最后一节停在 11 月下旬，前文虽有 12 月修订，却没有给 12 月 8 日的逐条 UDP、白名单、Bun 和十项修订单列对照。第 23 行“参数已报告”需受 R06/R07 限制。第 33–34 行把全失效写为“部分”是恰当的。`docs/06:438–441` 是 12 月 7 日旧方案的历史记录，不能单独引用为现状；`docs/02:62` 的旧内核“推断”需交叉指向第 31 轮外部实测，区分谁测过。

**建议：** 每批证据并列提交、代码状态、是否有未提交文件、工具版本和环境；保留历史记录并标注已被哪版替代。

## 3. 其余重点审核结果

### A. 逐条拒绝与规则顺序

| 产物 | 规则总数 | AND 守卫 | 其中带 no-resolve | 条件错位 | 负载均衡组 |
|---|---:|---:|---:|---:|---:|
| mihomo-core | 2,064 | 1,015 | 17 | 0 | 6 |
| mihomo-profile | 2,064 | 1,015 | 17 | 0 | 6 |
| mihomo-simple-core | 2,066 | 1,016 | 17 | 0 | 0 |
| mihomo-simple-profile | 2,066 | 1,016 | 17 | 0 | 0 |

- 我独立从四份 YAML 读取并按前一条重建每个 AND 的预期条件。完整与简易分别有 863 条 DOMAIN-SUFFIX、150/151 条 DOMAIN、20 条 IP-CIDR、10 条 IP-CIDR6、3 条 GEOSITE、1 条 GEOIP 及两条 MATCH。**当前没有 RULE-SET 或 DST-PORT 规则**，不能称这些类型已实测。GEOIP,CN 本身未写 no-resolve，17 对服务 IP 保留该参数。额外规则不全是守卫，也包括产品变化和最后一条 MATCH。
- [外层解析](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/config/config.go#L1101) 使用 true，[逻辑子规则](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/rules/logic/logic.go#L77-L85) 使用 false；[公用解析](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/rules/common/base.go#L44-L78) 在有目标时从第四段取参数，无目标从第三段取。因此当前域名、GEOSITE、IP 的条件与参数对应成立；[类型构造](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/rules/parser.go#L17-L95) 可见 RULE-SET、DST-PORT 也有自己的分支，但不能据此扩展到任意带逗号的正则、复合规则。TCP 在 [AND 第一条件失败即返回](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/rules/logic/logic.go#L213-L219)，不会由这些守卫改变路由，仅增加扫描成本。
- **边界：** 规则模式下一次实际调用 match 才有逐项拒绝。[tunnel.go:317–325、401–410、434–499](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/tunnel/tunnel.go#L434-L499) 显示特殊出站、全局模式不等同于普通规则匹配；UDP 新会话先嗅探、再选路，复用已有发送器时不会每包都重新选择。[默认键](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/constant/adapters.go#L307-L313) 取本地地址。这里只能确定“不是每个包都重新判断”，不能据此断言某台设备已跨目标串线。DNS 劫持流量与业务 UDP、嗅探得到的域名与原目标也应分列。已有连接不适合证明切换组后的新行为。

### B. 覆写表达式、内核和应用

- 白名单判断类型并要求没有 udp 键；false 和显式 null 都不会被补，大小写不规范的类型也不能直接当成已覆盖。核对 [1.19.28](https://github.com/MetaCubeX/mihomo/blob/v1.19.28/adapter/provider/override.go)、[1.19.29](https://github.com/MetaCubeX/mihomo/blob/v1.19.29/adapter/provider/override.go#L27) 和 [1.19.31 的顺序](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/provider/override.go#L39-L96)：先应用普通 udp，再执行表达式，不能同时无条件开启。旧内核不认识该项；“静默忽略”的运行证据来自第 31 轮存档，不是这次重跑。不等于所有境外 UDP 都拒绝。
- Verge v2.5.10 的[构建脚本](https://github.com/clash-verge-rev/clash-verge-rev/blob/v2.5.10/scripts/prebuild.mjs#L163-L170) 取当时的稳定版本，[内核可以单独升级](https://github.com/clash-verge-rev/clash-verge-rev/blob/v2.5.10/src-tauri/src/feat/core_upgrade.rs#L43)。v1.19.33 是归档安装包证据，不是该脚本锁定值。[增强流程](https://github.com/clash-verge-rev/clash-verge-rev/blob/v2.5.10/src-tauri/src/enhance/mod.rs#L906-L946) 还有规则序列、组、内置脚本、DNS 设置和 Merge/Script；即使表达式仍在，先后顺序也可能被改。
- [Clash Meta for Android v2.11.37](https://github.com/MetaCubeX/ClashMetaForAndroid/blob/v2.11.37/core/src/main/golang/native/config/process.go#L109-L123) 的 patchProviders 仅改 path。内核 v1.19.34 依据是项目记录的子模块指针，本次未解 APK，不能以应用版本代替实际运行版本。
- FlClash v0.9.5 [构建标记](https://github.com/concord-net/FlClash/blob/v0.9.5/build_config.yaml#L3) 是 1.19.34。普通导入路径改 path；[自定义导入](https://github.com/concord-net/FlClash/blob/v0.9.5/lib/providers/state/custom_import.dart#L259-L283) 和[写回](https://github.com/concord-net/FlClash/blob/v0.9.5/lib/models/clash_config.dart#L1736-L1769) 都不会保留表达式。另见 [task.dart:301–335](https://github.com/concord-net/FlClash/blob/v0.9.5/lib/common/task.dart#L301-L335)：额外注入的不同名 provider 不会自动继承原订阅的覆写，地区组 include-all-providers 有可能把它们也选入；不是原有表达式被删除。是否启用额外来源、是否受 R04 影响，要看实际生效配置。

### C. 第 30 轮十处改动及五处没有跟进的改法

| 编号 | 判断及复核位置 |
|---|---|
| 1–2 | A\|B、简单可空片段已修，不能外推到所有合法词法。见 R08 和 M338、M339。|
| 3 | `model.load` 对服务文件顶层、目录清单、非列表和多余键的拒绝方向正确；局域网同范围冲突有回归。|
| 4–5 | [Trojan](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/trojan.go#L79-L149) 对 ws、grpc 有专门路径，h2/http 按普通 Trojan 的处理有依据。VMess/VLESS 的明文 h2 与 [sing-box 无 TLS 时的 HTTP](https://github.com/SagerNet/sing-box/blob/v1.14.1/transport/v2rayhttp/client.go#L86) 不能视为等价，跳过并报告合理。|
| 6 | `verify_package.sh:102–112` 命中只列位置，打包自测通过。与节点 YAML 错误处理不是同一路径，另见 R05。|
| 7 | TUIC 非正心跳按十秒处理，省略值未改。第 31 轮已补默认值依据；本次没发现相反证据，不另立默认值问题。|
| 8 | `pack.py:113–124` 同目录临时写、成功后 replace。保护既有包，未声称断电后一定持久化。|
| 9 | Stash 两份简易配置各有一个 use 组；缺少订阅的负例通过定向变异检查。应用内另添订阅并不自动改变已生成的 use。|
| 10 | 正常构建时两种节点来源互斥，报错在联网前；`--check` 是只比对公开模板的独立早退路径。Loon 的 [server-dns 说明](https://nsloon.app/docs/Node/) 有版本依据。|

五个不跟进的判断：① Stash IPv6 留给使用者，符合约定；② 保留关键依据合理，但历史注释应标明适用版本；③ 不分叉两套 SFA 地区逻辑合理，仍要补 R08；④ 不只报错误数量合理，可用“条目号、字段、行号”兼顾排错与保密，不应以此为由回显外来文本；⑤ 未要求独立简易版开关，没有必要在本轮增加分支。

### D. 第 28 轮、其他客户端、规则和 DNS

- 已确认的进步：SFA 联网前检查明显拼接的多个链接；YAML 常规解析错误不回显原行；TUIC UUID、时长、HTTP 空 Host、TLS 伪装、WS 的 SNI/Host 及 UoT版本已有定向回归。检查只能覆盖明确列出的输入，不能把“读得进”当成“真实节点连得上”。旧私密目录的 POSIX 权限收紧已加入。验包核对路径、集合、内容而非顺序是合理取舍；如要求包字节可复现，再独立比整包 SHA，不要混作解包正确性。
- 五端产品规则实查：mihomo、SFA、Stash 各 886，Loon/QX 各 816。我按各端产品规则顺序检查“宽后缀出现在前，遮住后面不同目标的同域或子域”，五端均为 0。只覆盖这一类遮挡，不含动态广告集合变化、关键词、IP 及所有远程业务完整性。十条例外已核对；Loon/QX 的本地产品规则先于远程集合，不能把其余三端的命中次序照搬过来。
- [Loon](https://nsloon.app/docs/General/) 的 udp-fallback-mode 与 [QX 官方样例](https://github.com/crossutility/Quantumult-X/blob/master/sample.conf#L34-L44) 的 fallback_udp_policy 均支持拒绝；[SFA 路由源码](https://github.com/SagerNet/sing-box/blob/v1.14.1/route/route.go#L249-L261) 对所选出站不支持 UDP 返回错误，不是继续找下一条。Stash 见下节。Loon/QX 的长正则、混合成员、嵌套、严格版远程名单的真机语义，以及 Stash 具体版本的初始化顺序仍待核实。没有将模拟器通过当成 12 份 Apple 客户端配置全部导入成功。
- 全部失效与筛选为空不同。mihomo 空候选的 empty-fallback、SFA 已生成的阻断占位、Stash 的人工占位都不能单独证明“有成员但全失败”时行为相同。完整版的同地区健康检查切换是既有组内行为，不等于业务规则被跳过。SFA 没有同等手动优先结构。简易版 SFA 的境外 DNS/首次规则下载依赖候选可用；mihomo 未分类域名在解析失败后可能无法判断国内 IP 而改落国外默认，这是已记录的可用性代价。
- DNS 保证按客户端、默认选择、查询类别和网络分开。Loon/QX/Stash 标准版未知域名为判国内 IP 可能先询问国内 DNS；严格版减少这类查询，同时可能让遗漏的国内站点改走境外。mihomo 默认直连的 Apple 等组手动切至境外后，解析策略不会自动同步。SFA 的节点专用解析与业务解析是两件事。局域网短名、系统解析、第三方应用自带 DNS、IPv6 与设备网络切换都不能凭生成结果排除。**以上多为既有取舍，不是本轮新测泄漏。**
- 规则归属：五端 `bun.sh`、`bun.com` 都归 Claude，`dhi.io` 都归开发下载，和既定决定、[Bun 安装文档](https://bun.com/docs/installation)、[Docker DHI 文档](https://docs.docker.com/dhi/get-started/) 相符。Claude 的两个 IPv4 段和一个 IPv6 段与 [Anthropic 入站清单](https://platform.claude.com/docs/en/api/ip-addresses) 一致，不能拿出站范围扩大。依据 [Claude Code 网络要求](https://code.claude.com/docs/en/network-config)，登录、下载、桥接和遥测核心域名已有覆盖。该页也列 Cloudflare 浏览器检查；本稿 `source/adblock.yaml:168–169` 将该共享入口指向国外默认，hCaptcha 指向 Claude。官方“需要访问”不能单独证明第三方把原始 IP 交给 Anthropic，现阶段作为证据备注而非确定错组。共享存储入口也会包含别家业务，这是按主机分流的天然代价。
- 私密边界：默认构建放在输出根目录的 private 下，`--out` 可改输出根；普通 POSIX 路径下目录 0700、文件 0600 或更严，Windows 要看 ACL。`build.py:137–161,191–216,259–279` 的权限收紧会跳过符号链接，但准备目录、扫描旧文件和写入并非统一的路径边界检查。建议只用受信任的普通目录，统一校验路径归属及拒绝非普通文件；未做越界或破坏性测试。仓库本次扫描未报命中，不等于穷尽历史、图片内文字、所有凭据格式和未知私人标识。

## 4. 对四个问题的独立答复

1. **两千条规则的代价。** 线性扫描、AND 短路的解释成立。计时脚本 119–154 行核实命中及此前各条计数增量，三次预热、每目标每版 6×20 样本、旧新交替，比手点网页可信。仓库两份日志的后段扫描中位数增量约 0.15–0.17 毫秒。它量的是成功命中那条记时减首条未命中记时；[wrapper.go:74–88](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/rules/wrapper/wrapper.go#L74-L88) 丢失单调时钟，连同轮询、机器调度、少数业务规则差异，不宜解读为精确单条成本。分轮中位数、配对差、P95 和异常计数比只报混合样本更有用。手机延迟和电量未知，不能假定手机一定比这台云机慢。未找到保持现有每条独立归因且能在五端无代价缩减的方法；合并规则需重新证明优先级及命中归因。
2. **客户端改写。** 见 3B、R04。额外要核规则序列、实际模式、额外来源、新旧配置与 DNS 合并，不是只看版本号。未发现普通导入必然删除原 provider 表达式的证据；FlClash 转自定义配置的字段丢失有直接源码依据。
3. **AnyTLS、SSR、SOCKS5。** [AnyTLS](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/anytls.go#L102)、[SSR](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/shadowsocksr.go#L166)、[SOCKS5](https://github.com/MetaCubeX/mihomo/blob/v1.19.31/adapter/outbound/socks5.go#L198) 都读取配置能力位，不证明服务端一定提供转发。没有代表性订阅样本，不能说“一般都写”或“通常不写”。保留现有四类白名单；后续只统计脱敏的类型与缺失/真/假计数，区分读入、能力、真实可用性三层，再交使用者判断。盲补可能把本该拒绝的请求转成拨号尝试和超时。
4. **Stash 未支持 UDP 的去向。** [规则文档](https://stash.wiki/rules/rule-types) 写了 NETWORK、逻辑规则以及明确命中拒绝的处理；[协议文档](https://stash.wiki/proxy-protocols/proxy-types) 写了协议差异。两者都不能证明“所选成员不支持 UDP 时下一步走哪条”。无对应版本的官方明确答复或受控运行记录，不能定论；Mac 观察也不能直接替代 iOS。没有依据保证照搬 mihomo 相邻拒绝就有效。

## 5. 原审核说明的十问与待决事项

| 原问题 | 事实、可行性与代价 |
|---|---|
| 1 按订阅分节点 DNS | Loon 可以分别设置，SFA 能按出站但得先保留订阅来源。按域名识别不是按订阅识别，同名不同来源时不能等价。维持当前一组普通 DNS 的决定。|
| 2 入口为何不同 | 递归出口、缓存、轮询、当地网络和 ECS 均是候选原因。需同时间、同网络、同一节点对照解析答案与实际入口；不能把差异归给加密本身。|
| 3 QX 节点 DNS | 未确认只管某个订阅的专门字段。按专属域名可减少条目，但共用后缀会影响普通网站。|
| 4 SFA 节点 DNS 备用 | 未证实目标版本对该单一解析器有无副作用的原生备用方案。备用预设需人工操作，外加本地转发器会引入新依赖。|
| 5 Stash 占位 | 现有占位会让首次选中时表现为拒绝。多 provider 的优先级、失效与缓存恢复尚无足够证据；保留已定占位。|
| 6 Loon 国内直连告警 | 见第 24 项。直接写 DIRECT 能减少部分组名依赖，但不会消除其他组对该名字的引用。|
| 7 蜂窝 IPv6 | 同一蜂窝网络下两种配置均失败，不足以归因于节点。区分节点入口协议、应用 DNS 与出口协议；同节点换网络、同网络换已知双栈对照。|
| 8 长正则 | 实算最长 15,822 字节，距自定上限 178 字节；不是客户端官方上限。可先合并纯字面量公共前后缀，用逐步分类、宽严正则、ICU 和真实内核做回归；不要为缩短而删除边界条件。|
| 9 第三方看到谁的 IP | [Intercom 变更记录](https://developers.intercom.com/docs/references/1.2/changelog) 明确 API/Webhooks 曾移除 last_seen_ip；[Stripe Tax 数据对象](https://docs.stripe.com/api/tax/transactions/object) 和 [Sift 事件接口](https://developers.sift.com/docs/v204/curl/decisions-api/decision-webhooks) 有 IP 字段。字段存在、第三方收到、客户实际可见是三个问题，不能据此断定某条 Claude 请求的 IP 回传。|
| 10 轻量 CI 和数字 | 将版本、文件数、代码哈希、测试统计做成一份机器可读摘要，文档引用同一份。先用现有本地脚本；启用线上 CI、发布及新网络权限仍需使用者批准。|

**待决事项：仅列证据，不代选。** `docs/06` 开头共有八项：

- **6、10、11、12：** 远控直连可靠性未证实；标准/严格版在未知国内站速度与解析隐私间存在代价；Loon 第二份纯域名广告源的实际加载效果缺真机证据；纯中转词/解锁说明不表示实际落地，影响自动候选。
- **24：** Loon 告警有历史记录，切换瞬时竞态只是推断。按冷启动、稳定后、切换配置、仅刷新订阅记录发生时机、规则及最终出口。
- **25：** Stripe、Intercom、Sift 只收部分主机。官方资料不足以证实每个共享入口都向 Anthropic 披露原始 IP。扩大范围会把无关业务也归到 Claude。
- **27：** Stash 两个开关均未显式设置；按官方文档跟随网络能力。DNS 层 false 影响应用 AAAA 响应，顶层 false 还影响客户端自身连接，后果不同。
- **28：** Stash 不支持 UDP 的具体回退路径未知。命中拒绝、转发失败、换组、直连和根本没发 UDP 是不同结果；证据不足时不把其中任何一种写成事实。

## 6. 我实际做过的验证

环境为独立 Linux x86_64 云端副本，Python 3.12.16、PyYAML 6.0.3、Git 2.56.1。测试进程使用只读项目挂载、独立临时目录和清空后的环境，回环测试可用。不使用实际节点、用户订阅或用户设备。以下命令省略内部临时路径。

| 实跑项目 | 结果和边界 |
|---|---|
| `bash handoff/release/code_state.sh`、Git 树、文件 SHA-256、`git status --porcelain` | 两次哈希一致；24/24 文件匹配；工作区无改动。|
| `python3 build.py --check` | 产物与统一源一致，含 manifest.json。该命令不是正式导入验证。|
| `python3 -m unittest discover -s tests` | **441 项，479.465 秒，OK，退出 0**。未出现回环权限错误。|
| `python3 tools/check_mutations.py --check-edits` | **352/352** 可套用编辑。不是 352 类全部被测试发现。|
| `python3 -B handoff/notes/r22_draft4/mutation_trial.py targeted` | **33 项基线 OK，60/60 定向变异被发现**，包括 M328、M338、M350。它们各跑预设测试，不是每个变异跑一遍全套 441 项。|
| `python3 -B handoff/release/selftest_package.py` | **32 项自测通过**。|
| `python3 -B handoff/release/pack.py`，再用 `verify_package.sh` 的 `--skip-tests` 检查临时包 | 文件比对、构建检查、内置扫描等非单测项通过，未在包内重跑单测；**不能当正式整包验收**。|
| `python3 -B handoff/notes/r22_draft4/private_vs_draft3.py` | 对照独立解出的 ff735b4 和 HEAD，仅用程序合成的测试资料，24 份模拟私密产物均符合预期，另核模拟私密清单。|
| 自写只读统计、内存替换、虚构 YAML 与日志、隔离副本词表和服务覆盖 | 四表守卫、产品后缀顺序、五端例外、目标、摘要及 R03、R05–R09、R11 的反例，结果见各节。没有把测试改写回仓库。|

**判据限制。** `tools/check_mutations.py:53–127` 检查 unittest 有结束汇总、存在失败、预设方法或文字出现在失败段，比只看非零退出好。仍能把“目标方法本身异常”计为命中，而不是一定由目标断言捕获。对核心行为宜保留期望错误类型/断言，并补 R03、R07–R09 这些相反样本。定向变异只能证明已定义的场景有检测力。

**阅读范围。** 项目约定、审核说明、README.zh-CN、docs/00–10 的相关需求、限制、核验与第 28–31 轮，项目和服务源、地区词表、广告例外、build.py、生成器、验证器、相关测试、连接/变异/证据工具、发布脚本，第四稿交接、版本对照、计时脚本和关键日志；另查上述官方文档和指定版本源码。重点为本轮变化及跨模块影响。没有对 875 个跟踪文件逐字人工校对、逐一在线验证每条旧域名，或对全部第三方规则源重新取快照；没有把历史决定的叙述当成当前可执行规则。

**没有执行。** 未安装任何程序、库或证书，未另取官方内核二进制、安装包、地理数据及全部上游数据库；未运行 mihomo、sing-box、真实线路、TUN、抓包、真实 DNS 和手机耗电测量，未测 Windows/macOS/Python 3.10。仓库的三版 Python、官方程序、UDP 32 项、313 个目标及计时属于既有证据。未跑 352 类全量变异、未改生产配置、未向项目提交、推送或创建 PR。

**交给维护者的复验门槛：** 没取到 UDP 不再算通过；换序不改变日志结论；负载均衡不再被无条件纳入“成员不支持即拒绝”；异常单条不拖垮邻居；重复键原文不入日志；宽严正则与分类一致；已知错误组不能混过末尾校验。完成后再把真机复验集中做一次，可避免为同一批问题反复切换配置。
