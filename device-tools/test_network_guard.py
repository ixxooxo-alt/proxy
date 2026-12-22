"""No network actions. Model the FlClash button labels observed on this Mac."""
from pathlib import Path
import unittest, runpy
from unittest.mock import Mock
g=runpy.run_path(str(Path(__file__).with_name('network_guard.py')))['start'].__globals__
class RecoveryTests(unittest.TestCase):
 def test_running_button(self):
  self.assertIn('暂停',g.get('RUNNING_LABELS',()))
  self.assertNotIn('关闭',g.get('RUNNING_LABELS',()))
 def test_block_second_tunnel(self):
  d=dict(loon=True,ipc=True,nodes=174,original=True,cf=True,route4='utun4',flclash=dict(tun=True,button='启动'))
  view=Mock(return_value=d); action=Mock(return_value=True)
  old={k:g[k] for k in ['record','raw','view','pressfc','time']}
  try:
   g.update(view=view,record=Mock(),raw=Mock(return_value=''),pressfc=action,time=Mock())
   try:g['start']()
   except (RuntimeError,AssertionError):pass
   self.assertFalse(action.called,'Second TUN must not be started while Loon is serving')
  finally:g.update(old)
if __name__=='__main__':unittest.main()
