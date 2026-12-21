# 机场分流版、日常配置与家宽版的脱敏对照

仅供审阅，不能导入。统计基于 Mac Loon 保存后的本机文件。订阅、DoH 的专用路径、远程规则地址、证书和设备信息均不导出。表中的行号是各自文件的物理行号。

| 参数 | 机场新版 | 日常版 | 家宽版 |
|---|---|---|---|
| dns-server | 与家宽版相同，阿里和腾讯（L4） | 与家宽版相同，阿里和腾讯（L4） | 与家宽版相同，阿里和腾讯（L14） |
| doh-server | 机场专用、机场专用（L5） | 机场专用、公共、公共（L5） | 公共、公共（L15） |
| ip-mode | dual（L6） | prefer-v4（L6） | v4-only（L13） |
| interface-mode | auto（L13） | auto（L13） | auto（L24） |
| test-timeout | 5（L12） | 5（L12） | 5（L25） |
| proxy-test-url | 与机场新版相同（L10） | 与机场新版相同（L10） | 与家宽版相同（L27） |
| internet-test-url | 与机场新版相同（L11） | 与机场新版相同（L11） | 与家宽版相同（L28） |
| hijack-dns | 未指定 | 未指定 | 4 项（L32） |
| sni-sniffing | 未指定 | 未指定 | true（L16） |
| disable-stun | 未指定 | 未指定 | false（L17） |
| udp-fallback-mode | 未指定 | 未指定 | REJECT（L20） |
| disconnect-on-policy-change | 未指定 | 未指定 | false（L26） |
| real-ip | 9 项（L14） | 9 项（L14） | 15 项（L31） |
| bypass-tun | 14 项（L3） | 14 项（L3） | 13 项（L30） |
| skip-proxy | 20 项（L2） | 20 项（L2） | 9 项（L29） |
| remote proxy 条目数 | 1 | 1 | 1 |
| remote filter 条目数 | 0 | 0 | 39 |
| proxy group 条目数 | 31 | 31 | 79 |
| remote rule 条目数 | 42 | 42 | 2 |
| rule 条目数 | 17 | 17 | 999 |
| 节点订阅所在行 | 17 | 17 | 53 |
| 订阅 server-dns | 未指定 | 未指定 | 与普通 DNS 相同 |
| 订阅 udp | default | default | true |
| 订阅 block-quic | default | default | true |
| 订阅 fast-open | default | default | false |
| 订阅 vmess-aead | true | true | true |
| 订阅 skip-cert-verify | default | default | default |
| 订阅 enabled | true | true | true |
| 订阅 flexible-sni | false | false | false |

家宽版公开文件的第 51 行只显式设置了 udp、fast-open、vmess-aead、enabled、server-dns。本机保存后的订阅行还包含 block-quic、skip-cert-verify 和 flexible-sni，不能把这些新增字段直接归为维护方写入。

## 机场新版的策略组顺序

列出可公开的组名、类型、成员顺序和部分时间参数，省略图标、测试目标和全部网址。机场版仅作对照。DIRECT 作为备选不代表实测请求使用了直连。

| 行号 | 名称 | 类型及成员顺序 |
|---|---|---|
| 20 | Proxy | select → Fallback → Auto → MESL |
| 21 | AI | select → Proxy → Auto → Fallback → MESL |
| 22 | Apple | select → DIRECT → Proxy → Auto → Fallback → MESL |
| 23 | Microsoft | select → DIRECT → Proxy → Auto → Fallback → MESL |
| 24 | Paypal | select → DIRECT → Proxy → Auto → Fallback → MESL |
| 25 | Bilibili | select → DIRECT → Proxy → Auto → Fallback → MESL |
| 26 | TikTok | select → Proxy → Auto → Fallback → DIRECT → MESL |
| 27 | Google | select → Proxy → Auto → Fallback → MESL |
| 28 | Steam | select → Proxy → Auto → Fallback → DIRECT → MESL |
| 29 | Spotify | select → Proxy → Auto → Fallback → DIRECT → MESL |
| 30 | Facebook | select → Proxy → Auto → Fallback → MESL |
| 31 | Discord | select → Proxy → Auto → Fallback → MESL |
| 32 | Telegram | select → Proxy → Auto → Fallback → MESL |
| 33 | Line | select → Proxy → Auto → Fallback → MESL |
| 34 | Linkedin | select → Proxy → Auto → Fallback → MESL |
| 35 | Whatsapp | select → Proxy → Auto → Fallback → MESL |
| 36 | Reddit | select → Proxy → Auto → Fallback → MESL |
| 37 | Instagram | select → Proxy → Auto → Fallback → MESL |
| 38 | Twitter | select → Proxy → Auto → Fallback → MESL |
| 39 | Netflix | select → Proxy → Auto → Fallback → MESL |
| 40 | Disney | select → Proxy → Auto → Fallback → MESL |
| 41 | PrimeVideo | select → Proxy → Auto → Fallback → MESL |
| 42 | Twitch | select → Proxy → Auto → Fallback → MESL |
| 43 | HBO | select → Proxy → Auto → Fallback → MESL |
| 44 | Abema | select → Proxy → Auto → Fallback → MESL |
| 45 | 動畫瘋 | select → Proxy → Auto → Fallback → MESL |
| 46 | Dazn | select → Proxy → Auto → Fallback → MESL |
| 47 | BBC | select → Proxy → Auto → Fallback → MESL |
| 48 | Final | select → Proxy → Auto → Fallback → DIRECT → MESL |
| 49 | Auto | MESL → interval = 600 → tolerance = 50 |
| 50 | Fallback | fallback → MESL → interval = 600 → max-timeout = 3000 |

## 机场新版的本地规则

域名和网段已省略。

| 行号 | 类型 | 动作 | no-resolve |
|---|---|---|---|
| 53 | DOMAIN-SUFFIX | DIRECT | 无 |
| 54 | DOMAIN-SUFFIX | Proxy | 无 |
| 55 | DOMAIN-SUFFIX | Proxy | 无 |
| 56 | IP-CIDR | DIRECT | 有 |
| 57 | IP-CIDR | DIRECT | 有 |
| 58 | IP-CIDR | DIRECT | 有 |
| 59 | IP-CIDR | DIRECT | 有 |
| 60 | IP-CIDR | DIRECT | 有 |
| 61 | IP-CIDR | DIRECT | 有 |
| 62 | IP-CIDR | DIRECT | 有 |
| 63 | IP-CIDR | DIRECT | 有 |
| 64 | IP-CIDR | DIRECT | 有 |
| 65 | IP-CIDR6 | DIRECT | 有 |
| 66 | IP-CIDR6 | DIRECT | 有 |
| 67 | IP-CIDR6 | DIRECT | 有 |
| 68 | GEOIP | DIRECT | 无 |
| 69 | FINAL | Final | 无 |

## 机场新版的远程规则标签

| 行号 | 规则名 | 策略 | 启用 |
|---|---|---|---|
| 72 | Apple_cn | DIRECT | true |
| 73 | Microsoft_cn | DIRECT | true |
| 74 | Openai | AI | true |
| 75 | Claude | AI | true |
| 76 | AppleIntelligence | AI | true |
| 77 | Perplexity | AI | true |
| 78 | Cursor | AI | true |
| 79 | Ai_other | AI | true |
| 80 | Microsoft | Microsoft | true |
| 81 | Apple | Apple | true |
| 82 | Netflix | Netflix | true |
| 83 | PrimeVideo | PrimeVideo | true |
| 84 | Spotify | Spotify | true |
| 85 | Tiktok | TikTok | true |
| 86 | Disney | Disney | true |
| 87 | Google | Google | true |
| 88 | Youtube | Google | true |
| 89 | Bilibili | Bilibili | true |
| 90 | Abema | Abema | true |
| 91 | BBC | BBC | true |
| 92 | Dazn | Dazn | true |
| 93 | Bahamut | 動畫瘋 | true |
| 94 | HBO | HBO | true |
| 95 | Facebook | Facebook | true |
| 96 | Line | Line | true |
| 97 | Linkedin | Linkedin | true |
| 98 | Whatsapp | Whatsapp | true |
| 99 | Telegram | Telegram | true |
| 100 | Reddit | Reddit | true |
| 101 | Instagram | Instagram | true |
| 102 | Twitter | Twitter | true |
| 103 | Discord | Discord | true |
| 104 | Steam | Steam | true |
| 105 | Paypal | Paypal | true |
| 106 | Twitch | Twitch | true |
| 107 | PikPak | Proxy | true |
| 108 | Pornhub | Proxy | true |
| 109 | Other | Proxy | true |
| 110 | Direct | DIRECT | true |
| 111 | Hijacking | REJECT | true |
| 112 | Privacy | REJECT | true |
| 113 | Advertising | REJECT | true |
