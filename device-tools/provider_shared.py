"""Run only after explicit permission for a shared AI test and confirmation that login apps have exited."""
import time,pathlib,sys
W=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from provider_us import source_valid,call,get,label,closed,check,ok,backup_ok,sample,ROOT,NAMES,which,node_by_name,trace,select,event
def run():
 source=source_valid(call('doctor'))
 assert closed() and ok(check()) and backup_ok(sample('original_shared_pre'))
 before=get('AI');proxy=get('Proxy');node=node_by_name('美国 13 家宽')
 assert label(before)==label(proxy)=='台湾 08 家宽'
 assert call('doctor').get('permissions',{}).get('network_testing') is True
 result=call('benchmark','node',node,timeout=18)
 if result.get('result')!='success':
  event('stop_benchmark_failed');return
 assert closed()
 event('shared_before',old=label(before),new=label(node),proxy=label(proxy),benchmark=True)
 try:
  select('AI',node)
  assert get('AI')==node and get('Proxy')==proxy
  event('shared_readback',AI=label(get('AI')))
  for j in range(3):trace('original','AI',j+1)
 finally:
  if which(call('doctor'))=='original':
   for i in range(3):
    try:
     select('AI',before)
     if get('AI')==before:break
    except RuntimeError:time.sleep(1)
   restored=get('AI')==before and get('Proxy')==proxy
   event('shared_after',AI=label(get('AI') or ''),proxy=label(get('Proxy') or ''),restored=restored,original_file_equal=source==(ROOT/NAMES['original']).read_text(),checks=check())
   assert restored

