# -*- coding: utf-8 -*-
from __future__ import absolute_import

import os
import tempfile
import unittest

from containment import units


class UnitsTest(unittest.TestCase):
    def test_conversions(self):
        self.assertAlmostEqual(units.convert_from_feet(1.0, "m"), 0.3048)
        self.assertAlmostEqual(units.convert_from_feet(1.0, "cm"), 30.48)
        self.assertAlmostEqual(units.convert_from_feet(1.0, "mm"), 304.8)
        self.assertAlmostEqual(units.convert_from_feet(1.0, "ft"), 1.0)
        self.assertAlmostEqual(units.convert_from_feet(1.0, "in"), 12.0)
        self.assertAlmostEqual(units.convert_from_feet(3.0, "yd"), 1.0)

    def test_standard_formatting(self):
        self.assertEqual(units.format_length(1.0, "m"), "0.305 m")
        self.assertEqual(units.format_length(1.0, "cm"), "30.5 cm")
        self.assertEqual(units.format_length(1.0, "mm"), "305 mm")
        self.assertEqual(units.format_length(1.0, "ft"), "1.0000 ft")
        self.assertEqual(units.format_length(3.0, "yd"), "1.000 yd")
        self.assertEqual(
            units.format_length(1.23456, "m", precision=2), "0.38 m"
        )

    def test_feet_inches(self):
        self.assertEqual(units.format_feet_inches(0.0), '0"')
        self.assertEqual(units.format_feet_inches(1.0), '1\'-0"')
        self.assertEqual(units.format_feet_inches(1.5), '1\'-6"')
        self.assertEqual(units.format_feet_inches(1.51), '1\'-6 1/8"')
        self.assertEqual(units.format_feet_inches(0.5), '6"')

    def test_feet_inches_carry(self):
        self.assertEqual(units.format_feet_inches(0.999), '1\'-0"')

    def test_ft_in_length(self):
        self.assertEqual(units.format_length(1.51, "ft_in"), '1\'-6 1/8"')

    def test_unknown_unit(self):
        with self.assertRaises(ValueError):
            units.convert_from_feet(1.0, "yards")

    def test_forge_unit_mapping(self):
        self.assertEqual(
            units.map_forge_unit_type_id(
                "autodesk.unit.unit:millimeters-1.0.0"
            ),
            "mm",
        )
        self.assertEqual(
            units.map_forge_unit_type_id(
                "autodesk.unit.unit:centimeters-1.0.0"
            ),
            "cm",
        )
        self.assertEqual(
            units.map_forge_unit_type_id(
                "autodesk.unit.unit:meters-1.0.0"
            ),
            "m",
        )
        self.assertEqual(
            units.map_forge_unit_type_id(
                "autodesk.unit.unit:feetFractionalInches-1.0.0"
            ),
            "ft_in",
        )
        self.assertEqual(
            units.map_forge_unit_type_id(
                "autodesk.unit.unit:fractionalInches-1.0.0"
            ),
            "in",
        )
        self.assertIsNone(units.map_forge_unit_type_id("autodesk.unit:acres"))

    def test_display_unit_mapping(self):
        self.assertEqual(units.map_display_unit_name("DUT_METERS"), "m")
        self.assertEqual(
            units.map_display_unit_name("DUT_MILLIMETERS"), "mm"
        )
        self.assertEqual(
            units.map_display_unit_name("DUT_METERS_CENTIMETERS"), "m"
        )
        self.assertEqual(
            units.map_display_unit_name("DUT_CENTIMETERS"), "cm"
        )
        self.assertEqual(
            units.map_display_unit_name("DUT_FEET_FRACTIONAL_INCHES"),
            "ft_in",
        )
        self.assertEqual(
            units.map_display_unit_name("DUT_DECIMAL_INCHES"), "in"
        )
        self.assertIsNone(units.map_display_unit_name("DUT_UNKNOWN"))

    def test_write_text_file_uses_utf8_bom(self):
        handle, path = tempfile.mkstemp(suffix=".txt")
        os.close(handle)
        try:
            units.write_text_file(path, u"Cable tray \u2014 25 mm")
            with open(path, "rb") as stream:
                data = stream.read()
            self.assertTrue(data.startswith(b"\xef\xbb\xbf"))
            self.assertIn(u"25 mm", data.decode("utf-8-sig"))
        finally:
            os.remove(path)


if __name__ == "__main__":
    unittest.main()
