# -*- coding: utf-8 -*-
"""Pure connector-graph helpers.

The Revit adapter extracts ElementInfo/ConnectorInfo records. Everything in
this module works on those plain records and can be unit tested without Revit.
"""

from __future__ import absolute_import

import math
from collections import deque


def build_adjacency(infos):
    """Build an undirected element adjacency map from connector links."""
    adjacency = dict((eid, set()) for eid in infos)
    for eid, info in infos.items():
        for connector in info.connectors:
            for owner_id in connector.owner_ids:
                if owner_id == eid or owner_id not in infos:
                    continue
                adjacency[eid].add(owner_id)
                adjacency[owner_id].add(eid)
    return adjacency


def route_neighbor_ids(info, route_ids):
    """Return the unique route element ids connected to this element."""
    neighbors = set()
    for connector in info.connectors:
        for owner_id in connector.owner_ids:
            if owner_id != info.element_id and owner_id in route_ids:
                neighbors.add(owner_id)
    return neighbors


def route_neighbor_connectors(info, route_ids):
    """Return connectors that link this element to the route."""
    result = []
    for connector in info.connectors:
        for owner_id in connector.owner_ids:
            if owner_id != info.element_id and owner_id in route_ids:
                result.append(connector)
                break
    return result


def selected_route_ids(infos, selected_ids, include_end_fittings=True):
    """Expand a selection with fittings that belong to the selected route.

    Fittings that lie on a path between selected elements are always included,
    including chains of fittings. When ``include_end_fittings`` is true, a
    two-port fitting dangling from the end of a selected run is included as
    well. Multi-port fittings (tees/crosses) are never added as end fittings;
    they are only included when they connect at least two route elements.

    The implementation prunes non-selected leaves from the selected/fitting
    subgraph. Whatever remains is on a path between selected elements (or in
    a fitting loop attached to one), and is therefore part of the route.
    """
    selected = set(selected_ids)
    selected.intersection_update(set(infos.keys()))
    candidates = set(selected)
    candidates.update(
        eid for eid, info in infos.items() if info.is_fitting
    )
    adjacency = build_adjacency(infos)

    changed = True
    while changed:
        changed = False
        for eid in list(candidates):
            if eid in selected:
                continue
            degree = len(adjacency.get(eid, set()) & candidates)
            if degree <= 1:
                candidates.discard(eid)
                changed = True

    route_ids = set(candidates)
    if not include_end_fittings:
        return route_ids

    # Add two-port fittings that hang from the end of the route. Repeat so a
    # short chain of end fittings is included, but never add tees/crosses.
    changed = True
    while changed:
        changed = False
        for eid, info in infos.items():
            if eid in route_ids or not info.is_fitting:
                continue
            if info.connector_count > 2:
                continue
            neighbors = adjacency.get(eid, set()) & route_ids
            if len(neighbors) == 1:
                route_ids.add(eid)
                changed = True
    return route_ids


def connected_components(infos, route_ids):
    """Split route element ids into connected components.

    Components and their member ids are sorted for deterministic route numbers.
    """
    route_ids = set(route_ids)
    adjacency = build_adjacency(infos)
    visited = set()
    components = []

    for eid in sorted(route_ids):
        if eid in visited:
            continue
        queue = deque([eid])
        visited.add(eid)
        component = []
        while queue:
            current = queue.popleft()
            component.append(current)
            for neighbor in sorted(adjacency.get(current, ())):
                if neighbor in route_ids and neighbor not in visited:
                    visited.add(neighbor)
                    queue.append(neighbor)
        component.sort()
        components.append(component)

    components.sort(key=lambda item: item[0] if item else 0)
    return components


def _distance(point_a, point_b):
    if point_a is None or point_b is None:
        return None
    dx = point_b[0] - point_a[0]
    dy = point_b[1] - point_a[1]
    dz = point_b[2] - point_a[2]
    return math.sqrt(dx * dx + dy * dy + dz * dz)


def farthest_connector_pair(connectors):
    """Return the two connectors whose origins are farthest apart."""
    valid = [c for c in connectors if c.origin is not None]
    if len(valid) < 2:
        return None
    best_pair = None
    best_distance = -1.0
    for index, first in enumerate(valid):
        for second in valid[index + 1:]:
            distance = _distance(first.origin, second.origin)
            if distance is not None and distance > best_distance:
                best_distance = distance
                best_pair = (first, second)
    return best_pair


def connector_pair_length(pair):
    """Return (total, horizontal, vertical) in feet for a connector pair."""
    if not pair or len(pair) < 2:
        return None
    first, second = pair[0], pair[1]
    if first.origin is None or second.origin is None:
        return None
    dx = second.origin[0] - first.origin[0]
    dy = second.origin[1] - first.origin[1]
    dz = second.origin[2] - first.origin[2]
    total = math.sqrt(dx * dx + dy * dy + dz * dz)
    horizontal = math.sqrt(dx * dx + dy * dy)
    vertical = abs(dz)
    return total, horizontal, vertical


def fitting_connection_pair(info, route_ids):
    """Choose the connector pair that represents the route through a fitting.

    Returns ``(pair, code, message)`` where ``pair`` is a two-item tuple or
    ``None``. Codes are used by the calculator to decide on warnings:
        bridge, end, end_multi, ambiguous, no_pair, no_route
    """
    candidates = route_neighbor_connectors(info, route_ids)

    if len(candidates) == 2:
        return (candidates[0], candidates[1]), "bridge", ""

    if len(candidates) == 1:
        first = candidates[0]
        others = [c for c in info.connectors if c is not first]
        if not others:
            return None, "no_pair", "Single-port fitting has no route length."
        if first.origin is not None:
            others.sort(
                key=lambda c: (
                    _distance(first.origin, c.origin)
                    if c.origin is not None else -1.0
                ),
                reverse=True,
            )
        pair = (first, others[0])
        if info.connector_count > 2:
            return pair, "end_multi", (
                "Fitting has {} ports; using the farthest unused port for "
                "the end length.".format(info.connector_count)
            )
        return pair, "end", ""

    if len(candidates) > 2:
        pair = farthest_connector_pair(candidates)
        if pair is None:
            pair = (candidates[0], candidates[1])
        return pair, "ambiguous", (
            "Fitting connects to {} route elements; the route through the "
            "fitting is ambiguous. Using the farthest connector pair."
            .format(len(candidates))
        )

    pair = farthest_connector_pair(info.connectors)
    if pair is None:
        return None, "no_pair", (
            "Fitting has no usable connector pair for a route length."
        )
    return pair, "standalone", (
        "Fitting is not connected to another element in this route; "
        "using the farthest connector pair."
    )
