// 用 node 跑给节点名加后缀的小脚本：照 Loon、Quantumult X、Stash 官方文档给它的变量，看它交回什么。
// 用法：node backup_run.js 脚本.js < 用例.json > 结果.json；用例是下面三种的列表：
//   {loon: {text, type, argument}}、{qx: {content, tag, type}}（dist/backup/backup-parser.js）；
//   {stash: {url, headers, argument, answer: {error, status, data}, saved, full}}（Stash 覆写里的改名脚本；answer 是机场的回答，
//   saved 是以前存在设备上的，full 是存不进去了），结果里多三项：asked 它去下载了什么，told 弹了什么通知，saved 设备上现在存着什么。
const fs = require("fs");
const vm = require("vm");

const code = new vm.Script(fs.readFileSync(process.argv[2], "utf8"), { filename: "backup-parser.js" });
const results = JSON.parse(fs.readFileSync(0, "utf8")).map(({ loon, qx, stash }) => {
  const done = [];
  const asked = [];
  const told = [];
  const saved = new Map(Object.entries(stash?.saved ?? {}));
  const given = loon ? { $resource: loon.text, $resourceType: loon.type, $resourceUrl: "x", $argument: loon.argument } : qx ? { $resource: { ...qx, link: "x" } } : {
    $request: { url: stash.url, method: "GET", headers: stash.headers }, $argument: stash.argument, console: { log() {} },
    $httpClient: { get(request, callback) { asked.push(request); callback(stash.answer.error, { status: stash.answer.status, headers: {} }, stash.answer.data); } },
    $notification: { post(...said) { told.push(said); } },
    $persistentStore: {
      read: (key) => saved.get(key),
      write(value, key) {
        if (stash.full || typeof value !== "string" || !key) throw new Error("存不进去");
        saved.set(key, value);
        return true;
      },
    },
  };
  code.runInNewContext({ ...given, $done: (x) => done.push(x) });
  if (done.length !== 1) throw new Error(`$done 调用了 ${done.length} 次`);
  return stash ? { ...done[0], asked, told, saved: Object.fromEntries(saved) } : done[0];
});
process.stdout.write(JSON.stringify(results));
