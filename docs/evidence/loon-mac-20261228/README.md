# Mac 候选补丁离线复现

本目录配合[实测报告](../Loon-Mac-20261228.md)阅读。独立复现只需本机已经存在的 Git 源码和合成测试，不需要登录、填订阅、开 VPN、改系统权限或安装 Loon 插件。脚本不负责切换任何配置。

## 运行

在本次审计提交根目录执行以下命令。使用单独下载的核验包时，在解压目录执行，把最后一个参数换成已有的本地源码仓库目录。

```sh
python3 -IB device-tools/replay_loon_mac28.py .
```

核验使用 Python 3.12.13、PyYAML 6.0.3、Node.js 24.16.0 和 Git 2.54.0。这里列出实测版本。其他版本的兼容性没有穷举。缓存用例面向 macOS 的文件系统语义。

脚本限定读取本地提交的 `build.py`、`generator`、`source`、`tests`、`tools`。用这些目录的 Git 对象清单识别版本。工作区未提交的修改不会进入复现。已测试的起点为原提交 `48d86cd`、审计记录 `787ad44` 及开发记录 `ea6fd6c`。缺少所需的本地对象、源码树不同或所用补丁的 SHA-256 不符都会停止。

程序把文件读入临时副本，逐份检查并应用补丁，生成和二次检查独立解析器，验证三节点重放，运行三组离线测试，随后逆序撤销，逐文件核对。原提交及审计提交各走 9 份补丁，开发提交走 6 份。成功输出应包含以下各项。

| 字段 | 期望 |
| --- | --- |
| synthetic_unittests | 35 |
| local_staging_tests | 12 |
| cache_tests | 102 |
| fixture_nodes | 3 |
| reverse_verified、exact_replay | true |
| loon_activated | false |
| parser_sha256 | `b4e955ef5e7848f094a7cad340ccffc83589ddec26452b86d1a5a61d24e244e5` |

## 补丁关系

所有补丁位于仓库的 `fix/`。两条入口只能选其一。

| 源码起点 | 依次应用 |
| --- | --- |
| 原提交或同一源码树的审计提交 | `M3-loon-source-order.patch` → `M2-loon-repeat-suffix-candidate.patch` → `M4-loon-parser-fields-after-M2.patch` → `M4-loon-native-v3-after-combined.patch` |
| 已含早期原生转换器的开发提交 | `M4-loon-native-v3-after-R26j.patch` |

然后依次应用以下五份。带回退逻辑的源码都只在正常受控的测试目录中运行虚构单测。离线脚本不会发现、查找或写入 Loon 的真实数据位置。

| 顺序 | 补丁 | 作用和边界 |
| --- | --- | --- |
| 1 | `B5-loon-manual-after-v3.patch` | 生成时可选 `--loon-paypal-manual`。仅家宽版将 PayPal 指向美国家宽手动组。与 `--loon-source-order` 可组合。节点失效时保持手选，代价是连接可能失败。其他服务若共用这一手动组也会受其选择影响。 |
| 2 | `M4-loon-offline-stage-for-v3.patch` | 在隔离的本地源上提前生成受支持的 Loon 原生节点。校验脚本摘要、结果、同名、来源后缀与重复输入。无法确认时拒绝写出。它不能让未执行的插件自动开始执行。 |
| 3 | `Mac-loon-cache-restore-candidate.patch` | 复核原文件和备份，仅独占创建缺失项。 |
| 4 | `Mac-loon-return-check-after-cache.patch` | 区分写入前身份检查与 Loon 回切后重建文件的独立检查。 |
| 5 | `Mac-loon-cache-pair-after-cache.patch` | 预先核对两项，仅向空缺位置写入。两次独占创建没有跨文件原子性。部分发布后若中断必须停下核实，不得覆盖或删除刚出现的现有文件。 |

## 解释结果

- 三组离线测试和三节点重放不能证明真实来源全部可转换、Loon 实际导入成功、节点连通或 TLS 与 UDP 完整转发。实机数据单列在报告中。
- 独立解析器需要显式生成。原有插件与默认生成方式保留。自定义请求头、编码路径等参数若无法无损表达，保留原文或拒绝预处理。不要删除参数只为了让节点显示出来。
- 回退库没有预置真实目录、真实订阅、设备选择或定时任务。仅应用补丁不会自动保护日用配置。实机监督器及私有材料不随这份报告发布。
- 复现只验证固定代码和虚构数据。请勿把来源链接、含凭据的缓存、截图或个人配置放进 Git。
