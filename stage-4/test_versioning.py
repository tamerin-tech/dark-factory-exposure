"""Stage 2 version grammar, equivalence, and order tests."""

import unittest

from versioning import version_key


class VersionTest(unittest.TestCase):
    def ordered(self, ecosystem, versions):
        keys = [version_key(ecosystem, version) for version in versions]
        self.assertTrue(all(left < right for left, right in zip(keys, keys[1:])))

    def equal(self, ecosystem, *versions):
        self.assertEqual(
            len({version_key(ecosystem, version) for version in versions}), 1
        )

    def test_plain_numbers(self):
        self.ordered("plain", ["0.0.0", "1.9.9", "1.10.0", "999999999.0.0"])

    def test_wren_orders_alphanumeric_before_numeric(self):
        self.ordered(
            "wren",
            [
                "1.0.0-A",
                "1.0.0-a",
                "1.0.0-a.2",
                "1.0.0-a.10",
                "1.0.0-1",
                "1.0.0",
                "1.0.1-a",
            ],
        )
        self.equal("wren", "1.4.0-rc.2", "1.4.0-rc.2+exp.7", "1.4.0-rc.2+00000000000")
        self.equal("wren", "1.4.0", "1.4.0+build")

    def test_heron_padding_epochs_and_suffixes(self):
        self.ordered(
            "heron",
            ["2.dev0", "2a0", "2b0", "2rc0", "2rc10", "2.0", "2.post0", "2.1", "1!0"],
        )
        self.equal("heron", "2", "0!2.0", "2.0.0.0.0")
        self.equal("heron", "1!2rc3", "1!2.0.0rc3")

    def test_crane_runs_and_implied_zero(self):
        self.ordered(
            "crane",
            ["1~~", "1~", "1", "1A", "1a", "1a1", "1.", "1+", "2", "10", "1:0"],
        )
        self.ordered("crane", ["2:0.9~rc1-1", "2:0.9", "2:0.9-1", "2:0.9-2"])
        self.equal("crane", "1.02", "0:01.2-00", "1.2-0")
        self.equal("crane", "1a", "1a0", "1a-000")
        self.ordered("crane", ["1a0~1", "1a0"])

    def test_rejects_invalid_grammar(self):
        invalid = {
            "plain": ["01.1.0", "1.1", "1000000000.0.0", "1.0.0\n", "１.0.0"],
            "wren": ["1.0.0-01", "1.0.0-1000000000", "1.0.0+", "1.0.0-a..b", "1.0.0+μ"],
            "heron": ["01!2", "2.0.0.0.0.0", "2rc", "2a01", "2a1.post1", "2RC1"],
            "crane": ["1:abcd", "1.0000000000", "1-0000000000", "1-", "1-2-3", "01:2"],
        }
        for ecosystem, versions in invalid.items():
            for version in versions:
                with self.subTest(ecosystem=ecosystem, version=version):
                    with self.assertRaises(ValueError):
                        version_key(ecosystem, version)
        with self.assertRaises(ValueError):
            version_key("wren", "1.0.0+" + "a" * 59)
        with self.assertRaises(ValueError):
            version_key("unknown", "1.0.0")


if __name__ == "__main__":
    unittest.main()
