// 用 node 跑给节点名加后缀的解析器（dist/backup/backup-parser.js）：照 Loon、Quantumult X 官方示例给它的变量，看它交回什么。
// 用法：node backup_run.js 解析器.js < 用例.json > 结果.json；用例是 {loon: {text, type, argument}} 或 {qx: {content, tag, type}} 的列表。
const fs = require("fs");
const vm = require("vm");

const code = new vm.Script(fs.readFileSync(process.argv[2], "utf8"), { filename: "backup-parser.js" });
const results = JSON.parse(fs.readFileSync(0, "utf8")).map(({ loon, qx }) => {
  const done = [];
  const given = loon ? { $resource: loon.text, $resourceType: loon.type, $resourceUrl: "x", $argument: loon.argument } : { $resource: { ...qx, link: "x" } };
  code.runInNewContext({ ...given, $done: (x) => done.push(x) });
  if (done.length !== 1) throw new Error(`$done 调用了 ${done.length} 次`);
  return done[0];
});
process.stdout.write(JSON.stringify(results));
