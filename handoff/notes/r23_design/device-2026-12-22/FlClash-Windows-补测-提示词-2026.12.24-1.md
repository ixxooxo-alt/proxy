# 请在 Windows 电脑上补测 FlClash（2026.12.24-1）

上次（配置 2026.12.22-12）已经在这台电脑上测过一遍，核心都通过了。这次**只测改过的地方和上次没条件测的**，不用从头再来。编号沿用上次的，方便对照。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。FlClash 没有 MCP，用第 3 节的小工具通过只在本机监听的控制接口自己切换、查看，少麻烦使用者。**Mac、安卓上的 FlClash 由别的 AI 测，你只管这一台。**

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

1. FlClash 还是要 0.9.7 以上，虚拟网卡开着，出站模式是“规则”。**看一眼“工具 → 常规 → 内核 → 覆写项”**：有“IPv6”这一条的，请使用者点“移除”，再暂停、启动一次。它盖掉脚本里的设置，IPv6 可能绕过去。
2. 上次建的“主机场-家宽”“主机场-简易”“备用机场”三份还在的话接着用，不在就请使用者重新导入（主机场的链接导两次，一份给家宽版，一份给简易版；备用机场导一次，不选脚本）。每一份都关掉“自动更新”。
3. 打开“工具 → 常规 → 入站”里的“外部控制器”，在放小工具的文件夹里建 `clash_probe.env`，写三行：`API=http://127.0.0.1:9090`、`PROXY=http://127.0.0.1:7890`、`KEY=外部控制器密钥`。有密钥就能完全控制 FlClash，不要写进报告、截图；测完关掉，删掉这个文件。
4. 下载五个文件，核对 SHA-256。命令都在 PowerShell 里跑：
   ```
   [Console]::OutputEncoding = [Text.Encoding]::UTF8
   curl.exe -fsSLO https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-jiakuan.js
   curl.exe -fsSLO https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-simple.js
   curl.exe -fsSLO https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/dist/flclash/flclash-fill.html
   curl.exe -fsSLO https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/clash_probe.py
   curl.exe -fsSLO https://raw.githubusercontent.com/ixxooxo-alt/proxy/13ddbafeb856f95b0a91d24aa957af80b1b424c7/handoff/notes/r23_design/device-2026-12-22/probe/steady.py
   Get-FileHash -Algorithm SHA256 flclash-jiakuan.js, flclash-simple.js, flclash-fill.html, clash_probe.py, steady.py | Format-List Hash, Path
   ```
   没有 Python 的，从 `https://www.python.org/downloads/windows/` 下载“embeddable package”，解压就能用；这时把 `python` 写成解压出来的 `python.exe` 的完整位置。
5. **记下现状，测完照它恢复**：现在用的是哪份配置；Claude、国外默认各选了什么；系统和 FlClash 的版本；还装着哪些别的代理、VPN（只记名字）。**同一时间只开一个代理软件**，要退出别的，先问使用者。**每次切换配置、换脚本以前，先请使用者退出 Claude**（桌面版、网页、Claude Code）。
6. **想清楚你自己的网络。** 你如果也在这台电脑上运行，你的连接也经过 FlClash：Claude 走 Claude 组，ChatGPT、Codex 走 OpenAI 组。
   - 会断网、会换地区的几项（S1、S4、S5、S7、S13），把命令写进一个脚本放后台跑，开头等 60 秒，输出写进文件，跑完再看。
   - **你自己就是 Claude 的话**，这几项会让你的连接跟着换国家，甚至直连。先告诉使用者，把它们交给别的 AI 做。

**看结果的办法**：
- **出口在哪个国家**：打开 `https://claude.ai/cdn-cgi/trace`，看 `loc=` 那一行。HK 香港、TW 台湾、JP 日本、SG 新加坡、KR 韩国、US 美国，**CN 就是直连了**。`https://www.cloudflare.com/cdn-cgi/trace` 走“国外默认”，`https://chatgpt.com/cdn-cgi/trace` 走 OpenAI。不要记 `ip=` 那一行。
  - `python clash_probe.py pages`：像普通程序那样，把这三个网页和百度各打开一次，靠虚拟网卡接管。FlClash 没有接管时，它不会去开 Claude 的网页。
  - 在浏览器里一律用无痕窗口。**每次先开 cloudflare 那一个，显示 `loc=CN` 就停手**，说明 FlClash 没有接管，不要再开 claude.ai。
- **每条新连接走了哪里**：`python clash_probe.py log 60`，列出这 60 秒里哪个程序、去哪里、哪条规则、哪个组和节点，一条不漏。后面加一个词，就只留带这个词的。使用者别的上网记录看完就算，不要存。
- **查地址交给了谁**：FlClash 的“请求 → DNS查询”，点开一条看“上游”。

**看到下面任何一种，先停下来，切回使用者原来的配置，告诉使用者，再照第 6 节查**：Claude 的请求走了 DIRECT、`loc=CN`、香港，或者没选过的地区；`look` 说哪个组里多出了 DIRECT 或 COMPATIBLE（这两个都是直连）；FlClash 自己退出了，或者被系统关掉了。

## 5. 测试项

照编号的顺序做。P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

### S1 基准：备用机场自己的配置，连得上几个（P0；C1）

节点天天在变，要当天的数才好比。先请使用者退出 Claude。选中“备用机场”（没有选脚本，用的是机场自己的规则），启动 FlClash，运行 `python clash_probe.py nodes`，记下连得上几个、每个地区几个。做完选回“主机场-家宽”。

### S4 填上备用机场（P0；两版；C2、C1；最没把握）

1. **请使用者在电脑上用小网页填好两份脚本**，你停止截图，这几个文件也不要打开：
   - 在 FlClash 里，打开“备用机场”那份的菜单，点“更多 → 导出文件”，存到刚才下载脚本的文件夹，名字改成 `backup.yaml`。
   - 双击下载好的 `flclash-fill.html`，用浏览器打开。第 1 步选 `flclash-jiakuan.js`；第 2 步跳过；第 3 步选 `backup.yaml`；第 4 步粘贴备用机场的订阅链接，写想要的名字。
   - 名字短一点，**不能带地区名、“家宽”这类字**（例如“香港云”），不然节点会分错组。“主机场名字”可以空着。
   - “备用机场DNS”“备用机场hosts”两格应该自己填上了。空着就记下来，照样往下做。
   - 点“生成”，再点出现的文件名，存下 `flclash-jiakuan-filled.js`。浏览器要是提醒这种文件可能不安全，选“保留”；不要双击打开它。
   - **简易版不用再填一遍**：第 1 步换成 `flclash-simple.js`，第 2 步选刚存下来的 `flclash-jiakuan-filled.js`，五格会自己搬过来，生成，存下 `flclash-simple-filled.js`。
2. “配置资源 → 脚本 → 添加 → 通过文件导入”，两份都导入。选中“主机场-家宽”，在“扩展”里把扩展脚本换成 `flclash-jiakuan-filled`，点“立即应用”。
3. 等 1 分钟，运行 `python clash_probe.py look flclash-jiakuan.js 名字` 和 `python clash_probe.py nodes 名字`（`名字`换成使用者填的那个，下面都一样）。
4. 内存记两次：刚填好、正常用 15 分钟以后。
5. 换成“主机场-简易”，扩展脚本换成 `flclash-simple-filled`，照做一遍。

- **通过**：`look` 写着“没有发现问题”，每个地区里两个机场的节点都有；备用机场的节点名后面都多了“·名字”，别的字没变；两个机场连得上的个数，各自和 S1 差不多。
- **记什么**：小网页哪一步看不懂、哪一格没有自己填上；内存，上次在 Windows 上，一个机场 96–98 MB，两个机场 148–170 MB。
- **备用机场一个节点都没有**：“仪表盘”上点开写着当前配置名字的那张卡片，最下面有“外部资源”，点“备用机场”那一行的“同步”，看报什么错。链接没打开下载、不是 Clash 格式的订阅，都会这样。链接在浏览器里能下载、这里不行的，候选：在副本里把 `"backup"` 那一段的 `"proxy": "DIRECT"` 改成 `"proxy": "国外默认"`（链接的网址在国内打不开时有用）。
- **备用机场连得上的比 S1 少很多**（上一版就是这样）：先请使用者看脚本最上面第四、第五行是不是空的（你不看内容）。
  - 空的：它的配置里有 `hosts:` 这一段，小网页却没读出来，就是小网页的问题。请使用者把那一段的写法照样抄给你，域名换成 `a.example`、`b.example`，写进报告。
  - 填着：可能机场给节点写了不止一个 DNS，小网页只取第一个。候选：请使用者换成第二个，再数一次。
  - 都不是：列出连不上的是哪些地区、哪些类型，它们在 S1 里连不连得上。

**这一项比完，再看家宽节点**（上次备用机场的家宽节点 28 个只有 13 个打得开）：换到“主机场-简易”，运行 `python clash_probe.py homes 新加坡 台湾 日本 美国 韩国`，记下两个机场各打得开几个。打不开的，在“备用机场”自己的配置里也打不开，就是节点坏了，不是配置的事。

### S5 组的顺序和 Claude 的选项（P0；两版；A2、A6、B4、B5）

1. 打开“代理”页看：前五个组是 Claude、OpenAI、Google AI、PayPal、国外默认，接着是点节点的组。Claude 正好五项，默认第一项；OpenAI 六项，没有香港；PayPal 只有“美国家宽”（简易版是“PayPal·美国固定”）。
2. 换上新脚本以后，**以前点过的节点、选过的地区还在不在**（B8）。
3. 运行 `python clash_probe.py regions` 和 `python clash_probe.py regions 国外默认`。

- **通过**：Claude 依次是 SG、TW、JP、US、KR；国外默认依次是 HK、TW、JP、SG、KR、US，“其他地区”是别的国家。

### S7 主机场整个挂了（P0；两版；A2、B2、C2）

1. 选中“主机场-家宽”、两个机场都好的时候，运行 `python clash_probe.py copies 名字`。这次的 `to-phone/maindead.yaml` 里，主机场的节点只抄了名字，全都连不上。用“添加配置 → 文件”导入，名字写“主机场挂了”，**先**把扩展脚本选成 `flclash-jiakuan-filled`，再选中它。
2. 等 1 分钟，运行 `python clash_probe.py regions`；再等 5 分钟，运行一次。
3. 扩展脚本换成 `flclash-simple-filled`，运行 `python clash_probe.py regions`，再运行 `python clash_probe.py homes 台湾`。

- **通过**：家宽版里，备用机场有家宽节点的地区 `loc` 对，经过的节点带“·名字”；没有的地区打不开。简易版里，`regions` 都打不开（点着的是主机场的节点，它不会自己换）；`homes` 里主机场的打不开，带“·名字”的是 `loc=TW`。没有 CN、没有 HK、没有别的地区。
- 做完选回“主机场-家宽”，删掉测试用的“主机场挂了”那一份。

### S8 Claude 没有碰坏（P0；A1、A3、A7；快速确认）

备用机场的 DNS 接进来以后，查地址的那一段改过，所以再确认一次。

1. 运行 `python clash_probe.py log 180`，这 3 分钟里请使用者用 Claude 桌面版发一句“你好”，在浏览器里打开 claude.ai 发一句。你不看内容。Claude 的程序、Claude 自己的网址，每一条都应该在 Claude 组。
2. 桌面版要是在这几天自己升级过，再运行一次 `Get-Process | Where-Object { $_.Path -match 'claude' } | Select-Object Name, Path -Unique`，看有没有装在别处的新程序（位置里的用户名不要写进报告）；有的话，看它的连接走了哪里。

### S10 Claude 的网址有没有交给国内 DNS（P0；A3）

1. **FlClash 自己交给了谁**（刚用过 Claude 就看，窗口放在前面）：打开“请求 → DNS查询”，搜 `claude`，再搜 `anthropic`，点开看“上游”，只能是 1.1.1.1、8.8.8.8；搜不到就照实写“记录里没有”。再搜 `baidu` 当对照，应该有。这一页也会列出机场节点的域名，只搜这三个词，不要截整页。
2. **程序自己去问别的 DNS**：
   ```
   python clash_probe.py ask 223.5.5.5 119.29.29.29 1.1.1.1 路由器地址
   ```
   路由器地址在 `ipconfig` 里看，物理网卡那一段的“默认网关”；输出里它会写成“你给的第 4 台”，不要把地址写进报告。每一行开头都应该是“通过”。写着“注意”、拿到了真地址的：先看 `C:\Windows\System32\drivers\etc\hosts` 里有没有 Claude 的网址，有就是系统自己写死的，不是问来的。没有的话，看“严格路由”是不是被覆写项关掉了。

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

### S13 断开、重连、重启的那几秒（P0；A1）

FlClash 停着、崩溃、断开重连的那几秒，流量会直接走运营商，配置管不了，要量出来多长。先问使用者，做之前退出 Claude。

放后台跑，输出写进文件：
```
Start-Process python -ArgumentList 'clash_probe.py gap 1800' -RedirectStandardOutput gap.txt -WindowStyle Hidden
```
它每秒打开一次 cloudflare 的网页（**不碰 claude.ai**），出口一变就记一行时间。然后一件一件做，每件隔 30 秒，记下几点几分做的：断开网络再连上（关 Wi-Fi 再开，或者拔插网线）；睡眠 5 分钟再唤醒；在 FlClash 里暂停再启动；换到简易版再换回来；退出 FlClash 再打开；最后重启电脑（登录以后马上重新运行上面那条，换个文件名，看 FlClash 过多少秒才接管）。

- **记什么**：每一件，`loc=CN` 有几秒，打不开有几秒，多久恢复。
- **两个开关**：“工具 → 常规 → 启动与后台”里的“自启动”“自动运行”开没开。使用者同意的话，两个都开着再重启一次。
- **Claude 会不会抢在 FlClash 前面**：看 Claude 桌面版有没有设成开机自己启动（Windows 设置 → 应用 → 启动）。有的话写在报告最前面：每次开机，FlClash 接管以前它会直连。关不关由使用者决定。
- 换配置的那几秒上次测过，不用再做；这次重点是断网再连、睡眠再唤醒、重启。

### S14 更新、重启以后还在不在（P1；两版；B8）

两个机场都好的时候，在“代理”页里给 Claude、“台湾家宽·手动”（简易版是“台湾”）、PayPal 下面的那个组各选一个和默认不同的。**要在界面上点**：从控制接口切的，FlClash 自己不记。然后依次做，每做一件用 `look` 看一次：

1. 暂停再启动；换到另一版再换回来；退出 FlClash 再打开；重启电脑。
2. 假装出了新版：再用一次小网页，第 1 步选原来下载的 `flclash-jiakuan.js`，第 2 步选正在用的 `flclash-jiakuan-filled.js`，别的都不填，五格应该自己搬过来；生成，导入（名字后面会带个数字），在“扩展”里换成它，“立即应用”。
3. 使用者正好要更新订阅的话，点一次“主机场-家宽”的“同步”，再照 S4 的办法点一次备用机场的“同步”。不要专门为了测试去开机场的链接。
4. **机场的链接关着的时候**（打开过 10 分钟以后），再点一次这两处的“同步”：会报失败，节点应该一个不少。变成 0 的，写在报告最前面。

选择、后缀都应该还在；变了的，写清楚是哪一步之后。

### S16 其他（P2；只记录）

- **UDP**：“系统代理”开着时浏览器不走 UDP，先请使用者关掉它，测完恢复。开着 `python clash_probe.py log 180`，用浏览器刷新 `https://cloudflare-quic.com` 5 次，打开 `https://browserleaks.com/webrtc` 看一眼（它应该走“国外默认”），再请使用者打一次 Telegram 语音。没有一条国外的 UDP 走 DIRECT；WebRTC 那一页没有国内的公网地址（只记“有 / 没有”）。没看到 UDP 就写“没取到样本”。
- **其他业务**：各打开一次 ChatGPT、Google、YouTube、Telegram、PayPal 首页，记走的组和节点。
- **过一天**：使用者愿意的话，留着这份配置正常用一天：断过几次，有没有特别慢，FlClash 占的内存有没有越来越大。

### S17 断不断（P1；C1）

使用者说过，用我们的配置会不时断一两下，用机场自己的好像不会。是不是真的、断在哪里，还没有查出来，要用数字说话。前后要两个小时，先问使用者什么时候方便；没空就两种各看一遍。

1. **两种配置点同一个节点**，比的才是配置，不是节点。我们的家宽版：“国外默认”选“香港”，“香港·手动”里点主机场的一个节点。另一边是机场自己的配置（选“主机场-简易”，先把它的扩展脚本换成“无”，看完换回来），也点这一个。
2. 先用我们的看 30 分钟，再换成另一边看 30 分钟，然后各再来一遍。同一个网络，中间别的什么都不改。放后台跑：`Start-Process python -ArgumentList 'steady.py 30' -RedirectStandardOutput steady-1.txt -WindowStyle Hidden`，它靠虚拟网卡接管，和普通程序一样；看完换一个文件名再跑下一次。跑的时候电脑不要睡眠。
3. 有断的，马上去翻软件的日志和连接记录，看那一分钟里发生了什么。

- **通过**：我们的断的次数和长短，和另一边差不多。
- **记什么**：两种配置各断了几段、几点几分、多久；只断国外，还是国内也同时断。
- **怎么判断**：
  - 国内、国外同时断：代理软件自己停了一下，或者网络本身断了。看内核是不是重新启动过：`Get-Process FlClashCore | Select-Object StartTime`（看不到就用管理员的 PowerShell）。
  - 只断国外，两种配置一样多：是机场的线路，不是配置的问题。
  - 只断国外，我们的明显多：看每两段之间隔的是不是 5 分钟的倍数，我们每 5 分钟测一轮节点。候选：在副本里把 `"interval": 300` 全部改成 3600，再看 30 分钟。
  - 我们的明显多，又找不到原因：把两份配置的通用设置（DNS、IPv6、超时这些）逐行比，不一样的一次换一行到副本里再看，找出是哪一行。换 IPv6 那一行只是为了找原因，不能当补丁：Claude 可能从 IPv6 漏出去。

**收尾**：恢复原来的选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；删掉 `clash_probe.env`、`to-phone`、`backup.yaml`、改过的副本和临时的记录文件，在 FlClash 里删掉测试用的配置和副本。**两份 `-filled.js` 留给使用者**：以后换新版，小网页第 2 步要选它；里面有机场的链接，别发给别人。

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
# FlClash（Windows） 真机测试报告（配置 2026.12.24-1，提交 13ddbaf）
## 一、结论        第 1 节每一条：通过 / 不通过 / 证据不足 / 没测，各一句依据；严重问题（没有就写“没有”）
## 二、环境        设备、系统版本、App 版本和构建号、网络（Wi-Fi / 蜂窝，有没有 IPv6）、第 4 节记的设置
## 三、逐项结果    | 编号 | 哪一版 | 结论 | 看到了什么 | 证据 |
## 四、给使用者的步骤  按钮叫什么、在哪里，写给不懂技术的人照着点
## 五、问题和补丁  现象、重复了几次、是哪一层的问题、试过的改法、前后对照、补丁文件名
## 六、没测的和原因；推断（写依据）
## 七、收尾        现在用的是哪份配置；改过的选择和开关恢复了没有；临时的文件删了没有
```

能推送的话：新建分支 `audit/flclash-windows-2026.12.24-1`，报告放 `docs/evidence/`，补丁放 `fix/`，脚本放 `device-tools/`。不能推送，就把文件直接交给使用者。**标着 P0 的做完先交一次**，维护方可能据此先改一版。
