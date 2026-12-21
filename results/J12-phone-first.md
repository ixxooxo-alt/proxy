# J12 · Loon iPhone 冷启动一轮

2026-12-20。Wi-Fi。选择国外默认 → 香港，香港·手动为香港 04。点击灯泡断开，在应用切换器确认划掉 Loon，等待超过 10 秒再打开，确认灯泡未亮。用点击连接按钮的时刻作零点。镜像控制端记时 01:10:17。重连再次出现既有的 CA 提示，未安装或信任证书。切到上一张 Chrome 无痕测试页，使用刷新快捷键。

| 自点连接起（秒） | 出口 | 可见请求与末级 | 累计上传 / 下载（KB） | 页面 | 记录 |
|---:|---|---|---|---|---|
| 9.3 | HK，HKG | #222 香港 04，前四次合查 | — | [图 10](../screenshots/J12-Loon-iPhone-10.png) | [图 3](../screenshots/J12-Loon-iPhone-3.png) |
| 28.7 | HK，HKG | #222 香港 04，前四次合查 | — | [图 11](../screenshots/J12-Loon-iPhone-11.png) | [图 3](../screenshots/J12-Loon-iPhone-3.png) |
| 60.1 | HK，HKG | #222 香港 04，前四次合查 | — | [图 12](../screenshots/J12-Loon-iPhone-12.png) | [图 3](../screenshots/J12-Loon-iPhone-3.png) |
| 88.8 | HK，HKG | #222 香港 04，前四次合查 | — | [图 13](../screenshots/J12-Loon-iPhone-13.png) | [图 3](../screenshots/J12-Loon-iPhone-3.png) |
| 120.4 | HK，HKG | #222 香港 04，页可能未更新 | 2.82 / 8.16 | [图 14](../screenshots/J12-Loon-iPhone-14.png) | [图 4](../screenshots/J12-Loon-iPhone-4.png) |
| 149.6 | HK，HKG | #222 香港 04 | 3.26 / 10.07 | [图 15](../screenshots/J12-Loon-iPhone-15.png) | [图 5](../screenshots/J12-Loon-iPhone-5.png) |
| 180.3 | HK，HKG | #222 香港 04 | 3.47 / 10.98 | [图 16](../screenshots/J12-Loon-iPhone-16.png) | [图 6](../screenshots/J12-Loon-iPhone-6.png) |
| 211.1 | HK，HKG | #222 香港 04 | 3.69 / 11.88 | [图 17](../screenshots/J12-Loon-iPhone-17.png) | [图 7](../screenshots/J12-Loon-iPhone-7.png) |
| 241.3 | HK，HKG | #222 香港 04 | 3.91 / 12.79 | [图 18](../screenshots/J12-Loon-iPhone-18.png) | [图 8](../screenshots/J12-Loon-iPhone-8.png) |
| 269.9 | HK，HKG | #222 香港 04 | 4.13 / 13.70 | [图 19](../screenshots/J12-Loon-iPhone-19.png) | [图 9](../screenshots/J12-Loon-iPhone-9.png) |
| 301.1 | HK，HKG | 过滤无结果，末级未知 | — | [图 20](../screenshots/J12-Loon-iPhone-20.png) | [图 23](../screenshots/J12-Loon-iPhone-23.png) |
| 330.2 | HK，HKG | 过滤无结果，末级未知 | — | [图 21](../screenshots/J12-Loon-iPhone-21.png) | [图 24](../screenshots/J12-Loon-iPhone-24.png) |
| 359.4 | HK，HKG | 过滤无结果，末级未知 | — | [图 22](../screenshots/J12-Loon-iPhone-22.png) | [图 25](../screenshots/J12-Loon-iPhone-25.png) |
| 约 425，新标签 | HK，HKG | #593 香港 04 | 2.43 / 5.52 | [图 26](../screenshots/J12-Loon-iPhone-26.png) | [图 27](../screenshots/J12-Loon-iPhone-27.png) |

[原始计时](J12-phone-first.json) · 断开 [图 1](../screenshots/J12-Loon-iPhone-1.png) · 连接 [图 2](../screenshots/J12-Loon-iPhone-2.png)

读数由镜像端计时，手机请求时间与操作端时钟相差约 26 秒。第 9.3 秒为发出刷新操作的时刻，不能精确到首包。13 张网页截图只保留必要的地区行。每次对比页面时间戳的渲染是否变化，仅记录变化像素计数，不记录原值或地址。

同一标签多次刷新会复用连接。首次集中检查只看到 #222，随后重新进请求列表后累计下载持续增加。打开着的请求搜索视图曾显示旧值，故刷新后每次先返回再搜索。接近第 5 分钟，搜索结果变空，未见这足以证明列表只保留 5 分钟的设置或文档。最后三次只能确认页面，不能认定实际节点。额外开新无痕标签后出现 #593，末级仍为香港 04。不能把同一次连接算为 13 个独立样本。
