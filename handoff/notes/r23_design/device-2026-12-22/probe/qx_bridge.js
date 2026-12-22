/**
 * 真机测试用的转接脚本：让同一个 Wi-Fi 里的电脑能读 Quantumult X 的策略组、切换选择、指定从哪个组打开测试网页。
 * 配合同一个目录里的 qx_probe.py 用。测完把 [http_backend] 里引用它的那一行删掉。
 *
 * 只做这几件事：读运行模式、读策略组、切换策略组、给节点测延迟、清 DNS 缓存、打开三个固定的 /cdn-cgi/trace 网页。
 * 只回组名、节点名、出口国家和用时。不读节点的地址和密码（不调用 get_server_description），不回 IP，不碰别的网页。
 *
 * [http_backend]
 * http://<电脑的地址>:8000/qx_bridge.js, tag=真机测试, path=^/t/, enabled=true
 * App 里还要打开“风车 → 工具&分析 → HTTP Backend”的开关，监听地址改成 0.0.0.0（BoxJs 的文档这样写，菜单名没核对过），别的设备才连得上。
 *
 * 写法照官方仓库 crossutility/Quantumult-X 的 sample-backend.js、sample-configuration-api.js、sample-fetch-opts-policy.js、
 * sample-dns-api.js。只在电脑上用仿的接口试过，没有在 App 里试过。
 */
const HOSTS = ["www.cloudflare.com", "claude.ai", "chatgpt.com"];
const LIMIT_MS = 20000;

function ask(action, content) {
  const message = content === undefined ? { action } : { action, content };
  return $configuration.sendMessage(message).then((r) => (r.error ? { error: String(r.error).slice(0, 200) } : { ret: r.ret }));
}

function trace(a) {
  if (HOSTS.indexOf(a.host) < 0) return { error: "只能打开这几个网址：" + HOSTS.join("、") };
  const opts = { redirection: false, "auto-cookie": false };
  if (a.policy) opts.policy = a.policy; // 不写就按分流规则走
  const start = Date.now();
  const page = $task.fetch({ url: "https://" + a.host + "/cdn-cgi/trace", opts }).then(
    (r) => ({ status: r.statusCode, loc: (/^loc=(\w+)/m.exec(r.body || "") || ["", ""])[1], ms: Date.now() - start }),
    (e) => ({ error: String((e && e.error) || e).slice(0, 80), ms: Date.now() - start })
  );
  const late = new Promise((done) => setTimeout(() => done({ error: "等了 20 秒没有结果", ms: LIMIT_MS }), LIMIT_MS));
  return Promise.race([page, late]);
}

const DO = {
  mode: () => ask("get_running_mode"),
  state: () => ask("get_policy_state"),
  groups: () => ask("get_customized_policy"),
  set: (a) => ask("set_policy_state", a),
  bench: (a) => ask("url_latency_benchmark", a),
  flush: () => ask("dns_clear_cache"),
  trace,
};

function reply(obj) {
  // 中文写成 \uXXXX：不管 App 按字还是按字节算长度，内容都不会被截断
  const body = JSON.stringify(obj).replace(/[\u0080-\uffff]/g, (c) => "\\u" + ("000" + c.charCodeAt(0).toString(16)).slice(-4));
  $done({ status: "HTTP/1.1 200 OK", headers: { "Content-Type": "application/json; charset=utf-8", Connection: "Close" }, body });
}

(async () => {
  // 路径是 /t/<命令>/<参数>；参数是 JSON 按 UTF-8 写成十六进制，免得中文、空格、斜杠在路上被改掉
  const m = /\/t\/([a-z]+)(?:\/([0-9a-f]+))?/.exec(String($request.path || $request.url || ""));
  if (!m || !DO[m[1]]) return { error: "没有这个命令" };
  return DO[m[1]](m[2] ? JSON.parse(decodeURIComponent(m[2].replace(/../g, "%$&"))) : {});
})().then(reply, (e) => reply({ error: "脚本出错：" + String(e).slice(0, 200) }));
