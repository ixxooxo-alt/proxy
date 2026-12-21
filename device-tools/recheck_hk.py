"""Mac Loon 的手动改选核验工具。默认只读香港三个组，不改选择，不测速。需 CLI 查询权限。
仅当使用者主动执行 --recheck 时，检查已连的家宽测试配置、选中项和上层组，单测所选节点，必要时只对实际使用的香港组测速。
--recheck 需网络测试、请求记录已开启。复核新连接，不改配置、不写入日志、不保存地址。只适用于本次家宽结构。
"""
import json,time,re,sys
import diagnose as d
import timeline as tl
import loon_snapshot as sn
def verify(target):
 if not target or not(target==d.HOME or re.fullmatch(r'check-[a-f0-9]{10}\.conf',target))or d.active()!=target:raise ValueError('profile')
 if (sn.OUT/'STOP').exists():raise ValueError('stop')
 if d.cli('doctor').get('vpnStatus')!='connected':raise ValueError('disconnected')
 x=d.cli('policy','get',tl.REG).get('members',[]);y=d.cli('policy','get','Claude').get('members',[])
 if not x or x[0]!=tl.MAN or len(y)!=6 or '国外默认'in y or 'DIRECT'in x+y:raise ValueError('group')
 return tl.state()
def recheck(target):
 z=verify(target);name=z[tl.MAN]['selected']
 if z[tl.DEFAULT]['selected']!=tl.REG or not name or not re.fullmatch(r'(?:🇭🇰 )?香港 \d\d(?: 家宽)?',name):raise ValueError('manual choice not confirmed')
 if d.cli('request','status').get('state')!='recording':raise ValueError('enable recording first')
 result={'start':tl.now(),'before':z,'benchmark':tl.sample(name),'updated':False}
 if result['benchmark']['result']!='success':result['outcome']='selected_node_unavailable';return result
 if verify(target)[tl.MAN]['selected']!=name:raise ValueError('changed')
 first=tl.trace(tl.WEB)[0];result['first']=first
 if first.get('STOP'):result['outcome']='STOP';return result
 if tl.selected({'trace':first},name)and first.get('http')=='200':result['outcome']='already_correct';return result
 if not first['records']:result['outcome']='unconfirmed';return result
 current=verify(target)
 if current[tl.MAN]['selected']!=name or current[tl.DEFAULT]['selected']!=tl.REG:raise ValueError('changed')
 result['before_refresh']=current;result['refresh_start']=tl.now();start=time.monotonic()
 v=d.cli('benchmark','group',tl.REG,timeout=75)
 result['seconds']=round(time.monotonic()-start,3);result['error']=d.err(v)
 if any(x.upper()=='DIRECT'for x in v.get('results',{})):sn.stop()
 result['updated']=d.err(v)=='none';result['after']=verify(target)
 if result['after'][tl.MAN]['selected']!=name:raise ValueError('changed')
 last=tl.trace(tl.WEB)[0];result['last']=last
 result['outcome']='STOP' if last.get('STOP')else ('verified'if last.get('http')=='200'and tl.selected({'trace':last},name)else 'unconfirmed')
 result['end']=tl.now()
 return result
if __name__=='__main__':
 try:
  if sys.argv[1:]==['--recheck']:r=recheck(d.active())
  elif len(sys.argv)==1:r=verify(d.active())
  else:print(__doc__);sys.exit()
  print(json.dumps(r,ensure_ascii=False,indent=1))
 except Exception as e:print('未满足安全前提，未继续',type(e).__name__);sys.exit(1)
