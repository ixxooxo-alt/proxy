# fix/ 使用说明（2026.12.22-1 / 提交 112ad17）

- **唯一推荐合入的源码补丁**：`T01-v2-source.patch`
  - 修复问题：移除 `generator/emit_loon.py` 中 `[Mitm]` 段下的空 `hostname = ` 行（该空行会触发 Loon Mac `0.6.0 (1030)` CLI 切换配置时返回 `mitm_disabled`），并新增 `tests/test_loon_mac_profile.py` 回归测试。
  - 在基线 `112ad17` 上已通过 `git apply --check` 及 `586` 项全量回归（0 失败，3 跳过，1 个未改基线 macOS `Errno 49` 报错）。
- **对应生成产物对照**：`T01-v2-generated.patch`（5 份 Loon 配置及 `dist/manifest.json` 的 diff，按需参考；合入 `T01-v2-source.patch` 后直接运行 `python3 build.py` 即可得到一致结果）。
- **历史首版（严禁叠加）**：`T01-loon-empty-hostname.patch` 与 `T01-generated.patch` 仅作为调查过程留档，它们只改了 2 份配置并会导致一致性测试失败，**切勿与 V2 补丁叠加应用**。
