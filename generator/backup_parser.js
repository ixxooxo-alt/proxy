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
