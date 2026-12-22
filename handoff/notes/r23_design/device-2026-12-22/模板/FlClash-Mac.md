# 真机测试任务：Mac 上的 FlClash（配置 {VERSION}）

整份读完再动手。你只负责**这台 Mac 上的 FlClash**。Windows 和安卓上的 FlClash，还有 Loon、Stash、圈叉，由别的 AI 在测。

| 谁 | 做什么 |
|---|---|
| 使用者 | 配置是给这个人用的，不是技术人员。用简体中文说话，先说结论 |
| 维护方 | 写这份配置的 AI。没有真机，靠你的报告和补丁来改 |
| 你 | 在真机上测清楚，发现问题试着修好，交回报告和补丁 |

**一句话目标：Claude 在任何情况下都不直连、不走香港；别的网站能用、国内网站不变慢就行。**

**先问使用者：Mac 上的 Loon 是不是也有 AI 在测。** 同一台 Mac 上，FlClash 和 Loon 不能同时开。要等那边测完、断开 Loon，你再开始。

FlClash 没有 MCP，但有一个本机的控制接口。你用第 3 节的小工具切换地区、看每条连接，不用让使用者一步步点。怎么连见第 5 节。

{{FL更新}}

{{要求}}

{{FL做法}}

{{FL文件}}

## 5. 开测前

1. **版本要 0.9.6 或更新。** 在“工具 → 关于”看，内核版本也在那里，都记下来。0.9.6 换了内核，旧版测出来的不算。
   - 没装或者太旧的，先请使用者装，只从 `https://github.com/concord-net/FlClash/releases/latest` 下载：苹果芯片选 Apple Silicon，老的选 Intel。要 macOS 12 以上。
   - 这个 App 没有经过苹果公证，第一次打开会被拦住。官方给的办法是运行 `xattr -dr com.apple.quarantine /Applications/FlClash.app`。装不装、运不运行，由使用者决定。
   - 更新前，请使用者在“工具 → 备份与恢复”里备份到本机。备份里有订阅，不要上传。
2. **逐项看一遍这些设置**，记下原来的样子。不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 进阶配置 → 网络 → 虚拟网卡 | 打开。第一次打开要输 Mac 的密码，由使用者输 | 不开的话，终端里的程序、Claude Code 不经过 FlClash，会直连 |
   | 同一页的“绕过私有路由地址” | 记下开没开（默认是开的） | T06 会用到 |
{{FL设置}}
   | 浏览器设置里的“使用安全 DNS” | 关 | 浏览器会绕过 FlClash 自己去查地址。选的是国内服务商，Claude 的网址就交出去了；还可能让 FlClash 认不出网址，把 Claude 送到香港 |
   | 系统设置 → Apple 账户 → iCloud → 专用代理 | 关 | 开着时，Safari 看到的出口可能是苹果的。使用者不想关，就用 Chrome 测 |
   | FlClash 的“系统代理” | 记下开没开 | T09 里两种都要测 |

3. {{FL控制}}
   - 先运行 `python3 --version`。没有 Python 的 Mac 会弹出一个窗口，要装“命令行开发者工具”，问过使用者再装。
4. **记下现状，测完照它恢复**：现在用的是哪份配置；Claude、OpenAI、国外默认各选了什么；macOS 的版本；还装着哪些别的代理、VPN（只记名字）；“系统设置 → 通用”里有没有装 DNS 描述文件。
5. **一台 Mac 同一时间只开一个代理软件。** 要退出别的，先问使用者。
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
     curl -fsSLo jiakuan.yaml '{URL_HOME}'
     curl -fsSLo simple.yaml '{URL_SIMPLE}'
     curl -fsSLo clash_probe.py '{URL_TOOL}'
     shasum -a 256 jiakuan.yaml simple.yaml clash_probe.py
     ```
  2. 导入没填订阅的两份，做 T02。
  3. 填好订阅、导入以后，两份各运行一次（简易版换成 `simple.yaml`），再到“代理”页数一数看得到几个组：
     ```
     python3 clash_probe.py look jiakuan.yaml
     ```
  4. 看内存，刚切过去、正常用 15 分钟以后各读一次。再记从点切换到能上网用了几秒：
     ```
     ps -axo rss,comm | awk '/FlClashCore/ {print int($1 / 1024) " MB"}'
     ```
- **通过**：导入不报错；`look` 写着“没有发现问题”，家宽版 67 个组、简易版 52 个；“代理”页上看到 54、51 个；五个地区都有真节点。
- 内存没有合格线，记数字。维护方在 Linux 上量的是：家宽版约 225 MB，4 秒左右能用；简易版约 63 MB，1 秒以内。
- **不通过**：导入报错，记下原文，在副本里删掉报错的那一行再导入，看是不是就它一条。`look` 说哪个组多出了 DIRECT、COMPATIBLE：停下来，这两个都是直连。候选改法：给那个组写明一个占位节点，照抄“台湾·手动”的写法。

{{电脑-T02}}

{{FL-T17}}

{{FL-T03}}

### T09 按程序分流（P0，最要紧的一项）

- **验证**：A7。Claude 的程序发出的连接，不管去哪里都走 Claude 组。
- **第一步，用小程序测**。需要“命令行开发者工具”：`xcode-select -p` 有输出就是装了，没装先问使用者。把下面存成 `claude-curl.c`：
  ```c
  #include <curl/curl.h>
  int main(int n, char **a) {
    if (n < 2) return 2;
    CURL *c = curl_easy_init();
    curl_easy_setopt(c, CURLOPT_URL, a[n - 1]);
    curl_easy_setopt(c, CURLOPT_TIMEOUT, 15L);
    return (int)curl_easy_perform(c);
  }
  ```
  编译，再复制成四份。一份名字以 claude 开头，一份当对照，两份放在和真的 Claude 一样的位置：
  ```
  clang claude-curl.c -o claude-curl -lcurl
  cp claude-curl other-curl
  mkdir -p box/.local/share/claude/versions box/Claude.app/Contents/MacOS
  cp claude-curl box/.local/share/claude/versions/2.0.0
  cp claude-curl box/Claude.app/Contents/MacOS/helper
  python3 clash_probe.py apps ./claude-curl ./other-curl box/.local/share/claude/versions/2.0.0 box/Claude.app/Contents/MacOS/helper
  ```
  它让四个程序各打开五个网址，再从日志里看各走了哪个组。应该 20 行都是“通过”：`other-curl` 只有 claude.ai 走 Claude 组，其余三个全走 Claude 组。
- **第二步，用真的 Claude 测**（使用者装了哪个就测哪个）：
  - 看程序叫什么、装在哪里（位置里的用户名不要写进报告）：
    ```
    ps -axo comm | grep -i claude | sort -u
    ```
  - 运行 `python3 clash_probe.py log 180`，这 3 分钟里请使用者用桌面版发一句“你好”，在终端里用 Claude Code 问一句，用 VS Code 插件的也问一句。
  - 看上面那些程序名出现在哪几行，是不是都走 Claude 组。再看有没有别的程序名（例如 `node`、名字里带 `Virtualization` 的）在连 `claude`、`anthropic` 的网址，它是谁启动的。
  - “系统代理”开着、关着各做一遍。
- **通过**：第一步 20 行全过；真的 Claude 程序，没有一条走别的组或直连。
- **不通过**：
  - 写着“没写程序”：看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试。
  - 名字对不上：记下真正的程序名和安装位置的样子（用户名换成 X）。规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

{{电脑-T06}}
- **第三步，看系统平常问的是谁、网卡上有没有漏**：
  ```
  dscacheutil -q host -a name claude.ai
  sudo tcpdump -i en0 -n -l 'port 53' | grep -iE 'claude|anthropic'
  ```
  第二条要输 Mac 的密码，由使用者输；`en0` 换成正在用的网卡。开着它用 2 分钟 Claude（桌面版和浏览器都用一下），再按 Ctrl-C。
  - 通过：第一条是 198.18 开头的假地址；第二条什么都没打出来。
  - 不通过：第二条打出了东西。记下是谁在问（地址不要记），再看是不是路由器那一种。

### T07 IPv6（P0，Mac 上要仔细做）

- **验证**：A4。Windows 上有“严格路由”兜底，Mac 上没有。IPv6 归不归 FlClash 管，全看 App 里的 IPv6 有没有被强制关掉。
- **先看网络有没有 IPv6**：请使用者退出 Claude，在 FlClash 里点暂停，运行：
  ```
  python3 clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace'
  ```
  显示 `loc=CN` 就是有，能测；打不开就是没有。没有的话，问使用者能不能让 Mac 连手机热点再测（蜂窝网一般有 IPv6）。
- **启动 FlClash 以后**，运行下面两条，再用浏览器打开 `https://test-ipv6.com`：
  ```
  route -n get -inet6 2606:4700:4700::1111 | grep interface
  python3 clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace' https://ipv6.google.com
  ```
- **通过**：第一条是 `utun` 开头的；第二条打不开，或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有出现国内运营商的 IPv6（不要记地址，只记“有 / 没有”）。
- **不通过**：`loc=CN`，或者第一条是 `en` 开头的。先看“工具 → 常规 → 内核 → 覆写项”里的 IPv6 是不是关着，删掉这一项、重新启动 FlClash 再测。还是不行的，写进报告最前面。

### T08 拦 53 端口以后，常用的软件还能不能用（P0；只记录）

- **验证**：1.2 节第三条。为了不让程序自己去问国内 DNS，新版把去别人 53 端口的连接都拒绝了。电脑上，FlClash 多半会抢先把这类查询接过去、自己回一个假地址，所以下面那条命令很可能什么都列不出来；还是要看一眼常用的软件正不正常。使用者说有的程序打不开不算 bug，但要知道是哪些。
- **先看这个**：换上新配置以后要是**什么网页都打不开**，第一个怀疑的就是这一条。在副本里删掉 `DST-PORT,53,REJECT` 那一行再试，好了就写进报告的第一条。
- **怎么做**：运行下面这一条，8 分钟里请使用者各用 1 分钟：微信、QQ、网银、常玩的游戏、公司的 VPN、打印机。你不看内容。
  ```
  python3 clash_probe.py log 480 'DstPort\(53\)'
  ```
- **记什么**：哪个软件打不开或变慢；被拦的是哪些程序、去的哪台 DNS。

{{FL-T04}}

{{电脑-T05}}

{{电脑-T10}}

{{FL-T16}}

{{FL-T12}}

{{FL-T14}}

{{FL-T11}}

{{FL-T13}}

{{FL-T15}}

{{修复}}

## 8. 先问使用者再做

- 安装、更新 FlClash，改 FlClash、浏览器或系统的设置；
- 切换配置、暂停 FlClash、退出别的代理软件（会断网几秒）；
- T02（几分钟上不了国外网站）；
- 关 Wi-Fi、让 Mac 睡眠、重启、改用手机热点；
- 要输密码的命令（`sudo` 开头的）；
- 更新订阅；
- 打开使用者的 Claude、微信、网银等软件（由使用者自己操作，你不看内容）。

{{绝对不要}}

{{交回}}

## 11. 时间不够时，按这个顺序做

T01（没填订阅的）→ T02 → 填订阅 → T01（剩下的）→ T17 → T03 → T09 → T05 → T07 → T06 → T08 → T04 → T10 → 先交一次 → T16 → T12 → T14 → T11 → T13 → T15。

**收尾**：恢复原来的配置、选择和设置；关掉“外部控制器”；删掉两份“带订阅”的文件和副本、`clash_probe.env`、`box` 文件夹和几个测试程序、临时的记录文件；在 FlClash 里删掉测试用的配置（使用者要留着用的除外）。
