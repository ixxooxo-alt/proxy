"""简易版（2026-10-21，docs/10-简易版框架.md）：每个地区一个组、里面直接是这个地区的节点，自己选，不自动换；
“国外默认”是七个地区再接全部节点；mihomo、sing-box 的境外 DNS 和规则下载另走内部的“境外DNS”组。
和完整版并存，文件名带 -simple，Loon / Quantumult X / Stash 也各有严格版。

这里查简易版自己的设计：
  1. 和对应的完整版只差在说好的地方（策略组、文件头的说明；mihomo、sing-box 另有境外 DNS 那几处），规则完全相同；
  2. 策略组的结构：期望按 docs/10 人工写在下面（GROUP_NAMES 等），不从生成结果反推；
  3. “全部节点”那条正则和“宽的七条取并集”完全等价，“境外DNS”的节点正好是六个地区严筛选的并集；
  4. 写盘前检查（generator/verify.py）拦得住简易版特有的几种坏写法，认不出的配置文件也不再悄悄跳过。
按规则走到哪里由 test_routing.py、test_real_data.py、test_strict.py 等照常查（helpers 把简易版算进了 CLIENT_FILES），
这里不重复。"""
import copy
import json
import os
import random
import re
import sys
import unittest

import yaml

from helpers import (CLIENT_FILES, FULL_CLIENTS, FULL_OF, ROOT, SIMPLE_CLIENTS, SIMPLE_FILES, build, family, load_yaml,
                     model_and_plan, outputs, parsed, simple_spec, text)
from generator import backup, emit_qx, emit_singbox, emit_stash, regions, verify
from generator.groups import NodeFilter
from generator.model import SourceError, _check_simple
from generator.nodes import convert
from test_regions import country_names, expected as sample_expected, reference, word_names

sys.path.insert(0, os.path.join(ROOT, "tools"))
import real_data as rd  # noqa: E402

# ---- 按 docs/10 人工写的期望 ----
REGIONS = ["香港", "日本", "韩国", "台湾", "新加坡", "美国"]
OTHER = "其他地区"
FD = "国外默认"
FD_MEMBERS = ["日本", "香港", "韩国", "台湾", "新加坡", "美国", "其他地区"]      # 首次默认日本（和完整版一样）
DNS_GROUP = "境外DNS"
REGION_IDS = {"香港": "hk", "日本": "jp", "韩国": "kr", "台湾": "tw", "新加坡": "sg", "美国": "us", "其他地区": "other"}
LOON_FILTER = {"香港": "F-HK", "日本": "F-JP", "韩国": "F-KR", "台湾": "F-TW", "新加坡": "F-SG", "美国": "F-US", "其他地区": "F-OTHER"}
WITH_DNS_GROUP = ("mihomo", "singbox")         # 只有这两端的 DNS 经代理，才有“境外DNS”
SIMPLE_INTERVAL = 3600                          # 使用者 2026-10-21 定的“1 小时检查一次”
FULL_INTERVAL = 300
NODE_SAMPLES = load_yaml("node_samples.yaml")["proxies"]
OVERLAY = load_yaml("local_overlay_sample.yaml")


def group_names(client):
    """简易版应有的组：业务组（和完整版一样，sing-box 没有“广告拦截”）、PayPal·美国固定、六个地区、其他地区，
    mihomo、sing-box 再加“境外DNS”。"""
    m, _ = model_and_plan()
    names = [g.name for g in m.groups if not (family(client) == "singbox" and g.name == "广告拦截")]
    names += ["PayPal·美国固定"] + REGIONS + [OTHER]
    if family(client) in WITH_DNS_GROUP:
        names.append(DNS_GROUP)
    return names


def norm_groups(client):
    """{组名: {"kind": select / url-test …, "members": 写明的成员, "filter": 节点筛选（正则或 Loon 的筛选名；没有为 None）, "raw"}}"""
    c = parsed(client)
    fam = family(client)
    out = {}
    if fam in ("mihomo", "stash"):
        for g in c["proxy-groups"]:
            out[g["name"]] = {"kind": g["type"], "members": list(g.get("proxies") or []), "filter": g.get("filter"), "raw": g}
    elif fam == "singbox":
        groups = {o["tag"] for o in c["outbounds"] if o["type"] in ("selector", "urltest")}
        for o in c["outbounds"]:
            if o["type"] in ("selector", "urltest"):
                mem = list(o["outbounds"])
                out[o["tag"]] = {"kind": {"selector": "select", "urltest": "url-test"}[o["type"]],
                                 "members": [x for x in mem if x in groups or x == "DIRECT"],
                                 "filter": [x for x in mem if x not in groups and x != "DIRECT"] or None, "raw": o}
    elif fam == "loon":
        for name, g in c["groups"].items():
            flt = [x for x in g["members"] if x in c["filters"]]
            out[name] = {"kind": g["type"], "members": [x for x in g["members"] if x not in c["filters"]],
                         "filter": flt[0] if flt else None, "raw": g}
            if len(flt) > 1:
                raise AssertionError(f"{client} {name} 有不止一条筛选")
    else:
        for name, g in c["policies"].items():
            out[name] = {"kind": {"static": "select", "url-latency-benchmark": "url-test", "available": "fallback",
                                  "dest-hash": "load-balance"}[g["type"]],
                         "members": [{"direct": "DIRECT", "reject": "REJECT"}.get(x, x) for x in g["members"]],
                         "filter": g["params"].get("server-tag-regex"), "raw": g}
    return out


# 2026-12-22 使用者定的：某个地区一个节点都没有时连不上，不直连。Loon、Quantumult X 简易版的六个地区、其他地区、PayPal 固定入口
# 各写明一个本地区的占位节点，筛选开头都多排除占位的名字，Quantumult X 的再单独收自己写明的那一个；完整版没有
HOLDER = "·无可用节点"
NO_PH = "(?!.*·无可用节点$)"
WITH_HOLDER = ("loon", "quantumultx")


def holder_of(client, name):
    """这个组写明的占位节点（没有的端、没有的组是空的）。"""
    if family(client) not in WITH_HOLDER or name not in REGIONS + [OTHER, "PayPal·美国固定"]:
        return []
    return [("美国" if name == "PayPal·美国固定" else name) + HOLDER]


def no_holder(rx: str) -> str:
    return "(?i)^" + NO_PH + rx[len("(?i)^"):]


def simple_filter(client, name):
    """简易版的组应有的筛选。2026-12-27 起用短的那套（Model.short_rx），和完整版的不再是同一条：六个地区、其他地区是宽的那条，
    PayPal 固定入口是美国宽的那条加“名字里有家宽、蜂窝、星链”，国外默认是全部节点。各端另外包的东西照旧：
      Loon：组里写筛选的名字，正则在 [Remote Filter]，开头多排除占位的名字；
      Quantumult X：正则直接写在组里，开头多排除占位的名字，写明了占位的组另外收那一个；
      Stash：开头不选内置策略；国外默认另外不选占位，PayPal 另外收美国的占位；
      mihomo：原样；sing-box：节点在生成时挑，公开的模板里还没有，只有一个“无可用节点”。"""
    fam, short = family(client), model_and_plan()[0].short_rx
    if name == "PayPal·美国固定":
        rx = "(?i)^(?!(?!.*(?:家宽|家寬|住宅|蜂窝|蜂窩|星链|星鏈)))" + short.loose["us"][len("(?i)^"):]
    else:
        rx = short.any if name == FD else short.loose[REGION_IDS[name]]
    if fam == "loon":
        return no_holder(rx)
    if fam == "quantumultx":
        own = "".join("(?:" + x + "$|" for x in holder_of(client, name))
        return "(?i)^" + own + no_holder(rx)[len("(?i)^"):] + (")" if own else "")
    if fam == "stash":
        if name == "PayPal·美国固定":
            rx = "(?i)^(?:美国·无可用节点$|" + no_holder(rx)[len("(?i)^"):] + ")"
        elif name == FD:
            rx = emit_stash.exclude_placeholders(model_and_plan()[0], rx)
        return "(?i)^(?!(?:DIRECT|REJECT|REJECT-DROP)$)" + rx[len("(?i)^"):]
    return rx if fam == "mihomo" else ["无可用节点"]


def got_filter(client, name):
    """配置里这个组实际用的正则（Loon 的按筛选名去 [Remote Filter] 里找）。"""
    g = norm_groups(client)[name]
    return parsed(client)["filters"][g["filter"]] if family(client) == "loon" else g["filter"]


def strip_simple_header(t: str) -> str:
    """去掉简易版文件头多出的几行，并把“切回标准版 xxx-simple”换成完整版的文件名：剩下的应该和完整版逐字相同。"""
    lines = [ln for ln in t.splitlines() if not ln.startswith(("# 这是【简易版】", "# “国外默认”是七个地区", "# 境外 DNS 和规则数据的下载走"))]
    return "\n".join(lines).replace("-simple.", ".")


def ini_sections(t: str):
    """Loon / Quantumult X：[(段名, [行])]，段之前的文件头记作段名 ""。注释行、空行都保留。"""
    out = [("", [])]
    for ln in t.splitlines():
        m = re.match(r"^\[(.+)\]$", ln.strip())
        if m:
            out.append((m.group(1), []))
        else:
            out[-1][1].append(ln)
    return out


class Registered(unittest.TestCase):
    def test_every_full_output_has_a_simple_one(self):
        """十份完整版配置各有一份简易版，文件名在客户端名后面加 -simple；build.py 和测试登记的是同一批。"""
        # Stash 简易版换订阅用的覆写文件（2026-12-13，emit_stash.build_sub_override）不是一份配置，单独登记
        # FlClash 的扩展脚本、盖在机场配置上的 Stash 覆写（2026-12-22）也另外登记：家宽版、简易版各一份，完整版没有
        extra = {"stash/" + verify.STASH_SUB_OVERRIDE, "flclash/flclash-simple.js", "stash/stash-simple.stoverride", "stash/stash-simple-2.stoverride"}
        self.assertTrue(extra <= set(build.PUBLIC_OUTPUTS))
        simple_rel = sorted(rel for rel in build.PUBLIC_OUTPUTS if "-simple" in rel and rel not in extra)
        self.assertEqual(simple_rel, sorted(SIMPLE_FILES.values()))
        self.assertEqual(len(SIMPLE_CLIENTS), 10)
        for client in SIMPLE_CLIENTS:
            self.assertIn(FULL_OF[client], FULL_CLIENTS)
            self.assertEqual(SIMPLE_FILES[client].replace("-simple", "", 1), CLIENT_FILES[FULL_OF[client]])
        manifest = json.loads(outputs()["manifest.json"])
        self.assertEqual(manifest["simple_version"], str(model_and_plan()[0].simple["version"]))
        self.assertTrue(set(SIMPLE_FILES.values()) <= set(manifest["outputs"]))

    def test_simple_header(self):
        """简易版的文件头写明是简易版和它的版本；完整版里没有“简易版”这几个字（完整版不改）。"""
        version = str(model_and_plan()[0].simple["version"])
        for client in SIMPLE_CLIENTS:
            if family(client) == "singbox":
                continue                       # JSON，没有注释
            self.assertIn(f"# 这是【简易版】（{version}）", text(client), client)
            self.assertNotIn("简易版", text(FULL_OF[client]), FULL_OF[client])


class SameAsFullOutsideGroups(unittest.TestCase):
    """简易版和对应的完整版：策略组以外完全相同，只差 docs/10 说好的几处。"""

    def test_loon_and_quantumultx(self):
        for client in SIMPLE_CLIENTS:
            fam = family(client)
            if fam not in ("loon", "quantumultx"):
                continue
            group_sections = {"loon": {"Remote Filter", "Proxy Group"}, "quantumultx": {"policy"}}[fam]
            a = ini_sections(strip_simple_header(text(client)))
            b = ini_sections(text(FULL_OF[client]))
            self.assertEqual([n for n, _ in a], [n for n, _ in b], client)
            for (name, la), (_, lb) in zip(a, b):
                if name in ("Proxy", "server_local"):       # 简易版多七个占位节点（2026-12-22 起），完整版这一段是空的
                    line = {"loon": "{0} = HTTP,127.0.0.1,1",
                            "quantumultx": "http=127.0.0.1:1, fast-open=false, udp-relay=false, tag={0}"}[fam]
                    self.assertEqual([x for x in la if x and not x.startswith("#")],
                                     [line.format(r + HOLDER) for r in REGIONS + [OTHER]], client)
                    self.assertEqual([x for x in lb if x], [], FULL_OF[client])
                elif name == "server_remote":               # 圈叉简易版写好两条订阅（2026-12-27）：test_home 的 test_two_subscriptions 查
                    continue
                elif name == "Plugin":                      # Loon 简易版自带两个小插件（2026-12-28）：写法由 test_backup 查
                    own = backup.loon_plugins(model_and_plan()[0])
                    self.assertEqual([[x for x in la if x not in own], [x for x in la if x in own]], [lb, own], client)
                elif name not in group_sections:
                    # Loon 多两行说明（2026-12-26 谁排在前，12-28 换配置节点会没），圈叉多解析器的地址（2026-12-27：给备用机场的节点名加后缀）
                    more = [x for x in la if x.startswith(("# 两个机场同时开的", "# 换到别的配置以前", "resource_parser_url="))]
                    self.assertEqual(len(more), {("loon", "Remote Proxy"): 2, ("quantumultx", "general"): 1}.get((fam, name), 0), client)
                    self.assertEqual([x for x in la if x not in more], lb, f"{client} 的 [{name or '文件头'}] 应该和完整版相同")

    def test_stash(self):
        """Stash：proxy-groups 以外的各项（DNS、占位节点、订阅、规则、规则集合）都相同；规则段连注释逐字相同。"""
        for client in SIMPLE_CLIENTS:
            if family(client) != "stash":
                continue
            a, b = parsed(client), parsed(FULL_OF[client])
            self.assertEqual(set(a), set(b), client)
            for key in a:
                if key != "proxy-groups":
                    self.assertEqual(a[key], b[key], f"{client} 的 {key} 应该和完整版相同")
            self.assertEqual(text(client).split("\nrules:\n", 1)[1], text(FULL_OF[client]).split("\nrules:\n", 1)[1], client)

    def test_mihomo(self):
        """mihomo：多出的只有——境外 DNS 地址后面的 #境外DNS；GEO 数据下载主机交给“境外DNS”的那一段规则；订阅上的检查间隔。"""
        for client in SIMPLE_CLIENTS:
            if family(client) != "mihomo":
                continue
            a, b = copy.deepcopy(parsed(client)), copy.deepcopy(parsed(FULL_OF[client]))
            self.assertEqual(set(a), set(b), client)
            dns_text = json.dumps(a["dns"], ensure_ascii=False)
            # 多出的那几处要真的在（2026-10-31 补的：以前只查“别处没有不同”，少了它们也不报，见 docs/08 第 19 轮的补记）
            self.assertIn("#" + DNS_GROUP, dns_text, client)
            self.assertEqual(json.loads(dns_text.replace("#" + DNS_GROUP, "")), b["dns"], client)
            hosts = sorted({u.split("://", 1)[1].split("/", 1)[0] for u in a["geox-url"].values()})
            self.assertEqual(hosts, ["testingcf.jsdelivr.net"])
            # 每条后面紧跟它的 UDP 守卫（2026-12-08 起交给代理组的规则都有）
            extra = [x for h in hosts for x in (f"DOMAIN,{h},{DNS_GROUP}", f"AND,((NETWORK,UDP),(DOMAIN,{h})),REJECT")]
            self.assertEqual([r for r in extra if r not in a["rules"]], [], client)
            self.assertEqual([r for r in a["rules"] if r not in extra], b["rules"], client)
            for name, pv in a["proxy-providers"].items():
                self.assertEqual(pv["health-check"]["interval"], SIMPLE_INTERVAL, client)
                pv["health-check"]["interval"] = FULL_INTERVAL
            self.assertEqual(a["proxy-providers"], b["proxy-providers"], client)
            for key in set(a) - {"dns", "rules", "proxy-providers", "proxy-groups"}:
                self.assertEqual(a[key], b[key], f"{client} 的 {key} 应该和完整版相同")

    def test_singbox(self):
        """sing-box：多出的只有境外 DNS（dns-foreign）和规则集下载走的出站；策略组以外的出站（直连、占位）相同。"""
        for client in SIMPLE_CLIENTS:
            if family(client) != "singbox":
                continue
            a, b = copy.deepcopy(parsed(client)), copy.deepcopy(parsed(FULL_OF[client]))
            for sv in a["dns"]["servers"]:
                if "detour" in sv:
                    self.assertEqual(sv["detour"], DNS_GROUP, client)
                    sv["detour"] = FD
            for hc in a.get("http_clients", []):
                self.assertEqual(hc["detour"], DNS_GROUP, client)
                hc["detour"] = FD
            for rs in a["route"]["rule_set"]:
                if "download_detour" in rs:
                    self.assertEqual(rs["download_detour"], DNS_GROUP, client)
                    rs["download_detour"] = FD
            keep = lambda c: [o for o in c["outbounds"] if o["type"] not in ("selector", "urltest")]
            self.assertEqual(keep(a), keep(b), client)
            a.pop("outbounds"), b.pop("outbounds")
            self.assertEqual(a, b, client)


class OfficialRecordsApply(unittest.TestCase):
    """官方内核的核对记录（tests/data/real_sets.json，tools/check_real_routes.py 写的）是拿完整版的配置跑的。简易版的规则段、
    DNS 段只在境外 DNS 走的路上不同：mihomo 的地址后面多了 #境外DNS、多一条把 GEO 数据下载交给它的规则；sing-box 的
    dns-foreign、规则集下载的 detour 是它。把这几处换回完整版的写法，“决定连接和查询交给谁”的那部分（real_data 的
    routing_digest）就和完整版的一模一样——那些记录对简易版同样成立。换掉的那几处（境外 DNS 实际经哪个组、那个组的节点
    挂了会怎样）由 handoff/notes/simple_mihomo 的 E6、E7 用官方内核实测。"""

    def test_routing_digest_equals_the_full_one_apart_from_the_dns_path(self):
        checked = 0
        for client in SIMPLE_CLIENTS:
            fam = family(client)
            if fam not in WITH_DNS_GROUP:
                continue
            t = text(client)
            if fam == "mihomo":
                c = yaml.safe_load(t)
                i = c["rules"].index(f"DOMAIN,testingcf.jsdelivr.net,{DNS_GROUP}")
                extra = c["rules"][i:i + 2]            # 连同紧跟的 UDP 守卫（2026-12-08 起）
                self.assertEqual([r for r in c["rules"] if r.endswith("," + DNS_GROUP)], extra[:1], client)
                self.assertEqual(extra[1:], ["AND,((NETWORK,UDP),(DOMAIN,testingcf.jsdelivr.net)),REJECT"], client)
                c["rules"] = [r for r in c["rules"] if r not in extra]
                c = json.loads(json.dumps(c, ensure_ascii=False).replace("#" + DNS_GROUP, ""))
                norm = yaml.safe_dump(c, allow_unicode=True)
            else:
                norm = t.replace(f'"detour": "{DNS_GROUP}"', f'"detour": "{FD}"').replace(
                    f'"download_detour": "{DNS_GROUP}"', f'"download_detour": "{FD}"')
            self.assertNotEqual(rd.routing_digest(CLIENT_FILES[client], t), rd.routing_digest(CLIENT_FILES[client], norm))
            self.assertEqual(rd.routing_digest(CLIENT_FILES[client], norm),
                             rd.routing_digest(CLIENT_FILES[FULL_OF[client]], text(FULL_OF[client])), client)
            checked += 1
        self.assertEqual(checked, 4)


class GroupStructure(unittest.TestCase):
    def test_group_names_and_kinds(self):
        """组名正好是 group_names()；没有完整版的模式组（X·手动优先、X·自动……）；除了“境外DNS”全是选择组。"""
        for client in SIMPLE_CLIENTS:
            gs = norm_groups(client)
            self.assertEqual(sorted(gs), sorted(group_names(client)), client)
            for name, g in gs.items():
                self.assertEqual(g["kind"], "url-test" if name == DNS_GROUP else "select", f"{client} {name}")
            self.assertFalse([n for n in gs if "·" in n and n != "PayPal·美国固定"], client)

    def test_business_groups_are_the_full_ones(self):
        """业务组（含国外默认的写明成员）、PayPal·美国固定、其他地区：成员和完整版的完全相同；
        Loon、Quantumult X 的后两个多一个占位节点；这两个的筛选是短的那套。"""
        m, _ = model_and_plan()
        for client in SIMPLE_CLIENTS:
            a, b = norm_groups(client), norm_groups(FULL_OF[client])
            for g in m.groups:
                if g.name in a:
                    self.assertEqual(a[g.name]["members"], b[g.name]["members"], f"{client} {g.name}")
            for name in ("PayPal·美国固定", OTHER):
                self.assertEqual((a[name]["members"], got_filter(client, name)),
                                 (b[name]["members"] + holder_of(client, name), simple_filter(client, name)), f"{client} {name}")

    def test_region_groups_list_the_nodes_of_their_own_region(self):
        """六个地区：只按节点筛选的选择组，筛选是短的那套里宽的那条（按名字归到这个地区的全部节点）；
        Loon、Quantumult X 的多一个占位节点，筛选开头多排除占位的名字。Loon 的占位排在筛选后面；Quantumult X 的写在筛选前面
        （官方示例的参数都写在名字后面，写盘前检查核对），筛选另外也收它：官方没写混写时认哪一样，两样都有就不会是空组。"""
        for client in SIMPLE_CLIENTS:
            a = norm_groups(client)
            for r in REGIONS:
                self.assertEqual(a[r]["members"], holder_of(client, r), f"{client} {r} 不该嵌套别的组")
                self.assertEqual(got_filter(client, r), simple_filter(client, r), f"{client} {r}")
                if family(client) == "loon":
                    self.assertEqual(a[r]["filter"], LOON_FILTER[r])
                    self.assertEqual(a[r]["raw"]["members"], [LOON_FILTER[r], r + HOLDER], "占位排在筛选后面：没点过时用真节点")

    def test_foreign_default(self):
        """国外默认：写明的成员正好是七个地区、日本在第一个（首次默认日本），后面接全部节点那条筛选。"""
        for client in SIMPLE_CLIENTS:
            g = norm_groups(client)[FD]
            self.assertEqual(g["members"], FD_MEMBERS, client)
            fam = family(client)
            if fam == "loon":
                self.assertEqual(g["filter"], "F-ALL")
                self.assertEqual(got_filter(client, FD), simple_filter(client, FD))
                self.assertEqual(g["raw"]["members"][-1], "F-ALL", "筛选排在七个地区后面")
            elif fam == "quantumultx":
                self.assertEqual(g["filter"], simple_filter(client, FD), client)
            elif fam == "mihomo":
                self.assertEqual(g["filter"], simple_filter(client, FD), client)
                self.assertTrue(g["raw"]["include-all-providers"])
            elif fam == "stash":
                self.assertEqual(g["filter"], simple_filter(client, FD), client)
                # 用 use 引用订阅，不开 include-all：Stash 早期版本开了它会丢掉写明的七个地区（GPT 在 5.0.0 上实测，2026-12-06）
                self.assertEqual(g["raw"]["use"], list(parsed(client)["proxy-providers"]), client)
                self.assertNotIn("include-all", g["raw"], client)
            else:
                self.assertIsNone(g["filter"], "模板里没有节点：国外默认只有七个地区，不放占位")
                self.assertEqual(g["raw"]["default"], "日本")

    def test_foreign_dns_group(self):
        """境外DNS：只在 mihomo、sing-box；自动测速，节点 = 六个地区严筛选的并集（不含其他地区）；检查间隔 mihomo 1 小时、
        sing-box 10 分钟（使用者 2026-10-31 定的，docs/06 第 23 项 ③）；mihomo 上藏起来、写 max-failed-times，图标借用国外默认的；
        sing-box 的 idle_timeout 不小于检查间隔（10 分钟时是 30 分钟）。"""
        m, _ = model_and_plan()
        strict = m.short_rx.strict
        for client in SIMPLE_CLIENTS:
            gs = norm_groups(client)
            if family(client) not in WITH_DNS_GROUP:
                self.assertNotIn(DNS_GROUP, gs, client)
                continue
            g = gs[DNS_GROUP]
            self.assertEqual(g["members"], [], client)
            if family(client) == "mihomo":
                raw = g["raw"]
                self.assertEqual(raw["filter"], "`".join(strict[REGION_IDS[r]] for r in REGIONS))
                self.assertEqual(raw["filter"].count("`"), 5)
                self.assertTrue(raw["hidden"])
                self.assertEqual(raw["interval"], SIMPLE_INTERVAL)
                self.assertEqual(raw.get("max-failed-times"), 3)
                self.assertEqual(raw["empty-fallback"], "REJECT")
                self.assertEqual(raw["icon"], m.icon_url(FD))
                # 完整版的自动组照旧 300 秒、不写 max-failed-times（完整版不改）
                full = norm_groups(FULL_OF[client])["日本·自动"]["raw"]
                self.assertEqual(full["interval"], FULL_INTERVAL)
                self.assertNotIn("max-failed-times", full)
            else:
                raw = g["raw"]
                self.assertEqual((raw["interval"], raw["idle_timeout"]), ("600s", "30m"), client)
                self.assertEqual(m.simple["singbox_foreign_dns_interval_s"], 600)
                self.assertEqual(raw["outbounds"], [emit_singbox.PLACEHOLDER_TAG], "模板里没有节点")
                full = norm_groups(FULL_OF[client])["日本·自动"]["raw"]
                self.assertEqual((full["interval"], full["idle_timeout"]), ("300s", "30m"))

    def test_stash_group_intervals(self):
        """Stash 文档“定时执行延迟测试”——默认每 600 秒给组里的代理测一次延迟（select 组也测、嵌套的递归测），interval 写负数才不测。
        使用者 2026-10-31 定的：简易版每个组每小时测一次（interval: 3600，刷新显示的延迟；R20-F01 时是 -1）；
        完整版的选择组不测（interval: -1），自动测速、故障转移、负载均衡组照旧 300 秒、lazy。"""
        m, _ = model_and_plan()
        self.assertEqual((m.simple["stash_group_interval_s"], m.hc["stash_select_interval_s"]), (3600, -1))
        for client in SIMPLE_CLIENTS:
            if family(client) != "stash":
                continue
            gs = norm_groups(client)
            self.assertEqual(len(gs), 51, client)
            self.assertEqual({n: g["raw"].get("interval") for n, g in gs.items() if g["raw"].get("interval") != 3600}, {}, client)
            self.assertEqual({n for n, g in gs.items() if "lazy" in g["raw"]}, set(), client)
            full = norm_groups(FULL_OF[client])
            self.assertEqual({n: g["raw"].get("interval") for n, g in full.items() if g["kind"] == "select" and g["raw"].get("interval") != -1},
                             {}, FULL_OF[client])
            self.assertEqual(sum(1 for g in full.values() if g["kind"] == "select"), 57)
            self.assertEqual({(g["raw"]["interval"], g["raw"]["lazy"]) for g in full.values() if g["kind"] != "select"}, {(FULL_INTERVAL, True)})

    def test_icons(self):
        """每个组都有图标（sing-box 没有图标字段），地址和完整版同名组的相同；“境外DNS”借用“国外默认”的图。"""
        m, _ = model_and_plan()
        for client in SIMPLE_CLIENTS:
            fam = family(client)
            if fam == "singbox":
                continue
            for name, g in norm_groups(client).items():
                raw = g["raw"]
                if fam in ("mihomo", "stash"):
                    icon = raw.get("icon")
                else:
                    line = [ln for ln in text(client).splitlines() if re.match(rf"^(?:static=)?{re.escape(name)} ?[=,]", ln)]
                    self.assertEqual(len(line), 1, f"{client} {name}")
                    icon = re.search(r"img-url ?= ?(\S+)$", line[0]).group(1)
                self.assertEqual(icon, m.icon_url(DNS_GROUP if name == DNS_GROUP else name), f"{client} {name}")
        self.assertEqual(m.icon_url(DNS_GROUP), m.icon_url(FD))


class SingboxWithNodes(unittest.TestCase):
    """sing-box 的节点是生成时按同一套正则分进组里的：拿样例节点生成一次，看每个组里是谁。期望按名字人工写。"""

    @classmethod
    def setUpClass(cls):
        cls.out, _, cls.renamed = convert(NODE_SAMPLES, emit_singbox.reserved_tags(model_and_plan()[0], simple=True))
        m, p = model_and_plan()
        cls.conf = {v: json.loads(emit_singbox.build(m, p, v, cls.out, cls.renamed, simple=True)) for v in ("1.14", "1.12")}

    def members(self, v, tag):
        ob = {o["tag"]: o for o in self.conf[v]["outbounds"]}
        return [self.renamed.get(t, t) for t in ob[tag]["outbounds"]]

    def test_nodes_in_groups(self):
        names = [p["name"] for p in NODE_SAMPLES]
        for v in ("1.14", "1.12"):
            self.assertEqual(self.members(v, "香港"), ["香港 SS", "香港 SS 无 UDP"])
            self.assertIn("日本", self.members(v, "日本"), "和组同名的节点改名以后仍按原名进日本组")
            fd = self.members(v, FD)
            self.assertEqual(fd[:7], FD_MEMBERS)
            converted = [self.renamed.get(o["tag"], o["tag"]) for o in self.out]
            self.assertTrue(set(converted) <= set(names))
            # 期望用逐步判断（generator/regions.py 的 Classifier，和拼出来的正则是两套实现）算：
            # 国外默认 = 进了任何一个组的节点（不是提示行）；境外DNS = 名字只指向一个地区的节点（严的那套）
            cl = regions.Classifier(model_and_plan()[0].region_spec)
            self.assertEqual(fd[7:], [n for n in converted if cl.classify(n).groups], "国外默认：七个地区后面是全部节点")
            dns = self.members(v, DNS_GROUP)
            self.assertTrue(dns)
            self.assertEqual(dns, [n for n in converted if cl.classify(n).auto], "境外DNS = 名字只指向一个地区的节点")
            self.assertNotIn("DIRECT", dns, "说不清地区的名字不进境外DNS")
            ob = {o["tag"]: o for o in self.conf[v]["outbounds"]}
            self.assertEqual(ob[FD]["default"], "日本")
            self.assertEqual(verify.check_singbox(json.dumps(self.conf[v], ensure_ascii=False)), [], v)
            self.assertEqual(verify.check_simple("singbox", json.dumps(self.conf[v], ensure_ascii=False), simple_spec()), [], v)

    def test_reserved_tags_per_layout(self):
        """R20-F02：完整版、简易版各自只避开本版的组名，节点各转换一次。完整版那一套正好是完整版模板里节点以外的全部出站标签
        （和 r19 相同，没有“境外DNS”），简易版那一套正好是简易版模板里的（模板没有节点，所以出站全是组、DIRECT 和占位）。"""
        m = model_and_plan()[0]
        files = outputs()
        for simple, rel in ((False, "sing-box/sing-box-1.14.json"), (True, "sing-box/sing-box-simple-1.14.json"),
                            (False, "sing-box/sing-box-1.12.json"), (True, "sing-box/sing-box-simple-1.12.json")):
            self.assertEqual(emit_singbox.reserved_tags(m, simple), {o["tag"] for o in json.loads(files[rel])["outbounds"]}, rel)
        self.assertNotIn(DNS_GROUP, emit_singbox.reserved_tags(m))
        self.assertTrue({DNS_GROUP, "日本", "国外默认", "无可用节点", "DIRECT"} <= emit_singbox.reserved_tags(m, simple=True))
        self.assertNotIn("日本·自动", emit_singbox.reserved_tags(m, simple=True))


class NodesPerLayout(unittest.TestCase):
    """R20-F02：build.py 给 sing-box 带节点生成时，完整版、简易版各自转换节点。节点叫“境外DNS”时完整版不改名（和 r19 一样，
    完整版的生成结果不因为有了简易版而变），简易版改名；转换报告另写一段简易版不同的地方。“境外DNS”一个节点都没有时报告里也写出来。"""

    def run_build(self, proxies):
        import contextlib
        import io
        import shutil
        import tempfile
        d = tempfile.mkdtemp()
        try:
            # 统一源复制一份（不带 local.yaml：本机有个人覆盖时，私密产物会带上它，和下面按公开模型算的比不上）
            shutil.copytree(os.path.join(ROOT, "source"), os.path.join(d, "source"), ignore=shutil.ignore_patterns("local.yaml"))
            nodes = os.path.join(d, "nodes.yaml")
            with open(nodes, "w", encoding="utf-8") as f:
                yaml.safe_dump({"proxies": proxies}, f, allow_unicode=True, sort_keys=False)
            with contextlib.redirect_stdout(io.StringIO()):
                rc = build.main(["--out", os.path.join(d, "out"), "--singbox-nodes", nodes], root=d)
            self.assertEqual(rc, 0)
            priv = os.path.join(d, "out", "private")
            out = {}
            for n in ("sing-box-1.14.json", "sing-box-1.12.json", "sing-box-simple-1.14.json", "sing-box-simple-1.12.json",
                      "sing-box-节点转换报告.txt"):
                with open(os.path.join(priv, n), encoding="utf-8") as f:
                    out[n] = f.read()
            return out
        finally:
            shutil.rmtree(d)

    def test_full_version_keeps_r19_names(self):
        m, p = model_and_plan()
        extra = {"name": DNS_GROUP, "type": "socks5", "server": "dns-node.example.net", "port": 1080, "udp": True}
        proxies = NODE_SAMPLES + [extra]
        out = self.run_build(proxies)
        # 完整版：和只按完整版的组名转换出来的逐字相同（r19 的做法），“境外DNS”这个节点不改名
        conv, _, renamed = convert(proxies, emit_singbox.reserved_tags(m))
        self.assertNotIn(DNS_GROUP, renamed.values())
        for v in ("1.14", "1.12"):
            self.assertEqual(out[f"sing-box-{v}.json"], emit_singbox.build(m, p, v, conv, renamed), v)
            tags = [o["tag"] for o in json.loads(out[f"sing-box-{v}.json"])["outbounds"]]
            self.assertIn(DNS_GROUP, tags, "完整版里节点照原名")
            simple = json.loads(out[f"sing-box-simple-{v}.json"])
            ob = {o["tag"]: o for o in simple["outbounds"]}
            self.assertEqual(ob[DNS_GROUP]["type"], "urltest", "简易版里“境外DNS”是内部组")
            renamed_tag = [t for t, o in ob.items() if o.get("server") == "dns-node.example.net"]
            self.assertEqual(renamed_tag, [DNS_GROUP + "（节点）"], "简易版里同名的节点改名")
            self.assertEqual(verify.check_simple("singbox", out[f"sing-box-simple-{v}.json"], simple_spec()), [], v)
        rep = out["sing-box-节点转换报告.txt"]
        self.assertIn("简易版（sing-box-simple-*.json）和完整版不同的地方：", rep)
        self.assertIn(f"{DNS_GROUP}：完整版里叫 {DNS_GROUP}，简易版里叫 {DNS_GROUP}（节点）", rep)
        self.assertNotIn("没有匹配到任何节点（六个地区", rep)
        # 没有简易版特有的差别时，报告里不多那一段
        self.assertNotIn("简易版（sing-box-simple", self.run_build(NODE_SAMPLES)["sing-box-节点转换报告.txt"])

    def test_report_says_when_the_foreign_dns_group_is_empty(self):
        proxies = [{"name": n, "type": "socks5", "server": f"n{i}.example.net", "port": 1080, "udp": True}
                   for i, n in enumerate(["德国 01", "英国 02", "日本-美国 03"])]
        out = self.run_build(proxies)
        ob = {o["tag"]: o for o in json.loads(out["sing-box-simple-1.14.json"])["outbounds"]}
        self.assertEqual(ob[DNS_GROUP]["outbounds"], [emit_singbox.PLACEHOLDER_TAG])
        self.assertIn(f"简易版的“{DNS_GROUP}”没有匹配到任何节点", out["sing-box-节点转换报告.txt"])


class AllNodesRegex(unittest.TestCase):
    """“全部节点”（简易版的“国外默认”用）：一条正则，必须等于宽的七条取并集，也等于逐步判断里“进了某个组”的那些。"""

    @staticmethod
    def names():
        names = list(sample_expected()) + [n for n, _ in country_names()]
        names += [z["city"] + " 01" for z in reference()["tz_cities"]] + [n for n, _ in word_names()]
        return list(dict.fromkeys(names))

    def check(self, sp, names):
        loose, _ = regions.compose_all(sp)
        rx = {k: re.compile(v) for k, v in loose.items()}
        any_rx = re.compile(regions.compose_any(sp))
        cl = regions.Classifier(sp)
        bad = []
        for n in names:
            union = any(r.search(n) for r in rx.values())
            if bool(any_rx.search(n)) != union or union != bool(cl.classify(n).groups):
                bad.append((n, bool(any_rx.search(n)), union, cl.classify(n).groups))
        return bad

    def test_samples(self):
        names = self.names()
        self.assertGreater(len(names), 20000)
        bad = self.check(model_and_plan()[0].region_spec, names)
        self.assertEqual(bad[:10], [], f"共 {len(bad)} 个")

    def test_info_lines_and_placeholders(self):
        """提示行一个都不进；Stash 的占位节点名能被它选中（所以 Stash 那份另外排除了占位节点）。"""
        m = model_and_plan()[0]
        any_rx = re.compile(m.node_regex_any())
        info = load_yaml("node_names.yaml")["expect"]["info"]
        self.assertGreater(len(info), 20)
        self.assertEqual([n for n in info if any_rx.search(n)], [])
        holders = list(emit_stash.placeholders(m).values())
        self.assertTrue(all(any_rx.search(n) for n in holders))
        st = re.compile(emit_stash.filter_regex(m, NodeFilter(label="all", regex=m.node_regex_any())))
        self.assertEqual([n for n in holders + ["DIRECT", "direct", "REJECT", "Reject-Drop"] if st.search(n)], [])
        self.assertTrue(all(st.search(n) for n in FD_MEMBERS),
                        "Stash 文档没写 filter 管不管写明的成员；管的话七个地区的名字也要能通过")

    def test_random_names_and_local_overlay(self):
        """随机拼的名字（种子固定），公开词表和带本地补充样例的词表各跑一遍；本地补充里指定成 none 的名字不进。"""
        with open(f"{ROOT}/source/regions.yaml", encoding="utf-8") as f:
            data = yaml.safe_load(f)
        overlay_spec, errors = regions.parse(data, OVERLAY["node_names"])
        self.assertEqual(errors, [])
        for label, sp, count, seed in (("公开词表", model_and_plan()[0].region_spec, 20000, 20261021),
                                       ("带本地补充", overlay_spec, 6000, 21)):
            rnd = random.Random(seed)
            words = [x for w in sp.regions + [sp.other] for x in w.words + w.latin + [regions.flag(c) for c in w.flags]]
            info = sp.info_words + sp.info_colon + sp.info_latin + sp.info_always[:2]
            extra = sp.after + sp.before + sp.arrows + sp.unlock + list(sp.assign)
            tags = ["01", "IPLC", "x0.5", "|", "-", " ", "[", "]", "【", "】", "·", "Premium", "#", "：", ":", "流量", "群", "０１"]
            flags = [regions.flag(c) for c in ("CN", "EU", "UN", "GB", "DE", "MO")]
            names = []
            for _ in range(count):
                parts = [rnd.choice(words if r < 0.4 else flags if r < 0.5 else info if r < 0.62 else extra if r < 0.75 else tags)
                         for r in (rnd.random() for _ in range(rnd.randint(1, 5)))]
                names.append(rnd.choice(["", " ", "-"]).join(parts).strip())
            names += list(sp.assign)
            bad = self.check(sp, [n for n in names if n])
            self.assertEqual(bad[:10], [], f"{label}：共 {len(bad)} 个")
        none = [n for n, rid in overlay_spec.assign.items() if rid == regions.NONE]
        self.assertTrue(none, "本地补充样例里要有指定成 none 的名字")
        any_rx = re.compile(regions.compose_any(overlay_spec))
        self.assertEqual([n for n in none if any_rx.search(n)], [])

    def test_portable_and_bounded(self):
        """和另外 13 条一样：没有会被当成分隔符的字符，只用三个引擎都支持的写法，不超过 16,000 字节（本项目自己定的上限）。"""
        rx = model_and_plan()[0].node_regex_any()
        for bad in (",", '"', "`", "=", " ", "\n", "\t", "(?=", "(?<=", "(?>", "(?P", "\\b", "\\d", "\\w", "{"):
            self.assertNotIn(bad, rx)
        self.assertTrue(rx.startswith("(?i)^") and rx.endswith(".*$"))
        self.assertLess(len(rx.encode("utf-8")), 16000)


class QuantumultXPinnedNode(unittest.TestCase):
    def test_pinned_paypal_node_keeps_its_placeholder(self):
        """local.yaml 指定了 PayPal 固定节点时：筛选是“名称完全相同”，另外收美国的占位（那个节点被删掉以后不是空组），别的都不收。"""
        m, plan = model_and_plan()
        m = copy.deepcopy(m)
        m.special_entries["paypal_fixed"]["pinned_node_name"] = "🇺🇸 美国 PayPal, 专用 01"
        t = emit_qx.build(m, plan, simple=True)
        line = next(x for x in t.splitlines() if x.startswith("static=PayPal·美国固定, "))
        self.assertTrue(line.startswith("static=PayPal·美国固定, 美国·无可用节点, server-tag-regex="), line[:80])
        rx = re.compile(line.split("server-tag-regex=", 1)[1].split(",", 1)[0])
        names = ["🇺🇸 美国 PayPal, 专用 01", "🇺🇸 美国 PayPal, 专用 02", "美国·无可用节点", "香港·无可用节点", "美国 01"]
        self.assertEqual([x for x in names if rx.search(x)], [names[0], names[2]])


class Verifier(unittest.TestCase):
    """写盘前检查（generator/verify.py）对简易版：现在的产物没有问题；几种坏写法都拦得住。"""

    def check(self, client, t):
        return verify.check_outputs({SIMPLE_FILES[client]: t}, spec=simple_spec())

    def test_generated_outputs_pass(self):
        files = outputs()
        self.assertEqual(verify.check_outputs(files, own=verify.own_files(model_and_plan()[0], files), spec=simple_spec()), [])

    def test_simple_files_are_not_skipped(self):
        """以前按完整文件名认 Loon / Quantumult X / Stash 的配置，新文件名会被悄悄跳过；现在按格式认，认不出的算错，
        有简易版而没给核对参数也算错。"""
        for client in SIMPLE_CLIENTS:
            self.assertTrue(verify.config_kind(SIMPLE_FILES[client].rsplit("/", 1)[-1]), client)
            probs = verify.check_outputs({SIMPLE_FILES[client]: text(client)})
            self.assertTrue(any("缺少参数" in p for p in probs), client)
        probs = verify.check_outputs({"loon/loon-lite.conf": text("loon"), "x/notes.txt": "x", "manifest.json": "{}"})
        self.assertEqual(len(probs), 1)
        self.assertIn("认不出", probs[0])
        broken = text("loon-simple").replace("FINAL,国外默认", "FINAL,不存在的组")
        self.assertTrue(any("目标不存在" in p for p in self.check("loon-simple", broken)))

    def test_layout_breakage_is_caught(self):
        cases = [
            # 地区组里塞进完整版的模式组 / 嵌套组
            ("loon-simple", lambda t: t.replace("日本 = select,F-JP", "日本 = select,日本·自动,F-JP\n日本·自动 = url-test,F-JP,url = http://x,interval = 300"),
             "模式组"),
            ("quantumultx-simple", lambda t: t.replace("static=日本, 日本·无可用节点, server-tag-regex=",
                                                       "static=日本, 日本·无可用节点, 香港, server-tag-regex="), "只按节点筛选"),
            # 国外默认少了一个地区、筛选排到前面
            ("loon-simple", lambda t: t.replace("国外默认 = select,日本,香港,韩国,", "国外默认 = select,日本,香港,"), "七个地区"),
            ("loon-simple", lambda t: t.replace("国外默认 = select,日本,香港,韩国,台湾,新加坡,美国,其他地区,F-ALL",
                                                "国外默认 = select,F-ALL,日本,香港,韩国,台湾,新加坡,美国,其他地区"), "写明的组、节点筛选、占位节点"),
            # Loon 的占位节点（2026-12-22）：少了（空组可能直连）、排到真节点前面（没点过就连不上）、放错地区、放进国外默认、
            # 筛选会收它、连到别的地址
            ("loon-simple", lambda t: t.replace("日本 = select,F-JP,日本·无可用节点,", "日本 = select,F-JP,"), "简易版的 日本 应该写明一个占位节点"),
            ("loon-simple", lambda t: t.replace("日本 = select,F-JP,日本·无可用节点,", "日本 = select,日本·无可用节点,F-JP,"),
             "写明的组、节点筛选、占位节点"),
            ("loon-simple", lambda t: t.replace("PayPal·美国固定 = select,F-PAYPAL,美国·无可用节点,",
                                                "PayPal·美国固定 = select,F-PAYPAL,日本·无可用节点,"),
             "简易版的 PayPal·美国固定 应该写明一个占位节点"),
            ("loon-simple", lambda t: t.replace("PayPal·美国固定 = select,F-PAYPAL,", "PayPal·美国固定 = select,F-US,"),
             "PayPal·美国固定 的筛选应该只收美国的家宽"),
            ("loon-simple", lambda t: t.replace("美国,其他地区,F-ALL,", "美国,其他地区,F-ALL,日本·无可用节点,"), "简易版的 国外默认 应该没有占位节点"),
            ("loon-simple", lambda t: t.replace('F-ALL = NameRegex, FilterKey = "(?i)^' + NO_PH, 'F-ALL = NameRegex, FilterKey = "(?i)^'),
             "筛选 F-ALL 会挑中占位节点"),
            ("loon-simple", lambda t: t.replace("日本·无可用节点 = HTTP,127.0.0.1,1", "日本·无可用节点 = HTTP,127.0.0.1,7890"), "应连本机 1 号端口"),
            ("loon-simple", lambda t: t.replace("韩国·无可用节点 = HTTP,127.0.0.1,1\n", ""), "应该正好是七个占位节点"),
            # Quantumult X 的占位节点（2026-12-22）：同上几种，另有写到筛选后面（官方示例的参数都在名字后面）、同一行写了两遍、没有 tag
            ("quantumultx-simple", lambda t: t.replace("static=日本, 日本·无可用节点, ", "static=日本, "), "简易版的 日本 应该写明一个占位节点"),
            ("quantumultx-simple", lambda t: t.replace("static=PayPal·美国固定, 美国·无可用节点, ", "static=PayPal·美国固定, 日本·无可用节点, "),
             "简易版的 PayPal·美国固定 应该写明一个占位节点"),
            ("quantumultx-simple", lambda t: t.replace("static=国外默认, 日本, ", "static=国外默认, 日本·无可用节点, 日本, "),
             "简易版的 国外默认 应该没有占位节点"),
            ("quantumultx-simple", lambda t: t.replace("其他地区, server-tag-regex=(?i)^" + NO_PH, "其他地区, server-tag-regex=(?i)^"),
             "筛选 国外默认 会挑中占位节点"),
            # 筛选不收自己的占位（只认筛选时又是空组）、收成了别的地区的
            ("quantumultx-simple", lambda t: t.replace("server-tag-regex=(?i)^(?:日本·无可用节点$|", "server-tag-regex=(?i)^(?:日本·没有这个$|"),
             "简易版的筛选 日本 应该正好也收占位节点 日本·无可用节点，实际 []"),
            ("quantumultx-simple", lambda t: t.replace("server-tag-regex=(?i)^(?:日本·无可用节点$|", "server-tag-regex=(?i)^(?:韩国·无可用节点$|"),
             "简易版的筛选 日本 应该正好也收占位节点 日本·无可用节点，实际 ['韩国·无可用节点']"),
            ("quantumultx-simple", lambda t: re.sub(r"(static=日本), 日本·无可用节点, (server-tag-regex=[^,]*)", r"\1, \2, 日本·无可用节点", t),
             "server-tag-regex 应该排在写明的成员后面"),
            ("quantumultx-simple", lambda t: t.replace("http=127.0.0.1:1, fast-open=false, udp-relay=false, tag=日本·",
                                                       "http=127.0.0.1:7890, fast-open=false, udp-relay=false, tag=日本·"), "应连本机 1 号端口"),
            ("quantumultx-simple", lambda t: t.replace("udp-relay=false, tag=日本·", "udp-relay=true, tag=日本·"), "不转发 UDP"),
            ("quantumultx-simple", lambda t: t.replace("http=127.0.0.1:1, fast-open=false, udp-relay=false, tag=韩国·无可用节点\n", ""),
             "应该正好是七个占位节点"),
            ("quantumultx-simple", lambda t: t.replace("\nhttp=127.0.0.1:1, fast-open=false, udp-relay=false, tag=韩国·无可用节点\n",
                                                       "\nhttp=127.0.0.1:1, fast-open=false, udp-relay=false, tag=韩国·无可用节点" * 2 + "\n"),
             "写了不止一行"),
            ("quantumultx-simple", lambda t: t.replace("udp-relay=false, tag=韩国·无可用节点", "udp-relay=false"), "有一行没有 tag"),
            # 没有订阅：Loon、Stash、mihomo 早就查，Quantumult X 是 2026-12-22 补的
            ("quantumultx-simple", lambda t: re.sub(r"(?m)^https://REPLACE-ME.*\n", "", t), "[server_remote] 是空的"),
            ("quantumultx-simple", lambda t: t.replace("tag=主机场, update-interval=86400, opt-parser=false", "tag=主机场, update-interval=86400, opt-parser=true"),
             "简易版订阅 主机场 应写 opt-parser=false"),
            # Claude 组（2026-12-22）：五个地区、这个先后
            ("loon-simple", lambda t: t.replace("Claude = select,新加坡,台湾,", "Claude = select,台湾,新加坡,"), "Claude 组的成员应正好是"),
            ("mihomo-simple-profile", lambda t: t.replace("proxies: [新加坡, 台湾, 日本, 美国, 韩国]", "proxies: [新加坡, 台湾, 日本, 美国, 韩国, 国外默认]"),
             "Claude 组的成员应正好是"),
            ("stash-simple", lambda t: t.replace("proxies: [日本, 香港, 韩国, 台湾, 新加坡, 美国, 其他地区]",
                                                 "proxies: [日本, 香港, 台湾, 新加坡, 美国, 其他地区]"), "七个地区"),
            # 简易版里出现自动类的组
            ("quantumultx-simple", lambda t: t.replace("static=香港, 香港·无可用节点, ", "url-latency-benchmark=香港, 香港·无可用节点, "),
             "应该是选择组"),
            # Stash：组上没写 interval（会按默认每 600 秒测速，R20-F01）、写成别的数（2026-10-31 起应是 3600：每小时刷新延迟）
            ("stash-simple", lambda t: t.replace("    interval: 3600\n", "", 1), "interval: 3600"),
            ("stash-simple-strict", lambda t: t.replace("    interval: 3600\n", "    interval: -1\n", 1), "interval: 3600"),
            # mihomo：境外 DNS 没经内部组、组名拼错（mihomo 会把它当网卡名）、GEO 数据主机没交给它、内部组没藏、检查间隔不对
            ("mihomo-simple-profile", lambda t: t.replace("https://1.1.1.1/dns-query#境外DNS", "https://1.1.1.1/dns-query"), "#境外DNS"),
            ("mihomo-simple-profile", lambda t: t.replace("#境外DNS'", "#境外DN'"), "网卡名"),
            # 连同紧跟的 UDP 守卫一起去掉（只去掉规则那一行，剩下的守卫缩进不对，YAML 都读不出来）
            ("mihomo-simple-profile", lambda t: t.replace("  - DOMAIN,testingcf.jsdelivr.net,境外DNS\n"
                                                          "  - AND,((NETWORK,UDP),(DOMAIN,testingcf.jsdelivr.net)),REJECT\n", ""), "GEO 数据"),
            ("mihomo-simple-profile", lambda t: t.replace("- DOMAIN,testingcf.jsdelivr.net,境外DNS\n",
                                                          "- DOMAIN-SUFFIX,jsdelivr.net,国外默认\n  - DOMAIN,testingcf.jsdelivr.net,境外DNS\n"),
             "先被"),
            ("mihomo-simple-profile", lambda t: t.replace("  hidden: true\n", "  hidden: false\n"), "藏起来"),
            ("mihomo-simple-profile", lambda t: t.replace("    interval: 3600\n", "    interval: 300\n", 1), "健康检查间隔"),
            # sing-box：境外 DNS / 规则集下载走国外默认、间隔超过 idle_timeout
            ("singbox-simple-1.14", lambda t: t.replace('"detour": "境外DNS"', '"detour": "国外默认"', 1), "应该经 境外DNS"),
            ("singbox-simple-1.12", lambda t: t.replace('"download_detour": "境外DNS"', '"download_detour": "国外默认"', 1), "应该经 境外DNS"),
            ("singbox-simple-1.14", lambda t: t.replace('"interval": "600s"', '"interval": "3600s"', 1), "idle_timeout"),
            # sing-box 的“境外DNS”又用回 mihomo 的 1 小时（2026-10-31 起 sing-box 是 10 分钟，docs/06 第 23 项）
            ("singbox-simple-1.12", lambda t: t.replace('"interval": "600s",\n      "tolerance": 50,\n      "idle_timeout": "30m"',
                                                        '"interval": "3600s",\n      "tolerance": 50,\n      "idle_timeout": "3600s"', 1),
             "检查间隔应该是 600 秒"),
        ]
        for client, mutate, want in cases:
            t = mutate(text(client))
            self.assertNotEqual(t, text(client), f"{client}：替换没有生效（{want}）")
            probs = self.check(client, t)
            self.assertTrue(any(want in p for p in probs), f"{client} 应该报“{want}”，实际：{probs[:5]}")

    def test_duration_parser(self):
        self.assertEqual([verify._duration_s(x) for x in ("300s", "30m", "1h", "1h30m", "3600s", "1.5s", "250ms")],
                         [300, 1800, 3600, 5400, 3600, 1.5, 0.25])
        for bad in ("", "30", "5x", "1h 30m", "m"):
            self.assertIsNone(verify._duration_s(bad), bad)
        self.assertEqual([emit_singbox.idle_timeout(x) for x in (300, 1800, 1801, 3600)], ["30m", "30m", "1801s", "3600s"])


class SourceSettings(unittest.TestCase):
    """project.yaml 的 simple 一节写错时，生成直接报错。"""

    def test_bad_values_are_rejected(self):
        good = dict(model_and_plan()[0].simple)
        self.assertEqual(_check_simple(good), [])
        self.assertTrue(_check_simple(None))
        for key, value in (("version", "2026-10-21"), ("version", "v1"), ("health_check_interval_s", 30),
                           ("health_check_interval_s", "3600"), ("health_check_interval_s", True),
                           ("singbox_foreign_dns_interval_s", 30), ("singbox_foreign_dns_interval_s", "600"),
                           ("singbox_foreign_dns_interval_s", -1), ("stash_group_interval_s", 0), ("stash_group_interval_s", 30),
                           ("stash_group_interval_s", True), ("stash_group_interval_s", "3600"), ("stash_group_interval_s", 3600.0),
                           ("foreign_dns_group", ""), ("foreign_dns_group", "境外 DNS"), ("foreign_dns_group", "a#b"),
                           ("foreign_dns_group", "a&b"), ("foreign_dns_group", "a=b"), ("foreign_dns_group", "a,b"),
                           ("foreign_dns_group", 1)):
            self.assertTrue(_check_simple({**good, key: value}), (key, value))
        self.assertTrue(_check_simple({**good, "extra": 1}))
        missing = dict(good)
        missing.pop("version")
        self.assertTrue(_check_simple(missing))

    def test_internal_group_name_must_be_new(self):
        import shutil
        import tempfile
        from generator.model import load
        with tempfile.TemporaryDirectory() as d:
            for sub in ("source", "generator"):
                shutil.copytree(f"{ROOT}/{sub}", f"{d}/{sub}", ignore=shutil.ignore_patterns("local.yaml", "__pycache__"))
            path = f"{d}/source/project.yaml"
            with open(path, encoding="utf-8") as f:
                t = f.read()
            self.assertIn("foreign_dns_group: 境外DNS", t)
            with open(path, "w", encoding="utf-8") as f:
                f.write(t.replace("foreign_dns_group: 境外DNS", "foreign_dns_group: 日本"))
            with self.assertRaises(SourceError) as e:
                load(d, include_local=False)
            self.assertIn("重名", str(e.exception))


if __name__ == "__main__":
    unittest.main()
