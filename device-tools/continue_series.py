"""Compare server traces, user actions, and independent connections without mixing clocks.

Run with python3 -I -B device-tools/continue_series.py. This verifies evidence hashes and
transcribed relationships, not the semantic content of the screenshots.
"""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import re
import json
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_assess import ROOT,manifest,verify

CST=timezone(timedelta(hours=8))


def require(ok):
    if not ok:
        raise ValueError("ambiguous trace timing, evidence pairing, or connection")


def at(s):
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    require(t.tzinfo is not None)
    return t


def delta(a,b):
    return round((a-b).total_seconds(),3)


def evaluate(spec,requests,images):
    name=spec["key"]
    group=spec["group"]
    require(re.fullmatch(r"J\d\d-Loon-iPhone-[A-Za-z0-9-]+",name))
    require(re.fullmatch("[A-Z]{2}", group) and group!="CN")
    trigger,done=map(at,(spec["trigger_start"],spec["trigger_end"]))
    require(0<=delta(done,trigger)<5)
    req={r["sample"]:r for r in requests}
    status={s["sample"]:s for s in verify(requests,images)}
    tags=spec["attempts"]
    require(len(tags)==len(set(tags)) and all(k in req for k in tags))
    attempts=[req[k] for k in tags]
    require(len({r["scope"] for r in attempts})==1)
    by_id={r["id"]:r for r in attempts}
    require(len(by_id)==len(attempts))
    points=spec["observations"]
    # A collector restart can change evidence names without creating a new navigation.
    files=spec.get("evidence_runs",[[name,len(points)]])
    require(type(files) is list and 0<len(files)<=len(points))
    prefixes=[]
    names=set()
    for j,(stem,count) in enumerate(files):
        require(stem not in names and type(count) is int and 0<count<=len(points)-len(prefixes))
        require(stem==name if j==0 else bool(re.fullmatch(re.escape(name)+"[A-Z]",stem)))
        names.add(stem)
        prefixes.extend(f"{stem}-S{n:02d}-" for n in range(1,count+1))
    require(len(prefixes)==len(points))
    same=spec["same_tab"]
    require(type(same) is bool and points and (("response_connection" in spec)==same))
    require(("response_connections" in spec)!=same)
    # A single connection is assigned only to its first matched trace, never to later refreshes.
    links=[spec["response_connection"]]+[None]*(len(points)-1) if same else spec["response_connections"]
    require(len(links)==len(points))
    require(len(set(k for k in links if k is not None))==sum(k is not None for k in links))
    outcomes=[]
    used=set()
    chronology=[]
    stamps=[]
    last_capture=None
    last_tick=None
    danger=[]
    observed=[]
    for r in attempts:
        require(r["host"]==spec["source_host"])
        if r["terminal"]=="DIRECT" or r.get("loc")=="CN":
            danger.append("direct-or-CN")
        if r.get("loc") and r["loc"]!=group:
            danger.append("unexpected-region")
        if r.get("warning") or r.get("active_probe"):
            danger.append("warning-or-manual-test")
    for n,(s,cid) in enumerate(zip(points,links),1):
        start,end=map(at,(s["action_start"],s["action_end"]))
        require(start>=done and 0<=delta(end,start)<5)
        ts=s["server_ts"]
        require(type(ts) is int and ts>0 and (not stamps or ts>stamps[-1]))
        require(re.fullmatch("[A-Z]{2}",s["loc"]) and re.fullmatch("[A-Z]{3}",s["colo"]))
        a,b=s["trace_time"],s["trace_result"]
        prefix=prefixes[n-1]
        require(a.startswith(prefix+"TS-") and b.startswith(prefix+"Exit-"))
        require(a in images and b in images and not {a,b}&used)
        used.update((a,b))
        require(all(images[a][k]==images[b][k] for k in ("local_start","monotonic_ns","capture_ms")))
        capture=at(images[b]["local_start"])
        tick=images[b]["monotonic_ns"]
        require(0<=images[b]["capture_ms"]<=5000 and delta(capture,start)>=0)
        if last_capture:
            require(start>last_capture)
            # macOS Python 3.9 starts a new monotonic clock in each capture process.
            # Across declared restarts only the wall time and server time are comparable.
            if not prefix.endswith("-S01-"):
                require(tick>last_tick)
                require(abs((tick-last_tick)/1e9-delta(capture,last_capture))<0.25)
        last_capture,last_tick=capture,tick
        if s["loc"]!=group:
            danger.append("direct-or-CN" if s["loc"]=="CN" else "unexpected-region")
        server=datetime.fromtimestamp(ts,CST)
        terminal=None
        if cid is not None:
            require(type(cid) is int and cid in by_id)
            r=by_id[cid]
            require(r["trace"]==b and r["loc"]==s["loc"] and r["colo"]==s["colo"])
            require(at(r["action_start"])==start and at(r["action_end"])==end)
            require(r["server_time"]==server.strftime("%H:%M:%S"))
            require(datetime.fromisoformat(r["request_time"]).date()==server.date())
            terminal=r["terminal"]
            if status[r["sample"]]["eligible_route_sample"] and terminal==spec["expected_terminal"]:
                observed.append(n)
        stamps.append(ts)
        chronology.append(start)
        outcomes.append(dict(index=n,action_after_trigger_s=delta(start,trigger),
                       capture_after_trigger_s=delta(capture,trigger),
                       trace_time_local=server.strftime("%Y-%m-%d %H:%M:%S"),
                       loc=s["loc"],colo=s["colo"],connection=cid,terminal=terminal))
    require({k for k in links if k is not None}=={r["id"] for r in attempts if r.get("trace")})
    first=spec["cadence_start"]
    require(type(first) is int and 0<=first<len(points))
    gaps=[delta(b,a) for a,b in zip(chronology[first:],chronology[first+1:])]
    span=delta(chronology[-1],chronology[first])
    full_two=bool(gaps and span>=120 and all(5<=t<=10 for t in gaps))
    target=outcomes[observed[0]-1] if observed and not danger else None
    return dict(key=name,phase=spec["phase"],distinct_trace_times=len(stamps),new_connection_ids=list(by_id),
            linked_response_count=sum(k is not None for k in links),
            zero_byte_ids=[k for k,r in by_id.items() if not r["up_kb"] and not r["down_kb"]],
            same_tab=same,action_gaps_s=gaps,action_span_s=span,
            trace_span_s=stamps[-1]-stamps[first],cadence_start_after_trigger_s=delta(chronology[first],trigger),
            two_minutes_of_5_to_10_s_actions=full_two,
            initial_two_minutes_sampling=bool(full_two and delta(chronology[first],trigger)<=10),
            stop_reasons=sorted(set(danger)),first_target_action_s=target["action_after_trigger_s"] if target else None,
            first_target_capture_s=target["capture_after_trigger_s"] if target else None,
            exact_failover_s=None,exact_recovery_s=None,retry_owner=None,service_login_verified=False,rows=outcomes)


def read():
    root=ROOT/"results"
    return json.loads((root/"continue_series_input.json").read_bytes()),json.loads((root/"continue_requests.json").read_bytes()),manifest()


if __name__=="__main__":
    series,requests,images=read()
    print(json.dumps([evaluate(s,requests,images) for s in series],ensure_ascii=False,indent=2))
