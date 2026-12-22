"""Read only approved domain-specific records from an explicitly identified user test interval.
No screen access, payloads, account identifiers, unrelated application names, interfaces or raw URLs."""
import sys,time,re,pathlib,os,datetime,json
W=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from claude_rules import table
from probes import stamp,guard,append,label,cleanrule,call,raw,which
WATCH=set(x for _,x in table())|{'challenges.cloudflare.com','cdn.workos.com','workos.imgix.net','images.workoscdn.com'}
FIRST={'claude.ai','claude.com','anthropic.com','claudeusercontent.com','claudemcpclient.com','claudemcpcontent.com','claude.app','clau.de','anthropic.team','claude.dev','claude.new','claude.site'}
SUBS={'api','cdn','app','auth','console','support','account','accounts','content','platform','billing','www','api-iam','js','api-js','m','r','t','edge','events','statsig','widget','static','assets','files','downloads','status','docs','payments','chat','data','js-agent','client','login','telemetry','store','code','mcp','sso','sentry','a','b','c','d','metrics','images','claude','dashboard','hooks','account-link','checkout','hcaptcha','verify','newassets','h','client-api','web','api-js','marketing','oauth','id','update','updates','s','media'}
def programs():
 p=raw('ps','-axo','comm=').splitlines()
 return {'desktop':any('/Claude.app/' in x for x in p),'code':any('/claude/versions/' in x or x.endswith('/claude') or x.strip()=='claude' for x in p)}
def hostsafe(h):
 known=sorted((s for s in WATCH if h==s or h.endswith('.'+s)),key=len,reverse=True)
 if not known:return None,None
 root=known[0]
 if h==root or h[:-(len(root)+1)] in SUBS:return h,root
 return '*.'+root,root
def read_window(start_s,end_s,stage,ready=False):
 assert stage in ('desktop','code','web','mixed','idle') and 0<end_s-start_s<=720
 assert guard('新加坡',require_closed=False)=='home_control'
 results={};min_ms=int(start_s*1000);max_ms=int(end_s*1000);unavailable=0
 for base in sorted(WATCH,key=lambda x: (x not in FIRST,x)):
  cursor=None
  for page in range(4):
   opts=['request','list','--domain',base,'--since','18m','--limit','100']
   if cursor:opts+=['--before-id',str(cursor)]
   r=call(*opts)
   if 'records' not in r:unavailable+=1;break
   for x in r['records']:
    if not min_ms<=x['requestStartTime']<=max_ms:continue
    h=x.get('directAddress','').lower().split(':')[0].rstrip('.')
    if h!=base and not h.endswith('.'+base):continue
    safe,root=hostsafe(h)
    if not safe:continue
    path=[label(i) for i in x.get('policyPath','').split('▶') if i]
    rule=cleanrule(x.get('rule',''),root)
    if x['id'] in results:continue
    y=call('rule','explain','--request',str(x['id']))
    ok=y.get('id')==x['id'] and y.get('policyPath')==x.get('policyPath') and y.get('rule')==x.get('rule')
    checked={'id':x['id'],'host':safe,'rule':rule,'matched_path':path,'explain':ok,'process_rule':rule.startswith('PROCESS-NAME,'),'scope':'first_party' if root in FIRST else 'shared_or_support','relative_s':round((x['requestStartTime']-min_ms)/1000,1)}
    if root in FIRST and ('DIRECT' in path or any(re.search('香港|澳门|大陆|台湾|美国|日本|韩国',n) for n in path)):
     checked['alarm']='first_party_off_target'
     append('T05-login-alert',checked);raise RuntimeError('stop on unexpected first-party routing')
    results[x['id']]=checked
   cursor=r.get('nextBeforeId')
   if not cursor or not r['records'] or min(x['requestStartTime'] for x in r['records'])<min_ms:break
 row={'at':stamp(),'start':datetime.datetime.fromtimestamp(start_s).astimezone().isoformat(timespec='seconds'),'end':datetime.datetime.fromtimestamp(end_s).astimezone().isoformat(timespec='seconds'),'stage':stage,'filter_count':len(WATCH),'unavailable':unavailable,'session_processes_at_check':programs(),'items':list(results.values())}
 if ready:append('T05-login',row)
 print(stage,len(results),len(set(q['host'] for q in results.values())),unavailable,'program forms',programs())
 return row
