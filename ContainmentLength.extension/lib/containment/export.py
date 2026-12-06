# -*- coding: utf-8 -*-
"""Plain-text report generation for the calculator."""

from __future__ import absolute_import

from containment import __version__, models, units

MODE_LABELS = {
    "selected": "Selected route + connected fittings",
    "network": "Full connected network",
}

LINE = "=" * 72
THIN = "-" * 72


def _route_map(report):
    return dict((route.route_id, route) for route in report.routes)


def _warning_target(warning, routes):
    parts = []
    if warning.route_id is not None:
        route = routes.get(warning.route_id)
        parts.append(route.label if route else "Route {}".format(
            warning.route_id
        ))
    if warning.element_id is not None:
        parts.append("Element {}".format(warning.element_id))
    return " / ".join(parts)


def _element_row(element, unit, precision):
    return "  {:<6} {:<8} {:<20} {:<28} {:>12} {:>12} {:>12}  {}".format(
        element.route_id if element.route_id is not None else "",
        element.element_id,
        element.category_label[:20],
        (element.type_name or "-")[:28],
        units.format_length_value(element.length_ft, unit, precision),
        units.format_length_value(element.horiz_ft, unit, precision),
        units.format_length_value(element.vert_ft, unit, precision),
        element.status,
    )


def report_text(report, unit="m", precision=None):
    """Return the full calculation report as plain text."""
    lines = []
    add = lines.append

    add("CONTAINMENT LENGTH CALCULATION")
    add(LINE)
    add("Version: {}".format(__version__))
    add("Scope:   {}".format(MODE_LABELS.get(report.mode, report.mode)))
    add("Display: {}".format(units.unit_label(unit)))
    add("")
    add("Routes:             {}".format(report.route_count))
    add("Elements processed: {}".format(report.processed_count))
    add("Category breakdown:")
    if report.category_counts:
        for category, count in report.category_counts:
            add("  {}: {}".format(category, count))
    else:
        add("  (none)")
    add("  Fittings:         {} (selected {}, auto {})".format(
        report.fitting_count,
        report.selected_fitting_count,
        report.auto_fitting_count,
    ))
    add("Selection skipped:  {}".format(report.skipped_count))
    add("Warnings / errors:  {} / {}".format(
        report.warning_count, report.error_count
    ))
    add("")
    add("GRAND TOTAL:        {}".format(
        units.format_length(report.total_ft, unit, precision)
    ))
    add("  Horizontal:       {}".format(
        units.format_length(report.horiz_ft, unit, precision)
    ))
    add("  Vertical:         {}".format(
        units.format_length(report.vert_ft, unit, precision)
    ))
    if report.design_allowance_pct:
        add("  Design total:     {} (includes +{}% allowance)".format(
            units.format_length(report.design_total_ft, unit, precision),
            report.design_allowance_pct,
        ))

    add("")
    add("ROUTE BREAKDOWN")
    add(THIN)
    if not report.routes:
        add("  (no routes)")
    for route in report.routes:
        add("{}: {}".format(
            route.label,
            units.format_length(route.total_ft, unit, precision),
        ))
        add("  Elements: {} | Categories: {}".format(
            len(route.elements),
            ", ".join(
                "{} {}".format(count, category)
                for category, count in route.category_counts
            ) or "none",
        ))
        add("  Fittings: {} (selected {}, auto {})".format(
            route.selected_fitting_count + route.auto_fitting_count,
            route.selected_fitting_count,
            route.auto_fitting_count,
        ))
        add("  Horizontal: {} | Vertical: {}".format(
            units.format_length(route.horiz_ft, unit, precision),
            units.format_length(route.vert_ft, unit, precision),
        ))
        if report.design_allowance_pct:
            add("  Design total: {}".format(
                units.format_length(
                    route.design_total_ft, unit, precision
                )
            ))
        add("  Status: {}".format(route.status))
        add("")

    add("ELEMENT DETAIL")
    add(THIN)
    add(
        "  {:<6} {:<8} {:<20} {:<28} {:>12} {:>12} {:>12}  {}".format(
            "Route", "ID", "Category", "Type",
            "Length ({})".format(units.short_label(unit)),
            "H ({})".format(units.short_label(unit)),
            "V ({})".format(units.short_label(unit)),
            "Status",
        )
    )
    if not report.elements:
        add("  (no elements)")
    for element in report.elements:
        add(_element_row(element, unit, precision))

    notes = [
        element for element in report.elements
        if element.status == models.STATUS_OK and element.message
    ]
    if notes:
        add("")
        add("ELEMENT NOTES")
        add(THIN)
        for element in notes:
            add("  {} / Element {}: {}".format(
                element.route_label or "Route",
                element.element_id,
                element.message,
            ))

    add("")
    add("WARNINGS & ERRORS")
    add(THIN)
    if not report.warnings:
        add("  (none)")
    else:
        route_lookup = _route_map(report)
        for warning in report.warnings:
            target = _warning_target(warning, route_lookup)
            prefix = "  [{}]".format(warning.severity)
            if target:
                prefix += " {}".format(target)
            add("{}: {}".format(prefix, warning.message))

    add("")
    add(LINE)
    return "\r\n".join(lines)


def warnings_text(report):
    """Return only the warnings section, for compact UI display."""
    if not report.warnings:
        return "No warnings. All processed elements look valid."
    routes = _route_map(report)
    lines = []
    for warning in report.warnings:
        target = _warning_target(warning, routes)
        prefix = "[{}]".format(warning.severity)
        if target:
            prefix += " {}".format(target)
        lines.append("{}: {}".format(prefix, warning.message))
    return "\r\n".join(lines)


def diagnostics_text(report):
    """Return a detailed diagnostics block for the Diagnostics tab."""
    lines = [
        "WARNINGS & DIAGNOSTICS",
        LINE,
        "Scope:    {}".format(MODE_LABELS.get(report.mode, report.mode)),
        "Routes:   {}".format(report.route_count),
        "Elements: {}".format(report.processed_count),
        "Warnings: {}".format(report.warning_count),
        "Errors:   {}".format(report.error_count),
        "",
    ]
    if not report.warnings:
        lines.append("No warnings or errors.")
        return "\r\n".join(lines)

    routes = _route_map(report)
    for warning in report.warnings:
        target = _warning_target(warning, routes)
        prefix = "[{}]".format(warning.severity)
        if target:
            prefix += " {}".format(target)
        lines.append("{} {}: {}".format(
            prefix, warning.code, warning.message
        ))
    return "\r\n".join(lines)


def about_text():
    """Return the About / Help tab contents."""
    lines = [
        "CONTAINMENT LENGTH CALCULATOR",
        "Version {}".format(__version__),
        LINE,
        "",
        "WHAT IT DOES",
        "Calculates combined route lengths for standard Revit MEP systems,",
        "including conduit, cable tray, pipe, duct, flex, and fittings.",
        "Connected custom MEP families are included when they expose MEP",
        "connectors. Horizontal and vertical breakdowns are also reported.",
        "",
        "HOW TO USE",
        "1. Select supported MEP elements and/or fittings in the model.",
        "2. Run Calculate Length from the Containment ribbon tab.",
        "3. Review the Summary, Routes, Elements, Report, and Diagnostics",
        "   tabs; Settings and About / Help hold the options and reference.",
        "4. Change scope or allowances in Settings, then Apply & Recalculate.",
        "",
        "ROUTE SCOPE",
        "- Selected route + bridging fittings: the selection plus fittings",
        "  that connect it. Two-port end fittings are optional. Branches",
        "  through a tee or cross are excluded.",
        "- Full connected network: every branch reachable through fittings.",
        "",
        "UNITS",
        "Project units, meters (m), centimeters (cm), millimeters (mm),",
        "feet (ft), inches (in), feet-and-inches (ft-in), and yards (yd).",
        "",
        "CALCULATION METHODS",
        "- Location curves for straight and flexible MEP elements.",
        "- Built-in length parameters, independent of UI language.",
        "- Connector distances for fittings, using the route port pair.",
        "",
        "REQUIREMENTS",
        "Revit 2020 or later with pyRevit 4.x or later.",
        "No additional Python packages are required.",
        "",
        "PROJECT PAGE",
        "https://github.com/yosifkhalifa66/Containment-Length-Calculator-Revit-Plugin",
    ]
    return "\r\n".join(lines)


def route_details_text(route, unit="m", precision=None, mode="selected"):
    """Return the details shown when a route is selected."""
    lines = [
        "{}".format(route.label),
        "=" * 48,
        "Status:     {}".format(route.status),
        "Elements:   {}".format(len(route.elements)),
        "Categories: {}".format(
            ", ".join(
                "{} {}".format(count, category)
                for category, count in route.category_counts
            ) or "none"
        ),
        "Fittings:   {} selected, {} auto-added".format(
            route.selected_fitting_count, route.auto_fitting_count
        ),
        "",
        "Length:     {}".format(
            units.format_length(route.total_ft, unit, precision)
        ),
        "Horizontal: {}".format(
            units.format_length(route.horiz_ft, unit, precision)
        ),
        "Vertical:   {}".format(
            units.format_length(route.vert_ft, unit, precision)
        ),
    ]
    if route.design_total_ft != route.total_ft:
        lines.append("Design:     {}".format(
            units.format_length(route.design_total_ft, unit, precision)
        ))
    lines.append("")
    if mode == "selected":
        lines.append(
            "This route includes the selected elements plus the fittings "
            "that connect them."
        )
    else:
        lines.append(
            "This route includes every containment element connected to "
            "the selection through fittings."
        )
    if route.warnings:
        lines.append("")
        lines.append("Warnings")
        lines.append("-" * 48)
        for warning in route.warnings:
            lines.append("  [{}] {}".format(
                warning.severity, warning.message
            ))
    return "\r\n".join(lines)
