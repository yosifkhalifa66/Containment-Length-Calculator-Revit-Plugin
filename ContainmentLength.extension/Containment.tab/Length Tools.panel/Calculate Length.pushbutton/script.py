# -*- coding: utf-8 -*-
"""Calculate total route length of selected conduits, cable trays, and fittings.

This is the pyRevit entry point. The calculation engine and tabbed results
window live in the extension's lib/containment package so the core logic can
be tested outside Revit.
"""

from __future__ import absolute_import

__title__ = "Calculate\nLength"
__author__ = "Yosif Khalifa"
__version__ = "1.1.0"
__doc__ = (
    "Select conduits, cable trays, and/or fittings, "
    "then click to calculate route lengths for VD/SC calculations."
)

# =============================================================================
# Imports
# =============================================================================
import os
import sys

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

CONFIG_SECTION = "ContainmentLength"


# =============================================================================
# Configuration helpers
# =============================================================================

def _get_logger():
    try:
        return script.get_logger()
    except Exception:
        return None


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
    try:
        containment_settings.apply_to_config(config, options)
        script.save_config()
    except Exception:
        logger = _get_logger()
        if logger:
            logger.warning("Could not save containment calculator settings.")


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
        if logger:
            logger.error("Could not read selection: {}".format(ex))
        show_error(
            "Could not read the current selection.\n\n{}".format(ex)
        )
        return

    if not selected_ids:
        show_warning(
            "No elements selected!\n\n"
            "Select conduits, cable trays, and/or their fittings in the "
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
        if logger:
            logger.error("Containment calculation failed: {}".format(ex))
        show_error(
            "The containment calculation failed.\n\n"
            "{}\n\nSee the pyRevit log for details.".format(ex)
        )
        return

    if report.target_selection_count == 0:
        show_warning(
            "None of the selected elements are conduits, cable trays, "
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
        if logger:
            logger.error("Could not open the results window: {}".format(ex))
        show_error(
            "Could not open the results window.\n\n"
            "{}\n\nSee the pyRevit log for details.".format(ex)
        )
        return

    try:
        _save_options(dialog.current_options())
    except Exception:
        pass


def run():
    try:
        main()
    except Exception as ex:
        logger = _get_logger()
        if logger:
            logger.error(
                "Unexpected containment calculator error: {}".format(ex)
            )
        show_error(
            "An unexpected error occurred.\n\n"
            "{}\n\nSee the pyRevit log for details.".format(ex)
        )


if __name__ == "__main__":
    run()
else:
    run()
