"""r22 第九份送审稿的一次性核对（2026-12-13，不属于 tools/run_checks.sh）：带本地补充和节点生成的私密产物，相对第八份送审稿
（代码定稿 ba522cf；之后到 664e130 只改了文档）差在哪里。第 36 轮 D8-01、D8-02、D8-18：上一稿的 private_vs_draft7.py
按“这一行带不带某个词”归类，错的去向、漏掉的行、无关的域名都能混过去；只核对前后有这一行、不核对位置；临时目录已有时整个清空。
这一份改成“新的一份去掉逐条认可的插入行以后，必须和旧的一份逐行相同”，每一条插入行都要在认可的位置上。

生成做法同上一稿（各复制 build.py、generator/、source/，配同一份虚构的 local.yaml、同一个虚构订阅地址、同一批虚构节点——
tests/node_samples.yaml 加一个叫“境外DNS”的节点、一个名字像香港的 direct 条目——各跑一次 build.py --singbox-nodes）。

这一稿私密产物应当只差下面这几处，别的一个字都不该变：
  1. 版本号：统一源 2026.12.12-2 → 2026.12.13-3，简易版同样；生成器 1.21.0 → 1.24.0（只在 manifest 里）。
     （第九份送审稿第一次交出时是 2026.12.13-1、1.22.0；交出以后使用者定了 Claude 组，见第 4 条，是 -2、1.23.0；
     又定了待决第 31 项 ②，见第 5 条，是 -3、1.24.0）；
  2. 两份 Stash 简易版（stash-simple.yaml、stash-simple-strict.yaml）：
     a. 正好 9 行“    exclude-type: Direct”，每一行紧跟在“国外默认”、七个地区、“PayPal·美国固定”这 9 个组各自的 filter 行后面，
        9 个组各一行；
     b. 正好 2 行说明（下面 STASH_NOTE），紧跟在“# 现行文档说写明的成员排在前面……”那一行后面；
  3. 节点分组报告里说 Stash 的那半句（下面 REPORT_OLD → REPORT_NEW）：样例节点里有 direct 条目，这一句两边都要出现、各一次。
  4. 使用者 2026-12-13 定的 Claude 组（docs/00 最后一节）：20 份配置里各正好一处——Claude 组的选项去掉“香港”和 DIRECT
     （Quantumult X 写小写 direct），mihomo、Stash、Loon 在这个组前面多一行说明（下面 CLAUDE_NOTE），Quantumult X、sing-box 没有说明。
     做法：旧的一份上按格式做这一处替换（claude_change），找不到或不止一处都算不符；之后照样逐行比。
  5. 使用者 2026-12-13 选的待决第 31 项 ②（docs/00 最后一节）：两份 mihomo 简易版（mihomo-simple-core.yaml、mihomo-simple-profile.yaml）
     a. “proxy-groups:”以后正好 10 行“    exclude-type: direct|dns|reject|rematch”，每一行紧跟在“    empty-fallback: REJECT”后面，
        国外默认、PayPal·美国固定、七个地区、境外DNS 这 10 个组各一行（订阅上原有的那一行在“proxy-groups:”前面，两边都有，不算插入）；
     b. 正好 2 行说明（下面 MIHOMO_NOTE），紧跟在“# 订阅上的健康检查……是自动组）。”那一行后面。
  除此以外，Stash 完整版、两份 mihomo 完整版、四份 Loon、四份 Quantumult X、sing-box 的四份 JSON、SFA 转换报告、“请勿分享.txt”：
  换了版本号以后逐字节相同。
核对办法：
  - 两边的文件名正好是写死的 24 份；
  - 旧的一份把版本号换成新的（和第 3 条那半句）；新的一份按上面的位置条件逐行认出插入行、去掉；剩下的必须和旧的逐行相同
    （顺序、空白都算）。认不出的插入、位置不对、条数不对，都算不符；
  - 结构核对：新的两份 Stash 简易版里，直接用订阅的组正好是那 9 个、都写 exclude-type: Direct，别的组都没写；旧的没有一行 exclude-type；
    新旧的 Stash 完整版都没有 exclude-type；新的两份 mihomo 简易版里，直接用订阅的组正好是那 10 个、组上都写
    exclude-type: direct|dns|reject|rematch，别的组都没写；旧的两份 mihomo 简易版、新的两份 mihomo 完整版，组上都没有 exclude-type；
  - 私密 manifest.json：字段名正好是写死的那几个；generator_version、source_version、simple_version 分别是旧值和新值；
    local_yaml_sha256 两边相同；not_refreshed 两边都是空的；source_sha256 和当前工程的公开 manifest 相同；
    outputs 的文件名正好是写死的 22 份、每个摘要和各自目录里的文件相符。
输出目录：必须是这次新建的——给的路径已经存在就拒绝，不清空、不覆盖、不删除任何东西（D8-18）。用完自己删。
不联网，不读、不写仓库里的 source/local.yaml。
用法：
  git -C <仓库> archive ba522cf | tar -x -C <一个空目录>          # 取出第八份送审稿
  python3 -B handoff/notes/r22_draft9/private_vs_draft8.py <第八份送审稿的工程目录> <当前工程目录> <还不存在的输出目录>
退出码：0 只差上面几处；1 有不符；2 参数或环境不对（目录已存在、版本号对不上、生成失败）。"""
import hashlib
import json
import os
import shutil
import subprocess
import sys

import yaml

EXPECTED = sorted([
    "loon-simple-strict.conf", "loon-simple.conf", "loon-strict.conf", "loon.conf", "manifest.json",
    "mihomo-core.yaml", "mihomo-profile.yaml", "mihomo-simple-core.yaml", "mihomo-simple-profile.yaml",
    "quantumultx-simple-strict.conf", "quantumultx-simple.conf", "quantumultx-strict.conf", "quantumultx.conf",
    "sing-box-1.12.json", "sing-box-1.14.json", "sing-box-simple-1.12.json", "sing-box-simple-1.14.json",
    "sing-box-节点转换报告.txt", "stash-simple-strict.yaml", "stash-simple.yaml", "stash-strict.yaml", "stash.yaml",
    "节点分组报告.txt", "请勿分享.txt",
])
MANIFEST_KEYS = sorted(["generator_version", "local_yaml_sha256", "not_refreshed", "outputs", "simple_version",
                        "source_sha256", "source_version"])
OUTPUTS = sorted(x for x in EXPECTED if x not in ("manifest.json", "请勿分享.txt"))
OLD_V, NEW_V = "2026.12.12-2", "2026.12.13-3"
OLD_GEN_V, NEW_GEN_V = "1.21.0", "1.24.0"
STASH_SIMPLE = ("stash-simple.yaml", "stash-simple-strict.yaml")
PULLING = ["国外默认", "香港", "日本", "韩国", "台湾", "新加坡", "美国", "其他地区", "PayPal·美国固定"]
EXCLUDE = "    exclude-type: Direct"
NOTE_ANCHOR = "# 现行文档说写明的成员排在前面、不经 filter；5.0.0 上是不是这样要在设备上看（docs/09）。"
STASH_NOTE = [
    "# 直接用订阅的组（国外默认、七个地区、PayPal·美国固定）写了 exclude-type: Direct：订阅里直连类型的条目不进组"
    "（名字像“香港 01”的直连条目，选到它就是直连）。文档“策略组”标 Stash 5.1 起、测试版（Beta）；协议名写 Direct 是推断，",
    "# 5.0 及更早的版本遇到这个字段是略过还是报错没有核对（docs/09）。写明了 DIRECT 的组不写（会把 DIRECT 这个选项也排掉）。",
]
MIHOMO_SIMPLE = ("mihomo-simple-core.yaml", "mihomo-simple-profile.yaml")
MIHOMO_FULL = ("mihomo-core.yaml", "mihomo-profile.yaml")
MIHOMO_PULLING = ["国外默认", "PayPal·美国固定", "香港", "日本", "韩国", "台湾", "新加坡", "美国", "其他地区", "境外DNS"]
MIHOMO_TYPES = "direct|dns|reject|rematch"
MIHOMO_EXCLUDE = "    exclude-type: " + MIHOMO_TYPES
MIHOMO_PREV = "    empty-fallback: REJECT"
MIHOMO_NOTE_ANCHOR = "# 订阅上的健康检查 1 小时一次（简易版只有“境外DNS”是自动组）。"
MIHOMO_NOTE = [
    "# 直接用订阅的组在组上也写了 exclude-type: direct|dns|reject|rematch（和订阅上的一样；FlClash 用“自定义配置”导入",
    "# 会丢掉订阅上那一层，组上这一层还在）：订阅里不是代理节点的条目不进这些组。",
]
CLAUDE_NOTE = "Claude：2026-12-13 使用者定的：Claude 组没有 DIRECT、没有香港；国外默认、其他地区留着（docs/00）。国外默认选了香港时 Claude 也走香港"
CLAUDE_OLD = ["日本", "国外默认", "香港", "韩国", "台湾", "新加坡", "美国", "其他地区", "DIRECT"]
CLAUDE_NEW = ["日本", "国外默认", "韩国", "台湾", "新加坡", "美国", "其他地区"]
REPORT_OLD = "Stash 的文档没有按类型排除的写法，Stash 读不读这种条目、名字像地区的会不会进地区组没有核对"
REPORT_NEW = ("Stash 简易版直接用订阅的组上写了 exclude-type: Direct（2026-12-13 定的；Stash 5.1 起才有、标着测试版，"
              "直连类型在 Stash 里的协议名是推断，真机没有核对），Stash 完整版没写；Stash 读不读别的几种没有核对")


def die(msg, code=2):
    print(msg, file=sys.stderr)
    sys.exit(code)


def gen_version(root):
    with open(os.path.join(root, "build.py"), encoding="utf-8") as f:
        for line in f:
            if line.startswith("GENERATOR_VERSION = "):
                return line.split('"')[1]
    return None


def sha(path):
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def claude_change(name, text):
    """在旧的一份上做第 4 条那一处改动（使用者 12-13 定的 Claude 组）。返回 (改后的文本, 问题列表)；不是配置文件的原样返回。"""
    if name.endswith(".yaml"):
        old = "  - name: Claude\n    type: select\n    proxies: [" + ", ".join(CLAUDE_OLD) + "]\n"
        new = "  # " + CLAUDE_NOTE + "\n  - name: Claude\n    type: select\n    proxies: [" + ", ".join(CLAUDE_NEW) + "]\n"
    elif name.startswith("loon") and name.endswith(".conf"):
        old = "\nClaude = select," + ",".join(CLAUDE_OLD) + ",img-url = "
        new = "\n# " + CLAUDE_NOTE + "\nClaude = select," + ",".join(CLAUDE_NEW) + ",img-url = "
    elif name.startswith("quantumultx") and name.endswith(".conf"):
        old = "\nstatic=Claude, " + ", ".join(CLAUDE_OLD[:-1]) + ", direct, img-url="
        new = "\nstatic=Claude, " + ", ".join(CLAUDE_NEW) + ", img-url="
    elif name.startswith("sing-box") and name.endswith(".json"):
        def block(xs):
            return '      "tag": "Claude",\n      "outbounds": [\n' + ",\n".join(f'        "{x}"' for x in xs) + "\n      ],\n"
        old, new = block(CLAUDE_OLD), block(CLAUDE_NEW)
    else:
        return text, []
    n = text.count(old)
    if n != 1:
        return text, [f"旧的一份里 Claude 组那一处应当正好一处，实际 {n} 处（给的旧目录不对？）"]
    return text.replace(old, new), []


def strip_inserts(name, new_lines):
    """新的一份去掉认可的插入行。返回 (剩下的行, 问题列表, 认出的 exclude-type 所在的组)。"""
    problems, kept, groups = [], [], []
    group = None
    note_at = None
    in_groups = False
    i = 0
    while i < len(new_lines):
        line = new_lines[i]
        if line == "proxy-groups:":
            in_groups = True
        if line.startswith("  - name: "):
            group = line[len("  - name: "):].strip()
        if name in MIHOMO_SIMPLE and in_groups and line == MIHOMO_EXCLUDE:
            prev = new_lines[i - 1] if i else ""
            if prev != MIHOMO_PREV:
                problems.append(f"第 {i + 1} 行 exclude-type 前一行不是这个组的 empty-fallback: REJECT")
            elif group not in MIHOMO_PULLING:
                problems.append(f"第 {i + 1} 行 exclude-type 写在了组 {group!r} 上（只该写在直接用订阅的 10 个组上）")
            else:
                groups.append(group)
            i += 1
            continue
        if name in MIHOMO_SIMPLE and line == MIHOMO_NOTE_ANCHOR and new_lines[i + 1:i + 1 + len(MIHOMO_NOTE)] == MIHOMO_NOTE:
            if note_at is not None:
                problems.append(f"第 {i + 1} 行：说明又出现了一次")
            note_at = i
            kept.append(line)
            i += 1 + len(MIHOMO_NOTE)
            continue
        if name in STASH_SIMPLE and line == EXCLUDE:
            prev = new_lines[i - 1] if i else ""
            if not prev.startswith("    filter: "):
                problems.append(f"第 {i + 1} 行 exclude-type 前一行不是这个组的 filter")
            elif group not in PULLING:
                problems.append(f"第 {i + 1} 行 exclude-type 写在了组 {group!r} 上（只该写在直接用订阅的 9 个组上）")
            else:
                groups.append(group)
            i += 1
            continue
        if name in STASH_SIMPLE and line == NOTE_ANCHOR and new_lines[i + 1:i + 1 + len(STASH_NOTE)] == STASH_NOTE:
            if note_at is not None:
                problems.append(f"第 {i + 1} 行：说明又出现了一次")
            note_at = i
            kept.append(line)
            i += 1 + len(STASH_NOTE)
            continue
        kept.append(line)
        i += 1
    if name in STASH_SIMPLE:
        if sorted(groups) != sorted(PULLING):
            problems.append(f"exclude-type 应该正好在这 9 个组上各一行：{PULLING}；实际 {groups}")
        if note_at is None:
            problems.append("缺那两行说明（或位置不对）")
    if name in MIHOMO_SIMPLE:
        if sorted(groups) != sorted(MIHOMO_PULLING):
            problems.append(f"组上的 exclude-type 应该正好在这 10 个组上各一行：{MIHOMO_PULLING}；实际 {groups}")
        if note_at is None:
            problems.append("缺那两行说明（或位置不对）")
    return kept, problems


def main(argv):
    if len(argv) != 3:
        die(__doc__)
    old, new, out = (os.path.abspath(x) for x in argv)
    if os.path.lexists(out):
        die(f"输出目录 {out} 已经存在：这个脚本只用这次新建的目录，不清空、不覆盖（换一个还不存在的路径）")
    if (gen_version(old), gen_version(new)) != (OLD_GEN_V, NEW_GEN_V):
        die(f"第八份送审稿的生成器版本应当是 {OLD_GEN_V}、这一稿是 {NEW_GEN_V}，这里是 {gen_version(old)} / {gen_version(new)}：给的目录不对？")
    os.makedirs(out)          # 不带 exist_ok：和上面的检查之间有人建了同名目录，也在这里停下

    nodes = yaml.safe_load(open(os.path.join(new, "tests", "node_samples.yaml"), encoding="utf-8"))
    nodes["proxies"].append({"name": "境外DNS", "type": "ss", "server": "dns-node.example.net", "port": 443,
                             "cipher": "aes-128-gcm", "password": "not-a-real-password", "udp": True})
    nodes["proxies"].append({"name": "香港 直连条目", "type": "direct"})
    raw = yaml.safe_load(open(os.path.join(new, "tests", "local_overlay_sample.yaml"), encoding="utf-8"))
    overlay = yaml.safe_dump({"node_names": raw["node_names"],
                              "special_entries": {"paypal_fixed": {"pinned_node_name": "美国 Trojan WS ed"}},
                              "extra_services": [{"id": "corp", "group": "DIRECT", "title": "公司内网（虚构）",
                                                  "rules": [{"suffix": "corp.example.com", "ev": "corp-note"}]}],
                              "evidence": {"corp-note": {"kind": "maintainer", "note": "虚构的内网域名"}}},
                             allow_unicode=True, sort_keys=False)
    env = {**os.environ, "SUB_URLS": "https://sub.example.invalid/fake-subscription"}
    res = {}
    for label, root in (("第八份送审稿", old), ("当前", new)):
        d = os.path.join(out, label)
        os.makedirs(d)
        for x in ("source", "generator"):
            shutil.copytree(os.path.join(root, x), os.path.join(d, x), ignore=shutil.ignore_patterns("__pycache__", "local.yaml"))
        shutil.copy(os.path.join(root, "build.py"), d)
        with open(os.path.join(d, "source", "local.yaml"), "w", encoding="utf-8") as f:
            f.write(overlay)
        nf = os.path.join(d, "nodes.yaml")
        with open(nf, "w", encoding="utf-8") as f:
            yaml.safe_dump(nodes, f, allow_unicode=True, sort_keys=False)
        p = subprocess.run([sys.executable, "-B", "build.py", "--out", os.path.join(d, "dist"), "--singbox-nodes", nf],
                           cwd=d, env=env, capture_output=True, text=True, encoding="utf-8")
        print(f"{label}：build.py 退出码 {p.returncode}")
        if p.returncode != 0:
            print(p.stdout[-1000:], p.stderr[-1000:])
            die("生成失败")
        res[label] = os.path.join(d, "dist", "private")

    bad = 0
    names = {k: sorted(os.listdir(v)) for k, v in res.items()}
    for k, v in names.items():
        if v != EXPECTED:
            print(f"【不符】{k} 的私密产物文件名不是那 24 份：多了 {sorted(set(v) - set(EXPECTED))}，少了 {sorted(set(EXPECTED) - set(v))}")
            bad += 1
    for name in EXPECTED:
        if name == "manifest.json":
            continue
        o_path, n_path = (os.path.join(res[k], name) for k in ("第八份送审稿", "当前"))
        if not (os.path.exists(o_path) and os.path.exists(n_path)):
            continue
        with open(o_path, encoding="utf-8") as f:
            o_text = f.read()
        with open(n_path, encoding="utf-8") as f:
            n_text = f.read()
        o_text = o_text.replace(OLD_V, NEW_V)
        o_text, problems = claude_change(name, o_text)
        if name == "节点分组报告.txt":
            if o_text.count(REPORT_OLD) != 1 or n_text.count(REPORT_NEW) != 1:
                problems.append(f"说 Stash 的那半句两边应当各出现一次：旧 {o_text.count(REPORT_OLD)}、新 {n_text.count(REPORT_NEW)}")
            o_text = o_text.replace(REPORT_OLD, REPORT_NEW)
        if name in STASH_SIMPLE and "exclude-type" in o_text:
            problems.append("第八份送审稿的 Stash 简易版里已经有 exclude-type（给的旧目录不对？）")
        if name in ("stash.yaml", "stash-strict.yaml") and "exclude-type" in n_text:
            problems.append("Stash 完整版不该有 exclude-type（随冻结不改）")
        if name in MIHOMO_SIMPLE and any("exclude-type" in g for g in yaml.safe_load(o_text)["proxy-groups"]):
            problems.append("第八份送审稿的 mihomo 简易版组上已经有 exclude-type（给的旧目录不对？）")
        if name in MIHOMO_FULL and any("exclude-type" in g for g in yaml.safe_load(n_text)["proxy-groups"]):
            problems.append("mihomo 完整版组上不该有 exclude-type（随冻结不改）")
        kept, probs = strip_inserts(name, n_text.split("\n"))
        problems += probs
        if kept != o_text.split("\n"):
            ol, nl = o_text.split("\n"), kept
            at = next((i for i, (a, b) in enumerate(zip(ol, nl)) if a != b), min(len(ol), len(nl)))
            problems.append(f"去掉认可的插入行以后和旧的不同：第一处在第 {at + 1} 行（旧 {len(ol)} 行、新 {len(nl)} 行）")
        if name in STASH_SIMPLE:
            c = yaml.safe_load(n_text)
            pulls = [g["name"] for g in c["proxy-groups"] if g.get("include-all") or g.get("use")]
            marked = [g["name"] for g in c["proxy-groups"] if "exclude-type" in g]
            if sorted(pulls) != sorted(PULLING) or sorted(marked) != sorted(PULLING) or \
                    any(g.get("exclude-type") != "Direct" for g in c["proxy-groups"] if "exclude-type" in g):
                problems.append(f"结构：直接用订阅的组 {pulls}，写了 exclude-type 的组 {marked}")
        if name in MIHOMO_SIMPLE:
            c = yaml.safe_load(n_text)
            pulls = [g["name"] for g in c["proxy-groups"]
                     if g.get("include-all") or g.get("include-all-providers") or g.get("include-all-proxies") or g.get("use")]
            marked = [g["name"] for g in c["proxy-groups"] if "exclude-type" in g]
            if sorted(pulls) != sorted(MIHOMO_PULLING) or sorted(marked) != sorted(MIHOMO_PULLING) or \
                    any(g.get("exclude-type") != MIHOMO_TYPES for g in c["proxy-groups"] if "exclude-type" in g):
                problems.append(f"结构：直接用订阅的组 {pulls}，组上写了 exclude-type 的组 {marked}")
        if problems:
            bad += 1
            print(f"【不符】{name}：" + "；".join(problems))
        else:
            print(f"相符  {name}" + ("（只差认可的插入行）" if name in STASH_SIMPLE + MIHOMO_SIMPLE else ""))

    mans = {}
    for k in res:
        with open(os.path.join(res[k], "manifest.json"), encoding="utf-8") as f:
            mans[k] = json.load(f)
    o, n = mans["第八份送审稿"], mans["当前"]
    with open(os.path.join(new, "dist", "manifest.json"), encoding="utf-8") as f:
        public = json.load(f)
    mp = []
    for k, man in mans.items():
        if sorted(man) != MANIFEST_KEYS:
            mp.append(f"{k} 的字段名不对：{sorted(man)}")
        if sorted(man.get("outputs") or {}) != OUTPUTS:
            mp.append(f"{k} 的 outputs 不是那 22 份")
        for rel, digest in (man.get("outputs") or {}).items():
            p = os.path.join(res[k], rel)
            if not os.path.exists(p) or sha(p) != digest:
                mp.append(f"{k} 的 outputs 里 {rel} 的摘要和文件不符")
        if man.get("not_refreshed"):
            mp.append(f"{k} 的 not_refreshed 不是空的")
    if (o.get("generator_version"), n.get("generator_version")) != (OLD_GEN_V, NEW_GEN_V):
        mp.append("generator_version 不对")
    for key in ("source_version", "simple_version"):
        if (o.get(key), n.get(key)) != (OLD_V, NEW_V):
            mp.append(f"{key} 不对：{o.get(key)} / {n.get(key)}")
    if o.get("local_yaml_sha256") != n.get("local_yaml_sha256"):
        mp.append("local_yaml_sha256 两边不同")
    if n.get("source_sha256") != public.get("source_sha256"):
        mp.append("当前私密 manifest 的 source_sha256 和公开 manifest 不同")
    if mp:
        bad += 1
        print("【不符】manifest.json：" + "；".join(mp))
    else:
        print("相符  manifest.json")
    print(f"输出留在 {out}（不含真实订阅、节点；用完自己删）")
    print("结论：" + ("只差认可的几处" if not bad else f"有 {bad} 处不符"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
