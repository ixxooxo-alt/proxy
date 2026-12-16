"""对照 concord_rx 的输出和 Python re 的匹配结果。用法：python3 -I compare.py <输入 json> <输出 json>"""
import sys, json, re, collections
inp = json.load(open(sys.argv[1], encoding='utf-8')); out = json.load(open(sys.argv[2], encoding='utf-8'))
pats, names, src = inp['patterns'], inp['names'], inp['src']
print('筛选', len(pats), '条；节点名', len(names), '个')
print('编译方式', dict(collections.Counter(o['kind'] for o in out)))
for o, s in zip(out, src):
    if o['kind'] == 'error':
        print('编译失败', s, o['err'][:300])
diff = []
for p, o, s in zip(pats, out, src):
    if o['kind'] != 'error':
        rx = re.compile(p)
        py = [i for i, n in enumerate(names) if rx.search(n)]
        if py != o['hits']:
            diff.append(s)
print('匹配结果和 Python re 不同的筛选：', len(diff), diff[:10])
print('匹配时出错（按 concord 的写法当作不匹配）：', sum(o['match_errors'] for o in out))
print('编译最慢 %.1f ms，合计 %.1f ms；匹配合计 %.0f ms' % (max(o['compile_ms'] for o in out), sum(o['compile_ms'] for o in out), sum(o['match_ms'] for o in out)))
