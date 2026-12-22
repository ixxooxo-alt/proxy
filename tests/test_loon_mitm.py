"""Loon 的 [MITM] 段：不写空的 hostname。2026-12-22 使用者的 Mac（Loon 0.6.0 (1030)）上，loon-cli 切换到带着“hostname = ”空行的配置时报
mitm_disabled、不肯切换，去掉这一行两份都能切换（审核分支 audit/loon-mac-20261222 的 T01，补丁 fix/T01-v2-source.patch）。"""
import re
import unittest

from helpers import outputs


class Mitm(unittest.TestCase):
    def test_no_empty_hostname(self):
        files = [rel for rel in outputs() if re.fullmatch(r"loon/loon[\w-]*\.conf", rel)]
        self.assertEqual(len(files), 5)
        for rel in files:
            head, tail = re.split(r"(?m)^\[MITM\]\n", outputs()[rel])
            self.assertEqual([x for x in tail.splitlines() if x], ["skip-server-cert-verify = false"], rel)
            self.assertNotRegex(head, r"(?m)^hostname\b", rel)


if __name__ == "__main__":
    unittest.main()
