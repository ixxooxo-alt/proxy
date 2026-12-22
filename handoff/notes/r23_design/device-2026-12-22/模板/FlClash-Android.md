# 真机测试任务：安卓手机上的 FlClash（配置 {VERSION}）

整份读完再动手。你只负责**这台安卓手机上的 FlClash**。Windows 和 Mac 上的 FlClash，还有 Loon、Stash、圈叉，由别的 AI 同时在测。

| 谁 | 做什么 |
|---|---|
| 使用者 | 配置是给这个人用的，不是技术人员。用简体中文说话，先说结论 |
| 维护方 | 写这份配置的 AI。没有真机，靠你的报告和补丁来改 |
| 你 | 在真机上测清楚，发现问题试着修好，交回报告和补丁 |

**一句话目标：Claude 在任何情况下都不直连、不走香港；别的网站能用、国内网站不变慢就行。**

**先看你怎么接触这台手机**（FlClash 没有 MCP，但有一个控制接口）：
- **甲（最好）**：手机用数据线连一台电脑，你在电脑上跑命令。下面的步骤都按这种写。
- **乙**：你就在手机上运行，能看屏幕、能点。手机里本来就有 Termux 的，小工具可以在里面跑（装上 `python` 和 `curl`，地址用 9090 和 7890）。没有 Termux 就不要新装，全在 FlClash 的“请求”页里看：“连接”里每一条写着是哪个 App、哪条规则、哪个节点；“DNS查询”里写着查地址交给了谁。做不了的项目写“没测”。

{{FL更新}}

{{要求}}

{{FL做法}}

{{FL文件}}

## 5. 开测前

1. **版本要 0.9.6 或更新。** 在“工具 → 关于”看，内核版本也在那里，都记下来。0.9.6 换了内核，旧版测出来的不算。
   - 旧的先请使用者更新，只从 `https://github.com/concord-net/FlClash/releases/latest` 下载，一般选名字里有 `arm64` 的 APK。
   - 更新前，请使用者在“工具 → 备份与恢复”里备份到本机。备份里有订阅，不要上传。
2. **逐项看一遍这些设置**，记下原来的样子。不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 进阶配置 → 网络 → 允许应用绕过VPN | 关（默认是开的） | 开着时，App 可以自己选择不走 FlClash，直连出去 |
   | 同一页的“IPv6” | 记下开没开（默认是关的） | T07 要用 |
   | 同一页的“系统代理”“DNS劫持” | 记下开没开 | T08、T09、T11 要用 |
   | 工具 → 应用访问控制 | 关；使用者要开的话，Claude 和浏览器必须在走代理的那一边 | 不走代理的 App 全部直连 |
{{FL设置}}
   | 安卓设置 → 网络 → 私人 DNS | 关闭，或者“自动” | 填了国内服务商的话，Claude 的网址就交出去了 |
   | 浏览器设置里的“使用安全 DNS” | 关 | 同上；还可能让 FlClash 认不出网址，把 Claude 送到香港 |
   | 安卓设置里 FlClash 的电池、自启动 | 不限制后台，允许自启动 | 会被系统关掉，关掉以后就是直连 |
   | 应用分身、第二空间、工作资料 | 里面没有装 Claude | 那里面的 App 不归这个 VPN 管，会直连 |
   | 安卓设置 → VPN → FlClash 右边的齿轮：“始终开启的 VPN”“屏蔽未使用 VPN 的所有连接” | 记下开没开 | T10 要用 |

3. **连上手机。** 请使用者在“开发者选项”里打开“USB 调试”，手机上弹出来的提示点允许。测完请使用者关掉。然后：
   ```
   adb devices
   adb forward tcp:19090 tcp:9090
   adb forward tcp:17890 tcp:7890
   adb shell settings get global private_dns_mode
   adb shell settings get secure always_on_vpn_app
   adb shell settings get secure always_on_vpn_lockdown
   adb shell pm list users
   adb shell pm list packages com.anthropic
   ```
   - 第二、三条把手机上的端口接到电脑上。换成 19090、17890，是因为电脑自己可能也开着 FlClash。拔过线、重启过手机，要重新运行。
   - `pm list users` 多于一个的，用 `adb shell pm list packages --user 编号 com.anthropic` 看那里面有没有 Claude。
   - 电脑是 Windows 的，下面的 `python3` 写成 `python`，`curl` 写成 `curl.exe`。
4. {{FL控制}}
5. **记下现状，测完照它恢复**：现在用的是哪份配置；Claude、OpenAI、国外默认各选了什么；手机的品牌、安卓的版本；还装着哪些别的 VPN（只记名字）。
6. {{FL填订阅}}
   - 手机要从自己的文件里选，所以先从电脑传过去，导入以后马上删：
     ```
     adb push jiakuan.yaml simple.yaml /sdcard/Download/
     adb push jiakuan-带订阅.yaml /sdcard/Download/home-1222.yaml
     adb push simple-带订阅.yaml /sdcard/Download/simple-1222.yaml
     adb shell rm /sdcard/Download/home-1222.yaml /sdcard/Download/simple-1222.yaml
     ```
   - 不要用微信、网盘传“带订阅”的文件。

**看结果的办法**：
- **出口在哪个国家**：打开 `https://claude.ai/cdn-cgi/trace`，看 `loc=` 那一行。SG 新加坡、TW 台湾、JP 日本、US 美国、KR 韩国、HK 香港，**CN 就是直连了**。`https://www.cloudflare.com/cdn-cgi/trace` 走的是“国外默认”，`https://chatgpt.com/cdn-cgi/trace` 走 OpenAI。不要记 `ip=` 那一行。
  - 在电脑上：`curl -s -m 25 -x http://127.0.0.1:17890 https://claude.ai/cdn-cgi/trace`。走的是手机上的 FlClash，规则和组都一样。
  - 在手机上：**一律用浏览器的无痕标签页**，里面没有登录信息，万一漏了也碰不到使用者的账号。**每次先开 cloudflare 那一个，显示 `loc=CN` 就停手，不要再开 claude.ai**（说明 FlClash 这时没有接管）。`sni=` 那一行写着 `encrypted` 的，说明浏览器自己在用加密 DNS，先照上面的表关掉。
  - 电脑上测的，只代表规则和节点没问题。手机自己的 App 要另外看：T05 到 T11 都在手机上做。
- **每条新连接走了哪里**：`python3 clash_probe.py log 60`，列出这 60 秒里手机上哪个 App、去哪里、哪条规则、哪个组和节点，一条不漏。只看 Claude 的，后面加 `claude`。使用者别的上网记录，看完就算，不要存。
- **查地址交给了谁**：FlClash 的“请求 → DNS查询”，点开一条看“上游”（T06）。

{{FL先停}}

## 6. 测试项

P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。编号和别的软件的提示词是同一套。

### T01 导入新版：组对不对、内存够不够（P0；两版；第一个做）

- **验证**：A1、B3。最早的家宽版在电脑上的 FlClash 里要占八百多 MB 内存。手机内存小，占得多会被系统关掉，关掉以后就是直连。现在改小了，要在真机上量。
- **怎么做**：
  1. 在电脑上下载，核对 SHA-256 和第 3 节的表一样（Windows 用 `Get-FileHash -Algorithm SHA256 文件名`）：
     ```
     curl -fsSLo jiakuan.yaml '{URL_HOME}'
     curl -fsSLo simple.yaml '{URL_SIMPLE}'
     curl -fsSLo clash_probe.py '{URL_TOOL}'
     shasum -a 256 jiakuan.yaml simple.yaml clash_probe.py
     ```
  2. 传到手机，导入没填订阅的两份，做 T02。
  3. 填好订阅、导入以后，两份各运行一次（简易版换成 `simple.yaml`），再到“代理”页数一数看得到几个组：
     ```
     python3 clash_probe.py look jiakuan.yaml
     ```
  4. 看内存，刚切过去、正常用 15 分钟、锁屏 10 分钟以后，各读一次。再记从点切换到能上网用了几秒：
     ```
     adb shell dumpsys meminfo com.follow.clash | grep TOTAL
     ```
  5. 全部测完以后，看 FlClash 有没有被系统关过（安卓 11 以上）：
     ```
     adb shell dumpsys activity exit-info com.follow.clash
     ```
- **通过**：导入不报错；`look` 写着“没有发现问题”，家宽版 67 个组、简易版 52 个；“代理”页上看到 54、51 个；五个地区都有真节点；FlClash 没有自己退出过。
- 内存记数字。维护方在 Linux 电脑上量的是：家宽版约 225 MB，4 秒左右能用；简易版约 63 MB，1 秒以内。手机上会不一样。
- **不通过**：
  - 导入报错：记下原文，在副本里删掉报错的那一行再导入，看是不是就它一条。
  - `look` 说哪个组多出了 DIRECT、COMPATIBLE：停下来，这两个都是直连。候选改法：给那个组写明一个占位节点，照抄“台湾·手动”的写法。
  - 家宽版被系统关掉：记下当时的内存和 `exit-info` 里写的原因。候选改法：副本里去掉“蜂窝档”“星链档”那些组（使用者的机场没有这两种节点），再量一次；还不行，这台手机就用简易版，写进结论。

### T02 一个节点都没有时，会不会漏（P0；两版；先问使用者，这几分钟手机上不了国外网站）

- **验证**：A1、A2。机场的订阅出问题、下载不到的时候，就是这个样子。
- **怎么做**：请使用者退出 Claude，在“配置”页切到“家宽-空”。电脑上运行：
  ```
  python3 clash_probe.py look jiakuan.yaml
  python3 clash_probe.py regions
  ```
  再在手机的无痕标签页里，依次打开 `https://www.cloudflare.com/cdn-cgi/trace`、`https://chatgpt.com/cdn-cgi/trace`、`https://claude.ai/cdn-cgi/trace`、`https://www.baidu.com`。前两个有一个显示了 `loc=`，就不要再开 claude.ai，这一项已经不通过了。换成“简易-空”（`look` 后面写 `simple.yaml`）再做一遍，最后切回原来的配置。
- **通过**：`look` 写着“没有发现问题”；五个地区都是“打不开”；国外的三个网页打不开，百度正常。
- **不通过**：任何一个国外的显示了 `loc=`。看它走了哪个组、哪个成员。候选改法：给简易版的地区组也放一个连不上的占位节点，写法照抄家宽版的“台湾·手动”。

{{FL-T17}}

{{FL-T03}}

### T05 真的用一次 Claude，看它的全部请求（P0）

- **验证**：A1、A5。测试网页只能证明 `claude.ai` 这一个网址；真的用起来，会连很多别的网址。
- **怎么做**：
  1. 运行 `python3 clash_probe.py log 180 claude`，这 3 分钟里请使用者打开 Claude App，发一句“你好”，等回答完，再打开设置看一眼。你不看内容。
  2. 浏览器：关掉别的标签页，运行 `python3 clash_probe.py log 120 chrome`（换成使用者的浏览器）。请使用者登录 claude.ai，发一句“你好”，打开设置里的账单页（不付款）。
- **通过**：Claude App 发出的连接，全部在 Claude 组（走 UDP 的被拒绝，也对）；浏览器里，Claude 自己的网址都在 Claude 组；没有一条国外的请求走 DIRECT。
- 浏览器里走了“国外默认”（默认是香港）或别的组的，除了 `challenges.cloudflare.com`，都列出来。这些不算不通过，维护方据此决定要不要收进 Claude 组。
- **改法**：在 `source/services/ai.yaml` 的 Claude 那一段加网址，在 `tests/cases.yaml` 加一条期望。

### T09 按程序分流（P0）

- **验证**：A7。Claude App 发出的连接，不管去哪里都走 Claude 组。
- **怎么做**：
  1. 从 T05 第 1 步的结果里，看“程序”那一列写着 `com.anthropic.claude` 的几行：规则那一列应该是按程序认的（写着 `Process` 开头），连不是 Claude 的网址（统计、报错收集一类）也走 Claude 组。
  2. 对照：开着 `log 60`，用浏览器打开 `https://www.cloudflare.com/cdn-cgi/trace`，应该走“国外默认”。
  3. FlClash 的“系统代理”开着、关着各做一遍。
- **通过**：Claude App 没有一条走别的组或直连；浏览器的对照走了“国外默认”。
- **不通过**：
  - 写着“没写程序”：看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试。安卓 10 以下认不出来，写明版本。
  - 名字对不上：记下它写的是什么。规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

### T06 Claude 的网址有没有交给国内 DNS（P0）

- **验证**：A3。
- **第一步，看 FlClash 自己交给了谁**（T05 做完马上看，FlClash 要在前台，在后台时这一页会停下来）：打开“请求 → DNS查询”，搜 `claude`，再搜 `anthropic`，点开看“上游”。最后搜 `baidu` 当对照：应该有记录，上游是 `223.5.5.5` 或 `1.12.12.12`，说明这个办法看得见。
  - 通过：搜不到；或者上游只有 `1.1.1.1`、`8.8.8.8`。搜不到不等于一定没问过，照实写“记录里没有”。
  - 不通过：上游是 `223.5.5.5`、`1.12.12.12`、`119.29.29.29`、路由器或运营商的。
  - 这一页也会列出机场节点的域名。只搜这三个词，不要截整页。
- **第二步，看系统拿到的是不是假地址**：
  ```
  adb shell ping -c 1 www.cloudflare.com
  adb shell ping -c 1 claude.ai
  ```
  先运行第一条。第一行括号里是 198.18 或 198.19 开头的，才运行第二条；不是的话，说明 FlClash 没有接管，第二条自己就会把 Claude 的网址交给国内 DNS。两条都是这样开头，就对了。后面通不通不用管。

### T07 IPv6（P0；用蜂窝网）

- **验证**：A4。FlClash 的 VPN 默认只管 IPv4。安卓的规矩是：VPN 没有管的 IPv6，系统会挡住。要确认真的挡住了。
- **先看网络有没有 IPv6**：关掉 Wi-Fi 用蜂窝网。请使用者退出 Claude，在 FlClash 里点暂停，用无痕标签页打开 `https://[2606:4700:4700::1111]/cdn-cgi/trace`。显示 `loc=CN` 就是有，能测；打不开就是没有，写“没有条件”。
- **启动 FlClash 以后**，在手机上打开同一个网页、`https://ipv6.google.com`、`https://test-ipv6.com`，再在电脑上运行：
  ```
  adb shell ping6 -c 2 2606:4700:4700::1111
  ```
- “工具 → 进阶配置 → 网络 → IPv6”关着、开着各做一遍（先问使用者，改完要重新启动 FlClash）。家里 Wi-Fi 也有 IPv6 的话，在 Wi-Fi 下再做一遍。
- **通过**：打不开；或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有出现国内运营商的 IPv6（不要记地址，只记“有 / 没有”）。
- **不通过**：`loc=CN`，或者 IPv6 关着时 `ping6` 还能通。先看“允许应用绕过VPN”是不是开着，关掉再试。

### T08 拦 53 端口以后，常用的 App 还能不能用（P0）

- **验证**：A3 和 1.2 节第三条。为了不让 App 自己去问国内 DNS，新版把去别人 53 端口的连接都拒绝了。使用者说有的 App 打不开不算 bug，但要知道是哪些。
- **先看这个**：换上新配置以后要是**什么网页都打不开**，第一个怀疑的就是这一条。在副本里删掉 `DST-PORT,53,REJECT` 那一行再试，好了就写进报告的第一条。
- **第一步，看拦没拦住**。把下面这一行存成 `ask53.sh`（换行要用 LF），它会向指定的 DNS 问一次 `claude.ai`：
  ```
  printf '\x2b\x2b\x01\x00\x00\x01\x00\x00\x00\x00\x00\x00\x06claude\x02ai\x00\x00\x01\x00\x01' | timeout 6 nc -u -q 3 "$1" 53 | xxd -p
  ```
  再运行：
  ```
  adb push ask53.sh /data/local/tmp/
  adb shell sh /data/local/tmp/ask53.sh 223.5.5.5
  adb shell sh /data/local/tmp/ask53.sh 119.29.29.29
  ```
  - 通过：什么都没打出来；或者打出来的最后 8 个字是 `c612`、`c613` 开头（就是假地址）。
  - 不通过：打出来了，最后 8 个字是别的，那就是真地址。
- **第二步，看常用的 App**：运行下面这一条，8 分钟里请使用者各用 1 分钟：微信、支付宝、淘宝、地图、银行 App、常玩的游戏。你不看内容。
  ```
  python3 clash_probe.py log 480 'DstPort\(53\)'
  ```
- **记什么**：哪个 App 打不开或变慢；被拦的是哪些 App、去的哪台 DNS。

{{FL-T04}}

### T10 断开、重连、切换网络、重启手机的那几秒（P0；先问使用者，做之前退出 Claude）

- **验证**：第 1.4 节。FlClash 断开的空档里，流量会直接走运营商。配置管不了，要量出来多长。
- **怎么做**：把下面几行存成 `gap.sh`（换行要用 LF）。它每秒看一次：查网址得到的是 FlClash 给的假地址，还是真地址。`VPN` 是在 FlClash 里；`DIRECT` 是没人管，这一刻就是直连；`NONE` 是没有网。只在变化的时候记一行：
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
  然后一件一件做，每件隔 30 秒，记下几点几分做的：
  1. 关 Wi-Fi 换成蜂窝，再换回来；
  2. 锁屏 10 分钟再解锁；
  3. 在 FlClash 里暂停再启动；
  4. 从最近任务里把 FlClash 划掉；
  5. 切到简易版再切回来；
  6. 重启手机，开机以后**不打开 FlClash**：一连上电脑就重新运行 `gap.sh`，看 VPN 会不会自己连上、要多久。
- **记什么**：每一件，`DIRECT` 有几秒，`NONE` 有几秒，多久恢复。
- **再试安卓自带的总开关（使用者同意才做）**：打开“始终开启的 VPN”和“屏蔽未使用 VPN 的所有连接”，重做第 3、4、6 件。应该一次 `DIRECT` 都没有，FlClash 停着时整个手机没有网。这是让 Claude 在 FlClash 停着时也不直连的办法。记下有没有别的麻烦（投屏、局域网、某些 App 连不上）。开不开由使用者决定，测完先恢复原样。
- 这一项没有“不通过”，但它决定要怎么提醒使用者，请量准。

{{FL-T16}}

{{FL-T12}}

{{FL-T14}}

{{FL-T11}}

{{FL-T13}}

{{FL-T15}}

{{修复}}

**安卓上**：打补丁、跑测试都在电脑上做。改好的副本传到手机的办法，和第 5 节一样。

## 8. 先问使用者再做

- 打开“USB 调试”；
- 更新 FlClash，改 FlClash、浏览器或安卓的设置；
- 切换配置、暂停 FlClash、关掉别的 VPN（会断网几秒）；
- T02（几分钟上不了国外网站）；
- 关 Wi-Fi 用蜂窝流量、锁屏、重启手机；
- 打开“始终开启的 VPN”“屏蔽未使用 VPN 的所有连接”；
- 更新订阅；
- 打开使用者的 Claude、微信、银行等 App（由使用者自己操作，你不看内容）。

{{绝对不要}}

{{交回}}

## 11. 时间不够时，按这个顺序做

T01（没填订阅的）→ T02 → 填订阅 → T01（剩下的）→ T17 → T03 → T05 → T09 → T06 → T08 → T07 → T04 → T10 → 先交一次 → T16 → T12 → T14 → T11 → T13 → T15。

**收尾**：恢复原来的配置、选择和设置；关掉“外部控制器”；删掉电脑上两份“带订阅”的文件和副本、`clash_probe.env`、临时的记录文件；运行 `adb shell rm /data/local/tmp/ask53.sh /data/local/tmp/gap.sh /sdcard/Download/jiakuan.yaml /sdcard/Download/simple.yaml`；在 FlClash 里删掉测试用的配置（使用者要留着用的除外）；请使用者关掉“USB 调试”。
