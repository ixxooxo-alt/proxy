"""家宽版 FlClash 公开稿改成本机实验用的配置（startup.py、migrate.py 共用；和 live.py 同样改法）：
DNS 换成本机替身、关 TUN、控制口和混合端口放到 127.0.0.1、检查地址换成实验值、间隔换成实验值（发布值 300 秒、lazy 照发布值）、
订阅换成本机文件（节点都是实验台上的 SOCKS5 假节点）。只读 dist/，不改它。"""
import hashlib
import os

import mh
import yaml

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
PROFILE = os.path.join(REPO, "dist", "mihomo", "mihomo-jiakuan-profile.yaml")
DNS_GROUP = "境外DNS"
HURL = "http://www.gstatic.com/generate_204"


def profile_sha():
    with open(PROFILE, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def build(out, base, nodes, interval):
    """写 <out>/config.yaml 和 <out>/sub1.yaml。nodes：[(名字, 编号, 延迟毫秒)]。返回（配置路径, 配置 sha256）。"""
    with open(PROFILE, encoding="utf-8") as f:
        conf = yaml.safe_load(f)
    ddns, sdns = base + 3, base + 4
    dns = conf["dns"]
    foreign, domestic = list(dns["nameserver"]), list(dns["direct-nameserver"])
    assert all(u.endswith("#" + DNS_GROUP) for u in foreign), foreign
    stand_f = ["tcp://1.1.1.1:53#" + DNS_GROUP, "tcp://8.8.8.8:53#" + DNS_GROUP]

    def stand(v):
        if v == foreign:
            return stand_f
        if v == domestic:
            return [f"tcp://127.0.0.1:{ddns}"]
        if v == ["system"]:
            return [f"tcp://127.0.0.1:{sdns}"]
        raise RuntimeError(f"没见过的服务器列表 {v}")

    dns["nameserver"] = stand_f
    dns["direct-nameserver"] = [f"tcp://127.0.0.1:{ddns}"]
    dns["proxy-server-nameserver"] = [f"tcp://127.0.0.1:{ddns}"]
    dns["default-nameserver"] = [f"127.0.0.1:{ddns}"]
    for key in ("nameserver-policy", "proxy-server-nameserver-policy"):
        dns[key] = {k: stand(v) for k, v in dns[key].items()}
    dns["listen"] = f"127.0.0.1:{base + 9}"
    conf.pop("tun", None)
    conf.update({"mixed-port": base + 7, "allow-lan": False, "bind-address": "127.0.0.1",
                 "external-controller": f"127.0.0.1:{base + 8}", "log-level": "debug", "find-process-mode": "off",
                 "geo-auto-update": False, "profile": {"store-selected": False, "store-fake-ip": False}})
    pv = conf["proxy-providers"]["订阅1"]
    hc = dict(pv["health-check"])
    assert hc["interval"] == 300 and hc["lazy"] is True, hc
    hc.update({"url": HURL, "interval": interval})
    conf["proxy-providers"] = {"订阅1": {"type": "file", "path": "./sub1.yaml", "health-check": hc,
                                        "exclude-type": pv["exclude-type"]}}
    if "override" in pv:                                    # 2026-12-16 起发布的配置订阅上不写 override；以前的有，照原样带上
        conf["proxy-providers"]["订阅1"]["override"] = pv["override"]
    for g in conf["proxy-groups"]:
        if "url" in g:
            assert g["interval"] == 300 and g.get("lazy") is True, g["name"]
            g["url"] = HURL
            g["interval"] = interval
    cfg = os.path.join(out, "config.yaml")
    mh.write_yaml(cfg, conf)
    mh.write_yaml(os.path.join(out, "sub1.yaml"), {"proxies": [mh.socks_node(n, base, i, udp=True) for n, i, _ in nodes]})
    mh.copy_geodata(out)
    with open(cfg, "rb") as f:
        return cfg, hashlib.sha256(f.read()).hexdigest()
