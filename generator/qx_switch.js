const HOLDER = "·无可用节点"; // 占位节点的名字都这样结尾：连不上的，不算节点
const KEY = "jiakuan-switch"; // 记在这台设备上：哪几个组是小脚本换的，换之前你点的是哪个
const isNode = (name) => !name.endsWith(HOLDER);
// 0 普通，1 家宽，2 蜂窝，3 星链；几档的词都有的，算后面那档
const tier = (name) => TIERS.reduce((at, words, i) => (words.some((x) => name.includes(x)) ? i + 1 : at), 0);

run().catch((e) => console.log("这次没有测：" + (e.message || e.error))).then(() => $done());

async function run() {
  // 手机自己没有网的时候，节点全都测不通：先不走节点连一次，连不上就等下一次
  await $task.fetch({ url: ONLINE, opts: { policy: "direct" } });
  const state = await ask("get_policy_state"); // { 组名: [组名, 它选的, 它选的又选的……] }
  const groups = await ask("get_customized_policy", Object.keys(GROUPS));
  const used = Object.values(state).flatMap((chain) => chain.slice(1));
  const saved = JSON.parse($prefs.valueForKey(KEY) || "{}");
  for (const group in GROUPS) {
    const now = (state[group] || [])[1] || HOLDER;
    // 没有别的组用到的组不测（省电；PayPal 也这样，它用的节点挂了就不换）；还停在占位上的（刚导入、没点过）先挑好一个
    if (!groups[group] || (isNode(now) && !used.includes(group))) continue;
    try {
      saved[group] = await keep(group, now, groups[group].candidates, saved[group]);
    } catch (e) {
      console.log(e.message);
    }
  }
  $prefs.setValueForKey(JSON.stringify(saved), KEY);
}

// 一个组：你点的那个能用就用它；它和现在用的都连着两次测不通，才在这个组里换；一个能用的都没有就不动，还是连不上
async function keep(group, now, candidates, last) {
  const yours = last && last.now === now ? last.yours : now; // 和上次换成的不一样：你自己又点过了
  const region = new RegExp(SURE[GROUPS[group]], "iu");
  const nodes = candidates.filter(isNode);
  const first = [yours, now].filter((x) => nodes.includes(x));
  const rest = nodes.filter((x) => region.test(x)).sort((a, b) => tier(a) - tier(b));
  const good = (await firstAlive(first)) || (await firstAlive([...first, ...rest]));
  if (!good) console.log(`${group}：没有换，这个组的 ${nodes.length} 个节点一个都不通`);
  if (good && good !== now) {
    await ask("set_policy_state", { [group]: good });
    console.log(`${group}：${now} → ${good}`);
  }
  return (good || now) === yours ? undefined : { yours, now: good || now };
}

// 照先后一次测十个，返回第一个能用的
async function firstAlive(names) {
  const all = [...new Set(names)];
  for (let i = 0; i < all.length; i += 10) {
    const some = all.slice(i, i + 10);
    const ms = await ask("url_latency_benchmark", some); // { 节点: [连上的毫秒, 打开测试网页的毫秒] }，-1 是不通
    const good = some.find((x) => ms[x] && ms[x][1] > 0);
    if (good) return good;
  }
}

async function ask(action, content) {
  const { ret, error } = await $configuration.sendMessage({ action, content });
  if (error) throw new Error(`${action}：${error}`);
  return ret;
}
