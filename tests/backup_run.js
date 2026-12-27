// 用 node 跑给节点名加后缀的小脚本：照 Loon、Quantumult X、Stash 官方文档给它的变量，看它交回什么。
// 用法：node backup_run.js 脚本.js < 用例.json > 结果.json；用例是下面三种的列表：
//   {loon: {text, type, argument, answer, saved}}、{qx: {content, tag, type}}（dist/backup/backup-parser.js）；
//   {stash: {url, headers, argument, answer: {error, status, data}, saved, full, meanwhile}}（Stash 覆写里的改名脚本）。
//   answer 是机场的回答（写成一串的，一次用一个；Loon 的不写就是链接关着，403；写了的，结果是 {made, asked, saved}），
//   saved 是以前存在设备上的，full 是存不进去了，meanwhile 是下载的时候，同时来取的另一个刚存下的；
//   asked 是它去下载了什么，told 弹了什么通知，said 日志里写了什么，saved 设备上现在存着什么。
const fs = require("fs");
const vm = require("vm");

const code = new vm.Script(fs.readFileSync(process.argv[2], "utf8"), { filename: "backup-parser.js" });
const results = JSON.parse(fs.readFileSync(0, "utf8")).map(({ loon, qx, stash }) => {
  const done = [];
  const asked = [];
  const told = [];
  const said = [];
  const { full, saved: before } = loon || stash || {};
  const answers = [(loon || stash || {}).answer ?? { status: 403 }].flat();
  const saved = new Map(Object.entries(before ?? {}));
  const net = {
    $httpClient: {
      get(request, callback) {
        const { error, status, data, headers = {} } = answers[Math.min(asked.push(request), answers.length) - 1];
        Object.entries(stash?.meanwhile ?? {}).forEach(([key, value]) => saved.set(key, value));
        callback(error, { status, headers }, data);
      },
    },
    $persistentStore: {
      read: (key) => saved.get(key),
      write(value, key) {
        if (loon && value === undefined) return saved.delete(key); // Loon 官方文档：写 undefined 是删掉
        if (full || typeof value !== "string" || !key) throw new Error("存不进去");
        saved.set(key, value);
        return true;
      },
    },
  };
  const given = loon ? { ...net, $resource: loon.text, $resourceType: loon.type, $resourceUrl: "https://airport.example/sub", $argument: loon.argument }
    : qx ? { $resource: { ...qx, link: "x" } } : {
      ...net, $request: { url: stash.url, method: "GET", headers: stash.headers }, $argument: stash.argument, console: { log(text) { said.push(text); } },
      $notification: { post(...said) { told.push(said); } },
    };
  const last = code.runInNewContext({ ...given, $done: (x) => (done.push(x), x) });
  if (done.length !== 1) throw new Error(`$done 调用了 ${done.length} 次`);
  // 圈叉的解析脚本，官方手册（mcp-script-manual.md 的 Other scripts）写明：结果是整个脚本最后一句的值，$done 后面不能再有别的
  if (qx && last !== done[0]) throw new Error("圈叉：$done 后面还有别的语句，交回去的就不是它了");
  if (loon?.answer) return { made: done[0], asked, saved: Object.fromEntries(saved) };
  return stash ? { ...done[0], asked, told, said, saved: Object.fromEntries(saved) } : done[0];
});
process.stdout.write(JSON.stringify(results));
