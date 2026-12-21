"""Synthetic controls and the D05-D06-D07 observation chain. No client access."""
from dataclasses import replace
from pathlib import Path
import json
import sys
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parent))
from continue_alias_repair import Seen,Refuse,propose
from continue_assess import ROOT, manifest,verify

A="https://primary.invalid/in?id=a=b&enc=%2C"
B="https://secondary.invalid/in?id=c=d"
EXAMPLE=("\ufeff[General]\r\n"+"# only a synthetic fixture\r\n"*14+
         "[Remote Proxy]\r\n"
         " MESL = "+A+", udp=true, enabled = TRUE, server-dns=\"system\"\r\n"
         "\tMESL  = "+B+", fast-open=false, enabled=false, sni=false\r\n"
         "[Proxy Group]\r\nProxy = select,Auto,Fallback,MESL,img-url=https://example.invalid/icon\r\n"
         "AI = select,Proxy,Auto,Fallback,MESL\r\n"
         "[Rule]\r\nDOMAIN-SUFFIX,example.invalid,AI").encode()
SEEN=Seen(17,174,18,0,"MESL",True)


class Repair(unittest.TestCase):
    def test_exactly_one_field(self):
        result=propose(EXAMPLE,SEEN,"zero")
        self.assertEqual(result,EXAMPLE.replace(b"\tMESL  =",b"\tzero  ="))
        self.assertEqual(result.replace(b"\tzero  =",b"\tMESL  ="),EXAMPLE)

    def test_lf_and_bom(self):
        for data in [EXAMPLE[3:],EXAMPLE.replace(b"\r\n",b"\n"),EXAMPLE+b"\r\n"]:
            with self.subTest(n=len(data)):
                self.assertEqual(propose(data,SEEN,"disabled_1"),
                                 data.replace(b"\tMESL  =",b"\tdisabled_1  ="))

    def reject(self,data=EXAMPLE,seen=SEEN,new="zero"):
        with self.assertRaises(Refuse) as ctx:
            propose(data,seen,new)
        msg=str(ctx.exception)
        self.assertTrue(all(v not in msg for v in (A,B,"https", "MESL","id=",".invalid")))

    def test_requires_current_observations(self):
        for opts in ({"disabled_listed":1},{"disabled_listed":None},{"listed":0},{"listed":True},
                     {"listed":-1},{"active_line":18},{"disabled_line":19},{"active_line":16},
                     {"inactive_copy":False},{"inactive_copy":1},{"alias":"Mesl"}):
            with self.subTest(opts=opts):self.reject(seen=replace(SEEN,**opts))

    def test_requires_unambiguous_disabled_source(self):
        for old,new in [(b"enabled=false",b"enabled=true"),(b"enabled = TRUE",b"enabled=false"),
                        (b"enabled=false",b"enabled=false, ENABLED=true"),
                        (b"enabled=false",b"other=false"),(b"enabled=false",b"enabled=0"),
                        (b"enabled=false",b'enabled="false"'),(b"\tMESL",b"\tXYZ"),
                        (b"fast-open=false",b'x="abc,enabled=false"'),
                        (b"fast-open=false",b"udp=true,udp=false"),
                        (B.encode(),b""),(B.encode(),b"file:///tmp/unexpected"),
                        (B.encode(),b"https://[not-ipv6"),(B.encode(),b"https://host.invalid:0"),
                        (b"[Remote Proxy]",b"[Remote Proxy]x"),(b"[Proxy Group]",b"[Proxy]"),
                        (b",MESL",b",other")]:
            with self.subTest(case=old):self.reject(EXAMPLE.replace(old,new))

    def test_no_ambiguous_extra_rows(self):
        self.reject(EXAMPLE+b"\r\n[remote proxy]\r\n")
        self.reject(EXAMPLE.replace(b"[Proxy Group]",b"MESL = https://other.invalid, enabled=false\r\n[Proxy Group]"))
        self.reject(EXAMPLE.replace(b"[Proxy Group]",b"other = https://other.invalid, enabled=true\r\n[Proxy Group]"))

    def test_name_collisions(self):
        for val in ("MESL","mesl","Fallback","Direct","AI","Proxy","REJECT","Foo,bar","a\nb",""):
            with self.subTest(val=val):self.reject(new=val)
        self.reject(EXAMPLE.replace(b",Proxy,",b",Zero,"))
        self.reject(EXAMPLE+b"\r\n[Proxy]\r\nmESL = example")
        self.reject(EXAMPLE+b"\r\n[Remote Filter]\r\nzErO = example")

    def test_unsupported_bytes_and_repeated_application(self):
        self.reject(b"\xff")
        self.reject(EXAMPLE+b"\x00")
        self.reject(EXAMPLE+b"\xe2\x80\xa9")
        self.reject(EXAMPLE.replace(b"\r\n",b"\r"))
        self.reject(propose(EXAMPLE,SEEN,"zero"))


def observed():
    images=manifest()
    records=json.loads((ROOT/"results/continue_requests.json").read_bytes())
    rows={r["sample"]:r for r in records}
    outcomes={x["sample"]:x for x in verify(records,images)}
    keys=("D05","D06","D07")
    res=[]
    for key in keys:
        r=rows[key]
        failed=key=="D06"
        if not (r["requested"]=="SG12-HOME" and r["host"]=="claude.ai"
                and r["fresh_private_tab"] and r["correlated"] and r["warning"]==failed
                and r["terminal"]==("HK01" if failed else "SG12-HOME")
                and r["loc"]==("CA" if failed else "SG")
                and r["profile"]==("local-copy-duplicate-disabled" if failed else "local-copy-zero-unique-disabled")
                and outcomes[key]["eligible_route_sample"]!=failed):
            raise ValueError("trial mismatch")
        for tag,col in (("Exit","trace"),("Log","log")):
            if not r[col].startswith("C08-Loon-iPhone-"+key+"-"+tag+"-"):
                raise ValueError("evidence mismatch")
        for tag in ("TS","AI")+(("Selected",) if key=="D05" else ("Alias","Active")):
            if len([k for k in images if k.startswith("C08-Loon-iPhone-"+key+"-"+tag+"-")])!=1:
                raise ValueError("trial reference missing")
        res.append({k:r[k] for k in ("sample","id","profile","requested","terminal","warning","loc")})
    if len({(rows[k]["scope"],rows[k]["id"]) for k in keys})!=3:
        raise ValueError("duplicate connection")
    if not (rows["D05"]["request_time"] < rows["D06"]["request_time"] < rows["D07"]["request_time"]):
        raise ValueError("sequence mismatch")
    return res


class Trial(unittest.TestCase):
    def test_reversal(self):
        self.assertEqual(len(observed()),3)


if __name__=="__main__":
    if sys.argv[1:]==["--observation"]:
        print(json.dumps(dict(observations=observed(),
            scope="脱敏人工转录与截图摘要一致性复核。未对私人原文件执行代码。未声称自动读懂图像。"),
            ensure_ascii=False,indent=2))
    else:
        unittest.main()
