"""Offline regression on the P302/P303 series, including failing controls."""
import unittest
from copy import deepcopy
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_series import evaluate,read


class Series(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        series,cls.req,cls.index=read()
        cls.fixed={q["key"].split("-")[-1]:q for q in series}
    def setUp(self):
        self.r=deepcopy(self.req)
        self.i=deepcopy(self.index)
        self.s=deepcopy(self.fixed["P303"])
    def result(self):
        return evaluate(self.s,self.r,self.i)
    def test_gaps(self):
        x=self.result()
        self.assertEqual(x["action_gaps_s"],[30.584,32.851,26.551])
        self.assertEqual(x["first_target_action_s"],93.451)
        self.assertEqual(x["first_target_capture_s"],93.687)
        self.assertIsNone(x["exact_recovery_s"])
        self.assertEqual(x["linked_response_count"],2)
    def test_late_run(self):
        self.s=deepcopy(self.fixed["P302"])
        x=self.result()
        self.assertTrue(x["two_minutes_of_5_to_10_s_actions"])
        self.assertFalse(x["initial_two_minutes_sampling"])
        self.assertEqual(x["zero_byte_ids"],[11455])
        self.assertEqual(x["linked_response_count"],1)
        self.assertEqual(x["distinct_trace_times"],17)
        self.assertIsNone(x["exact_failover_s"])
        self.assertIsNone(x["retry_owner"])
    def test_collector_restart(self):
        self.s=deepcopy(self.fixed["P401"])
        x=self.result()
        self.assertEqual(x["new_connection_ids"],[19507,19519])
        self.assertEqual(x["distinct_trace_times"],18)
        self.assertEqual(x["linked_response_count"],1)
        self.assertEqual(x["action_span_s"],121.502)
        self.assertEqual(x["cadence_start_after_trigger_s"],106.242)
        self.assertFalse(x["initial_two_minutes_sampling"])
    def test_wrong_run_length(self):
        self.s=deepcopy(self.fixed["P401"])
        self.s["evidence_runs"][0][1]+=1
        self.assertRaises(ValueError,self.result)
    def test_foreign_run(self):
        self.s=deepcopy(self.fixed["P401"])
        self.s["evidence_runs"][1][0]=self.fixed["P302"]["key"]
        self.assertRaises(ValueError,self.result)
    def test_reused_id(self):
        self.s["response_connections"][1]=11892
        self.assertRaises(ValueError,self.result)
    def test_repeated_ts(self):
        q=self.s["observations"]
        q[1]["server_ts"]=q[0]["server_ts"]
        self.assertRaises(ValueError,self.result)
    def test_bad_pair(self):
        q=self.s["observations"]
        q[1]["trace_time"]=q[0]["trace_time"]
        self.assertRaises(ValueError,self.result)
    def test_cross_frame(self):
        info=self.i[self.s["observations"][0]["trace_time"]]
        info["monotonic_ns"]+=100
        self.assertRaises(ValueError,self.result)
    def test_control_clock_drift(self):
        for tag in ("trace_time","trace_result"):
            self.i[self.s["observations"][1][tag]]["monotonic_ns"]+=1000000000
        self.assertRaises(ValueError,self.result)
    def test_ctl_before_trigger(self):
        self.s["observations"][0]["action_start"]=self.s["trigger_start"]
        self.assertRaises(ValueError,self.result)
    def test_direct(self):
        next(r for r in self.r if r["sample"]=="P303c")["terminal"]="DIRECT"
        x=self.result()
        self.assertIn("direct-or-CN",x["stop_reasons"])
        self.assertIsNone(x["first_target_action_s"])
    def test_disallowed_trace(self):
        self.s["observations"][0]["loc"]="CN"
        x=self.result()
        self.assertIn("direct-or-CN",x["stop_reasons"])
        self.assertIsNone(x["first_target_capture_s"])
    def test_probe(self):
        next(r for r in self.r if r["sample"]=="P303c")["active_probe"]=True
        x=self.result()
        self.assertIsNone(x["first_target_action_s"])
        self.assertIn("warning-or-manual-test",x["stop_reasons"])
    def test_mismatched_log(self):
        self.s["response_connections"]=[None,None,11895,11892]
        self.assertRaises(ValueError,self.result)
    def test_bad_server_date(self):
        self.s["observations"][-1]["server_ts"]+=86400
        self.assertRaises(ValueError,self.result)


if __name__=="__main__":unittest.main()
