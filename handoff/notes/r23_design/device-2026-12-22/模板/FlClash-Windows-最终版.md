# 请在 Windows 电脑上测 FlClash（{VERSION}）

这份配置**从来没有在真的 FlClash 上用过**，要从头测。以前发的 FlClash 提示词（配置 2026.12.22-3）不要再用：那一版导入机场以后，大半的节点连不上，做法已经整个换掉了。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。FlClash 没有 MCP，但有一个只在本机监听的控制接口，你用第 3 节的小工具自己切换、查看，少麻烦使用者。**Mac、安卓上的 FlClash 由别的 AI 测，你只管这一台。**

{{要求}}

{{FL做法}}

{{FL文件}}

## 4. 开测前

1. {{FL版本}}
2. **看一遍这些设置**，记下原来的样子；不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 网络 → 虚拟网卡 | 打开。第一次要管理员授权，由使用者点。弹出“虚拟网卡授权失败”“虚拟网卡启动失败”，就是没开成 | 终端里的程序、Claude Code 不经过 FlClash，会直连 |
   | 同一页，虚拟网卡的覆写项 | 没有“严格路由”，或者它是开着的 | 关掉的话，问 DNS 的、走 IPv6 的，可能从物理网卡漏出去 |
{{FL设置}}
   | 浏览器设置里的“使用安全 DNS” | 关 | 浏览器会绕开 FlClash 自己查地址；选的是国内服务商，Claude 的网址就交出去了 |
   | 工具 → 网络 → 系统代理 | 记下开没开 | S8 里两种都要试 |

3. {{FL控制}}
4. {{FL导入}}
5. {{电脑-导入脚本}}命令都在 PowerShell 里跑：
   ```
   [Console]::OutputEncoding = [Text.Encoding]::UTF8
   curl.exe -fsSLO {URL_HOME}
   curl.exe -fsSLO {URL_SIMPLE}
   curl.exe -fsSLO {URL_TOOL}
   Get-FileHash -Algorithm SHA256 flclash-jiakuan.js, flclash-simple.js, clash_probe.py | Format-List Hash, Path
   ```
   没有 Python 的，从 `https://www.python.org/downloads/windows/` 下载“embeddable package”，解压就能用；这时把 `python` 写成解压出来的 `python.exe` 的完整位置。
6. {{电脑-现状}}
7. {{电脑-自己的网}}

{{电脑-看结果}}

{{FL先停}}（S8 里故意用测试程序试的不算。）

## 5. 测试项

照编号的顺序做。P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

{{FL-S1}}

{{FL-S2}}

{{FL-S3}}

{{FL-S4}}

{{FL-S5}}

{{FL-S6}}

{{FL-S7}}

### S8 按程序认 Claude（P0；A7；最要紧的一项）

1. **用小程序测**。把系统自带的 curl 复制两份，一份名字以 claude 开头，一份当对照：
   ```
   mkdir test-bin
   copy C:\Windows\System32\curl.exe test-bin\claude-test.exe
   copy C:\Windows\System32\curl.exe test-bin\other-test.exe
   python clash_probe.py apps test-bin\claude-test.exe test-bin\other-test.exe
   ```
   应该 10 行都是“通过”：`claude-test` 五个网址全走 Claude 组；`other-test` 只有 claude.ai 走 Claude 组。
2. **用真的 Claude 测**（使用者装了哪个就测哪个）。先看程序叫什么、装在哪里（位置里的用户名不要写进报告）：
   ```
   Get-Process | Where-Object { $_.Path -match 'claude' } | Select-Object Name, Path -Unique
   ```
   再运行 `python clash_probe.py log 180`，这 3 分钟里请使用者用桌面版发一句“你好”，在终端里用 Claude Code 问一句，用 VS Code 插件的也问一句。上面那些程序，每一条都应该走 Claude 组；再看有没有别的程序（例如 `node.exe`）在连 `claude`、`anthropic` 的网址，它是谁启动的。
3. FlClash 的“系统代理”开着、关着，第 1、2 步各做一遍。
4. 使用者在 WSL 里用 Claude Code 的话：开着 `log 60`，在 WSL 里运行 `curl -s https://www.cloudflare.com/cdn-cgi/trace | grep loc=`，记下进没进 FlClash、走了哪个组。WSL 里的程序，FlClash 多半认不出名字，只能按网址分。

- **不通过**：写着“没写程序”的，看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试。名字对不上的，记下真正的程序名和安装位置的样子（用户名换成 X）；规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

{{电脑-S9}}

{{电脑-S10}}
4. **在物理网卡上看（P1）**：Windows 有时会同时从几块网卡去问 DNS，“严格路由”就是堵这个的。用管理员身份开 PowerShell，运行 `pktmon list`，找到物理网卡（网线或 Wi-Fi 那块，不是 FlClash 的）的编号，再：
   ```
   pktmon filter remove
   pktmon filter add dns -p 53
   pktmon start --capture --comp 网卡编号 --file-name dns.etl
   ```
   用 2 分钟 Claude（桌面版、浏览器都用一下），然后：
   ```
   pktmon stop
   pktmon etl2txt dns.etl --out dns.txt
   (Select-String -Path dns.txt -Pattern 'claude|anthropic').Count
   Remove-Item dns.etl, dns.txt
   pktmon filter remove
   ```
   应该是 `0`。命令的写法以 `pktmon help` 为准，做不了就跳过，写明原因。

- **通过**：第 1 步没有国内的 DNS；第 2 步全是“通过”；第 3 步对照里有国内 DNS，正式里一个国内的都没有（对照里也没有，就写“证据不足”）；第 4 步是 `0`。
- **不通过**：写在报告最前面。

### S11 IPv6（P0；A4）

1. **先看网络有没有 IPv6**：请使用者退出 Claude，在 FlClash 里点暂停，运行：
   ```
   python clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace'
   ```
   `loc=CN` 就是有，能测；打不开就是没有，问使用者能不能让电脑连手机热点再测（蜂窝网一般有 IPv6）。
2. 启动 FlClash，再运行一次上面那条，用浏览器打开 `https://test-ipv6.com`。

- **通过**：打不开；或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有国内运营商的 IPv6（只记“有 / 没有”）。
- **不通过**：`loc=CN`。先看第 4 节表里“严格路由”和 IPv6 那两行。

### S12 国内网站和软件；拦 53 端口、严格路由有没有误伤（P0；B1）

- **先看这个**：选上脚本以后要是**什么网页都打不开**、又没有弹出“脚本运行失败”，第一个怀疑这两样。做两份脚本的副本，一份删掉 `"DST-PORT,53,REJECT",` 那一行，一份把 `"strict-route": true` 改成 `false`，各试一次。哪一份好了，写在报告最前面。
- 运行 `python clash_probe.py log 480`，请使用者各用 1 分钟：微信、QQ、网银、常玩的游戏、公司的 VPN、打印机；再打开百度、哔哩哔哩、知乎、京东、淘宝。你不看内容。
- 使用者用得到的再试：别的设备访问这台电脑的共享文件夹、远程桌面、投屏；VirtualBox、VMware、WSL 里能不能上网。不好用的，换回原来的配置对照一次（“严格路由”可能影响它们）。
{{FL-S12}}

{{电脑-S13}}
- **选做（P2；先问使用者；只对测试程序做）：让 Windows 防火墙兜底。** FlClash 停着的时候配置管不了 Claude，防火墙有可能管得了：不许这个程序从物理网卡出去。用管理员身份的 PowerShell：
  ```
  $nic = (Get-NetAdapter -Physical | Where-Object Status -eq 'Up').Name
  $exe = (Resolve-Path test-bin\claude-test.exe).Path
  New-NetFirewallRule -DisplayName 'test-claude-guard' -Direction Outbound -Program $exe -InterfaceAlias $nic -Action Block
  ```
  FlClash 开着时运行 `test-bin\claude-test.exe -s -m 10 https://www.cloudflare.com/cdn-cgi/trace`，应该照常打开；暂停以后再运行，应该打不开，而 `other-test.exe` 是 `loc=CN`。测完删掉：`Remove-NetFirewallRule -DisplayName 'test-claude-guard'`。两样都对就写进报告，要不要对真的 Claude 也这样做，由使用者决定。

{{FL-S14}}

{{FL-S15}}

{{FL-S16}}

**收尾**：恢复原来的配置、选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；删掉 `clash_probe.env`、`test-bin`、`to-phone`、脚本的副本和临时的记录文件，在 FlClash 里删掉测试用的配置和副本；确认防火墙规则和 `pktmon` 的筛选都删了。

{{修复}}

{{绝对不要}}

{{交回}}
