"""离线 DNS 回归。执行 python3 -I -B device-tools/continue_dns_regression.py。
只读本项目固定公开占位文件及脱敏记录。标准输出为 JSON，不运行补丁或其他脚本。
"""
from collections import Counter
import hashlib
from ipaddress import ip_address, ip_network
import json
from pathlib import Path
import re
import sys
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT.with_name(ROOT.name + "-进度备份") / "20261220-085612.zip"
ENTRY = "本机续写/loon-jiakuan.conf"
BASE = "379870de3a620f97d51767f1275a7af45db8783611ea8894e2057b0b696ae5d3"
RULE = "DEST-PORT,53,REJECT"
PINS = {
    "fix/loon-dns-9daa3f9.patch": "c8d4f789919084d022afc0f36ee5911c20e4b00b591641587a44e914056dd348",
    "fix/loon-guard53-optional-after-dns.patch": "f3228ff61aca9bff8123502f53dcc225b4b2fdec7bb32bd3171d7f5f5035fb97",
    "fix/loon-jiakuan-9daa3f9-dns-fix.conf": "cc7ae3c0d3b38a69459c06a5f3107fde41e5cbe14d5f827ac2f311c8558f7319",
    "fix/loon-jiakuan-9daa3f9-dns-guard-experimental.conf": "8f6f6ad4cd2152cf173008a76f9d3d0351336f896d3cbc964dabad021024279e",
    "results/compare-runs.json": "fa35d762ef1c343330602d487daa6c98dd087f07909e6d7d8735532f9b942750",
    "results/local-test-233353-matched.json": "ddcd21de8de58570f435b8b819c42b8e03620ddf66afcbf81dc13a1cfa3d3cb0",
    "results/local-test-233739-matched.json": "7285c93bfafe39fefeeb47cbc21c94ee6607c4af1fe7969995cfa0e0615209ef",
    "results/local-test-234117-matched.json": "dab11f37f353470508dac724104a5a2b34dc55ef34dc0216bc04e281c39fdc9c",
    "results/local-test-233435-candidate.json": "b709f630947b02fbbb41a81876cd080c0e65df07fee5eeecc395a0f816e96350",
    "results/local-test-233533-candidate.json": "85f89a08cdd38a9067e2c01a99fed1c38ef2785a882ad7ea4b815eb3c7932d2b",
    "results/local-test-233905-candidate.json": "51ea71a6ab0dffcce996024e13b74df31353f464d68cd4424d76455d278da2fb",
    "results/dns-checks-20261220-000802.json": "88e7ec6eb7f3e6be67cf0d1e0a137d1797db39ee1c4de00358ae2854e6736491",
    "results/dns-checks-20261220-000847.json": "cbb4d563fd6e08d673b11a033ce49d5d55f682219d1bc17b8a4f137024ba21a3",
    "results/dns-checks-20261220-000939.json": "9b62b4fdd6f6521bc010017e49989ddb96704f4b6ed0f5dfaaaf46d804431dd4",
    "results/dns-checks-20261220-001046.json": "5a2cf2ab3901ea9d6e27795e7f93e713f84e778bf32418e53ef64b811663a7c9",
    "results/dns-checks-20261220-001140.json": "63e85f4c81a8f7bdbfbf2da1f4ef9993b94fc3b09cecdb0dcba88479a65a07a7"
}
FIX_PATCH, GUARD_PATCH, FIX, GUARD, SUMMARY = list(PINS)[:5]
EXPERIMENTS = ("000802", "000847", "000939", "001046", "001140")
MODE = ("candidate", "candidate+all53", "candidate+guard53", "candidate", "candidate+guard53")


def require(ok):
    if not ok:
        raise ValueError("inconsistent reference or evidence")


def checked(raw, expected):
    require(hashlib.sha256(raw).hexdigest() == expected)
    return raw.decode("utf-8")


def read_pinned(name):
    require(name in PINS)
    p = ROOT / name
    require(not p.is_symlink() and not p.parent.is_symlink())
    return checked(p.read_bytes(), PINS[name])


def baseline():
    require(not ARCHIVE.parent.is_symlink() and not ARCHIVE.is_symlink())
    with ZipFile(ARCHIVE) as z:
        entries = [item for item in z.infolist() if item.filename == ENTRY]
        require(len(entries) == 1 and 0 < entries[0].file_size < 2_000_000)
        return checked(z.read(entries[0]), BASE)


def apply_dist(text, patch, reverse=False):
    """只对 dist/loon/loon-jiakuan.conf 的统一差异做逐字节上下文匹配。"""
    old = text.splitlines(keepends=True)
    lines = patch.splitlines(keepends=True)
    target = "dist/loon/loon-jiakuan.conf"
    marker = "+++ b/" + target + "\n"
    require(lines.count(marker) == 1)
    i = lines.index(marker) + 1
    require(lines[i - 2] == "--- a/" + target + "\n")
    pos = 0
    out = []
    hunks = 0
    while i < len(lines) and not lines[i].startswith("diff --git "):
        header = re.match(r"^@@ -(\d+),(\d+) \+(\d+),(\d+) @@", lines[i])
        require(header)
        start, size, new_start, new_size = map(int, header.groups())
        i += 1
        before, after = [], []
        while i < len(lines) and lines[i][:1] in (" ", "+", "-"):
            sign, content = lines[i][0], lines[i][1:]
            if sign != "+":
                before.append(content)
            if sign != "-":
                after.append(content)
            i += 1
        require(len(before) == size and len(after) == new_size)
        if reverse:
            start, new_start, before, after = new_start, start, after, before
        require(start - 1 >= pos and old[start - 1:start - 1 + len(before)] == before)
        out.extend(old[pos:start - 1])
        require(len(out) == new_start - 1)
        out.extend(after)
        pos = start - 1 + len(before)
        hunks += 1
    require(hunks == 2)
    return "".join(out + old[pos:])


def verify_node(base, fix, patch):
    require(apply_dist(base, patch) == fix and apply_dist(fix, patch, True) == base)
    a, b = [s.splitlines(keepends=True) for s in (base, fix)]
    require(len(a) == len(b))
    delta = [i for i, (x, y) in enumerate(zip(a, b), 1) if x != y]
    require(delta == [8, 50, 51])
    require(all(v[j-1].startswith("#") for v in (a, b) for j in (8, 50)))
    require(a[48].strip() == "[Remote Proxy]" and a[52].strip() == "[Remote Filter]")
    suffix = re.search(r', server-dns="[^"\n]+"\Z', a[50].rstrip("\n"))
    require(suffix and a[50][:suffix.start()] + "\n" == b[50])
    require(a[50].lower().count("server-dns") == 1 and "server-dns" not in b[50].lower())
    control = b.copy()
    control[50] = b[50].rstrip("\n") + suffix.group() + "\n"
    require([i for i, (x, y) in enumerate(zip(control, b), 1) if x != y] == [51])
    require([l for l in a if not l.startswith("#")] ==
            [l for l in control if not l.startswith("#")])
    # 补丁文本只当数据。检查家宽分支、其他版本以及清单中的输出摘要。
    emitter = patch.split("+++ b/generator/emit_loon.py\n", 1)[1].split("diff --git ", 1)[0]
    require('+    node_dns = ",".join(dns["node_server_dns"]) if not home else None' in emitter)
    added = [s[1:] for s in emitter.splitlines() if s.startswith("+")]
    k = added.index("        if home:")
    require(added[k+2] == "        else:")
    f = re.fullmatch(r" +L\.append\(f'([^']+)'\)", added[k+1])
    other = re.fullmatch(r" +L\.append\(f'([^']+)'\)", added[k+3])
    require(f and other and other[1] == f[1] + ', server-dns="{node_dns}"')
    # 逐字段重建公开的占位行，不执行 f 字符串，不输出原值。
    marker = b[50].split(" = ", 1)[1].split(",", 1)[0]
    require(f[1].replace("{i}", "1").replace("{u}", marker) + "\n" == b[50])
    for sign, text in (("-", base), ("+", fix)):
        digest = hashlib.sha256(text.encode()).hexdigest()
        require(sign + '    "loon/loon-jiakuan.conf": "' + digest + '",' in patch)
    return {"changed_lines": delta, "effective_lines": [51], "round_trip_dist": True,
            "active_control_restored": True, "emitter_branch_matches_public_row": True,
            "manifest_output_hashes_match": True, "full_build": "未运行，只有补丁片段及公开产物"}


def verify_guard(fix, guard, patch):
    """提取发射器插入位置与校验器相邻规则，要求恢复后每个字节相同。"""
    require("*, deny_external_plain_dns: bool = False" in patch)
    require("+    if deny_external_plain_dns and not home:" in patch)
    emitter, verifier = patch.split("+++ b/generator/verify.py\n")
    before = 'emit(plan.lan_for("loon"))'
    after = 'emit(plan.real_ip_direct_for("loon"), by_service=False)'
    tokens = (before, "+    if deny_external_plain_dns:", '+        L.append("' + RULE + '")',
              'L.append("# ==== 2b ', after)
    require(all(emitter.count(t) == 1 for t in tokens))
    indices = [emitter.index(t) for t in tokens]
    require(indices == sorted(indices))
    require(fix.count("# ==== 2b ") == 1 and RULE not in fix)
    boundary = fix.index("# ==== 2b ")
    require(fix[:boundary].endswith("\n") and guard == fix[:boundary] + RULE + "\n" + fix[boundary:])
    require(guard.count(RULE) == 1 and guard.replace(RULE + "\n", "") == fix)
    rules = [(i, v.strip()) for i, v in enumerate(guard.splitlines(), 1)
             if v.strip() and not v.strip().startswith("#")]
    pos = rules.index((275, RULE))
    require(dict(re.findall(r'^\+    (before|after|guard) = "([^"]+)"$', verifier, re.M)) ==
            {"before": rules[pos-1][1], "guard": RULE, "after": rules[pos+1][1]})
    header = rules.index((247, "[Rule]"))
    domain = 0
    networks = []
    for i, row in rules[header+1:pos]:
        parts = row.split(",")
        tag = parts[0]
        if tag in ("DOMAIN", "DOMAIN-SUFFIX"):
            require(len(parts) == 3 and parts[-1] == "DIRECT")
            domain += 1
        else:
            require(tag in ("IP-CIDR", "IP-CIDR6") and parts[2:] == ["DIRECT", "no-resolve"])
            net = ip_network(parts[1], strict=True)
            require(net.version == (4 if tag == "IP-CIDR" else 6))
            networks.append(net)
    require(domain == 11 and Counter(n.version for n in networks) == {4: 9, 6: 4})
    return tuple(networks)


def predicted(nets, address, port, transport):
    """条件模型，只模拟纯地址按序匹配到保护行。没有模拟 DNS 劫持或客户端内核。"""
    require(transport in ("TCP", "UDP") and type(port) is int and 0 < port < 65536)
    if any(address in net for net in nets):
        return "EARLIER_DIRECT"
    return "PORT_REJECT" if port == 53 else "CONTINUE"


def model(nets):
    # 文档专用地址，仅为合成对照。未发出查询。
    offlist = {4: ip_address(0xc0000201), 6: ip_address(0x20010db8 << 96 | 1)}
    grid = []
    for family in (4, 6):
        addresses = [n.network_address + (1 if n.num_addresses > 1 else 0)
                     for n in nets if n.version == family]
        for protocol in ("TCP", "UDP"):
            earlier = sum(predicted(nets, a, 53, protocol) == "EARLIER_DIRECT" for a in addresses)
            external = predicted(nets, offlist[family], 53, protocol)
            other = predicted(nets, offlist[family], 853, protocol)
            require(earlier == len(addresses) and external == "PORT_REJECT" and other == "CONTINUE")
            grid.append({"family": family, "protocol": protocol, "earlier_exceptions": earlier,
                         "outside_exception_53": external, "outside_exception_853": other})
    return {"inserted_line": 275, "ordered_after_domains": 11, "ipv4_ranges": 9,
            "ipv6_ranges": 4, "only_change": True, "optional_default": False,
            "conditional_model_only": grid,
            "assumptions": "纯目标地址、按序首条命中、端口条件对两种传输和地址族均有效。"
                           "仅用于检查位置与潜在影响，未证明客户端行为。"}


def node_trials():
    summary = json.loads(read_pinned(SUMMARY))
    output = {}
    nodes = hosts = None
    ids = set()
    for name in ("matched", "candidate"):
        runs = summary[name]["evidence"]
        require(len(set(runs)) == len(runs) == summary[name]["trials"] == 3)
        success = expected = 0
        for f in runs:
            require(re.fullmatch(r"local-test-\d{6}-" + name + r"\.json", f))
            d = json.loads(read_pinned("results/" + f))
            require(d["no_empty_hostname"] is True and d["restored"] is True and all(d["load"]))
            node_names = [v[0] for v in d["nodes"]]
            targets = [v["host"] for v in d["probes"]]
            require(len(set(node_names)) == len(node_names) == 4)
            require(len(set(targets)) == len(targets) == 3)
            if nodes is None:
                nodes, hosts = node_names, targets
            require(nodes == node_names and hosts == targets)
            for item in d["nodes"]:
                require(item[1] in ("success", "failed"))
                success += item[1] == "success"
            for p, loc in zip(d["probes"], ("SG", "TW", "HK")):
                require(p["records"] and p["stop"] is False)
                for record in p["records"]:
                    require(type(record["id"]) is int and record["id"] not in ids)
                    ids.add(record["id"])
                good = (p["exit"] == 0 and p["code"] == "200" and p.get("loc") == loc
                        and any(r["established"] is True for r in p["records"]))
                expected += good
                if not good:
                    require(p["exit"] == 35 and p["code"] == "000" and
                            all(r["established"] is False for r in p["records"]))
        require(success == summary[name]["nodes"].get("success", 0))
        require(expected == summary[name]["trace"].get("expected", 0))
        output[name] = {"rounds": 3, "node_success": success, "node_samples": 12,
                        "trace_expected": expected, "trace_samples": 9}
    return output


def classify(item):
    """超时本身、静态规则、路径关键词均不足以判为实测拒绝。"""
    rows = item.get("records", [])
    if item.get("query") != "none" or len(rows) != 1:
        return "unknown"
    r = rows[0]
    if type(r.get("id")) is not int or r["id"] <= 0:
        return "unknown"
    policy = r.get("policy")
    explanation = r.get("explain", {}).get("policy")
    reject = {"REJECT", "REJECT-DROP"}
    if (policy in reject and explanation in reject and
            r.get("rule") == ["DEST-PORT", "REJECT"] and
            item.get("exit") == 9 and item.get("replies") == [] and
            item.get("no_result") == "timeout"):
        return "explicit_reject_no_answer"
    if (policy == explanation == "DIRECT" and item.get("exit") == 0 and
            item.get("replies") == ["routable"]):
        return "direct_answer"
    return "unknown"


def guard_trials():
    ids = set()
    summaries = []
    cache_total = cache_hits = 0
    for t, expected_mode in zip(EXPERIMENTS, MODE):
        data = json.loads(read_pinned("results/dns-checks-20261220-" + t + ".json"))
        require(data["variant"] == expected_mode)
        ext = data["external"]
        require([i["label"] for i in ext] == ["Google", "Quad9", "114DNS", "Ali"])
        for item in ext:
            require(len(item["records"]) == 1)
            rid = item["records"][0]["id"]
            require(type(rid) is int and rid not in ids)
            ids.add(rid)
        reject = sum(classify(i) == "explicit_reject_no_answer" for i in ext)
        domestic = sum(classify(i) == "direct_answer" for i in ext[2:])
        if expected_mode == "candidate+guard53":
            require(reject == 4 and domestic == 0)
        else:
            require(domestic == 2 and reject == 0)
        if t == "001046":
            require(all(i["records"][0].get("rule") == ["GEOIP", "DIRECT"] for i in ext[2:]))
        entry = {"run": t, "variant": expected_mode, "public_queries": len(ext),
                 "explicit_reject_no_answer": reject, "direct_answer_domestic": domestic}
        if t in EXPERIMENTS[-3:]:
            built_in = data["domestic"]
            cache_total += len(built_in)
            cache_hits += sum(q.get("cache") is True and q.get("transport") == "DoH"
                              and q.get("answer_count", 0) > 0 for q in built_in)
            entry["web_http"] = [h["http"] for h in data["domestic_web"]]
        summaries.append(entry)
    return {"runs": summaries, "built_in_during_on_off_on": cache_total,
            "cached_doh_answers": cache_hits,
            "protocol_or_family_proven": False,
            "lan_dns_proven": False}


def report():
    old = baseline()
    fix = read_pinned(FIX)
    guard = read_pinned(GUARD)
    node = verify_node(old, fix, read_pinned(FIX_PATCH))
    order = model(verify_guard(fix, guard, read_pinned(GUARD_PATCH)))
    return {
        "mode": "仅核对固定输入、静态模型和历史脱敏样本，无新实机测试",
        "checked_sha256": {"public_template": BASE, **PINS},
        "node_dns_delta": node, "guard_delta": order, "historic_node_trials": node_trials(),
        "historic_external_dns": guard_trials(),
        "limits": [
            "核对了发行文件差异、生成器补丁片段和清单输出摘要，未验证整个仓库、完整构建或所有客户端。",
            "matched 为加回旧参数的副本，candidate 为移除覆盖的家宽副本。历史统计与静态单变量重建分开。",
            "节点 server-dns 与应用主动外问分开判读。原参数和去覆盖副本仅覆盖同一服务商。"
            "同名节点、同目标和脱敏记录无法还原每轮所有隐含设置或上游返回内容。",
            "保护开启两轮共八次有拒绝规则及无应答，撤销后两次国内外问直连并有应答。"
            "仅有应用侧记录，没有上游收包或应答正确性证据。",
            "规则按目标端口匹配，无显式 TCP、UDP 或地址族条件，也不核验 DNS 报文。"
            "实际传输方式与 IPv6 不能由 A 查询、规则字样或布尔标记确定。",
            "已列本地例外在前，可能绕过保护。例外之外的本地解析器和其他 53 端口流量可能被拒。"
            "缓存 DoH 不验证局域网 DNS。853 端口继续匹配后续规则也不能推定最终放行。"
        ]
    }


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1)
        print(json.dumps(report(), ensure_ascii=False, indent=2, sort_keys=True))
    except Exception:
        print('{"status":"未通过或证据不足，请检查固定输入和回归断言"}')
        sys.exit(2)
