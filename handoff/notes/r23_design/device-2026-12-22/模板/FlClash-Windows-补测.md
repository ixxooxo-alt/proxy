<!-- 不用：FL做法 FL版本 FL设置 FL控制 FL导入 FL-S1 FL-S2 FL-S3 FL-S5 FL-S6 FL-S12 FL-S15 电脑-导入脚本 电脑-S9 电脑-S10网站 -->
# 请在 Windows 电脑上补测 FlClash（{VERSION}）

上次（配置 2026.12.22-12）已经在这台电脑上测过一遍，核心都通过了。这次**只测改过的地方和上次没条件测的**，不用从头再来。编号沿用上次的，方便对照。以前发的 2026.12.24-1 那份不用了；已经照它测了一部分的，结果留着写进报告，注明是哪一版，换上第 3 节的新脚本，只补 S4 里节点的先后。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。FlClash 没有 MCP，用第 3 节的小工具通过只在本机监听的控制接口自己切换、查看，少麻烦使用者。**Mac、安卓上的 FlClash 由别的 AI 测，你只管这一台。**

{{要求}}

## 2. 改了什么，哪些不用再测

{{FL改动}}

**怎么做的**：使用者把主机场的订阅链接照常导入 FlClash，再给它选一个我们的“扩展脚本”；FlClash 每次读配置，都先让脚本改一遍。备用机场填在脚本最上面五行里。每个地区组后面都有“拒绝”兜底，一个节点都没有时是打不开，不是直连。

**上次通过、这次没有动的，不用再测**（报告：<https://github.com/ixxooxo-alt/proxy/blob/audit/flclash-windows-20261224/docs/evidence/report-flclash-and-5-configs-full-20261224.md>）：
- S2 只有主机场时 173 / 174；S3 一个节点都没有；S6 点的节点挂了（8 秒换走，200 秒回来）；S7 的简易版；
- S8 的测试程序、S9 真的用 Claude、S10 的抓包和 DNS 泄露网站；
- S12 国内网站和软件；S13 里换配置的那几秒（0 秒直连）；S15 家宽节点的出口。

**上次报告里的几条，维护方核实以后**：
- 备用机场自己的 DNS 和 hosts 没用上：属实，已改，这次重点测它。
- 名单里补 `\Packages\Claude_`、`browserleaks.com` 不直连：已改。
- “严格路由被 FlClash 去掉了”：不是。内核的查询接口从来不列这一项；用同一版内核合成我们的脚本，里面有 `strict-route: true`。不用再查。
- 从旧版升级上来留下一条“IPv6：关”：属实，配置改不了，见第 4 节。
- “手动”改名、合并 Copilot、加 Residential / Starlink、家宽版的 AI 默认改成台湾：使用者定了，不改。

{{FL文件}}

## 4. 开测前

1. FlClash 还是要 0.9.7 以上，虚拟网卡开着，出站模式是“规则”。**看一眼“工具 → 常规 → 内核 → 覆写项”**：有“IPv6”这一条的，请使用者点“移除”，再暂停、启动一次。它盖掉脚本里的设置，IPv6 可能绕过去。
2. 上次建的“主机场-家宽”“主机场-简易”“备用机场”三份还在的话接着用，不在就请使用者重新导入（主机场的链接导两次，一份给家宽版，一份给简易版；备用机场导一次，不选脚本）。每一份都关掉“自动更新”。
3. 打开“工具 → 常规 → 入站”里的“外部控制器”，在放小工具的文件夹里建 `clash_probe.env`，写三行：`API={API}`、`PROXY={PROXY}`、`KEY=外部控制器密钥`。有密钥就能完全控制 FlClash，不要写进报告、截图；测完关掉，删掉这个文件。
4. 下载五个文件，核对 SHA-256。命令都在 PowerShell 里跑：
   ```
   [Console]::OutputEncoding = [Text.Encoding]::UTF8
   curl.exe -fsSLO {URL_HOME}
   curl.exe -fsSLO {URL_SIMPLE}
   curl.exe -fsSLO {URL_PAGE}
   curl.exe -fsSLO {URL_TOOL}
   curl.exe -fsSLO {URL_STEADY}
   Get-FileHash -Algorithm SHA256 flclash-jiakuan.js, flclash-simple.js, flclash-fill.html, clash_probe.py, steady.py | Format-List Hash, Path
   ```
   没有 Python 的，从 `https://www.python.org/downloads/windows/` 下载“embeddable package”，解压就能用；这时把 `python` 写成解压出来的 `python.exe` 的完整位置。
5. {{电脑-现状}}
6. {{电脑-自己的网}}

{{电脑-看结果}}

{{FL先停}}

## 5. 测试项

照编号的顺序做。P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

### S1 基准：备用机场自己的配置，连得上几个（P0；C1）

节点天天在变，要当天的数才好比。先请使用者退出 Claude。选中“备用机场”（没有选脚本，用的是机场自己的规则），启动 FlClash，运行 `python clash_probe.py nodes`，记下连得上几个、每个地区几个。做完选回“主机场-家宽”。

{{FL-S4}}

**这一项比完，再看家宽节点**（上次备用机场的家宽节点 28 个只有 13 个打得开）：换到“主机场-简易”，运行 `python clash_probe.py homes 新加坡 台湾 日本 美国 韩国`，记下两个机场各打得开几个。打不开的，在“备用机场”自己的配置里也打不开，就是节点坏了，不是配置的事。

### S5 组的顺序和 Claude 的选项（P0；两版；A2、A6、B4、B5）

1. 打开“代理”页看：前五个组是 Claude、OpenAI、Google AI、PayPal、国外默认，接着是点节点的组。Claude 正好五项，默认第一项；OpenAI 六项，没有香港；PayPal 只有“美国家宽”（简易版是“PayPal·美国固定”）。
2. 换上新脚本以后，**以前点过的节点、选过的地区还在不在**（B8）。
3. 运行 `python clash_probe.py regions` 和 `python clash_probe.py regions 国外默认`。

- **通过**：Claude 依次是 SG、TW、JP、US、KR；国外默认依次是 HK、TW、JP、SG、KR、US，“其他地区”是别的国家。

{{FL-S7}}

### S8 Claude 没有碰坏（P0；A1、A3、A7；快速确认）

备用机场的 DNS 接进来以后，查地址的那一段改过，所以再确认一次。

1. 运行 `python clash_probe.py log 180`，这 3 分钟里请使用者用 Claude 桌面版发一句“你好”，在浏览器里打开 claude.ai 发一句。你不看内容。Claude 的程序、Claude 自己的网址，每一条都应该在 Claude 组。
2. 桌面版要是在这几天自己升级过，再运行一次 `Get-Process | Where-Object { $_.Path -match 'claude' } | Select-Object Name, Path -Unique`，看有没有装在别处的新程序（位置里的用户名不要写进报告）；有的话，看它的连接走了哪里。

{{电脑-S10}}

- **通过**：第 1 步没有国内的 DNS，也没有备用机场自己的 DNS；第 2 步全是“通过”。
- **不通过**：写在报告最前面。

### S11 IPv6（P0；A4；上次这台电脑没有 IPv6，没测成）

1. **找一个有 IPv6 的网**：请使用者退出 Claude，让电脑连手机热点（蜂窝网一般有 IPv6），在 FlClash 里点暂停，运行：
   ```
   python clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace'
   ```
   `loc=CN` 就是有，能测；还是打不开，写“没有条件”。
2. 启动 FlClash，再运行一次上面那条，用浏览器打开 `https://test-ipv6.com`。

- **通过**：打不开；或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有国内运营商的 IPv6（只记“有 / 没有”）。
- **不通过**：`loc=CN`。先看第 4 节第 1 条的“IPv6”移除了没有，再看虚拟网卡的覆写项里“严格路由”是不是被关掉了。

{{电脑-S13}}
- 换配置的那几秒上次测过，不用再做；这次重点是断网再连、睡眠再唤醒、重启。

{{FL-S14}}

{{FL-S16}}

{{断不断}}

**收尾**：恢复原来的选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；删掉 `clash_probe.env`、`to-phone`、`backup.yaml`、改过的副本和临时的记录文件，在 FlClash 里删掉测试用的配置和副本。**两份 `-filled.js` 留给使用者**：以后换新版，小网页第 2 步要选它；里面有机场的链接，别发给别人。

{{修复}}

{{绝对不要}}

{{交回}}
