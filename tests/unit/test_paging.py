"""Exact-prefix fitting across canonical delivery envelope transitions."""

import unittest

from span.core import paging


class FittingPrefixTest(unittest.TestCase):
    def test_maximal_prefix_and_terminal_envelope(self):
        self.assertEqual(paging.largest_fitting_prefix(10, lambda n: n <= 4), 4)
        self.assertEqual(
            paging.largest_fitting_prefix(10, lambda n: n <= 4 or n == 10), 10
        )
        self.assertEqual(paging.largest_fitting_prefix(0, lambda n: n == 0), 0)
        self.assertIsNone(paging.largest_fitting_prefix(4, lambda _: False))
        self.assertEqual(paging.largest_fitting_prefix(2, lambda n: n == 1), 1)
        self.assertEqual(
            paging.largest_fitting_prefix(
                10,
                lambda n: n in (1, 2, 6),
                transitions=(5, 6, 7),
                possible=lambda n: n <= 8,
            ),
            6,
        )


if __name__ == "__main__":
    unittest.main()
