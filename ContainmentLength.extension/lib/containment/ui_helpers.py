# -*- coding: utf-8 -*-
"""Engine-independent WinForms message helpers.

pyRevit's ``forms.alert`` is only implemented in its IronPython backend.
This module intentionally uses System.Windows.Forms so the plugin behaves the
same in IronPython and CPython.
"""

from __future__ import absolute_import

import clr

clr.AddReference("System.Windows.Forms")

from System.Windows.Forms import (
    MessageBox,
    MessageBoxButtons,
    MessageBoxIcon,
)

DEFAULT_TITLE = "Containment Length Calculator"


def show_info(message, title=DEFAULT_TITLE):
    MessageBox.Show(
        message, title, MessageBoxButtons.OK, MessageBoxIcon.Information
    )


def show_warning(message, title=DEFAULT_TITLE):
    MessageBox.Show(
        message, title, MessageBoxButtons.OK, MessageBoxIcon.Warning
    )


def show_error(message, title=DEFAULT_TITLE):
    MessageBox.Show(
        message, title, MessageBoxButtons.OK, MessageBoxIcon.Error
    )
