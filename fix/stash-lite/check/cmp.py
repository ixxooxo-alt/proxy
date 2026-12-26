import yaml,json,re
E='/home/claude/st/'
names=[]
F={'香港':'🇭🇰','台湾':'🇨🇳','日本':'🇯🇵','新加坡':'🇸🇬','韩国':'🇰🇷','美国':'🇺🇸'}
def add(*x): names.extend(x)
for r,n,h in (('香港',12,15),('台湾',4,11),('日本',7,12),('新加坡',11,12),('韩国',0,3),('美国',9,14)):
    for i in range(1,h+1): add(f"{F[r]} {r} {i:02d}"+(' 家宽' if i>n else '')+(' [0.3X]' if i==1 else ''))
others='菲律宾 01,泰国 01,印度 01,印度 02,印度尼西亚,柬埔寨,孟加拉国,尼泊尔,缅甸,老挝,墨西哥 01,巴西 01,洪都拉斯,智利,法属圭亚那,哥伦比亚,秘鲁,玻利维亚,德国 01,英国 01,法国 01,荷兰,西班牙,爱尔兰,意大利,卢森堡,瑞士,丹麦,挪威,奥地利,亚美尼亚,斯洛文尼亚,克罗地亚,冰岛,比利时,葡萄牙,波兰,立陶宛,爱沙尼亚,拉脱维亚,匈牙利,俄罗斯,乌克兰,摩尔多瓦,罗马尼亚,保加利亚,塞尔维亚,北马其顿,伊拉克,希腊,马耳他,以色列,坦桑尼亚,安哥拉,肯尼亚,南非,格陵兰岛,南极洲,厄瓜多尔 家宽,德国 04 家宽,英国 03 家宽,法国 03 家宽,捷克 家宽,土耳其 家宽,哈萨克 家宽,巴林 家宽,埃塞俄比亚 家宽,澳大利亚 01,新西兰'.split(',')
add(*('🏳 '+x for x in others))
A=len(names)
C={'香港':'HK','台湾':'TW','日本':'JP','新加坡':'SG','韩国':'KR','美国':'US'}
for r,c in C.items():
    for i in range(1,4): add(f"{F[r]} {r} {i:02d}｜1x {c}·备用")
    for i in range(1,5): add(f"{F[r]} {r}家宽 {i:02d}｜2x {c}·备用")
add('🇭🇰 香港游戏｜2x HK·备用')
for x in '澳门家宽 01｜5x MO,柬埔寨｜3x KH,泰国 01｜3x TH,缅甸｜10x MM,老挝｜5x LA,文莱｜5x BN,关岛｜3x GU,菲律宾｜2x PH,印尼-棉兰｜1x ID,捷克｜1x CZ,希腊｜1x GR,荷兰｜1x NL,波兰｜1x PL,俄罗斯｜1x RU,乌克兰｜2x UA,匈牙利｜1x HU,卢森堡｜2x LU,奥地利｜2x AT,意大利｜1x IT,比利时｜1x BE,爱尔兰｜2x IE,立陶宛｜1x LT,西班牙｜1x ES,葡萄牙｜1x PT,安道尔｜3x AD,马耳他｜3x MT,科索沃｜3x XK,保加利亚｜1x BG,克罗地亚｜2x HR,塞浦路斯｜1x CY,拉脱维亚｜1x LV,斯洛伐克｜1x SK,巴西｜1x BR,智利｜2x CL,秘鲁｜3x PE,阿根廷 01｜2x AR,乌拉圭｜3x UY,巴拉圭｜3x PY,巴哈马｜3x BS,法属圭亚那｜3x GF,荷属库拉索｜3x CW,特立尼达和多巴哥｜3x TT,哥伦比亚｜3x CO,厄瓜多尔｜3x EC,危地马拉｜1x GT,马来西亚家宽 01｜1x MY,美属萨摩亚｜3x AS,加拿大 01｜1x CA'.split(','): add('🏳 '+x+'·备用')
real=len(names)
ny=yaml.safe_load(open('/home/claude/r25/tests/node_names.yaml')); extra=[]
def walk(o):
    if isinstance(o,str): extra.append(o)
    elif isinstance(o,list): [walk(x) for x in o]
    elif isinstance(o,dict):
        for k,v in o.items():
            if k=='name' : extra.append(v)
            else: walk(v); 
            if isinstance(k,str) and len(k)>1: extra.append(k)
walk(ny); extra=[x for x in dict.fromkeys(map(str,extra)) if x not in names]
ph=[p['name'] for p in yaml.safe_load(open(E+'stash-jiakuan-2.stoverride'))['proxies']]
out={'names':names+ph+extra,'real':real+len(ph),'sets':{}}
for t,o,n in (('家宽版','stash-jiakuan-2','lite/stash-jiakuan-2-lite'),('简易版','stash-simple-2','lite/stash-simple-2-lite')):
    a={x['name']:x['filter'] for x in yaml.safe_load(open(E+o+'.stoverride'))['proxy-groups'] if 'filter' in x}
    b={x['name']:x['filter'] for x in yaml.safe_load(open(E+n+'.stoverride'))['proxy-groups'] if 'filter' in x}
    out['sets'][t]=[[k,[a[k]]+([a[k.replace('家宽档','蜂窝档')],a[k.replace('家宽档','星链档')]] if k.endswith('·家宽档') else []),v] for k,v in b.items()]
json.dump(out,open('cmp.json','w'),ensure_ascii=False)
json.dump([v for k,o,v in out['sets']['家宽版']],open('stash-jiakuan-2-lite.json','w'),ensure_ascii=False)
json.dump([v for k,o,v in out['sets']['简易版']],open('stash-simple-2-lite.json','w'),ensure_ascii=False)
print('名字',real,'占位',len(ph),'仓库样本',len(extra))
