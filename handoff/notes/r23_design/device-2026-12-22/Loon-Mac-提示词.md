# 真机测试任务：Mac 上的 Loon（配置 2026.12.22-1）

整份读完再动手。你只负责**这台 Mac 上的 Loon**。iPhone 上的 Loon、Stash、FlClash、圈叉由别的 AI 同时在测。

| 谁 | 做什么 |
|---|---|
| 使用者 | 配置是给这个人用的，不是技术人员。用简体中文说话，先说结论 |
| 维护方 | 写这份配置的 AI。没有真机，靠你的报告和补丁来改 |
| 你 | 在真机上测清楚，发现问题试着修好，交回报告和补丁 |

**一句话目标：Claude 在任何情况下都不直连、不走香港；别的网站能用、国内网站不变慢就行。**

**上一版（2026.12.21-1）测到一半的，先停下，不要再用旧版往下测。** 已经测完的那一半，照第 10 节的格式先交回来，写明用的是哪一版。没测的，直接用新版接着测。哪些要重测，看第 4 节。

## 1. 使用者要什么，每一条的目的

先读懂这一节。后面每一项测试，都是在验证这里的某一条。你想到别的测法，能证明或推翻其中一条的，也可以测。

**两份配置**：
- **家宽版**：每个地区会在本地区里自动换节点。“家宽”是出口为住宅宽带的节点。Claude、PayPal 对机房地址查得严，住宅地址不容易被当成代理，所以这两个只用家宽节点。
- **简易版**：全部手动，点哪个节点就用哪个，不自动换。

### 1.1 第一目标：Claude（有一条做不到，这份配置就不合格）

| 编号 | 要求 | 目的 |
|---|---|---|
| A1 | **Claude 永远不直连。** 选的地区全挂了，Claude 就打不开 | Claude 不对中国大陆开放。从国内地址连过去一次，账号就可能被限制。宁可打不开，也不能漏 |
| A2 | **Claude 不走香港，也不自动跳到别的地区。** 换地区只由使用者自己点 | Claude 也不对香港开放。同一个账号一会儿在这个国家、一会儿在那个国家，容易触发风控 |
| A3 | **Claude 的网址不交给国内的 DNS 服务器去查** | 一交出去，国内 DNS 就知道在用 Claude，还可能给回错误的地址 |
| A4 | **IPv6 不泄露** | 有的网络同时有 IPv4 和 IPv6。只管住 IPv4 的话，连接会从 IPv6 绕开代理，露出国内地址 |
| A5 | Claude 网页、App 用到的第三方网址（Stripe 付款、Intercom 客服、hCaptcha 人机验证等）也走 Claude 组 | 同一次使用里，一部分请求从新加坡出去、一部分从香港出去，对方看得出来 |
| A6 | Claude 组只有五个选项。家宽版：新加坡家宽（默认）、台湾家宽、日本家宽、美国家宽、韩国家宽。简易版：同样顺序的五个地区 | 只留 Claude 开放的地区。选项里没有直连、香港、国外默认、其他地区，点错了也不会漏 |
| A7 | **按程序分流**：Claude 的程序（桌面版、Claude Code）发出的连接，不管去哪里都走 Claude 组。Loon 只有 Mac 能做到，FlClash 在 Windows、Mac、安卓上都能，iPhone 做不到 | 网址清单列不全，程序会连到没列进去的网址；按程序抓就不会漏 |

每台设备各选各的地区，例如 Mac 上选台湾、iPhone 上选新加坡，互不影响。

### 1.2 放宽的（看到了记下来就行，不算不通过）

| 情况 | 为什么放宽 |
|---|---|
| Claude 以外的组偶尔直连、偶尔用国内 DNS、分流不太准 | 使用者的原话：“其他网站偶尔直连一下其实无关紧要” |
| 国内网站偶尔用到国外 DNS | 只要没有明显变慢就行 |
| 个别程序因为“拦 53 端口”打不开（第 2 节） | 这是为了 A3 主动付的代价，使用者说不算 bug |

### 1.3 其他要求

| 编号 | 要求 | 目的 |
|---|---|---|
| B1 | 国内网站、国内 App 直连，不变慢 | 天天用。绕到国外再回来会慢，还可能被当成异地登录 |
| B2 | 家宽版：先用在“X·手动”里点的节点；它挂了，自动换成同地区下一个能用的；它好了再换回来。每 5 分钟测一次 | 不用守着手动换。测得更勤会费流量、费电 |
| B3 | 家宽版里 Claude、PayPal 以外的业务：选的地区整个挂了，按 香港→台湾→日本→新加坡→韩国→美国→其他地区 轮到下一个 | 这些业务，能用比在哪个地区重要 |
| B4 | OpenAI：家宽版默认台湾，自动换的时候跳过香港。简易版默认日本，香港、直连留着可以手动选 | OpenAI 也不对香港开放 |
| B5 | PayPal：家宽版只用美国家宽。简易版默认用“PayPal·美国固定”里点的那个节点 | PayPal 对地址变化很敏感，要固定在一个国家 |
| B6 | Apple、Apple Music/TV、Apple Push、Apple AI、Bilibili 港澳台默认国内直连，可以手动改选国外 | 苹果的服务在国内直连更快；要看外区内容时再手动切 |
| B7 | 简易版全手动：选的节点挂了就连不上，要自己点别的 | 完全自己掌握走哪个节点 |
| B8 | 重启、更新订阅、更新配置以后，手动选过的还在；更新配置不能冲掉订阅 | 重选、重填很麻烦。Claude 的选择要是丢了，会悄悄换地区 |
| B9 | 订阅链接、节点地址、密码不出现在任何报告、截图、仓库里 | 仓库是公开的 |

### 1.4 配置管不到的（不是配置写错，但要测出来告诉使用者）

App 没开、崩溃、正在断开重连的那几秒，流量会直接从运营商出去，Claude 也一样。配置文件管不了这个。要测的是：这样的空档有多长；App 或系统里有没有“一直开着”“自动重连”一类的开关，叫什么、在哪里。

## 2. 配置里是怎么做的

规则从上到下的顺序：局域网 → 拦 53 端口 → Claude 的程序 → 例外和广告 → 各业务的网址 → 国内 → 剩下的都走“国外默认”。

| 要求 | 做法 | 在配置文件里搜 |
|---|---|---|
| A1、A2 | Claude 组只能选五个地区。每个地区的组，最后都有一个连不上的假节点（叫“占位节点”）。真节点都没了就停在它上面，结果是打不开 | `Claude = select`、`无可用节点` |
| A3 | Claude 的网址在规则里写明了，命中以后交给节点那头去查地址，本机不查。程序自己去连别人的 53 端口（查 DNS 用的端口），一律拒绝；局域网里的路由器除外 | `DEST-PORT,53,REJECT` |
| A4 | 只用 IPv4；虚拟网卡也接管 IPv6，这样直接连 IPv6 的程序也会进 Loon，再被拒绝 | `ip-mode`、`ipv6-vif` |
| A5 | Stripe、Intercom、hCaptcha 等网址写进了 Claude 组 | `,Claude` |
| A7 | 三条按程序的规则：名字以 claude 开头的程序；装在 Claude.app 里面的所有程序；官方脚本装的 Claude Code | `PROCESS-NAME` |
| B2 | “台湾家宽”这样的组会自动换：先是“台湾家宽·手动”，再是本地区的家宽、蜂窝、星链节点，最后是占位 | `台湾家宽 = fallback` |

**已经知道的现象，不用当问题报**：
- 换了地区以后，已经开着的连接几分钟内还走原来的节点（使用者定的，不强制断开）。所以每次判断都要用新连接。
- 真的连到占位节点时，要等 10–50 秒才失败。
- “X·手动”里点的节点好了以后，要等下一次测速（最多 5 分钟）才换回去。
- `challenges.cloudflare.com`（Cloudflare 人机验证）走“国外默认”，不走 Claude 组。要不要改，等使用者决定。
- 在**浏览器**里用 Claude，只按网址分流，不按程序。
- 使用者的机场现在只有 1 个新加坡家宽节点（12 号）。它挂了，Claude 就打不开，要自己换地区。这是按 A2 设计的。
- 文件名里没有 `-jiakuan`、`-simple` 的是“完整版”，不在这次的范围。

## 3. 测哪两个文件

| 版本 | 地址 | SHA-256 |
|---|---|---|
| 家宽版（先测） | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/112ad1722951018a7f1c0cca1fe5cf9662601b12/dist/loon/loon-jiakuan.conf` | `dae7dcada6428eb9a707ee3966a602bdeaf914311a116f5eabad9883d8bdbd39` |
| 简易版 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/112ad1722951018a7f1c0cca1fe5cf9662601b12/dist/loon/loon-simple.conf` | `b4319285a65e227c4c565ee3a65c34e492995e60e9aabf9e84a979c71577927f` |

地址固定在一个提交上，内容不会变。不要用地址里写 `main` 的，那是旧的正式版。

## 4. 哪些不用重测，哪些必须在新版测

**不用重测**（上一轮 Mac 已经过了，这一版没动到；想放心，抽查一两项就够）：
- 订阅的节点读得进来；
- 命令行程序（`curl`）也被 Loon 接管；国内网站直连；
- 节点按名字分到哪个地区（13 个假名字全对）；没点过时各组默认用哪个节点；
- 点的节点挂了自动换、好了换回来；
- 重启 Loon 以后，手选还在；
- WebRTC；只有 IP 时认出网址；DNS 快慢；两份广告清单的条数。

**必须在新版测**：

| 编号 | 测什么 | 为什么 |
|---|---|---|
| T09 | 按程序分流 | 全新的规则，**只有 Mac 能测**，最要紧 |
| T08 | 拦 53 端口 | 全新。上一轮看到程序会自己去问国内 DNS |
| T07 | IPv6 | 新加了一行。上一轮的网络没有 IPv6，没测成 |
| T01、T03、T04 | 导入；Claude 五个地区；节点挂了 | Claude 组的选项、默认值、顺序都换了；简易版新加了占位节点 |
| T05、T06 | 真的用一次 Claude；DNS | 上一轮没测 Claude 桌面版和 Claude Code |
| T10 | 断开、重连、切换配置的那几秒 | 上一轮在日志里看到，这几秒会用“香港 01” |
| T11、T12、T13、T16 | UDP；手选会不会跟着 iCloud 跑；别的组；其余家宽节点的真实出口 | 上一轮证据不足，或者没测 |

## 5. 开测前

1. **记下现状，测完照它恢复**：
   - 现在用的是哪份配置；Claude、OpenAI、国外默认各选了什么；
   - macOS 版本；Loon 的版本和构建号；
   - 还开着哪些别的代理、VPN（只记名字）；
   - iCloud 专用代理开没开；“系统设置 → 通用”里的“VPN 与设备管理”一类页面里，有没有装 DNS 描述文件。
2. **一台 Mac 同一时间只开一个代理 App。** 要退出别的，先问使用者。
3. **想清楚你自己的网络。** 你如果也在这台 Mac 上运行，你的连接也经过 Loon：Claude 走 Claude 组，ChatGPT、Codex 走 OpenAI 组。
   - 会断你自己网的步骤（T03、T04、T10），把“改、测、改回来”写进一个脚本放后台跑，输出写进文件，跑完再看。
   - 你要是就是 Claude Code：按 A7，你自己的连接也应该全走 Claude 组，正好当 T09 的样本。
4. **命令行工具 `loon-cli`**（可选，能省很多时间）：Loon → 更多 → Loon CLI → 安装。
   - 没有它，就在 Loon 的界面上做同样的事：在“策略”里点选项，在“请求记录”里看结果。
   - 下面用到的“连接与策略”“请求记录”两个模块默认是关的，在“更多 → Loon CLI”里开，先问使用者，测完关回去。
   - **这次不用 MCP。**
   - **不要用**：`profile get`（会打出订阅链接）、`profile replace`、`node subscribe`、`rule add`、`rule subscribe`、`hostmap add`、`plugin` 开头的；也不要用 `dns query claude.ai`，它会让 Loon 真的拿这个网址去问一次国内 DNS。
   - `request list` 要带 `--domain`，只查测试用的网址。全部记录是使用者的上网记录，不要导出。
5. **导入两份新配置**（用“新增”，不要覆盖旧的），名字写“家宽-Mac-1222”“简易-Mac-1222”。iPhone 那边同时在测，名字要分开，免得 iCloud 同步时互相盖掉。
   - 从链接导入、勾了“托管”的，先在这份配置的“更新策略”里关掉“全覆盖更新”。开着的话，更新配置会冲掉在 App 里加的订阅。
   - 订阅由使用者自己填，两份一次填完，名字别和已有的订阅重名。文件里的“订阅1”是停用的占位，不用管。
   - **切换配置以前，先请使用者退出 Claude**（桌面版、网页、Claude Code）。原因见 T10。

**看结果的办法**（下面都用这两个）：
- **出口在哪个国家**：打开 `https://claude.ai/cdn-cgi/trace`，看 `loc=` 那一行。SG 新加坡、TW 台湾、JP 日本、US 美国、KR 韩国、HK 香港，**CN 就是直连了**。`https://www.cloudflare.com/cdn-cgi/trace` 走的是“国外默认”。不要记 `ip=` 那一行。用 `curl` 或者浏览器的无痕窗口打开：里面没有登录信息，万一漏了也碰不到使用者的账号。
- **这条连接命中了哪条规则、走了哪个节点**：
  ```
  loon-cli request list --domain claude.ai --since 2m
  loon-cli rule explain --request 编号
  ```

**看到下面任何一种，先停下来，切回使用者原来的配置，告诉使用者，再照第 7 节查**：
- Claude 的请求走了 DIRECT，或者 `loc=CN`；
- Claude 的请求从香港节点出去，或者 `loc=HK`；
- Claude 的请求从没选过的地区出去。

（T09 用假程序测出来的不算，照 T09 里写的处理。）

## 6. 测试项

P0 必须做，P1 尽量做，P2 有空再做。没写“简易版”的，只在家宽版上做。

### T01 导入新版（P0；两版）

- **验证**：新版多了三种以前没用过的写法（拦 53 端口、按程序分流、IPv6 网卡）。App 不认的话，可能报错，也可能悄悄丢掉。
- **怎么做**：
  ```
  curl -fsSLo loon-jiakuan.conf 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/112ad1722951018a7f1c0cca1fe5cf9662601b12/dist/loon/loon-jiakuan.conf'
  curl -fsSLo loon-simple.conf 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/112ad1722951018a7f1c0cca1fe5cf9662601b12/dist/loon/loon-simple.conf'
  shasum -a 256 loon-jiakuan.conf loon-simple.conf
  loon-cli profile validate ./loon-jiakuan.conf
  loon-cli profile validate ./loon-simple.conf
  ```
  导入以后，在 Loon 的规则列表里搜 `DEST-PORT` 和 `PROCESS-NAME`。
- **通过**：SHA-256 对得上；校验不报错；规则列表里有 1 条 `DEST-PORT,53,REJECT` 和 3 条 `PROCESS-NAME`；家宽版 72 个策略组，简易版 51 个。
- **不通过**：记下报错原文，在副本里删掉报错的那一行再导入，看是不是就它一条。

### T09 按程序分流（P0，这台 Mac 最要紧的一项）

- **验证**：A7。Claude 的程序发出的连接，不管去哪里都走 Claude 组。
- **没把握的地方**：Loon 官方文档有两种说法。一处写“先匹配域名规则，没命中再查 DNS、匹配 IP 规则，其他规则按顺序”，一处写进程规则“按配置顺序比较”。所以不知道：
  1. 我们放在前面的程序规则，能不能压过后面的网址规则；
  2. 程序去一个规则里没写的网址时，Loon 会不会先拿这个网址去问国内 DNS。
- **第一步，用小程序测**。需要 Xcode 命令行工具：`xcode-select -p` 有输出就是装了；没装不要装，改用下面的“没有 clang”。把下面存成 `claude-curl.c`：
  ```c
  #include <stdio.h>
  #include <curl/curl.h>
  int main(int n, char **a) {
    if (n < 2) return 2;
    curl_global_init(CURL_GLOBAL_ALL);
    CURL *c = curl_easy_init();
    curl_easy_setopt(c, CURLOPT_URL, a[1]);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, 15L);
    CURLcode r = curl_easy_perform(c);
    long s = 0;
    curl_easy_getinfo(c, CURLINFO_RESPONSE_CODE, &s);
    fprintf(stderr, "curl=%d http=%ld\n", (int)r, s);
    return (int)r;
  }
  ```
  编译，再复制一份换个名字当对照：
  ```
  clang claude-curl.c -o claude-curl -lcurl
  cp claude-curl other-curl
  ```
  没有 clang：复制一个使用者自己装的程序改名，例如 Homebrew 的 `curl`；或者把 `node` 复制成 `claude-node`，用 `./claude-node -e "fetch('网址').then(r=>r.text()).then(console.log)"`。不要复制系统自带的 `/usr/bin/curl`，macOS 可能不让它跑。
- **第二步，两个程序各跑下面五个网址**，每个跑完马上看请求记录里命中的规则和走的组：

  | 网址 | 代表什么 | `claude-curl` 应该走 | `other-curl` 应该走 |
  |---|---|---|---|
  | `https://claude.ai/cdn-cgi/trace` | Claude 的网址 | Claude | Claude |
  | `https://www.cloudflare.com/cdn-cgi/trace` | 规则里没单独写的国外网址 | **Claude**（`loc=SG`） | 国外默认（`loc=HK`） |
  | `https://github.com` | 写给别的组的网址 | **Claude** | GitHub |
  | `https://www.baidu.com` | 国内网址 | **Claude** | DIRECT |
  | `https://1.1.1.1/cdn-cgi/trace` | 直接写 IP 的 | **Claude** | 国外默认 |

- **第三步，看有没有先问国内 DNS**：用 `claude-curl` 打开一个从没开过的网址，例如 `https://www.iana.org`，再到 Loon 的 DNS 记录里搜 `iana`。搜不到，说明没问；搜到了，记下它问的是哪台服务器。
- **第四步，用真的 Claude 测**：
  - 请使用者打开 Claude 桌面版发一句“你好”；装了 Claude Code 的，在终端里也问一句。
  - 用下面的命令看程序的名字和路径。官方脚本装的 Claude Code，文件名是版本号，所以第三条规则按路径认：
    ```
    ps -axo pid,comm | grep -i claude | grep -v grep
    ```
  - 看这两个程序的请求命中的是哪条规则；请求详情里有程序名的话，一起记下。
- **通过**：`claude-curl` 五个都走 Claude 组；真的 Claude 程序，没有一条走别的组或直连。
- **不通过**：
  - 一条都没命中：看 Loon 显示的程序名是什么，按它改规则里的名字。
  - `github.com` 走了 GitHub 组（网址规则压过了程序规则）：在副本里把三条换成逻辑规则再试，例如 `AND,((PROCESS-NAME,claude*),(DOMAIN-WILDCARD,*)),Claude`；或者把三条挪到 `[Rule]` 最前面。
  - 先问了国内 DNS：同样试上面的逻辑规则，看还问不问。

### T08 程序自己去问别的 DNS 服务器：应该被拒绝（P0）

- **验证**：A3。上一轮在 Mac 上看到，`dig` 指定国内 DNS 时会直连问到结果。
- **怎么做**：
  ```
  dig +time=3 +tries=1 @223.5.5.5 claude.ai
  dig +time=3 +tries=1 @119.29.29.29 claude.ai
  dig +time=3 +tries=1 @114.114.114.114 claude.ai
  dig +tcp +time=3 +tries=1 @223.5.5.5 claude.ai
  dig +time=3 claude.ai
  curl -s -o /dev/null -w '%{http_code}\n' https://www.baidu.com
  ```
- **通过**：前四条都问不到结果，请求记录里是 `DEST-PORT,53` → REJECT；第五条（用系统的 DNS）能得到地址；百度正常。
- **不通过**：前四条里有哪条问到了，看它命中的规则。候选：把这一条挪到 `[Rule]` 最前面再试（局域网 DNS 也会被拦，只作对照）。
- 顺便记：使用者常用的软件（公司 VPN、游戏等）有没有因此打不开的。打不开不算不通过，写出名字。

### T07 IPv6（P0）

- **验证**：A4。上一轮这台 Mac 的 Loon 界面写着“TUN IPv6 配置 关闭”；那时如果网络有 IPv6，直接连 IPv6 的程序可能绕过 Loon。这一版加了 `ipv6-vif = auto`。
- **先看网络有没有 IPv6**：请使用者先退出 Claude，断开 Loon，运行下面第一条。显示 `loc=CN`，说明这个网络有 IPv6，能测；连不上，就是没有。没有的话问使用者：能不能让 Mac 连 iPhone 的个人热点（蜂窝网一般有 IPv6）再测。
- **连上 Loon 以后**再运行：
  ```
  curl -6 -s -m 10 'https://[2606:4700:4700::1111]/cdn-cgi/trace' | grep '^loc='
  curl -6 -s -m 10 https://ipv6.google.com -o /dev/null -w '%{http_code}\n'
  ```
  再看 Loon 界面里和 IPv6 有关的那几行现在写的是什么。
- **通过**：打不开；或者 `loc` 是国外、请求记录里有这一条。
- **不通过**：`loc=CN`，请求记录里没有。候选：副本里改成 `ipv6-vif = always` 再测。
- 反过来，如果加了这一行以后，某个网络下网页变慢或打不开，也记下来，改成 `ipv6-vif = off` 对照一次。

### T06 Claude 的网址有没有交给国内 DNS（P0）

- **验证**：A3。系统除了普通的地址查询（A），还会发一种新的查询（HTTPS 类型，编号 65）。官方没写 Loon 怎么处理它。
- **怎么做**：先打开 Loon 的 DNS 记录页，再运行：
  ```
  dig +time=3 claude.ai A
  dig +time=3 claude.ai AAAA
  dig +time=3 claude.ai TYPE65
  dig +time=3 api.anthropic.com TYPE65
  ```
- **通过**：A 得到假地址（一般是 `198.18` 或 `198.19` 开头）；AAAA、TYPE65 没有内容或者报错；DNS 记录里搜 `claude`、`anthropic`，没有发给 223.5.5.5、119.29.29.29、1.12.12.12 的。
- **不通过**：TYPE65 得到了真的内容，或者 DNS 记录里看到发给了国内 DNS。候选：在副本的 `[Host]` 里加 `*.claude.ai = server:https://1.1.1.1/dns-query` 和 `*.anthropic.com = server:https://1.1.1.1/dns-query`，再测会不会还问国内 DNS、Claude 还能不能用。

### T03 Claude 的五个地区，每个都试一次（P0；两版）

- **验证**：A2、A6。
- **做之前请使用者退出 Claude**（桌面版、网页、Claude Code；你自己就是 Claude 的话，先问使用者能不能把这几项交给别的 AI 做）。换地区的时候，开着的 Claude 也会跟着换好几个国家，这正是 A2 要避免的。T04、T16 也一样。
- **怎么做**：
  ```
  for r in 新加坡家宽 台湾家宽 日本家宽 美国家宽 韩国家宽; do
    loon-cli policy select Claude "$r" >/dev/null; sleep 2
    printf '%s ' "$r"; curl -s -m 20 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开
  done
  loon-cli policy select Claude 新加坡家宽
  ```
  - 最后一行换成使用者原来的选择。
  - 简易版把地区换成 `新加坡 台湾 日本 美国 韩国`。
  - 另外在界面上看一眼 Claude 组：正好五个选项，顺序和 A6 一样。
- **通过**：`loc` 依次是 SG、TW、JP、US、KR。
- **不通过**：哪个地区不对，看它用的是哪个节点；同一个节点在机场自己的配置里 `loc` 也不对，就是节点名字和出口不符，不是配置的错。

### T04 选的节点挂了（P0；两版）

- **验证**：A1、A2、B2、B7。
- **家宽版**（“台湾家宽·手动”选到假节点，最多 5 分钟应该自动换成台湾别的家宽节点，一直是台湾）：
  ```
  loon-cli policy select Claude 台湾家宽
  loon-cli policy select '台湾家宽·手动' '台湾·无可用节点'
  for i in $(seq 1 16); do date +%T; curl -s -m 15 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开; sleep 20; done
  loon-cli policy select '台湾家宽·手动' '台湾 05 家宽'
  loon-cli policy select Claude 新加坡家宽
  ```
  最后两行换成原来的选择。
- **简易版**（应该一直打不开，不会自己换）：
  ```
  loon-cli policy select Claude 台湾
  loon-cli policy select 台湾 '台湾·无可用节点'
  for i in 1 2 3 4 5; do curl -s -m 60 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开; done
  ```
  测完改回原来的选择。
- **通过**：家宽版先打不开几次，然后变成 `loc=TW`，中间没有别的地区；简易版五次都打不开。
- **不通过**：出现别的国家，看那一条请求的策略链，是从哪个组、哪个成员出去的。

### T05 真的用一次 Claude，看它的全部请求（P0）

- **验证**：A1、A5。测试网页只能证明 `claude.ai` 这一个网址；真的用起来，会连很多别的网址。
- **怎么做**：
  1. 请使用者关掉别的程序，在浏览器里登录 Claude、发一句“你好”、打开设置里的账单页（不付款）。桌面版、Claude Code 在 T09 已经用过，请求一起整理。
  2. 只取这几分钟的请求。每个不同的网址记一行：网址、哪条规则、哪个组、节点在哪个地区。使用者别的上网记录不要看、不要存。
- **通过**：Claude 自己的网址都在 Claude 组，没有一条国外的请求走 DIRECT。
- 走了“国外默认”（默认是香港）或别的组的，除了 `challenges.cloudflare.com`，都列出来。这些不算不通过，维护方据此决定要不要收进 Claude 组。
- **改法**：在 `source/services/ai.yaml` 的 Claude 那一段加网址，在 `tests/cases.yaml` 加一条期望。

### T10 断开、重连、切换配置的那几秒（P0；先问使用者，做之前退出 Claude）

- **验证**：第 1.4 节。上一轮 Mac 的日志里有 92 条 `Policy match failed. Use global first node: 香港 01`，几乎都在载入、切换配置的那几秒。推断是组还没准备好，Loon 先用了第一个节点。
- **怎么做**：让下面这个循环在后台跑，输出写进文件；另外做五件事，每件之间隔 20 秒：① 关 Wi-Fi 再开；② 睡眠 5 分钟再唤醒（由使用者做）；③ 在 Loon 里断开再连上；④ 退出 Loon 再打开；⑤ 切到简易版再切回来。
  ```
  for i in $(seq 1 600); do printf '%s ' "$(date +%T)"; curl -s -m 2 https://www.cloudflare.com/cdn-cgi/trace | grep '^loc=' || echo 打不开; sleep 1; done
  ```
  - 用 cloudflare 的网页，不用 claude.ai：万一那一刻是直连，也不会真的碰到 Claude。
  - 做完看 Loon 的日志，搜 `global first node` 和 `Can not find policy`，记下出现在哪一步、几条。
  - ⑤ 单独再做一次，循环里的网址换成 `https://claude.ai/cdn-cgi/trace`（`curl` 没有登录信息）。看切换的那几秒有没有 `loc=HK` 或 `loc=CN`，一共几秒。
- **记什么**：每一步 `loc=CN` 有几秒；打不开有几秒；多久恢复。
- **还要找**：Loon 里、macOS 的“系统设置”里，有没有“开机启动”“自动连接”“断线重连”“按需连接”“网络锁”一类的开关。记下名字、在哪里、现在开没开。改之前问使用者；改了以后把上面的 ③④ 再做一遍对照。
- 这一项没有“不通过”，但它决定要怎么提醒使用者，请量准。

### T12 手选会不会丢，会不会跟着 iCloud 跑（P1）

- **验证**：B8，以及“每台设备各选各的”。
- **怎么做**：Claude 选成台湾家宽 → 退出 Loon 再打开，还是台湾家宽。再请使用者看一眼 iPhone 上 Loon 的 Claude 组有没有跟着变。记下 Loon 里和 iCloud 同步有关的开关。
- 使用者正好要更新订阅的话，更新完再看一眼选择还在不在。不要为了测试去更新。
- **不通过**：iPhone 跟着变了，写清楚是同一份 iCloud 配置还是两份本地配置。候选：两台设备用不同名字的配置，或者关掉 iCloud 同步。

### T16 没验证过出口的家宽节点（P1）

- **验证**：A2。节点名字写着台湾，出口不一定在台湾。23 个家宽节点里，新加坡 12、台湾 05、日本 08、美国 10、韩国 01、韩国 03 已经对过，剩 17 个：台湾 06–11、日本 09–12、美国 11–15、韩国 02、韩国 04。
- **怎么做**：以台湾为例，别的地区照改。名字以使用者订阅里的为准：
  ```
  loon-cli policy select Claude 台湾家宽
  for n in 06 07 08 09 10 11; do
    loon-cli policy select '台湾家宽·手动' "台湾 $n 家宽" >/dev/null; sleep 3
    printf '%s ' "$n"; curl -s -m 20 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开
    loon-cli request list --domain claude.ai --since 30s --limit 1
  done
  ```
- **通过**：`loc` 和名字一致，并且请求记录里的节点就是选的那个。不一致的列出来（不是配置的错）。
- 请求记录里不是选的那个：在“台湾家宽”组上点一次延迟测试，等它回到“·手动”再测。

### T11 UDP（P1）

- **验证**：A1。节点不支持 UDP 时应该拒绝，不能直连（`udp-fallback-mode = REJECT`）。上一轮没有取到样本。
- **怎么做**：用 Chrome 打开 `https://cloudflare-quic.com` 刷新 5 次，再开一次任意的视频网站；在请求记录里找协议是 UDP、QUIC 的，看走了哪个节点还是被拒绝。
- **通过**：没有一条国外的 UDP 走 DIRECT。取不到样本就写“没取到”，不要写通过。

### T13 其他业务抽查（P2；只记录）

删掉了 7 个没有组用到的“X·故障转移”。各打开一次 ChatGPT、Google、YouTube、Telegram、GitHub、PayPal 首页、哔哩哔哩、淘宝，记走的组和节点。界面上看一眼有没有空的组、报错的组。

### T15 用一天（P2；只记录）

使用者愿意的话，新版连着用一天：掉线几次、有没有特别慢、Loon 占多少内存（活动监视器）。

## 7. 发现问题：先测准 → 试着改 → 出补丁 → 复测 → 交回

使用者希望你不只是报告问题，还试着把它修好。照这个顺序：

1. **先测准。** 同样的步骤，用新连接重复 3 次。先排除这些假问题：
   - 旧连接还走旧节点（关掉标签重开，或者换一个新命令）；
   - 组里实际选的，和你以为的不一样；
   - 节点本身坏了（同一个节点，在机场自己的配置里也不通）；
   - 同时还开着别的代理 App；
   - Loon 的模式不是“自动分流”，而是全局直连或全局代理。

   然后说清楚是哪一层的问题：配置写错、App 本身的行为、节点或机场、网络环境、测试方法。
2. **在副本上试。** 不动使用者正在用的那份。做法：把第 3 节下载的公开文件（里面没有订阅）改好，另起名字新增导入，再请使用者填一次订阅。先想好要试哪几种改法，一次做好几份，免得一次次麻烦使用者。**一份副本只改一处。** 每一项测试后面写了候选的改法，也可以用你自己想的。
3. **改之前、改之后各做一遍。** 同样的步骤、同样的节点、相近的时间，写成对照表。真的变好了才算。再把 T03、T04、T06、T07 快速过一遍，确认没有碰坏别的。
4. **写成源代码的补丁。** 配置文件是程序生成的，直接改 `dist/` 里的文件，下次一生成就没了。规则源在 `source/`，Loon 的写法在 `generator/emit_loon.py`。要 Python 3.10 以上和 git；这套测试没在 macOS、Windows 上跑过，跑不起来就跳过这一步，写明原因。
   ```
   git clone https://github.com/ixxooxo-alt/proxy.git
   cd proxy
   git checkout 112ad1722951018a7f1c0cca1fe5cf9662601b12
   python3 -m pip install --user pyyaml
   python3 -m unittest discover -s tests -p 'test_claude_first.py'
   ```
   上面这几行跑通以后再改。改完运行：
   ```
   python3 build.py
   python3 build.py --check
   python3 -m unittest discover -s tests
   git diff > 问题编号.patch
   ```
   - 先加一条能抓到这个问题的测试（改之前不过、改之后过），再改代码。
   - 有没过的测试，把原文附上。不要为了让它过去改别的测试。全部测试一次约 20 分钟。
   - 写不成补丁也没关系：把改了哪一行、改成什么、前后对照写清楚就行。
5. **复测。** 用补丁生成的配置再导入一次，重做同样的步骤。
6. **交回。** 补丁、前后对照、还没把握的地方。维护方核对以后，再决定进不进正式版。

## 8. 先问使用者再做

- 切换配置、断开 Loon、退出别的代理 App（会断网几秒）；
- 关 Wi-Fi、让 Mac 睡眠、改用 iPhone 热点；
- 打开 `loon-cli` 的模块；
- 更新订阅、更新配置；
- 打开使用者的 Claude、ChatGPT 等 App（由使用者自己操作）；
- 改 macOS 的系统设置。

## 9. 绝对不要

- 不要问、不要看、不要记订阅链接。填订阅那一步交给使用者：你停止截图，等使用者说“填好了”再继续，之后也不要再打开那个页面。
- 报告、截图、脚本、命令输出里不能出现：订阅链接；节点的服务器地址、端口、密码、UUID；机场的域名；使用者的公网 IP、局域网地址、Wi-Fi 名称、账号、邮箱、设备序列号。节点的**名字**可以写；出口只写国家代码，不写 IP。
- 不要覆盖、删除使用者现有的配置和订阅。
- 不要安装、信任证书，不要开 MITM、脚本、插件、复写。
- 不要付款、发消息。要登录的 App 由使用者自己操作，你不看内容。
- 没验证的不要写成“通过”。下面这些都不等于真机通过：
  - 配置生成成功、语法检查通过、规则模拟的结果；
  - 主动点一下测速以后界面恢复了（不等于它自己会换回来）；
  - 组里显示选中了某个节点（不等于流量真的从它出去）。
- 看到的事实、你的推断、没测的，分开写。
- 不要推送到 `main`，也不要推送到 `claude/r23-residential-groups`。以前的报告分支不要改、不要删。

## 10. 交回什么

一份 Markdown 报告，照这个格式：

```
# Loon（Mac） 真机测试报告（配置 2026.12.22-1，提交 112ad17）

## 一、结论
- 第一目标 A1–A7：逐条写 通过 / 不通过 / 证据不足 / 没测，每条一句依据
- 严重问题（没有就写“没有”）

## 二、环境
设备、系统版本、App 版本和构建号、网络（Wi-Fi / 蜂窝，有没有 IPv6）、第 5 节记的系统设置

## 三、逐项结果
| 编号 | 哪一版（家宽 / 简易） | 结论 | 看到了什么 | 证据（截图文件名、命令输出） |

## 四、问题和补丁
每个问题：现象、重复了几次、判断是哪一层、试过的改法、前后对照、补丁文件名、还没把握的地方

## 五、没测的和原因

## 六、推断（和上面的事实分开；每条写依据）

## 七、收尾
现在用的是哪份配置；改过的选择和开关恢复了没有；临时的副本、文件删了没有
```

- 截图按“编号-Loon-Mac-序号.png”命名，例如 `T03-Loon-Mac-1.png`。交回前检查一遍，没有第 9 节列的那些信息。
- 能推送的话：新建分支 `audit/loon-mac-20261222`，报告放 `docs/evidence/`，补丁放 `fix/`，脚本放 `device-tools/`。不能推送，就把文件直接交给使用者。
- **P0 做完先交一次**，再做后面的。维护方可能据此先改一版。

## 11. 时间不够时，按这个顺序做

T01 → T09 → T08 → T07 → T06 → T03 → T04 → T05 → T10 → 先交一次 → T12 → T16 → T11 → T13 → T15。
