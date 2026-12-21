"""1219 会话内断点。只收旧交付目录和有明确测试前缀的增量。每包交由原 recover23.py 独立验证。"""
from pathlib import Path
import datetime,sys,os,zipfile,hashlib,json,subprocess,time,re,fcntl,shutil,tempfile
os.umask(0o077)
root=Path(__file__).resolve().parents[1]
b=root.with_name(root.name+'-进度备份')
ref=b/'20261220-0946-续测备份'
seed=b/'20261220-085612.zip'
rec=b/'recover23.py'
def digest(data):return hashlib.sha256(data).hexdigest()
def read(f):
    if not f.is_file() or f.is_symlink() or f.resolve()!=f.absolute(): raise RuntimeError('invalid path')
    before=f.stat()
    val=f.read_bytes()
    if (f.stat().st_mtime_ns,f.stat().st_size)!=(before.st_mtime_ns,len(val)): raise RuntimeError('changed during read')
    return val
def write(f,data):
    tmp=f.with_name('.'+f.name+'.incomplete')
    with tmp.open('xb') as stream:stream.write(data)
    os.replace(tmp,f)
def once():
    if digest(read(seed))!='5ec09ba3c45d69a42bc2d670c0411fb96a08e61c2cd06af623479d45368317c5': raise RuntimeError('seed changed')
    if digest(read(rec))!='534bcd40346c00194e6baac9de6416a4bbce384c9061e5923f46eb09c617180f':raise RuntimeError('verifier changed')
    if shutil.disk_usage(b).free<1_500_000_000:raise RuntimeError('low disk space')
    now=datetime.datetime.now()
    name=now.strftime('%Y%m%d-%H%M%S')+'.zip'
    dst=b/name
    if dst.exists():raise FileExistsError(name)
    items={}
    with zipfile.ZipFile(seed) as src:
        for n in src.namelist():
            if n.startswith('本机续写/'):items[n]=src.read(n)
    for folder in ['device-tools','docs','fix','screenshots','results']:
        for f in (root/folder).rglob('*'):
            if not f.is_file() or f.name.startswith('.'):continue
            key=f.relative_to(root).as_posix()
            if (ref/key).is_file() or (folder=='screenshots' and re.fullmatch(r'[JLCSR][0-9]{2}-(Loon|Stash)-(iPhone|Mac)-[\w.-]+\.png',f.name)) or (folder!='screenshots' and re.fullmatch(r'continue_[\w.-]+\.(md|py|json|patch|yaml|conf)',f.name)):
                items[key]=read(f)
    if len(set(n for n in items if n.endswith('.png')))<375:raise RuntimeError('incomplete screenshot set')
    for f in ref.rglob('*'):
        if f.is_file() and not f.name.startswith('.') and f.relative_to(ref).parts[0]!='milestones' and f.relative_to(ref).as_posix() not in items:raise RuntimeError('baseline file missing')
    candidate='fix/loon-jiakuan-9daa3f9-patched-candidate.conf'
    items[candidate]=read(root/candidate)
    if digest(items[candidate])!='75687dd7bebda63dd12414d2b5fe036cd5d76c9ab3eb98c107070205213d979b':raise RuntimeError('unexpected public candidate')
    shot_index='results/continue_capture.json'
    if shot_index in items:
        photos=json.loads(items[shot_index])
        indexed={t['file'] for t in photos}
        additions={Path(n).name for n in items if n.startswith('screenshots/') and not (ref/n).is_file()}
        if len(indexed)!=len(photos) or indexed!=additions:raise RuntimeError('unpaired screenshot index')
        if any(digest(items['screenshots/'+t['file']])!=t['sha256'] for t in photos):raise RuntimeError('screenshot checksum')
    ms='20261219-Loon-in-progress.md'
    items['本机续写/'+ms]=read(root/'milestones'/ms)
    for n in ('20261220-0927-续测进度.md','20261220-0946-续测交接.md','20261220-0950-交接提示词-修正版.md','续测记忆.md'):
        items['本机续写/'+n]=read(b/n)
    items['本机续写/handoff-prompt.md']=read(b/'接手提示词.txt')
    lead=('已校验断点 '+name+'，详见第十节起及本文末尾。当前工作目录优先，订阅窗口须单独开启。恢复后里程碑在恢复目录根下，旧 report23.py 会覆盖接续内容，请以现存报告为准。\n\n').encode()
    notes=read(b/'最近进度.md')
    if notes.startswith('已校验断点 '.encode()):notes=notes.split(b'\n\n',1)[1]
    items['断点说明.md']=items['本机续写/progress-note.md']=lead+notes
    sums={k:digest(v) for k,v in items.items()}
    part=b/('.'+name+'.part')
    try:
        with zipfile.ZipFile(part,'x',zipfile.ZIP_DEFLATED,compresslevel=4) as z:
            for k,v in items.items():z.writestr(k,v,compress_type=zipfile.ZIP_STORED if k.endswith('.png') else zipfile.ZIP_DEFLATED)
            z.writestr('SHA256.json',json.dumps(sums,ensure_ascii=False,sort_keys=True))
        check=subprocess.run([sys.executable,'-B',str(rec),str(part)],check=True,capture_output=True,text=True)
        os.link(part,dst)
        if read(b/'最近进度.md').split(b'\n\n',1)[-1]==notes or read(b/'最近进度.md')==notes:write(b/'最近进度.md',lead+notes)
        print(name,check.stdout.strip(),flush=True)
    finally:
        if part.exists():part.unlink()
if __name__=='__main__':
    if sys.argv[1:] not in (['--once'],['--session']):raise SystemExit('use --once or --session')
    session=sys.argv[1:] == ['--session']
    with (b/'.1219-session.lock').open('a') as guard:
        if session:fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if session:print('session pid',os.getpid(),flush=True)
        finish=time.monotonic()+24*3600
        while True:
            started=time.monotonic()
            with (b/'.1219-writing.lock').open('a') as mutex:
                fcntl.flock(mutex,fcntl.LOCK_EX)
                once()
            if not session or started+1710>finish:break
            time.sleep(max(0,started+1710-time.monotonic()))
