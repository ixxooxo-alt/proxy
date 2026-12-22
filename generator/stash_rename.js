// 接住 Stash 来取备用机场的两个假地址：下载你填的订阅，每个节点名后面加上你填的名字，只把节点交回去（订阅里的规则、策略组用不上）；
// 地址里带 domains 的那个，交回这些节点的域名：主机场的 DNS 可能只认自己的节点，这些名字要另外指定用普通的 DNS 查
const { url, name } = JSON.parse($argument);
const inQuotes = (text) => JSON.stringify(text).slice(1, -1);
const suffix = inQuotes("·" + name.trim());
const agent = Object.keys($request.headers).find((key) => key.toLowerCase() === "user-agent");

$httpClient.get({ url: url.trim(), timeout: 30, headers: { "User-Agent": agent ? $request.headers[agent] : "Stash" } }, (error, response, data) => {
  const nodes = error || response.status !== 200 ? "" : rename(String(data));
  if (!nodes) console.log("备用机场没有更新：" + (error ? "没连上" : "HTTP " + response.status + "，或者不是 Clash 格式的订阅"));
  // 没下载下来时回一个读不出节点的错误，不回空的节点表：空的远程代理集会被当作直连
  $done({ response: {
    status: nodes ? 200 : 502,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: !nodes ? "failed" : $request.url.includes("domains") ? domains(nodes) : nodes,
  } });
});

function domains(nodes) {
  const found = [...nodes.matchAll(/(?:^|[\s{,])(["']?)server\1\s*:\s*(["']?)([\w.-]+\.[a-z][\w-]*)\2/gim)].map((x) => x[3].toLowerCase());
  return [...new Set(found)].join("\n") || "none.invalid"; // 节点全写地址的，没有域名要查
}

function rename(text) {
  const kept = [];
  let inside = false; // 在 proxies: 这一段里
  let edge; // 每个节点开头那个“-”前面的空格
  let waiting = false; // 这个节点的名字还没改
  for (let line of text.split(/\r?\n/)) {
    if (/^[^\s#-]/.test(line)) inside = /^proxies\s*:\s*(?:#|$)/.test(line);
    if (!inside) continue;
    const item = /^(\s*)-(?:\s|$)/.exec(line);
    if (item && edge === undefined) edge = item[1];
    if (item && item[1] === edge) waiting = true;
    const key = waiting && /(?:^|[\s{,])(["']?)name\1\s*:\s*/.exec(line);
    if (key) {
      const before = line.slice(0, key.index + key[0].length);
      const after = line.slice(before.length);
      const plain = before.includes("{") ? /^[^,}]*[^,}\s]/ : /^.*?\S(?=\s*$|\s+#)/;
      const [old = ""] = /^"(?:[^"\\]|\\.)*"|^'(?:[^']|'')*'/.exec(after) || plain.exec(after) || [];
      const bare = old[0] === '"' ? old.slice(1, -1) : inQuotes(old[0] === "'" ? old.slice(1, -1).replace(/''/g, "'") : old);
      line = before + '"' + bare + suffix + '"' + after.slice(old.length);
      waiting = false;
    }
    kept.push(line);
  }
  return edge === undefined ? "" : kept.join("\n") + "\n";
}
