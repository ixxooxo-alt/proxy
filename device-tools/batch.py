"""Mac 批次调度。需要独立副本测试许可。没有 --apply 不执行，逐个调用诊断脚本并核实已清理再开始下一项。"""
import sys, pathlib, json,time
P=pathlib.Path(__file__).resolve().parent
if (P/'deliver/device-tools').is_dir():P=P/'deliver/device-tools'
sys.path.insert(0,str(P))
import diagnose as d
if __name__=='__main__' and sys.argv[1:2]==['--apply']:
 for entry in sys.argv[2:]:
  if (P.parent/'results'/'STOP').exists():break
  opts=entry.split('+');d.measure(opts)
  latest=max((P.parent/'results').glob('local-test-*.json'),key=lambda p:p.stat().st_mtime_ns)
  o=json.loads(latest.read_text())
  if not all(o.get(k)for k in ['restored','removed','initial_selection_restored'])or o.get('STOP') or o.get('error') or o['changes']!=opts or not o.get('load',[False])[0] or o.get('recording_after')!='stopped':print('stop batch');break
  if entry!=sys.argv[-1]:time.sleep(3)
