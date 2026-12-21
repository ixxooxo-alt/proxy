"""Offline reconciliation for overlapping reloads. No implied request-to-response attribution."""
from pathlib import Path
import json
import sys
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_series import at,delta,require,CST
from continue_assess import ROOT,manifest,verify

def read():
    folder=ROOT/'results'
    return (json.loads((folder/'continue_fault_input.json').read_bytes()),
            json.loads((folder/'continue_requests.json').read_bytes()),manifest())

def evaluate(spec,requests,images):
    verify(requests,images)
    key=spec['key']
    require(key=='J09-Loon-iPhone-P501')
    logged=[r for r in requests if r.get('sample')==spec['sample']]
    require(len(logged)==1)
    leg=logged[0]
    require(leg.get('host')=='claude.ai' and leg['terminal']=='KR-PLACEHOLDER'
            and leg['up_kb']==0 and leg['down_kb']==0 and not leg.get('trace')
            and leg['log'].startswith(key+'-Log-') and not leg.get('active_probe'))
    trigger=at(spec['trigger_start'])
    done=at(spec['trigger_end'])
    require(0<=delta(done,trigger)<=5)
    actions=spec['actions']
    points=spec['records']
    require(len(actions)>=2 and points)
    start=[at(a['start']) for a in actions]
    end=[at(a['end']) for a in actions]
    require(start[0]>=done and at(leg['action_start'])==start[0] and at(leg['action_end'])==end[0])
    windows=[]
    for i,a in enumerate(actions):
        require(a['key']==('super+r' if i else 'Return'))
        require(a['before'] in (('KR','pending') if i else ('verified-prepared',)))
        require(0<=delta(end[i],start[i])<5)
        require(not i or start[i]>end[i-1])
        windows.append(dict(ordinal=i,action=a['key'],before=a['before'],
            action_s=delta(start[i],trigger),control_end_s=delta(end[i],trigger),observations=[]))
    seen=set()
    last_tick=last_server=last_wall=None
    alerts=[]
    for n,p in enumerate(points,1):
        a,b=p['stamp'],p['exit']
        require(a.startswith(f'{key}-S{n:02d}-TS-') and b.startswith(f'{key}-S{n:02d}-Exit-'))
        require(p['host']==leg['host'] and not ({a,b}&seen) and a in images and b in images)
        seen.update((a,b))
        require(all(images[a][k]==images[b][k] for k in ('local_start','monotonic_ns','capture_ms')))
        t=at(images[a]['local_start'])
        tick=images[a]['monotonic_ns']
        ts=p['server_time']
        require(type(ts) is int and ts>0 and 0<=images[a]['capture_ms']<=5000)
        if last_tick is not None:
            require(t>last_wall and tick>last_tick and ts>last_server)
            require(abs(delta(t,last_wall)-(tick-last_tick)/1e9)<0.25)
        last_tick,last_server,last_wall=tick,ts,t
        after=[i for i,r in enumerate(start) if t>=r]
        require(after)
        i=after[-1]
        if p['loc']!='KR':
            alerts.append('unexpected-region')
        # Only assign observations to wall-clock windows. A new tab is a separate test.
        windows[i]['observations'].append(dict(index=n,local_capture_s=delta(t,trigger),
            mobile_time=datetime.fromtimestamp(ts,CST).strftime('%H:%M:%S'),
            loc=p['loc'],colo=p['colo'],connection_id=None,request_owner=None))
    gaps=[delta(t,s) for s,t in zip(start,start[1:])]
    span=delta(start[-1],start[0])
    complete=0<=delta(start[0],trigger)<=10 and span>=120 and all(5<=k<=10 for k in gaps)
    return dict(key=key,trigger=spec['trigger_start'],actions=len(actions),action_span_s=span,
        gaps_s=gaps,initial_two_minutes_actions=complete,distinct_time_stamps=len(points),
        windows_without_observation=[r['ordinal'] for r in windows if not r['observations']],
        unsuccessful_id=leg['id'],independently_mapped_success_ids=[],unsafe_observations=alerts,
        first_observation_after_trigger_s=next(r['observations'][0]['local_capture_s'] for r in windows if r['observations']),
        exact_failover_s=None,all_routes_verified=False,service_login_verified=False,windows=windows)

if __name__=='__main__':
    print(json.dumps(evaluate(*read()),ensure_ascii=False,indent=2))
