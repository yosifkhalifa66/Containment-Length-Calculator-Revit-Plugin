# -*- coding: utf-8 -*-
"""Calculate combined route lengths for selected Revit MEP elements.

This is the pyRevit entry point. The calculation engine and tabbed results
window live in the extension's lib/containment package so the core logic can
be tested outside Revit.
"""

from __future__ import absolute_import

__title__ = "Calculate\nLength"
__author__ = "Yosif Khalifa"
__version__ = "1.2.0"
__doc__ = (
    "Select supported MEP elements and/or fittings, "
    "then click to calculate route lengths for VD/SC calculations."
)

# =============================================================================
# Imports
# =============================================================================
import os
import sys
import traceback

from pyrevit import revit, script

# pyRevit adds extension/lib to sys.path automatically. This fallback keeps
# the script importable when executed from a development environment.
try:
    _here = os.path.dirname(os.path.abspath(__file__))
except NameError:
    _here = os.getcwd()
_lib_dir = os.path.abspath(os.path.join(_here, "..", "..", "..", "lib"))
if _lib_dir not in sys.path:
    sys.path.insert(0, _lib_dir)

from containment import revit_adapter
from containment import settings as containment_settings
from containment.ui import CalculatorForm
from containment.ui_helpers import show_error, show_warning

doc = revit.doc
uidoc = revit.uidoc

# Avoid the extension's "ContainmentLength.extension" section namespace.
CONFIG_SECTION = "ContainmentLengthCalculator"


# =============================================================================
# Configuration helpers
# =============================================================================

def _get_logger():
    try:
        return script.get_logger()
    except Exception:
        return None


def _error_details(context, ex):
    """Log an exception with its traceback and return dialog text."""
    try:
        details = traceback.format_exc().strip()
    except Exception:
        details = ""
    if not details or details == "NoneType: None":
        details = "{}: {}".format(type(ex).__name__, ex)
    logger = _get_logger()
    if logger:
        logger.error("{}\n{}".format(context, details))
    return "{}\n\n{}".format(context, details)


def _get_config():
    try:
        return script.get_config(CONFIG_SECTION)
    except Exception:
        return None


def _save_options(options):
    """Persist normalized options to the pyRevit user config."""
    config = _get_config()
    if config is None:
        return
    normalized = containment_settings.normalize(options)
    logger = _get_logger()
    errors = []
    option_names = ["unit"] + [
        name for name in normalized if name != "unit"
    ]
    for name in option_names:
        try:
            config.set_option(name, normalized[name])
        except Exception as ex:
            errors.append("{}: {}".format(name, ex))
    try:
        script.save_config()
    except Exception as ex:
        errors.append("config file: {}".format(ex))
    if errors and logger:
        logger.warning(
            "Could not save containment calculator settings: {}".format(
                "; ".join(errors)
            )
        )


def _resolve_project_unit():
    try:
        return revit_adapter.resolve_project_unit(doc)
    except Exception:
        return "m"


# =============================================================================
# Main
# =============================================================================

def main():
    logger = _get_logger()

    try:
        selected_ids = list(uidoc.Selection.GetElementIds())
    except Exception as ex:
        show_error(_error_details("Could not read the current selection.", ex))
        return

    if not selected_ids:
        show_warning(
            "No elements selected!\n\n"
            "Select supported MEP elements and/or their fittings in the "
            "model view, then run this tool again."
        )
        return

    selected_elements = []
    for element_id in selected_ids:
        try:
            element = doc.GetElement(element_id)
        except Exception:
            element = None
        if element is not None:
            selected_elements.append(element)

    if not selected_elements:
        show_warning(
            "The selected elements could not be read from the model.\n\n"
            "Try selecting them again."
        )
        return

    options = containment_settings.load(_get_config())

    def recalculate(new_options):
        return revit_adapter.calculate_from_revit(
            selected_elements,
            mode=new_options["mode"],
            include_end_fittings=new_options["include_end_fittings"],
            fitting_allowance_pct=new_options["fitting_allowance_pct"],
            design_allowance_pct=new_options["design_allowance_pct"],
            logger=logger,
        )

    try:
        report = recalculate(options)
    except Exception as ex:
        show_error(_error_details("The containment calculation failed.", ex))
        return

    if report.target_selection_count == 0:
        show_warning(
            "None of the selected elements are supported MEP elements "
            "or their fittings.\n\n"
            "Select the correct elements and try again."
        )
        return

    if report.processed_count == 0:
        message = (
            "No containment lengths could be calculated.\n\n"
            "Check that the selected elements have valid geometry or "
            "Length parameters."
        )
        if report.error_count:
            message += (
                "\n\n{} element(s) could not be read. See the pyRevit log."
                .format(report.error_count)
            )
        show_warning(message)
        return

    try:
        dialog = CalculatorForm(
            report=report,
            options=options,
            recalculate=recalculate,
            save_settings=_save_options,
            unit_resolver=_resolve_project_unit,
            logger=logger,
        )
        dialog.ShowDialog()
    except Exception as ex:
        show_error(_error_details("Could not open the results window.", ex))
        return

    try:
        _save_options(dialog.current_options())
    except Exception:
        pass


def run():
    try:
        main()
    except Exception as ex:
        show_error(_error_details("An unexpected error occurred.", ex))


if __name__ == "__main__":
    run()
else:
    run()
