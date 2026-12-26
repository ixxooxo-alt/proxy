"""Private-free regression witnesses for an optional, separate Loon parser output."""
import base64
import csv
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from helpers import ROOT
from generator import backup, verify
from generator.model import load


def script():
    model = load(ROOT, include_local=False)
    source = backup.parser(model)
    from generator.loon_native import render
    return source, render(model)


def run_js(src, inputs):
    with tempfile.TemporaryDirectory() as folder:
        js = Path(folder) / "candidate.js"
        js.write_text(src, encoding="utf8")
        result = subprocess.run(["node", str(Path(ROOT) / "tests/backup_run.js"), str(js)],
                                input=json.dumps(inputs), text=True, encoding="utf8",
                                capture_output=True, check=True, timeout=30)
        return json.loads(result.stdout)


def loon(value, argument="name=A", kind=1):
    return dict(loon=dict(text=value, type=kind, argument=argument))


def ss(name, port="443", password="synthetic", extra=""):
    return (f"{{type: ss, server: test.invalid, port: {port}, cipher: aes-128-gcm, "
            f"password: {password}, name: {name}{extra}}}")


def body(*nodes):
    return "proxies:\n" + "".join("  - " + node + "\n" for node in nodes)


def parsed(value):
    header, *lines = value.splitlines()
    if header != "[Proxy]" or not lines:
        raise AssertionError("expected native subscription with at least one node")
    return [(line.split(" = ", 1)[0], next(csv.reader([line.split(" = ", 1)[1]], strict=True)))
            for line in lines]


@unittest.skipUnless(shutil.which("node"), "requires Node")
class LoonNative(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.baseline, cls.script = script()

    def parse(self, *values):
        return run_js(self.script, [loon(x) for x in values])

    def test_three_clash_nodes_must_be_native(self):
        names = ["台湾 01 试样", "新加坡 02 试样", "日本 03 试样"]
        text = "# Synthetic\nproxies:\n" + "".join(
            f'  - name: "{s}"\n    type: ss\n    server: test.invalid\n    port: {44000 + i}\n'
            '    cipher: aes-128-gcm\n    password: "synthetic-only"\n' for i, s in enumerate(names))
        for answer in self.parse(text, text.replace("\n", "\r\n"), "\ufeff" + text,
                                 base64.b64encode(text.encode()).decode()):
            self.assertEqual(parsed(answer), [(s + "·A", ["Shadowsocks", "test.invalid", str(44000 + i),
                                                        "aes-128-gcm", "synthetic-only"]) for i, s in enumerate(names)])

    def test_metadata_and_credential_preserved(self):
        text = body(ss("节点", password="'x, name: quux'", extra=", udp: false"))
        [(name, row)] = parsed(self.parse(text)[0])
        self.assertEqual(name, "节点·A")
        self.assertEqual(row[4:], ["x, name: quux", "udp=false"])

    def test_comment_and_flow(self):
        text = body(ss("'样本'"))
        values = [text, "proxies: [" + ss("样本") + "]\n",
                  text.replace("  - {type: ss, ", "  - type: ss # name: other\n    ").replace(
                      ", ", "\n    ").replace("}", ""),
                  json.dumps({"proxies": [{"name": "样本", "type": "ss", "server": "test.invalid",
                                            "port": 443, "cipher": "aes-128-gcm", "password": "synthetic"}]},
                             ensure_ascii=False, separators=(",", ":"))]
        for answer in self.parse(*values):
            self.assertEqual(parsed(answer)[0][0], "样本·A")

    def test_batch_suffix_and_replay(self):
        docs = [body(ss("one·A")), body(ss("one"), ss("one·A"))]
        first = self.parse(*docs)
        self.assertEqual([a for a, _ in parsed(first[0])], ["one·A"])
        self.assertEqual([a for a, _ in parsed(first[1])], ["one·A", "one·A·A"])
        self.assertEqual(self.parse(*first), first)

    def test_native_and_foreign_unchanged_against_reference(self):
        docs = [loon('[DNS]\ndns-server = system\n[Proxy]\nN = AnyTLS,test.invalid,443,"x, tag=hold"'),
                loon(body(ss("N")), kind=2), loon(body(ss("N")), argument={}),
                dict(qx=dict(content=body(ss("N")), tag="A")), loon("nonsense"),
                loon("vmess://synthetic#Node"), loon('[Proxy]\nN·A = AnyTLS,test.invalid,443,"s"')]
        self.assertEqual(run_js(self.script, docs), run_js(self.baseline, docs))

    def test_whole_source_fallback(self):
        first = body(ss("good"))
        docs = [first + "  - " + x + "\n" for x in [
            ss("bad", extra=", plugin: unknown"), ss("bad", "0"), ss("bad", "65536"),
            ss("bad", "080"), ss("bad", extra=", skip-cert-verify: true"), ss("good"),
            ss("'x = control'"), ss('"bad\\nname"'), ss("bad", extra=", name: later"),
            ss("bad", password="'unsafe\"quote'"), ss("bad", password="'wrong\\escape'"),
            ss("bad", extra=", __proto__: unsafe"), ss("bad", extra=", udp: yes"),
            ss("bad").replace("type: ss", "type: unknown"), ss("bad").replace("test.invalid", "host/path"),
            ss("bad").replace("type: ss", "type: *alias"), "*anchor", "!tag " + ss("bad"),
        ]]
        docs.extend([first + "dns: {enable: true}\n", first + "hosts: {}\n", first + "rules: []\n",
                     first + "proxy-providers: {}\n", first + first, first + "---\n", first + "  -\n"])
        inputs = [loon(x) for x in docs]
        self.assertEqual(run_js(self.script, inputs), run_js(self.baseline, inputs))

    def test_explicit_transport(self):
        raw = ("proxies:\n  - type: vmess\n    name: Test\n    server: test.invalid\n    port: 443\n"
               "    uuid: 00000000-0000-4000-8000-000000000001\n    cipher: auto\n    alterId: 0\n"
               "    tls: true\n    servername: test.invalid\n    network: ws\n    ws-opts:\n"
               "      path: /sample\n      headers:\n        Host: alt.invalid\n")
        row = parsed(self.parse(raw)[0])[0][1]
        self.assertEqual(row[0], "VMess")
        self.assertTrue({"path=/sample", "host=alt.invalid", "transport=ws", "over-tls=true",
                         "sni=test.invalid", "skip-cert-verify=false", "alterId=0"}.issubset(row))

    def test_tls_modes(self):
        for protocol, native in (("trojan", "Trojan"), ("anytls", "AnyTLS")):
            src = body("{type: " + protocol + ", name: Fixture, server: test.invalid, port: 443, "
                       "password: 'synthetic, x', sni: test.invalid, skip-cert-verify: false}")
            fields = parsed(self.parse(src)[0])[0][1]
            self.assertEqual([fields[0], fields[3]], [native, "synthetic, x"])
            self.assertIn("skip-cert-verify=false", fields)
            inputs = [loon(src.replace("verify: false", "verify: true"))]
            self.assertEqual(run_js(self.script, inputs), run_js(self.baseline, inputs))

    def test_optional_build_has_no_remote_operations(self):
        self.assertFalse(verify.check_backup(backup.PARSER_REL, self.script))
        self.assertNotIn("function loonNativeFormat", self.baseline)
        self.assertEqual(self.script.count("function loonNativeFormat"), 1)
        self.assertEqual(self.script.count("$done("), 1)

    def test_unknown_websocket_header_does_not_disappear(self):
        raw = ("proxies:\n  - type: vmess\n    network: ws\n    ws-opts:\n      headers:\n"
               "        name: nested\n    name: Outer\n    server: test.invalid\n    port: 443\n"
               "    uuid: 00000000-0000-0000-0000-000000000000\n    cipher: auto\n")
        self.assertEqual(self.parse(raw), run_js(self.baseline, [loon(raw)]))
        self.assertIn("name: nested", self.parse(raw)[0])
        self.assertNotIn("[Proxy]", self.parse(raw)[0])

    def test_unsupported_source_is_never_partially_converted(self):
        first = body(ss("ok"))
        cases = [
            first + "  - {type: ss, name: unsupported, burst: true}\n",
            first + "  - {name: bad, type: ss, server: test.invalid, port: 443, password: ''}\n",
            first + "  - " + ss("ok", extra=", udp: true") + "\n",
            first + "  - " + ss("second", extra=", udp: false, udp: true") + "\n",
            first + "  - " + ss("second", password='"X\\r\\n[Host]"') + "\n",
            first + "  - " + ss("second", password='"X\\u2028Y"') + "\n",
            first + "  - " + ss("second", extra=", plugin-opts: {name: example}") + "\n",
            "proxy-groups: []\n" + first,
            "hosts: {origin: alias}\n" + first,
            first + "dns: {nameserver: []}\n",
            first + "proxy-providers: {other: {}}\n",
        ]
        inputs = [loon(item) for item in cases]
        self.assertEqual(run_js(self.script, inputs), run_js(self.baseline, inputs))

    def test_suffix_delimiters_cannot_create_a_native_setting(self):
        values = [loon(body(ss("alpha")), argument={"name": v})
                  for v in ("one\ntwo", "part=break", "two,parts", "x\u2029y")]
        for output in run_js(self.script, values):
            self.assertFalse(output.startswith("[Proxy]"))

    def test_two_styles_and_realistic_batch_size(self):
        names = [f"样本 {i}" for i in range(230)]
        content = [ss(n, password="'one, name: other'") for n in names]
        docs = [body(*content), "proxies: [" + ", ".join(content) + "]"]
        for result in self.parse(*docs):
            rows = parsed(result)
            self.assertEqual([r[0] for r in rows], [n + "·A" for n in names])
            self.assertTrue(all(f[4] == "one, name: other" for _, f in rows))
