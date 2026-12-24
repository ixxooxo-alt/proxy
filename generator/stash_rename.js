// 接住 Stash 来取备用机场的两个假地址：下载你填的订阅，每个节点名后面加上你填的名字，只把节点交回去（订阅里的规则、策略组用不上）；
// 地址里带 domains 的那个，交回这些节点的域名：它们问你填的 DNS，不问主机场的（主机场的可能只认自己的节点）
const { url, name, dns } = JSON.parse($argument);
const agent = Object.keys($request.headers).find((key) => key.toLowerCase() === "user-agent");

$httpClient.get({ url: url.trim(), timeout: 30, headers: { "User-Agent": agent ? $request.headers[agent] : "Stash" } }, (error, response, data) => {
  const text = error || response.status !== 200 ? "" : String(data).replace(/^\uFEFF/, ""); // 有的文件开头带一个看不见的记号（BOM）
  const nodes = useHosts(section(renameNodes(text, "·" + name.trim()), "proxies"), text);
  if (!nodes) console.log("备用机场没有更新：" + (error ? "没连上" : "HTTP " + response.status + "，或者不是 Clash 格式的订阅"));
  // 没下载下来时回一个读不出节点的错误，不回空的节点表：空的远程代理集会被当作直连
  $done({ response: {
    status: nodes ? 200 : 502,
    headers: { "Content-Type": "text/plain; charset=utf-8" },
    body: !nodes ? "failed" : $request.url.includes("domains") ? domains(nodes) : nodes,
  } });
});

// Stash 从这份订阅里只读节点，读不到它的 hosts：给节点的域名写了别名（或地址）的，在这里换上，握手用的名字补成原来的。
// 别名只有机场自己的 DNS 查得到，你还没填的话先不换，发一条通知说该填什么
function useHosts(nodes, text) {
  const hosts = hostsIn(section(text, "hosts"));
  const filled = dns.trim() !== "223.5.5.5"; // 参数的默认值
  const edge = "\n" + (/\n([ \t]*-)\s/.exec(nodes) || [])[1]; // 每个节点开头的那个“-”
  let wanted = "";
  const used = nodes.split(edge).map((node) => node.replace(/([\s{,])(["']?)server\2\s*:\s*(["']?)([\w.-]+)\3/, (all, lead, _, quote, from, at) => {
    const to = hosts[from.toLowerCase()];
    if (!to) return all;
    if (!filled && /[a-z]/.test(to) && !to.includes(":")) {
      wanted = to;
      return all;
    }
    const start = node.lastIndexOf("\n", at) + 1;
    const line = node.slice(start, at + 1);
    const next = line.includes("{") ? ", " : "\n" + " ".repeat(line.length + (start ? 0 : edge.length - 1));
    const pair = (key, value) => key + ': "' + value + '"';
    const sni = /[\s{,]["']?(?:sni|servername)["']?\s*:/.test(node) ? [] : [pair("sni", from), pair("servername", from)];
    return lead + [pair("server", to), ...sni].join(next);
  })).join(edge);
  const address = wanted && serverFor(section(text, "dns"), wanted);
  if (address && $persistentStore.read() !== address) {
    $persistentStore.write(address); // 同一个地址只提醒一次
    $notification.post("备用机场要用它自己的 DNS", "", "不填的话有些节点连不上。把这个地址填进这份覆写的参数“备用机场的 DNS”：" + address);
  }
  return used;
}

function domains(nodes) {
  const found = [...nodes.matchAll(/(?:^|[\s{,])(["']?)server\1\s*:\s*(["']?)([\w.-]+\.[a-z][\w-]*)\2/gim)].map((x) => x[3].toLowerCase());
  return [...new Set(found)].join("\n") || "none.invalid"; // 节点全写地址的，没有域名要查
}
