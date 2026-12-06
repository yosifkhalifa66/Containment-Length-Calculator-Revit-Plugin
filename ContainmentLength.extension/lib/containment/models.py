# -*- coding: utf-8 -*-
"""Plain data models shared by the calculation, UI, and export layers."""

from __future__ import absolute_import

STATUS_OK = "OK"
STATUS_WARNING = "Warning"
STATUS_ERROR = "Error"

SEVERITY_WARNING = "warning"
SEVERITY_ERROR = "error"

SOURCE_CURVE = "Curve"
SOURCE_LENGTH_PARAM = "Length parameter"
SOURCE_CONNECTORS = "Connectors"
SOURCE_NONE = "None"


def _category_counts(elements):
    counts = {}
    for element in elements:
        label = element.category_label or element.category_key
        counts[label] = counts.get(label, 0) + 1
    return sorted(counts.items(), key=lambda item: item[0].lower())


class WarningRecord(object):
    """A warning or error tied to an element, route, or the whole report."""

    __slots__ = ("code", "message", "element_id", "route_id", "severity")

    def __init__(self, code, message, element_id=None, route_id=None,
                 severity=SEVERITY_WARNING):
        self.code = code
        self.message = message
        self.element_id = element_id
        self.route_id = route_id
        self.severity = severity

    def to_dict(self):
        return {
            "code": self.code,
            "message": self.message,
            "element_id": self.element_id,
            "route_id": self.route_id,
            "severity": self.severity,
        }

    def __repr__(self):
        return "<WarningRecord {} {}>".format(self.code, self.element_id)


class LengthResult(object):
    """Length result returned by the Revit adapter for a straight element."""

    __slots__ = ("total_ft", "horiz_ft", "vert_ft", "source",
                 "direction_known", "note")

    def __init__(self, total_ft=0.0, horiz_ft=0.0, vert_ft=0.0,
                 source=SOURCE_NONE, direction_known=False, note=""):
        self.total_ft = float(total_ft or 0.0)
        self.horiz_ft = float(horiz_ft or 0.0)
        self.vert_ft = float(vert_ft or 0.0)
        self.source = source
        self.direction_known = bool(direction_known)
        self.note = note or ""

    def __repr__(self):
        return "<LengthResult total={:.4f} source={}>".format(
            self.total_ft, self.source
        )


class ConnectorInfo(object):
    """Minimal connector data needed for route discovery and fitting lengths."""

    __slots__ = ("index", "origin", "owner_ids")

    def __init__(self, index, origin, owner_ids):
        self.index = index
        self.origin = origin
        self.owner_ids = tuple(owner_ids or ())

    def __repr__(self):
        return "<ConnectorInfo {} origin={} owners={}>".format(
            self.index, self.origin, self.owner_ids
        )


class ElementInfo(object):
    """Element data extracted from Revit, plus an opaque element reference."""

    __slots__ = ("element_id", "category_key", "category_label", "type_name",
                 "is_fitting", "is_straight", "connectors", "element",
                 "is_selected")

    def __init__(self, element_id, category_key, category_label, type_name,
                 is_fitting, is_straight, connectors, element=None,
                 is_selected=False):
        self.element_id = element_id
        self.category_key = category_key
        self.category_label = category_label
        self.type_name = type_name
        self.is_fitting = bool(is_fitting)
        self.is_straight = bool(is_straight)
        self.connectors = list(connectors or ())
        self.element = element
        self.is_selected = bool(is_selected)

    @property
    def connector_count(self):
        return len(self.connectors)

    def __repr__(self):
        return "<ElementInfo {} {}>".format(
            self.element_id, self.category_key
        )


class ElementRecord(object):
    """Calculated result for one element."""

    __slots__ = ("element_id", "route_id", "route_label", "category_key",
                 "category_label", "type_name", "is_fitting", "auto_added",
                 "base_length_ft", "length_ft", "horiz_ft", "vert_ft",
                 "source", "direction_known", "status", "message")

    def __init__(self, element_id, category_key, category_label, type_name,
                 is_fitting, auto_added, base_length_ft, length_ft,
                 horiz_ft, vert_ft, source, direction_known,
                 status=STATUS_OK, message="", route_id=None,
                 route_label=""):
        self.element_id = element_id
        self.route_id = route_id
        self.route_label = route_label
        self.category_key = category_key
        self.category_label = category_label
        self.type_name = type_name
        self.is_fitting = bool(is_fitting)
        self.auto_added = bool(auto_added)
        self.base_length_ft = float(base_length_ft or 0.0)
        self.length_ft = float(length_ft or 0.0)
        self.horiz_ft = float(horiz_ft or 0.0)
        self.vert_ft = float(vert_ft or 0.0)
        self.source = source
        self.direction_known = bool(direction_known)
        self.status = status
        self.message = message or ""

    def to_dict(self):
        return {
            "element_id": self.element_id,
            "route_id": self.route_id,
            "route_label": self.route_label,
            "category_key": self.category_key,
            "category_label": self.category_label,
            "type_name": self.type_name,
            "is_fitting": self.is_fitting,
            "auto_added": self.auto_added,
            "base_length_ft": self.base_length_ft,
            "length_ft": self.length_ft,
            "horiz_ft": self.horiz_ft,
            "vert_ft": self.vert_ft,
            "source": self.source,
            "direction_known": self.direction_known,
            "status": self.status,
            "message": self.message,
        }

    def __repr__(self):
        return "<ElementRecord {} {} {:.4f}ft>".format(
            self.element_id, self.category_key, self.length_ft
        )


class RouteRecord(object):
    """One connected containment route or network."""

    __slots__ = ("route_id", "label", "elements", "element_ids",
                 "total_ft", "horiz_ft", "vert_ft", "design_total_ft",
                 "design_horiz_ft", "design_vert_ft", "conduit_count",
                 "cable_tray_count", "selected_fitting_count",
                 "auto_fitting_count", "warnings", "status")

    def __init__(self, route_id, label):
        self.route_id = route_id
        self.label = label
        self.elements = []
        self.element_ids = []
        self.total_ft = 0.0
        self.horiz_ft = 0.0
        self.vert_ft = 0.0
        self.design_total_ft = 0.0
        self.design_horiz_ft = 0.0
        self.design_vert_ft = 0.0
        self.conduit_count = 0
        self.cable_tray_count = 0
        self.selected_fitting_count = 0
        self.auto_fitting_count = 0
        self.warnings = []
        self.status = STATUS_OK

    def add_element(self, element):
        self.elements.append(element)

    @property
    def category_counts(self):
        return _category_counts(self.elements)

    def finalize(self, design_allowance_pct=0.0):
        self.elements.sort(key=lambda e: e.element_id)
        self.element_ids = [e.element_id for e in self.elements]
        self.total_ft = sum(e.length_ft for e in self.elements)
        self.horiz_ft = sum(e.horiz_ft for e in self.elements)
        self.vert_ft = sum(e.vert_ft for e in self.elements)

        factor = 1.0 + (float(design_allowance_pct or 0.0) / 100.0)
        self.design_total_ft = self.total_ft * factor
        self.design_horiz_ft = self.horiz_ft * factor
        self.design_vert_ft = self.vert_ft * factor

        self.conduit_count = sum(
            1 for e in self.elements if e.category_key == "conduit"
        )
        self.cable_tray_count = sum(
            1 for e in self.elements if e.category_key == "cable_tray"
        )
        self.selected_fitting_count = sum(
            1 for e in self.elements
            if e.is_fitting and not e.auto_added
        )
        self.auto_fitting_count = sum(
            1 for e in self.elements
            if e.is_fitting and e.auto_added
        )

        if any(e.status == STATUS_ERROR for e in self.elements):
            self.status = STATUS_ERROR
        elif (any(e.status == STATUS_WARNING for e in self.elements)
              or self.warnings):
            self.status = STATUS_WARNING
        else:
            self.status = STATUS_OK
        return self

    def to_dict(self):
        return {
            "route_id": self.route_id,
            "label": self.label,
            "element_ids": list(self.element_ids),
            "total_ft": self.total_ft,
            "horiz_ft": self.horiz_ft,
            "vert_ft": self.vert_ft,
            "design_total_ft": self.design_total_ft,
            "design_horiz_ft": self.design_horiz_ft,
            "design_vert_ft": self.design_vert_ft,
            "conduit_count": self.conduit_count,
            "cable_tray_count": self.cable_tray_count,
            "category_counts": dict(self.category_counts),
            "selected_fitting_count": self.selected_fitting_count,
            "auto_fitting_count": self.auto_fitting_count,
            "status": self.status,
        }

    def __repr__(self):
        return "<RouteRecord {} {} elements {:.4f}ft>".format(
            self.label, len(self.elements), self.total_ft
        )


class Report(object):
    """Full calculation result handed to the UI/export layer."""

    __slots__ = ("mode", "label_prefix", "selection_count",
                 "target_selection_count", "skipped_count", "processed_count",
                 "pre_error_count", "routes", "elements", "warnings",
                 "fitting_allowance_pct", "design_allowance_pct")

    def __init__(self, mode="selected", selection_count=0,
                 target_selection_count=0, skipped_count=0,
                 fitting_allowance_pct=0.0, design_allowance_pct=0.0):
        self.mode = mode
        self.label_prefix = "Network" if mode == "network" else "Route"
        self.selection_count = int(selection_count or 0)
        self.target_selection_count = int(target_selection_count or 0)
        self.skipped_count = int(skipped_count or 0)
        self.processed_count = 0
        self.pre_error_count = 0
        self.routes = []
        self.elements = []
        self.warnings = []
        self.fitting_allowance_pct = float(fitting_allowance_pct or 0.0)
        self.design_allowance_pct = float(design_allowance_pct or 0.0)

    @property
    def route_count(self):
        return len(self.routes)

    @property
    def total_ft(self):
        return float(sum((r.total_ft for r in self.routes), 0.0))

    @property
    def horiz_ft(self):
        return float(sum((r.horiz_ft for r in self.routes), 0.0))

    @property
    def vert_ft(self):
        return float(sum((r.vert_ft for r in self.routes), 0.0))

    @property
    def design_total_ft(self):
        return float(sum((r.design_total_ft for r in self.routes), 0.0))

    @property
    def design_horiz_ft(self):
        return float(sum((r.design_horiz_ft for r in self.routes), 0.0))

    @property
    def design_vert_ft(self):
        return float(sum((r.design_vert_ft for r in self.routes), 0.0))

    @property
    def error_count(self):
        return (self.pre_error_count
                + sum(1 for e in self.elements
                      if e.status == STATUS_ERROR))

    @property
    def warning_count(self):
        return len(self.warnings)

    @property
    def conduit_count(self):
        return sum(1 for e in self.elements if e.category_key == "conduit")

    @property
    def cable_tray_count(self):
        return sum(
            1 for e in self.elements if e.category_key == "cable_tray"
        )

    @property
    def category_counts(self):
        return _category_counts(self.elements)

    @property
    def selected_fitting_count(self):
        return sum(
            1 for e in self.elements
            if e.is_fitting and not e.auto_added
        )

    @property
    def auto_fitting_count(self):
        return sum(
            1 for e in self.elements
            if e.is_fitting and e.auto_added
        )

    @property
    def fitting_count(self):
        return self.selected_fitting_count + self.auto_fitting_count

    def add_route(self, route):
        self.routes.append(route)

    def add_element(self, element):
        self.elements.append(element)

    def add_warning(self, warning):
        self.warnings.append(warning)

    def to_legacy_dict(self):
        """Shape expected by the original single-window results form."""
        by_type = {}
        for element in self.elements:
            bucket = by_type.setdefault(
                element.category_label,
                {"count": 0, "total": 0.0, "horiz": 0.0, "vert": 0.0},
            )
            bucket["count"] += 1
            bucket["total"] += element.length_ft
            bucket["horiz"] += element.horiz_ft
            bucket["vert"] += element.vert_ft

        return {
            "total_length": self.total_ft,
            "total_horiz": self.horiz_ft,
            "total_vert": self.vert_ft,
            "total_count": self.processed_count,
            "conduit_count": self.conduit_count,
            "tray_count": self.cable_tray_count,
            "fitting_count": self.fitting_count,
            "selected_fitting_count": self.selected_fitting_count,
            "auto_fitting_count": self.auto_fitting_count,
            "route_count": self.route_count,
            "skipped_count": self.skipped_count,
            "warning_count": self.warning_count,
            "error_count": self.error_count,
            "mode": self.mode,
            "by_type": by_type,
        }

    def __repr__(self):
        return "<Report {} routes={} elements={} total={:.4f}ft>".format(
            self.mode, self.route_count, self.processed_count, self.total_ft
        )
