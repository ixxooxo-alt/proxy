"""Run offline with python3 -I -B device-tools/continue_probe_pairs_test.py."""
from pathlib import Path
from copy import deepcopy
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_probe_pairs import analyze,read,describe

class Pairs(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.spec,cls.index=read()
    def setUp(self):
        self.d,self.i=deepcopy(self.spec),deepcopy(self.index)
        self.a,self.b=self.d["runs"]
    def fail_check(self): self.assertRaises(ValueError,analyze,self.d,self.i)
    def test_profile_event(self):
        result=analyze(self.d,self.i)
        self.assertEqual(result["noncomparable"],["different_url"])
        self.assertFalse(result["matched_probe_parameters_and_time"])
        self.assertEqual(len(result["pairs"]),15)
        gaps=[x["gap_s"] for x in result["pairs"]]
        self.assertEqual((min(gaps),max(gaps)),(163.001,166.166))
        r=result["runs"]
        self.assertEqual([r[k]["web_ms"]["at_least_one_second"] for k in ("B08","A08")],[6,0])
        self.assertEqual([r[k]["tcp_ms"]["median_ms"] for k in ("B08","A08")],[83,85])
        self.assertIsNone(result["isolated_cause"])
    def test_matched_does_not_prove_route(self):
        self.a["url"]=self.b["url"]
        r=analyze(self.d,self.i)
        self.assertTrue(r["matched_probe_parameters_and_time"])
        self.assertIsNone(r["route_verdict"])
        self.assertIsNone(r["business_verdict"])
        self.assertIsNone(r["isolated_cause"])
    def test_timeout_different(self):
        self.b["timeout_s"]=2
        self.assertIn("different_timeout_s",analyze(self.d,self.i)["noncomparable"])
    def test_timeout_has_no_numeric_imputation(self):
        self.assertIsNone(describe(["Timeout"])["median_ms"])
        self.assertEqual(describe(["Timeout",58,62])["median_ms"],60)
        self.assertEqual(describe([999,1000,"Timeout"])["at_least_one_second"],1)
    def test_reused_image(self):
        self.a["rounds"][1]["evidence"]=self.a["rounds"][0]["evidence"]
        self.fail_check()
    def test_reused_time(self):
        q=self.b["rounds"][0]["points"]
        q[1]["start"]=q[0]["start"]
        self.fail_check()
    def test_wrong_node(self):
        self.b["rounds"][1]["points"][0]["node"]="SG09"
        self.fail_check()
    def test_missing_last(self):
        self.b["rounds"][-1]["points"].pop()
        self.fail_check()
    def test_untrusted_target(self):
        self.a["url"]="https://invalid.invalid"
        self.fail_check()
    def test_invalid_readout(self):
        self.a["rounds"][0]["points"][0]["tcp_ms"]=False
        self.fail_check()
    def test_previous_profile_display(self):
        self.a["display"]=self.b["display"]
        self.fail_check()
    def test_cache_as_postmeasurement(self):
        self.a["rounds"][0]["evidence"]=self.a["before"]
        self.fail_check()
    def test_without_restore(self):
        self.i.pop(self.d["display_restored"])
        self.fail_check()

if __name__=="__main__":unittest.main()
