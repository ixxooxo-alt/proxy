// 用 node 跑 FlClash 的扩展脚本：node flclash_run.js <脚本.js> < 机场配置的数组.json > 结果的数组.json
// 和 FlClash 0.9.7 一样只调用 main(配置)；脚本报错时这一项的结果是 {"error": 说明}。
const fs = require("fs");
const vm = require("vm");

const context = vm.createContext({ console });
vm.runInContext(fs.readFileSync(process.argv[2], "utf8"), context);
const main = vm.runInContext("main", context);
const copy = (x) => JSON.parse(JSON.stringify(x));
const out = JSON.parse(fs.readFileSync(0, "utf8")).map((config) => {
  try {
    return copy(main(copy(config)));
  } catch (e) {
    return { error: String((e && e.message) || e) };
  }
});
fs.writeFileSync(1, JSON.stringify(out));
