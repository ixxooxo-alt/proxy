// 读 Clash 格式订阅的几个小函数，哪份产物用得到哪个就放哪个（generator/backup.py 的 clash_js）。按行认，订阅常见的写法都行：
// 一项一行的、写成一行的，带不带引号；不是完整的 YAML 解析。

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
