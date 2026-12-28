"""Quantumult X 产物（iPhone / iPad / Mac 共用）。
语法依据：官方 sample.conf（https://github.com/crossutility/Quantumult-X/blob/master/sample.conf）。
策略：static（手选）/ available（第一个可用）/ url-latency-benchmark（测速）/ dest-hash（按目标散列，作负载均衡）。
节点筛选：server-tag-regex。sample.conf 的注释写它“only work for static, available and round-robin type of polices”，
同一文件的示例又把它写在 dest-hash 和 url-latency-benchmark 上（2026-10-02 读取）；所以“X·自动”“X·负载均衡”
是否按正则取节点，要在设备上确认（docs/06）。地区正则由 source/regions.yaml 的词表拼出，见 generator/regions.py。
分流优先级：本地 filter_local > 远程 filter_remote（不使用 inserted-resource）；域名类先于 IP 类。

严格版（build 的 strict=True，另存为 quantumultx-strict.conf；设定在 source/strict.yaml，说明见 generator/strict.py）与标准版的差别：
  1. [filter_remote] 在广告集合之后多两项：国内域名清单（交给“国内直连”）、域名兜底（一条 HOST-KEYWORD,. ，交给“国外默认”，排在最后）。
     兜底的写法出自官方 sample.conf：“You can add below host-keyword rule to skip the DNS query for all the non-matched hosts.
     Pure IP requests won't be matched by the host related rules.” 官方把它写在 filter_local 里；这里放在远程规则的最后，
     因为官方仓库的问题单 #251（用户报告）说它放在本地时全部远程规则不再触发——广告集合和国内清单都是远程的。
     代价：这个远程文件没有加载成功时，兜底不存在，行为回到标准版（验收步骤见 docs/09）。
  2. 本地规则与标准版相同（按 IP 判断的规则全部保留，原本就是 IP 的连接照旧按它们走）。
家宽版（quantumultx-jiakuan.conf；generator/home.py 的 for_qx）：规则、DNS 与简易版相同，只有 [policy] 和 [task_local] 不同。
策略组只用 static；节点挂了由 [task_local] 里定时跑的小脚本在同一个组里换（switch_script、qx_switch.js；2026-12-27 起，以前用 available）。
占位节点（[server_local]，连不上）：家宽版 2026-12-15 起、简易版 2026-12-22 起都有，完整版没有。按名字筛节点的组写明一个本地区的占位，
筛选也收它（home.keep_placeholder：官方没写混写时认哪一样，只认其中一样时组里也有占位）：这个地区一个节点都没有时组里还剩它、连接失败，
不是空组（空组走直连：官方频道 1.0.10 的教程）。2026-12-27 iPhone（App Store 版）上，简易版一个节点都没有时网页打不开、没有直连。
要真实地址的名单（dns_exclusion_list）的固定直连规则，2026-10-07（待决事项第 15 项）起两版都写，不再是严格版独有的
（以前这里写着严格版另外补上，2026-11-18 第二份全项目复核 C8 指出已经过时）。"""
from __future__ import annotations

import json
import os
from typing import List

from . import backup
from . import home as home_mod
from . import strict as strict_mod
from .emit_flclash import js_regex
from .groups import NodeFilter, build_groups, simple_header
from .model import Model, Plan
from .regions import lit
from .util import Rule, check_regex_line_safe

MODES = ["manual_first", "manual", "auto", "failover", "balance"]
SUB_PLACEHOLDER = "https://REPLACE-ME.invalid/请替换为你的订阅链接"
BACKUP_PLACEHOLDER = "https://REPLACE-ME.invalid/请替换为备用机场的订阅链接"
KIND_MAP = {"select": "static", "url-test": "url-latency-benchmark", "fallback": "available", "load-balance": "dest-hash"}
# 手机有没有网（国内的）：App 自己用来判断的，和自动换节点的小脚本先试的，是同一个
ONLINE_URL = "http://connectivitycheck.platform.hicloud.com/generate_204"
SWITCH_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qx_switch.js")


def _pol(name: str) -> str:
    return {"DIRECT": "direct", "REJECT": "reject"}.get(name, name)


def rule_line(r: Rule) -> str:
    t = _pol(r.target)
    return {
        "domain": f"host, {r.value}, {t}",
        "suffix": f"host-suffix, {r.value}, {t}",
        "keyword": f"host-keyword, {r.value}, {t}",
        "ip4": f"ip-cidr, {r.value}, {t}",
        "ip6": f"ip6-cidr, {r.value}, {t}",
    }[r.kind]


def subscriptions(urls: List[str] | None) -> List[str]:
    """[server_remote]，简易版、家宽版：第一条是主机场，后面的是备用机场（2026-12-27 起写好，以前要使用者自己加这一条和 [general] 里的解析器）。
    备用机场的经过解析器（generator/backup.py），节点名后面加上这一条的标签。主机场的不经过它：解析器在 GitHub 上，刚导入、还没有节点时
    下载不到，主机场要是也靠它，就一个节点都进不来了。没给链接时备用那条是停用的，只有一个机场的不用管它。"""
    rows = [(u, "主机场" if i == 0 else f"备用{i if i > 1 else ''}", i > 0, bool(urls) or i == 0)
            for i, u in enumerate(urls or [SUB_PLACEHOLDER, BACKUP_PLACEHOLDER])]
    return ["# 主机场：换成你的订阅链接。只有一个机场的，“备用”那条不用管。",
            "# 备用机场：填上链接，把它打开。节点名后面会加上“·”和这一条的标签；标签可以改，别带地区名、“家宽”这类字（节点按名字分组）。",
            *(f"{u}, tag={tag}, update-interval=86400, opt-parser={str(parse).lower()}, enabled={str(on).lower()}" for u, tag, parse, on in rows)]


def _regex(nf: NodeFilter, simple: bool = False, holder: str = "") -> str:
    """写进 server-tag-regex 的正则。simple（简易版，2026-12-22）：开头另加“不收占位节点的名字”，同 Loon 简易版
    （emit_loon._filter_regex）：官方没写 server-tag-regex 挑不挑 [server_local] 里的节点，不排除的话占位可能混进“国外默认”；
    再单独收 holder（这个组自己写明的那个占位；“国外默认”没有）。固定节点那一条是“名称完全相同”，只另外收 holder。
    家宽版的筛选在 home.for_qx 里就写好了。"""
    rx = nf.final_regex()
    if simple and nf.pinned:
        rx = f"^(?:{lit(nf.pinned)}|{lit(holder)})$"
    elif simple:
        rx = home_mod.with_condition(rx, home_mod.NO_PLACEHOLDER)
        if holder:
            rx = home_mod.keep_placeholder(rx, holder)
    check_regex_line_safe(rx)
    return rx


def build(m: Model, plan: Plan, sub_urls: List[str] | None = None, strict: bool = False, simple: bool = False,
          home: bool = False) -> str:
    """simple：简易版（docs/10，2026-10-21）。和完整版只差 [policy]（没有自动类的策略）、[server_local] 里的占位节点（2026-12-22 起）
    和几行说明。home：家宽版（2026-12-15，generator/home.py 的 for_qx）。m、plan 要用 home.derived() 得到的；规则、DNS、占位节点
    与简易版相同，只差 [policy]、[task_local] 和几行说明。家宽版只出标准版（没有严格版）。"""
    if home and (simple or strict):
        raise ValueError("家宽版只出标准版，不和 simple / strict 一起用")
    p = m.project
    hc = m.hc
    dns = m.dns
    if home:
        base = build_groups(m, MODES, "home")
        groups = home_mod.for_qx(m, base)
    else:
        groups = build_groups(m, MODES, "simple" if simple else "full")
    L: List[str] = []
    L.append("# 由统一源生成，请勿手工修改；改动请在 source/ 中进行后重新生成。")
    L.append(f"# 统一源版本 {p['project']['source_version']}；目标：{p['targets']['quantumultx']['core']}")
    L.append("# 适用：iPhone / iPad / Mac 共用同一份配置（平台验收分别记录）")
    if simple:
        L += simple_header(m, "quantumultx-strict.conf" if strict else "quantumultx.conf")
    if home:
        L += home_mod.header(m, "quantumultx-simple.conf", "qx")
    if strict:
        L.append("# 这是【严格版】：没有命中任何域名规则的连接，不为判断规则在本机解析域名，直接交给“国外默认”；国内网站靠 [filter_remote] 里的国内域名清单认出来。")
        L.append("# 清单里没有的国内网站会走代理（可能变慢，个别网站可能限制境外访问；没有实测）；遇到了可以在 App 里切回标准版 "
                 + ("quantumultx-simple.conf" if simple else "quantumultx.conf") + "。")
        L.append("# 这一份依赖 [filter_remote] 最后那条“域名兜底”加载成功，Quantumult X 的规则先后也没有完整的官方说明：导入后请按 docs/09 的严格版一节验收。")
        L.append(f"# 国内域名清单和域名兜底都在 {m.strict['publish_base']} 下：文件还没有发布、改了名、或者仓库改成私有时加载会失败——"
                 "国内清单失败，国内网站改走代理；域名兜底失败，回到标准版的行为（没命中的域名又在本机解析），App 不会有任何提示。")
    if not sub_urls:
        L.append("# ⚠ 使用前必须把 [server_remote] 的订阅链接换成你自己的（当前是占位符，不可直接使用）。")
    L.append("# 证书：本配置不含任何 MITM 证书或密码。")
    L.append("")

    excl = ["*.cmpassport.com", "*.jegotrip.com.cn", "*.icitymobile.mobi", "id6.me"]
    for x in dns["real_ip"]:
        v = ("*." + x["suffix"]) if "suffix" in x else x["domain"]
        if v not in excl:
            excl.append(v)
    L += [
        "[general]",
        f"server_check_url={hc['url_http']}",
        f"server_check_timeout={min(hc['timeout_ms'], 5000)}",
        f"network_check_url={ONLINE_URL}",
        "dns_exclusion_list=" + ", ".join(excl),
        "excluded_routes=192.168.0.0/16, 172.16.0.0/12, 100.64.0.0/10, 10.0.0.0/8",
        "fallback_udp_policy=reject",
        *([f"resource_parser_url={backup.parser_url(m)}"] if home or simple else []),   # 只给备用机场用，见 subscriptions
        "",
        "[dns]",
        # 2026-12-22（问题清单 A3）：Quantumult X 的订阅只有节点，没有 DNS；机场的节点域名要问机场自己的 DNS 才查得对时，
        # 只能写在主配置这里。写法照官方 sample.conf 的 alias、按域名指定的 doh-server。内容是各人机场的，不能写进公开产物。
        # 2026-12-27 iPhone 真机（docs/08 第 44 轮）：主机场的节点全都只有上传、没有下载，加上 doh-server 那一行、重开圈叉就通了。
        # 不写成对所有域名生效的：国内网站也会拿去问机场
        "# 机场自己的 DNS 写在这里。机场的节点都打不开网页、用机场自己给的配置却可以，多半是节点的域名要问机场的 DNS 才查得对。",
        "# 从机场给圈叉的配置里抄：它的 [dns] 里除了 223.5.5.5、119.29.29.29 这类公共的，剩下的 doh-server 就是机场自己的。",
        "# 照下面的写法加进来（去掉行首的 #），一个地址写一行；保存以后关掉圈叉再打开。节点的域名在“DNS 缓存”里看得到。",
        "# doh-server = /*.节点域名的后缀/机场的 DoH 地址",
        "# 机场的配置给节点的域名写了别名（hosts、alias）的，再加一行，上面那行就写别名的后缀：",
        "# alias = /节点的域名/机场给它的别名",
        "# 只写在自己的设备上，不要上传、不要发给别人。导入新版会冲掉这几行，先抄在备忘录里。",
    ]
    if not dns["ipv6_answers"]:
        L.append("no-ipv6")
    for s in dns["domestic_plain"]:
        L.append(f"server={s}")
    L.append("doh-server=" + ", ".join(dns["domestic_doh"]))
    for sfx in m.project["lan"]["domain_suffix"]:          # 与其他三端同一份局域网后缀
        L.append(f"server=/*.{sfx}/system")

    L += ["", "[policy]",
          "# server-tag-regex：按节点名称分地区的正则，由 source/regions.yaml 的词表拼出，不手写。"]
    if home:
        L += ["# 都是 static（手选）：点哪个用哪个。七个地区组放这个地区的全部节点（含名字说不清落地的），X家宽 只放名字里带家宽、住宅、",
              f"# 蜂窝、星链的，PayPal 同美国家宽。挂了由 [task_local] 的“{home_mod.QX_SWITCH_TAG}”在同一个组里换（PayPal 不换），",
              "# 名字说不清落地的节点它不用，只有你自己点了才用。",
              "# “国外默认”写明七个地区组，再用一条筛选接全部节点（去掉提示行，不收占位），同简易版：直接点单个节点就固定用它。",
              "# 按名字筛节点的组在筛选前面写明本地区的占位节点（[server_local]，连不上），筛选也收它（别的地区的不收）：这个地区",
              "# 一个节点都没有时组里还剩它，不是空组。写两遍是因为官方没写写明的成员和筛选混写时认哪一样；列表里可能看到同一个占位两次。"]
    elif simple:
        L += ["# 每个地区一条（按名字归到这个地区的全部节点，含名字说不清落地的）；“国外默认”另用一条全部节点（去掉提示行）。",
              "# 简易版只有 static（手选）：点哪个用哪个，挂了不会自动换。",
              "# 每个地区组在筛选前面写明了本地区的占位节点（[server_local]，连不上），筛选也收它（“国外默认”的不收）：这个地区",
              "# 一个节点都没有时组里还剩它，不是空组（空组走直连：官方频道 1.0.10 的教程）。写两遍是因为官方没写写明的成员和筛选",
              "# 混写时认哪一样；列表里可能看到同一个占位两次。2026-12-27 在 iPhone（App Store 版）上：导得进去，各地区只有自己的节点，",
              "# 一个节点都没有时网页打不开、没有直连。",
              "# 没点过时用的可能就是这个占位，打不开网页：导入以后，用得到的地区组里都要点一个真节点（不要点占位）。"]
    else:
        L += ["# 每个地区两条：“手动”用宽的（按名字归到这个地区的全部节点，含名字说不清落地的）；",
              "# “自动 / 故障转移 / 负载均衡”用严的（只收名字只指向这个地区的节点）。"]
    L += ["# 名称只是初筛，不证明实际出口；想看每个节点进了哪个组、为什么，在电脑上运行 tools/check_node_names.py"
          + (" --home。" if home else "。"),
          "# 每行末尾的 img-url 是策略组图标的地址（图片在图标仓库里，只影响显示，不影响分流；见 source/icons.yaml）。"]
    for g in groups:
        kind = KIND_MAP[g.kind]
        if home and g.comment:
            L.append(f"# {g.name}：{g.comment}")
        # 写明的成员在前，节点筛选在后（官方示例的参数都写在名字后面）：简易版、家宽版的“国外默认”是七个地区 + 一条筛选，
        # 地区组、家宽组、PayPal 固定入口是占位节点 + 一条筛选；完整版二选一
        parts = [_pol(x) for x in g.members]
        if (home or simple) and g.placeholder:
            parts.append(g.placeholder)
        if g.nodes is not None:
            parts.append(f"server-tag-regex={_regex(g.nodes, simple, g.placeholder)}")
        body = ", ".join(parts)
        line = f"{kind}={g.name}, {body}"
        if kind == "url-latency-benchmark":
            line += f", check-interval={hc['interval_s']}, alive-checking=false, tolerance={hc['tolerance_ms']}"
        icon = m.icon_url(g.name)
        if icon:
            line += f", img-url={icon}"           # 图标只影响显示；地址已做百分号编码，不含逗号和空格
        L.append(line)

    L += ["", "[server_remote]"]
    if home or simple:
        L += subscriptions(sub_urls)
    else:
        for i, u in enumerate(sub_urls or [SUB_PLACEHOLDER], 1):
            L.append(f"{u}, tag=订阅{i}, update-interval=86400, opt-parser=true, enabled=true")

    L += ["", "[filter_remote]",
          "# 3c 广告集合。远程分流优先级低于本地分流，位于产品根域下的广告主机需要本地前置拦截（见 filter_local 3b）"]
    for x in m.adblock["remote_lists"]["quantumultx"]:
        L.append(f"{x['url']}, tag={x['tag']}, force-policy=广告拦截, update-interval=86400, opt-parser=false, enabled=true")
    if strict:
        L.append("# 6 国内域名清单（严格版）：排在广告集合之后；本地的产品规则仍然优先于它")
        for x in m.strict["domestic_lists"]["quantumultx"]:
            url = x["url"] if "url" in x else strict_mod.own_url(m, x["own"])
            L.append(f"{url}, tag={x['tag']}, force-policy=国内直连, update-interval=86400, opt-parser=false, enabled=true")
        fb = m.strict["qx_fallback"]
        L.append("# 9 域名兜底（严格版）：必须是最后一条。前面都没接住的域名交给“国外默认”，不再为了判断 IP 规则而在本机解析")
        L.append(f"{strict_mod.own_url(m, fb['own'])}, tag={fb['tag']}, force-policy=国外默认, update-interval=86400, "
                 "opt-parser=false, enabled=true")

    L += ["", "[rewrite_remote]", "", "[server_local]"]
    if home or simple:
        # 占位节点（2026-12-13 使用者定的“Loon、Quantumult X 每个组最后放一个连不上的占位节点”；简易版是 2026-12-22 定的“某个地区
        # 一个节点都没有时连不上”，改掉 12-17 的“不改配置”）：写法照官方 sample.conf 的 http 节点，
        # 没有账号密码；连本机 1 号端口，没有程序在听，测试和连接都会失败（多快失败没在 App 上量过；
        # Loon iPhone 第三轮真机经过占位的请求等了约 10–50 秒，docs/08）。不转发 UDP（udp-relay=false）：规则选到它的 UDP
        # 按 [general] 的 fallback_udp_policy=reject 拒绝
        L.append("# 占位节点：连不上（本机 1 号端口），不要点它。某个地区一个节点都没有时组里只剩它，连接失败，不会直连"
                 "（2026-12-27 在 iPhone 上用简易版试过）。")
        names = (home_mod.placeholders(base) if home
                 else [g.placeholder for g in groups if g.role in ("region_simple", "other_region")])
        for ph in names:
            L.append(f"http={home_mod.PLACEHOLDER_SERVER}:{home_mod.PLACEHOLDER_PORT}, fast-open=false, udp-relay=false, tag={ph}")
    L += ["", "[filter_local]"]

    def emit(rules: List[Rule], by_service=True):
        last = None
        for r in rules:
            if by_service and r.service != last:
                L.append(f"# -- {r.service} --")
                last = r.service
            L.append(rule_line(r))

    L.append("# ==== 2 局域网、内网与系统联网检测（固定直连） ====")
    emit(plan.lan_for("quantumultx"))
    L.append("# ==== 2b 要真实地址的名单（[general] 的 dns_exclusion_list）：这些名字先在本机由国内 DNS 解析、再选出口，所以固定直连 ====")
    emit(plan.real_ip_direct_for("quantumultx"), by_service=False)
    L.append("# ==== 3a 广告误杀例外：按业务目标放行 ====")
    emit(plan.exceptions_for("quantumultx"), by_service=False)
    L.append("# ==== 3b 自有广告 / 跟踪拦截 ====")
    emit(plan.ads_local, by_service=False)
    L.append("# ==== 4-5 产品专属、共享依赖与厂商规则（更具体的规则在前） ====")
    emit(plan.product_for("quantumultx"))
    if strict:
        L.append("# ==== 6 国内外域名分类：国内域名清单与域名兜底都在 [filter_remote] 里；域名类规则全部先于下面的 IP 类规则判断 ====")
        L.append("# ==== 7 服务专属 IP：只有原本就是 IP 的连接会走到这里（域名已经被上面的规则或域名兜底接住） ====")
    else:
        L.append("# ==== 6 国内外域名分类：未引入第三方大集合，由自有规则与 GEOIP 兜底覆盖 ====")
        L.append("# ==== 7 服务专属 IP ====")
    emit(plan.service_ip_for("quantumultx"))
    if strict:
        L.append("# ==== 8 国内 IP：同上，只对原本就是 IP 的连接生效 ====")
    else:
        L.append("# ==== 8 国内 IP 兜底 ====")
    L.append("geoip, cn, 国内直连")
    L.append("# ==== 9 其余目标 ====")
    L.append("final, 国外默认")

    L += ["", "[rewrite_local]", "", "[task_local]"]
    if home:
        L += ["# 你点的节点挂了，在同一个组里换成能用的（说明写在小脚本开头）。要“HTTP 请求”页右上角的闹钟（计划任务）点亮才会跑；不想要就把它关掉。",
              f"*/{m.home['health_check_interval_s'] // 60} * * * * {m.strict['publish_base']}{home_mod.QX_SWITCH_REL}, tag={home_mod.QX_SWITCH_TAG}, enabled=true"]
    L += ["", "[http_backend]", "", "[mitm]", ""]
    return "\n".join(L)


def switch_script(hm: Model) -> str:
    """家宽版自动换节点的小脚本。hm 是 home.derived() 得到的模型。圈叉的手选（static）组自己不会换；官方的 sample-configuration-api.js
    写明可以用定时任务测节点、再改手选组的选择，做成自动换的组，常用的公开脚本（KOP-XIAO 的 switch-check-*.js）也是这样做的。
    做事的部分在 qx_switch.js；名字说得清落地的才自动用，和别的端是同一条筛选。"""
    groups = [g for g in home_mod.for_qx(hm, build_groups(hm, MODES, "home")) if g.placeholder]
    sure = {home_mod.Names(hm).region_name[r]: js_regex(hm.short_rx.strict.get(r) or hm.short_rx.loose[r]) for r in hm.home["region_order"]}

    def js(x) -> str:
        return json.dumps(x, ensure_ascii=False)

    with open(SWITCH_JS, encoding="utf-8") as f:
        code = f.read()
    return "\n".join([
        "// 圈叉家宽版自动换节点（quantumultx-jiakuan.conf 的 [task_local] 定时跑它）。",
        f"// 统一源版本 {hm.project['project']['source_version']}；由统一源生成，请勿手工修改。",
        "// 你点的节点挂了：在同一个组里按 " + " → ".join(home_mod.Names(hm).tier_name[t] for t in home_mod.tier_ids(hm))
        + " 换成第一个能用的；你点的恢复了再换回来；整个地区都挂了就不动，还是连不上。",
        "// PayPal 例外：只在你没点过的时候挑好一个，以后挂了也不换，等它恢复或者你自己点别的。",
        "// 只改下面这几个组的选择，只在这个组自己的节点里换：不换地区、不直连。名字说不清落地的节点不用，只有你自己点了才用。",
        "// 用的都是圈叉自己给脚本的功能，看得到节点的名字，看不到服务器和密码；除了试一下手机有没有网，不联系任何人。",
        f"const GROUPS = {js({g.name: g.placeholder.removesuffix(home_mod.PLACEHOLDER_SUFFIX) for g in groups})}; // 组: 它的地区",
        f"const TIERS = {js([t['words'] for t in hm.home['tiers']])}; // 家宽、蜂窝、星链；一个词都没有的是普通",
        f"const ONLINE = {js(ONLINE_URL)};",
        "// 名字只指向这个地区的节点",
        "const SURE = {",
        *(f"  {js(name)}: {js(rx)}," for name, rx in sure.items()),
        "};",
        code])
