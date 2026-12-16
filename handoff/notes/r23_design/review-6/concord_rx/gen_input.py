"""生成 concord_rx 的输入：dist/mihomo 三份 profile 里全部筛选（按反引号拆开、去重），加上 test_regions 的全部样本名和随机加档的名字。
用法（在 tests/ 里运行，要 PyYAML）：python3 ../handoff/notes/r23_design/review-6/concord_rx/gen_input.py <输出 json>"""
import sys, json, random, yaml
sys.path.insert(0, '.')
import test_regions as tr

names = tr.Consistency().all_names()
extra = ["香港 家宽 01", "台湾 蜂窝 02", "日本 星链 01", "美国 IPLC 03", "香港·无可用节点", "剩余流量：10 GB",
         "韩国中转 家宽", "新加坡 家宽 01", "美国 家寬 05", "日本 蜂窩 2", "台湾 星鏈 1"]
rnd = random.Random(20261216)
tiers = ["", " 家宽", " 蜂窝", " 星链", " 家寬"]
base = list(names)
for _ in range(5000):
    extra.append(rnd.choice(base) + rnd.choice(tiers))
names = list(dict.fromkeys(names + extra))
pats, src = [], []
for f in ['../dist/mihomo/mihomo-jiakuan-profile.yaml', '../dist/mihomo/mihomo-simple-profile.yaml', '../dist/mihomo/mihomo-profile.yaml']:
    d = yaml.safe_load(open(f, encoding='utf-8'))
    items = [(g['name'], g) for g in d.get('proxy-groups', [])] + [('provider ' + k, v) for k, v in (d.get('proxy-providers') or {}).items()]
    for name, g in items:
        for k in ('filter', 'exclude-filter'):
            for p in (g[k].split('`') if k in g else []):
                if p not in pats:
                    pats.append(p)
                    src.append(f.split('/')[-1] + ':' + name + ':' + k)
json.dump({"patterns": pats, "names": names, "src": src}, open(sys.argv[1], 'w', encoding='utf-8'), ensure_ascii=False)
print(len(pats), 'patterns', len(names), 'names')
