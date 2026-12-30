# 请在安卓手机上测 FlClash（{VERSION}）

**FlClash（安卓）只用这一份提示词。** 以前的（配置 2026.12.22-3、2026.12.22-12、2026.12.24-1、2026.12.25-2、2026.12.26-1）全部作废。每一项都当成没测过，从头测。以前别的 AI 在这台手机上测过一部分的，结果抄进报告，注明是哪一版，只当参考，不能代替这次的。

Windows 上测过 2026.12.24-1，全部通过，结果在第 2 节；**这一版没有在任何设备上用过。**

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。**Windows、Mac 上的 FlClash 由别的 AI 测，你只管这台手机。**

**使用者要做的就这几件**，先告诉使用者，约好时间一次做完，别的都是你做。点按钮、换配置这些，你能操作手机屏幕的就自己点，不能的才请使用者点：

| 哪一步 | 使用者做什么 |
|---|---|
| 开测前 | 打开手机的“USB 调试”，用数据线连上电脑；去机场网站打开两个订阅，导入三次链接 |
| 每次切换配置、换脚本以前 | 退出 Claude（App 从后台划掉，网页关掉） |
| S4 | 去机场网站打开备用机场的订阅，在电脑上用小网页填一次 |
| S7 | 再去打开一次备用机场的订阅 |
| S8、S9 | 在 Claude App 和网页里各说一句“你好” |
| S11 | 关掉 Wi-Fi，用几分钟蜂窝网 |
| S12 | 平常用的 App 各用 1 分钟 |
| S13 | 锁屏 10 分钟；重启一次手机 |
| S14 | 在“代理”页里点三个组 |
| 最后 | 看你列出来的临时文件，点头了你再删；关掉“USB 调试” |

**先看你怎么接触这台手机**（FlClash 没有 MCP，但有一个控制接口）：
- **甲（最好）**：手机用数据线连一台电脑，你在电脑上跑命令。下面都按这种写。
- **乙**：你就在手机上运行，能看屏幕、能点。手机里本来就有 Termux 的，小工具可以在里面跑（装上 `python` 和 `curl`，端口用 9090 和 7890）。没有就不要新装，全在 FlClash 的“请求”页里看：“连接”里每一条写着是哪个 App、哪条规则、哪个节点；“DNS查询”里写着查地址交给了谁。做不了的写“没测”。

{{要求}}

{{FL做法}}

{{FL改动}}

{{FL文件}}

## 4. 开测前

1. {{FL版本}}
2. **看一遍这些设置**，记下原来的样子；不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 网络 → 允许应用绕过VPN | 关（默认是开的） | 开着时，App 可以自己选择不走 FlClash，直连出去 |
   | 同一页的“IPv6”“系统代理”“DNS劫持” | 记下开没开 | S8、S11、S16 要用 |
   | 工具 → 访问控制 | 关；使用者要开的话，Claude 和浏览器必须在走代理的那一边 | 不走代理的 App 全部直连 |
{{FL设置}}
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
4. {{FL控制}}
5. {{FL导入}}
6. **下载五个文件，核对 SHA-256，两份脚本传到手机**（Windows 用 `Get-FileHash -Algorithm SHA256 文件名`）：
   ```
   curl -fsSLO '{URL_HOME}'
   curl -fsSLO '{URL_SIMPLE}'
   curl -fsSLO '{URL_PAGE}'
   curl -fsSLO '{URL_TOOL}'
   curl -fsSLO '{URL_STEADY}'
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

{{FL先停}}

## 5. 测试项

照编号的顺序做。**S2、S3、S4 是关口，哪一项没过就先修它，不往下测。** P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

{{FL-S1}}

{{FL-S2}}

{{FL-S3}}

{{FL-S4}}

{{FL-S5}}

{{FL-S6}}

{{FL-S7}}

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
{{FL-S12}}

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

{{FL-S14}}

{{FL-S15}}

{{FL-S16}}

{{断不断}}

**收尾**：恢复原来的配置、选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；把要删的列给使用者看，点头了再删：电脑上的 `clash_probe.env`、`to-phone`、`backup.yaml`、改过的副本和临时的记录文件，**两份 `-filled.js` 留给使用者**（以后换新版，小网页第 2 步要选它；里面有机场的链接，别发给别人）；运行 `adb shell rm -f /data/local/tmp/ask53.sh /data/local/tmp/gap.sh /sdcard/Download/flclash-jiakuan.js /sdcard/Download/flclash-simple.js /sdcard/Download/flclash-jiakuan-filled.js /sdcard/Download/flclash-simple-filled.js /sdcard/Download/none.yaml /sdcard/Download/maindead.yaml`；在 FlClash 里删掉测试用的配置和副本；请使用者关掉“USB 调试”。

{{修复}}

{{绝对不要}}

{{交回}}
