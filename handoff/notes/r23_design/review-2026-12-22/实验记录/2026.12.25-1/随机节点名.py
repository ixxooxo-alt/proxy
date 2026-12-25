#!/usr/bin/env python3
"""Loon 按编号混着排：拿随机编的节点名，直接比写进 dist/ 的筛选（不引用生成器）。

    python3 -I 随机节点名.py <工程目录> [种子] [编几个名字]

查两件事，家宽版、简易版各六个地区：
  1. 以前那一条筛选收的节点，现在的 01–20 和“其余的”里正好有一条收它（不漏、不重复）；
  2. 以前不收的，现在一条都不收。
以前那一条：家宽版是自动换的组还在用的 F-XX-NORMAL，简易版是完整版还在用的 F-XX。
"""
import os
import random
import re
import sys

ROOT, SEED, COUNT = sys.argv[1], int((sys.argv + ["1"])[2]), int((sys.argv + ["1", "50000"])[3])
REGIONS = ("HK", "TW", "JP", "SG", "KR", "US")
WORDS = ("香港 HK HongKong Hong\x20Kong 台湾 台灣 臺灣 TW Taiwan 台北 日本 JP Japan 东京 大阪 新加坡 狮城 SG Singapore 韩国 韓國 KR Korea 首尔 "
         "美国 美國 US USA 洛杉矶 圣何塞 德国 DE 英国 UK 印度 澳门 加拿大 剩余流量 官网").replace("Hong\x20Kong", "HONG_KONG").split()
WORDS = [w.replace("_", " ") for w in WORDS]
FLAGS = ["", "", "🇭🇰", "🇹🇼", "🇨🇳", "🇯🇵", "🇸🇬", "🇰🇷", "🇺🇸", "🇩🇪", "🇬🇧", "🏳️", "⭐"]
SEPS = ["", " ", " ", "-", "_", "|", " | ", "·", "  "]
NUMS = ["", "1", "01", "001", "02", "2", "7", "09", "10", "11", "19", "20", "21", "35", "101", "0", "00", "1.5x", "2x", "3倍", "A1", "①", "0101", "1-1", "12 3"]
TAILS = ["", "", "", " [0.3X]", "丨1x TW", "丨2x US", "[2x]", " (1.5x)", " 家宽", " 住宅", "家宽", " 蜂窝", " 星链", " IEPL", " 专线", " 中转", " → 日本", "->东京",
         " 解锁美国", " | Netflix HK", " 02", " 5G", " via JP"]
SUFFIXES = ["", "·主", "·备", "·A", "·B2", "·云 1"]


def filters(name):
    with open(os.path.join(ROOT, "dist", "loon", name), encoding="utf-8") as f:
        return {m.group(1): re.compile(m.group(2)) for m in re.finditer(r'^(F-[A-Z0-9-]+) = NameRegex, ?FilterKey = "(.*)"$', f.read(), re.M)}


def names(rnd):
    pick, out = rnd.choice, {}
    while len(out) < COUNT:
        word = pick(WORDS) + (pick(WORDS) if rnd.random() < .06 else "")
        out[pick(FLAGS) + pick(SEPS) + word + pick(SEPS) + pick(NUMS) + pick(TAILS) + (pick(TAILS) if rnd.random() < .3 else "") + pick(SUFFIXES)] = 1
    return list(out)


home, simple, full = (filters(n) for n in ("loon-jiakuan.conf", "loon-simple.conf", "loon.conf"))
sample, wrong = names(random.Random(SEED)), 0
print(f"种子 {SEED}，随机编的节点名 {len(sample)} 个；家宽版筛选 {len(home)} 条，简易版 {len(simple)} 条")
for edition, new, old, suffix in (("家宽版", home, home, "-NORMAL"), ("简易版", simple, full, "")):
    for r in REGIONS:
        before = old[f"F-{r}{suffix}"]
        numbered = [new[f"F-{r}-{n:02d}"] for n in range(1, 21)]
        rest = new[f"F-{r}-REST"]
        in_group = by_number = 0
        for x in sample:
            was = bool(before.search(x))
            hits = sum(bool(p.search(x)) for p in numbered)
            total = hits + bool(rest.search(x))
            in_group += was
            by_number += hits
            if total != was:
                wrong += 1
                if wrong <= 20:
                    print("不对", edition, r, repr(x), "以前收" if was else "以前不收", "现在几条收它：", total)
        print(f"{edition} {r}：以前收 {in_group} 个，现在按编号收 {by_number} 个，其余 {in_group - by_number} 个")
print("不对的", wrong, "处")
sys.exit(1 if wrong else 0)
