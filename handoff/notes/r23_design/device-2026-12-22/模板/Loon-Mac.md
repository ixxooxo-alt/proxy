# 真机测试任务：Mac 上的 Loon（配置 {VERSION}）

整份读完再动手。你只负责**这台 Mac 上的 Loon**。iPhone 上的 Loon、Stash、FlClash、圈叉由别的 AI 同时在测。

| 谁 | 做什么 |
|---|---|
| 使用者 | 配置是给这个人用的，不是技术人员。用简体中文说话，先说结论 |
| 维护方 | 写这份配置的 AI。没有真机，靠你的报告和补丁来改 |
| 你 | 在真机上测清楚，发现问题试着修好，交回报告和补丁 |

**一句话目标：Claude 在任何情况下都不直连、不走香港；别的网站能用、国内网站不变慢就行。**

**旧版（2026.12.21-1、2026.12.22-1）测到一半的，先停下，不要再用旧版往下测。** 已经测完的那一半，照第 10 节的格式先交回来，写明用的是哪一版。没测的，直接用新版接着测。哪些要重测，看第 0 节和第 4 节。

{{Loon更新}}

{{要求}}

## 2. 配置里是怎么做的

规则从上到下的顺序：局域网 → 拦 53 端口 → Claude 的程序 → 例外和广告 → 各业务的网址 → 国内 → 剩下的都走“国外默认”。

| 要求 | 做法 | 在配置文件里搜 |
|---|---|---|
| A1、A2 | Claude 组只能选五个地区。每个地区的组，最后都有一个连不上的假节点（叫“占位节点”）。真节点都没了就停在它上面，结果是打不开 | `Claude = select`、`无可用节点` |
| A3 | Claude 的网址在规则里写明了，命中以后交给节点那头去查地址，本机不查。程序自己去连别人的 53 端口（查 DNS 用的端口），一律拒绝；局域网里的路由器除外 | `DEST-PORT,53,REJECT` |
| A4 | 只用 IPv4；虚拟网卡也接管 IPv6，这样直接连 IPv6 的程序也会进 Loon，再被拒绝 | `ip-mode`、`ipv6-vif` |
| A5 | Stripe、Intercom、hCaptcha 等网址写进了 Claude 组 | `,Claude` |
| A7 | 三条按程序的规则：名字以 claude 开头的程序；装在 Claude.app 里面的所有程序；官方脚本装的 Claude Code | `PROCESS-NAME` |
| B2、B3 | “台湾”“台湾家宽”这样的组会自动换：先是“台湾·手动”“台湾家宽·手动”，再是台湾别的节点，最后是台湾的占位。没有别的地区 | `台湾 = fallback`、`台湾家宽 = fallback` |
| B3 | “国外默认”先写七个地区组，再接上全部节点（筛选 `F-ALL`）。默认选香港 | `国外默认 = select` |

**已经知道的现象，不用当问题报**：
- 换了地区以后，已经开着的连接几分钟内还走原来的节点（使用者定的，不强制断开）。所以每次判断都要用新连接。
- 真的连到占位节点时，要等 10–50 秒才失败。
- “X·手动”里点的节点好了以后，要等下一次测速（最多 5 分钟）才换回去。
- 在“国外默认”里直接点了某一个节点：它挂了就打不开，不会自动换。要自动换，就选地区。
- `challenges.cloudflare.com`（Cloudflare 人机验证）走“国外默认”，不走 Claude 组。要不要改，等使用者决定。
- 在**浏览器**里用 Claude，只按网址分流，不按程序。
- 使用者的机场现在只有 1 个新加坡家宽节点（12 号）。它挂了，Claude 就打不开，要自己换地区。这是按 A2 设计的。
- 文件名里没有 `-jiakuan`、`-simple` 的是“完整版”，不在这次的范围。

## 3. 测哪两个文件

| 版本 | 地址 | SHA-256 |
|---|---|---|
| 家宽版（先测） | `{URL_HOME}` | `{SHA_HOME}` |
| 简易版 | `{URL_SIMPLE}` | `{SHA_SIMPLE}` |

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
| T17 | 每个地区只用自己地区的节点 | 这次改的就是它 |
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
  curl -fsSLo loon-jiakuan.conf '{URL_HOME}'
  curl -fsSLo loon-simple.conf '{URL_SIMPLE}'
  shasum -a 256 loon-jiakuan.conf loon-simple.conf
  loon-cli profile validate ./loon-jiakuan.conf
  loon-cli profile validate ./loon-simple.conf
  ```
  导入以后，在 Loon 的规则列表里搜 `DEST-PORT` 和 `PROCESS-NAME`。
- **通过**：SHA-256 对得上；校验不报错；规则列表里有 1 条 `DEST-PORT,53,REJECT` 和 3 条 `PROCESS-NAME`；家宽版 66 个策略组，简易版 51 个。
- **不通过**：记下报错原文，在副本里删掉报错的那一行再导入，看是不是就它一条。

### T17 每个地区只用自己地区的节点（P0；家宽版；这次改的就是它）

- **验证**：B3。
- **第一步，看组里有什么**：在“策略”里依次点开香港、台湾、日本、新加坡、韩国、美国、其他地区这七个组，各截一张图。以台湾为例，应该是：第一个是“台湾·手动”，后面全是台湾的节点，最后一个是“台湾·无可用节点”。再点开“国外默认”：前面是七个地区，后面是全部节点。
- **第二步，看出口**（打开的是 cloudflare 的网页，不碰 Claude；最后一行换成使用者原来的选择）：
  ```
  for r in 香港 台湾 日本 新加坡 韩国 美国 其他地区; do
    loon-cli policy select 国外默认 "$r" >/dev/null; sleep 2
    printf '%s ' "$r"; curl -s -m 20 https://www.cloudflare.com/cdn-cgi/trace | grep '^loc=' || echo 打不开
  done
  loon-cli policy select 国外默认 香港
  ```
- **第三步，整个地区都连不上（P1）**：做一份副本，把 `台湾 = fallback,` 那一行里的 `F-TW-NORMAL,F-TW-HOME,F-TW-CELL,F-TW-SAT,` 删掉，只剩“台湾·手动”和占位；导入，请使用者填订阅。“台湾·手动”里点“台湾·无可用节点”，这样台湾就一个能用的都没有了。再运行：
  ```
  loon-cli policy select 国外默认 台湾
  loon-cli policy select '台湾·手动' '台湾·无可用节点'
  for i in 1 2 3; do curl -s -m 60 https://www.cloudflare.com/cdn-cgi/trace | grep '^loc=' || echo 打不开; done
  ```
  测完切回家宽版，把两个选择改回来。
- **通过**：
  - 第一步：没有别的地区的节点。
  - 第二步：`loc` 依次是 HK、TW、JP、SG、KR、US；“其他地区”是别的国家。
  - 第三步：3 次都打不开；请求记录里没有走 DIRECT，也没有走别的地区。
- **不通过**：
  - 某个地区组里有别的地区的节点：截图，写进报告最前面。节点名字里写了两个地区的（例如“日本-美国”）除外。
  - 第三步里打开了，不管 `loc` 是什么：记下请求记录里的策略链和节点，切回原来的配置。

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

“X·故障转移”“X·无港”这些组都删掉了。各打开一次 ChatGPT、Google、YouTube、Telegram、GitHub、PayPal 首页、哔哩哔哩、淘宝，记走的组和节点。界面上看一眼有没有空的组、报错的组。

### T15 用一天（P2；只记录）

使用者愿意的话，新版连着用一天：掉线几次、有没有特别慢、Loon 占多少内存（活动监视器）。

{{修复}}

## 8. 先问使用者再做

- 切换配置、断开 Loon、退出别的代理 App（会断网几秒）；
- 关 Wi-Fi、让 Mac 睡眠、改用 iPhone 热点；
- 打开 `loon-cli` 的模块；
- 更新订阅、更新配置；
- 打开使用者的 Claude、ChatGPT 等 App（由使用者自己操作）；
- 改 macOS 的系统设置。

{{绝对不要}}

{{交回}}

## 11. 时间不够时，按这个顺序做

T01 → T17 → T09 → T08 → T07 → T06 → T03 → T04 → T05 → T10 → 先交一次 → T12 → T16 → T11 → T13 → T15。
