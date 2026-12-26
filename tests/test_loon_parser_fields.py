"""Loon 的节点改名只动节点名。所有输入为虚构数据，非真机结果。"""
import unittest
import yaml
from test_backup import NODE, b64, loon, qx

@unittest.skipUnless(NODE, "需要 node 运行解析器")
class LoonParserFields(unittest.TestCase):
    def yaml_case(self, source):
        expected = yaml.safe_load(source)
        for item in expected["proxies"]:
            item["name"] += "·A"
        results = loon(source, b64(source), "\ufeff" + source, source.replace("\n", "\r\n"))
        for i, out in enumerate(results):
            self.assertEqual(out, results[0], i)
        try:
            parsed = yaml.safe_load(results[0])
        except yaml.YAMLError:
            self.fail("改名后 YAML 无法再解析")
        self.assertEqual(parsed, expected)
        return results[0]

    def test_quoted_before(self):
        raw = "proxies:\n  - {type: ss, password: 'sample, name: fake', name: 台湾 01, server: fixture.invalid, port: 443, cipher: aes-128-gcm}\n"
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_comment_before(self):
        raw = "proxies:\n  - type: ss  # name: example\n    name: 台湾 01\n    server: fixture.invalid\n    port: 443\n    cipher: aes-128-gcm\n    password: synthetic\n"
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_nested_before(self):
        raw = ("proxies:\n  - type: vmess\n    network: ws\n    ws-opts:\n      headers:\n        name: nested\n"
               "    name: 台湾 01\n    server: fixture.invalid\n    port: 443\n    uuid: 00000000-0000-0000-0000-000000000000\n    cipher: auto\n")
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_native_tag(self):
        raw = '[DNS]\ndns-server = system\n[Proxy]\n台湾 01 = AnyTLS,fixture.invalid,443,"synthetic, tag=example",tls-name=fixture.invalid\n'
        expected = raw.replace("台湾 01", "台湾 01·A")
        self.assertEqual(loon(raw, b64(raw)), [expected] * 2)

    def test_native_spacing(self):
        raw = '  台湾 01 = AnyTLS,fixture.invalid,443,"synthetic, tag=example"  \n'
        self.assertEqual(loon(raw), [raw.replace("台湾 01", "台湾 01·A")])

    def test_one_line_list(self):
        raw = "proxies: [{type: ss, name: 台湾 01, server: fixture.invalid, port: 443, cipher: aes-128-gcm, password: synthetic}]\n"
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_nested_flow_and_quotes(self):
        self.yaml_case("""proxies:
- {opts: {name: n}, ports: [1, 2], "name": "台湾, 01", type: ss}
- {type: ss, password: "n, name: x", 'name': 'it''s 日本 02'}
- type: ss
  # name: 注释
  "name": 韩国 03  # name: 忽略
proxy-groups:
- name: 外面
  type: select
""")

    def test_multiple_inline_maps(self):
        self.yaml_case("""proxies: [ {type: ss, name: '新加坡, 01'}, {name: "日本 02", x: [4, 5]} ] # 外部注释
rules:
  - MATCH,Proxy
""")

    def test_whole_mapping_with_outer_fields(self):
        raw = ("# 文档\n  {meta: {name: 外层, proxies: [a]}, proxies: [{type: ss, password: 'x, tag=trap', "
               "headers: {name: 内层}, name: 台湾 01}], rules: ['MATCH,Proxy']} # 保留\n")
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_compact_json(self):
        raw = '{"proxies":[{"name":"台湾 01","type":"ss","x":[1,2]}],"name":"原样"}'
        self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", "台湾 01·A"))

    def test_bare_dash(self):
        self.yaml_case("""proxies:
  -
    options:
      name: 内层
    type: ss
    name: 日本 02
  -  type: ss
     name: 台湾 03
""")

    def test_plain_and_comment(self):
        raw = "proxies:\n - name: 日本#分组 # 不改这一段\n   type: ss\n - name: '台湾''01'\n   type: ss\n"
        self.assertIn("# 不改这一段", self.yaml_case(raw))

    def test_flow_comment_with_brackets(self):
        for raw in ["proxies: [{name: 台湾 01}] # ] name: 例子\n",
                    "proxies:\n- {name: 台湾 01, x: 'a } # }'} # } name: 例子\n"]:
            self.assertEqual(self.yaml_case(raw), raw.replace("台湾 01", '"台湾 01·A"'))

    def test_multiline_fallback(self):
        raw = "proxies:\n  - name: 日本 01\n  - name: 台湾\n      02\n    type: ss\n"
        self.assertEqual(yaml.safe_load(raw)["proxies"][1]["name"], "台湾 02")
        self.assertEqual(loon(raw, b64(raw)), [raw] * 2)

    def test_quantumult_tag(self):
        line = "trojan=fixture.invalid:443, password=x, tag = 香港 01, udp-relay=true"
        self.assertEqual(qx((line, "A")), [{"content": line.replace("香港 01", "香港 01·A")}])

    def test_no_change_outside_node_resource(self):
        raw = "proxies: [{name: 例子, type: ss}]"
        self.assertEqual(loon(raw, kind=2), [raw])
        self.assertEqual(loon(raw, argument=""), [raw])

    def test_unhandled_documents_unchanged(self):
        values = [
            "proxies:\n  - type: ss\n    obj:\n      name: 内层\n",
            "proxies:\n  - name: |\n      多行\n    type: ss\n",
            "proxies:\n  - name: 甲\n    name: 乙\n",
            "proxies:\n  - name: 甲\nproxies:\n  - name: 乙\n",
            "proxies: [{type: ss, name: 甲",
            "proxies:\n - name: 甲\n - *second\n",
            "{proxies: [{name: 甲}], proxies: [{name: 乙}]}",
            "{x: 'test, tag=trap', nested: {proxies: [{name: 内层}]}}",
            "proxies:\n - name: 甲\n - {type: ss, server: fixture.invalid}\n",
            "proxy-groups:\n  - name: z\n    proxies: [a, b]\n    note: 'a, tag=trap'\n",
            "proxies:\n - name: 甲\n---\nother: 文本\n",
            'other:\n - value: "x, tag=inside"\n',
        ]
        self.assertEqual(loon(*values), values)
