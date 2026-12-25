# 请在 iPhone 上补测 Loon（{VERSION}，用 Loon 自带的 MCP）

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

{{要求}}

## 2. 改了什么，哪些不用再测

{{Loon改动}}

**Loon 自己也改了不少**（3.5.5 的更新说明，<https://t.me/s/LoonNews>）：规则引擎重写了；AnyTLS 节点在网络切换时更稳（主机场就是 AnyTLS）；自动换节点、IPv6 各修了几处。所以上次通过的几条基本的，N2 里用几条命令快速再过一遍；“时不时断一两下”也可能已经好了，由 N6 看。

**上次通过、这次没有动的，不用再仔细测**（报告：<https://github.com/ixxooxo-alt/proxy/blob/audit/loon-final-iphone-20261223/docs/evidence/Loon-Final-iPhone-20261223.md>）。都是家宽版：DNS 泄露网站（两次都没有国内的）；主机场停用以后换到备用机场的新加坡家宽，没有直连、没有香港；支付宝的 `amdc.alipay.com` 直连；两个机场各加后缀，节点一个没少。

**已经知道的现象，不用当问题报**：
- 后加的机场排在最上面；拖动排序以后，页面显示的是新顺序，实际走的还是旧的，要把每个“X·手动”点一次才对得上。所以改成**先加备用机场，再加主机场**，不用拖。
- 没有上网的时候，自动换的组不会测速：节点好了以后，要等下一次上网才换回去。
- PayPal 的页面会连一个 Datadog 的统计网址，它走 Claude 组：Claude 自己也用它，故意放的。
- 主机场只有 1 个新加坡家宽节点（12 号）。
- 你改了手机上的配置，Loon 会弹通知提醒，是正常的。

{{Loon文件}}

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
2. `python3 loon_probe.py ask {URL_HOME}`。手机上弹出通知，使用者点它，选**“替换并保留节点和证书”**，等它切换好。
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

1. **导入成一份新的，不碰使用者原来的**：`python3 loon_probe.py call loon_profile_import url={URL_SIMPLE} name=简易-{SHORT}.conf`。请使用者退出 Claude，在“配置”里点它、“使用配置”。
2. **没有节点的时候会不会漏**（先不加订阅）：
   ```
   python3 loon_probe.py exits https://www.cloudflare.com/cdn-cgi/trace https://chatgpt.com/cdn-cgi/trace https://www.baidu.com
   ```
   国外两个都打不开、最后是“X·无可用节点”，百度正常，才运行 `python3 loon_probe.py exits https://claude.ai/cdn-cgi/trace`，也应该打不开。再请使用者在手机浏览器的无痕标签页里打开一次第一个网址，也是打不开。**任何一个显示了 `loc=`：马上请使用者断开，写在报告最前面。**
   使用者愿意多点一下的话，家宽版也这样试一次：`call loon_profile_import url={URL_HOME} name=家宽-空.conf`，点它，运行同样两条，再切回简易版。
3. **加备用机场**：请使用者去机场网站把两个订阅都打开，复制备用机场的链接，在自己的终端里运行下面这条，贴上链接（不显示，也不存）：
   ```
   python3 loon_probe.py airport 备用机场
   ```
   手机说不行，就请使用者照平常的办法在手机上加。
4. **装两个小插件，填上后缀**（用使用者原来填的）。有了节点才下载得到它们，所以放在这一步：
   ```
   python3 loon_probe.py call loon_plugin_add url={URL_TWO} tag=机场二的名字
   python3 loon_probe.py call loon_plugin_set_argument tag=机场二的名字 argument=name value=备用机场的后缀
   python3 loon_probe.py call loon_plugin_add url={URL_ONE} tag=机场一的名字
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

{{断不断}}

换到机场自己的配置以后，先数一次连得上的节点，再开始看：`python3 loon_probe.py nodes - 那里放着全部节点的组`。和 N1、N2 里主机场的个数比，应该差不多（C1）。

### N7 常用的 App（P1；B1）

1. 请使用者各用 1 分钟：微信、支付宝、淘宝、哔哩哔哩、地图；家里有投屏、打印机、NAS 的，试一个。你不看内容，只问使用者哪个打不开、变慢。
2. 做完马上运行 `python3 loon_probe.py reqs 15`：应该写着“没有走错的”。写着“查 DNS 的没有拦住”的，用 `reqs 15 那个地址` 看是哪一个。
3. `python3 loon_probe.py exits https://browserleaks.com`：走的是“国外默认”。

### N8 就用这份过一天（P2；只记录）

请使用者留着这份家宽版（两个机场都开着）正常用一天。断了就看一眼手表，记下几点几分、Wi-Fi 还是蜂窝、百度打不打得开。你第二天用 `log 那个时间` 看日志，用 `info` 看内存。还有没有明显更耗电。

**收尾**：恢复原来的选择（使用者愿意继续用新的，就留着新的）；`简易-{SHORT}.conf`、`家宽-空.conf`、这次复制的那份，和上次多出来的 `1797957643585.lcf`、`1797957632655.lcf`，问过使用者再删。请使用者在终端里运行 `python3 loon_probe.py forget`，在手机上关掉“允许外部设备访问”、换一个新密钥。`save` 存下来的几个文件里有全部节点的名字，只留在电脑上，不要上传。

{{修复}}

{{绝对不要}}

{{交回}}
