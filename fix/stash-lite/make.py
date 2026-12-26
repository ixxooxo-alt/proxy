import re,sys,yaml
R={'香港':r'香港|hong ?kong|🇭🇰|(?<![a-z])hkg?(?![a-z])','台湾':r'台湾|台灣|臺灣|taiwan|🇹🇼|(?<![a-z])twn?(?![a-z])','日本':r'日本|japan|🇯🇵|(?<![a-z])jpn?(?![a-z])',
'新加坡':r'新加坡|狮城|singapore|🇸🇬|(?<![a-z])sgp?(?![a-z])','韩国':r'韩国|韓國|korea|🇰🇷|(?<![a-z])kor?r?(?![a-z])|(?<![a-z])kr(?![a-z])','美国':r'美国|美國|united states|🇺🇸|(?<![a-z])usa?(?![a-z])'}
R['韩国']=r'韩国|韓國|korea|🇰🇷|(?<![a-z])k(?:r|or)(?![a-z])'
HOME='家宽|家寬|住宅|蜂窝|蜂窩|星链|星鏈'
INFO='剩余|剩餘|流量|套餐|到期|过期|過期|重置|官网|官網|网址|網址|续费|客服|expire|traffic|remaining|reset'
VIA='中转|中轉|转|轉|入口|经|經|解锁|解鎖|via|→|->|=>'
HEAD='(?i)^(?!(?:DIRECT|REJECT|REJECT-DROP)$)'
def region(r,tier=''):
    others='|'.join(v for k,v in R.items() if k!=r)+('' if r=='香港' else '|港')
    t={'':'','普通':f'(?!.*(?:{HOME}))','家宽':f'(?!(?!.*(?:{HOME})))'}[tier]
    return f'{HEAD}(?:{r}·无可用节点$|(?!.*·无可用节点$)(?!(?!.*(?:{R[r]}))){t}(?!.*(?:{others}|{VIA}|{INFO})).*$)'
def other(tier=''):
    t={'':'','普通':f'(?!.*(?:{HOME}))','家宽':f'(?!(?!.*(?:{HOME})))'}[tier]
    return f'{HEAD}(?:其他地区·无可用节点$|(?!.*·无可用节点$){t}(?!.*(?:{"|".join(R.values())}|港|{VIA}|{INFO})).*$)'
def flt(n):
    if n=='国外默认': return f'{HEAD}(?!.*·无可用节点$)(?!.*(?:{INFO})).*$'
    m=re.fullmatch(r'(.+?)家宽·手动',n)
    if m: return region(m[1],'家宽')
    b,_,t=n.partition('·'); t={'手动':'','普通档':'普通','家宽档':'家宽'}[t]
    return other(t) if b=='其他地区' else region(b,t)
def main(src,dst,title,ver):
    lines=open(src,encoding='utf-8').read().split('\n'); out=[]; i=0; part=''
    while i<len(lines):
        l=lines[i]
        if l and not l[0].isspace() and not l.startswith('#'): part=l.split(':')[0]
        if part=='proxy-groups' and l.startswith('  - name: '):
            j=i+1
            while j<len(lines) and lines[j].startswith('    '): j+=1
            name=l[10:].strip().strip("'\""); block=lines[i:j]; i=j
            if re.search(r'·(蜂窝|星链)档$',name):
                while out and out[-1].startswith('  #'): out.pop()
                continue
            new=[]
            for b in block:
                if b.startswith('    filter:'): b="    filter: '"+flt(name)+"'"
                if b.startswith('    proxies:'): b=re.sub(r', [^,\[\]]+·(?:蜂窝|星链)档','',b)
                new.append(b)
            out+=new; continue
        if l.startswith('name: '): l=f'name: {title}'
        out.append(l); i+=1
    t='\n'.join(out); open(dst,'w',encoding='utf-8').write(t); return t
for a,b,c in (('stash-jiakuan-2','stash-jiakuan-2-lite','家宽版·瘦身（两个机场）'),('stash-simple-2','stash-simple-2-lite','简易版·瘦身（两个机场）')):
    if a=='stash-simple-2':
        _f=flt
        def flt(n,_f=_f):
            if n=='PayPal·美国固定': return region('美国','家宽')
            if n in R: return region(n)
            if n=='其他地区': return other()
            return _f(n)
    main(f'dist/stash/{a}.stoverride',f'fix/stash-lite/{b}.stoverride',c,'')
