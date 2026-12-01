# -*- coding: utf-8 -*-
from __future__ import absolute_import

import unittest

from containment import models


class ModelsTest(unittest.TestCase):
    def test_empty_report_totals_are_floats(self):
        report = models.Report()
        for name in (
            "total_ft", "horiz_ft", "vert_ft",
            "design_total_ft", "design_horiz_ft", "design_vert_ft",
        ):
            value = getattr(report, name)
            self.assertIsInstance(value, float, name)
            self.assertEqual(value, 0.0)
            # IronPython rejects ".4f" on an int; this verifies the fix.
            self.assertEqual("{:.4f}".format(value), "0.0000")


if __name__ == "__main__":
    unittest.main()
