// 读 Clash 格式订阅的几个小函数，哪份产物用得到哪个就放哪个（generator/backup.py 的 clash_js）。订阅常见的写法都行：
// 一项一行的、写成一行的，带不带引号；不是完整的 YAML 解析，认不出来的节点原样留着，不猜。

// 每个节点的名字后面加上 suffix，别的一个字都不动；一个节点都没有时交回空的
function renameNodes(given, suffix) {
  return editNodes(given, ({ name }) => (name && typeof name === "string" ? { name: name + suffix } : {}));
}

// 改每个节点：edit(节点) 交回要换的几项。只换最外一层的那几个值，本来没写的接在 server 后面，别的一个字都不动
function editNodes(given, edit) {
  const { text, all, nodes, tail } = splitNodes(given);
  if (!nodes.length) return "";
  const change = ({ raw, node, where, gap }) => {
    const to = node ? edit(node) : {};
    const put = (key) => JSON.stringify(to[key]); // 双引号的写法，YAML 和 JSON 一样
    const more = Object.keys(to).filter((key) => !where[key]).map((key) => gap + key + ": " + put(key)).join("");
    const old = Object.keys(to).filter((key) => where[key]).sort((a, b) => where[b][0] - where[a][0]); // 从后往前换，前面的位置不会变
    return old.reduce((out, key) => out.slice(0, where[key][0]) + put(key) + (key === "server" ? more : "") + out.slice(where[key][1]), raw);
  };
  return text.replace(all, () => nodes.map((x) => x.before + change(x).slice(x.pad)).join("") + tail);
}

// 把 proxies: 那一段拆成一个个节点，各自读出来（readNode），读不懂的不连累别的。before 是节点前面的文字，tail 是最后一个后面的，
// raw 是节点的原文（开头补了 pad 个空格）：接起来就是原来那一段
function splitNodes(given) {
  const text = given.replace(/\r\n?/g, "\n");
  const all = section(text, "proxies");
  const [line] = /^proxies\s*:\s*(?=\[)/.exec(all) || [""];
  const [edge] = /\n[ \t]*-(?=[ \t\n])/.exec(all) || [""];
  const nodes = [];
  let done = 0;
  const read = (from, to, pad) => {
    const raw = " ".repeat(pad) + all.slice(from, to); // 补上“-”占掉的几格，第一行才和下面几行对得齐
    nodes.push({ before: all.slice(done, from), raw, pad, ...readNode(raw) });
    done = to;
  };
  if (line) { // 整张节点表写在一行里的：proxies: [{…}, {…}]，转换工具 subconverter 有这种写法
    Object.values(readNode(all.slice(line.length)).where).forEach(([from, to]) => read(line.length + from, line.length + to, 0));
  } else if (edge) {
    for (let at = all.indexOf(edge); at >= 0;) {
      const next = all.indexOf(edge, at + 1);
      read(at + edge.length, next < 0 ? all.length : next, edge.length - 1);
      at = next;
    }
  }
  return { text, all, nodes, tail: all.slice(done) };
}

// 读一个节点。node 是 { 名字: 值 }：值都是照写的文字，不猜是数字还是别的；嵌套的是对象、列表。where 是最外一层每个值在第几个字到
// 第几个字，gap 是要添一项时前面写什么。几行连成一个值的（|、>）、引用别处的（*x）读不了，就没有 node
function readNode(text) {
  const where = {};
  let at = 0;
  const take = (rx) => {
    rx.lastIndex = at;
    const found = rx.exec(text);
    if (found) at = rx.lastIndex;
    return found;
  };
  const must = (found) => {
    if (!found) throw new Error("第 " + at + " 个字起读不懂");
    return found;
  };
  const column = () => { // 跳过空的和注释，交回下一个字在第几格
    take(/(?:[ \t\n]+|#.*)*/y);
    return at - text.lastIndexOf("\n", at - 1) - 1;
  };
  const marks = /(?:[!&][^ \t\n]*[ \t]+)+/y; // 写在值前面的记号：subconverter 给全是数字的密码写 !<str>
  const words = (stop, gap) => { // 不带引号的一个值；stop 里的字也会把它断开，字和字中间隔着 gap
    const word = "(?:[^ \\t\\n:" + stop + "]|:(?=[^ \\t\\n" + stop + "]))+";
    return new RegExp("(?![&*!|>%@`\"'#]|[-?:](?:[ \\t\\n" + stop + "]|$))" + word + "(?:[" + gap + "]+(?!#)" + word + ")*", "y");
  };
  const inLine = words("", " \\t");
  const inBraces = words(",[\\]{}", " \\t\\n"); // 写在 {} 里的可以换行
  const joined = (x) => x.replace(/[ \t]*\n[ \t]*/g, " "); // 一个值断成几行的，接起来中间是一个空格
  const scalar = (plain) => {
    const [all, double, single] = must(take(/"((?:[^"\\]|\\[^])*)"|'((?:[^']|'')*)'/y) || take(plain));
    if (single !== undefined) return joined(single).replace(/''/g, "'");
    if (double === undefined) return /^(?:~|null)$/i.test(all) ? "" : joined(all);
    const usual = { n: "\n", t: "\t", r: "\r", 0: "\0" };
    return joined(double.replace(/\\\n[ \t]*/g, "")).replace(/\\(?:x(..)|u(....)|U(.{8})|([^]))/g, (_, x, u, U, c) => (c ? usual[c] || c : String.fromCodePoint(parseInt(x || u || U, 16))));
  };
  const braces = (spots) => { // {…}、[…]，和里面的一个值
    column();
    take(marks);
    const [open] = take(/[{[]/y) || [];
    if (!open) return /[,\]}]/.test(text[at]) ? "" : scalar(inBraces);
    const found = open === "{" ? {} : [];
    while (column(), !take(open === "{" ? /\}/y : /\]/y)) {
      const key = open === "{" ? scalar(inBraces) : found.length;
      column();
      if (open === "{") must(take(/:/y));
      column();
      const from = at;
      found[key] = braces();
      if (spots) spots[key] = [from, at];
      column();
      if (!/[\]}]/.test(text[at])) must(take(/,/y));
    }
    return found;
  };
  const starts = (rx) => rx.test(text.slice(at, at + 200));
  const dash = /^-(?:\s|$)/;
  const block = (edge, spots) => { // 一项一行的：键: 值，或者 - 值（列表可以和它的键在同一格，所以碰到不是“-”的就完了）
    const isList = starts(dash);
    const found = isList ? [] : {};
    for (let now = edge; now === edge && at < text.length && starts(dash) === isList; now = column()) {
      const key = isList ? found.length : scalar(inLine);
      must(take(isList ? /-(?=[ \t\n]|$)[ \t]*/y : /[ \t]*:(?=[ \t\n]|$)[ \t]*/y));
      const from = at;
      found[key] = value(edge, isList);
      if (spots) spots[key] = [from, at];
    }
    return found;
  };
  const value = (edge, inList) => {
    const below = take(/(?:#.*)?(?:\n|$)/y); // 这一行没有了：往下缩进的几行都是它的
    const now = column();
    if (below ? at < text.length && (now > edge || (now === edge && !inList && starts(dash))) : inList && starts(/^(?:"[^"\n]*"|'[^'\n]*'|[\w-]+)[ \t]*:(?:\s|$)/)) return block(now);
    if (below) return "";
    take(marks);
    const found = starts(/^[{[]/) ? braces() : scalar(inLine);
    must(take(/(?=[ \t]*(?:\n|$)|[ \t]+#)/y));
    return found;
  };
  try {
    column();
    take(marks);
    const edge = column();
    const flat = starts(/^[{[]/);
    const node = flat ? braces(where) : block(edge, where);
    column();
    must(at === text.length);
    return { node, where, gap: flat ? ", " : "\n" + " ".repeat(edge) };
  } catch (e) {
    return { where: {} };
  }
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

// 软件从订阅里只读节点，读不到 hosts：节点的域名有别名（或地址）的，在节点上换好，握手用的名字补成原来的
// （vmess、vless 走 ws 的，没写就是用 Host）。nodes 是 proxies 那一段；aliasOf(域名) 交回别名，不换的交回空的
function swapServers(nodes, aliasOf) {
  return editNodes(nodes, ({ server, sni, servername, "ws-opts": ws }) => {
    const to = typeof server === "string" && aliasOf(server.toLowerCase());
    const { Host = server } = (ws && ws.headers) || {};
    return to ? { server: to, ...(sni || servername ? {} : { sni: server, servername: Host }) } : {};
  });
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
