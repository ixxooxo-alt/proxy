# 请在 Mac 上测 FlClash（{VERSION}）

**FlClash（Mac）只用这一份提示词。** 以前的（配置 2026.12.22-3、2026.12.22-12、2026.12.24-1、2026.12.25-2、2026.12.26-1）全部作废。每一项都当成没测过，从头测。以前别的 AI 在这台 Mac 上测过一部分的，结果抄进报告，注明是哪一版，只当参考，不能代替这次的。

Windows 上测过 2026.12.24-1，全部通过，结果在第 2 节；**这一版没有在任何设备上用过。**

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。FlClash 没有 MCP，但有一个只在本机监听的控制接口，你用第 3 节的小工具自己切换、查看，少麻烦使用者。**Windows、安卓上的 FlClash 由别的 AI 测，你只管这一台。**

**使用者要做的就这几件**，先告诉使用者，约好时间一次做完，别的都是你做。点按钮、换配置这些，你能操作屏幕的就自己点，不能的才请使用者点：

| 哪一步 | 使用者做什么 |
|---|---|
| 开测前 | 第一次打开“虚拟网卡”时输 Mac 的密码；去机场网站打开两个订阅，导入三次链接 |
| 每次切换配置、换脚本以前 | 退出 Claude |
| S4 | 去机场网站打开备用机场的订阅，用小网页填一次 |
| S7 | 再去打开一次备用机场的订阅 |
| S8、S9 | 在 Claude 里说几句“你好” |
| S10 | 输一次 Mac 的密码（看网卡上有没有漏） |
| S12 | 平常用的 App 各用 1 分钟 |
| S13 | 让 Mac 睡眠 5 分钟；重启一次 |
| S14 | 在“代理”页里点三个组 |
| 最后 | 看你列出来的临时文件，点头了你再删 |

**先问使用者：Mac 上的 Loon 是不是也有 AI 在测；这台 Mac 是不是用远程控制（例如网易 UU）在操作。** 同一台 Mac 上，FlClash 和 Loon 不能同时开，要等那边测完、断开 Loon，你再开始。远程控制要是靠 Loon 连着，退出 Loon 就断了，先请使用者想好怎么再连上。

{{要求}}

{{FL做法}}

{{FL改动}}

{{FL文件}}

## 4. 开测前

1. {{FL版本}}
2. **看一遍这些设置**，记下原来的样子；不对的，问过使用者再改：

   | 在哪里 | 应该是 | 不对会怎样 |
   |---|---|---|
   | 工具 → 网络 → 虚拟网卡 | 打开。第一次要输 Mac 的密码，由使用者输。弹出“虚拟网卡授权失败”“虚拟网卡启动失败”，就是没开成 | 终端里的程序、Claude Code 不经过 FlClash，会直连 |
   | 同一页的“绕过私有路由地址” | 记下开没开（默认开着） | S10 会用到 |
{{FL设置}}
   | 浏览器设置里的“使用安全 DNS” | 关 | 浏览器会绕开 FlClash 自己查地址；选的是国内服务商，Claude 的网址就交出去了 |
   | 系统设置 → Apple 账户 → iCloud → 专用代理 | 关 | 开着时，Safari 看到的出口可能是苹果的。使用者不想关，就用 Chrome 测 |
   | 系统设置 → 通用 → VPN 与设备管理 | 没有 DNS 描述文件 | 有的话，系统会绕开 FlClash 去问它写的 DNS |
   | 工具 → 网络 → 系统代理 | 记下开没开 | S8 里两种都要试 |

3. {{FL控制}}
4. {{FL导入}}
5. {{电脑-导入脚本}}先运行 `python3 --version`；没有 Python 的 Mac 会弹出一个窗口，要装“命令行开发者工具”，问过使用者再装。然后：
   ```
   curl -fsSLO '{URL_HOME}'
   curl -fsSLO '{URL_SIMPLE}'
   curl -fsSLO '{URL_PAGE}'
   curl -fsSLO '{URL_TOOL}'
   curl -fsSLO '{URL_STEADY}'
   shasum -a 256 flclash-jiakuan.js flclash-simple.js flclash-fill.html clash_probe.py steady.py
   ```
6. {{电脑-现状}}
7. {{电脑-自己的网}}

{{电脑-看结果}}

{{FL先停}}（S8 里故意用测试程序试的不算。）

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

1. **用小程序测**。需要“命令行开发者工具”（`xcode-select -p` 有输出就是装了）。把下面存成 `claude-curl.c`：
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
   编译，再复制成四份：一份名字以 claude 开头，一份当对照，两份放在和真的 Claude 一样的位置：
   ```
   clang claude-curl.c -o claude-curl -lcurl
   cp claude-curl other-curl
   mkdir -p box/.local/share/claude/versions box/Claude.app/Contents/MacOS
   cp claude-curl box/.local/share/claude/versions/2.0.0
   cp claude-curl box/Claude.app/Contents/MacOS/helper
   python3 clash_probe.py apps ./claude-curl ./other-curl box/.local/share/claude/versions/2.0.0 box/Claude.app/Contents/MacOS/helper
   ```
   应该 20 行都是“通过”：`other-curl` 只有 claude.ai 走 Claude 组，其余三个全走 Claude 组。
2. **用真的 Claude 测**（使用者装了哪个就测哪个）。先运行 `ps -axo comm | grep -i claude | sort -u`，看程序叫什么、装在哪里（用户名不要写进报告）。再运行 `python3 clash_probe.py log 180`，这 3 分钟里请使用者用桌面版发一句“你好”，在终端里用 Claude Code 问一句，用 VS Code 插件的也问一句。上面那些程序，每一条都应该走 Claude 组；再看有没有别的程序（例如 `node`、名字里带 `Virtualization` 的）在连 `claude`、`anthropic` 的网址，它是谁启动的。
3. FlClash 的“系统代理”开着、关着，第 1、2 步各做一遍。

- **不通过**：写着“没写程序”的，看“工具 → 常规 → 连接 → 始终查找进程”开没开，打开再试。名字对不上的，记下真正的程序名和安装位置的样子（用户名换成 X）；规则在 `source/project.yaml` 里，搜 `PROCESS-NAME`。

{{电脑-S9}}

{{电脑-S10}}
{{电脑-S10网站}}
4. **看系统平常问的是谁、网卡上有没有漏**：
   ```
   dscacheutil -q host -a name claude.ai
   sudo tcpdump -i en0 -n -l 'port 53' | grep -iE 'claude|anthropic'
   ```
   第二条要输 Mac 的密码，由使用者输；`en0` 换成正在用的网卡（`route -n get default` 里 `interface` 那一行；开着虚拟网卡时可能是 `utun`，那就用 `networksetup -listallhardwareports` 找 Wi-Fi 或网线那块）。开着它用 2 分钟 Claude（桌面版、浏览器都用一下），再按 Ctrl-C。

- **通过**：第 1 步没有国内的 DNS；第 2 步全是“通过”；第 3 步对照里有国内 DNS，正式里一个国内的都没有（对照里也没有，就写“证据不足”）；第 4 步第一条是 198.18 开头的假地址，第二条什么都没打出来。
- **不通过**：写在报告最前面。第 4 步打出了东西的，记下是谁在问（地址不要记），是不是路由器那一种。

### S11 IPv6（P0；A4；Mac 上要仔细做）

Windows 上有“严格路由”兜底，Mac 上没有。IPv6 归不归 FlClash 管，全看“工具 → 常规 → 内核 → 覆写项”里的 IPv6 有没有被强制关掉。

1. **先看网络有没有 IPv6**：请使用者退出 Claude，在 FlClash 里点暂停，运行：
   ```
   python3 clash_probe.py pages 'https://[2606:4700:4700::1111]/cdn-cgi/trace'
   ```
   `loc=CN` 就是有，能测；打不开就是没有，问使用者能不能让 Mac 连手机热点再测（蜂窝网一般有 IPv6）。
2. 启动 FlClash，运行 `route -n get -inet6 2606:4700:4700::1111 | grep interface`，再运行一次上面那条，用浏览器打开 `https://test-ipv6.com`。

- **通过**：`interface` 是 `utun` 开头的；网页打不开，或者同时开着的 `log` 里有这一条、走的是代理的组（`loc` 是国外）。`test-ipv6.com` 上没有国内运营商的 IPv6（只记“有 / 没有”）。
- **不通过**：`loc=CN`，或者 `interface` 是 `en` 开头的。先看覆写项里的 IPv6，删掉这一项、暂停再启动，重测；还是不行的，写在报告最前面。

### S12 国内网站和软件；拦 53 端口有没有误伤（P0；B1）

- **先看这个**：选上脚本以后要是**什么网页都打不开**、又没有弹出“脚本运行失败”，第一个怀疑拦 53 端口那一条。在脚本的副本里删掉 `"DST-PORT,53,REJECT",` 那一行再试，好了就写在报告最前面。
- 运行 `python3 clash_probe.py log 480`，请使用者各用 1 分钟：微信、QQ、网银、常玩的游戏、公司的 VPN、打印机、隔空投送；再打开百度、哔哩哔哩、知乎、京东、淘宝。你不看内容。
{{FL-S12}}

{{电脑-S13}}

{{FL-S14}}

{{FL-S15}}

{{FL-S16}}

{{断不断}}

**收尾**：恢复原来的配置、选择和设置（使用者愿意继续用新的，就留着新的）；关掉“外部控制器”；把要删的列给使用者看，点头了再删：`clash_probe.env`、`box`、几个测试程序、`to-phone`、`backup.yaml`、改过的副本和临时的记录文件，在 FlClash 里删掉测试用的配置和副本。**两份 `-filled.js` 留给使用者**：以后换新版，小网页第 2 步要选它；里面有机场的链接，别发给别人。

{{修复}}

{{绝对不要}}

{{交回}}
