# Stash 七分组 172 节点逐条对照

11 月 28 日，同一台 iPhone、同一 Wi‑Fi、同一 Stash 5.0.0。两份配置都使用同一条节点订阅，订阅更新时间相同，期间没有刷新。以下是 Stash 对每个真实节点执行的 HTTP HEAD 与 UDP 连通性探测。耗时只显示通过的结果。延迟探测和真实网页、登录或播放对应不同的验收项。美国 11 家宽、日本 02 的真实网页因果对照见 [iPhone 验收报告](r22-iPhone-Loon-Stash-验收报告.md)。

北京时间完成时间为 MESL 21:04:27，r22 21:02:42。

| 分组 | 节点数 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | ---: | ---: | ---: | ---: | ---: |
| 香港 | 15 | 15 | 15 | 15 | 15 |
| 日本 | 12 | 12 | 1 | 12 | 1 |
| 韩国 | 5 | 5 | 5 | 5 | 5 |
| 台湾 | 9 | 9 | 9 | 8 | 8 |
| 新加坡 | 12 | 12 | 12 | 11 | 11 |
| 美国 | 14 | 14 | 0 | 12 | 0 |
| 其他地区 | 105 | 101 | 87 | 79 | 67 |
| 合计 | 172 | 168 | 129 | 142 | 107 |

按 HTTP HEAD 比较，两边均通过 126 个、仅 MESL 通过 42 个、仅 r22 通过 3 个、两边均失败 1 个。

## 香港

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇭🇰 香港 01 | 29 ms | 152 ms | 29 ms | 150 ms |
| 🇭🇰 香港 02 | 32 ms | 146 ms | 29 ms | 146 ms |
| 🇭🇰 香港 03 [0.3X] | 57 ms | 130 ms | 35 ms | 97 ms |
| 🇭🇰 香港 04 | 33 ms | 169 ms | 35 ms | 156 ms |
| 🇭🇰 香港 05 | 142 ms | 146 ms | 30 ms | 144 ms |
| 🇭🇰 香港 06 | 37 ms | 144 ms | 31 ms | 143 ms |
| 🇭🇰 香港 07 | 33 ms | 145 ms | 29 ms | 143 ms |
| 🇭🇰 香港 08 | 45 ms | 143 ms | 36 ms | 141 ms |
| 🇭🇰 香港 09 | 40 ms | 144 ms | 35 ms | 235 ms |
| 🇭🇰 香港 10 | 39 ms | 114 ms | 36 ms | 103 ms |
| 🇭🇰 香港 11 | 31 ms | 94 ms | 31 ms | 111 ms |
| 🇭🇰 香港 12 | 33 ms | 94 ms | 121 ms | 99 ms |
| 🇭🇰 香港 13 家宽 | 43 ms | 104 ms | 38 ms | 114 ms |
| 🇭🇰 香港 14 家宽 | 33 ms | 104 ms | 32 ms | 110 ms |
| 🇭🇰 香港 15 家宽 | 38 ms | 101 ms | 33 ms | 115 ms |

## 日本

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇯🇵 日本 01 [0.3X] | 86 ms | 131 ms | 88 ms | 142 ms |
| 🇯🇵 日本 02 | 73 ms | TLS 握手被对端重置 | 57 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 03 | 70 ms | TLS 握手被对端重置 | 66 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 04 | 66 ms | TLS 握手被对端重置 | 67 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 05 | 56 ms | TLS 握手被对端重置 | 55 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 06 | 62 ms | TLS 握手被对端重置 | 60 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 07 | 52 ms | TLS 握手被对端重置 | 92 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 08 家宽 | 133 ms | TLS 握手被对端重置 | 60 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 09 家宽 | 126 ms | TLS 握手被对端重置 | 55 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 10 家宽 | 60 ms | TLS 握手被对端重置 | 56 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 11 家宽 | 80 ms | TLS 握手被对端重置 | 69 ms | TLS 握手被对端重置 |
| 🇯🇵 日本 12 家宽 | 81 ms | TLS 握手被对端重置 | 74 ms | TLS 握手被对端重置 |

## 韩国

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇰🇷 韩国 01 | 397 ms | 382 ms | 191 ms | 285 ms |
| 🇰🇷 韩国 02 | 155 ms | 249 ms | 216 ms | 269 ms |
| 🇰🇷 韩国 03 家宽 | 96 ms | 175 ms | 98 ms | 134 ms |
| 🇰🇷 韩国 04 家宽 | 109 ms | 181 ms | 123 ms | 128 ms |
| 🇰🇷 韩国 05 家宽 | 166 ms | 160 ms | 93 ms | 141 ms |

## 台湾

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇨🇳 台湾 01 [0.3X] | 144 ms | 134 ms | 81 ms | 147 ms |
| 🇨🇳 台湾 02 | 75 ms | 147 ms | 80 ms | 164 ms |
| 🇨🇳 台湾 03 | 54 ms | 130 ms | 75 ms | 151 ms |
| 🇨🇳 台湾 04 | 100 ms | 136 ms | 130 ms | 147 ms |
| 🇨🇳 台湾 05 家宽 | 66 ms | 127 ms | UDP diagnosis timeout | UDP diagnosis timeout |
| 🇨🇳 台湾 06 家宽 | 93 ms | 132 ms | 61 ms | 145 ms |
| 🇨🇳 台湾 07 家宽 | 62 ms | 154 ms | 52 ms | 207 ms |
| 🇨🇳 台湾 08 家宽 | 62 ms | 140 ms | 56 ms | 133 ms |
| 🇨🇳 台湾 09 家宽 | 83 ms | 200 ms | 112 ms | 147 ms |

## 新加坡

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇸🇬 新加坡 01 [0.3X] | 69 ms | 68 ms | 69 ms | 69 ms |
| 🇸🇬 新加坡 02 | 68 ms | 134 ms | 63 ms | 67 ms |
| 🇸🇬 新加坡 03 | 62 ms | 71 ms | 66 ms | 71 ms |
| 🇸🇬 新加坡 04 | 61 ms | 74 ms | 63 ms | 73 ms |
| 🇸🇬 新加坡 05 | 59 ms | 77 ms | 62 ms | 76 ms |
| 🇸🇬 新加坡 06 | 61 ms | 70 ms | 63 ms | 96 ms |
| 🇸🇬 新加坡 07 | 70 ms | 80 ms | 69 ms | 75 ms |
| 🇸🇬 新加坡 08 | 125 ms | 76 ms | 62 ms | 74 ms |
| 🇸🇬 新加坡 09 | 99 ms | 73 ms | 60 ms | 153 ms |
| 🇸🇬 新加坡 10 | 77 ms | 75 ms | 62 ms | 92 ms |
| 🇸🇬 新加坡 11 | 62 ms | 75 ms | 66 ms | 73 ms |
| 🇸🇬 新加坡 12 家宽 | 262 ms | 75 ms | unexpected end of file | unexpected end of file |

## 美国

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇺🇸 美国 01 | 243 ms | TLS 握手被对端重置 | 160 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 02 | 155 ms | TLS 握手被对端重置 | 151 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 03 | 234 ms | TLS 握手被对端重置 | 150 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 04 | 161 ms | TLS 握手被对端重置 | 160 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 05 | 172 ms | TLS 握手被对端重置 | 152 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 06 | 165 ms | TLS 握手被对端重置 | 168 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 07 | 160 ms | TLS 握手被对端重置 | 205 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 08 | 138 ms | TLS 握手被对端重置 | 137 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 09 | 157 ms | TLS 握手被对端重置 | 158 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 10 家宽 | 833 ms | TLS 握手被对端重置 | 266 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 11 家宽 | 601 ms | TLS 握手被对端重置 | 276 ms | TLS 握手被对端重置 |
| 🇺🇸 美国 12 家宽 | 188 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇺🇸 美国 13 家宽 | 214 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇺🇸 美国 14 家宽 | 218 ms | TLS 握手被对端重置 | 286 ms | TLS 握手被对端重置 |

## 其他地区

| 节点 | MESL HTTP HEAD | r22 HTTP HEAD | MESL UDP | r22 UDP |
| --- | --- | --- | --- | --- |
| 🇲🇴 澳门 家宽 | 47 ms | 110 ms | 36 ms | 108 ms |
| 🇵🇭 菲律宾 01 | 127 ms | 161 ms | 90 ms | 116 ms |
| 🇵🇭 菲律宾 02 家宽 | 83 ms | 215 ms | unexpected end of file | unexpected end of file |
| 🇲🇾 马来西亚 01 家宽 | 319 ms | 193 ms | 93 ms | UDP diagnosis timeout |
| 🇲🇾 马来西亚 02 家宽 | 123 ms | 186 ms | unexpected end of file | unexpected end of file |
| 🇲🇾 马来西亚 03 家宽 | 95 ms | 139 ms | UDP diagnosis timeout | UDP diagnosis timeout |
| 🇹🇭 泰国 01 | 118 ms | 92 ms | 111 ms | 126 ms |
| 🇹🇭 泰国 02 家宽 | 113 ms | 145 ms | 109 ms | 119 ms |
| 🇮🇳 印度 01 | 探测超时 | 4460 ms | 291 ms | 636 ms |
| 🇮🇳 印度 02 | 166 ms | 214 ms | 199 ms | 163 ms |
| 🇮🇳 印度 03 | 187 ms | 218 ms | unexpected end of file | unexpected end of file |
| 🇮🇩 印度尼西亚 | 102 ms | 156 ms | 107 ms | 214 ms |
| 🇻🇳 越南 家宽 | 82 ms | 218 ms | 103 ms | 163 ms |
| 🇰🇭 柬埔寨 | 111 ms | 218 ms | 75 ms | 146 ms |
| 🇧🇩 孟加拉国 | 146 ms | 178 ms | 206 ms | 168 ms |
| 🇳🇵 尼泊尔 | 客户端报告失败 | 175 ms | unexpected end of file | unexpected end of file |
| 🇲🇳 蒙古国 家宽 | 89 ms | 250 ms | unexpected end of file | unexpected end of file |
| 🇲🇲 缅甸 | 87 ms | 223 ms | unexpected end of file | unexpected end of file |
| 🇱🇦 老挝 | 83 ms | 194 ms | unexpected end of file | unexpected end of file |
| 🇰🇵 朝鲜 | 215 ms | 249 ms | 318 ms | 303 ms |
| 🇦🇺 澳大利亚 01 家宽 | 165 ms | 163 ms | 206 ms | 163 ms |
| 🇦🇺 澳大利亚 02 家宽 | 190 ms | 213 ms | 183 ms | 185 ms |
| 🇦🇺 澳大利亚 03 家宽 | 165 ms | 154 ms | 198 ms | 155 ms |
| 🇳🇿 新西兰 家宽 | 177 ms | 282 ms | 177 ms | 177 ms |
| 🇨🇦 加拿大 01 家宽 | 146 ms | TLS 握手被对端重置 | 147 ms | TLS 握手被对端重置 |
| 🇨🇦 加拿大 02 家宽 | 167 ms | TLS 握手被对端重置 | 177 ms | TLS 握手被对端重置 |
| 🇲🇽 墨西哥 01 | 232 ms | TLS 握手被对端重置 | 229 ms | TLS 握手被对端重置 |
| 🇲🇽 墨西哥 02 家宽 | 362 ms | TLS 握手被对端重置 | 266 ms | TLS 握手被对端重置 |
| 🇧🇷 巴西 01 | 326 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇧🇷 巴西 02 | 407 ms | TLS 握手被对端重置 | 415 ms | TLS 握手被对端重置 |
| 🇭🇳 洪都拉斯 | 333 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇨🇱 智利 | 344 ms | TLS 握手被对端重置 | 338 ms | TLS 握手被对端重置 |
| 🇦🇷 阿根廷 家宽 | 415 ms | TLS 握手被对端重置 | 411 ms | TLS 握手被对端重置 |
| 🇺🇾 乌拉圭 家宽 | 459 ms | TLS 握手被对端重置 | 374 ms | TLS 握手被对端重置 |
| 🇬🇫 法属圭亚那 | 364 ms | TLS 握手被对端重置 | 360 ms | TLS 握手被对端重置 |
| 🇨🇴 哥伦比亚 | 271 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇪🇨 厄瓜多尔 家宽 | 279 ms | TLS 握手被对端重置 | 279 ms | TLS 握手被对端重置 |
| 🇵🇪 秘鲁 | 319 ms | TLS 握手被对端重置 | 330 ms | TLS 握手被对端重置 |
| 🇧🇴 玻利维亚 | 360 ms | TLS 握手被对端重置 | unexpected end of file | TLS 握手被对端重置 |
| 🇩🇪 德国 01 | 193 ms | 187 ms | 276 ms | 202 ms |
| 🇩🇪 德国 02 | 199 ms | 202 ms | 242 ms | 193 ms |
| 🇩🇪 德国 03 | 182 ms | 195 ms | 179 ms | 260 ms |
| 🇩🇪 德国 04 家宽 | 客户端报告失败 | 客户端报告失败 | unexpected end of file | unexpected end of file |
| 🇬🇧 英国 01 | 199 ms | 223 ms | 244 ms | 233 ms |
| 🇬🇧 英国 02 | 211 ms | 290 ms | 199 ms | 274 ms |
| 🇬🇧 英国 03 家宽 | 222 ms | 探测超时 | unexpected end of file | unexpected end of file |
| 🇬🇧 英国 04 家宽 | 286 ms | 290 ms | 300 ms | 271 ms |
| 🇫🇷 法国 01 | 284 ms | 198 ms | 210 ms | 213 ms |
| 🇫🇷 法国 02 | 208 ms | 283 ms | 207 ms | 843 ms |
| 🇫🇷 法国 03 家宽 | 238 ms | 300 ms | unexpected end of file | unexpected end of file |
| 🇳🇱 荷兰 | 196 ms | 182 ms | 195 ms | 217 ms |
| 🇪🇸 西班牙 | 246 ms | 221 ms | 291 ms | 288 ms |
| 🇮🇪 爱尔兰 | 211 ms | 216 ms | 266 ms | 294 ms |
| 🇮🇹 意大利 | 243 ms | 探测超时 | 288 ms | 235 ms |
| 🇱🇺 卢森堡 | 206 ms | 190 ms | 199 ms | 203 ms |
| 🇨🇭 瑞士 | 211 ms | 192 ms | 205 ms | 190 ms |
| 🇩🇰 丹麦 | 224 ms | 234 ms | 209 ms | 224 ms |
| 🇫🇮 芬兰 | 270 ms | 240 ms | 287 ms | 201 ms |
| 🇸🇪 瑞典 | 202 ms | 226 ms | 276 ms | 208 ms |
| 🇳🇴 挪威 | 296 ms | 252 ms | 217 ms | 254 ms |
| 🇦🇹 奧地利 | 208 ms | 227 ms | 208 ms | 271 ms |
| 🇨🇿 捷克 家宽 | 218 ms | 243 ms | 264 ms | 204 ms |
| 🇦🇲 亚美尼亚 | 248 ms | 347 ms | unexpected end of file | unexpected end of file |
| 🇸🇮 斯洛文尼亚 | 235 ms | 266 ms | 212 ms | 233 ms |
| 🇭🇷 克罗地亚 | 302 ms | 209 ms | 212 ms | 249 ms |
| 🇮🇸 冰岛 | 269 ms | 263 ms | 281 ms | 282 ms |
| 🇹🇷 土耳其 家宽 | 262 ms | 231 ms | unexpected end of file | unexpected end of file |
| 🇧🇪 比利时 | 206 ms | 178 ms | 200 ms | 300 ms |
| 🇵🇹 葡萄牙 | 247 ms | 256 ms | 251 ms | 255 ms |
| 🇵🇱 波兰 | 206 ms | 265 ms | 270 ms | 210 ms |
| 🇱🇹 立陶宛 | 233 ms | 241 ms | unexpected end of file | unexpected end of file |
| 🇪🇪 爱沙尼亚 | 256 ms | 225 ms | 296 ms | 235 ms |
| 🇱🇻 拉脫维亚 | 286 ms | 360 ms | unexpected end of file | unexpected end of file |
| 🇭🇺 匈牙利 | 249 ms | 321 ms | 299 ms | 300 ms |
| 🇷🇺 俄罗斯 | 探测超时 | 281 ms | 342 ms | 231 ms |
| 🇺🇦 乌克兰 | 268 ms | 279 ms | 299 ms | 230 ms |
| 🇲🇩 摩尔多瓦 | 236 ms | 272 ms | 227 ms | 223 ms |
| 🇷🇴 罗马尼亚 | 286 ms | 261 ms | 285 ms | 247 ms |
| 🇧🇬 保加利亚 | 252 ms | 245 ms | 263 ms | 259 ms |
| 🇷🇸 塞尔维亚 | 237 ms | 252 ms | 244 ms | 238 ms |
| 🇲🇰 北马其顿 | 225 ms | 216 ms | 251 ms | 235 ms |
| 🇮🇶 伊拉克 | 333 ms | 381 ms | 380 ms | 399 ms |
| 🇬🇷 希腊 | 266 ms | 249 ms | 283 ms | 228 ms |
| 🇲🇹 马耳他 | 249 ms | 287 ms | 251 ms | 299 ms |
| 🇮🇱 以色列 | 257 ms | 314 ms | 253 ms | 305 ms |
| 🇹🇿 坦桑尼亚 | 345 ms | 443 ms | unexpected end of file | unexpected end of file |
| 🇦🇿 阿塞拜疆 | 325 ms | 367 ms | 264 ms | 321 ms |
| 🇪🇬 埃及 | 280 ms | 1827 ms | 378 ms | 308 ms |
| 🇦🇪 迪拜 | 154 ms | 219 ms | unexpected end of file | unexpected end of file |
| 🇸🇦 沙特阿拉伯 | 361 ms | 422 ms | unexpected end of file | unexpected end of file |
| 🇺🇿 乌茲別克 | 366 ms | 299 ms | 353 ms | 271 ms |
| 🇰🇿 哈萨克 家宽 | 142 ms | 274 ms | 378 ms | 211 ms |
| 🇶🇦 卡塔尔 | 158 ms | 286 ms | unexpected end of file | unexpected end of file |
| 🇹🇯 塔吉克 | 314 ms | 380 ms | 386 ms | 275 ms |
| 🇵🇰 巴基斯坦 | 433 ms | 371 ms | 285 ms | 351 ms |
| 🇧🇭 巴林 家宽 | 161 ms | 277 ms | unexpected end of file | unexpected end of file |
| 🇩🇿 阿尔及利亚 | 356 ms | 747 ms | unexpected end of file | unexpected end of file |
| 🇳🇬 尼日利亚 01 | 448 ms | 397 ms | 520 ms | 475 ms |
| 🇳🇬 尼日利亚 02 | 416 ms | 748 ms | 503 ms | 815 ms |
| 🇪🇹 埃塞俄比亚 家宽 | 301 ms | 775 ms | unexpected end of file | unexpected end of file |
| 🇦🇴 安哥拉 | 382 ms | 474 ms | 380 ms | 521 ms |
| 🇰🇪 肯尼亚 | 843 ms | 471 ms | 359 ms | 350 ms |
| 🇿🇦 南非 | 375 ms | 370 ms | 371 ms | 379 ms |
| 🇬🇱 格陵兰岛 | 240 ms | 225 ms | 3551 ms | 3060 ms |
| 🇦🇶 南极洲 | 211 ms | 222 ms | 215 ms | 224 ms |
