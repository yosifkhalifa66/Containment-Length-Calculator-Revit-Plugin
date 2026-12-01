# -*- coding: utf-8 -*-
from __future__ import absolute_import

import unittest

from containment import graph, models


def connector(index, origin, owner_ids):
    return models.ConnectorInfo(index, origin, owner_ids)


def info(element_id, category_key, is_fitting, connectors):
    label = {
        "conduit": "Conduit",
        "conduit_fitting": "Conduit Fitting",
        "cable_tray": "Cable Tray",
        "cable_tray_fitting": "Cable Tray Fitting",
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


def make_three_way_network():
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


class GraphTest(unittest.TestCase):
    def test_selected_route_expands_bridge_fitting(self):
        infos = make_three_way_network()
        route_ids = graph.selected_route_ids(
            infos, {1, 3}, include_end_fittings=True
        )
        self.assertEqual(route_ids, {1, 2, 3})

    def test_selected_route_does_not_include_branch(self):
        infos = make_three_way_network()
        route_ids = graph.selected_route_ids(
            infos, {1, 3}, include_end_fittings=True
        )
        self.assertNotIn(4, route_ids)

    def test_connected_components_are_deterministic(self):
        infos = make_three_way_network()
        components = graph.connected_components(infos, {1, 2, 3})
        self.assertEqual(components, [[1, 2, 3]])

    def test_two_components_are_sorted(self):
        first = info(10, "conduit", False, [])
        second = info(20, "conduit", False, [])
        infos = {10: first, 20: second}
        components = graph.connected_components(infos, {20, 10})
        self.assertEqual(components, [[10], [20]])

    def test_fitting_pair_for_bridge(self):
        infos = make_three_way_network()
        pair, code, message = graph.fitting_connection_pair(infos[2], {1, 2, 3})
        self.assertEqual(code, "bridge")
        self.assertEqual(message, "")
        length = graph.connector_pair_length(pair)
        self.assertAlmostEqual(length[0], 2.0)

    def test_end_fitting_is_included_only_when_enabled(self):
        s1 = info(1, "conduit", False, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (10.0, 0.0, 0.0), [2]),
        ])
        end_fitting = info(2, "conduit_fitting", True, [
            connector(0, (10.0, 0.0, 0.0), [1]),
            connector(1, (11.0, 0.0, 0.0), [3]),
        ])
        s3 = info(3, "conduit", False, [])
        infos = {1: s1, 2: end_fitting, 3: s3}

        with_end = graph.selected_route_ids(
            infos, {1}, include_end_fittings=True
        )
        without_end = graph.selected_route_ids(
            infos, {1}, include_end_fittings=False
        )
        self.assertEqual(with_end, {1, 2})
        self.assertEqual(without_end, {1})

    def test_fitting_chain_between_selected_runs_is_kept(self):
        s1 = info(1, "conduit", False, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (10.0, 0.0, 0.0), [2]),
        ])
        f1 = info(2, "conduit_fitting", True, [
            connector(0, (10.0, 0.0, 0.0), [1]),
            connector(1, (11.0, 0.0, 0.0), [3]),
        ])
        f2 = info(3, "conduit_fitting", True, [
            connector(0, (11.0, 0.0, 0.0), [2]),
            connector(1, (12.0, 0.0, 0.0), [4]),
        ])
        s2 = info(4, "conduit", False, [
            connector(0, (12.0, 0.0, 0.0), [3]),
            connector(1, (22.0, 0.0, 0.0), []),
        ])
        infos = dict((item.element_id, item) for item in (s1, f1, f2, s2))

        without_end = graph.selected_route_ids(
            infos, {1, 4}, include_end_fittings=False
        )
        self.assertEqual(without_end, {1, 2, 3, 4})

    def test_multi_port_fitting_is_not_an_end_fitting(self):
        s1 = info(1, "conduit", False, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (10.0, 0.0, 0.0), [2]),
        ])
        tee = info(2, "conduit_fitting", True, [
            connector(0, (10.0, 0.0, 0.0), [1]),
            connector(1, (11.0, 0.0, 0.0), [3]),
            connector(2, (10.0, 1.0, 0.0), [4]),
        ])
        infos = {1: s1, 2: tee}
        route_ids = graph.selected_route_ids(
            infos, {1}, include_end_fittings=True
        )
        self.assertEqual(route_ids, {1})

    def test_ambiguous_fitting_warns(self):
        fitting = info(2, "conduit_fitting", True, [
            connector(0, (0.0, 0.0, 0.0), [1]),
            connector(1, (2.0, 0.0, 0.0), [3]),
            connector(2, (0.0, 2.0, 0.0), [4]),
        ])
        pair, code, message = graph.fitting_connection_pair(
            fitting, {1, 2, 3, 4}
        )
        self.assertIsNotNone(pair)
        self.assertEqual(code, "ambiguous")
        self.assertIn("ambiguous", message.lower())

    def test_standalone_fitting_uses_farthest_pair(self):
        fitting = info(2, "conduit_fitting", True, [
            connector(0, (0.0, 0.0, 0.0), []),
            connector(1, (0.0, 0.0, 2.0), []),
        ])
        pair, code, message = graph.fitting_connection_pair(fitting, {2})
        self.assertIsNotNone(pair)
        self.assertEqual(code, "standalone")
        self.assertIn("not connected", message.lower())
        self.assertAlmostEqual(graph.connector_pair_length(pair)[0], 2.0)

    def test_end_multi_port_fitting_warns(self):
        fitting = info(2, "conduit_fitting", True, [
            connector(0, (0.0, 0.0, 0.0), [1]),
            connector(1, (2.0, 0.0, 0.0), [3]),
            connector(2, (0.0, 2.0, 0.0), [4]),
        ])
        pair, code, message = graph.fitting_connection_pair(fitting, {1, 2})
        self.assertIsNotNone(pair)
        self.assertEqual(code, "end_multi")
        self.assertIn("ports", message.lower())


if __name__ == "__main__":
    unittest.main()
