# -*- coding: utf-8 -*-
"""Revit-specific extraction and length reading.

This is the only module in the calculation package that imports Revit APIs.
"""

from __future__ import absolute_import

import numbers
from collections import deque

from pyrevit import DB

from containment import calculator, graph, models, units

CATEGORY_DEFINITIONS = (
    ("OST_Conduit", "conduit", "Conduit", False, True),
    ("OST_ConduitFitting", "conduit_fitting", "Conduit Fitting", True, False),
    ("OST_CableTray", "cable_tray", "Cable Tray", False, True),
    ("OST_CableTrayFitting", "cable_tray_fitting", "Cable Tray Fitting",
     True, False),
    ("OST_PipeCurves", "pipe", "Pipe", False, True),
    ("OST_FlexPipeCurves", "flex_pipe", "Flex Pipe", False, True),
    ("OST_PipeFitting", "pipe_fitting", "Pipe Fitting", True, False),
    ("OST_PipeAccessory", "pipe_accessory", "Pipe Accessory", None, None),
    ("OST_DuctCurves", "duct", "Duct", False, True),
    ("OST_FlexDuctCurves", "flex_duct", "Flex Duct", False, True),
    ("OST_DuctFitting", "duct_fitting", "Duct Fitting", True, False),
    ("OST_DuctAccessory", "duct_accessory", "Duct Accessory", None, None),
    ("OST_FabricationPipework", "fabrication_pipework",
     "Fabrication Pipework", None, None),
    ("OST_FabricationDuctwork", "fabrication_ductwork",
     "Fabrication Ductwork", None, None),
    ("OST_FabricationContainment", "fabrication_containment",
     "Fabrication Containment", None, None),
)


def _builtin_category_value(name):
    try:
        return int(getattr(DB.BuiltInCategory, name))
    except Exception:
        return None


CATEGORY_INFO = {}
for _builtin_name, _key, _label, _is_fitting, _is_straight in (
        CATEGORY_DEFINITIONS):
    _category_value = _builtin_category_value(_builtin_name)
    if _category_value is not None:
        CATEGORY_INFO[_category_value] = (
            _key, _label, _is_fitting, _is_straight
        )

TARGET_CATEGORIES = set(CATEGORY_INFO.keys())
MEP_DOMAINS = tuple(
    getattr(getattr(DB, "Domain", None), name)
    for name in (
        "DomainHvac", "DomainPiping", "DomainCableTrayConduit",
        "DomainElectrical",
    )
    if getattr(getattr(DB, "Domain", None), name, None) is not None
)

EPSILON = 1e-9


def _log(logger, level, message):
    if logger is None:
        return
    try:
        getattr(logger, level)(message)
    except Exception:
        pass


def get_id_value(elem_or_id):
    """Return an integer ElementId value across Revit 2020-2027."""
    if elem_or_id is None:
        return None
    if isinstance(elem_or_id, numbers.Integral):
        return int(elem_or_id)
    eid = getattr(elem_or_id, "Id", elem_or_id)
    if hasattr(eid, "Value"):
        try:
            return int(eid.Value)
        except Exception:
            pass
    if hasattr(eid, "IntegerValue"):
        try:
            return int(eid.IntegerValue)
        except Exception:
            pass
    try:
        return int(eid.ToString())
    except Exception:
        return None


def _category_id(element):
    try:
        if element is not None and element.Category is not None:
            return get_id_value(element.Category.Id)
    except Exception:
        pass
    return None


def category_info(element):
    info = CATEGORY_INFO.get(_category_id(element))
    if info is not None:
        category_key, category_label, is_fitting, is_straight = info
        if is_fitting is not None:
            return info
        return _connected_category_info(
            element, category_key, category_label
        )

    if not _has_mep_connectors(element):
        return None
    category = getattr(element, "Category", None)
    category_label = getattr(category, "Name", None) or "Custom MEP"
    return _connected_category_info(
        element, "custom_mep", category_label
    )


def _connected_category_info(element, category_key, category_label):
    has_length = (
        _curve_length(element) is not None
        or _length_from_parameter(element) is not None
    )
    return (
        category_key, category_label, not has_length, has_length
    )


def _has_mep_connectors(element):
    for connector in get_connectors(element):
        try:
            if connector.Domain in MEP_DOMAINS:
                return True
        except Exception:
            continue
    return False


def is_target_element(element):
    return category_info(element) is not None


def is_fitting_element(element):
    info = category_info(element)
    return bool(info and info[2])


def is_straight_element(element):
    info = category_info(element)
    return bool(info and info[3])


def resolve_project_unit(doc):
    """Return m/cm/mm/ft/in/ft_in/yd matching the project length units.

    Supports the Revit 2022+ ForgeTypeId API and the older UnitType API.
    Falls back to meters when the project unit cannot be read.
    """
    try:
        units_obj = doc.GetUnits()
    except Exception:
        return "m"

    try:
        format_options = units_obj.GetFormatOptions(DB.SpecTypeId.Length)
        unit_id = format_options.GetUnitTypeId()
        unit = units.map_forge_unit_type_id(
            getattr(unit_id, "TypeId", "")
        )
        if unit:
            return unit
    except Exception:
        pass

    try:
        format_options = units_obj.GetFormatOptions(DB.UnitType.UT_Length)
        unit = units.map_display_unit_name(
            format_options.DisplayUnits
        )
        if unit:
            return unit
    except Exception:
        pass

    return "m"


def get_connectors(element):
    """Return the element's connectors, or an empty list."""
    try:
        connector_manager = getattr(element, "ConnectorManager", None)
        if connector_manager is not None:
            return list(connector_manager.Connectors)
    except Exception:
        pass
    try:
        mep_model = getattr(element, "MEPModel", None)
        if mep_model is not None:
            connector_manager = getattr(
                mep_model, "ConnectorManager", None
            )
            if connector_manager is not None:
                return list(connector_manager.Connectors)
    except Exception:
        pass
    return []


def _connector_origin(connector):
    try:
        point = connector.Origin
        return (float(point.X), float(point.Y), float(point.Z))
    except Exception:
        return None


def _connector_owner_ids(connector, element_id):
    owner_ids = []
    try:
        references = list(connector.AllRefs)
    except Exception:
        return owner_ids
    for reference in references:
        try:
            owner = reference.Owner
            owner_id = get_id_value(owner)
            if owner_id is not None and owner_id != element_id:
                if owner_id not in owner_ids:
                    owner_ids.append(owner_id)
        except Exception:
            continue
    return owner_ids


def _connector_neighbors(connector, element_id):
    neighbors = []
    try:
        references = list(connector.AllRefs)
    except Exception:
        return neighbors
    for reference in references:
        try:
            owner = reference.Owner
            owner_id = get_id_value(owner)
            if owner_id is None or owner_id == element_id:
                continue
            if is_target_element(owner):
                neighbors.append((owner_id, owner))
        except Exception:
            continue
    return neighbors


def _element_type_name(element):
    try:
        return element.Name or ""
    except Exception:
        return ""


def extract_element_info(element, is_selected=False):
    """Extract graph data for one element.

    Returns ``(ElementInfo, neighbors)`` where neighbors is a list of
    ``(element_id, element)`` pairs for connected containment elements.
    """
    element_id = get_id_value(element)
    if element_id is None:
        return None, []
    info = category_info(element)
    if info is None:
        return None, []

    category_key, category_label, is_fitting, is_straight = info
    connectors = []
    neighbors_by_id = {}

    for index, connector in enumerate(get_connectors(element)):
        connectors.append(models.ConnectorInfo(
            index=index,
            origin=_connector_origin(connector),
            owner_ids=_connector_owner_ids(connector, element_id),
        ))
        for neighbor_id, neighbor in _connector_neighbors(
                connector, element_id):
            neighbors_by_id[neighbor_id] = neighbor

    element_info = models.ElementInfo(
        element_id=element_id,
        category_key=category_key,
        category_label=category_label,
        type_name=_element_type_name(element),
        is_fitting=is_fitting,
        is_straight=is_straight,
        connectors=connectors,
        element=element,
        is_selected=is_selected,
    )
    neighbors = sorted(neighbors_by_id.items(), key=lambda item: item[0])
    return element_info, neighbors


def _collect_infos(selected_targets, selected_ids, expand_network, logger):
    """Collect selected elements plus the route/network elements needed.

    In selected-route mode only selected elements and connected fittings are
    read. This avoids walking an entire containment network when the user
    only wants the selected run.
    """
    infos = {}
    warnings = []
    queue = deque(selected_targets)
    queued_ids = set()

    while queue:
        element = queue.popleft()
        element_id = get_id_value(element)
        if element_id is None or element_id in infos:
            continue
        try:
            element_info, neighbors = extract_element_info(
                element, element_id in selected_ids
            )
        except Exception as ex:
            warnings.append(models.WarningRecord(
                "extraction_error",
                "Could not read element {}: {}".format(element_id, ex),
                element_id=element_id,
                severity=models.SEVERITY_ERROR,
            ))
            _log(logger, "error", warnings[-1].message)
            continue

        if element_info is None:
            continue
        infos[element_id] = element_info

        for neighbor_id, neighbor in neighbors:
            if neighbor_id in infos or neighbor_id in queued_ids:
                continue
            if (expand_network
                    or neighbor_id in selected_ids
                    or is_fitting_element(neighbor)):
                queue.append(neighbor)
                queued_ids.add(neighbor_id)

    return infos, warnings


def _decompose_points(points):
    horizontal = 0.0
    vertical = 0.0
    for first, second in zip(points, points[1:]):
        dx = second.X - first.X
        dy = second.Y - first.Y
        dz = second.Z - first.Z
        horizontal += (dx * dx + dy * dy) ** 0.5
        vertical += abs(dz)
    return horizontal, vertical


def _curve_length(element):
    try:
        location = element.Location
        curve = getattr(location, "Curve", None) if location else None
        if curve is None:
            return None
        total = float(curve.Length)
        points = None
        try:
            if isinstance(curve, DB.Line):
                points = [curve.GetEndPoint(0), curve.GetEndPoint(1)]
            else:
                points = list(curve.Tessellate())
        except Exception:
            points = None
        if not points or len(points) < 2:
            points = [curve.GetEndPoint(0), curve.GetEndPoint(1)]
        horizontal, vertical = _decompose_points(points)
        return total, horizontal, vertical
    except Exception:
        return None


def _parameter_value(parameter):
    try:
        if parameter is None:
            return None
        if parameter.StorageType != DB.StorageType.Double:
            return None
        value = float(parameter.AsDouble())
        if value > EPSILON:
            return value
    except Exception:
        pass
    return None


def _length_from_parameter(element):
    parameter_names = (
        "CURVE_ELEM_LENGTH",
        "RBS_CABLETRAYCONDUITRUN_LENGTH_PARAM",
    )
    for name in parameter_names:
        builtin_parameter = getattr(DB.BuiltInParameter, name, None)
        if builtin_parameter is None:
            continue
        try:
            value = _parameter_value(element.get_Parameter(builtin_parameter))
            if value is not None:
                return value
        except Exception:
            continue

    # Last-resort fallback for unusual/missing built-in definitions.
    for name in ("Length", "Conduit Length", "Cable Tray Length"):
        try:
            value = _parameter_value(element.LookupParameter(name))
            if value is not None:
                return value
        except Exception:
            continue
    return None


def length_for_straight(element_info):
    """Read a straight conduit/tray length and direction."""
    element = element_info.element
    curve_result = _curve_length(element)
    parameter_length = _length_from_parameter(element)

    if curve_result is not None:
        total, horizontal, vertical = curve_result
        note = ""
        if (parameter_length
                and abs(parameter_length - total)
                > max(0.01, total * 0.05)):
            note = (
                "Curve length {:.4f} ft differs from the Length parameter "
                "{:.4f} ft; the curve value is used."
                .format(total, parameter_length)
            )
        return models.LengthResult(
            total, horizontal, vertical,
            models.SOURCE_CURVE, True, note
        )

    if parameter_length is not None:
        total = parameter_length
        horizontal = 0.0
        vertical = 0.0
        direction_known = False
        note = "Read from the Length parameter."

        pair = graph.farthest_connector_pair(element_info.connectors)
        geometry = graph.connector_pair_length(pair)
        if geometry is not None:
            pair_total, pair_horizontal, pair_vertical = geometry
            if pair_total > EPSILON:
                horizontal = total * (pair_horizontal / pair_total)
                vertical = total * (pair_vertical / pair_total)
                direction_known = True
                note += " Direction derived from connector origins."

        return models.LengthResult(
            total, horizontal, vertical,
            models.SOURCE_LENGTH_PARAM, direction_known, note
        )

    return models.LengthResult(
        0.0, 0.0, 0.0, models.SOURCE_NONE, False,
        "No curve or Length parameter found for this element."
    )


def calculate_from_revit(selected_elements, mode="selected",
                         include_end_fittings=True,
                         fitting_allowance_pct=0.0,
                         design_allowance_pct=0.0, logger=None):
    """Calculate a Report from Revit elements."""
    selection_count = len(selected_elements)
    selected_targets = [
        element for element in selected_elements
        if is_target_element(element)
    ]
    skipped_count = selection_count - len(selected_targets)
    selected_ids = set(
        element_id for element_id in (
            get_id_value(element) for element in selected_targets
        ) if element_id is not None
    )

    infos, pre_warnings = _collect_infos(
        selected_targets,
        selected_ids,
        expand_network=(mode == "network"),
        logger=logger,
    )

    report = calculator.calculate(
        infos=infos,
        selected_ids=selected_ids,
        mode=mode,
        include_end_fittings=include_end_fittings,
        fitting_allowance_pct=fitting_allowance_pct,
        design_allowance_pct=design_allowance_pct,
        length_provider=length_for_straight,
        selection_count=selection_count,
        skipped_count=skipped_count,
        pre_warnings=pre_warnings,
        logger=logger,
    )
    return report
