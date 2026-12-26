## 2026-12-26 Skydive 接续回归汇总（台北时间）
范围：承接 Codex 的 R26j-native 候选，使用合成 test.invalid 输入和已有环境进行离线测试及 loon-cli 本地静态语法检查。请求约 22:36，约 22:43 用户短暂停用电脑后恢复；本次最后有证据的测试记录为 23:00。约定 23:06:41 停止，不能声称实际连续测试满 30 分钟；之后只整理记录。
候选位于 private/run26/R26j-native/repo；本次未改候选或默认插件，未操作真实订阅、手机、刷新订阅或推送。结果和合成脚本均在 workspace/results（即本工作区 results/）。本节为续测汇总；此前完整记录及同目录其他专题报告保留原样。
总体结论：已有离线样本和有限静态语法检查通过，但不能证明 Loon 真实订阅导入、字段语义、连接或 TLS/UDP 行为；不满足统一推送条件。原有组合在三节点 Clash 实机样本导入 0 个的问题仍需在新候选上安全复核。
### 实际结果及证据
- 现有 unittest：系统 python3 缺 PyYAML，未运行实质测试；改用已有 private/py 环境，13 项 OK（2.923 秒）。证据 R26j-skydive-unittest-20261226.txt；未安装依赖。
- WS headers：四类自定义头及支持+不支持混合源均全源回退至基线；Host-only 正控 native 且保留 Host/path。R26j-skydive-headers-output.txt。
- scalar 初测：中文、空格、撇号、#、冒号等样本字段保持；逗号、双引号等组合回退。后续分离 name/password 30 例：普通、中英文、#、冒号、撇号、emoji 一致；密码逗号和等号可 native，名称这两项回退；名称尾随空格保留、密码尾随空格回退。R26j-skydive-scalars-output.txt、R26j-skydive-scalar-isolation-first.txt；首轮后缀预期错误是测试框架问题，原证据 R26j-skydive-scalars-harness-error.txt。
- ports：443、1、65535 数值保持；越界及其他 YAML 数字写法样本回退。引号内 "443" 转成 native 443，PyYAML 视为字符串，Clash 实际语义未核实，不判定通过或缺陷。R26j-skydive-ports-output.txt。
- 未知字段及结构：SS/WS 正控 native；16 组附加参数/其他类型/混合源及 10 组 YAML 重复键、锚点、merge、多文档等特定样本与基线逐字一致、未部分转换。R26j-skydive-unknowns-output.txt、R26j-skydive-yaml-structure-output.txt。
- TLS/UDP：Trojan、AnyTLS、VMess 六个正控字段及十个负控回退样本符合离线预期；不证明 Loon 连接或 TLS 语义。R26j-skydive-tls-matrix-output.txt；首轮 NameError 为框架自动大写问题，保留 R26j-skydive-tls-matrix-harness-error.txt。
- YAML 隐式类型：部分无引号数字、日期及 TRUE/False 密码，PyYAML 解析为非字符串而候选保留字面值；小写 true、yes、null、~ 密码回退。名称路径因后缀不同，不可混同。Mihomo 文档未说明这些反序列化行为，待核实。R26j-skydive-yaml-types-output.txt。
- 数量和编码：1、230、4095、4096 合成节点顺序及字段一致，4097 回退；明文、CRLF、BOM 和多种 Base64 样本字段一致，损坏字符及 CR-only 样本回退。特定截断样本尾部仅空行，不能泛化。R26j-skydive-size-boundary-output.txt、R26j-skydive-encoding-output.txt；size 首轮 NameError 是框架问题，原证据保留。
- 主机名：server、SNI、WS Host 共 48 例，7 组保持、9 组回退；VMess 凭据/参数 15 例中支持的 cipher、UUID 和 alterId=0 保持，其余指定样本回退。R26j-skydive-hostnames-first.txt、R26j-skydive-vmess-credentials-first.txt。
- 七节点混合源字段和顺序核对通过，未知参数位于第 1、4、7 节点均全源回退。R26j-skydive-mixed-order-first.txt。
- WS path：17 例中根、普通、查询、等号、分号、百分号编码、Unicode 样本字段一致；原始逗号、空格、# 等指定样本回退。R26j-skydive-ws-paths-first.txt。
- YAML 引号/转义：12 例，7 个字符串样本与 PyYAML 语义一致，其余指定样本回退。节点名长度：ASCII 1/253 与 126 emoji 样本保持，ASCII 254 与 127 emoji 回退；这是本样本 UTF-16 加后缀边界，不是 Loon 限额。R26j-skydive-yaml-quotes-first.txt、R26j-skydive-name-length-first.txt。
- CLI：最小 profile 去掉测试外壳无效 loglevel 后合法样本 valid:true，坏协议 invalid；但端口 99999 和坏 UUID 也返回 valid。TLS/UDP 六样本、WS Host、混合源、8 个 WS path 和 7 个引号密码合成 profile 获有限语法接受，坏协议或坏 transport 对应负控拒绝。静态语法检查不能证明 Loon 读取字段、订阅导入或连接。证据 R26j-cli-nolog-output.txt、R26j-cli-nolog-negative-output.txt、R26j-skydive-cli-matrix-output.txt、R26j-skydive-cli-ws-output.txt、R26j-skydive-cli-paths-v2-output.txt、R26j-skydive-cli-quotes-first.txt 和对应 .lcf。
- CLI 最初 .conf/.lcf 四例全 invalid 因外壳 loglevel 混淆，非候选缺陷；WS path 首轮只读 stdout 而无效结果在 stderr 导致框架 JSONDecodeError，保留 R26j-skydive-cli-paths-first.txt；v2 修正了测试框架。
### 未验证及后续
需核实 Clash/Mihomo 对无引号 typed string 和数字字符串端口的实际语义；安全隔离条件下验证新候选的合成订阅实机导入节点数、顺序及每个字段，尤其密码逗号、WS path/Host、TLS/UDP；检查断网风险及恢复路径。不能仅凭 CLI valid 或脚本输出宣布通过。保留所有原始日志与负控，不碰真实订阅/手机、不刷新；未验证项须明确标注。
用户随后要求先写已完成结果并在 GitHub 先推一版；推送前须核实仓库、分支和文件范围，排除私有数据，并明确候选未完成实机验证。此前报告记录的真实实机往返仅为当时状态，不能当作此候选已导入的证据。

注：文中 results 路径指本地工作区；原始日志未包含在本分支。

附图：项目目录中已有三张 M3 截图，文件修改时间为 12 月 25 日，见 Loon-Mac-20261226-screenshots/。图中部分内容已遮挡；它们不证明本轮候选的 Loon 实机导入或连接。
