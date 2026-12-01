# -*- coding: utf-8 -*-
from __future__ import absolute_import

import json
import unittest

from containment import settings


class FakeConfig(object):
    def __init__(self, values=None):
        self.values = dict(values or {})
        self.written = {}

    def get_option(self, name, default=None):
        return self.values.get(name, default)

    def set_option(self, name, value):
        self.written[name] = value


class JsonConfig(FakeConfig):
    """Mimic pyRevit's JSON-encoding config section."""

    def __init__(self, values=None):
        values = dict((k, json.dumps(v)) for k, v in (values or {}).items())
        FakeConfig.__init__(self, values)

    def get_option(self, name, default=None):
        if name not in self.values:
            return default
        return json.loads(self.values[name])

    def set_option(self, name, value):
        self.written[name] = value
        self.values[name] = json.dumps(value)


class SettingsTest(unittest.TestCase):
    def test_defaults(self):
        loaded = settings.load(None)
        self.assertEqual(loaded["mode"], "selected")
        self.assertTrue(loaded["include_end_fittings"])
        self.assertEqual(loaded["unit"], "project")
        self.assertEqual(loaded["precision"], "auto")

    def test_string_values_are_coerced(self):
        loaded = settings.load(FakeConfig({
            "mode": "network",
            "include_end_fittings": "false",
            "fitting_allowance_pct": "12.5",
            "design_allowance_pct": "5",
            "unit": "ft_in",
            "precision": "2",
            "theme": "dark",
        }))
        self.assertEqual(loaded["mode"], "network")
        self.assertFalse(loaded["include_end_fittings"])
        self.assertAlmostEqual(loaded["fitting_allowance_pct"], 12.5)
        self.assertAlmostEqual(loaded["design_allowance_pct"], 5.0)
        self.assertEqual(loaded["unit"], "ft_in")
        self.assertEqual(loaded["precision"], 2)
        self.assertEqual(loaded["theme"], "dark")

    def test_invalid_values_fall_back(self):
        loaded = settings.load(FakeConfig({
            "mode": "nonsense",
            "unit": "yards",
            "precision": "99",
            "fitting_allowance_pct": "-4",
            "design_allowance_pct": "300",
        }))
        self.assertEqual(loaded["mode"], "selected")
        self.assertEqual(loaded["unit"], "project")
        self.assertEqual(loaded["precision"], "auto")
        self.assertEqual(loaded["fitting_allowance_pct"], 0.0)
        self.assertEqual(loaded["design_allowance_pct"], 100.0)

    def test_apply_writes_native_types(self):
        config = FakeConfig()
        settings.apply_to_config(config, {
            "mode": "network",
            "include_end_fittings": False,
            "unit": "mm",
            "precision": 2,
            "fitting_allowance_pct": 12.5,
        })
        self.assertEqual(config.written["mode"], "network")
        self.assertIs(config.written["include_end_fittings"], False)
        self.assertEqual(config.written["unit"], "mm")
        self.assertEqual(config.written["precision"], 2)
        self.assertAlmostEqual(config.written["fitting_allowance_pct"], 12.5)

    def test_round_trip_through_json_config(self):
        config = JsonConfig()
        saved = settings.apply_to_config(config, {
            "mode": "network",
            "include_end_fittings": False,
            "unit": "ft_in",
            "precision": 3,
            "fitting_allowance_pct": 7.5,
            "design_allowance_pct": 10,
            "window_width": 1000,
        })
        loaded = settings.load(config)
        self.assertEqual(saved, loaded)
        self.assertEqual(loaded["mode"], "network")
        self.assertFalse(loaded["include_end_fittings"])
        self.assertEqual(loaded["unit"], "ft_in")
        self.assertEqual(loaded["precision"], 3)
        self.assertAlmostEqual(loaded["fitting_allowance_pct"], 7.5)
        self.assertAlmostEqual(loaded["design_allowance_pct"], 10.0)
        self.assertEqual(loaded["window_width"], 1000)


if __name__ == "__main__":
    unittest.main()
