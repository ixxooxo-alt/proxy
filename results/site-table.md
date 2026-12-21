# 2026.12.19-1 · Mac 首页、业务及局域网

每个域名只访问根路径，不登录，不自动跳转。只以对应请求匹配的组和末级为依据。网页错误和分流错误分开。等待首字节为本机 curl 计时，单位为秒，不等于浏览器完整渲染。

## sites-20261220-020341.json

| 站点 | 要求 | 编号 | 规则类型 | 实际路径 | 组匹配 | 网页状态 | 首字节 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| claude.ai | Claude | 480144 | DOMAIN-SUFFIX | Claude ▶ 新加坡家宽 ▶ 新加坡家宽·手动 ▶ 🇸🇬 新加坡 12 家宽 | 相符 | 403 | 0.443656 |
| claude.com | Claude | 480146 | DOMAIN-SUFFIX | Claude ▶ 新加坡家宽 ▶ 新加坡家宽·手动 ▶ 🇸🇬 新加坡 12 家宽 | 相符 | 200 | 0.290051 |
| js.stripe.com | Claude | 480148 | DOMAIN-SUFFIX | Claude ▶ 新加坡家宽 ▶ 新加坡家宽·手动 ▶ 🇸🇬 新加坡 12 家宽 | 相符 | 403 | 0.81216 |
| chatgpt.com | OpenAI | 480149 | DOMAIN-SUFFIX | OpenAI ▶ 台湾·无港 ▶ 台湾·手动 ▶ 🇨🇳 台湾 01 [0.3X] | 相符 | 200 | 0.496861 |
| gemini.google.com | Google AI | 480150 | DOMAIN | Google AI ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.3913 |
| grok.com | Grok | 480159 | DOMAIN-SUFFIX | Grok ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 403 | 0.328173 |
| www.google.com | Google | 480163 | DOMAIN-SUFFIX | Google ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.453793 |
| www.youtube.com | YouTube | 480166 | DOMAIN-SUFFIX | YouTube ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.38318 |
| www.netflix.com | Netflix | 480168 | DOMAIN-SUFFIX | Netflix ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 302 | 1.017087 |
| open.spotify.com | Spotify | 480170 | DOMAIN-SUFFIX | Spotify ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.439964 |
| www.tiktok.com | TikTok | 480173 | DOMAIN-SUFFIX | TikTok ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.88396 |
| x.com | X | 480175 | DOMAIN-SUFFIX | X ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.240567 |
| www.instagram.com | Meta 社交 | 480182 | DOMAIN-SUFFIX | Meta 社交 ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.506315 |
| www.reddit.com | Reddit | 480185 | DOMAIN-SUFFIX | Reddit ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.382234 |
| telegram.org | Telegram | 480198 | DOMAIN-SUFFIX | Telegram ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.820233 |
| outlook.live.com | Microsoft | 480227 | DOMAIN-SUFFIX | Microsoft ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 301 | 0.493333 |
| github.com | GitHub | 480261 | DOMAIN-SUFFIX | GitHub ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.252813 |
| registry.npmjs.org | 开发下载 | 480286 | DOMAIN-SUFFIX | 开发下载 ▶ 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.336762 |
| abema.tv | Abema | 480304 | DOMAIN-SUFFIX | Abema ▶ 日本 ▶ 日本·手动 ▶ 🇯🇵 日本 01 [0.3X] | 相符 | 200 | 1.146757 |
| ani.gamer.com.tw | Bahamut | 480327 | DOMAIN-SUFFIX | Bahamut ▶ 台湾 ▶ 台湾·手动 ▶ 🇨🇳 台湾 01 [0.3X] | 相符 | 200 | 0.612646 |
| www.paypal.com | PayPal | 480363 | DOMAIN-SUFFIX | PayPal ▶ 美国家宽 ▶ 美国家宽·手动 ▶ 🇺🇸 美国 10 家宽 | 相符 | 302 | 1.228286 |
| www.apple.com | Apple | 480397 | DOMAIN-SUFFIX | Apple ▶ 国内直连 ▶ DIRECT | 相符 | 200 | 0.421737 |
| en.wikipedia.org | 国外默认 | 480427 | FINAL | 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 301 | 0.502103 |
| www.cloudflare.com | 国外默认 | 480456 | FINAL | 国外默认 ▶ 香港 ▶ 香港·手动 ▶ 🇭🇰 香港 01 | 相符 | 200 | 0.220211 |
| app-measurement.com | 广告拦截 | 480478 | DOMAIN-SUFFIX | 广告拦截 ▶ REJECT | 相符 | 0 | 0.0 |
| www.baidu.com | 直连 | 480491 | GEOIP, DIRECT | DIRECT | 相符 | 200 | 0.16897 |
| www.bilibili.com | 直连 | 480505 | DOMAIN-SUFFIX, DIRECT | DIRECT | 相符 | 200 | 0.289976 |
| www.zhihu.com | 直连 | 480521 | GEOIP, DIRECT | DIRECT | 相符 | 302 | 0.336496 |
| www.jd.com | 直连 | 480543 | GEOIP, DIRECT | DIRECT | 相符 | 200 | 0.207185 |
| LAN gateway | 直连 | — | — | — | 未取得 | 200 | 0.301268 |

