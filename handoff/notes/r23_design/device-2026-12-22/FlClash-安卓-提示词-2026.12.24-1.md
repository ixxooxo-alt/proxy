# 请在安卓手机上测 FlClash（2026.12.24-1）

这份配置**还没有在安卓上用过**，要从头测；Windows 上测过一遍，核心都通过了。以前发的 FlClash 提示词（配置 2026.12.22-3、2026.12.22-12）不要再用。**已经照旧的测了一部分的**：结果留着写进报告，注明是哪一版，换上第 3 节的新文件，只重测第 2 节最后那张表里点到的几项。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。**Windows、Mac 上的 FlClash 由别的 AI 测，你只管这台手机。**

**先看你怎么接触这台手机**（FlClash 没有 MCP，但有一个控制接口）：
- **甲（最好）**：手机用数据线连一台电脑，你在电脑上跑命令。下面都按这种写。
- **乙**：你就在手机上运行，能看屏幕、能点。手机里本来就有 Termux 的，小工具可以在里面跑（装上 `python` 和 `curl`，端口用 9090 和 7890）。没有就不要新装，全在 FlClash 的“请求”页里看：“连接”里每一条写着是哪个 App、哪条规则、哪个节点；“DNS查询”里写着查地址交给了谁。做不了的写“没测”。

## 1. 使用者要什么，为什么

每一项测试都是在验证这里的某一条。你想到别的测法，能证明或推翻其中一条的，也可以测。

**两份配置**。**家宽版**：每个地区会在本地区里自动换节点；“家宽”是出口为住宅宽带的节点（名字里写着“家宽”或“住宅”），Claude、PayPal 只用它，不容易被当成代理。**简易版**：全部手动，点哪个节点就用哪个。

| 编号 | 要求 | 目的 |
|---|---|---|
| A1 | **Claude 永远不直连。** 选的地区全挂了，就打不开 | Claude 不对中国大陆开放，漏一次账号就可能被限制。宁可打不开 |
| A2 | **Claude 不走香港，也不自动跳到别的地区。** 换地区只由使用者自己点 | 香港同样不开放；同一个账号一会儿一个国家，容易触发风控 |
| A3 | **Claude 的网址不交给国内 DNS 去查** | 一交出去，国内就知道在用 Claude |
| A4 | **IPv6 不泄露** | 只管 IPv4 的话，连接会从 IPv6 绕开代理 |
| A5 | Claude 网页、App 用到的第三方网址（Stripe、Intercom、hCaptcha 等）也走 Claude 组 | 一部分从新加坡出去、一部分从香港出去，对方看得出来 |
| A6 | Claude 组只有五个选项，默认第一个。家宽版：新加坡家宽、台湾家宽、日本家宽、美国家宽、韩国家宽。简易版：新加坡、台湾、日本、美国、韩国 | 只留 Claude 开放的地区，点错了也不会漏 |
| A7 | 按程序分流：Claude 的程序发出的连接，不管去哪里都走 Claude 组。电脑和安卓上做得到，iPhone 做不到 | 网址清单列不全，按程序抓就不会漏 |
| B1 | 国内网站、App 直连，不变慢 | 天天用 |
| B2 | 家宽版：先用自己点的节点；它挂了，自动换成**同地区**的（哪个机场的都行），好了再换回来，5 分钟测一次。简易版：全手动，点的挂了就断 | 一个省事，一个完全自己掌握 |
| B3 | **每个地区组只放自己地区的节点**；“国外默认”放全部节点 | 选了台湾，就只从台湾出去 |
| B4 | OpenAI 的组里没有香港、国外默认、直连。默认：家宽版台湾，简易版日本 | OpenAI 也不对香港开放；国外默认里有香港的节点 |
| B5 | PayPal 固定走美国家宽，用哪个节点由使用者选 | PayPal 对地址变化很敏感 |
| B8 | 更新订阅、更新配置、重启以后，手动选过的都还在 | 重选很麻烦；Claude 的选择丢了会悄悄换地区 |
| C1 | **导入机场就能用**：能连上的节点，和用机场自己的配置时一样多。换别的机场也一样 | 以前有一版，机场自己的配置能连、我们的连不上 |
| C2 | **两个机场同时开，所有节点放在同一批组里直接点**；同名的分得清是哪个机场 | 备用机场的节点名和主机场很像，甚至完全一样 |

**放宽的，记下来就行，不算不通过**：别的网站偶尔直连、偶尔分错组、偶尔用国内 DNS；个别程序因为拦 53 端口打不开；`challenges.cloudflare.com` 走国外默认（使用者定的）。

## 2. 新的做法

- 使用者把**主机场的订阅链接**照常导入 FlClash。节点、机场给节点用的 DNS 都原样用。
- 再给它选一个我们的“扩展脚本”。FlClash 每次读配置，都先让脚本改一遍：换掉策略组、分流规则、查网站用的 DNS。
- **备用机场**的链接、名字，和它自己的 DNS、hosts，填在脚本最上面的五行里。不用手填：仓库里有一个小网页，用浏览器打开，选几个文件、粘一次链接，它生成一份填好的脚本，不联网。备用机场的每个节点名后面会加上“·名字”；主机场的节点名不变。

| 要求 | 怎么做到的 | 在脚本里搜 |
|---|---|---|
| A1、A2 | Claude 组只能选五个地区。哪个地区一个节点都没有，组里就只剩“拒绝”，结果是打不开 | `"REJECT"`、`无可用节点` |
| A3 | Claude 的网址写在规则里：FlClash 先给程序一个 198.18 开头的假地址，真地址由节点那头去查。程序自己去连别人 53 端口（查 DNS 用的）的，一律拒绝，局域网里的路由器除外 | `DST-PORT,53` |
| A4 | 查地址时不给程序 IPv6 地址。FlClash 的 VPN 默认只管 IPv4，IPv6 由安卓系统挡住，见 S11 | `ipv6`、`strict-route` |
| A7 | 按程序认：名字以 claude 开头的；Claude Code、Claude 桌面版的安装位置；安卓的包名 | `PROCESS-` |
| B2、B3 | “台湾”先用“台湾·手动”里点的，再用台湾别的节点；主机场的在前，备用机场的在后 | `"name": "台湾"` |
| C1 | 查节点的地址，用机场自己的 DNS 和 hosts，两个机场各用各的；查网站，用我们的 | `nodeDns` |
| C2 | 上面说的五行 | `备用机场链接` |
| UDP 不漏 | 每条交给代理组的规则后面，跟着一条“同样的条件、走 UDP 的，拒绝”。节点转发不了 UDP 时就连不上，不会直连 | `withUdpGuard` |

**在电脑上试过的**：用 FlClash 0.9.7 自带的内核，在一个假的网络里跑（机场、节点、DNS 都是假的，开着虚拟网卡）。两个机场都要靠自己的 DNS 和 hosts 才查得到节点，162 个都连得上；点的节点挂了，换到同地区别的节点；主机场整个挂了，由备用机场同地区的节点顶上；两边都挂了就打不开；备用机场的链接坏了，主机场照常；Claude 没有直连、没有跨地区。**没有碰过 FlClash 的界面，也没有真的机场，这些都不等于真机通过。**

**最没把握的四件事，哪一样不行就先告诉使用者**：
1. 备用机场的节点，连得上的是不是和它自己的配置一样多（S4）。上一版在 Windows 上是 211–212 / 230，它自己的配置是 228 / 230，这一版改的就是它；
2. 小网页好不好用（S4）：维护方只在电脑的 Chromium 上点过；
3. 按程序认 Claude，在这台设备上认不认得出来（S8）；
4. FlClash 停着、断开的那几秒有多长（S13）。

**已经知道的现象，不用当问题报**：
- 脚本出错、或者配置被内核拒绝时，0.9.7 会把**所有**连接都拒绝，国内网站也打不开。这是它故意的，免得流量漏出去。切回原来的配置就好。
- 内核提醒有 1 条规则排在 `MATCH` 后面、永远用不到：故意留的。
- 换了地区，已经开着的连接可能还走原来的节点，所以每次判断都要用新连接。
- 刚启动、刚换配置的头几分钟，可能先用同地区的别的节点，不是点的那个，之后自己回来。
- “国外默认”里直接点了一个节点：它挂了不会自动换。要自动换，就选地区。
- 主机场只有 1 个新加坡家宽节点（12 号）。
- 家宽版 67 个组，“代理”页里看到 54 个，其余是中间用的，藏起来了；简易版 52 个，看到 51 个。

**和上一版（2026.12.22-12）比，改了什么：**

| 改了什么 | 为什么 | 在哪一项测 |
|---|---|---|
| 备用机场自己的 DNS、hosts 也用上了：脚本最上面从三行变成五行，用小网页填 | 备用机场的节点要靠它们才查得到地址。上一版没有，在 Windows 上它只有 211–212 / 230 连得上，它自己的配置是 228 / 230 | S4、S7 |
| 以后换新版，小网页把填过的搬过去 | 以前要重填 | S4、S14 |
| 组的顺序：Claude、OpenAI、Google AI、PayPal、国外默认排最前，后面是点节点的组，再后面是别的网站 | 使用者定的。名字一个没改，点过的应该都还在 | S5、S14 |
| 名字里写着“住宅”的节点也算家宽 | 使用者定的。现在只有备用机场的两个是这样，都在“其他地区” | 不用单独测 |
| Windows 版 Claude 自己下载的小程序也按程序认了 | A7 | Windows 的 S8 |
| `browserleaks.com`、`whatismyip.com` 走国外默认 | 国内网址的名单里有它们，以前是直连。查出口的网站直连，会让人以为漏了 | S16 |
| 删掉 198 条用不到的规则 | “国内直连”“广告拦截”转发 UDP 不会失败，不用再跟一条拒绝 | 不用单独测 |

## 3. 要用的文件

| 文件 | 地址 | SHA-256 |
|---|---|---|
| 家宽版的脚本（先测） | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-jiakuan.js` | `688f3464963dfcdfa8f288b2e0ceac92e652ae707124a8bbe42ef1d14cffe572` |
| 简易版的脚本 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-simple.js` | `dc044447a3b642ef3fb7ca65a935552c68b12422f7241f756dfc74d2382c830c` |
| 小网页（填备用机场、换新版用） | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-fill.html` | `280479174e43b2b5c2a018547c1a4c8eb59869c07f5d30badc6cafb76eac861e` |
| 测试小工具 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py` | `d3b60cd437a2b07ce5078b925fd59ef39a8624d2ed00c65ae4fbe0bccf38851e` |
| 看断不断的小工具 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/steady.py` | `70a0db822cd7c0b9bb392c193d7712ad7f26596a61dceceaac6eed528d42ffc5` |

- **旧脚本不会自己变成新版**，要导入这里的新文件。
- 小网页要先下载到电脑上，再用浏览器打开；直接打开上面的地址只会看到代码。
- 地址都固定在一个提交上，内容不会变。不要用地址里写 `main` 的，那是旧的正式版。仓库里 `dist/mihomo/` 的 `.yaml` 是以前的做法，不要用。
- 小工具 600 多行，只用 Python 自带的库和系统里的 curl，先读一遍再用。它在电脑上对着 FlClash 0.9.7 的内核试过，没有在真机上试过。哪个命令不好用，就自己改，或者在 FlClash 的界面上做同样的事。

## 4. 开测前

1. **FlClash 要 0.9.7 以上**（“工具 → 关于”里看，内核的版本也记下来）。更早的版本不要拿来测：脚本一出错，它会直接连出去。旧的先请使用者更新，只从 `https://github.com/concord-net/FlClash/releases/latest` 下载，一般选名字里有 `arm64` 的 APK。更新前，请使用者在“工具 → 备份与恢复”里备份到本机；备份里有订阅链接，不要打开、不要上传。
2. **看一遍这些设置**，记下原来的样子；不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 网络 → 允许应用绕过VPN | 关（默认是开的） | 开着时，App 可以自己选择不走 FlClash，直连出去 |
   | 同一页的“IPv6”“系统代理”“DNS劫持” | 记下开没开 | S8、S11、S16 要用 |
   | 工具 → 访问控制 | 关；使用者要开的话，Claude 和浏览器必须在走代理的那一边 | 不走代理的 App 全部直连 |
   | 仪表盘 → 出站模式 | 规则 | 选“全局”“直连”，分流规则全都不起作用 |
   | 工具 → 常规 → 按需运行 | 没有排除任何 Wi-Fi | 连到被排除的 Wi-Fi 时，FlClash 会自己停掉，变成直连 |
   | 工具 → 常规 → 内核 → 覆写项 | 没有“IPv6”这一项 | 从旧版升级上来的，会留下一条“关”。它盖掉我们脚本里的设置，IPv6 可能绕过去。有的话，请使用者点“移除” |
   | 工具 → 常规 → 内核 → 追加系统DNS | 关 | 开着会把运营商的 DNS 加进来 |
   | 工具 → DNS | 没有覆写项 | 有的话，用的就不是脚本里的 DNS |
   | “配置”页上方的“配置资源” → 附加规则；工具 → MITM | 都是空的 | 会改掉分流规则 |
   | 仪表盘的“服务状态”卡片 → 管理服务（没有这张卡片就不用管） | 关掉 Claude | FlClash 停着的时候点“全部检测”，它会自己直连去问一次 claude.ai |
   | 安卓设置 → 网络 → 私人 DNS | 关闭，或者“自动” | 填了国内服务商的话，Claude 的网址就交出去了 |
   | 浏览器设置里的“使用安全 DNS” | 关 | 同上 |
   | 安卓设置里 FlClash 的电池、自启动 | 不限制后台，允许自启动 | 会被系统关掉，关掉以后就是直连 |
   | 应用分身、第二空间、工作资料 | 里面没有装 Claude | 那里面的 App 不归这个 VPN 管，会直连 |
   | 安卓设置 → VPN → FlClash 右边的齿轮 | 记下“始终开启的 VPN”“屏蔽未使用 VPN 的所有连接”开没开 | S13 要用 |

3. **连上手机**：请使用者在“开发者选项”里打开“USB 调试”，手机上弹出来的提示点允许；测完请使用者关掉。然后：
   ```
   adb devices
   adb forward tcp:19090 tcp:9090
   adb forward tcp:17890 tcp:7890
   adb shell settings get global private_dns_mode
   adb shell pm list users
   adb shell pm list packages com.anthropic
   ```
   第二、三条把手机上的端口接到电脑上；换成 19090、17890，是因为电脑自己可能也开着 FlClash。拔过线、重启过手机，要重新运行。`pm list users` 多于一个的，用 `adb shell pm list packages --user 编号 com.anthropic` 看那里面有没有 Claude。电脑是 Windows 的，下面的 `python3` 写成 `python`，`curl` 写成 `curl.exe`。
4. **打开控制接口**：“工具 → 常规 → 入站”里的“外部控制器”，密钥在下面的“外部控制器密钥”里。它只在这台手机自己身上监听。在放小工具的文件夹里建一个 `clash_probe.env`，写三行，小工具会自己读：
   ```
   API=http://127.0.0.1:19090
   PROXY=http://127.0.0.1:17890
   KEY=外部控制器密钥
   ```
   有密钥就能完全控制 FlClash，不要写进报告、截图。测完关掉，删掉这个文件。
5. **请使用者导入两个机场**，你停止截图，等使用者说“好了”再继续：
   - “配置 → 添加配置 → 链接”，导入三次：主机场的链接导两次，名字改成“主机场-家宽”“主机场-简易”；备用机场的导一次，改成“备用机场”。机场的链接平时要先去网站上打开才能下载，使用者知道怎么做。
   - 主机场要导两次，是因为 FlClash 按组名记着点过的节点：在同一份上换来换去，会停在旧的节点上。
   - 每一份都在“编辑”里关掉“自动更新”：链接平时是关着的，自动更新可能拿到一份空的。
   - 不要动使用者原来的配置。
6. **下载五个文件，核对 SHA-256，两份脚本传到手机**（Windows 用 `Get-FileHash -Algorithm SHA256 文件名`）：
   ```
   curl -fsSLO 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-jiakuan.js'
   curl -fsSLO 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-simple.js'
   curl -fsSLO 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-fill.html'
   curl -fsSLO 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py'
   curl -fsSLO 'https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/steady.py'
   shasum -a 256 flclash-jiakuan.js flclash-simple.js flclash-fill.html clash_probe.py steady.py
   adb push flclash-jiakuan.js flclash-simple.js /sdcard/Download/
   ```
   再导入脚本：“配置”页上方的“配置资源 → 脚本 → 添加 → 通过文件导入”，两个都导。备用机场先不填，S4 再填。
7. **记下现状，测完照它恢复**：现在用的是哪份配置；Claude、国外默认各选了什么；手机的品牌、安卓和 FlClash 的版本；还装着哪些别的 VPN（只记名字）。**每次切换配置、换脚本以前，先请使用者退出 Claude**（App 从后台划掉，网页关掉）。

**看结果的办法**：
- **出口在哪个国家**：打开 `https://claude.ai/cdn-cgi/trace`，看 `loc=` 那一行。HK 香港、TW 台湾、JP 日本、SG 新加坡、KR 韩国、US 美国，**CN 就是直连了**。`https://www.cloudflare.com/cdn-cgi/trace` 走“国外默认”，`https://chatgpt.com/cdn-cgi/trace` 走 OpenAI。不要记 `ip=` 那一行。
  - 在电脑上借手机的 FlClash：`curl -s -m 25 -x http://127.0.0.1:17890 https://claude.ai/cdn-cgi/trace`。规则和组都一样，但只代表它们没问题；手机自己的 App 要另外看（S8 到 S13）。
  - 在手机上一律用无痕标签页。**每次先开 cloudflare 那一个，显示 `loc=CN` 就停手**，说明 FlClash 没有接管，不要再开 claude.ai。
- **每条新连接走了哪里**：`python3 clash_probe.py log 60`，列出这 60 秒里手机上哪个 App、去哪里、哪条规则、哪个组和节点，一条不漏。后面加一个词，就只留带这个词的。使用者别的上网记录看完就算，不要存。
- **查地址交给了谁**：FlClash 的“请求 → DNS查询”，点开一条看“上游”。

**看到下面任何一种，先停下来，切回使用者原来的配置，告诉使用者，再照第 6 节查**：Claude 的请求走了 DIRECT、`loc=CN`、香港，或者没选过的地区；`look` 说哪个组里多出了 DIRECT 或 COMPATIBLE（这两个都是直连）；FlClash 自己退出了，或者被系统关掉了。

## 5. 测试项

照编号的顺序做。P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

### S1 基准：用机场自己的配置，连得上几个节点（P0；C1）

先请使用者退出 Claude（App 从后台划掉，网页关掉）。选中“主机场-家宽”（这时还没有选脚本，用的就是机场自己的规则），启动 FlClash，运行 `python3 clash_probe.py nodes`；换成“备用机场”，再运行一次；然后换回来。

记什么：两个机场各连得上几个、每个地区几个；内存（`adb shell dumpsys meminfo com.follow.clash | grep TOTAL`）。后面都和它比。

### S2 选上脚本，先只有主机场（P0；两版；C1、B3）

1. 选中“主机场-家宽”，打开它的菜单里的“扩展”，把“扩展脚本”选成 `flclash-jiakuan`，点上方的“立即应用”。
2. 运行 `python3 clash_probe.py look flclash-jiakuan.js` 和 `python3 clash_probe.py nodes`。记下内存，和点了以后过几秒能上网。
3. 选中“主机场-简易”，脚本选 `flclash-simple`，照做一遍（文件名换成 `flclash-simple.js`）。做完换回家宽版。

- **通过**：没有弹出“脚本运行失败”；`look` 写着“没有发现问题”，家宽版 67 个组、简易版 52 个；连得上的节点和 S1 差不多（相差 3 个以内）。
- **记什么**：内存没有合格线，上次在 Windows 上是 96–98 MB。
- **不通过**：
  - 弹出“脚本运行失败”，什么都打不开：抄下原文。写着“节点写在 proxy-providers 里”的，是这个机场的订阅写法脚本不认，直接告诉维护方。
  - 连得上的节点少了一大截：做一份脚本的副本，删掉 `, ...nodeDns(source, nodes, link)` 这几个字（全文只有一处；删了就整段用机场自己的 DNS），导入、选上，再数一次。好了，就是查节点用的 DNS 被我们改坏了；还是少，就不是 DNS 的事。这份副本只用来找原因，不要留着用：Claude 的网址会交给机场的 DNS。

### S3 一个节点都没有时，会不会漏（P0；两版；A1、A2）

机场到期、订阅拿到一份空的，就是这个样子。先问使用者：这几分钟上不了国外网站。

1. 运行 `python3 clash_probe.py copies`，它写出 `to-phone/none.yaml`。运行 `adb push to-phone/none.yaml /sdcard/Download/` 传到手机，用“添加配置 → 文件”导入，名字写“空”，**先**把扩展脚本选成 `flclash-jiakuan`（没选脚本就用它，全部都是直连）。
2. 再选中它，运行 `python3 clash_probe.py look flclash-jiakuan.js`、`python3 clash_probe.py regions`。再在手机的无痕标签页里依次打开 `https://www.cloudflare.com/cdn-cgi/trace`、`https://chatgpt.com/cdn-cgi/trace`、`https://www.baidu.com`；前两个都打不开，才打开 `https://claude.ai/cdn-cgi/trace`。
3. 扩展脚本换成 `flclash-simple`，再做一遍。做完选回“主机场-家宽”。

- **通过**：`look` 写着“没有发现问题”；五个地区都是“打不开”；国外的三个网页打不开，百度打开了。
- **不通过**：任何一个国外的显示了 `loc=`。抄下它经过的组和成员。

### S4 填上备用机场（P0；两版；C2、C1；最没把握）

1. **请使用者在电脑上用小网页填好两份脚本**，你停止截图，这几个文件也不要打开：
   - 在手机的 FlClash 里，打开“备用机场”那份的菜单，点“更多 → 导出文件”，存到 Download，名字改成 `backup.yaml`。你在电脑上运行 `adb pull /sdcard/Download/backup.yaml .`，再运行 `adb shell rm /sdcard/Download/backup.yaml`。
   - 双击下载好的 `flclash-fill.html`，用浏览器打开。第 1 步选 `flclash-jiakuan.js`；第 2 步跳过；第 3 步选 `backup.yaml`；第 4 步粘贴备用机场的订阅链接，写想要的名字。
   - 名字短一点，**不能带地区名、“家宽”这类字**（例如“香港云”），不然节点会分错组。“主机场名字”可以空着。
   - “备用机场DNS”“备用机场hosts”两格应该自己填上了。空着就记下来，照样往下做。
   - 点“生成”，再点出现的文件名，存下 `flclash-jiakuan-filled.js`。浏览器要是提醒这种文件可能不安全，选“保留”；不要双击打开它。
   - **简易版不用再填一遍**：第 1 步换成 `flclash-simple.js`，第 2 步选刚存下来的 `flclash-jiakuan-filled.js`，五格会自己搬过来，生成，存下 `flclash-simple-filled.js`。
2. 运行 `adb push flclash-jiakuan-filled.js flclash-simple-filled.js /sdcard/Download/` 传到手机，再在手机上“配置资源 → 脚本 → 添加 → 通过文件导入”，两份都导入。选中“主机场-家宽”，在“扩展”里把扩展脚本换成 `flclash-jiakuan-filled`，点“立即应用”。
3. 等 1 分钟，运行 `python3 clash_probe.py look flclash-jiakuan.js 名字` 和 `python3 clash_probe.py nodes 名字`（`名字`换成使用者填的那个，下面都一样）。
4. 内存记两次：刚填好、正常用 15 分钟以后。
5. 换成“主机场-简易”，扩展脚本换成 `flclash-simple-filled`，照做一遍。

- **通过**：`look` 写着“没有发现问题”，每个地区里两个机场的节点都有；备用机场的节点名后面都多了“·名字”，别的字没变；两个机场连得上的个数，各自和 S1 差不多。
- **记什么**：小网页哪一步看不懂、哪一格没有自己填上；内存，上次在 Windows 上，一个机场 96–98 MB，两个机场 148–170 MB。锁屏 10 分钟以后再记一次。手机内存小，FlClash 被系统关掉过的话（`adb shell dumpsys activity exit-info com.follow.clash` 里看），写在报告最前面。
- **备用机场一个节点都没有**：“仪表盘”上点开写着当前配置名字的那张卡片，最下面有“外部资源”，点“备用机场”那一行的“同步”，看报什么错。链接没打开下载、不是 Clash 格式的订阅，都会这样。链接在浏览器里能下载、这里不行的，候选：在副本里把 `"backup"` 那一段的 `"proxy": "DIRECT"` 改成 `"proxy": "国外默认"`（链接的网址在国内打不开时有用）。
- **备用机场连得上的比 S1 少很多**（上一版就是这样）：先请使用者看脚本最上面第四、第五行是不是空的（你不看内容）。
  - 空的：它的配置里有 `hosts:` 这一段，小网页却没读出来，就是小网页的问题。请使用者把那一段的写法照样抄给你，域名换成 `a.example`、`b.example`，写进报告。
  - 填着：可能机场给节点写了不止一个 DNS，小网页只取第一个。候选：请使用者换成第二个，再数一次。
  - 都不是：列出连不上的是哪些地区、哪些类型，它们在 S1 里连不连得上。

### S5 每个组里有什么，从哪里出去（P0；两版；A2、A6、B3、B4、B5、C2）

1. 打开“代理”页看：前五个组是 Claude、OpenAI、Google AI、PayPal、国外默认，接着是点节点的组；Claude 正好五项，顺序和 A6 一样，没点过时选的是第一项；OpenAI 六项，没有香港；PayPal 只有“美国家宽”（简易版是“PayPal·美国固定”，点开只有美国的家宽、蜂窝、星链节点）；“国外默认”前面是七个地区，后面是两个机场的全部节点。
2. 运行 `python3 clash_probe.py regions` 和 `python3 clash_probe.py regions 国外默认`。它会一个个切换、打开，最后恢复原样。
3. 直接点：同一个地区，两个机场各点一个节点（最好是本来同名的两个），各打开一次 cloudflare 的测试网页，看走的是不是点的那一个。

- **通过**：Claude 依次是 SG、TW、JP、US、KR；国外默认依次是 HK、TW、JP、SG、KR、US，“其他地区”是别的国家；直接点的就走那一个。
- **不通过**：哪个地区不对，看它用的是哪个节点。同一个节点在机场自己的配置里 `loc` 也不对，就是名字和出口不符，不是配置的错。简易版里哪个地区打不开，先给它点一个连得上的节点再试。

### S6 点的节点挂了（P0；家宽版；A1、A2、B2）

运行 `python3 clash_probe.py dead 台湾`。它把你点的节点换成连不上的占位，看多久换走、换到哪，再换回来，最后恢复原样。最多要 12 分钟。

- **通过**：先打不开几次，然后变成 `loc=TW`（换成台湾别的家宽节点）；换回真节点以后，过一会儿自己回来；中间没有别的地区。
- **记什么**：换走、换回各用了几秒。
- **不通过**：5 分钟以后还打不开。候选：在副本里把“台湾家宽”那一行的 `"lazy": true` 改成 `false`；再不行，`"interval": 300` 改成 60。

### S7 主机场整个挂了（P0；两版；A2、B2、C2）

1. 选中“主机场-家宽”、两个机场都好的时候，运行 `python3 clash_probe.py copies 名字`。这次的 `to-phone/maindead.yaml` 里，主机场的节点只抄了名字，全都连不上。运行 `adb push to-phone/maindead.yaml /sdcard/Download/` 传到手机，用“添加配置 → 文件”导入，名字写“主机场挂了”，**先**把扩展脚本选成 `flclash-jiakuan-filled`，再选中它。
2. 等 1 分钟，运行 `python3 clash_probe.py regions`；再等 5 分钟，运行一次。
3. 扩展脚本换成 `flclash-simple-filled`，运行 `python3 clash_probe.py regions`，再运行 `python3 clash_probe.py homes 台湾`。

- **通过**：家宽版里，备用机场有家宽节点的地区 `loc` 对，经过的节点带“·名字”；没有的地区打不开。简易版里，`regions` 都打不开（点着的是主机场的节点，它不会自己换）；`homes` 里主机场的打不开，带“·名字”的是 `loc=TW`。没有 CN、没有 HK、没有别的地区。
- 做完选回“主机场-家宽”，删掉测试用的“主机场挂了”和“空”两份。

### S8 按程序认 Claude（P0；A7；最要紧的一项）

1. 运行 `python3 clash_probe.py log 180`，这 3 分钟里请使用者打开 Claude App，发一句“你好”，等回答完，再打开设置看一眼。你不看内容。看“程序”那一列写着 `com.anthropic.claude` 的几行：规则那一列应该是按程序认的（写着 `Process` 开头），连不是 Claude 的网址（统计、报错收集一类）也走 Claude 组。
2. 对照：开着 `log 60`，用浏览器打开 `https://www.cloudflare.com/cdn-cgi/trace`，应该走“国外默认”。
3. FlClash 的“系统代理”开着、关着各做一遍。

- **通过**：Claude App 没有一条走别的组或直连（走 UDP 的被拒绝，也对）；浏览器的对照走了“国外默认”。
- **不通过**：写着“没写程序”的，看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试；安卓 10 以下认不出来，写明版本。名字对不上的，记下它写的是什么；规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

### S9 在浏览器里用一次 Claude（P0；A1、A5）

1. 关掉别的标签页，运行 `python3 clash_probe.py log 120 chrome`（换成使用者的浏览器）。请使用者登录 claude.ai，发一句“你好”，打开设置里的账单页（不付款）。
2. 关掉所有网页，运行 `python3 clash_probe.py log 60 posthog`，只用无痕标签页打开 `https://claude.ai`（不登录）停 1 分钟。有没有列出东西，照实记。

- **通过**：Claude 自己的网址都在 Claude 组；没有一条国外的请求走 DIRECT。
- **记什么**：走了别的组的网址（`challenges.cloudflare.com` 除外）；打开 Claude 有没有卡几秒。

### S10 Claude 的网址有没有交给国内 DNS（P0；A3）

1. **FlClash 自己交给了谁**（刚用过 Claude 就看，FlClash 要在前台）：打开“请求 → DNS查询”，搜 `claude`，再搜 `anthropic`，点开看“上游”，只能是 1.1.1.1、8.8.8.8；搜不到就照实写“记录里没有”。再搜 `baidu` 当对照，应该有。这一页也会列出机场节点的域名，只搜这三个词，不要截整页。
2. **系统拿到的是不是假地址**：先运行 `adb shell ping -c 1 www.cloudflare.com`，第一行括号里是 198.18、198.19 开头的，才运行 `adb shell ping -c 1 claude.ai`；不是的话，说明 FlClash 没有接管，第二条自己就会把 Claude 的网址交给国内 DNS。两条都是这样开头就对了，通不通不用管。
3. **App 自己去问别的 DNS**：把下面这一行存成 `ask53.sh`（换行要用 LF），它会向指定的 DNS 问一次 `claude.ai`：
   ```
   printf '\x2b\x2b\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x06claude\x02ai\x00\x00\x01\x00\x01' | timeout 6 nc -u -q 3 "$1" 53 | xxd -p
   ```
   再运行：
   ```
   adb push ask53.sh /data/local/tmp/
   adb shell sh /data/local/tmp/ask53.sh 223.5.5.5
   adb shell sh /data/local/tmp/ask53.sh 119.29.29.29
   ```
   什么都没打出来，或者最后 8 个字是 `c612`、`c613` 开头（假地址），就对了；是别的，就是真地址。
4. **用一个查 DNS 泄露的网站**，看是谁替它查的地址：
   - **对照**：请使用者退出 Claude，选中“备用机场”（没有选脚本，用的是机场自己的规则），无痕标签页打开 `https://www.dnsleaktest.com`，点 Standard test。预期能看到国内的 DNS（阿里、腾讯），只用来证明这个办法看得见国内 DNS。
   - **正式**：选回“主机场-家宽”，在它的“扩展 → 附加规则”里加一条 `DOMAIN-SUFFIX,dnsleaktest.com,Claude`，立即应用，把浏览器划掉重开，再测一次。做完删掉这条规则。
   - 这个网站打不开，就用 `https://bash.ws/dnsleak`，规则里也换成 `bash.ws`。只记 DNS 是哪家、哪个国家，不记 IP。

- **通过**：第 1 步没有国内的 DNS；第 2、3 步没有真地址；第 4 步对照里有国内 DNS，正式里一个国内的都没有（对照里也没有，就写“证据不足”）。
- **不通过**：写在报告最前面。

### S11 IPv6（P0；用蜂窝网；A4）

FlClash 的 VPN 默认只管 IPv4。安卓的规矩是：VPN 没有管的 IPv6，系统会挡住。要确认真的挡住了。

1. **先看网络有没有 IPv6**：关掉 Wi-Fi 用蜂窝网。请使用者退出 Claude，在 FlClash 里点暂停，用无痕标签页打开 `https://[2606:4700:4700::1111]/cdn-cgi/trace`。`loc=CN` 就是有，能测；打不开就是没有，写“没有条件”。
2. 启动 FlClash，在手机上打开同一个网页和 `https://test-ipv6.com`，再在电脑上运行 `adb shell ping6 -c 2 2606:4700:4700::1111`。
3. “工具 → 网络 → IPv6”关着、开着各做一遍（先问使用者，改完要重新启动 FlClash）。家里 Wi-Fi 也有 IPv6 的话，在 Wi-Fi 下再做一遍。

- **通过**：打不开；或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有国内运营商的 IPv6（只记“有 / 没有”）。
- **不通过**：`loc=CN`，或者 IPv6 关着时 `ping6` 还能通。先看“允许应用绕过VPN”是不是开着，关掉再试。

### S12 国内 App；拦 53 端口有没有误伤（P0；B1）

- **先看这个**：选上脚本以后要是**什么网页都打不开**、又没有弹出“脚本运行失败”，第一个怀疑拦 53 端口那一条。在脚本的副本里删掉 `"DST-PORT,53,REJECT",` 那一行再试，好了就写在报告最前面。
- 运行 `python3 clash_probe.py log 480`，请使用者各用 1 分钟：微信、支付宝、淘宝、哔哩哔哩、地图、银行 App、常玩的游戏；再打开百度、知乎、京东。你不看内容。
- **记什么**：哪个打不开、变慢；没走“国内直连”、DIRECT 的国内网址，走了哪条规则、哪个组；去别人 53 端口被拦下来的，是哪个程序；`amdc.alipay.com`、`sjarvis.taobao.com` 应该是直连。偶尔一两个分错不算不通过。

### S13 断开、重连、重启的那几秒（P0；A1）

FlClash 停着、崩溃、断开重连的那几秒，流量会直接走运营商，配置管不了，要量出来多长。先问使用者，做之前退出 Claude。

把下面几行存成 `gap.sh`（换行要用 LF）。它每秒看一次：查网址得到的是 FlClash 给的假地址，还是真地址。`VPN` 是在 FlClash 里；`DIRECT` 是没人管，这一刻就是直连；`NONE` 是没有网。只在变化的时候记一行：
```
i=0
while [ $i -lt $1 ]; do
  case "$(ping -c 1 -W 1 www.cloudflare.com 2>&1 | head -1)" in
    *"(198.18."*|*"(198.19."*) r=VPN ;;
    *"PING "*) r=DIRECT ;;
    *) r=NONE ;;
  esac
  [ "$r" = "$last" ] || echo "$(date +%T) $r"
  last=$r; i=$((i+1)); sleep 1
done
```
再运行，900 是秒数：
```
adb push gap.sh /data/local/tmp/
adb shell sh /data/local/tmp/gap.sh 900
```
然后一件一件做，每件隔 30 秒，记下几点几分做的：关 Wi-Fi 换成蜂窝，再换回来；锁屏 10 分钟再解锁；在 FlClash 里暂停再启动；从最近任务里把 FlClash 划掉；换到简易版再换回来；重启手机，开机以后**不打开 FlClash**，一连上电脑就重新运行 `gap.sh`，看 VPN 会不会自己连上、要多久。

- **记什么**：每一件，`DIRECT` 有几秒，`NONE` 有几秒，多久恢复。
- **再试安卓自带的总开关（使用者同意才做）**：打开“始终开启的 VPN”和“屏蔽未使用 VPN 的所有连接”，把暂停、划掉、重启三件重做一遍。应该一次 `DIRECT` 都没有，FlClash 停着时整个手机没有网。这是让 Claude 在 FlClash 停着时也不直连的办法。记下有没有别的麻烦（投屏、局域网、某些 App 连不上）。开不开由使用者决定，测完先恢复原样。

### S14 更新、重启以后还在不在（P1；两版；B8）

两个机场都好的时候，在“代理”页里给 Claude、“台湾家宽·手动”（简易版是“台湾”）、PayPal 下面的那个组各选一个和默认不同的。**要在界面上点**：从控制接口切的，FlClash 自己不记。然后依次做，每做一件用 `look` 看一次：

1. 暂停再启动；换到另一版再换回来；退出 FlClash 再打开；重启手机。
2. 假装出了新版：再用一次小网页，第 1 步选原来下载的 `flclash-jiakuan.js`，第 2 步选正在用的 `flclash-jiakuan-filled.js`，别的都不填，五格应该自己搬过来；生成，导入（名字后面会带个数字），在“扩展”里换成它，“立即应用”。
3. 使用者正好要更新订阅的话，点一次“主机场-家宽”的“同步”，再照 S4 的办法点一次备用机场的“同步”。不要专门为了测试去开机场的链接。
4. **机场的链接关着的时候**（打开过 10 分钟以后），再点一次这两处的“同步”：会报失败，节点应该一个不少。变成 0 的，写在报告最前面。

选择、后缀都应该还在；变了的，写清楚是哪一步之后。

### S15 家宽节点的出口对不对（P1；在简易版上做；A2）

先问使用者：别的 AI 做过没有，做过就跳过。先退出 Claude，换到“主机场-简易”，运行 `python3 clash_probe.py homes 新加坡 台湾 日本 美国 韩国`，两个机场的每个家宽节点各打开一次。`loc` 和名字不一致的、打不开的都列出来（不是配置的错，使用者要知道哪几个不能用）。

### S16 其他（P2；只记录）

- **UDP**：“工具 → 网络 → 系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。开着 `python3 clash_probe.py log 180`，用浏览器刷新 `https://cloudflare-quic.com` 5 次，打开 `https://browserleaks.com/webrtc` 看一眼（它应该走“国外默认”），再请使用者打一次 Telegram 语音。没有一条国外的 UDP 走 DIRECT；WebRTC 那一页没有国内的公网地址（只记“有 / 没有”）。没看到 UDP 就写“没取到样本”。
- **其他业务**：各打开一次 ChatGPT、Google、YouTube、Telegram、PayPal 首页，记走的组和节点。
- **过一天**：使用者愿意的话，留着这份配置正常用一天：断过几次，有没有特别慢，VPN 图标消失过几次，FlClash 有没有被系统关掉，耗不耗电。

### S17 断不断（P1；C1）

使用者说过，用我们的配置会不时断一两下，用机场自己的好像不会。是不是真的、断在哪里，还没有查出来，要用数字说话。前后要两个小时，先问使用者什么时候方便；没空就两种各看一遍。

1. **两种配置点同一个节点**，比的才是配置，不是节点。我们的家宽版：“国外默认”选“香港”，“香港·手动”里点主机场的一个节点。另一边是机场自己的配置（选“主机场-简易”，先把它的扩展脚本换成“无”，看完换回来），也点这一个。
2. 先用我们的看 30 分钟，再换成另一边看 30 分钟，然后各再来一遍。同一个网络，中间别的什么都不改。先问使用者上次断的时候手机用的是 Wi-Fi 还是蜂窝网，就在那种网上看；不记得就用 Wi-Fi。在电脑上运行 `python3 steady.py page`，手机连同一个 Wi-Fi，用无痕标签页打开它写的地址；要看蜂窝网的，打开以后关掉手机的 Wi-Fi；再点“开始”。这 30 分钟让网页一直在屏幕上，不锁屏，不切到别的 App（离开过的那几次它不算，会写明）；看完截一张图。插着数据线的，先运行 `adb reverse tcp:8010 tcp:8010`，手机直接打开 `http://127.0.0.1:8010`，不用同一个 Wi-Fi。
3. 有断的，马上去翻软件的日志和连接记录，看那一分钟里发生了什么。

- **通过**：我们的断的次数和长短，和另一边差不多。
- **记什么**：两种配置各断了几段、几点几分、多久；只断国外，还是国内也同时断。
- **怎么判断**：
  - 国内、国外同时断：代理软件自己停了一下，或者网络本身断了。看它有没有被系统关掉过：`adb shell dumpsys activity exit-info com.follow.clash`。
  - 只断国外，两种配置一样多：是机场的线路，不是配置的问题。
  - 只断国外，我们的明显多：看每两段之间隔的是不是 5 分钟的倍数，我们每 5 分钟测一轮节点。候选：在副本里把 `"interval": 300` 全部改成 3600，再看 30 分钟。
  - 我们的明显多，又找不到原因：把两份配置的通用设置（DNS、IPv6、超时这些）逐行比，不一样的一次换一行到副本里再看，找出是哪一行。换 IPv6 那一行只是为了找原因，不能当补丁：Claude 可能从 IPv6 漏出去。

**收尾**：恢复原来的配置、选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；电脑上删掉 `clash_probe.env`、`to-phone`、`backup.yaml`、改过的副本和临时的记录文件，**两份 `-filled.js` 留给使用者**（以后换新版，小网页第 2 步要选它；里面有机场的链接，别发给别人）；运行 `adb shell rm -f /data/local/tmp/ask53.sh /data/local/tmp/gap.sh /sdcard/Download/flclash-jiakuan.js /sdcard/Download/flclash-simple.js /sdcard/Download/flclash-jiakuan-filled.js /sdcard/Download/flclash-simple-filled.js /sdcard/Download/none.yaml /sdcard/Download/maindead.yaml`；在 FlClash 里删掉测试用的配置和副本；请使用者关掉“USB 调试”。

## 6. 发现问题：先测准，再试着改

使用者希望你不只是报告问题，还试着把它修好。

1. **先测准。** 同样的步骤，用新连接重复 3 次。先排除：旧连接还走着旧节点；节点本身坏了（同一个节点在机场自己的配置里也不通）；还开着别的代理 App；FlClash 的出站模式不是“规则”（`look` 第一行会显示）。
2. **在副本上改一处再试**，不动使用者正在用的那份。改之前、改之后，同样的步骤各做一遍，写成对照表。每一项测试后面写了候选的改法，也可以用你自己想的。
3. **写成源代码的补丁。** 配置是程序生成的，直接改 `dist/` 里的文件，下次生成就没了。脚本由 `generator/emit_flclash.py` 生成，做事的部分是 `generator/flclash_script.js`，小网页是 `generator/flclash_fill.html` 加 `generator/clash_text.js`，家宽版的组在 `generator/home.py`，网址在 `source/`。
   ```
   git clone https://github.com/ixxooxo-alt/proxy.git && cd proxy && git checkout 13ddbafeb856f95b0a91d24aa957af80b1b424c7
   python3 -m pip install --user pyyaml==6.0.3
   # 先在 tests/ 里加一条能抓到这个问题的测试，再改代码，然后：
   python3 build.py && python3 build.py --check && (cd tests && python3 -m unittest discover)
   git diff > 问题编号.patch
   ```
   要 Python 3.10 以上；全部测试一次约 20 分钟。写不成补丁也没关系：改了哪一行、改成什么、前后对照，写清楚就行。
4. **用改好的配置复测一遍，再交回**：补丁、前后对照、还没把握的地方。进不进正式版，由维护方核对以后定。

## 7. 绝对不要

- 不要问、不要看、不要记订阅链接。填链接交给使用者：你停止截图，等使用者说“填好了”再继续，之后也不要再打开那个页面。
- 报告、截图、命令输出里不能出现：订阅链接；节点的服务器地址、端口、密码；**机场的名字和域名**（写“主机场”“备用机场”，使用者填的名字也用它们代替）；使用者的公网 IP、局域网地址、Wi-Fi 名称、账号、邮箱。节点本来的名字可以写；出口只写国家代码。
- 不要覆盖、删除使用者现有的配置和订阅。
- 除了第 3 节的文件，不要装别的脚本、配置；不要装证书，不要开 MITM。
- 不要付款、发消息。要登录的 App 由使用者自己操作，你不看内容。
- 没验证的不要写成“通过”。语法检查、规则模拟、组里显示选中了谁，都不等于流量真的从那里走。
- 看到的事实、你的推断、没测的，分开写。
- 不要推送到 `main` 和 `claude/r23-residential-groups`。以前的报告分支不要改、不要删。

## 8. 交回什么

一份 Markdown 报告：

```
# FlClash（安卓） 真机测试报告（配置 2026.12.24-1，提交 13ddbaf）
## 一、结论        第 1 节每一条：通过 / 不通过 / 证据不足 / 没测，各一句依据；严重问题（没有就写“没有”）
## 二、环境        设备、系统版本、App 版本和构建号、网络（Wi-Fi / 蜂窝，有没有 IPv6）、第 4 节记的设置
## 三、逐项结果    | 编号 | 哪一版 | 结论 | 看到了什么 | 证据 |
## 四、给使用者的步骤  按钮叫什么、在哪里，写给不懂技术的人照着点
## 五、问题和补丁  现象、重复了几次、是哪一层的问题、试过的改法、前后对照、补丁文件名
## 六、没测的和原因；推断（写依据）
## 七、收尾        现在用的是哪份配置；改过的选择和开关恢复了没有；临时的文件删了没有
```

能推送的话：新建分支 `audit/flclash-android-2026.12.24-1`，报告放 `docs/evidence/`，补丁放 `fix/`，脚本放 `device-tools/`。不能推送，就把文件直接交给使用者。**标着 P0 的做完先交一次**，维护方可能据此先改一版。
