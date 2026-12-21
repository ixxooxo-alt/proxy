"""Loon 离线诊断。用 python3 -I -B device-tools/continue_source_guard.py 输出 JSON。

只读固定归档里的公开模板，校验摘要后才解析。无命令行输入或保存功能。
assess 仅用于要求实际代理节点的组，排除故意直连或拦截的组。
调用 assess 时只交合成或已脱敏的同一观察时段记录。所有 key 都是稳定标识的
一次性代号，不能拿显示名、排序号或由显示名推算出的标识冒充。缺失时留空。
本工具区分单次请求、结构和来源归属，均不能证明因果。
"""
from collections import Counter
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import re
import sys
from typing import Optional, Tuple
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT.with_name(ROOT.name + "-进度备份") / "20261220-085612.zip"
MEMBER = "本机续写/loon-jiakuan.conf"
DIGEST = "379870de3a620f97d51767f1275a7af45db8783611ea8894e2057b0b696ae5d3"
UNKNOWN, OK, BAD = "未知", "可用", "已证实故障"


def require(condition):
    if not condition:
        raise ValueError("unsupported or conflicting evidence")


def public_template():
    require(not ARCHIVE.is_symlink() and not ARCHIVE.parent.is_symlink())
    with ZipFile(ARCHIVE) as bundle:
        found = [z for z in bundle.infolist() if z.filename == MEMBER]
        require(len(found) == 1 and 0 < found[0].file_size < 2_000_000)
        data = bundle.read(found[0])
    require(sha256(data).hexdigest() == DIGEST)
    return data.decode("utf-8")


def split_options(text):
    """仅处理模板中的双引号逗号字段，不假定任意第三方格式。"""
    require(text.count('"') % 2 == 0)
    parts = re.split(r',(?=(?:[^"]*"[^"]*")*[^"]*$)', text)
    require(all(p.strip() for p in parts))
    return [p.strip() for p in parts]


def structure(text):
    """只解析该公开模板所用子集。过滤器正则保持为数据，不作来源绑定。"""
    sections = {s: [] for s in ("Proxy", "Remote Proxy", "Remote Filter", "Proxy Group")}
    section = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            section = line[1:-1]
        elif section in sections:
            label, sep, rhs = line.partition("=")
            require(sep and label.strip() and rhs.strip())
            sections[section].append((label.strip(), rhs.strip()))
    require(all(sections.values()))
    labels = []
    for name, rhs in sections["Remote Proxy"]:
        fields = split_options(rhs)
        opts = [s.partition("=") for s in fields[1:]]
        require(all(eq and v and k.strip() in
                    {"udp", "fast-open", "vmess-aead", "enabled", "server-dns"}
                    for k, eq, v in opts))
        require(len(set(k.strip() for k, _, _ in opts)) == len(opts))
        labels.append(name)
    filters = set()
    for name, rhs in sections["Remote Filter"]:
        require(name not in filters)
        require(re.fullmatch(r'NameRegex\s*,\s*FilterKey\s*=\s*"[^"]+"', rhs))
        filters.add(name)
    local = {k for k, _ in sections["Proxy"]}
    require(len(local) == len(sections["Proxy"]))
    groups = {}
    kinds = Counter()
    for name, rhs in sections["Proxy Group"]:
        fields = split_options(rhs)
        require(name not in groups and fields[0] in {"select", "fallback"})
        kinds[fields[0]] += 1
        members = []
        for field in fields[1:]:
            key, eq, val = field.partition("=")
            if eq:
                require(key.strip() in {"img-url", "url", "interval", "max-timeout"} and val)
            else:
                members.append(field)
        require(members)
        groups[name] = members
    reserved = {"DIRECT", "REJECT"}
    names = set(groups) | filters | local | reserved
    require(len(names) == len(groups) + len(filters) + len(local) + len(reserved))
    require(not set(labels) & names)
    require(all(m in names for members in groups.values() for m in members))
    return {
        "remote_declarations": len(labels),
        "duplicate_source_labels": sum(n > 1 for n in Counter(labels).values()),
        "local_declarations": len(local),
        "name_regex_filters": len(filters),
        "group_types": dict(kinds),
        "groups_referencing_filters": sum(bool(set(v) & filters) for v in groups.values()),
        "explicit_source_binding_count": 0,
        "scope": "只识别该公开模板的 NameRegex / FilterKey 和选择组、故障转移组引用。"
                 "模板未按来源名绑定。无法据此推断第三方配置、运行时成员或默认出口。"
    }


@dataclass(frozen=True)
class Source:
    alias: str                       # 可重复显示名的脱敏代号
    listed: Optional[int] = None     # 界面列出数，含义不等同有效成员
    key: Optional[str] = None        # 唯一来源标识
    failed_download: bool = False


@dataclass(frozen=True)
class Leaf:
    key: str                         # 组中实际末级唯一标识
    kind: str                        # node / placeholder / notice / unknown
    source_key: Optional[str] = None # 同一时段权威清单中的直接关联，不能由名字推算


@dataclass(frozen=True)
class Attempt:
    epoch: str
    group_key: str
    leaf_key: str
    new_connection: bool
    full_chain: bool                 # 请求链明确包括被检查的组和末级
    verified_result: str             # success / failure / unknown，仅指这次请求


@dataclass(frozen=True)
class Snapshot:
    epoch: str
    group_key: str
    sources: Tuple[Source, ...] = ()
    direct_keys: Tuple[str, ...] = ()    # 同层成员。子组保留子组 ID，不填末级节点 ID
    direct_complete: bool = False        # 当前完整权威清单，含动态展开
    saved_direct_key: Optional[str] = None  # 明确保存的同层标识，不能填 UI 摘要
    display_only: bool = False           # 仅有 UI 摘要或截断列表
    leaves: Tuple[Leaf, ...] = ()        # 实际递归展开的末级，按唯一 ID 去重
    leaves_complete: bool = False        # 含隐藏组、动态筛选、缓存和本地节点
    attempt: Optional[Attempt] = None


def valid_key(key):
    return type(key) is str and bool(re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,31}", key))


def check_keys(keys):
    require(all(valid_key(k) for k in keys) and len(keys) == len(set(keys)))


def evaluate(s):
    require(type(s) is Snapshot)
    require(all(type(items) is tuple for items in (s.sources, s.direct_keys, s.leaves)))
    require(all(type(src) is Source for src in s.sources))
    require(all(type(leaf) is Leaf for leaf in s.leaves))
    require(s.attempt is None or type(s.attempt) is Attempt)
    require(valid_key(s.epoch) and valid_key(s.group_key))
    require(all(type(b) is bool for b in (s.direct_complete, s.display_only, s.leaves_complete)))
    for src in s.sources:
        require(valid_key(src.alias) and type(src.failed_download) is bool)
        require(src.listed is None or (type(src.listed) is int and src.listed >= 0))
    source_ids = [src.key for src in s.sources if src.key is not None]
    check_keys(source_ids)
    check_keys(s.direct_keys)
    check_keys([leaf.key for leaf in s.leaves])
    for leaf in s.leaves:
        require(leaf.kind in {"node", "placeholder", "notice", "unknown"})
        require(leaf.source_key is None or (valid_key(leaf.source_key) and
                                           leaf.source_key in source_ids))
    require(s.saved_direct_key is None or valid_key(s.saved_direct_key))
    require(not s.display_only or (not s.direct_complete and not s.leaves_complete
                                   and s.saved_direct_key is None))
    require(not (s.direct_complete and not s.direct_keys and s.leaves))
    aliases = Counter(src.alias for src in s.sources)
    duplicates = sum(n > 1 for n in aliases.values())
    n_zero = sum(src.listed == 0 for src in s.sources)
    n_failed = sum(src.failed_download for src in s.sources)
    risks = []
    if duplicates:
        risks.append("来源重名，按名称归属有歧义")
    if n_zero:
        risks.append("显示零条，不能据此认定运行时无缓存或无其他来源")
    if n_failed:
        risks.append("有下载失败记录，未证明整组无可用节点")
    if s.display_only:
        risks.append("界面摘要可显示末级，不能与同层成员直接比对")

    selection = UNKNOWN
    if s.saved_direct_key is not None and s.direct_complete:
        selection = "仍在同层清单" if s.saved_direct_key in s.direct_keys else "已不在同层清单"
        if selection == "已不在同层清单":
            risks.append("确认保存选择已不在同层清单，实际回退路径另核")
    # 名字含“警告”并不足以把子组或节点判为 notice，类型必须有独立证据。
    nodes = [x for x in s.leaves if x.kind == "node"]
    no_candidates = ((s.direct_complete and not s.direct_keys) or
                     (s.leaves_complete and not nodes and
                      all(x.kind != "unknown" for x in s.leaves)))
    if no_candidates:
        risks.append("完整清单中没有真实代理候选")
    presence = "无真实代理候选" if no_candidates else ("有真实候选" if nodes else UNKNOWN)
    outcome = UNKNOWN
    link = UNKNOWN
    a = s.attempt
    if a is not None:
        require(all(valid_key(k) for k in (a.epoch, a.group_key, a.leaf_key)))
        require(type(a.new_connection) is bool and type(a.full_chain) is bool)
        require(a.verified_result in {"success", "failure", "unknown"})
        if (a.epoch == s.epoch and a.group_key == s.group_key and
                a.new_connection and a.full_chain):
            match = next((x for x in s.leaves if x.key == a.leaf_key), None)
            if (match is None and s.leaves_complete) or (s.direct_complete and not s.direct_keys):
                raise ValueError("conflicting chain")
            if match and match.kind == "node":
                if match.source_key is not None:
                    link = "同批来源唯一标识与请求末级明确关联"
                if a.verified_result == "success":
                    outcome = OK
                elif a.verified_result == "failure":
                    outcome = BAD
            elif a.verified_result == "success" and match and match.kind in {"placeholder", "notice"}:
                raise ValueError("conflicting node kind")
            else:
                risks.append("缺少该末级的权威节点类型或成员关联")
        else:
            risks.append("连接复用、时间批次、组别或路径完整性不满足归因条件")
    return {
        "evidence": "已检查",
        "duplicate_labels": duplicates,
        "zero_rows": n_zero,
        "download_failures": n_failed,
        "candidates": presence,
        "saved_choice": selection,
        "structural_state": BAD if no_candidates or selection == "已不在同层清单" else UNKNOWN,
        "request_state": outcome,
        "request_source_link": link,
        "root_cause": UNKNOWN,
        "risks": risks
    }


def assess(snapshot):
    """输入矛盾或不完整时不猜测，不回显任何输入值。"""
    try:
        return evaluate(snapshot)
    except (ValueError, TypeError, AttributeError):
        return dict.fromkeys(("duplicate_labels", "zero_rows", "download_failures",
                              "candidates", "saved_choice", "structural_state",
                              "request_state", "request_source_link", "root_cause"), UNKNOWN) | {
            "evidence": "冲突或不支持", "risks": ["需补齐同一观察批次的一致证据"]}


def synthetic():
    # 各例独立合成，不对应任何实际配置、用户、请求或服务商。
    return {
        "duplicate_partial": Snapshot("E1", "G", (Source("A", 8), Source("A", 0, None, True)),
                                      ("Subgroup",), display_only=True),
        "verified_empty": Snapshot("E2", "G", leaves=(Leaf("P", "placeholder"),
                                                      Leaf("W", "notice")), leaves_complete=True),
        "stale_with_working_fallback": Snapshot(
            "E3", "G", (Source("A", 3, "S1"), Source("A", 0, "S2", True)),
            ("Subgroup",), True, "Removed", False, (Leaf("N", "node", "S1"),), True,
            Attempt("E3", "G", "N", True, True, "success")),
        "verified_failed_request": Snapshot(
            "E4", "G", (Source("A", 5),), leaves=(Leaf("N", "node"),),
            attempt=Attempt("E4", "G", "N", True, True, "failure"))
    }


def report():
    return {
        "mode": "公开模板结构核对及合成自测，不含设备状态或真实流量",
        "template_sha256": DIGEST,
        "template": structure(public_template()),
        "interpretation": [
            "仅适用于要求真实代理候选的组。结构仅认完整清单的空组或保存项缺失，未发现故障仍不证明可用。",
            "重名和零条仅统计观察到的行。未观察到不等于不存在。警告字样不能证明其为提示行。",
            "请求只判本次有完整链路、独立新连接且末级类型已确认的业务结果。",
            "来源归属需要同一批次的组、请求、节点、来源唯一标识相互印证。"
            "重名、显示数量、警告字样、组标题或测速结果不能替代这些证据。",
            "当前清单一致性与请求可分别失败或成功。全部案例不判因果，也不生成配置变更。"
        ],
        "synthetic_only": {name: assess(snap) for name, snap in synthetic().items()}
    }


if __name__ == "__main__":
    try:
        require(len(sys.argv) == 1)
        print(json.dumps(report(), ensure_ascii=False, indent=2, sort_keys=True))
    except Exception:
        print('{"evidence":"未知，固定公开模板校验失败或调用不受支持"}')
        sys.exit(2)
