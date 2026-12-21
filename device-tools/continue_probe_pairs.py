"""Audit paired single-node readouts. Offline; no subscriptions, DNS or network calls.

Source is a human transcription, with hash-checked chronologically paired crops.
TCP and Web are displayed components. No subtraction, combination or inference
about what other traffic crossed the tunnel. A 1000 ms flag is descriptive only.
"""
import json
import re
import statistics
import sys
from datetime import datetime
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from continue_assess import ROOT, manifest

PUBLIC = {"http://www.gstatic.com/generate_204","http://1.1.1.1/generate_204"}

def require(condition):
    if not condition:
        raise ValueError("unpaired observations, invalid readout or missing evidence")

def instant(value):
    stamp = datetime.fromisoformat(value)
    require(stamp.utcoffset() is not None)
    return stamp

def describe(values):
    times = [x for x in values if type(x) is int]
    return dict(readings=values, observed=len(times), timeouts=values.count("Timeout"),
                minimum_ms=min(times) if times else None,
                median_ms=statistics.median(times) if times else None,
                maximum_ms=max(times) if times else None,
                at_least_one_second=sum(x>=1000 for x in times))

def analyze(data, images):
    require(data["device"]=="iPhone-Loon" and data["units"]=="ms")
    def captured(img):
        require(img in images)
        return instant(images[img]["local_start"])
    results,seen,all_pairs,history={},set(),[],[]
    last=None
    runs=data["runs"]
    require(len(runs)==2)
    for run in runs:
        rid=run["id"]
        require(re.fullmatch("[AB][0-9]{2}",rid) and rid not in results)
        prefix="R01-Loon-iPhone-"+rid+"-"
        require(run["entry"]=="all-nodes-row" and run["url"] in PUBLIC)
        require(type(run["timeout_s"]) is int and run["timeout_s"]>0)
        for name in ("active","before","display","target"):
            image=run[name]
            require(name=="target" or image.startswith(prefix))
            captured(image)
        require(run["active"].startswith(prefix+"Active-"))
        require(run["before"].startswith(prefix+"TCP-Pre-"))
        require(run["display"].startswith(prefix+"Display-"))
        require(re.fullmatch(r"R01-Loon-iPhone-"+rid[0]+r"[0-9]{2}-Target(-Exact)?-2026[0-9-]+\.png",run["target"]))
        require(not last or captured(run["active"])>last)
        last=captured(run["before"])
        require(captured(run["active"])<last and captured(run["target"])<last)
        rows=[]
        require(len(run["rounds"])==3)
        for ix,rnd in enumerate(run["rounds"]):
            image=rnd["evidence"]
            require(image.startswith(prefix+"TCP-"+"abc"[ix]+"-") and image not in seen)
            seen.add(image)
            stamp=captured(image)
            order=["SG03","SG09","SG01","SG02","SG05"]
            require([r["node"] for r in rnd["points"]]==(order[::-1] if ix==1 else order))
            for p in rnd["points"]:
                t=instant(p["start"])
                require(t.date().isoformat()==data["day"] and last<t<stamp)
                delay=(stamp-t).total_seconds()
                require(delay<=40)
                for k in ("tcp_ms","web_ms"):
                    x=p[k]
                    require(x=="Timeout" or (type(x) is int and x>=0))
                rows.append(p)
                last=t
            last=stamp
        require(captured(run["display"])<captured(run["before"]) or last<captured(run["display"])<captured(data["display_restored"]))
        history.append(rows)
        results[rid]={key:describe([p[key] for p in rows]) for key in ("tcp_ms","web_ms")}
    require(data["display_restored"].startswith("R01-Loon-iPhone-"+runs[-1]["id"]+"-Restore-"))
    require(captured(data["display_restored"])>last)
    for i,(a,b) in enumerate(zip(*history)):
        require(a["node"]==b["node"])
        lag=round((instant(b["start"])-instant(a["start"])).total_seconds(),3)
        all_pairs.append(dict(round=i//5+1,node=a["node"],gap_s=lag,within_five_minutes=0<lag<=300))
    limitations=[]
    for key in ("url","timeout_s","entry"):
        if runs[0][key]!=runs[1][key]:
            limitations.append("different_"+key)
    if any(not p["within_five_minutes"] for p in all_pairs):
        limitations.append("outside_five_minutes")
    return dict(runs=results,pairs=all_pairs,noncomparable=limitations,
                matched_probe_parameters_and_time=not limitations,
                isolated_cause=None, business_verdict=None, route_verdict=None)

def read():
    return json.loads((ROOT/"results/continue_R01_components_input.json").read_bytes()),manifest()
if __name__=="__main__":
    print(json.dumps(analyze(*read()),indent=2))
