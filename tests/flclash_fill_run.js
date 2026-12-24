// 用 node 跑填脚本的小网页（dist/flclash/flclash-fill.html）里的代码：node flclash_fill_run.js < 任务.json > 结果.json
// 任务：{page, steps: [[控件, 值]…]}：值是 {name, text}（选这个文件）、文字（填进去）或 null（点一下）；做完这些步骤以后看页面上是什么样。
const fs = require("fs");
const vm = require("vm");

const { page, steps } = JSON.parse(fs.readFileSync(0, "utf8"));
const seen = {};
const at = (id) => (seen[id] = seen[id] || { value: (new RegExp('id="' + id + '" value="([^"]*)"').exec(page) || ["", ""])[1], textContent: "", hidden: true });
const context = vm.createContext({ document: { getElementById: at }, URL: { createObjectURL: () => "blob:x" }, Blob: class {} });
vm.runInContext(/<script>([\s\S]*)<\/script>/.exec(page)[1], context);
(async () => {
  for (const [id, value] of steps) {
    if (value === null) at(id).onclick();
    else if (typeof value === "string") {
      at(id).value = value;
      if (at(id).oninput) at(id).oninput();
    } else {
      at(id).files = [{ name: value.name, text: async () => value.text }];
      await at(id).onchange();
    }
  }
  fs.writeFileSync(1, JSON.stringify({ say: at("say").textContent, done: !at("result").hidden, text: at("text").value, name: at("save").download,
    typed: Object.fromEntries(vm.runInContext("FIELDS", context).map((x) => [x, at(x).value])) }));
})();
