"""T05 adjunct. Loon's documented non-network rule match only. Does not stand in for app requests."""
import sys,re,pathlib,time
from concurrent.futures import ThreadPoolExecutor
W=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from probes import guard,call,label,append,stamp
def table():
 p=W/'input/loon-jiakuan.conf'
 t=p.read_text()
 items=re.findall(r'(?m)^(DOMAIN(?:-SUFFIX)?),([a-z0-9.-]+),Claude(?:$|,)',t)
 assert len(items)==58
 return items
def run():
 assert guard()=='home_control'
 hosts={h for op,h in table()}
 hosts.update('probe-check.'+h for op,h in table() if op=='DOMAIN-SUFFIX')
 hosts.update(['api.anthropic.com','console.anthropic.com','platform.claude.com','js.stripe.com','api.hcaptcha.com','api-iam.intercom.io','challenges.cloudflare.com'])
 def check(pair):
  h,transport=pair
  d=call('rule','match',h,'--port','443','--protocol',transport,timeout=10)
  expected='国外默认' if h=='challenges.cloudflare.com' else 'Claude'
  return {'host':h,'transport':transport,'status':d.get('status') if d.get('status') in ('matched','needs_dns','no_match') else 'other','matched':d.get('status')=='matched' and d.get('policy')==expected,'expected':expected,'policy':label(d.get('policy','')),'index':d.get('index') if isinstance(d.get('index'),int) else None,'kind':d.get('type') if d.get('type') in ('DOMAIN','DOMAIN-SUFFIX','FINAL','REJECT','DOMAIN-KEYWORD') else 'other'}
 start=stamp()
 with ThreadPoolExecutor(1) as pool:
  rows=list(pool.map(check,[(h,proto) for h in sorted(hosts) for proto in ['https','quic','udp']]))
 assert guard()=='home_control'
 append('T05-simulation',{'at':start,'until':stamp(),'scope':'Serial CLI matches only. No live connections.','items':rows})
 print(len(hosts),len(rows),'unexpected',[(r['host'],r['transport'],r['status'],r['policy']) for r in rows if not r['matched']][:15])
if __name__=='__main__':run()
