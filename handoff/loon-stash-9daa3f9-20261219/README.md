# Astra 家宽版分流审核交接

**维护者请先读[唯一正式报告](../../docs/evidence/Loon-Stash-20261219.md)的 §11.60–§11.67。** 本次交付以 `9daa3f92017b82c43df4c361eaca6b7ccad94d10` 为基线，报告、交接与证据截至北京时间 2026-12-21 23:01。审核分支保存补丁和证据，未把补丁应用到正式产品分支。

## 阅读顺序

1. **手机实测**见 §11.61–§11.64。从无可用节点的副本切回时，订阅下载失败，剩下 7 个本地占位。从 MESL.conf 切回时保留了 181 个节点。两次现象不同，尚不能确定下载触发条件。第 8 补丁只修订说明。不要从记录推断可以安全切到空配置。
2. **修复与验证**见 §11.65、[8 个补丁与问题记录](../../fix/)、[顺序及摘要](../../results/continue_public_patch_index.json)、[原受测版本全量回归](../../results/continue_managed_docs_regressions.json)。离线测试 135 项通过，0 跳过。第 8 补丁只改变文档。设备实测范围以上述章节为准。
3. **后续调试**见 §11.66，包含 Loon、Stash、Quantumult X 的官方资料入口、能力边界与取证思路。尚未用 MCP 完成手机验证。**C01 完整直连路径审计及 C04/J15 手机 UDP 取证暂缓**，具体操作交接保留在本机。Mac 专项仍有部分覆盖，Stash 真机验收未开始。所有历史有限样本均按原章节保留判定。
4. **历史交接**可按[最近进度](最近进度.md)、[续测记忆](续测记忆.md)、[接手提示词](接手提示词.txt)、[早期里程碑](../../milestones/20261219-Loon-in-progress.md)追溯。在本分支核对 [测试矩阵](../../tests/cases.yaml)、[测试结果](../../results/)、[采集脚本](../../device-tools/)和[截图](../../screenshots/)。旧记录中的待上传状态只描述当时的进度。

## 离线复核

使用 [GitHub 固定版本的源码 ZIP](https://codeload.github.com/ixxooxo-alt/proxy/zip/9daa3f92017b82c43df4c361eaca6b7ccad94d10)，保留其原始字节。SHA-256 为 `32311196625f9ae7b0115266aa8f937b79ae5696b2349ca89a44cca03dcba4cd`。在已装 Python 3.12、PyYAML 6.0.3 和 patch 的环境，从本审核分支根目录运行。输出目录须在克隆目录外且尚不存在。

```sh
src="$HOME/Downloads/source-9daa3f9.zip"
dest="$HOME/Downloads/astra-audit-offline-replay"
python3.12 -I -B device-tools/restore_audit_fixtures.py "$src" "$dest"
python3.12 -I -B "$dest/device-tools/continue_managed_docs_check.py" "$src"
# 如需重跑完整的 135 项回归，再执行下一行
python3.12 -I -B "$dest/device-tools/continue_managed_docs_check.py" "$src" --full
```

公开版补丁 1 和 6 在同一测试断言中用摘要表示公共解析器样例。其余 6 份与受测版本逐字节一致。4 个候选配置仅保存相对基线的 `.conf.delta.json` 差异。复核工具离线还原，验证每份补丁和配置的原始 SHA-256，不读取任何用户订阅。此次已核对还原的 12 个文件逐字节相等，复跑快速校验，结果见[公开复核记录](../../results/continue_public_replay.json)。原始全量回归结果与本次快速复核分别保存。

## 证据边界

- [公开截图索引](../../results/continue_public_screen_index.json)覆盖全部 1,178 张。重新编码去元数据，304 张追加遮挡。[续测采集记录](../../results/continue_capture.json)仅包含有原始时间登记的 803 张。其余截图未补造时间。公开 SHA-256 对应脱敏副本，历史测试结果中的原摘要仍对应本机证据。
- [交付清单](../../results/continue_public_manifest.json)按文件给出 SHA-256，覆盖相对基线的全部交付文件，清单自身除外。公开版报告的配置链接指向对应差异文件。
- 64 份历史脚本供代码复核。apple_lookup.py、dns_checks.py、dns_wall_time.py 中的解析器端点以无效占位替代。不要直接运行涉及设备、网络、归档或现场恢复的脚本。当前交接不授权改变手机或 Mac 配置、刷新订阅、重建报告或推送产品分支。
- 保留本机私有材料，包括原截图、原始会话片段、备份 ZIP、操作细节和旧版恢复及报告重写脚本。已核对测试矩阵及两份公开基线配置与此提交的 tests/cases.yaml、dist/loon/loon-jiakuan.conf、dist/stash/stash-jiakuan.yaml 一致。

