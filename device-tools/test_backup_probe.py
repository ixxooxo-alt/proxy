"""Regression for the observed local CONNECT 200 then failed TLS under a single TUN."""
import sys,pathlib,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
import handover
class BackupRoute(unittest.TestCase):
 def sample_state(self):
  return dict(fc={'button':'暂停','tun':False,'sys_proxy':False},http={k:{'connect':200,'exit':0,'http':200} for k in ['cloudflare','openai_robots']})
 def test_verifies_real_connectivity(self):
  self.assertTrue(handover.backup_ok(self.sample_state()))
 def test_connect_only_rejected(self):
  for code in [28,35]:
   row=self.sample_state();row['http']['openai_robots'].update(exit=code,http=0)
   self.assertFalse(handover.backup_ok(row))
 def test_reports_missing(self):
  row=self.sample_state(); row['http'].pop('cloudflare')
  self.assertFalse(handover.backup_ok(row))
 def test_no_second_tunnel(self):
  row=self.sample_state();row['fc']['tun']=True
  self.assertFalse(handover.backup_ok(row))
 def test_no_second_proxy(self):
  row=self.sample_state();row['fc']['sys_proxy']=True
  self.assertFalse(handover.backup_ok(row))
 def test_unreachable_never_reaches_profile_io(self):
  from unittest.mock import patch
  import backup_probe
  row=self.sample_state()
  row['http']['cloudflare'].update(exit=35,http=0)
  with patch.object(handover,'check',return_value={'active':'original'}),patch.object(handover,'ok',return_value=True),patch.object(handover,'closed',return_value=True),patch.object(handover,'period'),patch.object(handover,'inspectfc',return_value=row['fc']),patch.object(backup_probe,'sample',return_value=row),patch.object(handover,'call',return_value={'profiles':[]}) as op:
   try:handover.switch('simple_control')
   except (RuntimeError,AssertionError):pass
   op.assert_not_called()
if __name__=='__main__':unittest.main()
