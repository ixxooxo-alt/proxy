# 请在 Mac 上测 Loon（配置 {VERSION}）

**Loon（Mac）只用这一份提示词。** 以前的（配置 2026.12.22-1、2026.12.22-10、2026.12.24-1、2026.12.25-1）全部作废。每一项都当成没测过，从头测。

使用者不是技术人员：用简体中文回答，先说结论；要使用者动手的，一次说一步，说清楚按钮叫什么、点完应该看到什么。Loon 的 Mac 版有自己的命令行工具，大部分你自己就能做。Loon 的 iPhone 版、Stash、圈叉、FlClash 由别的 AI 测。

**使用者要做的就这几件**，先告诉使用者，约好时间一次做完，别的都是你做：

| 哪一步 | 使用者做什么 |
|---|---|
| 开测前 | 打开“更多 → Loon CLI”里的五个开关，测完关掉 |
| M2 | 去机场网站打开两个订阅；在两份新配置里各填两条链接 |
| 每次切换配置以前 | 退出 Claude；去机场网站打开两个订阅 |
| M6 | 在 Claude 桌面版里说一句“你好” |
| M8、M10 | 重启一次电脑；合上盖子 10 分钟 |
| M9 | 平常用的 App 各用 1 分钟 |
| 最后 | 看你列出来的临时文件，点头了你再删 |

{{要求}}

## 2. 怎么做的，改了什么

{{Loon怎么做}}
- 重新打开 Loon 以后，电脑的上网设置要过一会儿才接回来（两次分别是 24 秒、43 秒），这段时间不经过 Loon。所以退出、重开 Loon 以前，先请使用者退出 Claude。

{{Loon文件}}

## 4. 开测前

1. **一台 Mac 同一时间只开一个代理 App，两张虚拟网卡绝不同时开。**
2. **想清楚你自己的网络**：你在这台 Mac 上运行的话，你的连接也经过 Loon；使用者可能还在用远程软件看着这台 Mac，断开 Loon 会把远程断掉。会断网的步骤，把“改、测、改回来”写进一个脚本放后台跑，输出写进文件，跑完再看。手机上也在测 Loon 的话，两份先后做，不要同时做。
3. **记下现状，测完照它恢复**：现在用哪份配置，Claude 和国外默认各选了什么，连着没有，装了哪些插件；macOS、Loon 的版本和构建号。
4. **命令行工具 `loon-cli`**：要 Loon 0.6.0（1029）以上，在“更多 → Loon CLI”里点“安装”。请使用者打开五个开关：**连接与策略、配置管理、网络测试、请求记录、插件与脚本**（新配置里写着两个小插件，不开最后一个，导入、切换都会被拒绝）。“MITM 设置”不开。不需要 MCP；你想用，“更多 → MCP”里有现成的接法，权限是一样的。
   - `loon-cli doctor` 看哪些开了；不带 `--text` 的输出是 JSON，方便脚本读。
   - **不要用**：`profile get`（会打出订阅链接）、`profile replace`；真的订阅不要用 `node subscribe` 加；不要对 Claude 的网址用 `dns query`（一查就交给了国内 DNS）；`request list` 都要带 `--domain`，只查测试用的网址，`request get` 不用。
5. **每次切换配置以前**：请使用者退出 Claude（桌面版、网页、Claude Code），**并且去机场网站把两个订阅打开**（为什么，见第 2 节最后）。切回使用者原来那份也一样，切回去以后看一眼节点在不在，是 0 个就更新一次。
6. **把第 3 节的三个文件下载到一个新文件夹**，核对 SHA-256。

**看结果的办法**：
- **出口在哪个国家**：`curl -s https://www.cloudflare.com/cdn-cgi/trace | grep loc`（走“国外默认”）。HK 香港、TW 台湾、JP 日本、SG 新加坡、KR 韩国、US 美国，**CN 就是直连了**。Claude 的是 `https://claude.ai/cdn-cgi/trace`，OpenAI 的是 `https://chatgpt.com/cdn-cgi/trace`。不要记 `ip=` 那一行。
- **走了哪条规则、哪个节点**：先 `loon-cli request start`，然后 `loon-cli request list --domain cloudflare.com --since 2m`，再 `loon-cli rule explain --request 编号`。**以它为准**，页面上显示选中了谁不算。没有内容的，打开一次“仪表”再试。

**看到下面任何一种，先停下来，切回使用者原来的配置，告诉使用者，再照第 6 节查**：Claude 的请求走了 DIRECT、`loc=CN`、香港，或者没选过的地区；有空的组，或者节点组里混进了 DIRECT；Loon 自己断开了。

## 5. 测试项

照编号的顺序做。**前三项是关口，哪一项没过就先修它，不往下测。** P0 必须做，P1 尽量做，P2 有空再做。没写“两版”的，只在家宽版上做。

### M1 导得进去；一个节点都没有时，不漏（P0；两版；A1、A2）

1. **请 Loon 自己看一遍写法，再导入成两份新的**（不覆盖旧的）：
   ```
   loon-cli profile validate ./loon-jiakuan.conf
   loon-cli profile validate ./loon-simple.conf
   loon-cli profile import '{URL_HOME}' '家宽-{SHORT}.conf'
   loon-cli profile import '{URL_SIMPLE}' '简易-{SHORT}.conf'
   ```
2. **新配置里还没有订阅，正好看会不会漏。** 先告诉使用者：这几分钟上不了国外网站，请使用者退出 Claude、把两个订阅都打开（切回原来那份的时候，Loon 要重新下载它的节点）。把最后一行换成使用者原来那份的文件名，存成 `empty.sh`，放后台跑（`nohup bash empty.sh > empty.txt 2>&1 &`）；跑完先看原来那份的节点在不在，是 0 个就更新一次订阅：
   ```
   for f in '家宽-{SHORT}.conf' '简易-{SHORT}.conf'; do
     echo "== $f"; loon-cli profile switch "$f" --text; loon-cli profile wait-applied --timeout 80 --text; sleep 15
     loon-cli plugin list --text; leak=
     for i in 1 2 3; do for h in www.cloudflare.com chatgpt.com; do
       x=$(curl -s -m 15 "https://$h/cdn-cgi/trace" | grep '^loc='); echo "$h ${x:-打不开}"; leak=$leak$x
     done; done
     if [ -z "$leak" ]; then x=$(curl -s -m 15 https://claude.ai/cdn-cgi/trace | grep '^loc='); echo "claude.ai ${x:-打不开}"; fi
     curl -s -o /dev/null -m 15 -w '百度 %{http_code}\n' https://www.baidu.com
   done
   loon-cli profile switch '使用者原来那份.conf' --text
   ```

- **通过**：写法检查不报错；两份都导入、切换得过去；每份里正好两个插件，“机场一的名字”“机场二的名字”，都开着；国外的全部打不开，百度是 200。
- **不通过**：任何一个显示了 `loc=`，写在报告最前面。导入或切换被拒绝的，抄下原话，再到“配置”里用“从 URL 导入”、双击切换试一次。
- **记什么**：一个节点都没有的时候，小插件显示下载好了没有，页面上怎么写。

### M2 两个机场从头装一遍（P0；两版；C1、C2）

照使用说明的步骤走一遍，也是在验证说明写得对不对。先家宽版，再简易版；机场的链接打开以后只有大约 10 分钟，两份之间不要拖。

1. 请使用者退出 Claude，去机场网站把两个订阅都打开，**再**切换到这份新配置：它里面还没有节点，切过去以后机场的网站可能就打不开了。
2. **先加备用机场，再加主机场**：“节点 → 订阅节点”里点添加，请使用者贴链接（你停止截图），等使用者说“填好了”。两条的名字不同，也不要和已有的订阅重名。
3. 看“插件”页：两个小插件都下载好了没有。没有的，点“更新全部插件”，等半分钟。
4. **给备用机场加后缀**：“订阅节点”里选中它，点右上角第 4 个圆按钮“编辑订阅”，拉到最下面，把“Parser Plugin”从“未设置”改成**“机场二的名字”**，保存。它马上重新下载一次，节点名后面多出“·备用”。**没多出来、或者变成 0 个的**：等半分钟，点“更新订阅”再来一次。更新了几次才好，照实记：说明里写的是一次。
5. 主机场不用选。它更新成功了、却是 0 个节点的（提示 `Unable to parse valid nodes`），是机场这次发了 Clash 格式：照第 4 步给它选“机场一的名字”。
6. `loon-cli node list` 数一下：两家各多少个，后缀是不是只有一个。`loon-cli benchmark group '国外默认'` 连得上几个。

- **通过**：两家的节点都在；备用机场的个个带“·备用”，主机场的名字没变；连得上的个数，和切到机场自己的配置时差不多（做 {STEADYNO} 时一起比）。
- **记什么**：按钮的真名和位置；从选上解析插件到名字变好，用了多久、更新了几次。

### M3 每个组里有什么，从哪里出去（P0；两版；A1、A2、A5、A6、B3、B4、B5、C2）

1. 写一个脚本，对每个组运行 `loon-cli policy get '组名'`，和下载的配置文件核对：
   - 家宽版 66 个组，简易版 51 个；前五个是 Claude、OpenAI、Google AI、PayPal、国外默认。
   - 七个地区组（家宽版看“X·手动”）：先是自己地区的节点，再是“X·无可用节点”；它后面还有的话，只会是名字拿不准的（例如一个名字里写了两个地区）。**主机场整批在前，备用机场整批在后，没有混在一起**，而且你们没有拖动过。
   - “国外默认”：前面七个地区，后面是全部节点。OpenAI 六项，没有香港。Claude 五项，和 A6 一样。PayPal 只有一项。
2. **Claude 的五个地区各走一次**。家宽版：
   ```
   for r in 新加坡家宽 台湾家宽 日本家宽 美国家宽 韩国家宽; do
     loon-cli policy select Claude "$r" > /dev/null; sleep 2
     printf '%s ' "$r"; curl -s -m 20 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开
   done
   loon-cli policy select Claude 新加坡家宽 > /dev/null
   ```
   简易版把地区换成 `新加坡 台湾 日本 美国 韩国`。“国外默认”也照这样依次选七个地区，看 cloudflare 的 `loc`。都恢复成原来的。
3. **规则**：把配置文件里末尾写着 `,Claude` 的网址全部拿出来，每个运行一次 `loon-cli rule match 网址 --protocol https --port 443`，应该都是 Claude。再抽几个别的：chatgpt.com 是 OpenAI，www.paypal.com 是 PayPal，www.baidu.com 是 DIRECT。
4. **点了哪个就走哪个**：台湾里主机场、备用机场各点一个同编号的，“国外默认”选台湾，各打开一次 cloudflare 的测试网页，用 `rule explain` 看走的是不是它。PayPal 用的节点换一个，打开 `https://www.paypal.com`（不登录），再看一次。

- **通过**：第 1 步全对；五个地区依次是 SG、TW、JP、US、KR；七个地区里没有 CN；规则一个不错；点了哪个，请求记录里就是哪个；PayPal 从美国的家宽、蜂窝或星链节点出去。
- **不通过**：哪个地区不对，看它用的是哪个节点。同一个节点在机场自己的配置里 `loc` 也不对，就是名字和出口不符，不是配置的错。

### M4 点的节点挂了，在同一个地区里换（P0；两版；A1、A2、B2、B5）

1. **家宽版**：把点的节点换成一个连不上的占位，每 20 秒看一次，看多久换走、换到哪。末尾两行换成原来的选择：
   ```
   loon-cli policy select Claude 台湾家宽 > /dev/null
   loon-cli policy select '台湾家宽·手动' '台湾·无可用节点' > /dev/null
   for i in $(seq 1 18); do date +%T; curl -s -m 15 https://claude.ai/cdn-cgi/trace | grep '^loc=' || echo 打不开; sleep 20; done
   loon-cli policy select '台湾家宽·手动' '原来点的那个节点' > /dev/null
   loon-cli policy select Claude 新加坡家宽 > /dev/null
   ```
   换回来以后，再看 6 分钟，看它多久走回原来点的那个。新加坡家宽照做一遍：主机场只有一个，换到的应该是备用机场的。
2. **主机场整个没了**：先请使用者把两个订阅打开，免得启用以后要重新下载。在“订阅节点”里选中主机场，点“禁用订阅”，五个地区各看一次 `loc`，每个最多等 5 分钟。看完点“启用订阅”：节点、点过的都应该还在。
3. **两个机场都没了**：两条都禁用，照 M1 的脚本看一遍（去掉切换配置的那几行），应该全部打不开。看完都启用。
4. **简易版**：Claude 选“台湾”，“台湾”里选“台湾·无可用节点”，两分钟里每 20 秒看一次：应该一直打不开。改回来。

- **通过**：家宽版换到的都是同地区的家宽、蜂窝或星链节点，`loc` 一直没变，中间打不开几次是正常的；备用机场在那个地区没有家宽节点、或者都不通的（韩国），就一直打不开。简易版不会自己换。禁用、再启用以后，节点一个没少。
- **记什么**：换走、换回各用了多久。
- **不通过**：出现别的国家，写在报告最前面。5 分钟以后还打不开的，看“台湾家宽”这个组里谁有延迟、谁没有。

### M5 Claude 的网址有没有交给国内 DNS；拦 53 端口（P0；A3）

1. **DNS**：用一个查 DNS 泄露的网站，走和 Claude 一样的规则，看是谁替它查的地址。先关掉浏览器的“使用安全 DNS”，不然测的是浏览器。
   - 对照：无痕窗口打开 `https://www.dnsleaktest.com`，点 Standard test，记下看到的是哪几家 DNS。没写进规则的网址，多半看得到国内的（阿里、腾讯），这是使用者接受的，只用来证明这个办法看得见国内 DNS。
   - 正式：`loon-cli rule add 'DOMAIN-SUFFIX,dnsleaktest.com,Claude'`，用 `loon-cli rule match www.dnsleaktest.com --protocol https --port 443` 确认是 Claude，浏览器关掉重开，再测一次。
   - 这个网站打不开，就用 `https://bash.ws/dnsleak`，规则里也换成 `bash.ws`。只记 DNS 是哪家、哪个国家，不记 IP。做完在“规则”里删掉这一条，浏览器的设置改回去。
2. **程序自己去问别的 DNS 服务器**（只用无关的网址）：
   ```
   dig example.com | grep -E 'status|ANSWER SECTION' -A1
   for s in 9.9.9.9 114.114.114.114 223.5.5.5; do echo "== $s"; dig +time=3 +tries=1 @$s example.com | grep -E 'status|timed out|ANSWER SECTION' -A1; done
   echo '== tcp'; dig +tcp +time=3 +tries=1 @9.9.9.9 example.com | grep -E 'status|timed out|reset|ANSWER SECTION' -A1
   ```

- **通过**：正式里一个国内的 DNS 都没有；对照里也没有，就写“证据不足”。第 2 步要么和第一条答案一样（是 Loon 自己回答的），要么超时、被拒绝；请求记录里没有去外面 53 端口的 DIRECT。
- **不通过**：写在报告最前面。

### M6 按程序分流（P0；A7）

1. **小程序**：把下面存成 `claude-curl.c`，`clang claude-curl.c -o claude-curl -lcurl`，再 `cp claude-curl other-curl` 当对照。没有 clang 的（`xcode-select -p` 没有输出）不要为它装东西；使用者装过 Node.js 的，把 `node` 复制成 `claude-node`，用 `./claude-node -e "fetch('网址').then(r => console.log(r.status))"`。
   ```c
   #include <stdio.h>
   #include <curl/curl.h>
   int main(int n, char **a) {
     CURL *c = n > 1 ? curl_easy_init() : NULL;
     if (!c) return 2;
     curl_easy_setopt(c, CURLOPT_URL, a[1]);
     curl_easy_setopt(c, CURLOPT_TIMEOUT, 15L);
     return (int)curl_easy_perform(c);
   }
   ```
   两个程序各打开这几个，马上看请求记录：

   | 网址 | `claude-curl` 应该走 | `other-curl` 应该走 |
   |---|---|---|
   | `https://claude.ai/cdn-cgi/trace` | Claude | Claude |
   | `https://www.cloudflare.com/cdn-cgi/trace` | **Claude** | 国外默认 |
   | `https://github.com` | **Claude** | GitHub |
   | `https://www.baidu.com` | **Claude** | DIRECT |

2. **真的 Claude**：请使用者打开 Claude 桌面版说一句“你好”；装了 Claude Code 的，也问一句。`ps -axo comm | grep -i claude` 看程序的名字和路径（不要抄使用者的用户名），再看它们的请求命中哪条规则。`request list` 要带 `--domain`，用 `claude.ai`、`anthropic.com`、`claude.com` 各查一次。

- **通过**：`claude-curl` 四个都走 Claude；真的 Claude 程序没有一条走别的组或直连。
- **不通过**：一条都没命中的，记下 Loon 显示的程序名是什么。

### M7 IPv6（P0；A4）

1. 先看这个网络有没有 IPv6：请使用者退出 Claude，断开 Loon，运行 `curl -6 -s -m 10 'https://[2606:4700:4700::1111]/cdn-cgi/trace' | grep '^loc='`。显示 `loc=CN` 就能测；连不上，问使用者能不能连 iPhone 的个人热点再测，不能就写“没有条件”。
2. 连上 Loon，同一条命令再来 3 次，看请求记录里有没有、走的是谁。浏览器里打开 `https://browserleaks.com/webrtc`，只看有没有列出中国的公网地址，不抄地址。

- **通过**：打不开；或者 `loc` 是国外、请求记录里有这一条、走的是节点。WebRTC 那一页没有中国的公网地址。
- **不通过**：`loc=CN`，或者打开了、请求记录里却没有。

### M8 更新、重启、换配置以后还在不在（P0；两版；B8）

先把 Claude、“台湾·手动”（简易版是“台湾”）、“美国家宽·手动”（简易版是“PayPal·美国固定”）各点一个和默认不同的，`loon-cli node list` 数一次，写一个脚本把每个组选了谁记下来。下面每做一件，就对一次。

1. 点“更新全部插件”；机场的链接**开着**的时候，两条订阅各更新一次。
2. 机场的链接**关着**的时候（打开过 10 分钟以后），两条订阅各更新一次：会报失败，节点应该一个不少，后缀也在。
3. 退出 Loon 再打开；**重启一次电脑**（问使用者什么时候方便）。
4. **链接关着，在家宽版和简易版之间切过去、切回来**（切到简易版的时候，顺便做 M9 第 3 步）：两份里都有这两个机场，节点应该还在。变成 0 个的：请使用者打开订阅，更新一次，写下“两份之间切换也会丢”。
5. **以后我们出了新版，在 Mac 上怎么换**（要写给使用者照着点；没有“不通过”）：把“家宽-{SHORT}.conf”复制一份留着；在没用着的“机场一的名字”的参数里填一个“测”字；再用第 3 节家宽版的地址走一遍界面上的“从 URL 导入”，抄下它问什么。iPhone 上有“替换并保留节点和证书”，Mac 上有没有一样的？有就选它，看订阅、小插件、“测”字、备用机场的“Parser Plugin”、点过的，哪些还在。没有的话，写清楚换新版要重新做哪几步。看完把“测”删掉。

- **通过**：每次都是节点一个没少，点过的没变，后缀在。变了的，写清楚是哪一步之后。节点变成 0 的，写在报告最前面。

### M9 国内网站和 App；机场哪天发来 Clash 格式（P1；B1、C1）

1. 请使用者各用 1 分钟：微信、网易云或 QQ 音乐、哔哩哔哩、淘宝、公司用的软件；家里有打印机、NAS、投屏的，试一个。你不看内容，只问哪个打不开、变慢。`curl -s -o /dev/null -w '%{time_connect} %{time_total}\n' https://www.baidu.com` 用我们的配置和机场自己的配置各 10 次，比一比。
2. **装上以后要是什么网页都打不开**，第一个怀疑拦 53 端口那一条：在副本里删掉 `DEST-PORT,53,REJECT` 再试，好了就写在报告最前面。
3. **Clash 格式**：把下面存成 `sample.yaml`，在这个文件夹里运行 `python3 -m http.server 8011 --bind 127.0.0.1`。在简易版里添加一条叫“样本”的订阅，地址写 `http://127.0.0.1:8011/sample.yaml`（取不到就把两处的 127.0.0.1 换成这台 Mac 的局域网地址），“Parser Plugin”选“机场二的名字”，更新。
   ```
   proxies:
     - {name: 样本 97, type: ss, server: sample.invalid, port: 443, cipher: aes-128-gcm, password: sample}
     - {name: 样本 98, type: trojan, server: sample.invalid, port: 443, password: sample, sni: sample.invalid}
     - name: 样本 99
       type: anytls
       server: sample.invalid
       port: 443
       password: sample
   ```

- **通过**：国内的都正常，和机场自己的配置差不多快；样本三个都在，名字后面都有“·备用”（它们是编的，连不上是对的）。做完删掉“样本”这条订阅，停掉那个小服务。
- 样本是 0 个的：等半分钟再更新一次；还是 0 个，抄下 Loon 的提示。做这件事的是 `generator/backup_parser.js` 里的 `fromClash`。

### M10 断开、重连、睡眠的那几秒（P1；先问使用者，做之前退出 Claude；A1）

App 没开、崩溃、断开重连的那几秒，流量会直接走运营商，配置管不了，要量出来多长。写一个脚本，每秒打开一次 cloudflare 的测试网页（**不要用 claude.ai 的**），记时间和 `loc`，放后台跑着，然后依次做，每样之间隔一分钟：关掉 Wi-Fi 再打开；合上盖子 10 分钟再打开；`loon-cli vpn stop` 再 `vpn start`；退出 Loon 再打开。

这一项没有“不通过”，但它决定要怎么提醒使用者，请量准：每样有几秒是 `loc=CN`，几秒打不开。

{{断不断}}

换到机场自己的配置以后，先数一次连得上的节点（`loon-cli benchmark group` 加那里放着全部节点的组），和 M2 里主机场的个数比，应该差不多（C1）。这两小时里要换三次配置，**每次换以前都先把两个订阅打开**，换好以后先看节点在不在。

### M12 就用这份过一天（P2；只记录）

请使用者留着这份家宽版（两个机场都开着）正常用。隔几个小时记一次 Loon 占的内存（`ps -axo rss,comm | grep -i loon`），有没有自己断开过；使用者愿意的话，打一次 Telegram 语音，看走了哪个组。

**收尾**：恢复原来的选择和开关（使用者愿意继续用新的，就留着新的）。要切回原来的配置的，先把两个订阅打开，切回去以后看一眼节点在不在。`家宽-{SHORT}.conf`、`简易-{SHORT}.conf`、复制的那几份、临时加的规则和“样本”，列给使用者看过再删。请使用者关掉“更多 → Loon CLI”里为测试打开的五个开关。

{{修复}}

{{绝对不要}}

{{交回}}
