#!/usr/bin/env python3
"""第 33 轮 F07、F09：用官方 mihomo 核对两件和订阅内容有关的事（虚构节点，不联网，不用真实订阅）。
第七份送审稿（第 34 轮 D6-12）照 handoff/notes/r22_draft6/mihomo_sub_probe.py 改了判据：
  - 控制接口读不到（连不上、没有这个组 / 订阅、返回的不是对象、缺 all / proxies 字段）单独记成“读取失败”，不再当成空列表；
    1b 要求订阅读出来了、而且节点列表是空的（以前读不到订阅的 -1 和空列表的 0 都算 <= 0）；
  - 第 2 项还要求地区组默认选的就是 direct 那一条（以前只打印，不核对）；
  - 第 3 项四种类型（direct、dns、reject、rematch）逐一核对：不加 exclude-type 时按名字进组、类型对；加了以后进不了组、
    普通节点还在（以前只核对了 direct）；另外核对 exclude-type 不分大小写（v1.19.31 adapter/provider/provider.go 用
    strings.EqualFold 比对订阅里写的 type）。

  1. 订阅里有写不成 UTF-8 的转义（孤立的 UTF-16 代理码位，例如 "\\ud800"）时，mihomo 怎么读：
     a. 写在主配置的 proxies 里：`mihomo -t` 应报错（整份配置不通过）；去掉这一项的对照应通过。
     b. 写在订阅（proxy-providers，type: file）里：内核照常启动，但这个订阅一个节点都没读进来（日志里有
        “initial proxy provider … error”），用它的组只剩兜底。
  2. 订阅里有 type: direct 的条目、名字像“香港 01”时：只按名字筛的地区组（filter）会不会把它收进来。
  3. 订阅上加 exclude-type: "direct|dns|reject|rematch" 以后，这四种类型的条目还进不进组（只核对内核，公开配置没有加）。

用法：python3 -B mihomo_sub_probe.py <mihomo 程序>
每项打印“符合 / 不符合”，全部符合时退出 0。临时文件放在 mktemp 新建的目录里，结束时删掉。
"""
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def write(path, text):
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


def check_t(binary, work, name, body):
    path = os.path.join(work, name)
    write(path, body)
    p = subprocess.run([binary, "-t", "-d", work, "-f", path], capture_output=True, text=True, timeout=60)
    return p.returncode, (p.stdout + p.stderr)


def run_with_provider(binary, work, tag, sub_text, groups, provider_extra=""):
    """启动内核、读一个 type: file 的订阅，返回 (日志, {组名: 控制接口 /proxies/组名 的结果}, 订阅的结果)。"""
    d = os.path.join(work, tag)
    os.makedirs(d)
    write(os.path.join(d, "sub.yaml"), sub_text)
    api = free_port()
    mixed = free_port()
    conf = (f"mixed-port: {mixed}\nexternal-controller: 127.0.0.1:{api}\nmode: rule\nlog-level: info\n"
            "proxy-providers:\n  sub:\n    type: file\n    path: ./sub.yaml\n" + provider_extra +
            "proxy-groups:\n" + groups + "rules:\n  - MATCH,G\n")
    write(os.path.join(d, "config.yaml"), conf)
    log = open(os.path.join(d, "run.log"), "w+", encoding="utf-8")
    proc = subprocess.Popen([binary, "-d", d, "-f", os.path.join(d, "config.yaml")], stdout=log, stderr=subprocess.STDOUT)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def get(path):
        with opener.open(f"http://127.0.0.1:{api}{path}", timeout=3) as r:
            return json.loads(r.read().decode("utf-8"))

    def fetch(path, field):
        """读一个对象，要求有 field 这一项而且是列表；读不到时返回 {"error": 原因}（不当成空列表）。"""
        try:
            obj = get(path)
        except Exception as e:          # 连不上、超时、没有这个组（404）
            return {"error": type(e).__name__}
        if not isinstance(obj, dict) or not isinstance(obj.get(field), list):
            return {"error": f"返回的不是带 {field} 列表的对象"}
        return obj

    result, provider = {}, None
    try:
        for _ in range(40):
            time.sleep(0.25)
            try:
                get("/version")
                break
            except OSError:
                continue
        time.sleep(1.5)     # 订阅是内核启动以后才读的
        for g in ("G", "HK"):
            result[g] = fetch(f"/proxies/{g}", "all")
        provider = fetch("/providers/proxies/sub", "proxies")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=10)
        except subprocess.TimeoutExpired:
            proc.kill()
    log.seek(0)
    text = log.read()
    log.close()
    return text, result, provider


def describe(obj, field):
    return f"读取失败（{obj['error']}）" if "error" in obj else f"{len(obj[field])} 项 {[x if isinstance(x, str) else x.get('name') for x in obj[field]]}"


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    binary = sys.argv[1]
    ver = subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.splitlines()[0]
    print(f"mihomo：{ver}")
    work = tempfile.mkdtemp(prefix="r22g-mihomo-sub.")
    ok = []
    try:
        node_ok = '  - {name: "ok 01", type: http, server: 192.0.2.1, port: 8080}\n'
        node_bad = '  - {name: "bad \\ud800 01", type: http, server: 192.0.2.2, port: 8080}\n'
        base = "mixed-port: 0\nmode: rule\nproxies:\n"
        tail = "rules:\n  - MATCH,DIRECT\n"

        print("\n1a. 主配置的 proxies 里有 \"\\ud800\" 这样的转义")
        rc_bad, out_bad = check_t(binary, work, "bad.yaml", base + node_ok + node_bad + tail)
        rc_ok, out_ok = check_t(binary, work, "ok.yaml", base + node_ok + tail)
        line = next((x for x in out_bad.splitlines() if "level=error" in x), "")
        print(f"  有这一项：-t 退出码 {rc_bad}；{line.split('msg=', 1)[-1] if line else '（没有 error 行）'}")
        print(f"  去掉这一项：-t 退出码 {rc_ok}")
        good = rc_bad != 0 and "invalid Unicode character escape" in out_bad and rc_ok == 0
        print("  符合：整份配置不通过（不是只少这一个节点）" if good else "  不符合")
        ok.append(good)

        print("\n1b. 订阅（proxy-providers，type: file）里有同样的转义")
        groups = "  - {name: G, type: select, use: [sub]}\n"
        log, res, prov = run_with_provider(binary, work, "sur", "proxies:\n" + node_ok + node_bad, groups)
        err = next((x.split("msg=", 1)[-1] for x in log.splitlines() if "provider sub error" in x), "")
        print(f"  日志：{err or '（没有订阅报错）'}")
        print(f"  订阅：{describe(prov, 'proxies')}；组 G：{describe(res['G'], 'all')}")
        good = (bool(err) and "invalid Unicode character escape" in err and "error" not in prov and "error" not in res["G"]
                and prov["proxies"] == [] and "ok 01" not in res["G"]["all"])
        print("  符合：订阅读出来了、节点列表是空的（好节点也没读进来）" if good else "  不符合")
        ok.append(good)
        log, res, prov = run_with_provider(binary, work, "sur-ok", "proxies:\n" + node_ok, groups)
        print(f"  对照（去掉这一项）：组 G：{describe(res['G'], 'all')}")
        good = "error" not in res["G"] and "ok 01" in res["G"]["all"]
        print("  符合" if good else "  不符合")
        ok.append(good)

        print("\n2. 订阅里有 type: direct、名字像“香港 01”的条目")
        groups = ("  - {name: HK, type: select, use: [sub], filter: '香港'}\n"
                  "  - {name: G, type: select, proxies: [HK]}\n")
        sub = ("proxies:\n  - {name: \"香港 01\", type: direct}\n"
               "  - {name: \"香港 02\", type: http, server: 192.0.2.3, port: 8080}\n")
        log, res, prov = run_with_provider(binary, work, "direct", sub, groups)
        types = {p.get("name"): p.get("type") for p in prov.get("proxies", [])} if "error" not in prov else {}
        print(f"  地区组 HK：{describe(res['HK'], 'all')}；现在选的：{res['HK'].get('now')}")
        print(f"  订阅里各条目的类型：{types}")
        good = ("error" not in res["HK"] and res["HK"]["all"] == ["香港 01", "香港 02"] and res["HK"].get("now") == "香港 01"
                and types.get("香港 01") == "Direct")
        print("  符合：类型是 direct 的条目按名字进了地区组，而且默认选的就是它（选到它就是直连）" if good else "  不符合")
        ok.append(good)

        print("\n3. 四种类型逐一核对，订阅上加不加 exclude-type（docs/06 待决第 30 项的 ②；只核对内核的行为，公开配置没有加）")
        # rematch 要带 target-rematch-name 或 target-sub-rule（v1.19.31 adapter/outbound/rematch.go 的 NewRematch），
        # 不带时这一条解析失败，整个订阅一个节点都读不进来（下面单独核对）
        for kind, shown, extra in (("direct", "Direct", ""), ("dns", "Dns", ""), ("reject", "Reject", ""),
                                   ("rematch", "Rematch", ", target-rematch-name: x")):
            sub = (f"proxies:\n  - {{name: \"香港 01\", type: {kind}{extra}}}\n"
                   "  - {name: \"香港 02\", type: http, server: 192.0.2.3, port: 8080}\n")
            log, res, prov = run_with_provider(binary, work, "plain-" + kind, sub, groups)
            types = {p.get("name"): p.get("type") for p in prov.get("proxies", [])} if "error" not in prov else {}
            plain = "error" not in res["HK"] and res["HK"]["all"] == ["香港 01", "香港 02"] and types.get("香港 01") == shown
            log, res2, _ = run_with_provider(binary, work, "exclude-" + kind, sub, groups,
                                             provider_extra='    exclude-type: "direct|dns|reject|rematch"\n')
            excluded = "error" not in res2["HK"] and res2["HK"]["all"] == ["香港 02"]
            print(f"  {kind}：不加时 HK {describe(res['HK'], 'all')}、类型 {types.get('香港 01')}；"
                  f"加了以后 HK {describe(res2['HK'], 'all')}")
            print("    符合：不加时进组，加了以后进不了组、普通节点还在" if plain and excluded else "    不符合")
            ok.append(plain and excluded)
        sub = ("proxies:\n  - {name: \"香港 01\", type: rematch}\n"
               "  - {name: \"香港 02\", type: http, server: 192.0.2.3, port: 8080}\n")
        log, res, prov = run_with_provider(binary, work, "rematch-bare", sub, groups)
        err = next((x.split("msg=", 1)[-1] for x in log.splitlines() if "provider sub error" in x), "")
        good = "error" not in prov and prov["proxies"] == [] and "requires at least one of" in err
        print(f"  rematch 不带目标：日志 {err or '（没有订阅报错）'}；订阅 {describe(prov, 'proxies')}")
        print("    符合：这一条解析失败，整个订阅一个节点都没读进来（普通节点也没有）" if good else "    不符合")
        ok.append(good)
        log, res, _ = run_with_provider(binary, work, "rematch-bare-excluded", sub, groups,
                                        provider_extra='    exclude-type: "direct|dns|reject|rematch"\n')
        good = "error" not in res["HK"] and res["HK"]["all"] == ["香港 02"]
        print(f"  同上，加了 exclude-type：HK {describe(res['HK'], 'all')}")
        print("    符合：这一条在解析之前就被筛掉，普通节点照常读进来" if good else "    不符合")
        ok.append(good)
        sub = ("proxies:\n  - {name: \"香港 01\", type: direct}\n"
               "  - {name: \"香港 02\", type: http, server: 192.0.2.3, port: 8080}\n")
        log, res, _ = run_with_provider(binary, work, "exclude-upper", sub, groups, provider_extra='    exclude-type: "DIRECT"\n')
        good = "error" not in res["HK"] and res["HK"]["all"] == ["香港 02"]
        print(f"  exclude-type 写成大写 DIRECT：HK {describe(res['HK'], 'all')}")
        print("    符合：不分大小写" if good else "    不符合")
        ok.append(good)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    print(f"\n{sum(ok)}/{len(ok)} 项符合")
    return 0 if all(ok) else 1


if __name__ == "__main__":
    sys.exit(main())
