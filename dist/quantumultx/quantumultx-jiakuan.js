// 圈叉家宽版自动换节点（quantumultx-jiakuan.conf 的 [task_local] 定时跑它）。
// 统一源版本 2026.12.28-2；由统一源生成，请勿手工修改。
// 你点的节点挂了：在同一个组里按 普通 → 家宽 → 蜂窝 → 星链 换成第一个能用的；你点的恢复了再换回来；整个地区都挂了就不动，还是连不上。
// PayPal 例外：只在你没点过的时候挑好一个，以后挂了也不换，等它恢复或者你自己点别的。
// 只改下面这几个组的选择，只在这个组自己的节点里换：不换地区、不直连。名字说不清落地的节点不用，只有你自己点了才用。
// 用的都是圈叉自己给脚本的功能，看得到节点的名字，看不到服务器和密码；除了试一下手机有没有网，不联系任何人。
const GROUPS = {"PayPal": "美国", "新加坡家宽": "新加坡", "台湾家宽": "台湾", "日本家宽": "日本", "美国家宽": "美国", "韩国家宽": "韩国", "香港": "香港", "台湾": "台湾", "日本": "日本", "新加坡": "新加坡", "韩国": "韩国", "美国": "美国", "其他地区": "其他地区"}; // 组: 它的地区
const TIERS = [["家宽", "家寬", "住宅"], ["蜂窝", "蜂窩"], ["星链", "星鏈"]]; // 家宽、蜂窝、星链；一个词都没有的是普通
const ONLINE = "http://connectivitycheck.platform.hicloud.com/generate_204";
// 名字只指向这个地区的节点
const SURE = {
  "香港": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?:[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?:🇭🇰)(?![🇦-🇿])|(?:香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))[\\s_·・.\\x2F—–-]*(?:(?:住宅|家[宽寬]|星[鏈链]|蜂[窝窩]|(?<![A-Za-z])(?:bgp|i(?:epl|plc))(?![A-Za-z]))[\\s_·・.\\x2F—–-]*)?[0-9])(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D]))|(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇭🇰|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|东京|南[韓韩]|台[北湾灣]|圣何塞|坡[县縣]|大阪|新加坡|日本|星加坡|東京|洛杉[矶磯]|狮城|獅城|硅谷|紐約|纽约|美[东国國東西]|聖何塞|臺[北灣]|西雅[图圖]|达拉斯|達拉斯|韓國|韩国|首[尔爾]|한국|(?<![A-Za-z])(?:j(?:apan|p(?:n)?)|k(?:r|or)|los[\\s_-]?angeles|osaka|s(?:an[\\s_-]?jose|e(?:attle|oul)|g(?:p)?|ingapore)|t(?:ai(?:pei|wan)|okyo|w(?:n)?)|u(?:nited[\\s_-]?states|s(?:a)?))(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:九[龍龙]|将军澳|將軍澳|新界|柴[湾灣]|沙田|港[台新臺]|荃[湾灣]|葵涌|觀塘|观塘|香港|(?<![香空])港(?![日韩韓美台臺新坡德英法欧歐])|(?<![A-Za-z])(?:cmhk|h(?:gc|k(?:[gt]|bn)?|ong[\\s_-]?kong)|kowloon|pccw|wtt)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D]))).*$",
  "台湾": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇹🇼|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|南[韓韩]|坡[县縣]|新加坡|日本|星加坡|狮城|獅城|美[东国國東西]|韓國|韩国|한국|(?<![A-Za-z])(?:j(?:apan|p(?:n)?)|k(?:r|or)|s(?:g(?:p)?|ingapore)|u(?:nited[\\s_-]?states|s(?:a)?))(?![A-Za-z])|(?:🇭🇰|香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:(?:🇹🇼)[\\s_·・.\\x2F—–-]*)?(?:台[湾灣]|臺灣|[沪滬深广廣厦廈闽閩]台|(?<![A-Za-z])t(?:aiwan|w(?:n)?)(?![A-Za-z]))))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:🇹🇼|中(?:华电信|華電信)|台[北南湾灣]|嘉[义義]|基隆|彰化|新[北竹]|桃[园園]|臺[北南灣]|高雄|[沪滬深广廣厦廈闽閩]台|台中(?![转轉继繼])|臺中(?![转轉继繼])|(?<![A-Za-z])(?:ch(?:anghua|iayi)|h(?:inet|sinchu)|k(?:aohsiung|eelung)|seednet|t(?:a(?:i(?:chung|nan|pei|wan)|oyuan)|pe|w(?:n)?))(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])).*$",
  "日本": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇯🇵|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|南[韓韩]|台[湾灣]|坡[县縣]|新加坡|星加坡|狮城|獅城|美[东国國東西]|臺灣|韓國|韩国|한국|(?<![A-Za-z])(?:k(?:r|or)|s(?:g(?:p)?|ingapore)|t(?:aiwan|w(?:n)?)|u(?:nited[\\s_-]?states|s(?:a)?))(?![A-Za-z])|(?:🇭🇰|香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:(?:🇯🇵)[\\s_·・.\\x2F—–-]*)?(?:日本|[沪滬深广廣莞杭苏蘇厦廈泉川京港]日|(?<![A-Za-z])j(?:apan|p(?:n)?)(?![A-Za-z]))))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:🇯🇵|东京|京都|仙台|冲绳|千[叶葉]|名古屋|埼玉|大阪|川崎|广岛|廣島|日本|札幌|東京|横[浜滨]|橫濱|沖繩|神[戶户]|福[冈岡]|[沪滬深广廣莞杭苏蘇厦廈泉川京港]日|(?<![A-Za-z])(?:chiba|fukuoka|h(?:iroshima|nd)|j(?:apan|p(?:n)?)|k(?:awasaki|ix|obe|yoto)|n(?:agoya|rt)|o(?:kinawa|sa(?:ka)?)|s(?:a(?:itama|pporo)|endai)|t(?:okyo|yo)|yokohama)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])).*$",
  "新加坡": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇸🇬|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|南[韓韩]|台[湾灣]|日本|美[东国國東西]|臺灣|韓國|韩国|한국|(?<![A-Za-z])(?:j(?:apan|p(?:n)?)|k(?:r|or)|t(?:aiwan|w(?:n)?)|u(?:nited[\\s_-]?states|s(?:a)?))(?![A-Za-z])|(?:🇭🇰|香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:(?:🇸🇬)[\\s_·・.\\x2F—–-]*)?(?:坡[县縣]|新加坡|星加坡|狮城|獅城|[沪滬深广廣]新|港坡|(?<![A-Za-z])s(?:g(?:p)?|ingapore)(?![A-Za-z]))))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:🇸🇬|坡[县縣]|新加坡|星加坡|狮城|獅城|[沪滬深广廣]新|港坡|(?<![A-Za-z])s(?:g(?:p)?|in(?:gapore)?)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])).*$",
  "韩国": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇰🇷|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|台[湾灣]|坡[县縣]|新加坡|日本|星加坡|狮城|獅城|美[东国國東西]|臺灣|(?<![A-Za-z])(?:j(?:apan|p(?:n)?)|s(?:g(?:p)?|ingapore)|t(?:aiwan|w(?:n)?)|u(?:nited[\\s_-]?states|s(?:a)?))(?![A-Za-z])|(?:🇭🇰|香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:(?:🇰🇷)[\\s_·・.\\x2F—–-]*)?(?:南[韓韩]|韓國|韩国|한국|[沪深广港]韩|[滬深廣港]韓|(?<![A-Za-z])k(?:r|or)(?![A-Za-z]))))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:🇰🇷|仁川|南[韓韩]|春川|釜山|韓國|韩国|首[尔爾]|서울|한국|[沪深广港]韩|[滬深廣港]韓|(?<!north[\\s_-])(?<![A-Za-z])korea|(?<![A-Za-z])(?:busan|chuncheon|i(?:cn|ncheon)|k(?:r|or)|seoul)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])).*$",
  "美国": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?!.*回[国國])(?![^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇺🇲|🇺🇸|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|南[韓韩]|台[湾灣]|坡[县縣]|新加坡|日本|星加坡|狮城|獅城|臺灣|韓國|韩国|한국|(?<![A-Za-z])(?:j(?:apan|p(?:n)?)|k(?:r|or)|s(?:g(?:p)?|ingapore)|t(?:aiwan|w(?:n)?))(?![A-Za-z])|(?:🇭🇰|香港|(?<![A-Za-z])h(?:k(?:g)?|ong[\\s_-]?kong)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:(?:🇺🇲|🇺🇸)[\\s_·・.\\x2F—–-]*)?(?:美[东国國東西]|[沪滬深广廣港]美|(?<![A-Za-z])u(?:nited[\\s_-]?states|s(?:a)?)(?![A-Za-z]))))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])))[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:🇺🇲|🇺🇸|三藩市|丹佛|亚特兰大|亞特蘭大|休斯[敦頓顿]|佛(?:利蒙|罗里达)|俄(?:亥俄|勒[冈岡])|凤凰城|加(?:州|利福尼亚)|华盛顿|圣(?:何塞|克拉拉|荷西)|堪(?:萨斯|薩斯)|夏威夷|弗(?:吉尼[亚亞]|里蒙特)|德(?:州|克萨斯)|拉斯(?:維加斯|维加斯)|新(?:泽西|澤西)|旧金山|檀香山|水牛城|波(?:士[頓顿]|特[兰蘭])|洛杉[矶磯]|盐湖城|矽谷|硅谷|紐約|纽约|美[东国國東西]|聖(?:何塞|克拉拉|荷西)|舊金山|芝加哥|華盛頓|西雅[图圖]|費(?:城|利蒙)|费(?:城|利蒙)|达拉斯|迈阿密|達拉斯|邁阿密|阿什本|鳳凰城|鹽湖城|[沪滬深广廣港]美|(?<!(?:th|in|al)[\\s_-])(?<![A-Za-z])america|(?<![A-Za-z])(?:a(?:shburn|tlanta)|b(?:oston|uffalo)|c(?:alifornia|hicago)|d(?:allas|enver|fw)|f(?:lorida|remont)|h(?:awaii|o(?:nolulu|uston))|jfk|kansas[\\s_-]?city|l(?:a(?:x|s[\\s_-]?vegas)|os[\\s_-]?angeles)|miami|n(?:ew[\\s_-]?(?:jersey|york)|yc)|o(?:hio|regon)|p(?:hoenix|ortland)|s(?:a(?:lt[\\s_-]?lake|n(?:ta[\\s_-]?clara|[\\s_-]?(?:francisco|jose)))|eattle|fo|ilicon[\\s_-]?valley|jc)|texas|u(?:nited[\\s_-]?states|s(?:a)?)|virginia|washington)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D])).*$",
  "其他地区": "^(?![^0-9|｜丨]*[余单告單址掉服期用站箱組網组网置群联聯道量閱阅頁页餐餘]\\s*[:：])(?:(?![^解]*(?:🇭🇰|🇯🇵|🇰🇷|🇸🇬|🇹🇼|🇺🇲|🇺🇸|三藩市|东京|中(?:华电信|華電信)|丹佛|九[龍龙]|亚特兰大|亞特蘭大|京都|仁川|仙台|休斯[敦頓顿]|佛(?:利蒙|罗里达)|俄(?:亥俄|勒[冈岡])|冲绳|凤凰城|加(?:州|利福尼亚)|千[叶葉]|华盛顿|南[韓韩]|台[北南湾灣]|名古屋|嘉[义義]|圣(?:何塞|克拉拉|荷西)|坡[县縣]|基隆|埼玉|堪(?:萨斯|薩斯)|夏威夷|大阪|将军澳|將軍澳|川崎|广岛|廣島|弗(?:吉尼[亚亞]|里蒙特)|彰化|德(?:州|克萨斯)|拉斯(?:維加斯|维加斯)|新(?:[北界竹]|加坡|泽西|澤西)|日本|旧金山|星加坡|春川|札幌|東京|柴[湾灣]|桃[园園]|横[浜滨]|橫濱|檀香山|水牛城|沖繩|沙田|波(?:士[頓顿]|特[兰蘭])|洛杉[矶磯]|港[台新臺]|狮城|獅城|盐湖城|矽谷|硅谷|神[戶户]|福[冈岡]|紐約|纽约|美[东国國東西]|聖(?:何塞|克拉拉|荷西)|臺[北南灣]|舊金山|芝加哥|荃[湾灣]|華盛頓|葵涌|西雅[图圖]|觀塘|观塘|費(?:城|利蒙)|费(?:城|利蒙)|达拉斯|迈阿密|達拉斯|邁阿密|釜山|阿什本|韓國|韩国|首[尔爾]|香港|高雄|鳳凰城|鹽湖城|서울|한국|(?<![香空])港(?![日韩韓美台臺新坡德英法欧歐])|[沪滬深广廣莞杭苏蘇厦廈泉川京港]日|[沪深广港]韩|[滬深廣港]韓|(?<!north[\\s_-])(?<![A-Za-z])korea|[沪滬深广廣厦廈闽閩]台|台中(?![转轉继繼])|臺中(?![转轉继繼])|[沪滬深广廣]新|港坡|[沪滬深广廣港]美|(?<!(?:th|in|al)[\\s_-])(?<![A-Za-z])america|(?<![A-Za-z])(?:a(?:shburn|tlanta)|b(?:oston|u(?:ffalo|san))|c(?:alifornia|h(?:anghua|i(?:ayi|ba|cago)|uncheon)|mhk)|d(?:allas|enver|fw)|f(?:lorida|remont|ukuoka)|h(?:awaii|gc|i(?:net|roshima)|k(?:[gt]|bn)?|nd|o(?:n(?:g[\\s_-]?kong|olulu)|uston)|sinchu)|i(?:cn|ncheon)|j(?:apan|fk|p(?:n)?)|k(?:r|a(?:nsas[\\s_-]?city|ohsiung|wasaki)|eelung|ix|o(?:r|be|wloon)|yoto)|l(?:a(?:x|s[\\s_-]?vegas)|os[\\s_-]?angeles)|miami|n(?:agoya|ew[\\s_-]?(?:jersey|york)|rt|yc)|o(?:hio|kinawa|regon|sa(?:ka)?)|p(?:ccw|hoenix|ortland)|s(?:a(?:itama|lt[\\s_-]?lake|n(?:ta[\\s_-]?clara|[\\s_-]?(?:francisco|jose))|pporo)|e(?:attle|ednet|ndai|oul)|fo|g(?:p)?|i(?:licon[\\s_-]?valley|n(?:gapore)?)|jc)|t(?:a(?:i(?:chung|nan|pei|wan)|oyuan)|exas|okyo|pe|w(?:n)?|yo)|u(?:nited[\\s_-]?states|s(?:a)?)|virginia|w(?:ashington|tt)|yokohama)(?![A-Za-z])))(?!.*(?:QQ群|TG群|交流群|公告|到期|剩[余餘]|发布页|套餐|官[網网]|客服|工[单單]|已用|总流量|电报群|發布頁|網[址站]|總流量|网[址站]|群[組组]|訂閱|订阅|过(?:期|滤掉)|過(?:期|濾掉)|邮箱|郵箱|重置|防失[联聯]|電報群|頻道|频道|(?<![A-Za-z])expire|(?<![A-Za-z])traffic|(?<![A-Za-z])remaining|(?<![A-Za-z])reset))|[^解]*(?<![经經])(?<![^A-Za-z]via[\\s_-])(?<!^via[\\s_-])(?:(?<![🇦-🇿])(?:[🇦-🇿][🇦-🇿])*(?!🇭🇰|🇯🇵|🇰🇷|🇸🇬|🇹🇼|🇺🇲|🇺🇸|🇨🇳|🇪🇺|🇺🇳)[🇦-🇿][🇦-🇿](?![🇦-🇿])|俄(?:罗斯|羅斯)|加拿大|印[尼度]|回[国國]|土耳其|巴西|德[国國]|意大利|法[国國]|泰[国國]|澳(?:[洲門门]|大利[亚亞])|瑞士|英[国國]|荷[兰蘭]|菲律[宾賓]|西班牙|越南|阿根廷|馬來西亞|马来西亚|(?<!香)港[德英法欧歐]|(?<![A-Za-z])(?:australia|canada|france|germany|ind(?:ia|onesia)|ma(?:cau|laysia)|netherlands|philippines|russia|t(?:hailand|urkey)|uk|vietnam)(?![A-Za-z]))(?![\\s_·・.\\x2F—–-]*(?:[轉转]|relay|transit|中[繼继轉转]|入口|解|unlock|[>→⇒➔➜➡⟶\\x3D]))).*$",
};
const HOLDER = "·无可用节点"; // 占位节点的名字都这样结尾：连不上的，不算节点
const KEY = "jiakuan-switch"; // 记在这台设备上：哪几个组是小脚本换的，换之前你点的是哪个
const isNode = (name) => !name.endsWith(HOLDER);
// 0 普通，1 家宽，2 蜂窝，3 星链；几档的词都有的，算后面那档
const tier = (name) => TIERS.reduce((at, words, i) => (words.some((x) => name.includes(x)) ? i + 1 : at), 0);

run().catch((e) => console.log("这次没有测：" + (e.message || e.error))).then(() => $done());

async function run() {
  // 手机自己没有网的时候，节点全都测不通：先不走节点连一次，连不上就等下一次
  await $task.fetch({ url: ONLINE, opts: { policy: "direct" } });
  const state = await ask("get_policy_state"); // { 组名: [组名, 它选的, 它选的又选的……] }
  const groups = await ask("get_customized_policy", Object.keys(GROUPS));
  const used = Object.values(state).flatMap((chain) => chain.slice(1));
  const saved = JSON.parse($prefs.valueForKey(KEY) || "{}");
  for (const group in GROUPS) {
    const now = (state[group] || [])[1] || HOLDER;
    // 没有别的组用到的组不测（省电；PayPal 也这样，它用的节点挂了就不换）；还停在占位上的（刚导入、没点过）先挑好一个
    if (!groups[group] || (isNode(now) && !used.includes(group))) continue;
    try {
      saved[group] = await keep(group, now, groups[group].candidates, saved[group]);
    } catch (e) {
      console.log(e.message);
    }
  }
  $prefs.setValueForKey(JSON.stringify(saved), KEY);
}

// 一个组：你点的那个能用就用它；它和现在用的都连着两次测不通，才在这个组里换；一个能用的都没有就不动，还是连不上
async function keep(group, now, candidates, last) {
  const yours = last && last.now === now ? last.yours : now; // 和上次换成的不一样：你自己又点过了
  const region = new RegExp(SURE[GROUPS[group]], "iu");
  const nodes = candidates.filter(isNode);
  const first = [yours, now].filter((x) => nodes.includes(x));
  const rest = nodes.filter((x) => region.test(x)).sort((a, b) => tier(a) - tier(b));
  const good = (await firstAlive(first)) || (await firstAlive([...first, ...rest]));
  if (!good) console.log(`${group}：没有换，这个组的 ${nodes.length} 个节点一个都不通`);
  if (good && good !== now) {
    await ask("set_policy_state", { [group]: good });
    console.log(`${group}：${now} → ${good}`);
  }
  return (good || now) === yours ? undefined : { yours, now: good || now };
}

// 照先后一次测十个，返回第一个能用的
async function firstAlive(names) {
  const all = [...new Set(names)];
  for (let i = 0; i < all.length; i += 10) {
    const some = all.slice(i, i + 10);
    const ms = await ask("url_latency_benchmark", some); // { 节点: [连上的毫秒, 打开测试网页的毫秒] }，-1 是不通
    const good = some.find((x) => ms[x] && ms[x][1] > 0);
    if (good) return good;
  }
}

async function ask(action, content) {
  const { ret, error } = await $configuration.sendMessage({ action, content });
  if (error) throw new Error(`${action}：${error}`);
  return ret;
}
