import unittest

from versions import parse_version


class VersionTests(unittest.TestCase):
    def ordered(self, ecosystem, versions):
        keys = [parse_version(ecosystem, version) for version in versions]
        self.assertTrue(all(left < right for left, right in zip(keys, keys[1:])))

    def equal(self, ecosystem, versions):
        keys = {parse_version(ecosystem, version) for version in versions}
        self.assertEqual(len(keys), 1)

    def test_plain_numbers_and_boundaries(self):
        self.ordered("plain", ["0.0.0", "1.9.0", "1.10.0", "999999999.0.0"])
        self.assertEqual(parse_version("plain", "1.2.3"), (1, 2, 3))

    def test_wren_identifier_order_and_ignored_build(self):
        self.ordered(
            "wren",
            [
                "1.0.0-A",
                "1.0.0-a",
                "1.0.0-a.2",
                "1.0.0-a.10",
                "1.0.0-0",
                "1.0.0-2",
                "1.0.0-10",
                "1.0.0",
                "1.0.1-dev",
            ],
        )
        self.equal("wren", ["1.0.0", "1.0.0+001", "1.0.0+other.build"])
        self.equal("wren", ["1.0.0-rc.2", "1.0.0-rc.2+x"])

    def test_heron_suffixes_epoch_and_trailing_zeros(self):
        self.ordered(
            "heron", ["2.dev2", "2a0", "2b0", "2rc1", "2rc10", "2", "2.post0", "1!0"]
        )
        self.equal("heron", ["2", "2.0", "0!2.0.0.0.0"])
        self.equal("heron", ["2.0rc3", "0!2rc3"])

    def test_crane_runs_and_normalized_equality(self):
        self.ordered(
            "crane",
            [
                "1~~",
                "1~",
                "1",
                "1A",
                "1a",
                "1z",
                "1.",
                "1+",
                "1+1",
                "1+10",
                "2",
                "1:0",
            ],
        )
        self.ordered("crane", ["1-0~", "1-0", "1-0A", "1-1", "1-10"])
        self.ordered("crane", ["0~", "0", "0A"])
        self.equal("crane", ["1.0", "01.000", "0:1.-00"])

    def test_invalid_versions(self):
        cases = {
            "plain": ["1.2", "01.2.3", "1.2.3\n", "1.2.1000000000"],
            "wren": [
                "1.2.3-01",
                "1.2.3-1000000000",
                "1.2.3-rc..1",
                "1.2.3+x_1",
                "1.2.3+" + "x" * 59,
            ],
            "heron": ["1.2.3.4.5.6", "01!2", "2rc01", "2.rc1", "1.dev0.post1"],
            "crane": [
                "x1",
                "01:1",
                "1@2",
                "1-",
                "1-a-b",
                "0000000000",
                "1-a0000000000",
            ],
        }
        for ecosystem, versions in cases.items():
            for version in versions:
                with self.subTest(ecosystem=ecosystem, version=version):
                    with self.assertRaises(ValueError):
                        parse_version(ecosystem, version)


if __name__ == "__main__":
    unittest.main()
