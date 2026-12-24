import unittest

from analyze import classify, wilson


def row(**kw):
    return {
        "rc": 0,
        "announced": 300,
        "delivered": 300,
        "own": -1,
        "table": "net.inet.tcp.pcblist_n",
    } | kw


class Classify(unittest.TestCase):
    def test_kinds(self):
        self.assertEqual(classify(row()), "full")
        self.assertEqual(classify(row(delivered=0)), "empty")
        self.assertEqual(classify(row(delivered=2, own=2)), "own-only")
        self.assertEqual(classify(row(delivered=2, own=1)), "partial")
        self.assertEqual(classify(row(delivered=150)), "partial")
        self.assertEqual(classify(row(rc=-1)), "error")

    def test_wilson(self):
        lo, hi = wilson(20, 20)
        self.assertAlmostEqual(lo, 0.8389, 3)
        self.assertEqual(hi, 1.0)
        lo, hi = wilson(23657, 29267)
        self.assertAlmostEqual(lo, 0.8038, 3)
        self.assertAlmostEqual(hi, 0.8128, 3)


if __name__ == "__main__":
    unittest.main()
