"""只读核对本机脱敏数据。只给出每条的证据边界，不自动把检查表整项置为通过。"""
from pathlib import Path
import argparse,datetime,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1]
def manifest(root=ROOT):
    records=json.loads((root/'results/continue_capture.json').read_bytes())
    out={}
    for r in records:
        f=r['file']
        if Path(f).name!=f or f in out or not re.fullmatch(r'[CLJRS]\d\d-(Loon|Stash)-(iPhone|Mac)-[\w.-]+\.png',f):
            raise ValueError('invalid or duplicate evidence name')
        path=root/'screenshots'/f
        if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest()!=r['sha256']:
            raise ValueError('image digest mismatch')
        if datetime.datetime.fromisoformat(r['local_start']).tzinfo is None:raise ValueError('naive capture time')
        out[f]=r
    return out

def assess(rows):
    """scope 标记一次连续 VPN 日志生命周期，不能按换 URL 或换组人为拆分。"""
    previous={}
    for row in rows:
        flags=[]
        terminal=row.get('terminal')
        loc=row.get('loc')
        if terminal=='DIRECT' or loc=='CN':flags.append('国外请求直连或境内落地，立即停止核实')
        if row.get('warning'):flags.append('日志带警告')
        if row.get('requested') and row['requested']!=terminal:flags.append('面板选择与实际末级不符')
        if row.get('expect_loc') and row.get('loc') and row['expect_loc']!=loc:flags.append('地区不符')
        if row.get('active_probe'):flags.append('主动探测污染')
        if not row.get('fresh_private_tab'):flags.append('未重建无痕标签')
        if not row.get('scope') or not row.get('id') or not row.get('request_time'):flags.append('缺少请求编号、时间或日志范围')
        else:
            key=(row['scope'],str(row['id']))
            if key in previous:flags.append('已见连接编号，不能重复计样')
            else:previous[key]=row['sample']
        if not (row.get('host') and terminal and row.get('up_kb',0)>0 and row.get('down_kb',0)>0 and loc):
            flags.append('缺少主机、末级、地区或双向数据')
        if not row.get('trace') or not row.get('log'):flags.append('图证不足')
        if not row.get('correlated'):flags.append('页面与请求的对应未核实')
        if not row.get('expected_path_confirmed'):flags.append('缺少目标组链证据')
        yield dict(sample=row['sample'],flags=flags,eligible_route_sample=not flags)
def verify(rows,images):
    names=set()
    for row in rows:
        if row['sample'] in names:raise ValueError('duplicate sample')
        names.add(row['sample'])
        for kind in ['trace','log']:
            if row.get(kind) and row[kind] not in images:raise ValueError('unverified evidence')
    return list(assess(rows))
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--records',type=Path,default=ROOT/'results/continue_requests.json')
    args=parser.parse_args()
    imgs=manifest()
    print(json.dumps(dict(verified_images=len(imgs),samples=verify(json.loads(args.records.read_bytes()),imgs)),ensure_ascii=False,indent=2))
