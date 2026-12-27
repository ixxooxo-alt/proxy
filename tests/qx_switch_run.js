// 用 node 跑圈叉自动换节点的小脚本（dist/quantumultx/quantumultx-jiakuan.js）：照官方 mcp-script-manual.md 给它 $configuration、$task、$prefs，
// 记下它问了什么、把哪个组改成了什么。用法：node qx_switch_run.js 脚本.js < 用例.json > 结果.json
//   用例 {groups: {组: [成员]}, picks: {组: 选的}, runs: [{click, dead, flaky, offline, refuse}]}：一次一次地跑，组的选择、存下来的东西留到下一次；
//   click 是这次跑之前你点的，dead 是这次不通的节点，flaky 是头一次测不通、再测就通的，offline 是手机没有网，refuse 是圈叉不答应的那几样。
//   结果一次一条 {picks, set, tested, asked, said}。
const fs = require("fs");
const vm = require("vm");

const code = new vm.Script(fs.readFileSync(process.argv[2], "utf8"), { filename: "quantumultx-jiakuan.js" });
const { groups, picks, runs } = JSON.parse(fs.readFileSync(0, "utf8"));
const kept = new Map();

async function once({ click = {}, dead = [], flaky = [], offline = false, refuse = [] }) {
  Object.assign(picks, click);
  const got = { set: [], tested: [], asked: [], said: [] };
  const again = new Set(flaky);
  const chain = (name) => (groups[name] ? [name, ...chain(picks[name])] : [name]);
  const answer = {
    get_policy_state: () => Object.fromEntries(Object.keys(groups).map((x) => [x, chain(x)])),
    get_customized_policy: (names) => Object.fromEntries(names.filter((x) => groups[x]).map((x) => [x, { type: "static", candidates: groups[x] }])),
    url_latency_benchmark(names) {
      got.tested.push([...names]);
      return Object.fromEntries(names.map((x) => [x, dead.includes(x) || x.endsWith("·无可用节点") || again.delete(x) ? [-1, -1] : [30, 90]]));
    },
    set_policy_state(change) {
      for (const [group, name] of Object.entries(change)) {
        if (!groups[group].includes(name)) throw new Error(`${group} 里没有 ${name}`);
        picks[group] = name;
        got.set.push([group, name]);
      }
      return answer.get_policy_state();
    },
  };
  await new Promise((end, wrong) => {
    let ended = 0;
    code.runInNewContext({
      console: { log: (text) => got.said.push(text) },
      $configuration: {
        async sendMessage({ action, content }) {
          if (ended) wrong(new Error("$done 以后还在问"));
          return refuse.includes(action) ? { error: "不答应" } : { ret: JSON.parse(JSON.stringify(answer[action](content))) };
        },
      },
      $task: {
        async fetch(request) {
          got.asked.push(request);
          if (offline) throw { error: "没有网" };
          return { statusCode: 204, headers: {} };
        },
      },
      $prefs: { valueForKey: (key) => kept.get(key), setValueForKey: (value, key) => Boolean(kept.set(key, value)) },
      $done(...given) {
        ended += 1;
        if (ended > 1 || given.length) wrong(new Error("$done 要正好调用一次，什么都不交"));
        setTimeout(end, 5);
      },
    });
  });
  return { ...got, picks: { ...picks } };
}

(async () => {
  const out = [];
  for (const run of runs) out.push(await once(run));
  process.stdout.write(JSON.stringify(out));
})();
