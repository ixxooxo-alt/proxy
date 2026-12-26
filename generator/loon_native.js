// 只供单独生成的 Loon 脚本使用。输入是上一步已改过名字的文本。
// 这里只接受一个 proxies 列表和明确支持的字段。解析、校验或映射有一项失败就保留原脚本的输出。
// 不生成 DNS、策略、订阅或脚本段，不读取外部资源。
function loonNativeFormat(text, suffix) {
  if (text.length > 4 * 1024 * 1024 || !/^(?:proxies|"proxies"|'proxies') *:|^ *\{/m.test(text)) return text;
  const invalid = () => { throw new Error("unsupported subscription form"); };
  const expect = (x) => { if (!x) invalid(); };
  const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);
  const dict = () => Object.create(null);
  const map = (v) => !!v && typeof v === "object" && !Array.isArray(v);
  function keys(o, allowed) {
    expect(map(o) && Object.keys(o).every(k => allowed.includes(k)));
  }
  function put(o, k, value) {
    expect(typeof k === "string" && /^[A-Za-z][A-Za-z0-9-]{0,47}$/.test(k) && !own(o, k));
    expect(k !== "constructor" && k !== "prototype");
    o[k] = value;
  }
  function scalar(s) {
    expect(s.length > 0 && s.length < 16384);
    if (s[0] === '"') {
      const v = JSON.parse(s);
      expect(typeof v === "string");
      return v;
    }
    if (s[0] === "'") {
      expect(/^'(?:[^']|'')*'$/.test(s));
      return s.slice(1, -1).replace(/''/g, "'");
    }
    if (s === "true" || s === "false") return s === "true";
    expect(!/^[&*!>|@%?{}\[\],#:]|:\s|[\x00-\x1f]|^(?:null|~|yes|no|on|off)$/i.test(s));
    return s;
  }

  // Split inside a single-line collection. Commas in quotes and inner collections are data.
  function scan(s, split) {
    const pieces = [], ends = [];
    let from = 0, quote = "", prev = "", end = s.length;
    for (let i = 0; i < s.length; i++) {
      const c = s[i];
      if (quote) {
        if (quote === '"' && c === "\\") i++;
        else if (quote === "'" && c === "'" && s[i + 1] === "'") i++;
        else if (c === quote) quote = "";
      } else if ((c === '"' || c === "'") && (!prev || /[:,{\[]/.test(prev))) quote = c;
      else if (c === "{" || c === "[") {
        expect(ends.length < 8);
        ends.push(c === "{" ? "}" : "]");
      } else if (c === "}" || c === "]") expect(ends.pop() === c);
      else if (c === "#" && (i === 0 || s[i - 1] === " ")) {
        expect(!ends.length);
        end = i;
        break;
      } else if (split && c === "," && !ends.length) {
        pieces.push(s.slice(from, i).trim());
        from = i + 1;
      }
      if (c !== " ") prev = c;
    }
    expect(!quote && !ends.length);
    pieces.push(s.slice(from, end).trim());
    return pieces;
  }
  function field(line) {
    const m = /^([A-Za-z][A-Za-z0-9-]*|"[A-Za-z][A-Za-z0-9-]*"|'[A-Za-z][A-Za-z0-9-]*') *: *(.*)$/.exec(line);
    expect(m);
    return [scalar(m[1]), m[2]];
  }
  function flow(raw, level) {
    expect(level <= 6 && raw.length > 0);
    if (raw[0] === "[") {
      expect(raw.endsWith("]"));
      return scan(raw.slice(1, -1), true).map(s => flow(s, level + 1));
    }
    if (raw[0] === "{") {
      expect(raw.endsWith("}"));
      const out = dict();
      for (const entry of scan(raw.slice(1, -1), true)) {
        const [key, value] = field(entry);
        put(out, key, flow(value, level + 1));
      }
      return out;
    }
    return scalar(raw);
  }
  const lines = [];
  for (const raw of text.split("\n")) {
    if (/^ *(?:#|$)/.test(raw)) continue;
    expect(!/[\t\r\u0085\u2028\u2029]/.test(raw) && raw.length <= 1024 * 1024);
    const s = raw.trimStart();
    expect(/^ *$/.test(raw.slice(0, raw.length - s.length)));
    const code = scan(s, false)[0];
    expect(code && lines.length < 100000);
    lines.push([raw.length - s.length, code]);
  }
  expect(lines.length && lines[0][0] === 0);
  function block(rows, depth) {
    const mapValue = dict();
    expect(rows.length && depth < 5);
    const column = rows[0][0];
    for (let i = 0; i < rows.length;) {
      const [pad, line] = rows[i++];
      expect(column === pad);
      const [key, value] = field(line);
      if (value) put(mapValue, key, flow(value, depth));
      else {
        const start = i;
        while (i < rows.length && rows[i][0] > column) i++;
        put(mapValue, key, block(rows.slice(start, i), depth + 1));
      }
    }
    return mapValue;
  }
  let nodes;
  if (lines[0][1][0] === "{") {
    expect(lines.length === 1);
    const top = flow(lines[0][1], 0);
    keys(top, ["proxies"]);
    nodes = top.proxies;
  } else {
    const [tag, value] = field(lines[0][1]);
    expect(tag === "proxies");
    if (value) {
      expect(lines.length === 1);
      nodes = flow(value, 0);
    } else {
      expect(lines.length > 1);
      const edge = lines[1][0];
      nodes = [];
      for (let i = 1; i < lines.length;) {
        const [pad, line] = lines[i++];
        const dash = /^-(?: +|$)/.exec(line);
        expect(pad === edge && dash);
        const head = line.slice(dash[0].length);
        const start = i;
        while (i < lines.length && lines[i][0] > edge) i++;
        const body = lines.slice(start, i);
        if (head[0] === "{") {
          expect(!body.length);
          nodes.push(flow(head, 0));
        } else {
          if (head) body.unshift([edge + dash[0].length, head]);
          nodes.push(block(body, 0));
        }
      }
    }
  }
  expect(Array.isArray(nodes) && nodes.length > 0 && nodes.length <= 4096);
  const names = new Set();
  function safe(s) {
    expect(typeof s === "string" && s.length > 0 && s === s.trim() &&
           !/[\x00-\x1f\x7f-\x9f\u2028\u2029\\"]/.test(s));
    encodeURIComponent(s);
    return s;
  }
  function hostname(s) {
    expect(safe(s).length <= 253 && s.split(".").every(label =>
      /^[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?$/.test(label)));
    return s;
  }
  function quoted(s) { return '"' + safe(s) + '"'; }
  function convert(node) {
    const common = ["name", "type", "server", "port", "udp"];
    const tls = ["sni", "skip-cert-verify"];
    expect(map(node));
    const name = safe(node.name);
    expect(name.endsWith(suffix) && name.length > suffix.length && name.length < 256);
    expect(!/[,=]|^(?:[#;\[]|\/\/)/.test(name) && !names.has(name));
    names.add(name);
    const server = hostname(node.server);
    expect(typeof node.port === "string" && /^[1-9]\d{0,4}$/.test(node.port) && Number(node.port) <= 65535);
    const parts = ["", server, node.port];
    function strictTls(key) {
      expect(!own(node, "skip-cert-verify") || node["skip-cert-verify"] === false);
      if (own(node, key)) parts.push("sni=" + hostname(node[key]));
      parts.push("skip-cert-verify=false");
    }
    if (node.type === "ss") {
      keys(node, [...common, "cipher", "password"]);
      expect(["aes-128-gcm", "aes-256-gcm", "chacha20-ietf-poly1305"].includes(node.cipher));
      parts[0] = "Shadowsocks";
      parts.push(node.cipher, quoted(node.password));
    } else if (node.type === "anytls" || node.type === "trojan") {
      keys(node, [...common, ...tls, "password"]);
      parts[0] = node.type === "anytls" ? "AnyTLS" : "Trojan";
      parts.push(quoted(node.password));
      strictTls("sni");
    } else if (node.type === "vmess") {
      keys(node, [...common, "uuid", "cipher", "alterId", "tls", "network", "ws-opts", "servername", "skip-cert-verify"]);
      expect(/^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(safe(node.uuid)));
      expect(["auto", "aes-128-gcm", "chacha20-ietf-poly1305"].includes(node.cipher));
      expect(!own(node, "alterId") || node.alterId === "0");
      const network = own(node, "network") ? node.network : "tcp";
      expect(["tcp", "ws"].includes(network));
      parts[0] = "VMess";
      parts.push(node.cipher, quoted(node.uuid), "transport=" + network, "alterId=0");
      if (own(node, "ws-opts")) {
        const ws = node["ws-opts"];
        expect(network === "ws");
        keys(ws, ["path", "headers"]);
        if (own(ws, "path")) {
          expect(/^\/[^,\s#]*$/.test(safe(ws.path)));
          parts.push("path=" + ws.path);
        }
        if (own(ws, "headers")) {
          keys(ws.headers, ["Host"]);
          parts.push("host=" + hostname(ws.headers.Host));
        }
      }
      expect(!own(node, "tls") || typeof node.tls === "boolean");
      parts.push("over-tls=" + (node.tls === true));
      if (node.tls === true) strictTls("servername");
      else expect(!own(node, "servername") && !own(node, "skip-cert-verify"));
    } else invalid();
    if (own(node, "udp")) {
      expect(typeof node.udp === "boolean");
      parts.push("udp=" + node.udp);
    }
    return name + " = " + parts.join(",");
  }
  return "[Proxy]\n" + nodes.map(convert).join("\n") + "\n";
}
