"""Separate one browser navigation from each underlying Loon connection. Offline only."""
from collections import OrderedDict
from datetime import datetime
import sys,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_assess import ROOT,manifest,verify
def at(row):
    return datetime.fromisoformat(row["request_time"])
def group(records,images):
    checks=verify(records,images)
    pages=OrderedDict()
    for row,check in zip(records,checks):
        tag=(row['scope'],row.get('navigation',row['sample']))
        pages.setdefault(tag,[]).append((row,check))
    results=[]
    for (scope,tag),pairs in pages.items():
        first=pairs[0][0]
        if not all(r['host']==first['host'] and r.get('action_start')==first.get('action_start')
                   and r.get('action_end')==first.get('action_end') for r,c in pairs):
            raise ValueError('one page must have one host and one action')
        if any(at(a)>at(b) for (a,_),(b,_) in zip(pairs,pairs[1:])):
            raise ValueError('connection chronology')
        valid=[r for r,c in pairs if c['eligible_route_sample']]
        if len(valid)>1:raise ValueError('multiple matches must be disambiguated')
        zero=[r['id'] for r,c in pairs if r.get('up_kb')==0 and r.get('down_kb')==0]
        upload_only=[r['id'] for r,c in pairs if r.get('up_kb') is not None and r['up_kb']>0 and r.get('down_kb')==0]
        dangerous=any(r.get('terminal')=='DIRECT' or r.get('loc')=='CN'
                      or (r.get('expect_loc') and r.get('loc') and r['loc']!=r['expect_loc']) for r,c in pairs)
        delta=round((at(valid[0])-at(first)).total_seconds(),3) if len(pairs)>1 and valid else None
        results.append(dict(scope=scope,navigation=tag,host=first['host'],connections=[r['id'] for r,c in pairs],
                     zero_byte_connections=zero,uplink_only_connection_ids=upload_only,
                     eligible_connection=valid[0]['id'] if valid and not dangerous else None,
                     first_to_eligible_start_s=delta if not dangerous else None,stop=bool(dangerous),
                     flags=[dict(sample=c['sample'],flags=c['flags']) for r,c in pairs if c['flags']],
                     recovery_time_s=None,retry_owner=None))
    return results
if __name__=='__main__':
    print(json.dumps(group(json.loads((ROOT/'results/continue_requests.json').read_bytes()),manifest()),ensure_ascii=False,indent=2))
