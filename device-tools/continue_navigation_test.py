"""Read-only tests. The P101 page is the regression for duplicate navigation counts."""
from pathlib import Path
import json,sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_navigation import ROOT,manifest,group
class TestNavigation(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
    cls.images=manifest()
    cls.rows=json.loads((ROOT/'results/continue_requests.json').read_bytes())
    cls.pair=[r for r in cls.rows if r.get('navigation')=='P101']
 def test_retry_pair(self):
    data=group(self.pair,self.images)
    self.assertEqual(len(data),1)
    self.assertEqual(data[0]['zero_byte_connections'],[6217])
    self.assertEqual(data[0]['eligible_connection'],6223)
    self.assertEqual(data[0]['first_to_eligible_start_s'],10.014)
    self.assertIsNone(data[0]['recovery_time_s'])
    self.assertIsNone(data[0]['retry_owner'])
 def test_upload_only_on_p400b(self):
    pair=[r for r in self.rows if r.get('navigation')=='P400B']
    r=group(pair,self.images)[0]
    self.assertEqual(r['zero_byte_connections'],[])
    self.assertEqual(r['uplink_only_connection_ids'],[16774])
    self.assertEqual(r['eligible_connection'],16776)
    self.assertEqual(r['first_to_eligible_start_s'],5.03)
    self.assertIsNone(r['retry_owner'])
    self.assertIsNone(r['recovery_time_s'])
 def test_zeros_are_not_uploads(self):
    self.assertEqual(group(self.pair,self.images)[0]['uplink_only_connection_ids'],[])
 def test_omitted_traffic_is_unknown(self):
    row=dict(self.pair[0])
    row.pop('up_kb')
    r=group([row],self.images)[0]
    self.assertEqual(r['uplink_only_connection_ids'],[])
    self.assertEqual(r['zero_byte_connections'],[])
 def test_reuse(self):
    self.assertIsNone(group(self.rows,self.images)[1]['eligible_connection'])
 def test_order(self):
    with self.assertRaises(ValueError):group(self.pair[::-1],self.images)
 def test_mixed_navigation(self):
    for change in [dict(host='a.invalid'),dict(action_start='other'),dict(action_end=None)]:
        with self.assertRaises(ValueError):group([self.pair[0],dict(self.pair[1],**change)],self.images)
 def test_no_inference_on_failed_page(self):
    r=group(self.pair[:1],self.images)[0]
    self.assertIsNone(r['eligible_connection'])
    self.assertIsNone(r['first_to_eligible_start_s'])
 def test_guard_any_unsafe_leg(self):
    for change in [dict(terminal='DIRECT'),dict(loc='CN'),dict(loc='JP')]:
        r=group([dict(self.pair[0],**change),self.pair[1]],self.images)[0]
        self.assertTrue(r['stop'])
        self.assertIsNone(r['eligible_connection'])
 def test_ambiguous_log(self):
    r=dict(self.pair[1],id=6225,sample='synthetic')
    with self.assertRaises(ValueError):group(self.pair+[r],self.images)
if __name__=='__main__':unittest.main()
