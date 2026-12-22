"""Create new local Loon profiles with one difference, removing only an empty hostname.
Nothing is printed from profile contents. No permissions or existing files are changed."""
import pathlib,os,re,json,sys
W=pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0,str(W/'device-tools'))
from network_guard import call,stamp
from handover import which,NAMES
ROOT=pathlib.Path('/Library/Application Support/com.loon.Loon/config')
def security_part(v):
 parts=re.split(rb'(?im)^\[mitm\][^\S\n]*\n',v)
 assert len(parts)==2
 return parts[-1].strip()
def create():
 os.umask(0o077)
 d=call('doctor')
 assert which(d)=='original' and d['permissions']['mitm'] is False and d['vpnStatus']=='connected'
 standard=b'skip-server-cert-verify = false'
 assert security_part((ROOT/NAMES['original']).read_bytes())==standard
 log={'at':stamp(),'permission_enabled':False,'baseline_no_skip_cert_verify':True,'profiles':{}}
 pending=[]
 for typ,v in [('home','jiakuan'),('simple','simple')]:
  base=(ROOT/NAMES[typ]).read_bytes()
  original_public=(W/'input'/('loon-'+v+'.conf')).read_bytes()
  assert re.sub(rb'(?m)^Mac1222-'+v.encode()+rb' = [^\n]*\n',b'',base)==original_public
  assert base.count(b'\nhostname = \n')==1
  new=base.replace(b'\nhostname = \n',b'\n')
  assert security_part(new)==standard and security_part(base)!=standard
  out=ROOT/(NAMES[typ][:-5]+'-空项对照.conf')
  assert not out.exists() and not out.is_symlink()
  pending.append((typ,out,new))
 for typ,out,new in pending:
  with os.fdopen(os.open(out,os.O_WRONLY|os.O_CREAT|os.O_EXCL|os.O_NOFOLLOW,0o600),'wb') as f:f.write(new);f.flush();os.fsync(f.fileno())
  assert out.read_bytes()==new
  log['profiles'][typ]={'only_change':'omit empty hostname line','validate':call('profile','validate',str(out)).get('valid'),'same_security_section_as_original':True}
 with (W/'results/blank-hostname.json').open('x') as f:json.dump(log,f,indent=2)
 print(log)
if __name__=='__main__':create()
