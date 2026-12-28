// 在真的浏览器（Chromium）里把 dist/flclash/flclash-fill.html 照提示词的三种填法各走一遍（2026-12-28）：第一次填；换新版时选上次存的文件；
// 粘贴以前的脚本、再换一家备用机场。两份脚本各走一遍，另看：填错了说不说得清、有没有往外发请求、网页有没有报错。
// 备用机场的配置是编的，照使用者的备用机场写（两个 DNS、hosts 换别名、先问自己）。没有测：Safari、手机浏览器、真的机场配置。
// 用法：node fill_page.js <工程目录>（要 playwright 和它的 Chromium）；有一项不过就以非零退出。
const { chromium } = require('playwright'); const fs = require('fs'), os = require('os'), path = require('path');
const D = path.resolve(process.argv[2] || ".", "dist/flclash"), T = fs.mkdtempSync(path.join(os.tmpdir(), "fill-"));
const nodes = (server) => "proxies:\n" + [1, 2, 3, 4, 5, 6].map((k) => `- name: 台湾 0${k} 家宽\n  type: socks5\n  server: ${server(k)}\n  port: 300${k}\n`).join("");
fs.writeFileSync(T + "/backup.yaml", `dns:
  enable: true
  listen: 0.0.0.0:7874
  nameserver:
  - https://223.5.5.5/dns-query
  - https://doh.second-dns.example/dns-query
  proxy-server-nameserver:
  - udp://127.0.0.1:7874
hosts:
  gate0.second-airport.example: y0.alias-two.example
  gate1.second-airport.example: y1.alias-two.example
  gate2.second-airport.example: y2.alias-two.example
  not-used.example: 1.2.3.4
` + nodes((k) => `gate${k % 3}.second-airport.example`));
fs.writeFileSync(T + "/other.yaml", `dns:
  enable: true
  nameserver:
  - 119.29.29.29
  proxy-server-nameserver:
  - https://doh.third-dns.example/dns-query
` + nodes((k) => `in${k}.third-airport.example`));
let bad = 0; const ok = (what, good, more = "") => { console.log((good ? "PASS " : "FAIL ") + what + (more ? " | " + more : "")); if (!good) bad++; };
(async () => {
  const browser = await chromium.launch(); console.log("Chromium", browser.version());
  for (const name of ["flclash-jiakuan.js", "flclash-simple.js"]) {
    const page = await browser.newPage(); const asked = []; page.on('request', (r) => asked.push(r.url())); const errors = []; page.on('pageerror', (e) => errors.push(String(e)));
    await page.goto('file://' + D + '/flclash-fill.html');
    const v = async (id) => page.inputValue('[id="' + id + '"]'); const set = async (id, x) => page.fill('[id="' + id + '"]', x);
    const say = async () => page.textContent('#say'); const go = async () => page.click('#make');
    await go(); ok(name + "：没选脚本就点生成，会说清楚", (await say()).includes("第 1 步选新版脚本"));
    // 一、第一次填
    await page.setInputFiles('#new', D + '/' + name); await page.setInputFiles('#airport', T + '/backup.yaml');
    await page.waitForFunction(() => document.getElementById("备用机场hosts").value);
    ok(name + "：两个 DNS 都带上", (await v("备用机场DNS")) === "https://223.5.5.5/dns-query https://doh.second-dns.example/dns-query", await v("备用机场DNS"));
    ok(name + "：hosts 只带节点用到的三行", (await v("备用机场hosts")).split("\n").length === 3);
    await set("备用机场链接", "ftp://x"); await go(); ok(name + "：链接不对会说", (await say()).includes("链接还没填"));
    await set("备用机场链接", "https://sub.example/api?x=1&y=2"); await set("备用机场名字", "香港那家"); await go(); ok(name + "：名字带地区名会说", (await say()).includes("换一个"));
    await set("备用机场名字", "B"); await set("主机场名字", ""); await go(); ok(name + "：填对了不再提醒", (await say()) === "");
    const [dl] = await Promise.all([page.waitForEvent('download'), page.click('#save')]); const saved = T + '/' + dl.suggestedFilename(); await dl.saveAs(saved);
    const one = fs.readFileSync(saved, 'utf8'), src = fs.readFileSync(D + '/' + name, 'utf8');
    ok(name + "：存下来的文件名", dl.suggestedFilename() === name.replace(".js", "-filled.js"), dl.suggestedFilename());
    const diff = one.split("\n").filter((x) => !src.split("\n").includes(x)); ok(name + "：和原来的脚本只差填的那几行", diff.length >= 4 && diff.length <= 8, diff.length + " 行");
    // 二、换新版：选上次存的文件
    await page.goto('file://' + D + '/flclash-fill.html'); await page.setInputFiles('#new', D + '/' + name); await page.setInputFiles('#old', saved);
    await page.waitForFunction(() => document.getElementById("备用机场链接").value); await go();
    ok(name + "：换新版时选上次的文件，生成出来一字不差", (await v("text")) === one);
    // 三、粘贴旧脚本，再换一家备用机场
    await page.goto('file://' + D + '/flclash-fill.html'); await page.setInputFiles('#new', D + '/' + name); await set("pasted", one);
    ok(name + "：粘贴也认得出填过的", (await v("备用机场链接")) === "https://sub.example/api?x=1&y=2" && (await v("备用机场名字")) === "B");
    await page.setInputFiles('#airport', T + '/other.yaml'); await page.waitForFunction(() => document.getElementById("备用机场DNS").value.includes("third"));
    ok(name + "：换了一家备用机场，上一家的 DNS 和 hosts 不留着", (await v("备用机场DNS")) === "https://doh.third-dns.example/dns-query" && (await v("备用机场hosts")) === "");
    await set("备用机场链接", "https://other.example/sub"); await go(); ok(name + "：还能生成", (await v("text")).includes('const 备用机场链接 = "https://other.example/sub";'));
    const out = asked.filter((u) => !u.startsWith("file://") && !u.startsWith("blob:")); ok(name + "：没有往外发请求，网页没有报错", !out.length && !errors.length, JSON.stringify([out, errors]));
    await page.close();
  }
  await browser.close(); fs.rmSync(T, { recursive: true }); console.log(bad ? bad + " 项没过" : "全部通过"); process.exit(bad ? 1 : 0);
})();
