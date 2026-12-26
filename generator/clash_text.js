// 读 Clash 格式订阅的几个小函数，哪份产物用得到哪个就放哪个（generator/backup.py 的 clash_js）。按行认，订阅常见的写法都行：
// 一项一行的、写成一行的，带不带引号；不是完整的 YAML 解析。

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
