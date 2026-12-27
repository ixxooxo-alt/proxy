// 接住 Stash 来取备用机场的两个假地址：下载你填的订阅，每个节点名后面加上你填的名字，只把节点交回去（订阅里的规则、策略组用不上）；
// 地址里带 domains 的那个，交回这些节点的域名：它们问你填的 DNS，不问主机场的（主机场的可能只认自己的节点）
const { url, name, dns } = JSON.parse($argument);
const link = url.trim();
const agent = Object.keys($request.headers).find((key) => key.toLowerCase() === "user-agent");
const wantsDomains = $request.url.includes("domains");

// 机场的链接平时关着，只在网站上打开的那几分钟下得来：下载成功的在这台设备上留一份，下不来时用它；换了链接就不用。
// 域名直接从留着的那份里取，不多下载一次：这样它一小时跟上一次，机场换了入口的域名、你换了备用机场，都不用等一天
const last = JSON.parse($persistentStore.read("backup-airport") || "{}");
const kept = last.link === link ? last.used : "";
if (wantsDomains && kept) reply(kept);
else download(ways());

// 有的机场只认几种下载身份，有的不让从国外下载：先照原样，再换身份，再直连，哪样成了用哪样（2026-12-27 iPhone：原样是 403，Stash 自己下载却成功）
function ways() {
  const own = agent ? $request.headers[agent] : "Stash";
  const version = typeof $environment === "object" && $environment["stash-version"] || "5.1.1";
  const agents = [...new Set([own, "Stash/" + version + " Clash/1.11.0", "Stash/" + version, "clash.meta", "ClashforWindows/0.20.39"])];
  return [...agents.map((x) => [x, ""]), ...agents.map((x) => [x, "DIRECT"])];
}

function download(left) {
  const [who, policy] = left[0];
  const headers = { "User-Agent": who };
  if (policy) headers["X-Stash-Selected-Proxy"] = encodeURIComponent(policy);
  $httpClient.get({ url: link, timeout: 8, headers }, (error, response, data) => {
    const fresh = error || response.status !== 200 ? "" : String(data).replace(/^\uFEFF/, ""); // 有的文件开头带一个看不见的记号（BOM）
    const how = "（身份 " + who + "，" + (policy ? "直连" : "照分流") + "）";
    if (renameNodes(fresh, "")) {
      console.log("备用机场下载成功" + how);
      return reply(keep(fresh));
    }
    console.log("备用机场没有更新：" + (error ? "没连上" : "HTTP " + response.status + (response.status === 200 ? "，不是 Clash 格式的订阅" : "") + whoSaid(response.headers, data)) + how + (left.length > 1 ? "" : kept ? "。用上次下载的" : ""));
    if (left.length > 1) return download(left.slice(1));
    reply(kept);
  });
}

// 被拒绝时写明是谁拒的：前面挡着的网站防护（例如 Cloudflare），还是机场自己。网址、域名、长串的密钥都换掉，免得日志里带出链接
function whoSaid(headers, data) {
  const head = Object.fromEntries(Object.entries(headers || {}).map(([key, value]) => [key.toLowerCase(), value]));
  const words = String(data || "").replace(/<(script|style)[\s\S]*?<\/\1>/gi, " ").replace(/<[^>]*>/g, " ")
    .replace(/\w+:\/\/\S+/g, "（网址）").replace(/[\w-]+(?:\.[\w-]+)+\S*/g, "（网址）").replace(/[\w-]{16,}/g, "（略）").replace(/\s+/g, " ").trim();
  return "，回的是 " + ([head.server, head["cf-mitigated"], head["content-type"], words.slice(0, 80)].filter(Boolean).join(" / ") || "空的");
}

function keep(text) {
  const used = ["proxies", "hosts", "dns"].map((key) => section(text, key)).join("\n"); // 只留用得到的三段
  try {
    $persistentStore.write(JSON.stringify({ link, used }), "backup-airport");
  } catch (e) {
    console.log("备用机场的节点没存下来：" + e); // 这次下载的照用
  }
  return used;
}

// 从来没下载成功过，就回一个读不出节点的错误，不回空的节点表：空的远程代理集会被当作直连
function reply(text) {
  const nodes = section(renameNodes(text, "·" + name.trim()), "proxies");
  const answer = wantsDomains ? domains : useHosts;
  $done({ response: {
    status: nodes ? 200 : 502,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: nodes ? answer(nodes, hostsIn(section(text, "hosts")), section(text, "dns")) : "failed",
  } });
}

// Stash 从这份订阅里只读节点，读不到它的 hosts：给节点的域名写了别名（或地址）的，在这里换上，握手用的名字补成原来的。
// 别名要去问机场自己的 DNS：你还没填的先不换。填的不对（没填、机场换了 DNS、你换了备用机场）就发一条通知说该填什么，一天一次，填对就不发了
function useHosts(nodes, hosts, theirDns) {
  const usual = "223.5.5.5"; // 参数的默认值：普通的国内 DNS
  const host = (server) => server.trim().replace(/^\w+:\/\//, "").split(/[/:#]/)[0]; // 同一台有几种写法：只写地址的、写成网址的
  const edge = "\n" + (/\n([ \t]*-)\s/.exec(nodes) || [])[1]; // 每个节点开头的那个“-”
  let right = host(dns) === usual || theirDns.includes(dns.trim()) ? dns.trim() : usual; // 该填什么：填的这个在它的配置里没有，就是上一个备用机场的
  const used = nodes.split(edge).map((node) => node.replace(/([\s{,])(["']?)server\2\s*:\s*(["']?)([\w.-]+)\3/, (all, lead, _, quote, from, at) => {
    const to = hosts[from.toLowerCase()];
    if (!to) return all;
    const own = isDomain(to) ? serversFor(theirDns, to) : []; // 换成的是地址就不用查
    if (own.length && !own.some((x) => host(x) === host(dns))) { // 机场写了几个的，填的是其中一个就行
      right = own[0];
      if (dns.trim() === usual) return all;
    }
    const start = node.lastIndexOf("\n", at) + 1;
    const line = node.slice(start, at + 1);
    const next = line.includes("{") ? ", " : "\n" + " ".repeat(line.length + (start ? 0 : edge.length - 1));
    const pair = (key, value) => key + ': "' + value + '"';
    const sni = /[\s{,]["']?(?:sni|servername)["']?\s*:/.test(node) ? [] : [pair("sni", from), pair("servername", from)];
    return lead + [pair("server", to), ...sni].join(next);
  })).join(edge);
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

// 每个节点的名字后面加上 suffix，别的一个字都不动；一个节点都没有时交回空的
function renameNodes(text, suffix) {
  const inQuotes = (x) => JSON.stringify(x).slice(1, -1);
  let inside = false; // 在 proxies: 这一段里
  let edge; // 每个节点开头那个“-”前面的空格
  let waiting = false; // 这个节点的名字还没改
  const lines = text.split(/\r?\n/).map((line) => {
    if (/^[^\s#-]/.test(line)) inside = /^proxies\s*:\s*(?:#|$)/.test(line);
    if (!inside) return line;
    const item = /^(\s*)-(?:\s|$)/.exec(line);
    if (item && edge === undefined) edge = item[1];
    if (item && item[1] === edge) waiting = true;
    const key = waiting && /(?:^|[\s{,])(["']?)name\1\s*:\s*/.exec(line);
    if (!key) return line;
    waiting = false;
    const before = line.slice(0, key.index + key[0].length);
    const after = line.slice(before.length);
    const plain = before.includes("{") ? /^[^,}]*[^,}\s]/ : /^.*?\S(?=\s*$|\s+#)/;
    const [old = ""] = /^"(?:[^"\\]|\\.)*"|^'(?:[^']|'')*'/.exec(after) || plain.exec(after) || [];
    const bare = old[0] === '"' ? old.slice(1, -1) : inQuotes(old[0] === "'" ? old.slice(1, -1).replace(/''/g, "'") : old);
    return before + '"' + bare + inQuotes(suffix) + '"' + after.slice(old.length);
  });
  return edge === undefined ? "" : lines.join("\n");
}

// 顶层的一段（proxies、hosts、dns），连同开头那一行；没有就是空的
function section(text, key) {
  let inside = false;
  return text.split(/\r?\n/).filter((line) => {
    if (/^[^\s#-]/.test(line)) inside = new RegExp("^" + key + "\\s*:").test(line);
    return inside;
  }).join("\n");
}

// hosts 里的“域名: 别名或地址”（写了几个地址的只取第一个）；别的行不算
function hostsIn(text) {
  const rows = text.replace(/#.*/g, "").matchAll(/(?:^|[\s{,])["']?([\w*+-]*(?:\.[\w*-]+)+)["']?[ \t]*:[ \t]*(?:\[|\n\s*-[ \t])?[ \t]*["']?([\w:][\w.:-]*)/g);
  return Object.fromEntries([...rows].map(([, name, to]) => [name.toLowerCase(), to.toLowerCase()]));
}

// 机场的 dns 那一段里，这个域名归哪几个服务器查：nameserver-policy 里写明它（或它的上一级）的，没有就是 nameserver 里的。
// 写了几个就都要：软件是一起问、谁先答用谁，少带一个就不如机场自己的配置稳
function serversFor(dns, name) {
  const labels = name.split(".");
  const keys = [...labels.slice(0, -1).map((_, i) => labels.slice(i).join("\\.")), "nameserver"];
  return keys.map((key) => serversAt(dns, key)).find((servers) => servers.length) || [];
}

// 这个键后面写着的服务器：只写一个的、[a, b] 这样写的、一行一个“-”的。后面跟着组名、组名里有空格的，只取到空格
function serversAt(dns, key) {
  const values = "\\s*\\[(?:\"[^\"\\n]*\"|'[^'\\n]*'|[^\\]\"'])*|(?:\\s*-[ \\t][^\\n]*)+|[ \\t]*[^\\s,\\[\\]{}][^\\n,{}]*";
  const row = new RegExp("[\\s{,'\"][+*.]*" + key + "(?![\\w.-])[^:\\n\\[\\]{}]*:(" + values + ")", "i");
  const [, found = ""] = row.exec(dns.replace(/(^|\s)#.*/g, "$1")) || [];
  return [...found.replace(/^\s*\[/, ",").matchAll(/(?:^[ \t]*(?:-[ \t]+)?|,\s*)["']?([^\s"',]+)/gm)].map(([, server]) => server);
}
