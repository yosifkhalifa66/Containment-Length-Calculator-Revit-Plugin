# -*- coding: utf-8 -*-
"""Persisted user settings for the calculator.

The functions accept a pyRevit config section object, or None for defaults.
This keeps the module importable outside Revit.
"""

from __future__ import absolute_import

MODES = ("selected", "network")
UNITS = ("m", "cm", "mm", "ft", "in", "ft_in", "yd", "project")
THEMES = ("auto", "light", "dark")

DEFAULTS = {
    "mode": "selected",
    "include_end_fittings": True,
    "fitting_allowance_pct": 0.0,
    "design_allowance_pct": 0.0,
    "unit": "project",
    "precision": "auto",
    "theme": "auto",
    "window_width": 900,
    "window_height": 650,
}


def as_bool(value, default=False):
    if isinstance(value, bool):
        return value
    if value is None:
        return bool(default)
    text = str(value).strip().lower()
    if text in ("1", "true", "yes", "on", "y"):
        return True
    if text in ("0", "false", "no", "off", "n", ""):
        return False
    return bool(default)


def as_float(value, default=0.0):
    try:
        return float(value)
    except (TypeError, ValueError):
        return float(default)


def normalize(values):
    """Return a complete, valid settings dictionary."""
    values = dict(values or {})

    mode = values.get("mode", DEFAULTS["mode"])
    if mode not in MODES:
        mode = DEFAULTS["mode"]

    unit = values.get("unit", DEFAULTS["unit"])
    if unit not in UNITS:
        unit = DEFAULTS["unit"]

    theme = values.get("theme", DEFAULTS["theme"])
    if theme not in THEMES:
        theme = DEFAULTS["theme"]

    precision = values.get("precision", DEFAULTS["precision"])
    if precision not in (None, "", "auto"):
        try:
            precision = int(precision)
        except (TypeError, ValueError):
            precision = "auto"
        if precision < 0 or precision > 6:
            precision = "auto"
    else:
        precision = "auto"

    fitting_allowance = as_float(
        values.get("fitting_allowance_pct", 0.0)
    )
    design_allowance = as_float(
        values.get("design_allowance_pct", 0.0)
    )
    if fitting_allowance < 0:
        fitting_allowance = 0.0
    elif fitting_allowance > 100:
        fitting_allowance = 100.0
    if design_allowance < 0:
        design_allowance = 0.0
    elif design_allowance > 100:
        design_allowance = 100.0

    try:
        window_width = int(values.get("window_width", 900))
    except (TypeError, ValueError):
        window_width = 900
    try:
        window_height = int(values.get("window_height", 650))
    except (TypeError, ValueError):
        window_height = 650

    return {
        "mode": mode,
        "include_end_fittings": as_bool(
            values.get("include_end_fittings", True), True
        ),
        "fitting_allowance_pct": fitting_allowance,
        "design_allowance_pct": design_allowance,
        "unit": unit,
        "precision": precision,
        "theme": theme,
        "window_width": max(700, window_width),
        "window_height": max(500, window_height),
    }


def load(config=None):
    """Load settings from a pyRevit config section (or use defaults)."""
    values = dict(DEFAULTS)
    if config is not None:
        for key, default in DEFAULTS.items():
            try:
                values[key] = config.get_option(key, default)
            except Exception:
                values[key] = default
    return normalize(values)


def apply_to_config(config, values):
    """Write normalized settings to a pyRevit config section.

    pyRevit stores values as JSON, so native ints, bools, and strings all
    round-trip correctly. The caller is responsible for calling pyRevit's
    save_config().
    """
    if config is None:
        return None
    normalized = normalize(values)
    for key, value in normalized.items():
        config.set_option(key, value)
    return normalized
