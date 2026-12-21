from pathlib import Path
import sys,unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_probe_variant import BASE,SCOPES,CONTROL,ORIGINAL,variant,revert,compare,locate

class Probe(unittest.TestCase):
    def setUp(self):self.src=BASE.read_bytes()
    def test_all(self):
        self.assertEqual(len(compare()),5)
    def test_default(self):
        for scope in SCOPES:
            self.assertEqual(revert(variant(self.src,scope),scope),self.src)
    def test_only_one_field(self):
        for scope in SCOPES:
            alt=variant(self.src,scope)
            self.assertEqual(alt.count(ORIGINAL.encode()),self.src.count(ORIGINAL.encode())-1)
            self.assertEqual(alt.count(CONTROL.encode()),self.src.count(CONTROL.encode())+1)
            self.assertEqual(alt.replace(CONTROL.encode(),ORIGINAL.encode()),self.src)
    def test_private_input_refused(self):
        self.assertRaises(ValueError,variant,self.src+b"\n# local\n","General")
    def test_no_bulk(self):
        for x in (None,["香港"],"ALL","香港·手动","X\nY","新加坡家宽 ",""):
            self.assertRaises(ValueError,variant,self.src,x)
    def test_wrong_scope(self):
        self.assertRaises(ValueError,revert,variant(self.src,"香港"),"General")
    def test_ambiguous(self):
        text="[General]\n"+("proxy-test-url = "+ORIGINAL+"\n")*2
        self.assertRaises(ValueError,locate,text,"General",ORIGINAL)
    def test_misplaced(self):
        self.assertRaises(ValueError,locate,"[Proxy Group]\nproxy-test-url = "+ORIGINAL,"General",ORIGINAL)
    def test_tamper(self):
        a=variant(self.src,"新加坡").replace(b"interval = 300",b"interval = 60",1)
        self.assertRaises(ValueError,revert,a,"新加坡")
    def test_double(self):
        self.assertRaises(ValueError,variant,variant(self.src,"General"),"香港")

if __name__=="__main__":unittest.main()
