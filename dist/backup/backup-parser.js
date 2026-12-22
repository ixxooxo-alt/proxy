// 备用机场加前缀（Loon、Quantumult X 共用的解析器）。
// 统一源版本 2026.12.22-8；由统一源生成，请勿手工修改。
// 两个机场的节点名一样时分不清谁是谁：给备用机场的每个节点名前面加上“备用·”，别的一个字都不改。
// 不联网、不保存、不往外发任何东西；不含订阅、节点。
// Loon：装同一目录的 backup-loon.plugin，再给备用机场那条订阅选上它。
// Quantumult X：在配置文件的 [general] 里加一行 resource_parser_url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/main/dist/backup/backup-parser.js，
//   备用机场的订阅标签写“备用机场”、打开资源解析器（opt-parser=true）；标签不是“备用”开头的订阅原样不动。
const PREFIX = "备用·";
const CODE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Loon 给的是订阅的文字（$resourceType 是 1 表示节点），Quantumult X 给的是 { content, tag, … }；改好的交给 $done
const inLoon = typeof $resource === "string";
const given = inLoon ? $resource : String($resource.content || "");
const mine = inLoon ? Number($resourceType) === 1 : /^备用/.test($resource.tag || "");
const made = mine ? addPrefix(given) : given;
$done(inLoon ? made : { content: made });

function addPrefix(text) {
  let lines = text.split(/\r?\n/);
  if (/^[\w+/=\s-]+$/.test(text)) { // 整份 Base64 的订阅：解开再改
    const plain = attempt(() => fromBase64(text), "");
    if (/[:=]/.test(plain)) lines = plain.split(/\r?\n/);
  }
  let section = "proxy"; // Loon 的订阅可以分段：只改 [Proxy] 里的，[DNS]、[Host] 原样
  return lines.map((line) => {
    const head = /^\s*\[([^\]]+)\]\s*$/.exec(line);
    if (head) section = head[1].trim().toLowerCase();
    if (head || section !== "proxy" || /^\s*(?:$|#|;|\/\/)/.test(line)) return line;
    return attempt(() => rename(line.trim()), line);
  }).join("\n");
}

function rename(line) {
  const [, scheme, body] = /^([a-z][a-z0-9+.-]*):\/\/(.*)$/i.exec(line) || [];
  if (!scheme) {
    const tag = /,\s*tag\s*=\s*/i; // Quantumult X：协议=主机:端口, …, tag=名字
    if (tag.test(line)) return line.replace(tag, (x) => x + PREFIX);
    return /=\s*[a-z][\w-]*\s*,/i.test(line) ? PREFIX + line : line; // Loon：名字 = 协议, …
  }
  if (/^vmess$/i.test(scheme) && /^[\w+/=-]+$/.test(body)) { // 名字在 Base64 的 JSON 里
    const node = JSON.parse(fromBase64(body));
    return "vmess://" + toBase64(JSON.stringify({ ...node, ps: PREFIX + (node.ps || node.add) }));
  }
  if (/^ssr$/i.test(scheme)) { // 名字在 Base64 里的 remarks，也是 Base64
    const named = fromBase64(body).replace(/([?&]remarks=)([^&]*)/, (_, key, name) => key + forUrl(toBase64(PREFIX + fromBase64(name))));
    return "ssr://" + forUrl(toBase64(named));
  }
  return line.replace("#", "#" + encodeURIComponent(PREFIX)); // 其余的链接：名字在 # 后面
}

function attempt(make, otherwise) {
  try {
    return make();
  } catch (e) {
    return otherwise; // 认不出来的原样留着：节点照样能用，只是没有前缀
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
