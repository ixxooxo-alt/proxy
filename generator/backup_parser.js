const CODE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Loon 给的是订阅的文字（$resourceType 是 1 表示节点），机场的名字填在插件的参数里；
// Quantumult X 给的是 { content, tag, type, … }，机场的名字就是订阅的标签。改好的交给 $done
const inLoon = typeof $resource === "string";
const given = inLoon ? $resource : String($resource.content || "");
const isNodes = inLoon ? Number($resourceType) === 1 : !/^(?:filter|rewrite)/i.test($resource.type || "");
const airport = String((inLoon ? typedName() : $resource.tag) || "").trim();
const SUFFIX = airport && "·" + airport;
const DONE = "# 节点名、别名和 DNS 都补好了"; // Loon 的，改好的一份末尾写着它：万一又交回来，不改第二遍
const fresh = isNodes && !given.includes(DONE);
const text = fresh ? unpack(given) : given;
const clash = fresh ? fromClash(text) : ""; // 有的机场同一个链接，有时发 Loon 格式，有时发 Clash 格式
const made = clash || (fresh && airport ? addSuffix(text) : text);
if (made === text) $done(inLoon ? given : { content: given });
else if (!inLoon) $done({ content: made });
else if (clash) $done(loonSections(forNodes(text)) + clash + "\n" + DONE);
else addHosts(made);

// Loon：插件的参数是 { name }；直接写在订阅那一行里的 argument="name=A" 是文字
function typedName() {
  const typed = typeof $argument === "undefined" ? null : $argument;
  return typeof typed === "string" ? typed.replace(/^name=/, "") : typed && typed.name;
}

// Loon 从订阅里只读节点：机场在 Clash 配置里给节点的域名写的别名（hosts）、查它们用的 DNS 就丢了，有些节点会连不上。这里补回来：
// 订阅自己带着 [DNS] 或 [Host] 的不用管；别的用 Clash 的身份把同一个链接再下载一次，从里面抄。
// 机场的链接平时关着：抄到的在这台设备上留一份，下不来时用它
function addHosts(nodes) {
  const finish = (all) => $done(all + "\n" + DONE);
  if (/^\s*\[(?:dns|host)\]/im.test(nodes)) return finish(nodes);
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

// 有的文件开头带一个看不见的记号（BOM），有的订阅整份是 Base64：解开再看
function unpack(all) {
  const plain = /^[\w+/=\s-]+$/.test(all) ? attempt(() => fromBase64(all), "") : "";
  return (/[:=]/.test(plain) ? plain : all).replace(/^\uFEFF/, "").replace(/\r\n/g, "\n");
}

// 机场发的是 Clash 格式：Loon、Quantumult X 官方写明能读的订阅格式里没有它，原样交回去一个节点都没有（2026-12-26 Mac 真机）。
// 一个节点换成它们自己的一行，写不出来的只少那一个；少了什么、哪几项没带过去，写在末尾的注释里。不是 Clash 格式的交回空的
function fromClash(all) {
  const count = (tally, what) => { tally[what] = (tally[what] || 0) + 1; };
  const missing = {};
  const ignored = {};
  const rows = splitNodes(all).nodes.map(({ node }) => {
    const item = flat(node || {});
    const used = ["name", "type", "server", "port"];
    try {
      if (!node) throw new Error("读不懂");
      const found = fields(item, (key) => used.push(key) && String([].concat(item[key] || "")[0]));
      const row = (inLoon ? loonRow : qxRow)(found);
      Object.keys(item).filter((key) => !used.includes(key)).forEach((key) => count(ignored, key));
      return row;
    } catch (e) {
      count(missing, (item.type || "") + "（" + e.message + "）");
      return "";
    }
  });
  const say = (head, tally) => {
    const found = Object.entries(tally).map(([what, times]) => what + "×" + times).join("、");
    return found && "# " + head + "：" + found.replace(/\s+/g, " ");
  };
  return [...rows, say("写不出来、没有带过来的节点", missing), say("没有带过来的项", ignored)].filter(Boolean).join("\n");
}

// 嵌套的摊成一层，例如 ws-opts.headers.host。名字不分大小写，_ 和 - 一样：官方内核（mihomo）就是这样认的
function flat(node, front = "") {
  return Object.assign({}, ...Object.entries(node).map(([key, value]) => {
    const name = front + key.toLowerCase().replace(/_/g, "-");
    return value && typeof value === "object" && !Array.isArray(value) ? flat(value, name + ".") : { [name]: value };
  }));
}

// 一个节点要用的几项，机场没写的照官方内核的默认补上；get(名字) 交回那一项写的值，没写是空的。
// 软件写不出来、少了它又连不上的，报错：这个节点不写
function fields(item, get) {
  const no = (why) => { throw new Error(why); };
  const yes = (key) => /^(?:true|1)$/i.test(get(key));
  const { type, server = "" } = item;
  if (!["ss", "ssr", "vmess", "vless", "trojan", "anytls", "hysteria2"].includes(type)) no("没有换这种");
  const ports = get("ports").replace(/\//g, ",");
  const port = String(item.port || ports.split(/[-,]/)[0]);
  const name = String(item.name || "").replace(/[=,"\r\n]/g, " ").replace(/^[\s#;]+/, "").trim();
  if (!name || !/^[^\s,="]+$/.test(server) || !/^\d{1,5}$/.test(port) || port < 1 || port > 65535) no("名字、地址或端口不对");

  const isV = type === "vmess" || type === "vless";
  if (isV && !/^[\da-f]{8}(?:-[\da-f]{4}){3}-[\da-f]{12}$/i.test(get("uuid"))) no("用户编号不对");
  const net = ((isV || type === "trojan") && get("network")) || "tcp";
  const tls = /^(?:trojan|anytls|hysteria2)$/.test(type) || yes("tls");
  const cipher = get("cipher");
  const known = /^(?:aes-(?:128|192|256)-(?:gcm|cfb|ctr)|2022-blake3-aes-(?:128|256)-gcm|x?chacha20-ietf-poly1305|chacha20(?:-ietf)?|rc4-md5)$/;
  const plugin = type === "ss" ? get("plugin") : "";
  const odd = Object.keys(item).find((key) => /^(?:dialer-proxy|(?:shadow-tls|restls|jls|tlsmirror|mekya|mkcp|realm)-opts)/.test(key))
    || ["ech-opts.enable", "ss-opts.enabled", "ws-opts.v2ray-http-upgrade"].find(yes)
    || (type === "ss" && !known.test(cipher) && "加密方式 " + cipher)
    || (plugin && plugin !== "obfs" && !(inLoon && plugin === "shadow-tls") && plugin)
    || (!["tcp", "ws", ...(inLoon ? ["http", "grpc"] : tls ? [] : ["http"])].includes(net) && net)
    || (type === "vless" && !/^(?:none)?$/.test(get("encryption")) && "encryption")
    || (type === "hysteria2" && !/^(?:salamander|gecko)?$/.test(get("obfs")) && "obfs");
  if (odd) no(odd);

  const host = get(net + "-opts.headers.host");
  const looks = inLoon && tls && type !== "hysteria2" && { chrome: "chrome", safari: "safari-ios18", ios: "safari-ios18" }[item["client-fingerprint"]];
  const [, down] = /^(\d+)(?:\s*Mbps)?$/.exec(get("down")) || [];
  return {
    type, name: name + SUFFIX, server, port, net, tls, host, cipher, plugin, down, ports,
    secret: (isV ? get("uuid") : get("password")) || no("没有密码"),
    path: get(net + "-opts.path") || "/",
    service: get("grpc-opts.grpc-service-name"),
    sni: get(isV ? "servername" : "sni") || (isV && net === "ws" && host) || (/[a-z]/i.test(server) && !server.includes(":") ? server : ""),
    skip: yes("skip-cert-verify"),
    looks: looks && get("client-fingerprint") && looks,
    cert: /^(?:[\da-f]{2}:?){32}$/i.test(get("fingerprint")) && get("fingerprint").replace(/:/g, "").toLowerCase(),
    reality: get("reality-opts.public-key"),
    shortId: get("reality-opts.short-id"),
    flow: get("flow"),
    alterId: get("alterid") || "0",
    alpn: inLoon && /^(?:trojan|hysteria2)$/.test(type) && get("alpn") && [].concat(item.alpn).join(","),
    idle: inLoon && get("idle-session-timeout"),
    obfs: get("obfs"),
    obfsKey: get("obfs-password"),
    obfsParam: get("obfs-param"),
    protocol: get("protocol"),
    protocolParam: get("protocol-param"),
    mode: get("plugin-opts.mode"),
    front: plugin && (get("plugin-opts.host") || "bing.com"),
    tlsKey: get("plugin-opts.password"),
    version: get("plugin-opts.version") || "2",
    hop: ports && parseInt(get("hop-interval"), 10),
    uot: yes("udp-over-tcp") && (get("udp-over-tcp-version") || "1"),
    udp: (yes("udp") || type === "hysteria2") && "true",
  };
}

// 照 Loon 官方“单节点配置”页：名字 = 协议,服务器,端口,…,"密码",参数=值。官方例子里带引号的几项一律带，别的有逗号、空格才带
function loonRow(n) {
  const quoted = (x) => {
    if (/["\n]/.test(x)) throw new Error("值里有引号");
    return '"' + x + '"';
  };
  const way = [["transport", n.net], ...(n.net === "grpc" ? [["grpc-service-name", n.service]] : n.net === "tcp" ? [] : [["path", n.path], ["host", n.host]])];
  const vmess = { "chacha20-poly1305": "chacha20-ietf-poly1305", "aes-128-gcm": "aes-128-gcm", none: "none", zero: "none" };
  const [kind, first, more] = {
    ss: ["Shadowsocks", [n.cipher], [...(n.plugin === "obfs" ? [["obfs-name", n.mode], ["obfs-host", n.front], ["obfs-uri", n.mode === "http" && "/"]]
      : n.plugin ? [["shadow-tls-password", n.tlsKey], ["shadow-tls-sni", n.front], ["shadow-tls-version", n.version]] : []), ["udp-over-tcp", n.uot === "2" && "true"]]],
    ssr: ["ShadowsocksR", [n.cipher], [["protocol", n.protocol], ["protocol-param", n.protocolParam], ["obfs", n.obfs], ["obfs-param", n.obfsParam]]],
    vmess: ["VMess", [vmess[n.cipher] || "auto"], [...way, ["alterId", n.alterId], ["over-tls", String(n.tls)]]],
    vless: ["VLESS", [], [...way, ["flow", n.flow], ["over-tls", String(n.tls)]]],
    trojan: ["Trojan", [], [...way, ["alpn", n.alpn]]],
    anytls: ["AnyTLS", [], [["idle-session-timeout", n.idle]]],
    hysteria2: ["Hysteria2", [], [["alpn", n.alpn], [n.obfs + "-password", n.obfs && n.obfsKey], ["server-ports", n.ports.replace(/-/g, ":")], ["hop-interval", n.hop],
      ["download-bandwidth", n.down]]],
  }[n.type];
  const secure = n.tls ? [["sni", n.sni], ["skip-cert-verify", !n.reality && String(n.skip)], ["tls-profile", n.looks],
    ["tls-cert-sha256", n.cert], ["public-key", n.reality], ["short-id", n.shortId]] : [];
  const always = ["public-key", "grpc-service-name", "alpn", "server-ports"];
  const options = [...more, ...secure, ["udp", n.udp]].filter(([, x]) => x)
    .map(([key, x]) => key + "=" + (always.includes(key) || /[,\s"]/.test(x) ? quoted(x) : x));
  return n.name + " = " + [kind, n.server, n.port, ...first, quoted(n.secret), ...options].join(",");
}

// 照 Quantumult X 官方的 sample.conf：协议=主机:端口, 参数=值, …, tag=名字。它没有引号的写法，值里有逗号的写不出来。
// wss 的 obfs-host 既是握手用的名字、又是 Host，两个不一样时用 Host；tls-verification 不写就是不验证书，所以写明
function qxRow(n) {
  const front = [["obfs", n.net === "ws" ? (n.tls ? "wss" : "ws") : n.net === "http" ? "http" : n.tls && "over-tls"],
    ["obfs-host", (n.net !== "tcp" && n.host) || (n.tls && n.sni)], ["obfs-uri", n.net !== "tcp" && n.path]];
  const over = [["over-tls", "true"], ["tls-host", n.sni]];
  const vmess = { "chacha20-poly1305": "chacha20-poly1305", none: "none", zero: "none" };
  const [kind, method, more] = {
    ss: ["shadowsocks", n.cipher, [["obfs", n.plugin && n.mode], ["obfs-host", n.front], ["udp-over-tcp", n.uot && "sp.v" + n.uot]]],
    ssr: ["shadowsocks", n.cipher, [["ssr-protocol", n.protocol], ["ssr-protocol-param", n.protocolParam], ["obfs", n.obfs], ["obfs-host", n.obfsParam]]],
    vmess: ["vmess", vmess[n.cipher] || "aes-128-gcm", [...front, ["aead", n.alterId > 0 && "false"]]],
    vless: ["vless", "none", [...front, ["vless-flow", n.flow]]],
    trojan: ["trojan", "", n.net === "ws" ? front : over],
    anytls: ["anytls", "", over],
    hysteria2: ["hysteria2", "", [["tls-host", n.sni], [n.obfs + "-password", n.obfs && n.obfsKey], ["port-hopping", n.ports], ["port-hopping-interval", n.hop],
      ["download-bandwidth", n.down]]],
  }[n.type];
  const secure = n.tls ? [["tls-verification", !n.reality && String(!n.skip)], ["tls-cert-sha256", n.cert], ["reality-base64-pubkey", n.reality], ["reality-hex-shortid", n.shortId]] : [];
  const options = [["method", method], ["password", n.secret], ...more, ...secure, ["udp-relay", n.udp]].filter(([, x]) => x);
  if (options.some(([key, x]) => key !== "port-hopping" && /[,\n]/.test(x))) throw new Error("值里有逗号");
  const at = n.server.includes(":") ? "[" + n.server + "]" : n.server;
  return kind + "=" + [at + ":" + n.port, ...options.map(([key, x]) => key + "=" + x), "tag=" + n.name].join(", ");
}

function addSuffix(all) {
  let part = "proxy"; // Loon 的订阅可以分段：只改 [Proxy] 里的，[DNS]、[Host] 原样
  return all.split("\n").map((line) => {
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
