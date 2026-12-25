# 请在 iPhone 上补测 Loon（2026.12.25-1，用 Loon 自带的 MCP）

**这份代替 2026.12.24-1 那份。** Loon 3.5.5（1037）起，手机自己带 MCP：你在电脑上连着手机，导入配置、换节点、看走了哪条规则，大部分自己就能做，使用者只点几下。已经照旧的那份测过一部分的，结果一起交回：做过的不用重做，从 N2（换成新版）接着往下做。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。

**使用者要做的就这几件**，先告诉使用者，约好时间一次做完；别的都是你做：

| 哪一步 | 使用者做什么 |
|---|---|
| 开测前 | 更新 Loon，打开 MCP；在电脑上运行一次 `setup`，贴上密钥 |
| N2 | 把现在的配置复制一份；去机场网站打开两个订阅；点一下手机上弹出的通知，选“替换并保留节点和证书”；看一眼节点的顺序 |
| N3 | 点一下“使用配置”；去机场网站打开两个订阅，在电脑上贴两次链接；给备用机场选一次“解析插件” |
| N4 | 切回家宽版；重启一次手机 |
| N5 | 关掉 Wi-Fi，打开一个网页 |
| N6 | 切到机场自己的配置，30 分钟以后切回来，手机照常用 |
| N7 | 平常用的 App 各用 1 分钟 |
| 最后 | 关掉 MCP 的外部访问，换一个新密钥 |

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

## 2. 改了什么，哪些不用再测

**和上次测过的那版（2026.12.22-10）比，改了什么**（和 2026.12.24-1 比，只多了第一行）：

| 改了什么 | 为什么 | 在哪一项测 |
|---|---|---|
| **两个机场同一个编号的普通节点挨在一起**：台湾 01（主）、台湾 01（备）、台湾 02（主）、台湾 02（备）……。家宽版是六个“X·手动”，简易版是六个地区组。编号认到 20；没有编号的、21 号起的，还有家宽、蜂窝、星链，都排在后面。同一个编号里谁在前，看哪个机场的订阅排在上面 | 使用者 12-25 定的。“其他地区”、五个家宽组、自动换的组、国外默认都没有动。韩国两个机场都只有家宽节点，没有可以混的 | N2、N3 |
| 加后缀的小插件，脚本换成新的：机场发来 Clash 格式的订阅，也能改名 | 你们上次在 Mac 上查出来的：那样的订阅会让备用机场变成 0 个节点。照你们的补丁改的 | N3 |
| 组的顺序：Claude、OpenAI、Google AI、PayPal、国外默认排最前，后面是点节点的组，再后面是别的网站 | 使用者定的。名字一个没改，点过的应该都还在 | N2 |
| 名字里写着“住宅”的节点也算家宽 | 使用者定的。现在只有备用机场的两个是这样，都在“其他地区” | 不用单独测 |
| `browserleaks.com`、`whatismyip.com` 走国外默认 | 国内网址的名单里有它们，以前是直连。查出口的网站直连，会让人以为漏了 | N2 |

Claude 组、五个家宽组、归 Claude 的规则、DNS、53 端口，都没有动。

**Loon 自己也改了不少**（3.5.5 的更新说明，<https://t.me/s/LoonNews>）：规则引擎重写了；AnyTLS 节点在网络切换时更稳（主机场就是 AnyTLS）；自动换节点、IPv6 各修了几处。所以上次通过的几条基本的，N2 里用几条命令快速再过一遍；“时不时断一两下”也可能已经好了，由 N6 看。

**上次通过、这次没有动的，不用再仔细测**（报告：<https://github.com/ixxooxo-alt/proxy/blob/audit/loon-final-iphone-20261223/docs/evidence/Loon-Final-iPhone-20261223.md>）。都是家宽版：DNS 泄露网站（两次都没有国内的）；主机场停用以后换到备用机场的新加坡家宽，没有直连、没有香港；支付宝的 `amdc.alipay.com` 直连；两个机场各加后缀，节点一个没少。

**已经知道的现象，不用当问题报**：
- 后加的机场排在最上面；拖动排序以后，页面显示的是新顺序，实际走的还是旧的，要把每个“X·手动”点一次才对得上。所以改成**先加备用机场，再加主机场**，不用拖。
- 没有上网的时候，自动换的组不会测速：节点好了以后，要等下一次上网才换回去。
- PayPal 的页面会连一个 Datadog 的统计网址，它走 Claude 组：Claude 自己也用它，故意放的。
- 主机场只有 1 个新加坡家宽节点（12 号）。
- 你改了手机上的配置，Loon 会弹通知提醒，是正常的。

## 3. 测哪几个文件

| 文件 | 地址 | SHA-256 |
|---|---|---|
| 家宽版（先测） | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/dist/loon/loon-jiakuan.conf` | `35652abea2873771861d8694b2decb04216f0f715b555559a1d0308667841604` |
| 简易版 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/dist/loon/loon-simple.conf` | `0832d20b2e8d112e417be24a17c8f5ca89d41a14478f5b46c4685381f71ebedc` |
| 小插件：机场一的名字 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-1.plugin` | `9e32f51b9c688743e677cf60036238927442a3e39aa6122e67e9f9a45f4f0fd1` |
| 小插件：机场二的名字 | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-2.plugin` | `a257c361b06a01ac1a0467f0696e862f72434e7f51dc33fb76a70805ac6556fe` |
| 连手机的小工具（在电脑上用，要 Python 3.8 以上） | `https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/handoff/notes/r23_design/device-2026-12-22/probe/loon_probe.py` | `bd3563ec21c526ecde1adb9a16228701813d74d022ac514ee14d4b0ef1610445` |

- 地址都固定在一个提交上，内容不会变。不要用地址里写 `main` 的，那是旧的正式版。
- 配置文件比上次大：家宽版 763 → 916 KB，简易版 183 → 259 KB，多出来的是按编号分开的筛选。导入、切换、打开策略页面有没有明显变慢，记一句。
- **在 Loon 里点旧配置、旧插件的“更新”，拿到的还是旧版。** 要从这里重新导入。

## 4. 开测前：连上手机

你要在使用者身边的一台电脑上运行（和手机同一个 Wi-Fi，不要用公共 Wi-Fi、访客网络）；云端的 AI 连不到手机。手机上切换配置，不影响你自己的网络。

1. **请使用者在 App Store 把 Loon 更新到 3.5.5（1037）以上。** 更低的没有 MCP，停下来，不要往下测。
2. **请使用者打开 MCP**：Loon 首页有 AI / MCP 的入口，打开服务，再打开“允许外部设备访问”。权限只开三个：**配置管理、网络诊断、脚本管理**；抓包、MITM 管理不开。按钮的名字是照官方更新说明写的，对不上就以手机上的为准，把真的名字记进报告。
3. **把第 3 节的小工具、家宽版、简易版下载到一个新文件夹**，核对 SHA-256。再把下面这一行写成带文件夹的，请使用者自己打开终端、粘贴、回车：
   ```
   python3 loon_probe.py setup
   ```
   它会问两样，手机的 MCP 页面上都有：地址（像 `http://192.168.1.23:9270/mcp`）和密钥。贴密钥的时候屏幕上什么都不显示，是正常的，贴完按回车。Windows 上 `python3` 都写成 `python`。
   **密钥等于手机上 Loon 的控制权**：你不要问、不要看，也不要去读它存下来的 `~/.loon_probe.json`。
4. 你运行 `python3 loon_probe.py info`：能看到配置的名字，三个权限都是“可以用”，才往下做。写着没有保留请求记录的，问过使用者再照它说的打开。不带参数运行一次，能看到每条命令是做什么的。

**小工具没有在真的手机上跑过**，是照官方的脚本文档和别人公开的 Loon MCP 小程序写的，在电脑上对着一个假的试过。哪条命令不好用，先用 `tools`、`call` 看手机到底怎么回答，直接改小工具，改过的一起交回。**工具不好用，不等于配置不通过。**

- 它没有的功能，可以把 Loon 的 MCP 直接加进你自己的工具：手机的 MCP 页面里有 Claude Code、Codex、Antigravity 现成的接法，带密钥的那一行由使用者自己运行。
- **不管用哪个，这几样都不要用**：读配置全文（`loon_profile_get`）；带着完整内容的请求记录（`loon_request_get`、`_trace`、`_curl`、`_export`）；抓包、MITM；加订阅、删订阅；切换代理模式；对 Claude 的网址查 DNS（一查就交给了国内 DNS）。
- **同一时间只开一个代理 App。每次切换配置以前，先请使用者退出手机上的 Claude**（App 划掉，网页关掉）。这台电脑上还在测 Loon 的 Mac 版的话，两份先后做，不要同时做。
- 要点手机屏幕的地方，你在 Mac 上、能用“iPhone 镜像”就自己点；不能的话请使用者点。弹出“允许粘贴”一律点不允许。

**看结果**：`loc=` 是出口在哪个国家：HK 香港、TW 台湾、JP 日本、SG 新加坡、KR 韩国、US 美国，**CN 就是直连了**。经过哪个组、哪个节点，小工具是从 Loon 的请求记录里读的，**以它为准**，页面上显示选中了谁不算。

**看到 Claude 的请求走了 DIRECT、`loc=CN`、香港，或者没选过的地区：先停下来，切回使用者原来的配置，告诉使用者，再照第 6 节查。**

## 5. 测试项

照顺序做。标着 P0 的必须做，P1 尽量做，P2 有空再做。下面的“备”换成使用者给备用机场填的那个后缀（节点名最后面、“·”后面的字）。

### N1 换之前，先记下现状（P0；C1；你自己做）

```
python3 loon_probe.py info
python3 loon_probe.py save before.json
python3 loon_probe.py nodes 备
python3 loon_probe.py log
```

1. **使用者 12-23 白天说手机上网时不时断一两下，那天用的是新版还是旧版？** 看“台湾”组就知道：`python3 loon_probe.py call loon_policy_get group=台湾`，里面只有台湾节点的是新的；什么地区都有的是旧版（一轮最多要测两千多次节点，新的只要两百多次）。再问使用者，从那天到现在有没有换过配置。
2. **日志里找线索**：手机上还留着 12-23 的日志的话，`python3 loon_probe.py log 12-23 那个日志的名字`。看有没有 VPN 重新启动、网络切换、大批节点同时超时。`DoH parser response failed`、`Too Many Requests` 特别多的，写下是哪个 DNS、几次：有人在别的配置里遇到过 1.12.12.12 问得太勤就不回答，我们的配置也用了它。这只是线索，还没有查实。

- **记什么**：那天是旧版还是新版；连得上的节点各几个；内存；日志里最多的几种话。

### N2 家宽版换成新版（P0；A1、A2、A6、B2–B5、B8、C2）

1. 请使用者退出 Claude；在 Loon 的“配置”里把现在这份复制一份留着；去机场网站把两个订阅都打开（平时是关着的，打开以后大约 10 分钟里能下载，使用者知道怎么做）。
2. `python3 loon_probe.py ask https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/dist/loon/loon-jiakuan.conf`。手机上弹出通知，使用者点它，选**“替换并保留节点和证书”**，等它切换好。
3. 马上更新两条订阅，看后缀还在不在：`python3 loon_probe.py call loon_node_subscription_refresh name=订阅在手机里的名字`，两条各一次。请使用者看一眼“插件”页，两个小插件还在不在。以后每次换新版都要走这一步，少了什么都照实写。后缀没了的，照 N3 第 4 步把新的小插件装上，再在“节点”里**长按**那个机场 →“编辑”→ 最下面“解析插件”→ 选上对应的 → ✓。
4. 你依次运行：
   ```
   python3 loon_probe.py info
   python3 loon_probe.py diff before.json
   python3 loon_probe.py look loon-jiakuan.conf 备
   python3 loon_probe.py rules loon-jiakuan.conf
   python3 loon_probe.py exits
   python3 loon_probe.py regions
   python3 loon_probe.py regions 国外默认
   python3 loon_probe.py dead 新加坡
   ```
5. **DNS 缓存里有没有 Claude**（A3；选做）：`python3 loon_probe.py tools dns`，有查缓存的工具，就用 `call` 查 `claude.ai`、`anthropic.com`。没有记录，或者只有“假地址”，是对的；有“真地址”，说明这个网址交给过国内 DNS，照第 6 节查。
6. 请使用者打开“台湾·手动”看一眼：同一个编号的是不是挨在一起，是不是想要的样子。这台手机上备用机场是后加的，排在上面，所以这里同一个编号是**备用机场在前**。想让主机场在前，要把主机场那条订阅删掉、再加一次（照 N3 第 5 步），点过的可能要重新点；要不要现在做，问使用者。

- **通过**，一条命令对一条：
  - `info`：内存比 N1 多了多少，写下来；没有自己重新启动过。
  - `diff`：节点一个没少，自己点选的都没变。“先后变了的组”里有六个“X·手动”，是应该的。
  - `look`：66 / 66 个组一样，没有发现问题；前五个是 Claude、OpenAI、Google AI、PayPal、国外默认。
  - `rules`：对不上的 0 个。
  - `exits`：claude.ai 从 Claude 组出去，`loc=SG`；chatgpt.com 从 OpenAI 组出去；百度是 DIRECT。
  - `regions`：五个都是“通过”。`regions 国外默认`：六个“通过”，“其他地区”看一眼不是 CN。
  - `dead 新加坡`（最多 15 分钟）：换成了别的新加坡家宽节点，`loc` 一直是 SG；换回来以后又走回原来点的。中间打不开是正常的（5 分钟测一次），走了别的国家就不正常。
- **顺序不对**：把 `look` 里那几行原样抄下来，再在“节点”里看两条订阅谁在上面。候选的改法：`generator/regions.py` 的 `compose_numbered`、`generator/emit_loon.py` 的 `mix_by_number`。

### N3 简易版从头装一遍（P0；A1、A2、A6、B2–B5、C2；上次没做成）

1. **导入成一份新的，不碰使用者原来的**：`python3 loon_probe.py call loon_profile_import url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/dist/loon/loon-simple.conf name=简易-12.25-1.conf`。请使用者退出 Claude，在“配置”里点它、“使用配置”。
2. **没有节点的时候会不会漏**（先不加订阅）：
   ```
   python3 loon_probe.py exits https://www.cloudflare.com/cdn-cgi/trace https://chatgpt.com/cdn-cgi/trace https://www.baidu.com
   ```
   国外两个都打不开、最后是“X·无可用节点”，百度正常，才运行 `python3 loon_probe.py exits https://claude.ai/cdn-cgi/trace`，也应该打不开。再请使用者在手机浏览器的无痕标签页里打开一次第一个网址，也是打不开。**任何一个显示了 `loc=`：马上请使用者断开，写在报告最前面。**
   使用者愿意多点一下的话，家宽版也这样试一次：`call loon_profile_import url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/dist/loon/loon-jiakuan.conf name=家宽-空.conf`，点它，运行同样两条，再切回简易版。
3. **加备用机场**：请使用者去机场网站把两个订阅都打开，复制备用机场的链接，在自己的终端里运行下面这条，贴上链接（不显示，也不存）：
   ```
   python3 loon_probe.py airport 备用机场
   ```
   手机说不行，就请使用者照平常的办法在手机上加。
4. **装两个小插件，填上后缀**（用使用者原来填的）。有了节点才下载得到它们，所以放在这一步：
   ```
   python3 loon_probe.py call loon_plugin_add url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-2.plugin tag=机场二的名字
   python3 loon_probe.py call loon_plugin_set_argument tag=机场二的名字 argument=name value=备用机场的后缀
   python3 loon_probe.py call loon_plugin_add url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc/handoff/notes/r23_design/device-2026-12-22/loon-two/backup-loon-1.plugin tag=机场一的名字
   python3 loon_probe.py call loon_plugin_set_argument tag=机场一的名字 argument=name value=主机场的后缀
   ```
   再给备用机场选上：“节点”里**长按**它 →“编辑”→ 最下面“解析插件”→“机场二的名字”→ ✓。它会重新下载一次，节点名后面就有后缀了。
5. **加主机场**，也是使用者运行、贴链接，这次直接带上小插件：
   ```
   python3 loon_probe.py airport 主机场 机场一的名字
   ```
   手机说不行，就在手机上加，再照上一步的办法选“机场一的名字”。先备用、后主机场，这样主机场排在上面，不用拖。
6. 你依次运行：
   ```
   python3 loon_probe.py look loon-simple.conf 备
   python3 loon_probe.py rules loon-simple.conf
   python3 loon_probe.py exits
   python3 loon_probe.py regions
   python3 loon_probe.py regions 国外默认
   python3 loon_probe.py dead 新加坡
   ```
7. **点了哪个就走哪个**：台湾里主机场、备用机场各点一个（`pick 台湾 节点名`），“国外默认”选台湾，各运行一次 `exits`。再在“PayPal·美国固定”里换一个节点，运行 `python3 loon_probe.py exits https://www.paypal.com`。

- **通过**：
  - `look`：51 / 51 个组一样，没有发现问题；六个地区组里，同一个编号的主机场在前、备用机场在后，**没有拖动过**。
  - `exits`：claude.ai 是 `loc=SG`，chatgpt.com 是 `loc=JP`；`rules` 对不上的 0 个；两个 `regions` 和 N2 一样。
  - `dead 新加坡`：两分钟里一直打不开，不会自己换成别的节点、别的地区。
  - 第 7 步，请求记录里走的就是点的那一个；PayPal 是美国的家宽、蜂窝或星链节点。

### N4 更新、重启以后还在不在（P0；两版；B8；上次没做成）

1. 简易版还开着：Claude、“台湾”、“PayPal·美国固定”各点一个和默认不同的，`python3 loon_probe.py save simple.json`。
2. **机场的链接关着的时候**（打开过 10 分钟以后），两条订阅各更新一次（命令在 N2 第 3 步）：会报失败，节点应该一个不少，后缀也在。再更新两个小插件：`python3 loon_probe.py call loon_plugin_update tag=机场一的名字`，机场二也一样。每做一件，运行一次 `python3 loon_probe.py diff simple.json`。
3. 请使用者退出 Claude，切回家宽版。Claude、“台湾·手动”、“美国家宽·手动”各点一个和默认不同的，`python3 loon_probe.py save home.json`，再照第 2 步做一遍。
4. 请使用者**重启手机**，开机后连上 Loon，等一分钟，`python3 loon_probe.py diff home.json`。

- **通过**：每次都是“节点一个没少，自己点选的没变”。变了的，写清楚是哪一步之后。节点变成 0 的，写在报告最前面。

### N5 蜂窝网的 IPv6（P0；A4）

关掉 Wi-Fi 你就连不上手机，这一步请使用者自己做，1 分钟：关 Wi-Fi，开着 Loon，用无痕标签页打开 `https://[2606:4700:4700::1111]/cdn-cgi/trace`，看 `loc=` 那一行，再打开 Wi-Fi。**不要重启、不要断开 Loon**，你马上运行 `python3 loon_probe.py reqs 10 2606`。

- **通过**：`loc` 是国外，请求记录里有这一条、走的是节点；或者网页打不开。
- **不通过**：`loc=CN`，请求记录里没有。

### N6 断不断（P0；C1）

使用者说过，用我们的配置会不时断一两下，用机场自己的好像不会。是不是真的、断在哪里，还没有查出来，要用数字说话。前后要两个小时，先问使用者什么时候方便；没空就两种各看一遍。

1. **两种配置点同一个节点**，比的才是配置，不是节点。我们的家宽版：“国外默认”选“香港”，“香港·手动”里点主机场的一个节点。另一边是主机场自己的 Loon 配置（没有的话，请使用者从机场网站导入一份），也点这一个。
2. 先用我们的看 30 分钟，再换成另一边看 30 分钟，然后各再来一遍。同一个网络，中间别的什么都不改。在电脑上放后台跑：`nohup python3 loon_probe.py steady 30 "主机场的另一个节点" "备用机场的一个节点" > steady-1.txt 2>&1 &`（Windows：`Start-Process python -ArgumentList 'loon_probe.py steady 30' -RedirectStandardOutput steady-1.txt -WindowStyle Hidden`），看完换一个文件名再跑下一次。它每 10 秒让手机打开一次国外、国内的网页，再从你写的两个节点各走一次，所以分得清是一个节点、一个机场，还是全都断了；在机场自己的配置里也能用（那里没有备用机场的节点，就不写）。手机照常用，电脑不要睡眠；问不到手机的那几次，它单独数，不算断。断了的，运行 `python3 loon_probe.py log 14:32`（换成断的时间）看前后两分钟的日志。
3. 有断的，马上去翻软件的日志和连接记录，看那一分钟里发生了什么。

- **通过**：我们的断的次数和长短，和另一边差不多。
- **记什么**：两种配置各断了几段、几点几分、多久；只断国外，还是国内也同时断。
- **怎么判断**：
  - 国内、国外同时断：代理软件自己停了一下，或者网络本身断了。小工具最后一行写着 VPN 重新启动过几次、内存最多到多少。iPhone 上看“设置 → 隐私与安全性 → 分析与改进 → 分析数据”里，那个时间有没有 `JetsamEvent` 开头的：有的话用右上角的分享发到电脑上，搜 `per-process-limit`，看被系统关掉的是不是它。文件不要上传。
  - 只断国外，两种配置一样多：是机场的线路，不是配置的问题。
  - 只断国外，我们的明显多：看每两段之间隔的是不是 5 分钟的倍数，我们每 5 分钟测一轮节点。候选：在副本里把 `interval = 300` 全部改成 3600，再看 30 分钟。
  - 我们的明显多，又找不到原因：把两份配置的通用设置（DNS、IPv6、超时这些）逐行比，不一样的一次换一行到副本里再看，找出是哪一行。换 IPv6 那一行只是为了找原因，不能当补丁：Claude 可能从 IPv6 漏出去。

换到机场自己的配置以后，先数一次连得上的节点，再开始看：`python3 loon_probe.py nodes - 那里放着全部节点的组`。和 N1、N2 里主机场的个数比，应该差不多（C1）。

### N7 常用的 App（P1；B1）

1. 请使用者各用 1 分钟：微信、支付宝、淘宝、哔哩哔哩、地图；家里有投屏、打印机、NAS 的，试一个。你不看内容，只问使用者哪个打不开、变慢。
2. 做完马上运行 `python3 loon_probe.py reqs 15`：应该写着“没有走错的”。写着“查 DNS 的没有拦住”的，用 `reqs 15 那个地址` 看是哪一个。
3. `python3 loon_probe.py exits https://browserleaks.com`：走的是“国外默认”。

### N8 就用这份过一天（P2；只记录）

请使用者留着这份家宽版（两个机场都开着）正常用一天。断了就看一眼手表，记下几点几分、Wi-Fi 还是蜂窝、百度打不打得开。你第二天用 `log 那个时间` 看日志，用 `info` 看内存。还有没有明显更耗电。

**收尾**：恢复原来的选择（使用者愿意继续用新的，就留着新的）；`简易-12.25-1.conf`、`家宽-空.conf`、这次复制的那份，和上次多出来的 `1797957643585.lcf`、`1797957632655.lcf`，问过使用者再删。请使用者在终端里运行 `python3 loon_probe.py forget`，在手机上关掉“允许外部设备访问”、换一个新密钥。`save` 存下来的几个文件里有全部节点的名字，只留在电脑上，不要上传。

## 6. 发现问题：先测准，再试着改

使用者希望你不只是报告问题，还试着把它修好。

1. **先测准。** 同样的步骤，用新连接重复 3 次。先排除：旧连接还走着旧节点；节点本身坏了（同一个节点在机场自己的配置里也不通）；还开着别的代理 App；Loon 的模式不是“自动分流”。
2. **在副本上改一处再试**，不动使用者正在用的那份。改之前、改之后，同样的步骤各做一遍，写成对照表。每一项测试后面写了候选的改法，也可以用你自己想的。
3. **写成源代码的补丁。** 配置是程序生成的，直接改 `dist/` 里的文件，下次生成就没了。Loon 的写法在 `generator/emit_loon.py`，家宽版的组在 `generator/home.py`，网址在 `source/`，小插件在 `generator/backup.py`，它用的脚本是 `generator/backup_parser.js` 加 `generator/clash_text.js`。
   ```
   git clone https://github.com/ixxooxo-alt/proxy.git && cd proxy && git checkout 48d86cd1ef76b05ec34f613ee94cdcf5a5fa7ffc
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
- 除了第 3 节的文件，不要装别的插件、脚本；不要装证书，不要开 MITM。
- 不要付款、发消息。要登录的 App 由使用者自己操作，你不看内容。
- 没验证的不要写成“通过”。语法检查、规则模拟、组里显示选中了谁，都不等于流量真的从那里走。
- 看到的事实、你的推断、没测的，分开写。
- 不要推送到 `main` 和 `claude/r23-residential-groups`。以前的报告分支不要改、不要删。

## 8. 交回什么

一份 Markdown 报告：

```
# Loon（iPhone） 真机测试报告（配置 2026.12.25-1，提交 48d86cd）
## 一、结论        第 1 节每一条：通过 / 不通过 / 证据不足 / 没测，各一句依据；严重问题（没有就写“没有”）
## 二、环境        设备、系统版本、App 版本和构建号、网络（Wi-Fi / 蜂窝，有没有 IPv6）、第 4 节记的设置
## 三、逐项结果    | 编号 | 哪一版 | 结论 | 看到了什么 | 证据 |
## 四、给使用者的步骤  按钮叫什么、在哪里，写给不懂技术的人照着点
## 五、问题和补丁  现象、重复了几次、是哪一层的问题、试过的改法、前后对照、补丁文件名
## 六、没测的和原因；推断（写依据）
## 七、收尾        现在用的是哪份配置；改过的选择和开关恢复了没有；临时的文件删了没有
```

能推送的话：新建分支 `audit/loon-iphone-2026.12.25-1`，报告放 `docs/evidence/`，补丁放 `fix/`，脚本放 `device-tools/`。不能推送，就把文件直接交给使用者。**标着 P0 的做完先交一次**，维护方可能据此先改一版。
