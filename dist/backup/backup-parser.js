// 节点名后面加上机场的名字（Loon、Quantumult X 共用的解析器）。
// 统一源版本 2026.12.26-2；由统一源生成，请勿手工修改。
// 两个机场的节点名一样时分不清谁是谁：把你填的名字加在后面，“台湾 05 家宽”变成“台湾 05 家宽·A”，别的一个字都不改；没填就原样不动。
// 名字里别带地区名、“家宽”这类字（例如“香港云”）：节点是按名字分组的，会分错。
// Loon 从订阅里只读节点：机场自己给节点写的别名、DNS 也在这里补上。为这个会把同一个订阅链接再下载一次，抄到的在这台设备上留一份；
// 除了你的机场，不联系任何人。不含订阅、节点。
// Loon：装同一目录的 backup-loon-1.plugin、backup-loon-2.plugin，用法写在它们的说明里。
// Quantumult X：在配置文件的 [general] 里加一行 resource_parser_url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/main/dist/backup/backup-parser.js；
//   两个机场的订阅标签各写自己的名字，打开资源解析器（opt-parser=true）。
const CODE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Loon 给的是订阅的文字（$resourceType 是 1 表示节点），机场的名字填在插件的参数里；
// Quantumult X 给的是 { content, tag, type, … }，机场的名字就是订阅的标签。改好的交给 $done
const inLoon = typeof $resource === "string";
const given = inLoon ? $resource : String($resource.content || "");
const isNodes = inLoon ? Number($resourceType) === 1 : !/^(?:filter|rewrite)/i.test($resource.type || "");
const airport = String((inLoon ? typedName() : $resource.tag) || "").trim();
const SUFFIX = "·" + airport;
const DONE = "# 节点名、别名和 DNS 都补好了"; // Loon 的，改好的一份末尾写着它：万一又交回来，不改第二遍
const made = isNodes && airport && !given.includes(DONE) ? addSuffix(given) : given;
if (inLoon && made !== given) addHosts(made);
else $done(inLoon ? given : { content: made });

// Loon：插件的参数是 { name }；直接写在订阅那一行里的 argument="name=A" 是文字
function typedName() {
  const typed = typeof $argument === "undefined" ? null : $argument;
  return typeof typed === "string" ? typed.replace(/^name=/, "") : typed && typed.name;
}

// Loon 从订阅里只读节点：机场在 Clash 配置里给节点的域名写的别名（hosts）、查它们用的 DNS 就丢了，有些节点会连不上。这里补回来：
// 订阅自己带着 [DNS] 或 [Host] 的不用管；这次发的是 Clash 格式的，在节点上换好别名；别的用 Clash 的身份把同一个链接再下载一次，
// 从里面抄。机场的链接平时关着：抄到的在这台设备上留一份，下不来时用它
function addHosts(nodes) {
  const finish = (text) => $done(text + "\n" + DONE);
  if (/^\s*\[(?:dns|host)\]/im.test(nodes)) return finish(nodes);
  const clash = section(nodes, "proxies");
  const hosts = hostsIn(section(nodes, "hosts"));
  if (clash) return finish(nodes.replace(clash, () => swapServers(clash, (name) => hosts[name])));
  const key = "airport-dns" + SUFFIX;
  const add = (rows) => finish(rows ? rows + nodes.replace(/^\s*\[proxy\]\s*$/im, "") : nodes);
  const ask = (routes) => {
    if (!routes.length) return add(attempt(() => $persistentStore.read(key), "") || "");
    const again = { url: $resourceUrl, timeout: 10000, insecure: false, headers: { "User-Agent": "clash.meta" }, ...routes[0] };
    $httpClient.get(again, (error, response, data) => {
      const theirs = String(data);
      const found = !error && response.status === 200 && section(theirs, "proxies") ? attempt(() => loonSections(forNodes(theirs)), null) : null;
      if (found === null) return ask(routes.slice(1));
      attempt(() => $persistentStore.write(found || undefined, key)); // 这家没写：把以前留的删掉
      add(found);
    });
  };
  ask([{}, { node: "DIRECT" }]); // 先照分流走；第一次导入时还没有节点，走不通，再直连试一次
}

// 抄成 Loon 订阅的写法（官方“订阅节点配置”页），放在节点前面。DNS 只抄 Loon 认得的几种；后面跟着的组名（#…）去掉，Loon 里没有那个组
function loonSections({ hosts, dns }) {
  const kinds = { "dns-server": /^(?:system|[\d.]+(?::\d+)?)$/, "doh-server": /^https:/, "doq-server": /^quic:/, "doh3-server": /^h3:/ };
  const servers = dns.map((x) => x.replace(/^udp:\/\/|#.*/g, ""));
  const ask = Object.entries(kinds).map(([key, kind]) => [key, servers.filter((x) => kind.test(x)).join(",")]).filter(([, list]) => list);
  const part = (head, rows) => (rows.length ? [head, ...rows.map((row) => row.join(" = "))] : []);
  const all = [...part("[DNS]", ask), ...part("[Host]", hosts)];
  return all.length ? [...all, "[Proxy]", ""].join("\n") : "";
}

function addSuffix(text) {
  let lines = text.replace(/^\uFEFF/, "").split(/\r?\n/); // 有的文件开头带一个看不见的记号（BOM）
  if (/^[\w+/=\s-]+$/.test(text)) { // 整份 Base64 的订阅：解开再改
    const plain = attempt(() => fromBase64(text), "");
    if (/[:=]/.test(plain)) lines = plain.split(/\r?\n/);
  }
  const clash = renameNodes(lines.join("\n"), SUFFIX); // 有的机场同一个链接，有时发 Loon 格式，有时发 Clash 格式
  if (clash) return clash;
  let part = "proxy"; // Loon 的订阅可以分段：只改 [Proxy] 里的，[DNS]、[Host] 原样
  return lines.map((line) => {
    const head = /^\s*\[([^\]]+)\]\s*$/.exec(line);
    if (head) part = head[1].trim().toLowerCase();
    if (head || part !== "proxy" || /^\s*(?:$|#|;|\/\/)/.test(line)) return line;
    return attempt(() => rename(line.trim()), line);
  }).join("\n");
}

function rename(line) {
  const [, scheme, body] = /^([a-z][a-z0-9+.-]*):\/\/(.*)$/i.exec(line) || [];
  // 不是链接的：Loon 是“名字 = 协议, …”；Quantumult X 是“协议=主机:端口, …, tag=名字”
  if (!scheme) return line.replace(inLoon ? /^[^=]*[^=\s](?=\s*=\s*[a-z][\w-]*\s*,)/i : /,\s*tag\s*=\s*[^,]*[^,\s]/i, (x) => x + SUFFIX);
  if (/^vmess$/i.test(scheme) && /^[\w+/=-]+$/.test(body)) { // 名字在 Base64 的 JSON 里
    const node = JSON.parse(fromBase64(body));
    return "vmess://" + toBase64(JSON.stringify({ ...node, ps: (node.ps || node.add) + SUFFIX }));
  }
  if (/^ssr$/i.test(scheme)) { // 名字在 Base64 里的 remarks，也是 Base64
    const named = fromBase64(body).replace(/([?&]remarks=)([^&]*)/, (_, key, name) => key + forUrl(toBase64(fromBase64(name) + SUFFIX)));
    return "ssr://" + forUrl(toBase64(named));
  }
  return line.includes("#") ? line + encodeURIComponent(SUFFIX) : line; // 其余的链接：名字在 # 后面，一直到行尾
}

function attempt(make, otherwise) {
  try {
    return make();
  } catch (e) {
    return otherwise; // 认不出来的原样留着：节点照样能用，只是没有后缀
  }
}

function fromBase64(text) {
  let bits = 0;
  let count = 0;
  let out = "";
  for (const c of text.replace(/-/g, "+").replace(/_/g, "/")) {
    const value = CODE.indexOf(c);
    if (value < 0) continue; // 换行、末尾的 =
    bits = (bits << 6) | value;
    count += 6;
    if (count >= 8) {
      count -= 8;
      out += "%" + ((bits >> count) & 255).toString(16).padStart(2, "0");
    }
  }
  return decodeURIComponent(out);
}

function toBase64(text) {
  const bytes = encodeURIComponent(text).match(/%..|./g).map((x) => (x.length === 3 ? parseInt(x.slice(1), 16) : x.charCodeAt(0)));
  let out = "";
  for (let i = 0; i < bytes.length; i += 3) {
    const [a, b, c] = bytes.slice(i, i + 3);
    const bits = (a << 16) | ((b || 0) << 8) | (c || 0);
    out += CODE[bits >> 18] + CODE[(bits >> 12) & 63] + (b === undefined ? "=" : CODE[(bits >> 6) & 63]) + (c === undefined ? "=" : CODE[bits & 63]);
  }
  return out;
}

function forUrl(text) {
  return text.replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

// 每个节点的名字后面加上 suffix，别的一个字都不动；一个节点都没有时交回空的。整张节点表写在一行里的
// （proxies: [{…}, {…}]，转换工具 subconverter 有这种写法），先拆成一个节点一行
function renameNodes(given, suffix) {
  const text = given.replace(/^(proxies\s*:)[ \t]*\[\s*(\{.*\})\s*\]/m, (_, key, nodes) => key + "\n  - " + nodes.replace(/\}\s*,\s*\{/g, "}\n  - {"));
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

// 机场的配置里给它的节点写的两样：hosts 里节点用得到的那几行，和查节点的域名用的服务器（写了几个就几个）。
// 有别名的，看别名归谁查：这时 proxy-server-nameserver 多半是内核问它自己（先换成别名），不是真的服务器
function forNodes(text) {
  const all = hostsIn(section(text, "hosts"));
  const servers = [...section(text, "proxies").matchAll(/[\s{,]["']?server["']?\s*:\s*["']?([\w.-]+)/g)].map((x) => x[1].toLowerCase());
  const hosts = Object.entries(all).filter(([name]) => servers.includes(name));
  const dns = section(text, "dns");
  const own = serversAt(dns, "proxy-server-nameserver");
  const ask = hosts.length ? hosts[0][1] : servers.find((name) => /[a-z]/.test(name)) || "";
  return { hosts, dns: hosts.length || !own.length || own.some((x) => /127\.|localhost/.test(x)) ? serversFor(dns, ask) : own };
}

// 软件从订阅里只读节点，读不到 hosts：节点的域名有别名（或地址）的，在节点上换好，握手用的名字补成原来的。
// nodes 是 proxies 那一段；aliasOf(域名) 交回别名，不换的交回空的
function swapServers(nodes, aliasOf) {
  const edge = "\n" + (/\n([ \t]*-)\s/.exec(nodes) || [])[1]; // 每个节点开头的那个“-”
  return nodes.split(edge).map((node) => node.replace(/([\s{,])(["']?)server\2\s*:\s*(["']?)([\w.-]+)\3/, (all, lead, _, quote, from, at) => {
    const to = aliasOf(from.toLowerCase());
    if (!to) return all;
    const start = node.lastIndexOf("\n", at) + 1;
    const line = node.slice(start, at + 1);
    const next = line.includes("{") ? ", " : "\n" + " ".repeat(line.length + (start ? 0 : edge.length - 1));
    const pair = (key, value) => key + ': "' + value + '"';
    const sni = /[\s{,]["']?(?:sni|servername)["']?\s*:/.test(node) ? [] : [pair("sni", from), pair("servername", from)];
    return lead + [pair("server", to), ...sni].join(next);
  })).join(edge);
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
