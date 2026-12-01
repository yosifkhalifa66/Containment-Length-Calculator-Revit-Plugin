# -*- coding: utf-8 -*-
"""Route-aware length calculation over plain ElementInfo records."""

from __future__ import absolute_import

from containment import graph, models

EPSILON = 1e-9


def _log(logger, level, message):
    if logger is None:
        return
    try:
        getattr(logger, level)(message)
    except Exception:
        pass


def _as_length_result(value, info):
    if isinstance(value, models.LengthResult):
        return value
    if isinstance(value, tuple) and len(value) >= 3:
        source = value[3] if len(value) > 3 else models.SOURCE_NONE
        direction_known = value[4] if len(value) > 4 else False
        note = value[5] if len(value) > 5 else ""
        return models.LengthResult(
            value[0], value[1], value[2], source, direction_known, note
        )
    raise TypeError(
        "Length provider returned an unsupported value for element {}: {!r}"
        .format(info.element_id, value)
    )


def _fitting_length_result(info, route_ids, mode):
    pair, code, message = graph.fitting_connection_pair(info, route_ids)
    if pair is None:
        return (
            models.LengthResult(
                0.0, 0.0, 0.0, models.SOURCE_CONNECTORS, False, message
            ),
            code,
            message,
        )

    geometry = graph.connector_pair_length(pair)
    if geometry is None:
        message = "Connector origins are unavailable for this fitting."
        return (
            models.LengthResult(
                0.0, 0.0, 0.0, models.SOURCE_CONNECTORS, False, message
            ),
            "geometry",
            message,
        )

    total, horizontal, vertical = geometry
    result = models.LengthResult(
        total, horizontal, vertical,
        models.SOURCE_CONNECTORS, True, message
    )
    if code == "ambiguous" and mode == "network":
        # In network mode every branch is counted as its own element. The
        # fitting itself still needs one representative length, so keep the
        # farthest pair but do not report a route ambiguity.
        return result, "network", ""
    return result, code, message


def _warnings_for_fitting(info, result, code, message, mode):
    warnings = []
    notes = []

    if code == "ambiguous":
        if mode != "network":
            warnings.append(("ambiguous_fitting", message,
                             models.SEVERITY_WARNING))
    elif code == "end_multi":
        warnings.append(("fitting_multi_port", message,
                         models.SEVERITY_WARNING))
    elif code == "geometry":
        warnings.append(("fitting_geometry", message,
                         models.SEVERITY_WARNING))
    elif code == "no_route":
        warnings.append(("fitting_no_route", message,
                         models.SEVERITY_WARNING))
    elif code == "standalone":
        warnings.append(("standalone_fitting", message,
                         models.SEVERITY_WARNING))
    elif code == "no_pair":
        if info.connector_count <= 1:
            notes.append("Single-port fitting; no route length to add.")
        else:
            warnings.append(("fitting_no_pair", message,
                             models.SEVERITY_WARNING))
    elif code == "network":
        notes.append(
            "Network mode: fitting counted once; all branches are included "
            "as separate elements."
        )
    elif result.note:
        notes.append(result.note)

    if result.total_ft <= EPSILON and code not in ("no_pair", "no_route"):
        warnings.append((
            "zero_length",
            "Computed fitting length is zero.",
            models.SEVERITY_WARNING,
        ))

    return warnings, notes


def _warnings_for_straight(result):
    warnings = []
    notes = []
    if result.note:
        notes.append(result.note)
    if result.total_ft <= EPSILON:
        warnings.append((
            "zero_length",
            "No length could be read from the curve or Length parameter.",
            models.SEVERITY_WARNING,
        ))
    elif not result.direction_known:
        warnings.append((
            "unknown_direction",
            "Direction could not be determined. The length is included in "
            "the total but excluded from the horizontal/vertical breakdown.",
            models.SEVERITY_WARNING,
        ))
    return warnings, notes


def _calculate_element(info, is_selected, route_ids, route, report, mode,
                       fitting_allowance_pct, length_provider, logger):
    route_id = route.route_id
    route_label = route.label
    auto_added = not is_selected

    try:
        if info.is_fitting:
            result, code, message = _fitting_length_result(
                info, route_ids, mode
            )
            warnings, notes = _warnings_for_fitting(
                info, result, code, message, mode
            )
        else:
            if length_provider is None:
                raise ValueError("No length provider was supplied.")
            result = _as_length_result(length_provider(info), info)
            warnings, notes = _warnings_for_straight(result)

        factor = 1.0
        if info.is_fitting:
            factor += float(fitting_allowance_pct or 0.0) / 100.0

        base_length = result.total_ft
        length = result.total_ft * factor
        horizontal = result.horiz_ft * factor
        vertical = result.vert_ft * factor

        status = models.STATUS_OK
        for warning_code, warning_message, severity in warnings:
            if severity == models.SEVERITY_ERROR:
                status = models.STATUS_ERROR
            elif status != models.STATUS_ERROR:
                status = models.STATUS_WARNING
            warning = models.WarningRecord(
                warning_code, warning_message,
                element_id=info.element_id,
                route_id=route_id,
                severity=severity,
            )
            report.add_warning(warning)
            route.warnings.append(warning)

        messages = []
        for note in notes:
            if note and note not in messages:
                messages.append(note)
        for warning_code, warning_message, severity in warnings:
            if warning_message and warning_message not in messages:
                messages.append(warning_message)

        record = models.ElementRecord(
            element_id=info.element_id,
            category_key=info.category_key,
            category_label=info.category_label,
            type_name=info.type_name,
            is_fitting=info.is_fitting,
            auto_added=auto_added,
            base_length_ft=base_length,
            length_ft=length,
            horiz_ft=horizontal,
            vert_ft=vertical,
            source=result.source,
            direction_known=result.direction_known,
            status=status,
            message="; ".join(messages),
            route_id=route_id,
            route_label=route_label,
        )
        _log(
            logger, "debug",
            "Element {} {}: {:.4f} ft ({}), status={}".format(
                info.element_id, info.category_key, length,
                result.source, status
            )
        )
        return record

    except Exception as ex:
        message = "Could not calculate element {}: {}".format(
            info.element_id, ex
        )
        warning = models.WarningRecord(
            "calculation_error", message,
            element_id=info.element_id,
            route_id=route_id,
            severity=models.SEVERITY_ERROR,
        )
        report.add_warning(warning)
        route.warnings.append(warning)
        _log(logger, "error", message)
        return models.ElementRecord(
            element_id=info.element_id,
            category_key=info.category_key,
            category_label=info.category_label,
            type_name=info.type_name,
            is_fitting=info.is_fitting,
            auto_added=auto_added,
            base_length_ft=0.0,
            length_ft=0.0,
            horiz_ft=0.0,
            vert_ft=0.0,
            source=models.SOURCE_NONE,
            direction_known=False,
            status=models.STATUS_ERROR,
            message=message,
            route_id=route_id,
            route_label=route_label,
        )


def calculate(infos, selected_ids, mode="selected",
              include_end_fittings=True, fitting_allowance_pct=0.0,
              design_allowance_pct=0.0, length_provider=None,
              selection_count=None, skipped_count=0, pre_warnings=None,
              logger=None):
    """Calculate per-route and per-element lengths.

    Args:
        infos: dict of element_id -> ElementInfo.
        selected_ids: iterable of selected element ids.
        mode: "selected" (selected route + fittings) or "network" (all
            connected containment reachable from the selection).
        include_end_fittings: include two-port fittings at route ends.
        fitting_allowance_pct: percentage added to fitting lengths.
        design_allowance_pct: percentage added to route/grand totals.
        length_provider: callable(info) -> LengthResult for straight elements.
        selection_count: total selected count; defaults to selected + skipped.
        skipped_count: selected elements that are not containment.
        pre_warnings: warnings gathered while extracting Revit data.
        logger: optional pyRevit logger.

    Returns:
        Report
    """
    infos = dict(infos or {})
    selected_ids = set(selected_ids or [])
    if mode not in ("selected", "network"):
        mode = "selected"

    skipped_count = int(skipped_count or 0)
    if selection_count is None:
        selection_count = len(selected_ids) + skipped_count

    report = models.Report(
        mode=mode,
        selection_count=selection_count,
        target_selection_count=len(selected_ids),
        skipped_count=skipped_count,
        fitting_allowance_pct=fitting_allowance_pct,
        design_allowance_pct=design_allowance_pct,
    )

    for warning in (pre_warnings or []):
        report.add_warning(warning)
        if warning.severity == models.SEVERITY_ERROR:
            report.pre_error_count += 1

    if mode == "network":
        route_ids = set(infos.keys())
    else:
        route_ids = graph.selected_route_ids(
            infos, selected_ids, include_end_fittings
        )

    components = graph.connected_components(infos, route_ids)

    for index, component in enumerate(components):
        route_label = "{} {}".format(report.label_prefix, index + 1)
        route = models.RouteRecord(index + 1, route_label)
        for element_id in component:
            info = infos[element_id]
            is_selected = element_id in selected_ids
            record = _calculate_element(
                info, is_selected, route_ids, route, report, mode,
                fitting_allowance_pct, length_provider, logger
            )
            if record is not None:
                route.add_element(record)
                report.add_element(record)
        route.finalize(design_allowance_pct)
        report.add_route(route)

    report.processed_count = len(report.elements)
    _log(
        logger, "info",
        "Containment calculation: mode={}, routes={}, elements={}, "
        "total={:.4f} ft, warnings={}, errors={}".format(
            report.mode, report.route_count, report.processed_count,
            report.total_ft, report.warning_count, report.error_count
        )
    )
    return report
