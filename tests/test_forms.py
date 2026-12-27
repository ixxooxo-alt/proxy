"""Loon、圈叉、Stash 的简易版、家宽版：每一种写法都要有出处——真机上见过，或者有官方的例子（tests/data/forms.yaml）。

来由：圈叉家宽版 2026-12-15 起把官方分开写的两种（available 只写成员、available 只写筛选）合在了一行，没有例子，只标了“要真机验证”。
别的测试查的是配置和我们自己的理解一不一致，一直通过；2026-12-27 第一次上手机，整份导不进去。
“写法”= 哪一段、哪个类型、用了哪几个参数，不管名字和值。多出一种、少了一种都不通过。FlClash 有官方内核可以跑，不在这里。"""
import collections
import os
import re
import unittest

import yaml

import helpers
from helpers import outputs

PARAM = re.compile(r"([A-Za-z-]+)\s*=")


def rows(text):
    """（段, 行）：去掉注释和空行"""
    section = ""
    for line in map(str.strip, text.split("\n")):
        if re.fullmatch(r"\[.+\]", line):
            section = line
        elif line and line[0] not in "#;":
            yield section, line


def params(parts, values=()):
    """用了哪几个参数；values 里的连值一起写"""
    return " + ".join(re.sub(r"\s*=\s*", "=", x) if PARAM.match(x)[1] in values else PARAM.match(x)[1] for x in parts if PARAM.match(x))


def qx(section, line):
    parts = [x.strip() for x in line.split(",")]
    if section == "[policy]":
        kind = parts[0].split("=")[0]
        return kind + "= " + ("成员 + " if any(not PARAM.match(x) for x in parts[1:]) else "") + params(parts[1:])
    if section in ("[server_remote]", "[filter_remote]", "[task_local]"):
        return ("每几分钟一次 + " if line[0] == "*" else "") + "地址 + " + params(parts[1:], ("opt-parser", "enabled"))
    if section == "[server_local]":
        return params(parts)
    if section == "[filter_local]":
        return " + ".join([parts[0]] + parts[3:])
    if section == "[dns]" and "=" in line:
        key, value = (x.strip() for x in line.split("=", 1))
        return key + "=" + re.sub(r"^/(\*\.)?[^/]+/", r"/\1域名/", re.sub(r"https://.*|[\d.]+$", "地址", value))
    return line.split("=")[0].strip()


def loon(section, line):
    parts = [x.strip() for x in line.split(",")]
    if section in ("[Proxy Group]", "[Remote Filter]"):
        return re.split(r"\s*=\s*", parts[0], maxsplit=1)[1] + (" + 成员 + " if section == "[Proxy Group]" else " + ") + params(parts[1:])
    if section == "[Rule]":
        return " + ".join([parts[0]] + parts[3:])
    if section in ("[Remote Proxy]", "[Remote Rule]", "[Plugin]"):
        return "地址 + " + params(parts[1:])
    if section == "[Host]":
        return re.sub(r"^(\*\.)?\S+", r"\1域名", line)
    if section == "[Proxy]":
        return re.split(r"\s*=\s*", parts[0], maxsplit=1)[1] + f" + {len(parts) - 1} 项"
    return line.split("=")[0].strip()


def stash(text):
    conf = yaml.safe_load(text)
    for key, value in conf.items():
        if key == "rules":
            yield from ("rules " + " + ".join([r.split(",")[0]] + r.split(",")[3:]) for r in value)
        elif key in ("proxies", "proxy-groups"):
            yield from (f"{key} {x['type']}：" + " + ".join(sorted(set(x) - {"name", "type"})) for x in value)
        elif key.endswith("-providers") or key == "arguments":
            yield from (f"{key}：" + " + ".join(sorted(x)) for x in value.values())
        elif isinstance(value, dict):
            yield from (f"{key}.{k}" + ("：" + " + ".join(sorted(v[0])) if isinstance(v, list) and isinstance(v[0], dict) else "") for k, v in value.items())
        else:
            yield key


def used(app, text):
    return set(stash(text)) if app == "Stash" else {f"{s} {(loon if app == 'Loon' else qx)(s, x)}" for s, x in rows(text)}


FILES = {
    "Loon": [f"loon/loon-{x}.conf" for x in ("simple", "jiakuan")],
    "圈叉": [f"quantumultx/quantumultx-{x}.conf" for x in ("simple", "jiakuan")],
    "Stash": [f"stash/stash-{x}.stoverride" for x in ("simple", "simple-2", "jiakuan", "jiakuan-2")],
}


class Forms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(helpers.ROOT, "tests", "data", "forms.yaml"), encoding="utf-8") as f:
            cls.sources = yaml.safe_load(f)

    def test_every_form_has_a_source(self):
        self.assertEqual(set(self.sources), set(FILES))
        for app, files in FILES.items():
            known = collections.Counter(x for forms in self.sources[app].values() for x in forms)
            now = set().union(*(used(app, outputs()[rel]) for rel in files))
            self.assertEqual(sorted(now - set(known)), [],
                             f"{app}：这几种写法没有出处。先找官方例子；没有的，先拿几行单独上真机试过，再登记到 tests/data/forms.yaml")
            self.assertEqual(sorted(set(known) - now), [], f"{app}：登记了，配置里已经不用的")
            self.assertEqual([x for x, n in known.items() if n > 1], [], f"{app}：登记了两遍的")
            self.assertEqual([x for x in self.sources[app] if not re.match("真机|官方", x)], [], f"{app}：出处要写真机或者官方")

    def test_it_would_have_caught_the_failed_import(self):
        """2026-12-27 圈叉报错的那一行（长筛选略）；以及同一行里官方有例子的两种写法不会混为一谈。"""
        bad = qx("[policy]", "available=香港·普通档, 香港·无可用节点, server-tag-regex=香港")
        self.assertEqual(bad, "available= 成员 + server-tag-regex")
        self.assertNotIn("[policy] " + bad, {x for forms in self.sources["圈叉"].values() for x in forms})
        self.assertEqual(len({bad, qx("[policy]", "available=香港, 香港 01, 香港 02"), qx("[policy]", "available=香港, server-tag-regex=香港")}), 3)


if __name__ == "__main__":
    unittest.main()
