# -*- coding: utf-8 -*-
from __future__ import absolute_import

import unittest

from containment import calculator, models


def connector(index, origin, owner_ids):
    return models.ConnectorInfo(index, origin, owner_ids)


def info(element_id, category_key, is_fitting, connectors):
    label = {
        "conduit": "Conduit",
        "conduit_fitting": "Conduit Fitting",
        "cable_tray": "Cable Tray",
        "cable_tray_fitting": "Cable Tray Fitting",
        "pipe": "Pipe",
        "pipe_fitting": "Pipe Fitting",
        "flex_pipe": "Flex Pipe",
        "duct": "Duct",
        "duct_fitting": "Duct Fitting",
        "flex_duct": "Flex Duct",
    }[category_key]
    return models.ElementInfo(
        element_id=element_id,
        category_key=category_key,
        category_label=label,
        type_name="Test Type",
        is_fitting=is_fitting,
        is_straight=not is_fitting,
        connectors=connectors,
    )


def make_tee_network():
    # S1 -- F -- S2, with F also connected to an unselected branch S3.
    s1 = info(1, "conduit", False, [
        connector(0, (0.0, 0.0, 0.0), []),
        connector(1, (10.0, 0.0, 0.0), [2]),
    ])
    fitting = info(2, "conduit_fitting", True, [
        connector(0, (10.0, 0.0, 0.0), [1]),
        connector(1, (12.0, 0.0, 0.0), [3]),
        connector(2, (11.0, 0.0, 1.0), [4]),
    ])
    s2 = info(3, "conduit", False, [
        connector(0, (12.0, 0.0, 0.0), [2]),
        connector(1, (22.0, 0.0, 0.0), []),
    ])
    s3 = info(4, "conduit", False, [
        connector(0, (11.0, 0.0, 1.0), [2]),
        connector(1, (11.0, 0.0, 2.0), []),
    ])
    return dict((item.element_id, item) for item in (s1, fitting, s2, s3))


def fixed_provider(lengths):
    def provider(element_info):
        return lengths[element_info.element_id]
    return provider


def straight_result(total, horizontal=None, vertical=0.0,
                    direction_known=True):
    if horizontal is None:
        horizontal = total
    return models.LengthResult(
        total, horizontal, vertical, models.SOURCE_CURVE, direction_known
    )


class CalculatorTest(unittest.TestCase):
    def test_mixed_mep_categories_share_one_combined_total(self):
        pipe = info(11, "pipe", False, [])
        flex_duct = info(12, "flex_duct", False, [])
        report = calculator.calculate(
            infos={11: pipe, 12: flex_duct},
            selected_ids={11, 12},
            length_provider=fixed_provider({
                11: straight_result(12.0),
                12: straight_result(8.0),
            }),
        )

        self.assertAlmostEqual(report.total_ft, 20.0)
        self.assertEqual(report.processed_count, 2)
        self.assertEqual(
            report.category_counts,
            [("Flex Duct", 1), ("Pipe", 1)],
        )

    def test_selected_route_and_tee_branch_exclusion(self):
        infos = make_tee_network()
        report = calculator.calculate(
            infos=infos,
            selected_ids={1, 3},
            mode="selected",
            include_end_fittings=True,
            length_provider=fixed_provider({
                1: straight_result(10.0),
                3: straight_result(10.0),
                4: straight_result(1.0, 0.0, 1.0),
            }),
        )
        self.assertEqual(report.route_count, 1)
        self.assertEqual(report.processed_count, 3)
        self.assertAlmostEqual(report.total_ft, 22.0)
        self.assertAlmostEqual(report.horiz_ft, 22.0)
        self.assertAlmostEqual(report.vert_ft, 0.0)
        self.assertEqual(report.auto_fitting_count, 1)
        self.assertEqual(report.selected_fitting_count, 0)
        self.assertEqual(report.warning_count, 0)

    def test_full_network_includes_unselected_branches(self):
        infos = make_tee_network()
        report = calculator.calculate(
            infos=infos,
            selected_ids={1},
            mode="network",
            include_end_fittings=True,
            length_provider=fixed_provider({
                1: straight_result(10.0),
                3: straight_result(10.0),
                4: straight_result(1.0, 0.0, 1.0),
            }),
        )
        self.assertEqual(report.route_count, 1)
        self.assertEqual(report.processed_count, 4)
        self.assertAlmostEqual(report.total_ft, 23.0)
        self.assertAlmostEqual(report.horiz_ft, 22.0)
        self.assertAlmostEqual(report.vert_ft, 1.0)
        self.assertEqual(report.auto_fitting_count, 1)
        self.assertEqual(report.warning_count, 0)

    def test_two_independent_routes_get_separate_rows(self):
        first = info(1, "conduit", False, [])
        second = info(2, "conduit", False, [])
        report = calculator.calculate(
            infos={1: first, 2: second},
            selected_ids={1, 2},
            mode="selected",
            length_provider=fixed_provider({
                1: straight_result(3.0),
                2: straight_result(4.0),
            }),
        )
        self.assertEqual(report.route_count, 2)
        self.assertEqual([r.total_ft for r in report.routes], [3.0, 4.0])
        self.assertAlmostEqual(report.total_ft, 7.0)

    def test_fitting_and_design_allowances(self):
        infos = make_tee_network()
        report = calculator.calculate(
            infos=infos,
            selected_ids={1, 3},
            mode="selected",
            include_end_fittings=True,
            fitting_allowance_pct=10.0,
            design_allowance_pct=5.0,
            length_provider=fixed_provider({
                1: straight_result(10.0),
                3: straight_result(10.0),
            }),
        )
        self.assertAlmostEqual(report.total_ft, 22.2)
        self.assertAlmostEqual(report.design_total_ft, 23.31)
        fitting = [e for e in report.elements if e.element_id == 2][0]
        self.assertAlmostEqual(fitting.base_length_ft, 2.0)
        self.assertAlmostEqual(fitting.length_ft, 2.2)

    def test_unknown_direction_is_a_warning_not_horizontal(self):
        element = info(1, "conduit", False, [])
        report = calculator.calculate(
            infos={1: element},
            selected_ids={1},
            mode="selected",
            length_provider=lambda item: models.LengthResult(
                10.0, 0.0, 0.0,
                models.SOURCE_LENGTH_PARAM, False,
                "Read from the Length parameter."
            ),
        )
        record = report.elements[0]
        self.assertAlmostEqual(report.total_ft, 10.0)
        self.assertAlmostEqual(report.horiz_ft, 0.0)
        self.assertAlmostEqual(report.vert_ft, 0.0)
        self.assertEqual(record.status, models.STATUS_WARNING)
        self.assertTrue(any(
            w.code == "unknown_direction" for w in report.warnings
        ))

    def test_one_element_error_does_not_abort_the_rest(self):
        first = info(1, "conduit", False, [])
        second = info(2, "conduit", False, [])

        def provider(element_info):
            if element_info.element_id == 1:
                raise RuntimeError("bad element")
            return straight_result(5.0)

        report = calculator.calculate(
            infos={1: first, 2: second},
            selected_ids={1, 2},
            mode="selected",
            length_provider=provider,
        )
        self.assertEqual(report.processed_count, 2)
        self.assertEqual(report.error_count, 1)
        self.assertAlmostEqual(report.total_ft, 5.0)
        self.assertTrue(any(
            w.code == "calculation_error" for w in report.warnings
        ))

    def test_end_fitting_toggle(self):
        s1 = info(1, "conduit", False, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (10.0, 0.0, 0.0), [2]),
        ])
        fitting = info(2, "conduit_fitting", True, [
            connector(0, (10.0, 0.0, 0.0), [1]),
            connector(1, (11.0, 0.0, 0.0), [3]),
        ])
        s2 = info(3, "conduit", False, [])
        infos = {1: s1, 2: fitting, 3: s2}

        with_end = calculator.calculate(
            infos=infos,
            selected_ids={1},
            mode="selected",
            include_end_fittings=True,
            length_provider=fixed_provider({1: straight_result(10.0)}),
        )
        without_end = calculator.calculate(
            infos=infos,
            selected_ids={1},
            mode="selected",
            include_end_fittings=False,
            length_provider=fixed_provider({1: straight_result(10.0)}),
        )
        self.assertEqual(with_end.processed_count, 2)
        self.assertAlmostEqual(with_end.total_ft, 11.0)
        self.assertEqual(without_end.processed_count, 1)
        self.assertAlmostEqual(without_end.total_ft, 10.0)

    def test_ambiguous_three_way_route_warns(self):
        infos = make_tee_network()
        report = calculator.calculate(
            infos=infos,
            selected_ids={1, 3, 4},
            mode="selected",
            include_end_fittings=True,
            length_provider=fixed_provider({
                1: straight_result(10.0),
                3: straight_result(10.0),
                4: straight_result(1.0, 0.0, 1.0),
            }),
        )
        self.assertTrue(any(
            w.code == "ambiguous_fitting" for w in report.warnings
        ))

    def test_selected_standalone_fitting_counts_length(self):
        fitting = info(2, "conduit_fitting", True, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (0.0, 0.0, 2.0), []),
        ])
        report = calculator.calculate(
            infos={2: fitting},
            selected_ids={2},
            mode="selected",
        )
        self.assertEqual(report.route_count, 1)
        self.assertAlmostEqual(report.total_ft, 2.0)
        self.assertAlmostEqual(report.vert_ft, 2.0)
        self.assertTrue(any(
            w.code == "standalone_fitting" for w in report.warnings
        ))

    def test_selected_fitting_count(self):
        infos = make_tee_network()
        report = calculator.calculate(
            infos=infos,
            selected_ids={1, 2, 3},
            mode="selected",
            include_end_fittings=True,
            length_provider=fixed_provider({
                1: straight_result(10.0),
                3: straight_result(10.0),
            }),
        )
        self.assertEqual(report.selected_fitting_count, 1)
        self.assertEqual(report.auto_fitting_count, 0)


if __name__ == "__main__":
    unittest.main()
