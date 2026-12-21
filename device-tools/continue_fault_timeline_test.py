from pathlib import Path
from copy import deepcopy
import unittest,sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_fault_timeline import evaluate,read
from continue_series import read as series_read,evaluate as series_evaluate

class FaultTimeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original,cls.requests,cls.manifest=read()
    def setUp(self):
        self.s=deepcopy(self.original)
        self.rows=deepcopy(self.requests)
        self.index=deepcopy(self.manifest)
    def result(self):
        return evaluate(self.s,self.rows,self.index)
    def test_split_timeline(self):
        r=self.result()
        self.assertEqual((r['actions'],r['distinct_time_stamps']),(16,15))
        self.assertEqual(r['action_span_s'],121.5)
        self.assertEqual(r['windows_without_observation'],[0])
        self.assertTrue(r['initial_two_minutes_actions'])
        self.assertEqual(r['first_observation_after_trigger_s'],17.329)
        self.assertEqual(r['independently_mapped_success_ids'],[])
        self.assertFalse(r['all_routes_verified'])
        self.assertIsNone(r['exact_failover_s'])
        self.assertIsNone(r['windows'][1]['observations'][0]['request_owner'])
    def test_gap(self):
        del self.s['actions'][5]
        self.assertFalse(self.result()['initial_two_minutes_actions'])
    def test_reordered(self):
        self.s['actions'][3],self.s['actions'][4]=self.s['actions'][4],self.s['actions'][3]
        self.assertRaises(ValueError,self.result)
    def test_cross_frame(self):
        k=self.s['records'][3]['exit']
        self.index[k]['monotonic_ns']+=1
        self.assertRaises(ValueError,self.result)
    def test_same_ts(self):
        self.s['records'][2]['server_time']=self.s['records'][1]['server_time']
        self.assertRaises(ValueError,self.result)
    def test_foreign(self):
        self.s['records'][1]['host']='other.invalid'
        self.assertRaises(ValueError,self.result)
    def test_alert(self):
        self.s['records'][0]['loc']='CN'
        self.assertEqual(self.result()['unsafe_observations'],['unexpected-region'])
    def test_probe(self):
        next(r for r in self.rows if r['sample']=='P501a')['active_probe']=True
        self.assertRaises(ValueError,self.result)
    def test_other_navigation(self):
        self.s['sample']='P501B'
        self.assertRaises(ValueError,self.result)
    def test_restore(self):
        all_series,records,images=series_read()
        case=next(x for x in all_series if x['key'].endswith('-P502'))
        r=series_evaluate(case,records,images)
        self.assertEqual(r['linked_response_count'],5)
        self.assertEqual([k['terminal'] for k in r['rows']],['KR01-HOME']+['KR03-HOME']*4)
        self.assertIsNone(r['exact_recovery_s'])
        self.assertEqual(r['first_target_action_s'],60.003)
        self.assertEqual(r['first_target_capture_s'],62.344)
        self.assertFalse(r['service_login_verified'])

if __name__=='__main__':unittest.main()
