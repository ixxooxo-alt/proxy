#!/usr/bin/env python3
"""用上游源码核对生成产物的字段名（可选工具）。

没有官方二进制时的补充手段：从 mihomo / sing-box 源码的结构体标签里提取“内核认识的字段”，
检查产物中用到的每个键都存在，并核对若干枚举值。它能发现拼错或放错位置的字段，
但不能替代 `mihomo -t` / `sing-box check` 的完整解析，更不能替代真机运行。

用法：
  python3 tools/verify_with_upstream_source.py --mihomo-src ../mihomo --singbox-src ../sing-box
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

import yaml

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# 核对的 mihomo 产物：简易版 2026-10-21 起；家宽版 2026-12-13 起，2026-12-18 定稿后全套检查时才补上（以前漏了）。
# tests/test_build_pipeline.py 核对这里和公开产物里的 mihomo 配置正好一样
MIHOMO_FILES = ("mihomo/mihomo-profile.yaml", "mihomo/mihomo-core.yaml",
                "mihomo/mihomo-simple-profile.yaml", "mihomo/mihomo-simple-core.yaml",
                "mihomo/mihomo-jiakuan-profile.yaml")


def parse_structs(paths, tagname):
    structs, aliases = {}, {}
    for p in paths:
        with open(p, encoding="utf-8") as f:
            text = f.read()
        for m in re.finditer(r"\btype\s+(\w+)\s+struct\s*\{(.*?)\n\}", text, re.S):
            name, body = m.group(1), m.group(2)
            fields, embeds = set(), []
            for line in body.splitlines():
                s = line.strip()
                if not s or s.startswith("//"):
                    continue
                tm = re.search(tagname + r':"([^"]*)"', s)
                if tm:
                    tag = tm.group(1).split(",")[0]
                    if tag and tag != "-":
                        fields.add(tag)
                    elif tag == "" and re.match(r"^\*?[\w\.]+\s+`", s):
                        embeds.append(s.split()[0].lstrip("*").split(".")[-1])   # 带空标签的内联嵌入
                    continue
                em = re.match(r"^\*?([\w\.]+)$", s)
                if em:
                    embeds.append(em.group(1).split(".")[-1])
            structs[name] = (fields, embeds)
        for m in re.finditer(r"^type\s+(\w+)\s+(_?\w+)\s*$", text, re.M):
            aliases[m.group(1)] = m.group(2)
        for m in re.finditer(r"^\s+(\w+)\s+(_\w+)\s*$", text, re.M):     # type ( A _A ) 分组写法
            aliases.setdefault(m.group(1), m.group(2))
    return structs, aliases


def fields(structs, aliases, name, seen=None):
    seen = seen or set()
    if name in seen:
        return set()
    seen.add(name)
    name = aliases.get(name, name)
    if name not in structs:
        return set()
    own, embeds = structs[name]
    out = set(own)
    for e in embeds:
        out |= fields(structs, aliases, e, seen)
    return out


class Checker:
    def __init__(self):
        self.errors, self.checked = [], 0

    def keys(self, where, obj, allowed):
        for k in obj:
            self.checked += 1
            if k not in allowed:
                self.errors.append(f"{where}: 未知字段 {k!r}")

    def value(self, where, v, allowed):
        self.checked += 1
        if v not in allowed:
            self.errors.append(f"{where}: 值 {v!r} 不在 {sorted(allowed)}")


def check_mihomo(src: str, c: Checker):
    cfg, _ = parse_structs([os.path.join(src, "config", "config.go")], "yaml")
    grp, ga = parse_structs(glob.glob(os.path.join(src, "adapter", "outboundgroup", "*.go")), "group")
    prov, pa = parse_structs([os.path.join(src, "adapter", "provider", "parser.go"),
                              os.path.join(src, "adapter", "provider", "override.go")], "provider")   # override：12-08 到 12-16 写过 override-expr，12-16 起不写
    top = fields(cfg, {}, "RawConfig")
    with open(os.path.join(src, "rules", "parser.go"), encoding="utf-8") as f:
        rules_src = f.read()
    for fn in MIHOMO_FILES:
        with open(os.path.join(ROOT, "dist", fn), encoding="utf-8") as f:
            conf = yaml.safe_load(f)
        c.keys(fn, conf, top)
        c.keys(fn + " dns", conf["dns"], fields(cfg, {}, "RawDNS"))
        c.keys(fn + " sniffer", conf["sniffer"], fields(cfg, {}, "RawSniffer"))
        for proto, sc in conf["sniffer"]["sniff"].items():
            c.keys(fn + f" sniffer.sniff.{proto}", sc, fields(cfg, {}, "RawSniffingConfig"))
        c.keys(fn + " profile", conf["profile"], fields(cfg, {}, "RawProfile"))
        c.keys(fn + " geox-url", conf["geox-url"], fields(cfg, {}, "RawGeoXUrl"))
        if "tun" in conf:
            c.keys(fn + " tun", conf["tun"], fields(cfg, {}, "RawTun"))
        for name, p in conf["proxy-providers"].items():
            c.keys(fn + f" provider {name}", p, fields(prov, pa, "proxyProviderSchema"))
            c.keys(fn + f" provider {name}.health-check", p["health-check"], fields(prov, pa, "healthCheckSchema"))
            if "override" in p:
                c.keys(fn + f" provider {name}.override", p["override"], fields(prov, pa, "overrideSchema"))
        common = fields(grp, ga, "GroupCommonOption")
        extra = {"url-test": "URLTestOption", "select": "SelectorOption", "fallback": "FallbackOption",
                 "load-balance": "LoadBalanceOption"}
        for g in conf["proxy-groups"]:
            c.value(fn + f" group {g['name']}.type", g["type"], set(extra))
            c.keys(fn + f" group {g['name']}", g, common | fields(grp, ga, extra[g["type"]]))
            if g["type"] == "load-balance":
                c.value(fn + " strategy", g["strategy"], {"round-robin", "consistent-hashing", "sticky-sessions"})
        for r in conf["rules"]:
            # 2026-12-08 起的 UDP 守卫 AND,((NETWORK,UDP),(条件)),REJECT：AND 和括号里的每种规则类型都要在 parser.go 里
            types = [r.split(",")[0]] + (re.findall(r"\(\(?([A-Z][A-Z0-9-]*),", r) if r.startswith(("AND,", "OR,", "NOT,")) else [])
            for t in types:
                c.checked += 1
                if f'"{t}"' not in rules_src:
                    c.errors.append(f"{fn}: 规则类型 {t} 未在 rules/parser.go 中找到")
        # empty-fallback 默认值与 COMPATIBLE 行为来自源码，已在报告中说明


def check_singbox(src: str, c: Checker):
    st, al = parse_structs(glob.glob(os.path.join(src, "option", "*.go")), "json")
    F = lambda n: fields(st, al, n)  # noqa: E731
    for fn in ("sing-box/sing-box-1.14.json", "sing-box/sing-box-1.12.json",
               "sing-box/sing-box-simple-1.14.json", "sing-box/sing-box-simple-1.12.json"):
        with open(os.path.join(ROOT, "dist", fn), encoding="utf-8") as f:
            conf = json.load(f)
        c.keys(fn, conf, F("_Options") | F("Options"))
        c.keys(fn + " log", conf["log"], F("LogOptions"))
        c.keys(fn + " dns", conf["dns"], F("RawDNSOptions") | F("DNSClientOptions") | {"servers", "rules", "final", "fakeip"})
        # udp：2026-12-06 第三份送审稿加的 dns-node（只解析节点服务器的名字），源码 dns/transport/udp.go 注册的是 RemoteDNSServerOptions
        server_types = {"https": "RemoteHTTPSDNSServerOptions", "fakeip": "FakeIPDNSServerOptions",
                        "local": "LocalDNSServerOptions", "udp": "RemoteDNSServerOptions"}
        for s in conf["dns"]["servers"]:
            c.value(fn + " dns.server.type", s["type"], set(server_types))
            if s["type"] in server_types:      # 不认识的类型上一行已经记为错误；以前接着查字段，直接 KeyError 退出
                c.keys(fn + f" dns.server {s['tag']}", s, {"type", "tag"} | F(server_types[s["type"]]))
        dns_rule_keys = F("RawDefaultDNSRule") | F("DNSRouteActionOptions") | {"action", "type"}
        for r in conf["dns"]["rules"]:
            c.keys(fn + " dns.rule", r, dns_rule_keys)
        c.value(fn + " dns.strategy", conf["dns"]["strategy"], {"prefer_ipv4", "prefer_ipv6", "ipv4_only", "ipv6_only"})
        for ib in conf["inbounds"]:
            c.keys(fn + " inbound tun", ib, {"type", "tag"} | F("TunInboundOptions"))
        ob_types = {"selector": "SelectorOutboundOptions", "urltest": "URLTestOutboundOptions",
                    "direct": "DirectOutboundOptions", "block": "StubOptions"}
        for o in conf["outbounds"]:
            if o["type"] in ob_types:
                c.keys(fn + f" outbound {o['tag']}", o, {"type", "tag"} | F(ob_types[o["type"]]))
        route = conf["route"]
        c.keys(fn + " route", route, F("RouteOptions"))
        rule_keys = F("RawDefaultRule") | {"type", "action"}
        action_keys = {"route": F("RouteActionOptions"), "reject": F("RejectActionOptions") | F("_RejectActionOptions"),
                       "resolve": F("RouteActionResolve"), "sniff": F("RouteActionSniff"), "hijack-dns": set()}
        for r in route["rules"]:
            act = r.get("action", "route")
            c.value(fn + " route.rule.action", act, set(action_keys))
            c.keys(fn + " route.rule", r, rule_keys | action_keys[act])
        # 规则集按类型分别核对：remote（远程 .srs）与 inline（2026-10-04 起 DNS 规则引用的内联规则集 product-proxied，
        # 它里面的每条规则是“无头规则”，字段在 DefaultHeadlessRule 里）
        rs_types = {"remote": F("_RuleSet") | F("RemoteRuleSet"), "inline": F("_RuleSet") | F("PlainRuleSet")}
        headless = F("DefaultHeadlessRule") | {"type"}
        for rs in route["rule_set"]:
            c.value(fn + f" rule_set {rs['tag']}.type", rs.get("type"), set(rs_types))
            c.keys(fn + f" rule_set {rs['tag']}", rs, rs_types.get(rs.get("type"), set()))
            for r in rs.get("rules", []) if rs.get("type") == "inline" else []:
                c.keys(fn + f" rule_set {rs['tag']} 的规则", r, headless)
        for h in conf.get("http_clients", []):
            c.keys(fn + " http_client", h, F("_HTTPClientOptions"))
        c.keys(fn + " experimental", conf["experimental"], F("ExperimentalOptions"))
        c.keys(fn + " cache_file", conf["experimental"]["cache_file"], F("CacheFileOptions"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mihomo-src")
    ap.add_argument("--singbox-src")
    a = ap.parse_args()
    c = Checker()
    if a.mihomo_src:
        check_mihomo(a.mihomo_src, c)
    if a.singbox_src:
        check_singbox(a.singbox_src, c)
    print(f"检查了 {c.checked} 个字段 / 取值")
    if c.errors:
        print("发现问题：\n  " + "\n  ".join(c.errors))
        return 1
    print("全部字段都能在上游源码的结构体标签中找到。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
