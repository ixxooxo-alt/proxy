// 节点名后面加上机场的名字（Loon、Quantumult X 共用的解析器）。
// 统一源版本 2026.12.25-1；由统一源生成，请勿手工修改。
// 两个机场的节点名一样时分不清谁是谁：把你填的名字加在后面，“台湾 05 家宽”变成“台湾 05 家宽·A”，别的一个字都不改；没填就原样不动。
// 名字里别带地区名、“家宽”这类字（例如“香港云”）：节点是按名字分组的，会分错。
// 不联网、不保存、不往外发任何东西；不含订阅、节点。
// Loon：装同一目录的 backup-loon-1.plugin、backup-loon-2.plugin，用法写在它们的说明里。
// Quantumult X：在配置文件的 [general] 里加一行 resource_parser_url=https://raw.githubusercontent.com/ixxooxo-alt/proxy/main/dist/backup/backup-parser.js；
//   两个机场的订阅标签各写自己的名字，打开资源解析器（opt-parser=true）。
const CODE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";

// Loon 给的是订阅的文字（$resourceType 是 1 表示节点），机场的名字填在插件的参数里；
// Quantumult X 给的是 { content, tag, type, … }，机场的名字就是订阅的标签。改好的交给 $done
const inLoon = typeof $resource === "string";
const given = inLoon ? $resource : String($resource.content || "");
const isNodes = inLoon ? Number($resourceType) === 1 : !/^(?:filter|rewrite)/i.test($resource.type || "");
const airport = String((inLoon ? typedName() : $resource.tag) || "").trim();
const SUFFIX = "·" + airport;
const made = isNodes && airport ? addSuffix(given) : given;
$done(inLoon ? made : { content: made });

// Loon：插件的参数是 { name }；直接写在订阅那一行里的 argument="name=A" 是文字
function typedName() {
  const typed = typeof $argument === "undefined" ? null : $argument;
  return typeof typed === "string" ? typed.replace(/^name=/, "") : typed && typed.name;
}

function addSuffix(text) {
  let lines = text.replace(/^\uFEFF/, "").split(/\r?\n/); // 有的文件开头带一个看不见的记号（BOM）
  if (/^[\w+/=\s-]+$/.test(text)) { // 整份 Base64 的订阅：解开再改
    const plain = attempt(() => fromBase64(text), "");
    if (/[:=]/.test(plain)) lines = plain.split(/\r?\n/);
  }
  // Loon 可能再次交来上轮的解析结果。整批已带当前后缀才保持原样，
  // 逐个跳过会把同批的“甲”和“甲·A”变成同一个名字。
  let seen = false, allNamed = true;
  function track(named) {
    seen = true;
    if (!named) allNamed = false;
  }
  function tagged(name) {
    track(String(name).endsWith(SUFFIX));
    return name + SUFFIX;
  }
  const finish = (made) => inLoon && seen && allNamed ? lines.join("\n") : made;
  const clash = (inLoon ? loonYamlNames : renameNodes)(lines.join("\n"), SUFFIX, track); // 有的机场同一个链接，有时发 Loon 格式，有时发 Clash 格式
  if (clash) return finish(clash);
  let section = "proxy"; // Loon 的订阅可以分段：只改 [Proxy] 里的，[DNS]、[Host] 原样
  const made = lines.map((line) => {
    const head = /^\s*\[([^\]]+)\]\s*$/.exec(line);
    if (head) section = head[1].trim().toLowerCase();
    if (head || section !== "proxy" || /^\s*(?:$|#|;|\/\/)/.test(line)) return line;
    const row = inLoon && !/^\s*[a-z][a-z0-9+.-]*:\/\//i.test(line) ? line : line.trim();
    return attempt(() => rename(row, tagged, track), line);
  }).join("\n");
  return finish(made);
}

function rename(line, tagged, track) {
  const [, scheme, body] = /^([a-z][a-z0-9+.-]*):\/\/(.*)$/i.exec(line) || [];
  if (!scheme) {
    // 原生节点的等号左侧才是名字，字段里即使含有 tag= 也应原封不动。
    const native = /^[^=]*[^=\s](?=\s*=\s*[a-z][\w-]*\s*,)/i;
    if (inLoon && native.test(line)) return line.replace(native, tagged);
    if (inLoon && !/^\s*[a-z][\w-]*\s*=\s*[^,\s]+:\d+\s*,/i.test(line)) return line;
    const tag = /,\s*tag\s*=\s*[^,]*[^,\s]/i; // Quantumult X：协议=主机:端口, …, tag=名字
    if (tag.test(line)) return line.replace(tag, tagged);
    return line.replace(native, tagged); // Loon：名字 = 协议, …
  }
  if (/^vmess$/i.test(scheme) && /^[\w+/=-]+$/.test(body)) { // 名字在 Base64 的 JSON 里
    const node = JSON.parse(fromBase64(body));
    return "vmess://" + toBase64(JSON.stringify({ ...node, ps: tagged(node.ps || node.add) }));
  }
  if (/^ssr$/i.test(scheme)) { // 名字在 Base64 里的 remarks，也是 Base64
    const named = fromBase64(body).replace(/([?&]remarks=)([^&]*)/, (_, key, name) => key + forUrl(toBase64(tagged(fromBase64(name)))));
    return "ssr://" + forUrl(toBase64(named));
  }
  if (!line.includes("#")) return line;
  const suffix = encodeURIComponent(SUFFIX);
  track(line.endsWith(suffix) || line.endsWith(SUFFIX));
  return line + suffix; // 其余的链接：名字在 # 后面，一直到行尾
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

// Loon 接收的 Clash 文本只允许改 proxies 列表各项的第一层 name。
// 支持分行的节点、单行映射和同一行的映射列表。先收齐每个名字的位置，再一次改写。
// 每行内部的引号、方括号、花括号会影响逗号的位置。遇到这里不支持的写法，整份交回原文。
function loonYamlNames(text, suffix, onName) {
  const lines = text.split("\n");
  const header = /^(?:proxies|"proxies"|'proxies')[ \t]*:[ \t]*/;
  const first = lines.findIndex((s) => !/^\s*(?:#|$)/.test(s));
  if (first < 0) return "";
  const document = /^\s*\{/.test(lines[first]);
  const at = document ? first : lines.findIndex((s) => header.test(s));
  if (at < 0) return lines.some((s) => header.test(s.trimStart())) ? text : "";
  if (lines.some((s, i) => i !== at && (document ? !/^\s*(?:#|$)/.test(s) : header.test(s)))) return text;
  const quote = (s) => JSON.stringify(s).slice(1, -1);
  const extra = quote(suffix);
  const edits = [];
  const key = /^(?:name|"name"|'name')[ \t]*:[ \t]*/;
  function name(i, pos, value) {
    const raw = value.trimEnd();
    if (!raw || /^[&*!>|@%`{}[\],#]/.test(raw)) return false;
    let encoded;
    if (raw[0] === '"') {
      if (!/^"(?:[^"\\]|\\.)*"$/.test(raw)) return false;
      encoded = raw.slice(1, -1);
    } else if (raw[0] === "'") {
      if (!/^'(?:[^']|'')*'$/.test(raw)) return false;
      encoded = quote(raw.slice(1, -1).replace(/''/g, "'"));
    } else {
      encoded = quote(raw);
    }
    if (!encoded) return false;
    edits.push({ i, pos, end: pos + raw.length, encoded });
    return true;
  }
  // 只在这一层的逗号处断开。单引号用两个单引号转义，双引号用反斜杠。
  function scan(s) {
    const result = [], stack = [];
    let start = 0, end = s.length, q = "", previous = "";
    for (let n = 0; n < s.length; n++) {
      const c = s[n];
      if (q) {
        if (q === '"' && c === "\\") n++;
        else if (q === "'" && c === "'" && s[n + 1] === "'") n++;
        else if (c === q) q = "";
      } else if ((c === '"' || c === "'") && (!previous || /[,:{\[]/.test(previous))) q = c;
      else if (c === "{" || c === "[") stack.push(c === "{" ? "}" : "]");
      else if (c === "}" || c === "]") { if (stack.pop() !== c) return null; }
      else if (c === "#" && (!n || /\s/.test(s[n - 1]))) {
        end = n;
        break;
      }
      else if (c === "," && !stack.length) {
        result.push(start);
        start = n + 1;
      }
      if (!/\s/.test(c)) previous = c;
    }
    if (q || stack.length) return null;
    result.push(start);
    return { result, end };
  }
  function parts(s) {
    const split = scan(s);
    if (!split || split.end !== s.length) return null;
    const { result } = split;
    return result.map((offset, j) => {
      const section = s.slice(offset, j + 1 < result.length ? result[j + 1] - 1 : s.length);
      const field = section.trimStart();
      return [offset + section.length - field.length, field.trimEnd()];
    });
  }
  function flow(i, pos, item) {
    if (!item.startsWith("{") || !item.endsWith("}")) return false;
    const fields = parts(item.slice(1, -1));
    if (!fields) return false;
    const before = edits.length;
    for (const [offset, field] of fields) {
      const m = key.exec(field);
      if (m && !name(i, pos + 1 + offset + m[0].length, field.slice(m[0].length))) return false;
    }
    return edits.length === before + 1;
  }
  function noComment(s) {
    // 单行流式集合以最外层括号结束。带引号的标量内可以有空格和井号。
    if (/^[\[{'"]/.test(s)) {
      const split = scan(s);
      return split ? s.slice(0, split.end).trimEnd() : "";
    }
    const k = s.search(/\s#/);
    return (k < 0 ? s : s.slice(0, k)).trimEnd();
  }
  let prefix, rest;
  if (document) {
    // 整份映射也可只占一行。只取最外层唯一的 proxies，保留其前后所有字段。
    const row = lines[at].trimStart();
    const mapping = noComment(row);
    if (!mapping.endsWith("}")) return text;
    const fields = parts(mapping.slice(1, -1));
    if (!fields) return text;
    const found = fields.filter(([, field]) => header.test(field));
    if (found.length !== 1) return text;
    const [[offset, field]] = found;
    const start = header.exec(field)[0].length;
    prefix = lines[at].length - row.length + 1 + offset + start;
    rest = field.slice(start);
    if (!rest.startsWith("[")) return text;
  } else {
    prefix = header.exec(lines[at])[0].length;
    rest = lines[at].slice(prefix);
  }
  if (rest && !rest.startsWith("#")) {
    const list = noComment(rest);
    if (!list.startsWith("[") || !list.endsWith("]")) return text;
    const items = parts(list.slice(1, -1));
    if (!items || !items.every(([offset, item]) => flow(at, prefix + 1 + offset, item))) return text;
  } else {
    let edge, column, count = 0, inFlow = false, afterName = false;
    for (let i = at + 1; i < lines.length; i++) {
      const line = lines[i];
      if (/^\s*(?:#|$)/.test(line)) continue;
      if (/^(?:---|\.\.\.)(?:\s|$)/.test(line)) return text;
      if (/^[^\s-]/.test(line)) break;
      const indent = /^ */.exec(line)[0].length;
      const dash = /^( *)-(?: +|$)/.exec(line);
      let pos = indent;
      if (dash && (edge === undefined || indent === edge)) {
        if (edits.length !== count) return text;
        edge = indent;
        count++;
        column = undefined;
        afterName = false;
        pos = dash[0].length;
        const first = line.slice(pos);
        inFlow = first.startsWith("{");
        if (inFlow) {
          if (!flow(i, pos, noComment(first))) return text;
          continue;
        }
        if (!first || first.startsWith("#")) continue;
      } else if (!count || inFlow || indent <= edge) return text;
      if (column === undefined) column = pos;
      if (pos < column) return text;
      if (pos !== column) {
        // name 后再缩进可能是跨行名字。只改首行会破坏原文。
        if (afterName) return text;
        continue;
      }
      const field = line.slice(pos);
      const top = /^(?:[\w.-]+|"[^"]+"|'[^']+')\s*:(?:\s+|$)/.exec(field);
      if (!top) return text;
      const value = field.slice(top[0].length);
      if (/^[\[{'"]/.test(value) && !noComment(value)) return text;
      const m = key.exec(field);
      afterName = !!m;
      if (m && !name(i, pos + m[0].length, noComment(field.slice(m[0].length)))) return text;
    }
    if (edits.length !== count) return text;
  }
  if (!edits.length) return text;
  const made = lines.slice();
  let last = -1, cursor = 0, chunks;
  for (const { i, pos, end, encoded } of edits) {
    if (onName) onName(encoded.endsWith(extra));
    if (i !== last) {
      if (last >= 0) made[last] = chunks.join("") + lines[last].slice(cursor);
      last = i;
      chunks = [];
      cursor = 0;
    }
    chunks.push(lines[i].slice(cursor, pos), '"', encoded, extra, '"');
    cursor = end;
  }
  made[last] = chunks.join("") + lines[last].slice(cursor);
  return made.join("\n");
}

// 每个节点的名字后面加上 suffix，别的一个字都不动；一个节点都没有时交回空的
function renameNodes(text, suffix, onName) {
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
    if (onName) onName(bare.endsWith(inQuotes(suffix)));
    return before + '"' + bare + inQuotes(suffix) + '"' + after.slice(old.length);
  });
  return edge === undefined ? "" : lines.join("\n");
}
