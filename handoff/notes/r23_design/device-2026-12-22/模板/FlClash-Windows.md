# 真机测试任务：Windows 上的 FlClash（配置 {VERSION}）

整份读完再动手。你只负责**这台 Windows 电脑上的 FlClash**。Mac 和安卓上的 FlClash，还有 Loon、Stash、圈叉，由别的 AI 同时在测。

| 谁 | 做什么 |
|---|---|
| 使用者 | 配置是给这个人用的，不是技术人员。用简体中文说话，先说结论 |
| 维护方 | 写这份配置的 AI。没有真机，靠你的报告和补丁来改 |
| 你 | 在真机上测清楚，发现问题试着修好，交回报告和补丁 |

**一句话目标：Claude 在任何情况下都不直连、不走香港；别的网站能用、国内网站不变慢就行。**

FlClash 没有 MCP，但有一个本机的控制接口。你用第 3 节的小工具切换地区、看每条连接，不用让使用者一步步点。怎么连见第 5 节。

{{FL更新}}

{{要求}}

{{FL做法}}

{{FL文件}}

## 5. 开测前

1. **版本要 0.9.6 或更新。** 在“工具 → 关于”看，内核版本也在那里，都记下来。0.9.6 换了内核，旧版测出来的不算。
   - 旧的先请使用者更新，只从 `https://github.com/concord-net/FlClash/releases/latest` 下载，普通电脑选 Windows 的 x64 安装包。
   - 更新前，请使用者在“工具 → 备份与恢复”里备份到本机。备份里有订阅，不要上传。
2. **逐项看一遍这些设置**，记下原来的样子。不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 进阶配置 → 网络 → 虚拟网卡 | 打开。第一次打开要管理员授权，由使用者点 | 不开的话，命令行里的程序、Claude Code 不经过 FlClash，会直连 |
   | 同一页的覆写项“严格路由” | 没有这一项，或者是开着的 | 关掉的话，53 端口和 IPv6 可能从物理网卡漏出去 |
{{FL设置}}
   | 浏览器设置里的“使用安全 DNS” | 关 | 浏览器会绕过 FlClash 自己去查地址。选的是国内服务商，Claude 的网址就交出去了；还可能让 FlClash 认不出网址，把 Claude 送到香港 |
   | FlClash 的“系统代理” | 记下开没开 | T09 里两种都要测 |

3. {{FL控制}}
   - 下面的命令都在 PowerShell 里跑，先运行 `[Console]::OutputEncoding = [Text.Encoding]::UTF8`，不然中文是乱码。没有 Python 的，从 `https://www.python.org/downloads/windows/` 下载“embeddable package”，解压就能用，不用安装；这时把 `python` 写成解压出来的 `python.exe` 的完整位置。
4. **记下现状，测完照它恢复**：现在用的是哪份配置；Claude、OpenAI、国外默认各选了什么；Windows 的版本；还装着哪些别的代理、VPN（只记名字）。
5. **一台电脑同一时间只开一个代理软件。** 要退出别的，先问使用者。
6. {{电脑-自己的网}}
7. {{FL填订阅}}

{{电脑-看结果}}

{{FL先停}}

（T09 里用测试程序测出来的不算，照 T09 里写的处理。）

## 6. 测试项

P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。编号和别的软件的提示词是同一套。

### T01 导入新版：组对不对、内存够不够（P0；两版；第一个做）

- **验证**：A1、B3。另外，最早的家宽版在 FlClash 里要占八百多 MB 内存，现在改小了，要在真机上量一次。
- **怎么做**：
  1. 下载，核对 SHA-256 和第 3 节的表一样：
     ```
     curl.exe -fsSLo jiakuan.yaml {URL_HOME}
     curl.exe -fsSLo simple.yaml {URL_SIMPLE}
     curl.exe -fsSLo clash_probe.py {URL_TOOL}
     Get-FileHash -Algorithm SHA256 jiakuan.yaml, simple.yaml, clash_probe.py | Format-List Hash, Path
     ```
  2. 导入没填订阅的两份，做 T02。
  3. 填好订阅、导入以后，两份各运行一次（简易版换成 `simple.yaml`），再到“代理”页数一数看得到几个组：
     ```
     python clash_probe.py look jiakuan.yaml
     ```
  4. 看内存，刚切过去、正常用 15 分钟以后各读一次。再记从点切换到能上网用了几秒：
     ```
     Get-Process FlClashCore | Select-Object Name, @{n='MB'; e={[int]($_.WorkingSet64 / 1MB)}}
     ```
- **通过**：导入不报错；`look` 写着“没有发现问题”，家宽版 67 个组、简易版 52 个；“代理”页上看到 54、51 个；五个地区都有真节点。
- 内存没有合格线，记数字。维护方在 Linux 上量的是：家宽版约 225 MB，4 秒左右能用；简易版约 63 MB，1 秒以内。
- **不通过**：导入报错，记下原文，在副本里删掉报错的那一行再导入，看是不是就它一条。`look` 说哪个组多出了 DIRECT、COMPATIBLE：停下来，这两个都是直连。候选改法：给那个组写明一个占位节点，照抄“台湾·手动”的写法。

{{电脑-T02}}

{{FL-T17}}

{{FL-T03}}

### T09 按程序分流（P0，最要紧的一项）

- **验证**：A7。Claude 的程序发出的连接，不管去哪里都走 Claude 组。
- **第一步，用小程序测**。把系统自带的 curl 复制两份，一份名字以 claude 开头，一份当对照：
  ```
  mkdir test-bin
  copy C:\Windows\System32\curl.exe test-bin\claude-test.exe
  copy C:\Windows\System32\curl.exe test-bin\other-test.exe
  python clash_probe.py apps test-bin\claude-test.exe test-bin\other-test.exe
  ```
  它让两个程序各打开五个网址，再从日志里看各走了哪个组。应该 10 行都是“通过”：`claude-test` 五个全走 Claude 组；`other-test` 只有 claude.ai 走 Claude 组。
- **第二步，用真的 Claude 测**（使用者装了哪个就测哪个）：
  - 看程序叫什么、装在哪里（位置里的 Windows 用户名不要写进报告）：
    ```
    Get-Process | Where-Object { $_.Path -match 'claude' } | Select-Object Name, Path -Unique
    ```
  - 运行 `python clash_probe.py log 180`，这 3 分钟里请使用者用桌面版发一句“你好”，在终端里用 Claude Code 问一句，用 VS Code 插件的也问一句。
  - 看上面那些程序名出现在哪几行，是不是都走 Claude 组。再看有没有别的程序名（例如 `node.exe`）在连 `claude`、`anthropic` 的网址，它是谁启动的。
  - “系统代理”开着、关着各做一遍。
- **第三步，WSL**（使用者在 WSL 里用 Claude Code 才测）：开着 `log 60`，在 WSL 里运行 `curl -s https://www.cloudflare.com/cdn-cgi/trace | grep loc=`。WSL 里的程序，FlClash 多半看不出名字，只能按网址分流。记下进没进 FlClash、走了哪个组。
- **通过**：第一步 10 行全过；真的 Claude 程序，没有一条走别的组或直连。
- **不通过**：
  - 写着“没写程序”：看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试。
  - 名字对不上：记下真正的程序名和安装位置的样子（用户名换成 X）。规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

{{电脑-T06}}
- **第三步，在物理网卡上看（P1）**：Windows 有时会同时从几块网卡去问 DNS，配置里的“严格路由”就是为了堵这个。用管理员身份开 PowerShell，先运行 `pktmon list`，找到物理网卡（网线或 Wi-Fi 那块，不是 FlClash 的）的编号，再：
  ```
  pktmon filter remove
  pktmon filter add dns -p 53
  pktmon start --capture --comp 网卡编号 --file-name dns.etl
  ```
  用 2 分钟 Claude（桌面版和浏览器都用一下），然后：
  ```
  pktmon stop
  pktmon etl2txt dns.etl --out dns.txt
  (Select-String -Path dns.txt -Pattern 'claude|anthropic').Count
  Remove-Item dns.etl, dns.txt
  pktmon filter remove
  ```
  - 通过：`0`。
  - 不通过：不是 0。看“严格路由”是不是被覆写关掉了；在“虚拟网卡”的覆写项里加上它、打开，再测一次。
  - 命令的写法以 `pktmon help` 为准，老一点的 Windows 10 不一样。做不了就跳过，写明原因。

### T07 IPv6（P0）

- **验证**：A4。
- **先看网络有没有 IPv6**：请使用者退出 Claude，在 FlClash 里点暂停，运行：
  ```
  python clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace'
  ```
  显示 `loc=CN` 就是有，能测；打不开就是没有。没有的话，问使用者能不能让电脑连手机热点再测（蜂窝网一般有 IPv6）。
- **启动 FlClash 以后**，运行下面这一条，再用浏览器打开 `https://test-ipv6.com`：
  ```
  python clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace' https://ipv6.google.com
  ```
- **通过**：打不开；或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有出现国内运营商的 IPv6（不要记地址，只记“有 / 没有”）。
- **不通过**：`loc=CN`。看第 5 节表里“严格路由”和 IPv6 那两行。
- **再试一次“严格路由”兜不兜得住（P1；先问使用者）**：在“工具 → 常规 → 内核”的覆写项里加上 IPv6、关掉，暂停再启动，重做上面那条命令：应该都打不开。做完把这一项删掉。

### T08 拦 53 端口、加了严格路由以后，常用的软件还能不能用（P0；只记录）

- **验证**：1.2 节第三条。为了不让程序自己去问国内 DNS，新版拒绝了去别人 53 端口的连接，还加了“严格路由”。电脑上，FlClash 多半会抢先把这类查询接过去、自己回一个假地址，所以下面那条命令很可能什么都列不出来；还是要看一眼常用的软件正不正常。使用者说有的程序打不开不算 bug，但要知道是哪些。
- **先看这个**：换上新配置以后要是**什么网页都打不开**，第一个怀疑的就是这两样。做两份副本，一份删掉 `DST-PORT,53,REJECT` 那一行，一份把 `strict-route: true` 改成 `false`，各试一次。哪一份好了，写进报告的第一条。
- **怎么做**：运行下面这一条，8 分钟里请使用者各用 1 分钟：微信、QQ、网银、常玩的游戏、公司的 VPN、打印机。你不看内容。
  ```
  python clash_probe.py log 480 'DstPort\(53\)'
  ```
- **严格路由的副作用**（使用者用得到的才测）：手机或别的电脑访问这台电脑的共享文件夹、远程桌面、投屏；VirtualBox、VMware、WSL 里能不能上网。不好用的，换回旧配置对照一次。
- **记什么**：哪个软件打不开或变慢；被拦的是哪些程序、去的哪台 DNS。

{{FL-T04}}

{{电脑-T05}}

{{电脑-T10}}

**选做：让 Windows 防火墙兜底（P1；先问使用者；只对测试程序做）**。FlClash 停着的时候，配置管不了 Claude；防火墙有可能管得了。意思是：这个程序不许从物理网卡出去。用管理员身份的 PowerShell：
```
$nic = (Get-NetAdapter -Physical | Where-Object Status -eq 'Up').Name
$exe = (Resolve-Path test-bin\claude-test.exe).Path
New-NetFirewallRule -DisplayName 'test-claude-guard' -Direction Outbound -Program $exe -InterfaceAlias $nic -Action Block
```
- FlClash 开着时，运行 `test-bin\claude-test.exe -s -m 10 https://www.cloudflare.com/cdn-cgi/trace`，应该照常打开。
- FlClash 暂停以后再运行，应该打不开；换成 `other-test.exe` 应该是 `loc=CN`。
- 测完删掉：`Remove-NetFirewallRule -DisplayName 'test-claude-guard'`。
- 两条都对的话写进报告：维护方会和使用者商量，要不要对真的 Claude 也这样做。你不要直接对真的 Claude 做。

{{FL-T16}}

{{FL-T12}}

{{FL-T14}}

{{FL-T11}}

{{FL-T13}}

{{FL-T15}}

{{修复}}

## 8. 先问使用者再做

- 更新 FlClash、改 FlClash 或浏览器的设置；
- 切换配置、暂停 FlClash、退出别的代理软件（会断网几秒）；
- T02（几分钟上不了国外网站）；
- 关网络、让电脑睡眠、重启电脑、改用手机热点；
- 用管理员身份运行的命令，加防火墙规则；
- 更新订阅；
- 打开使用者的 Claude、微信、网银等软件（由使用者自己操作，你不看内容）。

{{绝对不要}}

{{交回}}

## 11. 时间不够时，按这个顺序做

T01（没填订阅的）→ T02 → 填订阅 → T01（剩下的）→ T17 → T03 → T09 → T05 → T06 → T07 → T08 → T04 → T10 → 先交一次 → T16 → T12 → T14 → T11 → T13 → T15。

**收尾**：恢复原来的配置、选择和设置；关掉“外部控制器”；删掉两份“带订阅”的文件和副本、`clash_probe.env`、`test-bin`、临时的记录文件；在 FlClash 里删掉测试用的配置（使用者要留着用的除外）；确认防火墙规则和 `pktmon` 的筛选都删了。
