// 接住 Stash 来取备用机场的两个假地址：下载你填的订阅，每个节点名后面加上你填的名字，只把节点交回去（订阅里的规则、策略组用不上）；
// 地址里带 domains 的那个，交回这些节点的域名：它们问你填的 DNS，不问主机场的（主机场的可能只认自己的节点）
const { url, name, dns } = JSON.parse($argument);
const link = url.trim();
const agent = Object.keys($request.headers).find((key) => key.toLowerCase() === "user-agent");
const wantsDomains = $request.url.includes("domains");

// 机场的链接平时关着，只在网站上打开的那几分钟下得来：下载成功的在这台设备上留一份（used），下不来时用它；换了链接就不用。
// 域名直接从留着的那份里取，不多下载一次：这样它一小时跟上一次，机场换了入口的域名、你换了备用机场，都不用等一天
const { used, refused = 0, at = 0, seen = 0 } = stored();
// 拿不到的，Stash 每分钟再来取一次，规则集、节点都是（2026-12-27，iPhone 的日志），不能每次都去敲机场的门。机场答了、却没给节点的（refused 是连着几次）：
// 取域名时不再去问；取节点连着十次都不行，改成六小时去问一次（at 是上次去问的时间）。
// 你自己点“更新”的照样去问：离上一次来取（seen）不到半分钟又来的，就是你点的，Stash 自己要隔一分钟
const now = Date.now();
const resting = refused >= 10 && now - at < 6 * 3600e3 && now - seen > 30e3;
if (wantsDomains ? used || refused : resting) {
  if (!wantsDomains) save({ ...stored(), seen: now });
  reply(used);
} else ask(["", "DIRECT"]); // 先照分流走；主机场的节点都不通、机场不让从国外下载的，再直连试一次

function ask([route, ...others], answered) {
  const headers = { "User-Agent": agent ? $request.headers[agent] : "Stash", ...(route && { "X-Stash-Selected-Proxy": route }) };
  $httpClient.get({ url: link, timeout: 10, headers }, (error, response, data) => {
    const failed = error || response.status !== 200;
    const fresh = failed ? "" : String(data).replace(/^\uFEFF/, ""); // 有的文件开头带一个看不见的记号（BOM）
    if (renameNodes(fresh, "")) return reply(keep(fresh));
    console.log("备用机场没有更新" + (route ? "（直连）" : "") + "：" + (error ? "没连上" : failed ? "HTTP " + response.status + whoSaid(response.headers, data) : "不是 Clash 格式的订阅"));
    if (others.length) return ask(others, !error);
    const has = stored(); // 节点和域名是一起来取的：这一个没下来，另一个可能刚存好一份，用它，别把它盖掉
    if (has.used) return reply(has.used);
    if (answered || !error) save({ ...has, refused: refused + 1, ...(!wantsDomains && { at: Date.now(), seen: Date.now() }) }); // 两条路都没连上的不算
    if (wantsDomains || !failed) return reply();
    // 有的机场拒绝小脚本，不拒绝 Stash 自己（2026-12-27，iPhone）：回一句“搬到那里了”，让它自己去下载你填的链接。节点照样有，只是名字后面没有后缀
    console.log("改由 Stash 自己下载：备用机场的节点名不加后缀");
    $done({ response: { status: 302, headers: { Location: link }, body: "" } });
  });
}

// 谁拒绝的：挡在机场前面的网站防护，还是机场自己。网址、地址、长串的密钥都换掉，日志里不带出链接
function whoSaid(headers, data) {
  const words = String(data).replace(/<(script|style)[^]*?<\/\1>|<[^>]*>/gi, " ").replace(/\S*[\w-]\.[\w-]\S*|[\da-f]*:[\da-f]*:[\da-f:]*|[\w-]{16,}/gi, "…").replace(/\s+/g, " ").trim();
  const all = [headers.server, headers["cf-mitigated"], words.slice(0, 60)].filter(Boolean);
  return all.length ? "：" + all.join(" / ") : "";
}

function keep(text) {
  const used = ["proxies", "hosts", "dns"].map((key) => section(text, key)).join("\n"); // 只留用得到的三段
  save({ link, used });
  return used;
}

// 存在这台设备上的那份；换了链接的，等于没有
function stored() {
  const last = JSON.parse($persistentStore.read("backup-airport") || "{}");
  return last.link === link ? last : { link };
}

function save(what) {
  try {
    $persistentStore.write(JSON.stringify(what), "backup-airport");
  } catch (e) {
    console.log("备用机场的节点没存下来：" + e); // 这次下载的照用
  }
}

// 从来没下载成功过，就回一个读不出节点的错误，不回空的节点表：空的远程代理集会被当作直连
function reply(text = "") {
  const nodes = section(renameNodes(text, "·" + name.trim()), "proxies");
  const answer = wantsDomains ? domains : useHosts;
  $done({ response: {
    status: nodes ? 200 : 502,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: nodes ? answer(nodes, hostsIn(section(text, "hosts")), section(text, "dns")) : "failed",
  } });
}

// 把机场自己的 hosts 用上（swapServers）。别名要去问机场自己的 DNS：你还没填的先不换。
// 填的不对（没填、机场换了 DNS、你换了备用机场）就发一条通知说该填什么，一天一次，填对就不发了
function useHosts(nodes, hosts, theirDns) {
  const usual = "223.5.5.5"; // 参数的默认值：普通的国内 DNS
  const host = (server) => server.trim().replace(/^\w+:\/\//, "").split(/[/:#]/)[0]; // 同一台有几种写法：只写地址的、写成网址的
  let right = host(dns) === usual || theirDns.includes(dns.trim()) ? dns.trim() : usual; // 该填什么：填的这个在它的配置里没有，就是上一个备用机场的
  const used = swapServers(nodes, (name) => {
    const to = hosts[name];
    const own = to && isDomain(to) ? serversFor(theirDns, to) : []; // 换成的是地址就不用查
    if (!own.length || own.some((x) => host(x) === host(dns))) return to; // 机场写了几个的，填的是其中一个就行
    right = own[0];
    return dns.trim() === usual ? "" : to;
  });
  if (right !== dns.trim()) {
    $notification.post("备用机场的 DNS 要改一下", "", "不改的话有些节点连不上。把这份覆写的参数“备用机场的 DNS”改成下面的地址，再更新一次备用机场的节点：" + right);
  }
  return used;
}

// 节点的域名连同它们的别名：节点上换没换成别名，都问你填的那个 DNS
function domains(nodes, hosts) {
  const names = [...nodes.matchAll(/(?:^|[\s{,])(["']?)server\1\s*:\s*(["']?)([\w.-]+)\2/gim)].map((x) => x[3].toLowerCase());
  const found = names.flatMap((x) => [x, hosts[x] || ""]).filter(isDomain);
  return [...new Set(found)].join("\n") || "none.invalid"; // 节点全写地址的，没有域名要查
}

function isDomain(x) {
  return /[a-z]/.test(x) && !x.includes(":");
}
