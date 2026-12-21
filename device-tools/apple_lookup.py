# Public archive only. Resolver placeholders are intentionally disabled.
"""L22 两个公开 Apple 测试域名的对照。无参数只显示用法。仅在已同意的 Mac 网络测试期间运行 --query。
经正常 HTTPS 请求 Cloudflare 的公开 DNS JSON 接口，只留状态、记录类别及数量。无账号、无地址、无重定向。
只测试公开测试名，不访问设备资料，不改设置。查询结果不代表 Loon 实际使用了该服务商。
"""
import json,sys,subprocess,collections,datetime,time
import diagnose as d
import browser_window as b
def query():
 if not b.checkstate()or not (b.ROOT/'web_ready').is_file()or not (d.active()or'').startswith('check-'):raise ValueError('dedicated session required')
 result=[]
 for host in ('smoot.apple.com','guzzoni.apple.com','api.smoot.apple.com'):
  for typ in ('A','AAAA'):
   if (b.OUT/'STOP').exists():raise RuntimeError('stop')
   epoch=int(time.time()*1000)
   q=subprocess.run(['/usr/bin/curl','-q','-sS','-m','7','-H','accept: application/dns-json','https://resolver.invalid/dns-query?name='+host+'&type='+typ],capture_output=True,timeout=10)
   r={'name':host,'type':typ,'curl_exit':q.returncode,'at':d.stamp()}
   try:
    a=json.loads(q.stdout)
    if type(a.get('Status'))is int:r['status']=a['Status']
    r['answer_types']=dict(collections.Counter(i.get('type')for i in a.get('Answer',[])if type(i.get('type'))is int))
    r['soa_authority']=any(i.get('type')==6 for i in a.get('Authority',[]))
   except (ValueError,TypeError,KeyError):r['missing_json']=True
   if 'cloudflare-dns.com'not in b.WEB:b.WEB.append('cloudflare-dns.com')
   r['lookup_requests']=b.requests('cloudflare-dns.com',epoch-100)[0]
   result.append(r)
   if any(v.get('direct')for v in r['lookup_requests']):b.sn.stop()
 return result
if __name__=='__main__':
 if sys.argv[1:]!=['--query']:print(__doc__);sys.exit()
 try:print(json.dumps(query(),ensure_ascii=False,indent=1))
 except Exception as e:print(type(e).__name__,file=sys.stderr);sys.exit(1)
