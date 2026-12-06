# -*- coding: utf-8 -*-
from __future__ import absolute_import

import unittest

from containment import calculator, export, models


def straight(element_id, total_ft, category="conduit"):
    label = {
        "conduit": "Conduit",
        "cable_tray": "Cable Tray",
        "pipe": "Pipe",
        "flex_duct": "Flex Duct",
    }.get(category, category)
    return models.ElementInfo(
        element_id=element_id,
        category_key=category,
        category_label=label,
        type_name="Type {}".format(element_id),
        is_fitting=False,
        is_straight=True,
        connectors=[],
    )


def make_report():
    infos = {
        1: straight(1, 0.0),
        2: straight(2, 0.0, "cable_tray"),
    }

    def provider(info):
        return models.LengthResult(
            5.0, 4.0, 3.0, models.SOURCE_CURVE, True
        )

    return calculator.calculate(
        infos=infos,
        selected_ids={1, 2},
        mode="selected",
        length_provider=provider,
    )


class ExportTest(unittest.TestCase):
    def test_report_contains_totals_and_sections(self):
        text = export.report_text(make_report(), unit="ft", precision=3)
        self.assertIn("CONTAINMENT LENGTH CALCULATION", text)
        self.assertIn("GRAND TOTAL:", text)
        self.assertIn("ROUTE BREAKDOWN", text)
        self.assertIn("ELEMENT DETAIL", text)
        self.assertIn("WARNINGS & ERRORS", text)
        self.assertIn("10.000 ft", text)
        self.assertIn("Category breakdown:", text)
        self.assertIn("Cable Tray: 1", text)
        self.assertIn("(none)", text)

    def test_report_shows_mixed_category_totals(self):
        infos = {
            1: straight(1, 0.0, "pipe"),
            2: straight(2, 0.0, "flex_duct"),
        }
        report = calculator.calculate(
            infos=infos,
            selected_ids={1, 2},
            length_provider=lambda unused: models.LengthResult(
                2.0, 2.0, 0.0, models.SOURCE_CURVE, True
            ),
        )

        text = export.report_text(report, unit="ft")

        self.assertIn("Flex Duct: 1", text)
        self.assertIn("Pipe: 1", text)
        self.assertIn("Elements: 1 | Categories: 1 Pipe", text)
        self.assertIn("Elements: 1 | Categories: 1 Flex Duct", text)

    def test_report_lists_each_route(self):
        text = export.report_text(make_report(), unit="ft")
        self.assertIn("Route 1:", text)
        self.assertIn("Route 2:", text)

    def test_report_uses_centimeters(self):
        text = export.report_text(make_report(), unit="cm", precision=1)
        self.assertIn("304.8 cm", text)

    def test_warnings_text_without_warnings(self):
        text = export.warnings_text(make_report())
        self.assertIn("No warnings", text)

    def test_diagnostics_text_without_warnings(self):
        text = export.diagnostics_text(make_report())
        self.assertIn("WARNINGS & DIAGNOSTICS", text)
        self.assertIn("No warnings or errors.", text)

    def test_diagnostics_lists_warning_codes(self):
        report = models.Report(mode="selected")
        report.add_warning(models.WarningRecord(
            "unknown_direction",
            "Direction could not be determined.",
            element_id=7,
            route_id=1,
            severity=models.SEVERITY_WARNING,
        ))
        text = export.diagnostics_text(report)
        self.assertIn("Warnings: 1", text)
        self.assertIn("unknown_direction", text)
        self.assertIn("Element 7", text)

    def test_about_text(self):
        text = export.about_text()
        self.assertIn("CONTAINMENT LENGTH CALCULATOR", text)
        self.assertIn("centimeters (cm)", text)
        self.assertIn("yards (yd)", text)
        self.assertIn("PROJECT PAGE", text)

    def test_route_details(self):
        report = make_report()
        text = export.route_details_text(
            report.routes[0], unit="ft", precision=3
        )
        self.assertIn("Route 1", text)
        self.assertIn("Length:     5.000 ft", text)
        self.assertIn("Horizontal: 4.000 ft", text)
        self.assertIn("Vertical:   3.000 ft", text)


if __name__ == "__main__":
    unittest.main()
