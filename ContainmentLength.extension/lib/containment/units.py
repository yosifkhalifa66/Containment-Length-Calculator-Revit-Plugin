# -*- coding: utf-8 -*-
"""Length conversion and formatting helpers.

Revit stores lengths in feet. All calculation code keeps that internal unit
and only converts when a value is displayed or exported.
"""

from __future__ import absolute_import

FEET_TO_METERS = 0.3048
FEET_TO_CENTIMETERS = 30.48
FEET_TO_MILLIMETERS = 304.8
FEET_TO_INCHES = 12.0
FEET_TO_YARDS = 1.0 / 3.0

DEFAULT_PRECISION = {
    "m": 3,
    "cm": 1,
    "mm": 0,
    "ft": 4,
    "in": 2,
    "ft_in": 0,
    "yd": 3,
}

VALID_UNITS = ("m", "cm", "mm", "ft", "in", "ft_in", "yd", "project")


def convert_from_feet(feet, unit):
    """Convert a value in feet to the requested display unit."""
    if unit in ("m", "project"):
        return float(feet) * FEET_TO_METERS
    if unit == "cm":
        return float(feet) * FEET_TO_CENTIMETERS
    if unit == "mm":
        return float(feet) * FEET_TO_MILLIMETERS
    if unit == "ft":
        return float(feet)
    if unit == "in":
        return float(feet) * FEET_TO_INCHES
    if unit == "ft_in":
        return float(feet)
    if unit == "yd":
        return float(feet) * FEET_TO_YARDS
    raise ValueError("Unsupported length unit: {}".format(unit))


def _gcd(a, b):
    while b:
        a, b = b, a % b
    return abs(a)


def format_feet_inches(feet, denominator=16):
    """Format feet as feet-inches with a reduced fraction.

    Examples (denominator=16):
        1.0   -> 1'-0"
        1.5   -> 1'-6"
        1.51  -> 1'-6 1/8"
        0.0   -> 0"
    """
    denominator = int(denominator or 16)
    if denominator <= 0:
        denominator = 16

    value = float(feet or 0.0)
    sign = "-" if value < 0 else ""
    value = abs(value)

    total_fractions = int(round(value * 12.0 * denominator))
    if total_fractions == 0:
        return '{}0"'.format(sign)

    fractions_per_foot = 12 * denominator
    feet_part = total_fractions // fractions_per_foot
    remainder = total_fractions % fractions_per_foot
    inches_part = remainder // denominator
    fraction_part = remainder % denominator

    fraction_text = ""
    if fraction_part:
        divisor = _gcd(fraction_part, denominator)
        numerator = fraction_part // divisor
        reduced_denominator = denominator // divisor
        fraction_text = " {}/{}".format(numerator, reduced_denominator)

    if feet_part:
        return "{}{}'-{}{}\"".format(
            sign, feet_part, inches_part, fraction_text
        )
    return "{}{}{}\"".format(sign, inches_part, fraction_text)


def _format_number(value, precision, unit):
    if precision in (None, "", "auto"):
        digits = DEFAULT_PRECISION.get(unit, 2)
    else:
        digits = int(precision)
    return "{0:.{1}f}".format(float(value), digits)


def format_length_value(feet, unit="m", precision=None):
    """Return a formatted numeric string without the unit suffix."""
    if unit == "ft_in":
        return format_feet_inches(feet)
    value = convert_from_feet(feet, unit)
    return _format_number(value, precision, unit)


def format_length(feet, unit="m", precision=None):
    """Return a formatted length including its unit suffix."""
    if unit == "ft_in":
        return format_feet_inches(feet)
    value = convert_from_feet(feet, unit)
    text = _format_number(value, precision, unit)
    if unit == "project":
        # The Revit adapter resolves project units before formatting.
        return "{} m".format(text)
    if unit == "m":
        return "{} m".format(text)
    if unit == "cm":
        return "{} cm".format(text)
    if unit == "mm":
        return "{} mm".format(text)
    if unit == "ft":
        return "{} ft".format(text)
    if unit == "in":
        return "{} in".format(text)
    if unit == "yd":
        return "{} yd".format(text)
    return text


def unit_label(unit):
    if unit == "ft_in":
        return "Feet & inches"
    if unit == "project":
        return "Project units"
    if unit == "m":
        return "Meters (m)"
    if unit == "cm":
        return "Centimeters (cm)"
    if unit == "mm":
        return "Millimeters (mm)"
    if unit == "ft":
        return "Feet (ft)"
    if unit == "in":
        return "Inches (in)"
    if unit == "yd":
        return "Yards (yd)"
    return unit


def short_label(unit):
    """Compact unit suffix used in table headers."""
    return {
        "ft_in": "ft-in",
        "project": "project",
        "m": "m",
        "cm": "cm",
        "mm": "mm",
        "ft": "ft",
        "in": "in",
        "yd": "yd",
    }.get(unit, unit)


def map_forge_unit_type_id(type_id_text):
    """Map a Revit 2022+ ForgeTypeId.TypeId string to a display unit."""
    text = str(type_id_text or "").lower()
    checks = (
        ("millimeter", "mm"),
        ("centimeter", "cm"),
        ("feetfractional", "ft_in"),
        ("fractionalinch", "in"),
        ("decimalinch", "in"),
        ("meters", "m"),
        ("feet", "ft"),
        ("inch", "in"),
    )
    for token, unit in checks:
        if token in text:
            return unit
    return None


def map_display_unit_name(display_units):
    """Map an older DisplayUnitType value to a display unit."""
    name = str(display_units or "").upper()
    checks = (
        ("METERS_CENTIMETERS", "m"),
        ("MILLIMETER", "mm"),
        ("CENTIMETER", "cm"),
        ("FEET_FRACTIONAL", "ft_in"),
        ("FEETFRACTIONAL", "ft_in"),
        ("FRACTIONAL_INCH", "in"),
        ("FRACTIONALINCH", "in"),
        ("DECIMAL_INCH", "in"),
        ("DECIMALINCH", "in"),
        ("METER", "m"),
        ("FEET", "ft"),
        ("FOOT", "ft"),
        ("INCH", "in"),
        ("YARD", "yd"),
    )
    for token, unit in checks:
        if token in name:
            return unit
    return None


def write_text_file(path, text):
    """Write a UTF-8 text file that opens correctly in Windows editors."""
    try:
        data = text.encode("utf-8-sig")
    except AttributeError:
        data = text
    handle = open(path, "wb")
    try:
        handle.write(data)
    finally:
        handle.close()
