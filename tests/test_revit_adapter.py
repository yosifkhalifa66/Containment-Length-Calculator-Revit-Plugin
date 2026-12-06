# -*- coding: utf-8 -*-
from __future__ import absolute_import

import sys
import types
import unittest


class FakeElementId(object):
    def __init__(self, value):
        self.IntegerValue = value


class FakeCategory(object):
    def __init__(self, value, name):
        self.Id = FakeElementId(value)
        self.Name = name


class FakeConnector(object):
    def __init__(self, domain):
        self.Domain = domain


class FakeConnectorManager(object):
    def __init__(self, connectors):
        self.Connectors = connectors


class FakeParameter(object):
    StorageType = 1

    def AsDouble(self):
        return 12.0


class FakeElement(object):
    def __init__(self, category, connectors=None, parameter=None):
        self.Category = category
        self.ConnectorManager = FakeConnectorManager(connectors or [])
        self.Location = None
        self.parameter = parameter

    def get_Parameter(self, parameter_id):
        if parameter_id == "curve_length":
            return self.parameter
        return None

    def LookupParameter(self, name):
        return None


class RevitAdapterCategoryTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        category_names = (
            "OST_Conduit", "OST_ConduitFitting", "OST_CableTray",
            "OST_CableTrayFitting", "OST_PipeCurves", "OST_FlexPipeCurves",
            "OST_PipeFitting", "OST_PipeAccessory", "OST_DuctCurves",
            "OST_FlexDuctCurves", "OST_DuctFitting", "OST_DuctAccessory",
            "OST_FabricationPipework", "OST_FabricationDuctwork",
            "OST_FabricationContainment",
        )
        built_in_categories = type(
            "BuiltInCategory",
            (object,),
            dict((name, index + 1)
                 for index, name in enumerate(category_names)),
        )
        domains = type("Domain", (object,), {
            "DomainHvac": 1,
            "DomainPiping": 2,
            "DomainCableTrayConduit": 3,
            "DomainElectrical": 4,
            "DomainUndefined": 5,
        })
        fake_db = type("FakeDB", (object,), {
            "BuiltInCategory": built_in_categories,
            "BuiltInParameter": type("BuiltInParameter", (object,), {
                "CURVE_ELEM_LENGTH": "curve_length",
                "RBS_CABLETRAYCONDUITRUN_LENGTH_PARAM": "cable_length",
            }),
            "StorageType": type("StorageType", (object,), {"Double": 1}),
            "Domain": domains,
        })
        fake_pyrevit = types.ModuleType("pyrevit")
        fake_pyrevit.DB = fake_db
        cls.previous_pyrevit = sys.modules.get("pyrevit")
        sys.modules["pyrevit"] = fake_pyrevit
        try:
            from containment import revit_adapter
            cls.adapter = revit_adapter
        finally:
            if cls.previous_pyrevit is None:
                del sys.modules["pyrevit"]
            else:
                sys.modules["pyrevit"] = cls.previous_pyrevit

    def test_native_pipe_flex_and_duct_categories_are_supported(self):
        for category_id, label in (
                (5, "Pipe"), (6, "Flex Pipe"),
                (9, "Duct"), (10, "Flex Duct")):
            element = FakeElement(FakeCategory(category_id, label))
            self.assertTrue(self.adapter.is_target_element(element))
            self.assertEqual(self.adapter.category_info(element)[1], label)

    def test_custom_family_requires_mep_domain_connectors(self):
        connected = FakeElement(
            FakeCategory(100, "Generic Models"),
            [FakeConnector(2)],
        )
        unrelated = FakeElement(
            FakeCategory(101, "Generic Models"),
            [FakeConnector(5)],
        )

        self.assertTrue(self.adapter.is_target_element(connected))
        self.assertFalse(self.adapter.is_target_element(unrelated))
        self.assertEqual(
            self.adapter.category_info(connected),
            ("custom_mep", "Generic Models", True, False),
        )

    def test_custom_mep_family_with_length_is_straight(self):
        element = FakeElement(
            FakeCategory(100, "Generic Models"),
            [FakeConnector(2)],
            FakeParameter(),
        )

        self.assertEqual(
            self.adapter.category_info(element),
            ("custom_mep", "Generic Models", False, True),
        )


if __name__ == "__main__":
    unittest.main()
