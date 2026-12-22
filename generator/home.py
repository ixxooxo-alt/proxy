"""家宽版（2026-12-13 使用者定的；source/home.yaml，handoff/notes/r23_design/总框架.md）。

和简易版、完整版并存。规则、DNS、IPv6、UDP 与简易版相同，只有策略组不同：
  X·手动（选择组）                    使用者在这里固定节点；先按档放严筛选的节点，再放本地区的占位，最后放名字说不清落地的
                                     （宽有严无，只供手选；审核第 1 轮 F01，2026-12-14）
  X·故障转移（地区组）               先用 X·手动，挂了按 普通 → 家宽 → 蜂窝 → 星链 在本地区换（严筛选），不跨地区。只是拼轮换用的一层：
                                     Loon、Stash、Quantumult X 把轮换写平以后没有组用到它，不写出来（docs/06 第 36 项，without_unused_pools）；
                                     mihomo 的轮换引用它，照写
  X（跨地区轮换）                    从 X 开始按统一顺序轮每个地区组，到最后回到开头；业务组里选的就是它
  X·无港                             同上，跳过香港（只给 OpenAI）
  X家宽·手动 / X家宽                 家宽组（Claude、PayPal）：只在本地区的家宽、蜂窝、星链里换，全挂了连不上
自动换的组里没有直连。国内直连是业务组列表里的一项：Apple AI、Bilibili 港澳台、Apple、Apple Music/TV、Apple Push
这五个首次默认就是国内直连（使用者定的），其余的业务组要使用者手动选了才用（审核第 1 轮 F12：以前笼统写“手动选了才用”）。

这里只做与客户端无关的部分：读 home.yaml、校验、按档拼筛选正则、派生家宽版的模型（Copilot 并进其他 AI）、
列出策略组（GroupSpec）。各客户端怎么写由 emit_* 决定（Loon 把轮换写平、Stash 每档一个小组等）。"""
from __future__ import annotations

import dataclasses
import re
from typing import Dict, List, Optional, Tuple, Union

from .groups import GroupSpec, NodeFilter, interval_text
from .model import DIRECT_LIKE, DOMESTIC_GROUP, Group, Model, Plan, build_plan
from .regions import lit

HOME_KEYS = {"version", "file_tag", "health_check_interval_s", "normal_tier", "tiers", "region_order", "home_regions",
             "no_hk_region", "names", "merge", "standard", "groups"}
NAME_KEYS = {"manual", "pool", "chain", "chain_no_hk", "home", "home_manual", "tier_pool"}
TIER_KEYS = {"id", "name", "words"}
GROUP_SPEC_KEYS = {"members", "default", "note"}
NORMAL = "normal"                    # 普通档的 id（不写在 home.yaml 的 tiers 里）
BUILTIN_MEMBERS = {"DIRECT", "REJECT"}


# ---------------------------------------------------------------------------
# 读与校验
# ---------------------------------------------------------------------------

def check(home: dict, group_names: List[str], region_ids: List[str], other_id: str) -> List[str]:
    """home.yaml 的写法检查（组成员是否都是家宽版里有的组放在 home_group_names 之后查，见 validate）。"""
    errs: List[str] = []
    if not isinstance(home, dict):
        return ["home.yaml：缺少 home 一节"]
    extra = set(home) - HOME_KEYS
    miss = HOME_KEYS - set(home)
    if extra:
        errs.append(f"home.yaml 有不认识的键 {sorted(extra)}")
    if miss:
        errs.append(f"home.yaml 缺少 {sorted(miss)}")
        return errs
    iv = home["health_check_interval_s"]
    if not isinstance(iv, int) or isinstance(iv, bool) or iv <= 0:
        errs.append(f"home.yaml health_check_interval_s 应是正整数（秒）：{iv!r}")
    tiers = home["tiers"]
    if not isinstance(tiers, list) or not tiers:
        errs.append("home.yaml tiers 应是非空列表")
    else:
        seen_words: set = set()
        for t in tiers:
            if not isinstance(t, dict) or set(t) != TIER_KEYS:
                errs.append(f"home.yaml tiers 的每一项要有且只有 {sorted(TIER_KEYS)}：{t!r}")
                continue
            if t["id"] == NORMAL:
                errs.append(f"home.yaml tiers 不要写 {NORMAL}：普通档是“哪个词都没有”，自动排在最前")
            words = t["words"]
            if not isinstance(words, list) or not words or not all(isinstance(w, str) and w.strip() == w and w for w in words):
                errs.append(f"home.yaml 档 {t['id']} 的 words 应是非空的词列表")
                continue
            dup = seen_words & set(words)
            if dup:
                errs.append(f"home.yaml 的词 {sorted(dup)} 在两个档里都有")
            seen_words |= set(words)
        ids = [t.get("id") for t in tiers if isinstance(t, dict)]
        if len(set(ids)) != len(ids):
            errs.append("home.yaml tiers 的 id 重复")
    all_ids = list(region_ids) + [other_id]
    order = home["region_order"]
    if not isinstance(order, list) or sorted(order) != sorted(all_ids) or len(set(order)) != len(order):
        errs.append(f"home.yaml region_order 要把 {all_ids} 每个写一次：{order!r}")
    hr = home["home_regions"]
    if not isinstance(hr, list) or not hr or len(set(hr)) != len(hr) or not set(hr) <= set(region_ids):
        errs.append(f"home.yaml home_regions 要从 {region_ids} 里选、不重复：{hr!r}")
    if home["no_hk_region"] not in region_ids:
        errs.append(f"home.yaml no_hk_region 不是已有地区：{home['no_hk_region']!r}")
    names = home["names"]
    if not isinstance(names, dict) or set(names) != NAME_KEYS:
        errs.append(f"home.yaml names 要有且只有 {sorted(NAME_KEYS)}")
    else:
        for k, v in names.items():
            need = {"{r}", "{t}"} if k == "tier_pool" else {"{r}"}
            if not isinstance(v, str) or not all(x in v for x in need):
                errs.append(f"home.yaml names.{k} 要含 {sorted(need)}：{v!r}")
    merge = home["merge"]
    if not isinstance(merge, dict) or not all(a in group_names and b in group_names and a != b for a, b in merge.items()):
        errs.append(f"home.yaml merge 要写成 {{并掉的组: 并进的组}}，两边都是 groups.yaml 里的组：{merge!r}")
    elif set(merge) & set(merge.values()):
        errs.append("home.yaml merge 不能接力（并进的组自己又被并掉）")
    std = home["standard"]
    if not isinstance(std, list) or not std or len(set(std)) != len(std):
        errs.append("home.yaml standard 应是不重复的列表")
    gs = home["groups"]
    if not isinstance(gs, dict):
        errs.append("home.yaml groups 应是 {组名: 写法}")
    else:
        for name, spec in gs.items():
            if name not in group_names or (isinstance(merge, dict) and name in merge):
                errs.append(f"home.yaml groups 的 {name} 不是家宽版里有的业务组（groups.yaml 里的组，去掉并掉的）")
            if not isinstance(spec, dict) or not set(spec) <= GROUP_SPEC_KEYS or ("members" in spec) == ("default" in spec):
                errs.append(f"home.yaml groups.{name} 要写 members 或 default 之一（可另写 note）：{spec!r}")
                continue
            if "members" in spec and (not isinstance(spec["members"], list) or not spec["members"]
                                      or len(set(spec["members"])) != len(spec["members"])):
                errs.append(f"home.yaml groups.{name}.members 应是不重复的非空列表")
            if "default" in spec and isinstance(std, list) and spec["default"] not in std:
                errs.append(f"home.yaml groups.{name}.default 要是 standard 里的一项：{spec['default']!r}")
    return errs


class Names:
    """家宽版里各种组的名字（home.yaml 的 names）。"""

    def __init__(self, m: Model):
        self.m = m
        h = m.home
        self.fmt = h["names"]
        self.region_name: Dict[str, str] = {r["id"]: r["name"] for r in m.regions}
        self.region_name[m.other_region["id"]] = m.other_region["name"]
        self.tier_name: Dict[str, str] = {NORMAL: h["normal_tier"]}
        self.tier_name.update({t["id"]: t["name"] for t in h["tiers"]})

    def of(self, kind: str, rid: str, tid: Optional[str] = None) -> str:
        return self.fmt[kind].format(r=self.region_name[rid], t=self.tier_name.get(tid or "", ""))


def tier_ids(m: Model) -> List[str]:
    """档的顺序：普通在最前，后面照 home.yaml。"""
    return [NORMAL] + [t["id"] for t in m.home["tiers"]]


def _words_rx(words: List[str]) -> str:
    return "(?:" + "|".join(lit(w) for w in words) + ")"


def _has(rx: str) -> str:
    """“后面有 rx”：写成双重否定 (?!(?!…))，不用 (?=…)——项目给各端定的正则写法不许有等号（regions.FORBIDDEN_IN_REGEX：
    Loon、Quantumult X 的一行里等号是分隔符），两种写法意思相同（审核第 1 轮 F07，2026-12-14）。"""
    return "(?!(?!" + rx + "))"


def tier_condition(m: Model, tid: str) -> str:
    """名字落在这一档的条件（一串前瞻，接在 ^ 后面）。名字里有几档的词时，按排在后面（更贵）的那档算。"""
    tiers = m.home["tiers"]
    if tid == NORMAL:
        return "(?!.*" + _words_rx([w for t in tiers for w in t["words"]]) + ")"
    idx = [t["id"] for t in tiers].index(tid)
    later = [w for t in tiers[idx + 1:] for w in t["words"]]
    cond = _has(".*" + _words_rx(tiers[idx]["words"]))
    if later:
        cond += "(?!.*" + _words_rx(later) + ")"
    return cond


def any_home_condition(m: Model) -> str:
    """名字里有家宽、蜂窝、星链任何一档的词（家宽组的手动层用）。"""
    return _has(".*" + _words_rx([w for t in m.home["tiers"] for w in t["words"]]))


PREFIX = "(?i)^"
# 占位节点（2026-12-13 使用者定的：Loon 要放；Stash 文档写明空组当直连，也要放）：每个地区一个，名字是“地区名·无可用节点”，
# 放在这个地区的手动层（X·手动、X家宽·手动）里：Loon、mihomo 排在名字只指向这个地区的节点后面、名字说不清落地的节点前面
# （审核第 1 轮 F01，2026-12-14：没点过时用排第一的，名字只指向这个地区的节点一个都没有时排第一的就是它，
# 不会自动用上说不清落地的节点；mihomo 也从这时起放）；Stash 排在最前（见 with_tier_pools）。
# 连不上（本机 1 号端口），这个地区一个节点都没有时组里只剩它，连接失败而不是直连。
# 家宽版的筛选一律排除这个名字：Loon 的筛选可能也会挑本地写的节点（官方“节点筛选”页：从本地节点和订阅节点中建立分类），
# 不排除的话占位会被“普通档”的筛选挑进去，列表里出现两次、或者排到真节点前面
PLACEHOLDER_SUFFIX = "·无可用节点"
NO_PLACEHOLDER = "(?!.*" + lit(PLACEHOLDER_SUFFIX) + "$)"
PLACEHOLDER_SERVER = "127.0.0.1"      # 本机；1 号端口没有程序在听，连接会失败（和 Stash 简易版的占位一样；Loon iPhone 上等了约 10–50 秒才失败，docs/08）
PLACEHOLDER_PORT = 1


def with_condition(base: str, cond: str) -> str:
    """在地区正则的开头（(?i)^ 之后）加上档的条件。地区正则都以 (?i)^ 开头（generator/regions.py 拼出来的）。"""
    if not base.startswith(PREFIX):
        raise ValueError(f"地区正则应以 {PREFIX} 开头：{base[:20]!r}")
    return PREFIX + cond + base[len(PREFIX):]


def tier_regex(m: Model, base: str, tid: str) -> str:
    """地区正则 + 不收占位节点 + 这一档的条件。"""
    return with_condition(base, NO_PLACEHOLDER + tier_condition(m, tid))


def tier_filters(m: Model, rid: str, tids: List[str], label_prefix: str = "") -> List[NodeFilter]:
    """这个地区按档的筛选（严的那条；其他地区只有一条，用它）。顺序即 tids 的顺序。"""
    strict = m.node_regexes_strict()
    base = strict.get(rid) or m.node_regexes()[rid]
    return [NodeFilter(label=f"{label_prefix}{rid}-{tid}", regex=tier_regex(m, base, tid)) for tid in tids]


def placeholder_name(m: Model, rid: str) -> str:
    return Names(m).region_name[rid] + PLACEHOLDER_SUFFIX


def unsure_filter(m: Model, rid: str, home_only: bool) -> Optional[NodeFilter]:
    """手动层排在占位节点后面的那条筛选：按宽的算是这个地区、按严的不算的节点（名字说不清落地的，2026-10-04 使用者定：
    只进手动组，不给自动、故障转移用）；home_only：家宽手动层只收名字带家宽、蜂窝、星链的。
    其他地区宽严是同一条（没有严的），没有这样的节点，返回 None。标签 u-地区-all / u-地区-home。"""
    strict = m.node_regexes_strict().get(rid)
    if strict is None:
        return None
    wide = m.node_regexes()[rid]
    if not strict.startswith(PREFIX):
        raise ValueError(f"地区正则应以 {PREFIX} 开头：{strict[:20]!r}")
    cond = NO_PLACEHOLDER + (any_home_condition(m) if home_only else "") + "(?!" + strict[len(PREFIX):] + ")"
    return NodeFilter(label=f"u-{rid}-{'home' if home_only else 'all'}", regex=with_condition(wide, cond))


def check_filters(groups: List[GroupSpec]) -> None:
    """家宽版的每条筛选都要过项目给各端定的正则写法（regions.check_composed：不许逗号、引号、反引号、等号、空白）。
    审核第 1 轮 F07（2026-12-14）：以前分档用 (?=…)，52 条里 39 条带等号，这里没查。"""
    from .regions import check_composed
    for g in groups:
        for f in list(g.tiered) + list(g.after_placeholder):
            try:
                check_composed(f.final_regex())
            except (ValueError, re.error) as e:
                raise ValueError(f"家宽版 {g.name} 的筛选 {f.label}：{e}") from None


def classify_tier(m: Model, name: str) -> str:
    """名字属于哪一档（Python 里直接算，check_node_names、测试用；和正则的条件一致：按排在后面的那档算）。"""
    found = NORMAL
    for t in m.home["tiers"]:
        if any(w in name for w in t["words"]):
            found = t["id"]
    return found


# ---------------------------------------------------------------------------
# 家宽版的模型：业务组按 home.yaml 的列表；并掉的组（Copilot）的规则改交给并进的组
# ---------------------------------------------------------------------------

def business_members(m: Model, name: str) -> List[str]:
    h = m.home
    spec = h["groups"].get(name) or {}
    if "members" in spec:
        return list(spec["members"])
    std = list(h["standard"])
    if "default" in spec:
        return [spec["default"]] + [x for x in std if x != spec["default"]]
    return std


def derive(m: Model) -> Model:
    """家宽版用的模型。m 是已经校验过的模型（公开的或带本地覆盖的私密模型）。"""
    h = m.home
    merge: Dict[str, str] = dict(h["merge"])
    groups: List[Group] = []
    for g in m.groups:
        if g.name in merge:
            continue
        mem = business_members(m, g.name)
        note = (h["groups"].get(g.name) or {}).get("note")
        groups.append(dataclasses.replace(g, default=mem[0], options=mem[1:],
                                          note=str(note) if note is not None else g.note, note_simple=""))
    services = []
    for s in m.services:
        if s.group in merge:
            to = merge[s.group]
            s = dataclasses.replace(s, group=to, rules=[dataclasses.replace(r, target=to) for r in s.rules])
        services.append(s)
    out = dataclasses.replace(m, groups=groups, services=services)
    validate(out)
    return out


def pool_names(m: Model) -> List[str]:
    """“X·故障转移”这七个组名。轮换写平的几端没有组用到它们，不写（without_unused_pools）；mihomo 里还在。"""
    n = Names(m)
    return [n.of("pool", r) for r in m.home["region_order"]]


def home_group_names(m: Model) -> List[str]:
    """家宽版里除业务组以外的组名（手动层、地区组、轮换、家宽组；Stash 的分档小组不算）。"""
    n = Names(m)
    h = m.home
    order = h["region_order"]
    out = [n.of("manual", r) for r in order] + pool_names(m) + [n.of("chain", r) for r in order]
    out += [n.of("chain_no_hk", r) for r in order if r != h["no_hk_region"]]
    out += [n.of("home_manual", r) for r in h["home_regions"]] + [n.of("home", r) for r in h["home_regions"]]
    return out


def validate(hm: Model) -> None:
    """家宽版的几条硬要求（使用者 2026-12-13 定的），派生模型时就查，不等到写盘。"""
    from .model import SourceError
    h = hm.home
    n = Names(hm)
    errs: List[str] = []
    biz = [g.name for g in hm.groups]
    inner = home_group_names(hm)
    clash = sorted(set(biz) & set(inner))
    if clash:
        errs.append(f"家宽版的内部组和业务组重名：{clash}")
    if len(set(inner)) != len(inner):
        errs.append("家宽版的内部组有重名（检查 home.yaml 的 names）")
    known = set(biz) | set(inner) | BUILTIN_MEMBERS
    hk = h["no_hk_region"]
    chains = {n.of("chain", r) for r in h["region_order"]}
    no_hk = {n.of("chain_no_hk", r) for r in h["region_order"] if r != hk}
    homes = {n.of("home", r) for r in h["home_regions"]}
    for g in hm.groups:
        mem = g.members
        bad = [x for x in mem if x not in known]
        if bad:
            errs.append(f"家宽版 {g.name} 的成员 {bad} 不是已有的组")
        if g.name in mem:
            errs.append(f"家宽版 {g.name} 引用了自己")
    by = {g.name: g.members for g in hm.groups}
    # Claude：只能是家宽组（每个只在自己那个地区里换），没有直连、没有香港。2026-12-19 使用者定的（docs/06 第 35 项 ①）：不要国外默认——
    # 家宽版的国外默认下面全是跨地区轮换，会轮到香港；2026-12-22 又去掉“其他地区·故障转移”（认不出地区的节点，说不准从哪里出去）
    if "Claude" in by and not set(by["Claude"]) <= homes:
        errs.append(f"家宽版 Claude 只能选家宽组：{by['Claude']}")
    # OpenAI：不轮香港的那套 + 国外默认
    if "OpenAI" in by and not set(by["OpenAI"]) <= no_hk | {"国外默认"}:
        errs.append(f"家宽版 OpenAI 只能选不轮香港的轮换和国外默认：{by['OpenAI']}")
    # PayPal：只有美国家宽
    if "PayPal" in by and by["PayPal"] != [n.of("home", "us")]:
        errs.append(f"家宽版 PayPal 只能是 {n.of('home', 'us')}：{by['PayPal']}")
    # 国外默认：七条轮换，没有直连
    if "国外默认" in by and set(by["国外默认"]) != chains:
        errs.append(f"家宽版 国外默认 应是七条跨地区轮换：{by['国外默认']}")
    # 没有国内直连的 AI 组
    for name in ("Claude", "OpenAI", "Google AI", "Grok", "其他 AI", "PayPal"):
        if name in by and set(by[name]) & DIRECT_LIKE:
            errs.append(f"家宽版 {name} 不能有直连：{by[name]}")
    # 其余业务组（广告拦截、国内直连除外）：都要能手动选国内直连（使用者 2026-12-13：“其他业务还有国内直连保底”）
    for g in hm.groups:
        if g.name in ("Claude", "OpenAI", "Google AI", "Grok", "其他 AI", "PayPal", "国外默认", "广告拦截", DOMESTIC_GROUP):
            continue
        if DOMESTIC_GROUP not in g.members:
            errs.append(f"家宽版 {g.name} 没有国内直连")
        if "DIRECT" in g.members:
            errs.append(f"家宽版 {g.name} 的直连要写成“{DOMESTIC_GROUP}”（使用者要求的显示），不要写 DIRECT")
    if errs:
        raise SourceError("家宽版校验失败：\n  - " + "\n  - ".join(errs))


# ---------------------------------------------------------------------------
# 策略组（与客户端无关）
# ---------------------------------------------------------------------------

def rotate(order: List[str], start: str) -> List[str]:
    i = order.index(start)
    return order[i:] + order[:i]


def build_groups(hm: Model) -> List[GroupSpec]:
    """家宽版的策略组。hm 是 derive() 得到的模型。顺序：业务组、地区手动层、家宽手动层、地区组、家宽组、跨地区轮换、不轮香港。
    看得到的在前（业务组、手动层），藏起来的在后。"""
    h = hm.home
    n = Names(hm)
    iv = h["health_check_interval_s"]
    mft = hm.hc["max_failed_times"]
    wide = hm.node_regexes()
    tids = tier_ids(hm)
    home_tids = tids[1:]
    order = h["region_order"]
    other = hm.other_region["id"]
    out: List[GroupSpec] = []
    for g in hm.groups:
        role = "foreign_default" if g.special == "foreign_default" else "business"
        out.append(GroupSpec(name=g.name, kind="select", members=g.members, role=role, comment=g.note))
    # 地区手动层（审核第 1 轮 F01，2026-12-14 改）：先是名字只指向这个地区的节点（严筛选，按档排），再是占位（连不上），
    # 最后是名字说不清落地的（宽有严无，只有你点了才用）。没点过时用排第一的：严的一个都没有时排第一的是占位，
    # 不会自动用上说不清落地的节点（以前整列按宽筛选分档排，说不清落地的可能排第一、被自动用上）
    for r in order:
        unsure = unsure_filter(hm, r, home_only=False)
        out.append(GroupSpec(
            name=n.of("manual", r), kind="select", role="home_region_manual", region=r,
            tiered=tier_filters(hm, r, tids), placeholder=placeholder_name(hm, r),
            after_placeholder=[unsure] if unsure else [],
            comment="在这里点一个节点就是固定它；没点过用排第一的。先是名字只指向这个地区的节点（按 普通 → 家宽 → 蜂窝 → 星链 排），"
                    "再是占位（连不上；这个地区一个这样的节点都没有时排第一的就是它，连接失败而不是直连）"
                    + ("，最后是名字说不清落地的（只有你点了才用）" if unsure else "")))
    for r in h["home_regions"]:
        unsure = unsure_filter(hm, r, home_only=True)
        out.append(GroupSpec(
            name=n.of("home_manual", r), kind="select", role="home_manual", region=r,
            tiered=tier_filters(hm, r, home_tids), placeholder=placeholder_name(hm, r),
            after_placeholder=[unsure] if unsure else [],
            comment="家宽组的手动层：在这里点一个节点就是固定它；没点过用排第一的。先是名字只指向这个地区的家宽、蜂窝、星链节点"
                    "（按 家宽 → 蜂窝 → 星链 排），再是占位（连不上；一个这样的节点都没有时排第一的就是它，Claude、PayPal 连不上而不是直连）"
                    + ("，最后是名字说不清落地的（只有你点了才用）" if unsure else "")))
    # 地区组：先用手动层，再按档换（严筛选：App 自己挑的不收名字说不清落地的）
    for r in order:
        out.append(GroupSpec(
            name=n.of("pool", r), kind="fallback", role="home_pool", hidden=True, region=r,
            members=[n.of("manual", r)], tiered=tier_filters(hm, r, tids),
            interval_s=iv, max_failed_times=mft,
            comment="先用手动层固定的节点；它挂了按 普通 → 家宽 → 蜂窝 → 星链 在本地区换，恢复后换回；不跨地区"
                    + ("" if r != other else "。名字认不出六个地区的节点都在这里")))
    for r in h["home_regions"]:
        out.append(GroupSpec(
            name=n.of("home", r), kind="fallback", role="home_home", hidden=True, region=r,
            members=[n.of("home_manual", r)], tiered=tier_filters(hm, r, home_tids),
            interval_s=iv, max_failed_times=mft,
            comment="家宽组：先用手动层固定的节点；它挂了按 家宽 → 蜂窝 → 星链 在本地区换；全挂了连不上，不跨地区、不直连"))
    # 跨地区轮换
    for r in order:
        seq = rotate(order, r)
        out.append(GroupSpec(
            name=n.of("chain", r), kind="fallback", role="home_chain", hidden=True, region=r,
            members=[n.of("pool", x) for x in seq], interval_s=iv, max_failed_times=mft,
            comment="从" + n.region_name[r] + "开始轮：" + " → ".join(n.region_name[x] for x in seq) + "；全挂了连不上，不直连"))
    hk = h["no_hk_region"]
    order_nh = [x for x in order if x != hk]
    for r in order_nh:
        seq = rotate(order_nh, r)
        out.append(GroupSpec(
            name=n.of("chain_no_hk", r), kind="fallback", role="home_chain_no_hk", hidden=True, region=r,
            members=[n.of("pool", x) for x in seq], interval_s=iv, max_failed_times=mft,
            comment="不轮" + n.region_name[hk] + "：" + " → ".join(n.region_name[x] for x in seq) + "；全挂了连不上，不直连"))
    check_filters(out)
    return out


# ---------------------------------------------------------------------------
# 给各客户端用的几样东西
# ---------------------------------------------------------------------------

def derived(m: Model) -> Tuple[Model, Plan]:
    """家宽版的模型和规则计划（Copilot 的规则已改交给其他 AI）。build.py 每份家宽版产物都调用它。"""
    hm = derive(m)
    return hm, build_plan(hm)


Item = Union[str, NodeFilter]


def own_items(g: GroupSpec) -> List[Item]:
    """组自己写的成员：先组名（members），再按档的筛选（tiered），再是占位节点、排在它后面的筛选（手动层才有）。"""
    return list(g.members) + list(g.tiered) + ([g.placeholder] if g.placeholder else []) + list(g.after_placeholder)


def placeholders(groups: List[GroupSpec]) -> List[str]:
    """要写出来的占位节点（按组的顺序，不重复）。"""
    out: List[str] = []
    for g in groups:
        if g.placeholder and g.placeholder not in out:
            out.append(g.placeholder)
    return out


def flat_members(groups: List[GroupSpec]) -> Dict[str, List[Item]]:
    """{组名: 成员}。故障转移组里的故障转移组展开成它自己的成员（一层层展开到底），选择组（X·手动）保留组名。
    Loon 用它：官方以前的示例配置（Loon0x00/LoonExampleConfig 的 example.conf）在 fallback 的注释里写“只支持单个节点和远端节点，
    其他会被忽略”，现行文档说策略组“支持嵌套”。写平以后，就算组被忽略也只是少了“先用固定的”：
    地区组、家宽组剩下的是本地区的筛选，照样按顺序换、不跨到别处；轮换组本来就按顺序轮到下一个地区（总框架第五节）。
    筛选能不能被接受、多条筛选的结果怎么排，没在 App 上看过（家宽版审核第 3 轮 C08）。效果和一层层套起来相同：
    “第一个能用的”在平铺的列表里和在嵌套的列表里是同一个节点（每层都是“第一个能用的”）。
    每个故障转移组的最后再放一个本地区的占位节点（审核第 1 轮 F06，2026-12-14；轮换放第一个地区的）：
    选择组被忽略、本地区的筛选又都是空的时，组里还剩它（连不上），不是空组。"""
    by = {g.name: g for g in groups}
    holder = {g.region: g.placeholder for g in groups if g.role == "home_region_manual"}

    def flat(g: GroupSpec) -> List[Item]:
        out: List[Item] = []
        for x in own_items(g):
            if isinstance(x, str) and x in by and by[x].kind == "fallback":
                out += flat(by[x])
            else:
                out.append(x)
        return out

    return {g.name: (flat(g) + [holder[g.region]] if g.kind == "fallback" else own_items(g)) for g in groups}


def without_unused_pools(groups: List[GroupSpec], members: Dict[str, List[Item]]) -> List[GroupSpec]:
    """去掉没有任何组用到的“X·故障转移”（role home_pool；docs/06 第 36 项，2026-12-20、12-22 使用者定的）：轮换写平以后没有组引用它们，
    留着只是多出几个点了也没用的组。members：这一端实际写出的 {组名: 成员}。只去掉这一种组，而且真的没人引用才去；
    mihomo 的轮换要引用它们，不用这个函数。"""
    used = {x for g in groups for x in members[g.name] if isinstance(x, str) and x != g.name}
    return [g for g in groups if g.role != "home_pool" or g.name in used]


def header(hm: Model, simple_file: str, client: str) -> List[str]:
    """家宽版文件头的说明（有注释的几端都写）。simple_file：规则相同的那份简易版的文件名。client：loon、mihomo、stash、qx。
    家宽版审核第 2 轮 B11（2026-12-14）：手动层没点过时用哪个，三端写法不同、证据也不同，按端分开写
    （以前一句话三端共用，Stash 的文件头说严的在前，下面的说明却是占位在前、不分档；Loon 的首选写成了事实）。"""
    h = hm.home
    n = Names(hm)
    tiers = " → ".join(n.tier_name[t] for t in tier_ids(hm))
    order = " → ".join(n.region_name[r] for r in h["region_order"])
    first_domestic = [g.name for g in hm.groups if g.members and g.members[0] == DOMESTIC_GROUP]
    return [
        f"# 这是【家宽版】（{h['version']}）：每个地区先用你在“X·手动”里点的节点；它挂了，在本地区按 {tiers} 的顺序"
        "找第一个能用的，" + ("它恢复了换回来。" if client != "qx" else "它恢复了什么时候换回来见下面 Quantumult X 那几行。"),
        f"# 业务组里选的地区整个挂了，按 {order} 轮到下一个地区（到最后回到开头）。"
        + ("自动换的时候不会换成直连；" if client != "qx" else "按设计自动换的时候不会换成直连（Quantumult X 上没验证，见下面的警告）；")
        + "“国内直连”是业务组里的一项，" + "、".join(first_domestic)
        + " 第一次导入时默认选它（各组说明里写了），其余的组要你手动选才用。",
        MANUAL_HEAD[client],
    ] + (LOON_DEVICE_HEAD if client == "loon" else []) + [
        "# Claude、PayPal 用的家宽组只在本地区的家宽、蜂窝、星链里换，全挂了连不上"
        + ("。" if client != "qx" else "（Quantumult X 上没验证，见下面的警告）。")
        + (f"自动换的组每 {interval_text(h['health_check_interval_s'])}测一次。" if client != "qx"
           else "自动换的组什么时候测、恢复以后什么时候换回，见下面 Quantumult X 那几行。"),
        f"# 分流规则和 DNS 与简易版 {simple_file} 相同（Copilot 的规则改交给“其他 AI”），只是策略组不同。",
    ] + (QX_HEAD if client == "qx" else []) + (["# 断线、恢复的实验：第 2 行“目标”里的 mihomo v1.19.31 是原版内核的基线；家宽版另用 FlClash 0.9.5 自带的内核（FlClashCore）"
          "跑过同样的实验（handoff/notes/r23_design/flclash_live），所以那里“唯一验证过的版本”对家宽版不全对：FlClash 自带内核也有部分实测。"
          "FlClash App 本身（界面、预处理、启动时放回上次的选择）没验证。",
          # 审核第 3 轮 C09（2026-12-15，FlClash 自带内核实测，handoff/notes/r23_design/flclash_live/migrate.py）
          # 审核第 4 轮 D08.1、D07（2026-12-15）：以前把“家宽、蜂窝、星链节点”说成不在轮换里——不对：第一个地区的各档节点（名字只指向
          # 这个地区的）都直接排在轮换里（migrate.py 第 5 种情况旧名是台湾家宽，照样固定住了）；带不带旧选择也不是每次必然
          "# 从简易版换过来：在 FlClash 里新建一个配置导入这份，不要在简易版那个配置里改链接。简易版的“台湾”等是你点节点的组，"
          "这里同名的是藏起来的自动换的组；原来那个配置里记着的“台湾 → 某节点”可能被带过来、固定在这个藏起来的组上"
          "（FlClash 自带内核实测，App 本身没验证）：那个节点还在、又是这个组直接排着的（台湾自己的、名字只指向台湾的节点都是）时，"
          "你在“台湾·手动”里点别的不起作用；它的名字改了、删了，或者不是这个组直接排着的（名字说不清落地的）时，"
          "台湾整个挂了也可能不轮到下一个地区。业务组里记着的旧选择，这里没有同名的一项时回到这个组排第一的（按源码推断）。",
          # 审核第 4 轮 D01、D08.2（2026-12-15）：上面第 4–7 行是目标；实验里看到的例外写在这里
          # 审核第 5 轮 E03：以前写“按源码推断最长约 5 分钟”——不对（300 秒是检查间隔，不是回来的上限）。
          # 2026-12-16 使用者说“按 GPT 的来”（审核第 5 轮 A′）：每个地区都排本地区的节点以后，H2（第二个地区起先跳到再下一个地区）
          # 在两个内核的实验里没再看到，这一句改成实验结果和代价（handoff/notes/r23_design/进度.md）
          # 审核第 6 轮 F02（2026-12-18 改）：以前写“要等下一次检查才回到手选的”，比实测说得满：哪一次检查测到它通了才可能换回，周期不是上限
          "# 例外（两个内核的本机实验看到的，FlClash App 没验证；都不直连）：刚启动时，或一个地区整个挂了又恢复以后，"
          "手选的节点可能被暂时跳过、先用同地区排第一的（点的是贵档节点时可能先用普通档），要等地区组之后哪一次检查测到它通了，"
          "才可能回到手选的（发布值每 5 分钟测一次；这不是回来的时间上限）。",
          # 审核第 6 轮 F02（2026-12-18 改）：以前写“各 5 回都直接换到同地区的节点”，没提 FlClash 自带内核有 3 回第一个请求失败（502），
          # 读起来像没有中断；改成“第一个成功的请求到同地区”。内存以前按 KiB 除以 1000 算（审核第 6 轮更正），改成 10^6 字节的范围
          "# 2026-12-16 起轮换里每个地区组后面都直接排着这个地区的各档节点（审核第 5 轮 A′）：已经轮到第二个地区以后，那个地区正在用的节点挂了，"
          f"两个内核的实验里各 {H2_RUNS} 回，第一个成功的请求都到同地区的节点，没有一回先跳到再下一个地区（以前这样会先跳过去约 5 秒）；"
          f"FlClash 自带内核有 {H2_FIRST_502} 回，节点刚挂那一刻有一个请求失败（502，没有直连）。实验的检查间隔缩成 5 秒，"
          "只测了“拒绝连接”这一种故障，发布值 5 分钟没测；是没观察到跳区，不是证明不会发生。代价是文件变大：约 4.4 MB（以前约 1.7 MB）；"
          "电脑上官方内核读进去约 1.6 秒、占内存约 150 MB（以前约 0.7 秒、约 110 MB；140 个假节点，内存按 10^6 字节算），手机上没量。"]
         if client == "mihomo" else [])


# FlClash 文件头“例外”里写的 H2 实验次数（2026-12-16，审核第 5 轮 A′ 以后两个内核各跑的 live.py；结果在 handoff/notes/r23_design/进度.md）
H2_RUNS = 5
# 其中 FlClash 自带内核在节点刚挂那一刻有一个请求失败（502）的回数（同一批实验；审核第 6 轮 F02）
H2_FIRST_502 = 3


# Loon 家宽版文件头另加的几行（2026-12-21，第三轮真机 L-HK-02、R04、占位等待；docs/08）。只写 Loon 上实测到的，别的端没测
LOON_DEVICE_HEAD = [
    "# Loon 上实测到的（2026-12-20、21 iPhone）：“X·手动”里点的节点挂了、自动换的组（“台湾”“台湾家宽”这些）换到别的以后，"
    "你再在“X·手动”里点一个能用的，它不会马上跟回来，要等它下一次检查（每 5 分钟一次）；想马上回来，在策略页对那个组点一下测速。",
    "# 换了业务组的选择以后，已经开着的连接不断（disconnect-on-policy-change = false，你定的），浏览器复用旧连接时"
    "几分钟内可能还从原来的节点出去（实测超过 2 分钟）；要马上生效就关掉 VPN 再打开。请求碰到占位节点时要等约 10–50 秒才报失败，不是马上。",
]


# Quantumult X 家宽版（2026-12-15，总框架第五节 4）的文件头另加的几行。依据：官方 sample.conf（v1.9.0 build 973 那一版的注释）
QX_HEAD = [
    # 审核第 5 轮 E01（2026-12-15）：官方频道早期教程（1.0.10 build 291）写过“当筛选结果为空时，走直连”（GPT 查实原文在）；
    # 现在的版本（1.9.1）怎样，官方没写。这里每档一个组，空档是正常情况，所以文件头先写警告，不写“空了只剩占位、不直连”的确定说法
    "# ⚠ 没验证、后果可能严重：Quantumult X 官方频道早期的教程（1.0.10）写过“当筛选结果为空时，走直连”。这份每档一个组，"
    "某个地区没有家宽、蜂窝、星链节点时那一档的筛选就是空的；前面写明的占位节点能不能留住、组会不会变成直连，"
    "现在的版本官方没写。在 iPhone 上照真机步骤确认以前，请不要日常使用这一份。",
    "# 依据：官方 sample.conf（v1.9.0 build 973 那一版）；App 现在是 1.9.1，这份没在任何版本的 App 上导入过。",
    "# Quantumult X：自动换的组都是“可用”（available）类型。官方 sample.conf 说它用排在前面、第一个能用的；"
    "设不了检查间隔：被用到、而且当前的结果不可用时才马上把成员一起测一遍，没有连接用它时不测。",
    # 审核第 5 轮 E02：sample.conf 只说手动测速能更新节点的状态，没说会不会因此改用排在前面的
    "#   所以（按这句说明推断，没在 App 上看过）：你点的节点挂了又恢复以后，不会像 Loon、Stash、FlClash 那样定时测、恢复了就换回；"
    "官方说手动测速能刷新节点的状态，会不会因此换回来没写，要在 App 上看。",
    "# 组里放组：自动换的组的成员是别的组（X·手动、每档一个的“X·Y档”），官方示例没有这样写的，没在 App 上看过（完整版的"
    "“X·手动优先”也是这样写的）。家宽组、轮换最后都放了一个占位节点（连不上）：组里的组不起作用时还剩它；"
    "但组里的组自己要是变成了直连（上面那条警告），这个占位挡不住。",
    # 审核第 5 轮 E07：组都写出来了，App 里实际怎么显示没看过
    "# Quantumult X 没有藏组的写法：这里生成的 100 个组都会列出来（App 里实际怎么显示没看过）。业务组列表里选的“香港”“台湾”等就是跨地区轮换；"
    "“X·Y档”是给自动换用的，不用去点。",
]

MANUAL_HEAD = {
    "mihomo": "# X·手动 里没点过时用排第一的（原版内核和 FlClash 自带内核实测）：名字只指向这个地区的节点按档排在前面，"
              "然后是占位节点（连不上），名字说不清落地的排在占位后面，只有你点了才用。",
    # 第三轮真机（2026-12-20 iPhone L13）：没点过时各地区用的都是排第一的那个，以前写的“按文档推断，没在 App 上验证”改成实测
    "loon": "# X·手动 里名字只指向这个地区的节点按档排在前面，然后是占位节点（连不上），名字说不清落地的排在占位后面、"
            "只有你点了才用；没点过时用排第一的（2026-12-20 iPhone 实测各地区都是这样）。",
    "stash": "# X·手动 只写一条筛选：占位节点（连不上）按文档排在订阅的节点前面，订阅的节点按订阅里的先后、不分档；"
             "没点过时是占位（没在 App 上验证），请在里面点一个真节点。",
    # 一行只能写一个 server-tag-regex（官方示例每行一个），没法像 Loon、FlClash 那样分档排；写明的成员和筛选混写在一行，
    # 官方示例里没有（简易版的“国外默认”也是这样混写的，同样没验证）
    "qx": "# X·手动 只写一条筛选（一行只能写一个 server-tag-regex），前面写明一个占位节点（连不上）："
          "写明的成员和筛选混写，官方示例里没有，两者谁排在前面、没点过时用哪个，都没在 App 上看过；"
          "订阅的节点按 Quantumult X 自己的先后、不分档。请在里面点一个真节点。",
}


def manual_filter(hm: Model, g: GroupSpec) -> NodeFilter:
    """手动层的一条筛选：这个地区（宽）的全部节点；家宽手动层只收家宽、蜂窝、星链；都不收占位节点。
    Stash 用：Stash 的 filter 写几条正则时按什么排，文档没写（mihomo 是按正则的先后），所以手动层不分档，只写一条。"""
    if g.role not in ("home_region_manual", "home_manual"):
        raise ValueError(f"{g.name} 不是手动层")
    cond = NO_PLACEHOLDER + (any_home_condition(hm) if g.role == "home_manual" else "")
    kind = "anyhome" if g.role == "home_manual" else "all"
    return NodeFilter(label=f"m-{g.region}-{kind}", regex=with_condition(hm.node_regexes()[g.region], cond))


def with_tier_pools(hm: Model, groups: List[GroupSpec]) -> List[GroupSpec]:
    """Stash 用（总框架第五节）：每个地区每档一个藏起来的小组（故障转移，一条严筛选；最前面放这个地区的占位节点，
    这一档一个节点都没有时组里只剩它——Stash 文档：没有代理的组当作直连）；地区组、家宽组的成员换成 [手动层, 各档小组]，
    组里的先后就是档的先后（文档：fallback 按配置顺序由上至下选首个健康的）。手动层换成一条筛选（manual_filter）。
    跨地区轮换照 Loon 写平（2026-12-14 使用者定）：成员不再是地区组，而是每个地区的 [手动层, 各档小组]，一个地区接一个地区。
    地区组套在轮换里时，手选的节点刚挂、地区组还没换好，外层会以为整个地区挂了、先跳到下一个地区（mihomo 实测，
    handoff/notes/r23_design/进度.md；Stash 有没有这事没法在这里跑）；写平以后外层直接看手动层和各档小组，没有这一层。
    地区组（X·故障转移）因此没有别的组用到，2026-12-22 起不写出来（without_unused_pools；docs/06 第 36 项）。
    顺序：业务组、手动层、各档小组、家宽组、轮换。"""
    n = Names(hm)
    iv = hm.home["health_check_interval_s"]
    mft = hm.hc["max_failed_times"]
    pools: Dict[str, GroupSpec] = {}
    for r in hm.home["region_order"]:
        for f in tier_filters(hm, r, tier_ids(hm)):
            tid = f.label.rsplit("-", 1)[1]
            pools[f.label] = GroupSpec(
                name=n.of("tier_pool", r, tid), kind="fallback", role="home_tier_pool", hidden=True, region=r,
                tiered=[f], placeholder=placeholder_name(hm, r), interval_s=iv, max_failed_times=mft,
                comment=f"{n.region_name[r]}的{n.tier_name[tid]}档节点（名字只指向这个地区的）；最前面是占位，这一档没有节点时组里只剩它")
    out: List[GroupSpec] = []
    tail: List[GroupSpec] = []
    pool_members: Dict[str, List[str]] = {}         # 地区组 → 换过以后的成员（轮换写平用；地区组排在轮换前面）
    for g in groups:
        if g.role in ("home_region_manual", "home_manual"):
            what = ("这个地区的全部节点（含名字说不清落地的）" if g.role == "home_region_manual"
                    else "家宽组的手动层：这个地区名字带家宽、蜂窝、星链的节点")
            tail_note = ("这个地区一个节点都没有时组里只剩它" if g.role == "home_region_manual"
                         else "这个地区没有家宽、蜂窝、星链节点时组里只剩它，Claude、PayPal 连不上而不是直连")
            out.append(dataclasses.replace(g, tiered=[manual_filter(hm, g)], after_placeholder=[], comment=(
                f"{what}，在这里点一个就是固定它；不分档（Stash 写几条筛选时怎么排，文档没写）。"
                f"最前面是占位（连不上），{tail_note}；没点过时用的就是它（按文档的组装顺序；没在 App 上看过），"
                f"故障转移组按文档会跳过不可用的、按档往下选，测过以后会不会马上跳过、第一次用时要等多久没验证（审核第 1 轮 F12）")))
        elif g.role in ("home_pool", "home_home"):
            g2 = dataclasses.replace(g, members=list(g.members) + [pools[f.label].name for f in g.tiered], tiered=[])
            if g.role == "home_pool":
                pool_members[g.name] = g2.members
            tail.append(g2)
        elif g.role in ("home_chain", "home_chain_no_hk"):
            missing = [x for x in g.members if x not in pool_members]
            if missing:
                raise ValueError(f"{g.name}：成员 {missing} 不是排在前面的地区组")
            tail.append(dataclasses.replace(g, members=[y for x in g.members for y in pool_members[x]],
                                            comment=g.comment + "；成员照 Loon 写平：每个地区先手动层、再各档小组"))
        elif g.tiered:
            raise ValueError(f"{g.name}：没想到的带筛选的组")
        elif g.hidden:
            tail.append(g)
        else:
            out.append(g)
    out += list(pools.values()) + tail
    return without_unused_pools(out, {g.name: own_items(g) for g in out})


def for_qx(hm: Model, groups: List[GroupSpec]) -> List[GroupSpec]:
    """Quantumult X 用（总框架第五节 4，2026-12-15）。依据是官方 sample.conf：static（手选）、available（用排在前面、第一个能用的）、
    server-tag-regex（按节点名筛，一行一个）。一行只能写一个筛选，没法像 Loon、FlClash 那样在一个组里分档排，所以照 Stash 的写法
    （with_tier_pools）：每个地区每档一个“X·Y档”小组，家宽组 = [X家宽·手动, 家宽、蜂窝、星链小组]，
    跨地区轮换照 Loon、Stash 写平（每个地区 [X·手动, 各档小组]，没有“X·故障转移”这一层）。和 Stash 不同的几处：
      写法：按名字筛节点的组（手动层、各档小组）在筛选前面写明本地区的占位节点（[server_local] 里的，连不上），不像 Stash
        把占位的名字并进筛选——Quantumult X 的筛选挑不挑本地写的节点，官方没写；写明的成员和筛选混写在一行，官方示例里也没有
        （简易版的“国外默认”同样这样混写），两种都要在 App 上看（docs/09）。筛选本身都不收占位的名字（NO_PLACEHOLDER）；
      没有筛选的 available（家宽组、轮换）最后再放一个本地区（轮换放第一个地区）的占位：组里放的组不起作用时
        （官方示例没有组里放组的写法），组里还剩它，连接失败而不是空组（同 Loon，审核第 1 轮 F06 的理由）；
      Quantumult X 没有藏组的写法：hidden 只是标记，不写出来，组都看得到；
      available 设不了检查间隔（官方：被用到、当前结果不可用时才测），interval_s 不写出来。"""
    holder = {g.region: g.placeholder for g in groups if g.role == "home_region_manual"}
    out: List[GroupSpec] = []
    for g in with_tier_pools(hm, groups):
        if g.tiered:
            if len(g.tiered) != 1 or g.members or not g.placeholder:
                raise ValueError(f"Quantumult X 家宽版：{g.name} 应该正好一条筛选、一个占位节点，没有别的成员")
            if g.role in ("home_region_manual", "home_manual"):
                what = ("这个地区的全部节点（含名字说不清落地的）" if g.role == "home_region_manual"
                        else "家宽组的手动层：这个地区名字带家宽、蜂窝、星链的节点")
                g = dataclasses.replace(g, comment=(
                    f"{what}，在这里点一个就是固定它；不分档（一行只能写一个筛选）。筛选前面写明了本地区的占位节点（连不上）："
                    "写明的成员和筛选谁排在前面、没点过时用哪个，没在 App 上看过；请点一个真节点"))
            else:
                # 审核第 5 轮 E01：这一档没有节点时会不会只剩占位，没验证
                g = dataclasses.replace(g, comment=g.comment.replace(
                    "最前面是占位，这一档没有节点时组里只剩它",
                    "筛选前面写明了占位；这一档没有节点时是只剩占位、还是像旧教程说的走直连，没在 App 上验证（见文件头）"))
        elif g.kind == "fallback":
            if g.placeholder or g.region not in holder:
                raise ValueError(f"Quantumult X 家宽版：{g.name} 没想到的写法")
            g = dataclasses.replace(g, members=list(g.members) + [holder[g.region]], comment=(
                g.comment.replace("，恢复后换回", "，恢复后什么时候换回见文件头")
                # 审核第 5 轮 E01：Quantumult X 上“不直连”是设计，没验证
                .replace("全挂了连不上，不跨地区、不直连", "按设计全挂了连不上、不跨地区（Quantumult X 上会不会直连没验证，见文件头）")
                .replace("全挂了连不上，不直连", "按设计全挂了连不上（Quantumult X 上会不会直连没验证，见文件头）")
                + "；最后是占位（连不上）：组里的组不起作用时还剩它；组里的组自己变成直连时它挡不住（见文件头）"))
        out.append(g)
    return out


def for_mihomo(hm: Model, groups: List[GroupSpec]) -> List[GroupSpec]:
    """FlClash（mihomo）用（总框架第五节 3）。组照 build_groups 的，几处不同：
      按名字筛节点的组都写 empty-fallback: REJECT，筛空了是“拒绝”，不是直连（和简易版一样）；
      手动层的占位节点（审核第 1 轮 F01，2026-12-14 起放）写成组自己的成员，筛选里另有一条只选中它的名字；
      几条筛选用反引号连成一条：mihomo 按筛选的先后排节点（v1.19.31 adapter/outboundgroup/groupbase.go 的 GetProxies），
        手动层就按 普通 → 家宽 → 蜂窝 → 星链（名字只指向这个地区的）→ 占位 → 名字说不清落地的 排（没点过时用排第一的，和 Loon 一样）；
        地区组、家宽组写明的成员（手动层）排在最前、不过筛选（同一处：组自己写的 proxies 不经 filter）；
      跨地区轮换：每个地区组后面直接排上这个地区的各档节点（名字只指向这个地区的）。只套地区组时，手选的节点刚挂、
        地区组还没换好，外层会以为整个地区挂了、先跳到下一个地区几秒到一个检查间隔（官方内核实测：只套地区组时三种组合
        8 回里分别 5、5、8 回观察到；第一个地区这样排以后三种组合各 8 回都没有观察到，只测了拒绝连接、不回话两种故障，
        是改善的证据、不是证明不会发生，handoff/notes/r23_design/进度.md）。
        2026-12-14 起只在第一个地区这样排；第二个地区起正在用的节点挂了可能先跳到再下一个地区（H2，审核第 4 轮 D01、第 5 轮 E03），
        2026-12-16 使用者定“按 GPT 的来”，改用审核第 5 轮 5.1 的 A′：每个地区都这样排（轮换的筛选 = 链里各地区的各档筛选按地区的先后连起来，
        每条主链用一个 YAML 锚点）；不轮香港的 6 条沿用同起点主链的筛选（别名引用），写明的成员里没有香港组，
        再用一条排除筛选（exclude-filter，香港的严筛选）去掉香港的节点——mihomo 先按筛选重排、再排除（v1.19.31 GetProxies），
        排除不打乱其余的先后。前提：各地区的严筛选互不重叠，排除筛选选不中写明的成员（下面检查）；
      最后加一个藏起来的“境外DNS”（同简易版：六个地区严筛选的并集，自动测速；只给境外 DNS 和规则数据的下载用），检查间隔和别的自动组一样（source/home.yaml）。"""
    from .groups import FOREIGN_DNS_LABEL
    n = Names(hm)
    by = {g.name: g for g in groups}
    strict = hm.node_regexes_strict()
    out: List[GroupSpec] = []
    for g in groups:
        if g.role in ("home_region_manual", "home_manual"):
            # 审核第 1 轮 F01（2026-12-14）：占位节点写成组自己的成员（proxies），筛选里加一条只选中它名字的，
            # 排在严筛选和说不清落地的那条中间——mihomo 按筛选的先后把全部成员（组自己写的也算）整体重排，占位就排在这个位置
            #（下面的检查和 verify 都核对）。没点过时用排第一的：严的一个都没有时排第一的是占位（连不上），不是说不清落地的节点
            ph = NodeFilter(label=f"ph-{g.region}-holder", regex="^" + lit(g.placeholder) + "$")
            out.append(dataclasses.replace(g, members=[g.placeholder], tiered=list(g.tiered) + [ph] + list(g.after_placeholder),
                                           placeholder="", after_placeholder=[]))
        elif g.placeholder or g.after_placeholder:
            raise ValueError(f"{g.name}：只有手动层该有占位节点")
        elif g.role in ("home_chain", "home_chain_no_hk"):
            pools = [by[x] for x in g.members]
            if g.tiered or g.exclude or any(p.role != "home_pool" or not p.tiered for p in pools):
                raise ValueError(f"{g.name}：成员应都是地区组、本身不带筛选")
            exclude = None
            src = pools
            note = "每个地区组后面直接排着这个地区的各档节点（名字只指向这个地区的）"
            if g.role == "home_chain_no_hk":
                # 审核第 5 轮 5.1 A′：筛选沿用同起点的主链（含香港的各档，文件里是别名引用），写明的成员不含香港组，再排除香港
                hk = hm.home["no_hk_region"]
                main = [c for c in groups if c.role == "home_chain" and c.region == g.region]
                src = [by[x] for x in main[0].members] if len(main) == 1 else []
                if not src or [p.name for p in src if p.region != hk] != list(g.members):
                    raise ValueError(f"{g.name}：去掉{n.region_name[hk]}以后应和同起点的轮换一样")
                exclude = NodeFilter(label=f"no-{hk}", regex=strict[hk])
                note += f"；筛选和“{main[0].name}”相同，再排除名字只指向{n.region_name[hk]}的节点"
            out.append(dataclasses.replace(g, tiered=[f for p in src for f in p.tiered], exclude=exclude, comment=(
                g.comment + "；" + note + "：某个地区里正在用的节点刚挂时，不必等地区组换好，先用同地区排着的节点"
                "（审核第 5 轮 A′，2026-12-16；按源码推断，两个内核的实验见 handoff/notes/r23_design/进度.md）")))
        else:
            out.append(g)
    out.append(GroupSpec(
        name=hm.simple["foreign_dns_group"], kind="url-test", role="foreign_dns", hidden=True,
        nodes=NodeFilter(label=FOREIGN_DNS_LABEL, regex=None, any_of=tuple(strict[r["id"]] for r in hm.regions)),
        interval_s=hm.home["health_check_interval_s"], max_failed_times=hm.hc["max_failed_times"],
        comment="内部用：只给境外 DNS 和规则数据的下载用，不管网页和 App 的连接走哪里。在六个地区里名字只指向一个地区的节点"
                "（不含其他地区）中自动测速"))
    # mihomo 按筛选的先后把全部成员（组自己写的也算）整体重排一次，哪条都不匹配的按原来的先后排到最后（同上 GetProxies；
    # 组自己写了成员时就有两个以上的来源，一定会重排）：写明的第一个成员（地区组、家宽组的手动层）要被这个组的第一条筛选选中，
    # 才仍排在最前；手动层写明的是占位节点：要被“只选中它名字的”那条筛选最先选中（排在严筛选后面、说不清落地的前面）；
    # 轮换（A′）：每个地区组要被它自己地区的第一档（普通档）最先选中，才排在这个地区的各档节点前面、上一个地区的节点后面；
    # 排除筛选（不轮香港的 6 条）选不中任何写明的成员
    for g in out:
        if g.members and g.tiered:
            rx = [re.compile(f.final_regex()) for f in g.tiered]
            if g.role in ("home_chain", "home_chain_no_hk"):
                wants = [next((i for i, f in enumerate(g.tiered) if f.label == by[x].tiered[0].label), None) for x in g.members]
                if None in wants or wants != sorted(wants):
                    raise ValueError(f"mihomo 家宽版：{g.name} 的筛选和写明的地区组对不上（{wants}）")
            else:
                wants = [next((i for i, f in enumerate(g.tiered) if f.label.startswith("ph-")), 0)] + [None] * (len(g.members) - 1)
            for x, want in zip(g.members, wants):
                first = next((i for i, r in enumerate(rx) if r.search(x)), None)
                if first != want:
                    raise ValueError(f"mihomo 家宽版：{g.name} 写明的成员 {x} 最先被第 {first} 条筛选选中，"
                                     f"应是第 {want} 条：重排以后不在该在的位置")
        if g.exclude is not None:
            ex = re.compile(g.exclude.final_regex())
            hit = [x for x in g.members if ex.search(x)]
            if hit or g.role != "home_chain_no_hk":
                raise ValueError(f"mihomo 家宽版：{g.name} 的排除筛选只该在不轮香港的轮换上、选不中写明的成员（{hit}）")
    check_filters(out)
    return out
