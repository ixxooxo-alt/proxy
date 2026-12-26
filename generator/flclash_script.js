// ==== 以下是做事的部分，两版相同（仓库里的 generator/flclash_script.js）；上面的 DATA 是数据 ====
// main(config)：config 是机场原来的配置（FlClash 先读成对象），返回改好的配置。机场的节点、节点用的 DNS 原样保留，
// 策略组、规则、查网站用的 DNS 换成我们的。出错时直接报错，不交回机场原来的配置：那样 Claude 会按机场的规则走
// （FlClash 0.9.7 起，脚本报错时内核拒绝全部连接，不直连；0.9.6 以前会直连）。

const BUILTIN = ["DIRECT", "REJECT", "REJECT-DROP", "PASS", "COMPATIBLE", "GLOBAL"];
const NOT_NODES = ["direct", "dns", "reject", "rematch"]; // 不是代理节点的条目，不进任何组
// 机场配置里这几段整段去掉：节点只认 proxies 里写明的，分流只用我们的规则和组
const DROPPED = ["proxy-providers", "rule-providers", "sub-rules", "listeners", "tunnels", "script"];

const list = (v) => (Array.isArray(v) ? v : v === undefined || v === null || v === "" ? [] : [v]);
const dict = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const lower = (v) => String(v === undefined || v === null ? "" : v).trim().toLowerCase();
const mark = (airport) => (airport.trim() ? "·" + airport.trim() : ""); // 机场的名字 → 加在节点名后面的字

function main(config) {
  const source = dict(config);
  const nodes = airportNodes(source);
  const pick = picker(nodes);
  const link = 备用机场链接.trim();
  const out = { ...source, ...DATA.head, sniffer: DATA.sniffer, ...nodeDns(source, nodes, link) };
  for (const key of DROPPED) delete out[key];
  out.proxies = [...nodes, ...DATA.placeholders];
  if (link) out["proxy-providers"] = { [DATA.backup.name]: { ...DATA.backup.provider, url: link, override: { "additional-suffix": mark(备用机场名字) } } };
  out["proxy-groups"] = DATA.groups.map((group) => {
    const members = [...new Set(group.proxies.flatMap((x) => (typeof x === "string" ? [x] : pick(x))))];
    const wants = group.proxies.filter((x) => typeof x !== "string");
    if (link && wants.length) { // proxies 是主机场的，备用机场的由 use、filter 接进来；两边都没有时拒绝，不直连
      return { ...group, proxies: members, use: [DATA.backup.name], filter: backupFilter(wants), "empty-fallback": "REJECT" };
    }
    return { ...group, proxies: members.length ? members : ["REJECT"] }; // 一个节点都没有：拒绝，不直连
  });
  out.rules = DATA.rules.flatMap(withUdpGuard);
  return out;
}

// ---- 节点 ----

function airportNodes(source) {
  const ours = new Set([...BUILTIN, ...DATA.groups.map((g) => g.name), ...DATA.placeholders.map((p) => p.name)]);
  let nodes = list(source.proxies).filter((p) => dict(p).name !== undefined && lower(p.type) !== "rematch");
  // 一个节点都没有（例如机场到期了）照样往下走：国外的拒绝，国内照常直连，备用机场顶上
  if (!nodes.some((p) => !NOT_NODES.includes(lower(p.type))) && Object.keys(dict(source["proxy-providers"])).length) {
    throw new Error("这个机场的节点写在 proxy-providers 里，没有直接写在配置里：这个脚本不认这种写法");
  }
  // 名字后面加上主机场的名字（填了才加）。和我们的组重名（例如节点就叫“香港”）时内核会拒绝整份配置：再加个尾巴
  const suffix = mark(主机场名字);
  const renamed = new Map();
  const taken = new Set([...ours, ...nodes.map((p) => p.name + suffix)]);
  nodes = nodes.map((p) => {
    let name = p.name + suffix;
    if (ours.has(name)) {
      while (taken.has(name)) name += "（节点）";
      taken.add(name);
    }
    if (name === p.name) return p;
    renamed.set(p.name, name);
    return { ...p, name };
  });
  nodes = nodes.map((p) => (renamed.has(p["dialer-proxy"]) ? { ...p, "dialer-proxy": renamed.get(p["dialer-proxy"]) } : p));
  // 前置代理（dialer-proxy）写的是机场的组：组已经换掉了，留着整份配置会被拒绝，去掉这几个节点
  for (;;) {
    const names = new Set([...BUILTIN, ...nodes.map((p) => String(p.name))]);
    const kept = nodes.filter((p) => !p["dialer-proxy"] || names.has(String(p["dialer-proxy"])));
    if (kept.length === nodes.length) return kept;
    nodes = kept;
  }
}

// 按名字挑节点。want：{all} 全部（不含流量、到期这类提示行）；{region} 名字里有这个地区的；
// 另加 sure：名字只指向这个地区（true）、说不清落地（false）；tier：正好这一档；home：家宽、蜂窝、星链任一档
function picker(nodes) {
  const ids = Object.keys(DATA.regions);
  const compile = (key) => Object.fromEntries(ids.map((id) => [id, new RegExp(DATA.regions[id][key] || DATA.regions[id].wide, "iu")]));
  const wide = compile("wide");
  const sure = compile("sure");
  const any = new RegExp(DATA.anyNode, "iu");
  const info = nodes.filter((p) => !NOT_NODES.includes(lower(p.type))).map((p) => {
    const name = String(p.name);
    const tier = DATA.tiers.reduce((found, [id, words]) => (words.some((w) => name.includes(w)) ? id : found), "normal");
    return { name, tier, any: any.test(name), wide: ids.filter((id) => wide[id].test(name)), sure: ids.filter((id) => sure[id].test(name)) };
  });
  return (want) => info.filter((n) => {
    if (want.all) return n.any;
    if (!(want.sure ? n.sure : n.wide).includes(want.region)) return false;
    if (want.sure === false && n.sure.includes(want.region)) return false;
    if (want.tier && n.tier !== want.tier) return false;
    return !want.home || n.tier !== "normal";
  }).map((n) => n.name);
}

// 备用机场的节点由内核按链接下载，脚本看不到名字：把这个组挑哪些写成筛选（正则）交给内核，挑中的接在主机场的后面。
// 自动换的组只要名字只指向这个地区的（sure）；手动点的组名字里有这个地区就行（wide）；家宽的组还要求名字里有家宽、蜂窝、星链。
// 自己点节点的地区组另外按编号混着排，方便挑：筛选多于一条时，内核把整个组（主机场的也算）按筛选的先后重排，
// 01 号一条、02 号一条……，最后一条收其余的，还是主机场的在前
function backupFilter(wants) {
  if (wants[0].all) return "(?i)" + DATA.anyNode;
  const home = wants.every((w) => w.home || (w.tier && w.tier !== "normal"));
  const words = DATA.tiers.flatMap(([, w]) => w).join("|");
  const sure = wants.every((w) => w.sure);
  const ids = [...new Set(wants.map((w) => w.region))];
  const filters = ids.map((id) => {
    const { wide, sure: only = wide } = DATA.regions[id];
    return "(?i)^" + (home ? `(?=.*(?:${words}))` : "") + (sure ? only : wide).slice(1);
  }); // 境外DNS 有六条，每个地区一条
  const { numbered } = DATA.regions[ids[0]]; // 其他地区没有这一条：各国的都有，编号没有可比的
  if (!home && !sure && numbered) filters.unshift(...DATA.numbers.map((n) => numbered.replace("#", n)));
  return filters.join("`");
}

// 每条交给策略组的规则后面跟一条“同样的条件、并且是 UDP 就拒绝”：选中的节点转发不了 UDP 时停在这里，不换出口、不直连。
// 国内直连、广告拦截两个组里只有 DIRECT、REJECT，都能转发 UDP，不用跟
function withUdpGuard(rule) {
  const parts = rule.split(",");
  const tail = parts[parts.length - 1] === "no-resolve" ? [parts.pop()] : [];
  if (parts[0] === "MATCH" || [...BUILTIN, "国内直连", "广告拦截"].includes(parts[parts.length - 1])) return [rule];
  return [rule, `AND,((NETWORK,UDP),(${[...parts.slice(0, -1), ...tail].join(",")})),REJECT`];
}

// ---- DNS：查节点的地址用机场自己的 DNS，查网站用我们的 ----

function nodeDns(source, nodes, link) {
  const servers = DATA.dnsServers;
  const dns = { ...DATA.dns, "nameserver-policy": Object.fromEntries(DATA.dnsPolicy.map(([name, kind]) => [name, servers[kind]])) };
  const theirs = dict(source.dns);
  const names = [...new Set(nodes.map((p) => lower(p.server)).filter(isDomain))];
  const theirHosts = dict(source.hosts);
  // 有的机场让内核问它自己（127.0.0.1:端口）：先按 hosts 把节点域名换成别名，再去问机场指定的服务器。这一路照样留着，
  // 只是端口改成只给本机用；这些名字在查网站的那一套里单独写明问机场的服务器、直连、给真实地址。返回问到的服务器
  const askItself = (port, all, serversOf) => {
    const exact = Object.fromEntries(all.map((name) => [name, serversOf(name).map(direct)]));
    dns.listen = "127.0.0.1:" + port;
    dns["nameserver-policy"] = { ...exact, ...dns["nameserver-policy"] };
    dns["fake-ip-filter"] = [...dns["fake-ip-filter"], ...all];
    return Object.values(exact).flat();
  };
  let ask = [];
  // 机场没开自己的 DNS 时用我们写的那两个（DATA.dns 里的 proxy-server-nameserver）
  if (theirs.enable === true && (list(theirs["proxy-server-nameserver"]).length || list(theirs.nameserver).length)) {
    const own = list(theirs["proxy-server-nameserver"]).length > 0;
    ask = list(own ? theirs["proxy-server-nameserver"] : theirs.nameserver).map(plain);
    const policy = Object.entries(dict(own ? theirs["proxy-server-nameserver-policy"] : theirs["nameserver-policy"]))
      .filter(([name]) => !lower(name).startsWith("rule-set:")) // 规则集已经去掉了
      .map(([name, to]) => [name, list(to).map(plain)]);
    dns["proxy-server-nameserver"] = ask;
    dns["proxy-server-nameserver-policy"] = { ...DATA.dns["proxy-server-nameserver-policy"], ...Object.fromEntries(policy) };
    dns["default-nameserver"] = [...new Set([...list(theirs["default-nameserver"]).map(plain), ...DATA.dns["default-nameserver"]])];
    ask = [...ask, ...policy.flatMap(([, to]) => to)];
    const port = (/:(\d+)$/.exec(String(theirs.listen || "")) || [])[1];
    if (port && ask.some((x) => isListener(x, port))) {
      ask = [...ask, ...askItself(port, withAliases(names, theirHosts), (name) => serversFor(name, theirs))];
    }
  }
  // 备用机场的节点域名脚本看不到：主机场的写明问主机场的 DNS，其余的（就是备用机场的）问你填的 DNS，没填用我们写的那两个
  let backupHosts = {};
  if (link) {
    const theirPolicy = dns["proxy-server-nameserver-policy"];
    const covered = keyTable(theirPolicy);
    const rest = names.filter((name) => matchKey(covered, name) === undefined);
    dns["proxy-server-nameserver-policy"] = { ...theirPolicy, ...Object.fromEntries(rest.map((name) => [name, dns["proxy-server-nameserver"]])) };
    const typed = 备用机场DNS.split(/[\s,]+/).filter(Boolean).map(plain); // 填了几个就一起问，谁先答用谁
    dns["proxy-server-nameserver"] = typed.length ? typed : DATA.dns["proxy-server-nameserver"];
    // 你填的 hosts 给它们写了别名：和主机场一样，先问内核自己、换成别名，域名和别名都问备用机场的 DNS
    backupHosts = hostsIn(备用机场hosts);
    const entries = Object.keys(backupHosts);
    if (entries.length) {
      askItself(dns.listen ? dns.listen.split(":")[1] : "7874", withAliases(entries, backupHosts), () => dns["proxy-server-nameserver"]);
      for (const name of entries) dns["proxy-server-nameserver-policy"][name] = [dns.listen];
    }
  }
  // hosts 只留查节点用得到的：节点的域名、它们的别名、上面那些 DNS 服务器自己的域名
  const table = keyTable(theirHosts);
  const used = [...withAliases(names, theirHosts), ...ask.map(serverHost).filter(isDomain)].map((name) => matchKey(table, name));
  const hosts = Object.fromEntries(Object.entries(theirHosts).filter(([key]) => used.includes(lower(key))));
  return { dns, hosts: { ...backupHosts, ...hosts } };
}

function isDomain(name) {
  return typeof name === "string" && name !== "" && !name.includes(":") && !/^[\d.]+$/.test(name);
}

// hosts、nameserver-policy 的键 → 原来的写法。键可以用逗号连着写几个；geosite:、rule-set: 这类集合在脚本里判断不了，不算
function keyTable(entries) {
  const table = new Map();
  for (const key of Object.keys(entries)) {
    if (!/^(geosite|rule-set):/i.test(key)) for (const one of key.split(",")) table.set(lower(one), key);
  }
  return table;
}

// 名字对上哪个键（和内核一样：完全相同的最优先，后缀越长越优先；*. 只管一级，+. 连它自己，. 不含它自己）
function matchKey(table, name) {
  const labels = name.split(".");
  const tries = [name, "+." + name];
  for (let i = 1; i < labels.length; i++) {
    const rest = labels.slice(i).join(".");
    tries.push(...(i === 1 ? ["*." + rest] : []), "+." + rest, "." + rest);
  }
  return tries.find((x) => table.has(x));
}

// 这些名字，加上 hosts 给它们写的别名（别名还可以再有别名）
function withAliases(names, hosts) {
  const table = keyTable(hosts);
  const out = [...names];
  for (const name of out) {
    const to = hosts[table.get(matchKey(table, name))];
    out.push(...list(to).map(lower).filter((x) => isDomain(x) && !out.includes(x)));
  }
  return out;
}

// 机场的配置里这个名字该问谁
function serversFor(name, theirs) {
  const policy = dict(theirs["nameserver-policy"]);
  const table = keyTable(policy);
  const key = matchKey(table, name);
  return list(key === undefined ? theirs.nameserver : policy[table.get(key)]);
}

// 地址后面指向机场策略组的部分去掉（那些组已经没有了），h3=true 这类参数留着
function plain(server) {
  const [address, ...rest] = String(server).trim().split("#");
  const params = rest.join("#").split("&").filter((x) => x.includes("="));
  return address + (params.length ? "#" + params.join("&") : "");
}

// 写明直连：不写的话这几次查询也按规则走，会绕回节点自己
function direct(server) {
  const text = plain(server);
  return /^(system|dhcp|rcode|ts)\b/i.test(text) ? text : text + (text.includes("#") ? "&" : "#") + "DIRECT";
}

function serverHost(server) {
  return lower((/^(?:[a-z0-9]+:\/\/)?(\[[^\]]*\]|[^/:?#]+)/i.exec(server) || [])[1]);
}

function isListener(server, port) {
  const [, host, p] = /^(?:(?:udp|tcp):\/\/)?(127(?:\.\d+){3}|localhost|\[::1\]|0\.0\.0\.0)(?::(\d+))?\/?$/i.exec(plain(server).split("#")[0]) || [];
  return host !== undefined && (p || "53") === port;
}
