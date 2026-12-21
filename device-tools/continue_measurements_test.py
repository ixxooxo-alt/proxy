"""Synthetic safeguards plus read-only integrity checks against local evidence. Do not start a client."""
from pathlib import Path
import copy,json,unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_assess import manifest,assess,verify,ROOT
from continue_korea import evaluate
class Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.images=manifest()
    cls.rows=json.loads((ROOT/'results/continue_requests.json').read_bytes())
 def test_record_integrity(self):
    self.assertEqual(len(verify(self.rows,self.images)),len(self.rows))
 def test_A_reuse(self):
    self.assertTrue(any('已见' in s for s in list(assess(self.rows[:2]))[-1]['flags']))
 def test_probe_invalidates(self):
    self.assertFalse(next(assess([dict(self.rows[2],active_probe=True)]))['eligible_route_sample'])
 def test_no_new_tab(self):
    self.assertFalse(next(assess([dict(self.rows[2],fresh_private_tab=False)]))['eligible_route_sample'])
 def test_direct(self):
    for change in [dict(terminal='DIRECT'),dict(loc='CN')]:
        result=next(assess([dict(self.rows[2],**change)]))
        self.assertFalse(result['eligible_route_sample'])
        self.assertIn('停止',result['flags'][0])
 def test_no_traffic(self):
    self.assertFalse(next(assess([dict(self.rows[2],down_kb=0)]))['eligible_route_sample'])
 def test_wrong_evidence(self):
    with self.assertRaises(ValueError):verify([dict(self.rows[2],trace='missing')],self.images)
 def test_time_fences(self):
    # Test synthetic annotations using the same source images and timestamps. No test result is persisted.
    data=[x for x in self.images.values() if 'P1-Parent-' in x['file']][:2]
    self.assertEqual(len(data),2)
    spec=dict(phase='synthetic',action_start='2026-12-20T02:48:23.901Z',action_end='2026-12-20T02:48:24.891Z',initial='manual_placeholder',target='backup_01',passive=True,observations=[dict(file=q['file'],state=s) for q,s in zip(data,['manual_placeholder','backup_01'])])
    out=evaluate(spec,data)
    self.assertFalse(out['business_proven'])
    self.assertLess(out['ui_observation_bracket_s'][0],out['ui_observation_bracket_s'][1])
    self.assertIsNone(evaluate(dict(spec,passive=False),data)['ui_observation_bracket_s'])
    with self.assertRaises(ValueError):evaluate(dict(spec,observations=list(reversed(spec['observations']))),data)
    with self.assertRaises(ValueError):evaluate(spec,[data[0],dict(data[1],monotonic_ns=1)])
    with self.assertRaises(ValueError):evaluate(spec,[data[0],dict(data[1],sha256='x')])
    spec['observations'][1]['state']='manual_placeholder'
    self.assertIsNone(evaluate(spec,data)['ui_observation_bracket_s'])
if __name__=='__main__':unittest.main()
