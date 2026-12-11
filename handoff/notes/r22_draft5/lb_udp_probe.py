#!/usr/bin/env python3
"""一次性核对（2026-12-11，第 32 轮 R01）：完整版的地区“负载均衡”组在 mihomo 上怎样回答“能不能转发 UDP”。

审核说：mihomo v1.19.31 的 adapter/outboundgroup/loadbalance.go 第 120–122 行，负载均衡组的 SupportUDP() 只看组自己的
disable-udp，不问选中的成员；手选、自动、故障转移三种组都问当前成员。所以业务组经过地区选到“负载均衡”时，选中的节点
不能转发 UDP，规则匹配那一步也不会跳过原规则，紧跟的那条 UDP 拒绝起不了作用。这里用官方内核实际跑一遍：

  完整版的 dist/mihomo/mihomo-core.yaml，规则、订阅的 override 原样；订阅换成本机文件，日本只有两个不能转发 UDP 的节点
  （HTTP；SS 写了 udp: false），美国一个 SOCKS5（udp: true）。Claude → 日本，再把“日本”切到四种模式：
    1. 日本·手动 → 日本 01（HTTP）         对照：应被紧跟的那条拒绝
    2. 日本·自动                           对照：应被紧跟的那条拒绝
    3. 日本·负载均衡（原样）                审核说的情况：UDP 交给 Claude 组、去拨不能转发 UDP 的节点
    4. 日本·负载均衡，组上加 disable-udp: true   可选的改法：应被紧跟的那条拒绝
  每一种都看 claude.ai 的 UDP 和 TCP。

和 udp_dist_probe.py 一样：只把订阅换成本机文件（节点连不上）、DNS 换成本机假 DNS、端口换成空闲端口、去掉 tun、日志改成 debug。
用法（仓库根目录，先 source env.sh）：
  python3 -I handoff/notes/r22_draft5/lb_udp_probe.py <仓库根> <mihomo> <geodata> <完整版 core>
结果和预期不符时最后一行打印“有不符合预期的结果”，退出码 1。
"""
import copy
import os
import subprocess
import sys

ROOT = sys.argv[1]
sys.path.insert(0, os.path.join(ROOT, "handoff/notes/r22_draft4/udp_design"))
import udp_dist_probe as dp  # noqa: E402  （它在导入时读 sys.argv[1]，就是仓库根）

GUARD = "match AND(((Network,udp) && (DomainSuffix,claude.ai))) using REJECT"


def lb_nodes(closed):
    return {"proxies": [
        {"name": "日本 01", "type": "http", "server": "127.0.0.1", "port": closed},
        {"name": "日本 06", "type": "ss", "server": "127.0.0.1", "port": closed, "cipher": "aes-128-gcm",
         "password": "probe", "udp": False},
        {"name": "美国 01", "type": "socks5", "server": "127.0.0.1", "port": closed, "udp": True},
    ]}


def main():
    binary, geodata, full = sys.argv[2:5]
    import time
    import yaml
    print(subprocess.run([binary, "-v"], capture_output=True, text=True).stdout.strip())
    dp.nodes = lb_nodes
    dp.TARGETS = ["claude.ai"]
    # 自动测速组（url-test）把“选哪个”的结果缓存 10 秒（v1.19.31 adapter/outboundgroup/urltest.go 第 213 行
    # singledo.NewSingle(time.Second * 10)）。内核刚启动、订阅还没读进来时有人问过一次，组是空的，答案就是 empty-fallback
    # 的 REJECT，接下来 10 秒都是它（第一次跑这个探针时“日本·自动”就是这样被拒绝的，和 UDP 无关）。所以每一遍发包前先等 11 秒
    first = dp.up.udp_once

    def settled(port, host, wait=0.8):
        time.sleep(11)
        return first(port, host, wait=wait)
    dp.up.udp_once = settled
    print("每一遍启动以后先等 11 秒再发包（自动测速组的结果缓存 10 秒，见脚本里的说明）")
    orig = yaml.safe_load(open(full, encoding="utf-8"))
    lb = next(g for g in orig["proxy-groups"] if g["name"] == "日本·负载均衡")
    print(f"日本·负载均衡：type={lb['type']}，strategy={lb.get('strategy')}，disable-udp={lb.get('disable-udp', '（没写）')}")
    with_flag = copy.deepcopy(orig)
    for g in with_flag["proxy-groups"]:
        if g["name"] == "日本·负载均衡":
            g["disable-udp"] = True
    cases = [
        ("1. 日本·手动 → 日本 01（HTTP）", orig, [("Claude", "日本"), ("日本", "日本·手动"), ("日本·手动", "日本 01")], "guard"),
        ("2. 日本·自动", orig, [("Claude", "日本"), ("日本", "日本·自动")], "guard"),
        ("3. 日本·负载均衡（原样）", orig, [("Claude", "日本"), ("日本", "日本·负载均衡")], "to-group"),
        ("4. 日本·负载均衡 + disable-udp: true", with_flag, [("Claude", "日本"), ("日本", "日本·负载均衡")], "guard"),
    ]
    bad = []
    for title, conf, switch, want in cases:
        res = dp.run(binary, geodata, conf, switch)
        udp, tcp = res[("claude.ai", "UDP")], res[("claude.ai", "TCP")]
        if want == "guard":
            ok = udp == [GUARD]
        else:   # 只交给 Claude 组（拨号失败是预期的），没有被拒绝、没有别的去向
            ok = bool(udp) and all(x.startswith("交给 Claude") or "using Claude[" in x for x in udp)
        ok_tcp = bool(tcp) and all(x.startswith("交给 Claude") or "using Claude[" in x for x in tcp)
        print(f"\n== {title}（预期：{'被紧跟的那条拒绝' if want == 'guard' else 'UDP 交给 Claude 组'}）")
        print(f"  订阅读进来的节点：{res['members']}")
        print(f"  UDP：{'；'.join(udp)}{'  ✓' if ok else '  ✗'}")
        print(f"  TCP：{'；'.join(tcp)}{'  ✓' if ok_tcp else '  ✗'}")
        if not ok or not ok_tcp:
            bad.append(title)
    print()
    if bad:
        print("有不符合预期的结果：" + "、".join(bad))
        print("有不符合预期的结果")
        return 1
    print("全部符合预期。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
