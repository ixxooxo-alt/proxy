"""本地只读复算 iPhone Loon 韩国家宽界面样本。量取界面上次与首次观测之间的窗，不推断业务。"""
from pathlib import Path
from datetime import datetime
import json,hashlib
ROOT=Path(__file__).resolve().parents[1]
def dt(s):
    value=datetime.fromisoformat(s.replace('Z','+00:00'))
    if value.tzinfo is None:raise ValueError('timezone required')
    return value
def evaluate(spec,records):
    base,last=dt(spec['action_start']),dt(spec['action_end'])
    span=(last-base).total_seconds()
    if not 0<=span<10:raise ValueError('invalid action interval')
    out=[]
    available={i['file']:i for i in records}
    if len(available)!=len(records):raise ValueError('duplicate capture key')
    seen=set()
    for sample in spec['observations']:
        fn,state=sample['file'],sample['state']
        if Path(fn).name!=fn or not fn.startswith('J09-Loon-iPhone-') or fn in seen:raise ValueError('invalid evidence key')
        seen.add(fn)
        if state not in ['manual_placeholder','manual_03','backup_01','unclear','other']:raise ValueError('unknown state')
        info=available[fn]
        f=ROOT/'screenshots'/fn
        if f.is_symlink() or hashlib.sha256(f.read_bytes()).hexdigest()!=info['sha256']:raise ValueError('evidence digest mismatch')
        seconds=(dt(info['local_start'])-base).total_seconds()
        capture=info['capture_ms']/1000.0
        if seconds<span or capture<0 or capture>5:raise ValueError('unbounded measurement')
        item=dict(file=fn,state=state,t=round(seconds,3),lo=round(seconds-span,3),hi=round(seconds+capture,3))
        if out:
            if seconds<out[-1]['hi']:raise ValueError('order or overlap')
            elapsed=(info['monotonic_ns']-available[out[-1]['file']]['monotonic_ns'])/1e9
            if abs(elapsed-(seconds-out[-1]['t']))>.25:raise ValueError('clock discontinuity')
        out.append(item)
    if not out:raise ValueError('no observation')
    wanted=spec['target']
    prior=spec['initial']
    if (prior,wanted) not in [('manual_placeholder','backup_01'),('backup_01','manual_03')]:
        raise ValueError('invalid state transition')
    seen_target=next((i for i,q in enumerate(out) if q['state']==wanted),None)
    before=[q for q in out[:seen_target] if q['state']==prior]
    result=dict(phase=spec['phase'],samples=len(out),last_initial=before[-1] if before else None,
                first_target=out[seen_target] if seen_target is not None else None,
                action_width_s=round(span,3),business_proven=False,observations=out)
    result['ui_observation_bracket_s']=None
    if spec.get('passive') is True and before and seen_target is not None:
        result['ui_observation_bracket_s']=[before[-1]['lo'],out[seen_target]['hi']]
    result['changes_after_target']=bool(seen_target is not None and any(s['state']!=wanted for s in out[seen_target+1:]))
    return result
if __name__=='__main__':
    records=json.loads((ROOT/'results/continue_capture.json').read_bytes())
    specs=json.loads((ROOT/'results/continue_korea_input.json').read_bytes())
    print(json.dumps([evaluate(s,records) for s in specs],indent=2,ensure_ascii=False))
