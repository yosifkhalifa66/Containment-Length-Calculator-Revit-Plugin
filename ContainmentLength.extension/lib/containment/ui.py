# -*- coding: utf-8 -*-
"""Modal WinForms interface for the Containment Length Calculator.

The form never writes to the Revit model. It displays a Report produced by
``containment.revit_adapter`` and can ask the caller to recalculate when the
scope or allowance settings change.
"""

from __future__ import absolute_import

import clr

clr.AddReference("System")
clr.AddReference("System.Drawing")
clr.AddReference("System.Windows.Forms")

from System import Decimal
from System.Drawing import (
    Color, Font, FontStyle, Point, Size, SystemIcons,
)
from System.Windows.Forms import (
    AnchorStyles, BorderStyle, Button, CheckBox, Clipboard, ComboBox,
    ComboBoxStyle, DialogResult, FlatStyle, Form, FormBorderStyle,
    FormStartPosition, GroupBox, HorizontalAlignment, Label, ListView,
    ListViewItem, NumericUpDown, SaveFileDialog, ScrollBars, TabControl,
    TabPage, TextBox, View,
)

from containment import __version__, export, models, settings, units
from containment.ui_helpers import show_error, show_warning

TITLE = "Containment Length Calculator"

UNIT_CHOICES = (
    ("project", "Project units"),
    ("m", "Meters (m)"),
    ("cm", "Centimeters (cm)"),
    ("mm", "Millimeters (mm)"),
    ("ft", "Feet (ft)"),
    ("in", "Inches (in)"),
    ("ft_in", "Feet & inches"),
    ("yd", "Yards (yd)"),
)

MODE_CHOICES = (
    ("selected", "Selected route + bridging fittings"),
    ("network", "Full connected network"),
)

PRECISION_CHOICES = (
    ("auto", "Auto"),
    (0, "0 decimals"),
    (1, "1 decimal"),
    (2, "2 decimals"),
    (3, "3 decimals"),
    (4, "4 decimals"),
    (5, "5 decimals"),
    (6, "6 decimals"),
)


def _add_column(view, title, width, align_right=False):
    column = view.Columns.Add(title, width)
    if align_right:
        column.TextAlign = HorizontalAlignment.Right
    return column


def _to_decimal(value):
    """Build a System.Decimal without relying on string overloads.

    IronPython 2.7 resolves ``Decimal('0.5')`` to the integer-only
    constructor and raises ``TypeError: expected int, got str``. Passing a
    float works in both IronPython and CPython.
    """
    try:
        return Decimal(float(value or 0.0))
    except Exception:
        return Decimal(0)


class CalculatorForm(Form):
    """Tabbed modal results window."""

    BLUE = Color.FromArgb(31, 55, 110)
    GREEN = Color.FromArgb(0, 120, 60)
    RED = Color.FromArgb(180, 40, 40)
    AMBER = Color.FromArgb(150, 95, 0)
    LIGHT_BG = Color.FromArgb(248, 249, 250)
    WARN_BG = Color.FromArgb(255, 249, 230)

    def __init__(self, report, options=None, recalculate=None,
                 save_settings=None, unit_resolver=None, logger=None):
        self.report = report
        self.options = settings.normalize(options or {})
        self.recalculate = recalculate
        self.save_settings = save_settings
        self.unit_resolver = unit_resolver
        self.logger = logger
        self._syncing = False
        self._resolved_unit_cache = None

        self._build()
        self._refresh_all()

    # ------------------------------------------------------------------
    # Construction
    # ------------------------------------------------------------------
    def _build(self):
        self.Text = "{}  |  v{}".format(TITLE, __version__)
        self.Size = Size(
            self.options["window_width"], self.options["window_height"]
        )
        self.MinimumSize = Size(900, 620)
        self.StartPosition = FormStartPosition.CenterScreen
        self.FormBorderStyle = FormBorderStyle.Sizable
        self.BackColor = Color.White
        self.Font = Font("Segoe UI", 9)
        try:
            self.Icon = SystemIcons.Application
        except Exception:
            pass
        self.FormClosing += self._on_form_closing

        # -- top bar ----------------------------------------------------
        unit_label = Label()
        unit_label.Text = "Display unit:"
        unit_label.Location = Point(16, 16)
        unit_label.Size = Size(82, 22)
        self.Controls.Add(unit_label)

        self.unit_combo = ComboBox()
        self.unit_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.unit_combo.Location = Point(100, 12)
        self.unit_combo.Size = Size(170, 24)
        for _, label in UNIT_CHOICES:
            self.unit_combo.Items.Add(label)
        self.unit_combo.SelectedIndexChanged += self._on_unit_changed
        self.Controls.Add(self.unit_combo)

        self.scope_label = Label()
        self.scope_label.Location = Point(290, 16)
        self.scope_label.Size = Size(560, 22)
        self.scope_label.ForeColor = Color.Gray
        self.scope_label.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        self.Controls.Add(self.scope_label)

        # -- tabs -------------------------------------------------------
        self.tabs = TabControl()
        self.tabs.Location = Point(12, 46)
        self.tabs.Size = Size(self.ClientSize.Width - 24,
                              self.ClientSize.Height - 104)
        self.tabs.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        self.Controls.Add(self.tabs)

        self.summary_tab = self._new_tab("Summary")
        self.routes_tab = self._new_tab("Routes")
        self.elements_tab = self._new_tab("Elements")
        self.report_tab = self._new_tab("Report")
        self.diagnostics_tab = self._new_tab("Diagnostics")
        self.settings_tab = self._new_tab("Settings")
        self.about_tab = self._new_tab("About / Help")

        self._build_summary_tab()
        self._build_routes_tab()
        self._build_elements_tab()
        self._build_report_tab()
        self._build_diagnostics_tab()
        self._build_settings_tab()
        self._build_about_tab()

        # -- bottom bar -------------------------------------------------
        self.status_label = Label()
        self.status_label.Location = Point(16, self.ClientSize.Height - 42)
        self.status_label.Size = Size(self.ClientSize.Width - 180, 22)
        self.status_label.Anchor = (
            AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right
        )
        self.status_label.ForeColor = Color.Gray
        self.Controls.Add(self.status_label)

        close_btn = Button()
        close_btn.Text = "Close"
        close_btn.Font = Font("Segoe UI", 9)
        close_btn.Size = Size(110, 30)
        close_btn.Location = Point(self.ClientSize.Width - 130,
                                   self.ClientSize.Height - 48)
        close_btn.Anchor = (
            AnchorStyles.Bottom | AnchorStyles.Right
        )
        close_btn.Click += lambda sender, args: self.Close()
        self.Controls.Add(close_btn)
        self.CancelButton = close_btn

        self._sync_setting_controls()

    def _new_tab(self, title):
        page = TabPage(title)
        page.BackColor = Color.White
        self.tabs.TabPages.Add(page)
        # Give the page its approximate final bounds before child controls
        # capture anchor margins; the TabControl will fine-tune it on layout.
        page.Size = Size(
            self.tabs.Width - 8, self.tabs.Height - 30
        )
        return page

    # -- Summary --------------------------------------------------------
    def _build_summary_tab(self):
        page = self.summary_tab

        self.total_caption = Label()
        self.total_caption.Text = "TOTAL ROUTE LENGTH"
        self.total_caption.Font = Font("Segoe UI", 9, FontStyle.Bold)
        self.total_caption.ForeColor = Color.Gray
        self.total_caption.Location = Point(24, 20)
        self.total_caption.Size = Size(260, 20)
        page.Controls.Add(self.total_caption)

        self.total_value = Label()
        self.total_value.Text = "-"
        self.total_value.Font = Font("Segoe UI", 26, FontStyle.Bold)
        self.total_value.ForeColor = self.BLUE
        self.total_value.Location = Point(22, 40)
        self.total_value.Size = Size(520, 50)
        page.Controls.Add(self.total_value)

        self.design_value = Label()
        self.design_value.Text = ""
        self.design_value.Font = Font("Segoe UI", 9, FontStyle.Italic)
        self.design_value.ForeColor = self.GREEN
        self.design_value.Location = Point(26, 92)
        self.design_value.Size = Size(520, 20)
        page.Controls.Add(self.design_value)

        self.hv_value = Label()
        self.hv_value.Text = ""
        self.hv_value.Font = Font("Segoe UI", 10)
        self.hv_value.ForeColor = Color.Black
        self.hv_value.Location = Point(26, 116)
        self.hv_value.Size = Size(560, 22)
        page.Controls.Add(self.hv_value)

        self.copy_total_btn = Button()
        self.copy_total_btn.Text = "Copy Total"
        self.copy_total_btn.Font = Font("Segoe UI", 9, FontStyle.Bold)
        self.copy_total_btn.Size = Size(150, 32)
        self.copy_total_btn.Location = Point(page.Width - 178, 40)
        self.copy_total_btn.BackColor = self.BLUE
        self.copy_total_btn.ForeColor = Color.White
        self.copy_total_btn.FlatStyle = FlatStyle.Flat
        self.copy_total_btn.FlatAppearance.BorderSize = 0
        self.copy_total_btn.Anchor = AnchorStyles.Top | AnchorStyles.Right
        self.copy_total_btn.Click += self._on_copy_total
        page.Controls.Add(self.copy_total_btn)

        self.copy_summary_btn = Button()
        self.copy_summary_btn.Text = "Copy Summary"
        self.copy_summary_btn.Font = Font("Segoe UI", 9)
        self.copy_summary_btn.Size = Size(150, 32)
        self.copy_summary_btn.Location = Point(page.Width - 178, 78)
        self.copy_summary_btn.Anchor = AnchorStyles.Top | AnchorStyles.Right
        self.copy_summary_btn.Click += self._on_copy_summary
        page.Controls.Add(self.copy_summary_btn)

        counts = GroupBox()
        counts.Text = "  Contents  "
        counts.Font = Font("Segoe UI", 9, FontStyle.Bold)
        counts.ForeColor = self.BLUE
        counts.Location = Point(24, 152)
        counts.Size = Size(400, 150)
        counts.Anchor = AnchorStyles.Top | AnchorStyles.Left
        page.Controls.Add(counts)

        self.counts_labels = {}
        rows = (
            ("routes", "Routes"),
            ("elements", "Elements processed"),
            ("conduits", "Conduits"),
            ("trays", "Cable trays"),
            ("fittings", "Fittings (selected / auto)"),
            ("skipped", "Selection skipped"),
        )
        y = 24
        for key, caption in rows:
            lbl = Label()
            lbl.Text = caption + ":"
            lbl.Location = Point(14, y)
            lbl.Size = Size(200, 20)
            counts.Controls.Add(lbl)

            val = Label()
            val.Text = "-"
            val.Font = Font("Segoe UI", 9, FontStyle.Bold)
            val.Location = Point(220, y)
            val.Size = Size(165, 20)
            counts.Controls.Add(val)
            self.counts_labels[key] = val
            y += 20

        status = GroupBox()
        status.Text = "  Status & warnings  "
        status.Font = Font("Segoe UI", 9, FontStyle.Bold)
        status.ForeColor = self.BLUE
        status.Location = Point(440, 152)
        status.Size = Size(390, 150)
        status.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        page.Controls.Add(status)

        self.status_summary = Label()
        self.status_summary.Text = "-"
        self.status_summary.Font = Font("Segoe UI", 10, FontStyle.Bold)
        self.status_summary.Location = Point(14, 24)
        self.status_summary.Size = Size(360, 22)
        status.Controls.Add(self.status_summary)

        self.warning_box = TextBox()
        self.warning_box.Multiline = True
        self.warning_box.ReadOnly = True
        self.warning_box.ScrollBars = ScrollBars.Vertical
        self.warning_box.BackColor = self.WARN_BG
        self.warning_box.BorderStyle = getattr(BorderStyle, "None")
        self.warning_box.Location = Point(14, 50)
        self.warning_box.Size = Size(360, 86)
        self.warning_box.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        status.Controls.Add(self.warning_box)

        self.notes_box = TextBox()
        self.notes_box.Multiline = True
        self.notes_box.ReadOnly = True
        self.notes_box.ScrollBars = ScrollBars.Vertical
        self.notes_box.BackColor = self.LIGHT_BG
        self.notes_box.Location = Point(24, 318)
        self.notes_box.Size = Size(806, self.tabs.Height - 360)
        self.notes_box.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        page.Controls.Add(self.notes_box)

    # -- Routes ---------------------------------------------------------
    def _build_routes_tab(self):
        page = self.routes_tab

        self.routes_list = ListView()
        self.routes_list.View = View.Details
        self.routes_list.FullRowSelect = True
        self.routes_list.GridLines = True
        self.routes_list.MultiSelect = False
        self.routes_list.HideSelection = False
        self.routes_list.Location = Point(10, 10)
        self.routes_list.Size = Size(470, self.tabs.Height - 42)
        self.routes_list.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Bottom
        )
        _add_column(self.routes_list, "Route", 60)
        _add_column(self.routes_list, "Elements", 62, True)
        _add_column(self.routes_list, "Horizontal", 90, True)
        _add_column(self.routes_list, "Vertical", 90, True)
        _add_column(self.routes_list, "Total", 100, True)
        _add_column(self.routes_list, "Status", 65)
        self.routes_list.SelectedIndexChanged += self._on_route_selected
        self.routes_list.DoubleClick += self._on_route_double_click
        page.Controls.Add(self.routes_list)

        self.route_details = TextBox()
        self.route_details.Multiline = True
        self.route_details.ReadOnly = True
        self.route_details.ScrollBars = ScrollBars.Both
        self.route_details.WordWrap = False
        self.route_details.Font = Font("Consolas", 9)
        self.route_details.BackColor = self.LIGHT_BG
        self.route_details.Location = Point(486, 10)
        self.route_details.Size = Size(360, self.tabs.Height - 42)
        self.route_details.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        page.Controls.Add(self.route_details)

    # -- Elements -------------------------------------------------------
    def _build_elements_tab(self):
        page = self.elements_tab

        filter_label = Label()
        filter_label.Text = "Route filter:"
        filter_label.Location = Point(10, 13)
        filter_label.Size = Size(78, 20)
        page.Controls.Add(filter_label)

        self.route_filter = ComboBox()
        self.route_filter.DropDownStyle = ComboBoxStyle.DropDownList
        self.route_filter.Location = Point(92, 9)
        self.route_filter.Size = Size(280, 24)
        self.route_filter.SelectedIndexChanged += self._on_filter_changed
        page.Controls.Add(self.route_filter)

        self.element_count_label = Label()
        self.element_count_label.Location = Point(390, 13)
        self.element_count_label.Size = Size(420, 20)
        self.element_count_label.ForeColor = Color.Gray
        page.Controls.Add(self.element_count_label)

        self.elements_list = ListView()
        self.elements_list.View = View.Details
        self.elements_list.FullRowSelect = True
        self.elements_list.GridLines = True
        self.elements_list.MultiSelect = False
        self.elements_list.HideSelection = False
        self.elements_list.Location = Point(10, 40)
        self.elements_list.Size = Size(830, self.tabs.Height - 72)
        self.elements_list.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        _add_column(self.elements_list, "Route", 60)
        _add_column(self.elements_list, "ID", 65, True)
        _add_column(self.elements_list, "Category", 125)
        _add_column(self.elements_list, "Auto", 50)
        _add_column(self.elements_list, "Type", 170)
        _add_column(self.elements_list, "Length", 95, True)
        _add_column(self.elements_list, "H", 85, True)
        _add_column(self.elements_list, "V", 85, True)
        _add_column(self.elements_list, "Source", 110)
        _add_column(self.elements_list, "Status", 70)
        _add_column(self.elements_list, "Notes", 260)
        page.Controls.Add(self.elements_list)

    # -- Report ---------------------------------------------------------
    def _build_report_tab(self):
        page = self.report_tab

        self.report_box = TextBox()
        self.report_box.Multiline = True
        self.report_box.ReadOnly = True
        self.report_box.ScrollBars = ScrollBars.Both
        self.report_box.WordWrap = False
        self.report_box.Font = Font("Consolas", 9)
        self.report_box.BackColor = self.LIGHT_BG
        self.report_box.Location = Point(10, 10)
        self.report_box.Size = Size(830, self.tabs.Height - 78)
        self.report_box.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        page.Controls.Add(self.report_box)

        copy_btn = Button()
        copy_btn.Text = "Copy Report"
        copy_btn.Font = Font("Segoe UI", 9, FontStyle.Bold)
        copy_btn.Size = Size(130, 32)
        copy_btn.Location = Point(10, self.tabs.Height - 60)
        copy_btn.BackColor = self.BLUE
        copy_btn.ForeColor = Color.White
        copy_btn.FlatStyle = FlatStyle.Flat
        copy_btn.FlatAppearance.BorderSize = 0
        copy_btn.Anchor = AnchorStyles.Bottom | AnchorStyles.Left
        copy_btn.Click += self._on_copy_report
        page.Controls.Add(copy_btn)

        save_btn = Button()
        save_btn.Text = "Save as Text..."
        save_btn.Font = Font("Segoe UI", 9)
        save_btn.Size = Size(140, 32)
        save_btn.Location = Point(150, self.tabs.Height - 60)
        save_btn.Anchor = AnchorStyles.Bottom | AnchorStyles.Left
        save_btn.Click += self._on_save_report
        page.Controls.Add(save_btn)

    # -- Diagnostics ----------------------------------------------------
    def _build_diagnostics_tab(self):
        page = self.diagnostics_tab

        self.diagnostics_summary = Label()
        self.diagnostics_summary.Text = ""
        self.diagnostics_summary.Location = Point(12, 12)
        self.diagnostics_summary.Size = Size(820, 20)
        self.diagnostics_summary.ForeColor = Color.Gray
        self.diagnostics_summary.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        page.Controls.Add(self.diagnostics_summary)

        self.diagnostics_list = ListView()
        self.diagnostics_list.View = View.Details
        self.diagnostics_list.FullRowSelect = True
        self.diagnostics_list.GridLines = True
        self.diagnostics_list.MultiSelect = False
        self.diagnostics_list.HideSelection = False
        self.diagnostics_list.Location = Point(10, 38)
        self.diagnostics_list.Size = Size(830, page.Height - 90)
        self.diagnostics_list.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        _add_column(self.diagnostics_list, "Severity", 80)
        _add_column(self.diagnostics_list, "Route", 90)
        _add_column(self.diagnostics_list, "Element", 80, True)
        _add_column(self.diagnostics_list, "Code", 150)
        _add_column(self.diagnostics_list, "Message", 400)
        page.Controls.Add(self.diagnostics_list)

        copy_btn = Button()
        copy_btn.Text = "Copy Diagnostics"
        copy_btn.Font = Font("Segoe UI", 9)
        copy_btn.Size = Size(160, 32)
        copy_btn.Location = Point(10, page.Height - 44)
        copy_btn.Anchor = AnchorStyles.Bottom | AnchorStyles.Left
        copy_btn.Click += self._on_copy_diagnostics
        page.Controls.Add(copy_btn)

    # -- About / Help ---------------------------------------------------
    def _build_about_tab(self):
        page = self.about_tab

        self.about_box = TextBox()
        self.about_box.Multiline = True
        self.about_box.ReadOnly = True
        self.about_box.ScrollBars = ScrollBars.Vertical
        self.about_box.WordWrap = True
        self.about_box.Font = Font("Segoe UI", 9)
        self.about_box.BackColor = self.LIGHT_BG
        self.about_box.Location = Point(10, 10)
        self.about_box.Size = Size(830, page.Height - 62)
        self.about_box.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left
            | AnchorStyles.Right | AnchorStyles.Bottom
        )
        self.about_box.Text = export.about_text()
        page.Controls.Add(self.about_box)

        link_btn = Button()
        link_btn.Text = "Open Project Page"
        link_btn.Font = Font("Segoe UI", 9)
        link_btn.Size = Size(170, 32)
        link_btn.Location = Point(10, page.Height - 44)
        link_btn.Anchor = AnchorStyles.Bottom | AnchorStyles.Left
        link_btn.Click += self._on_open_project_page
        page.Controls.Add(link_btn)

    # -- Settings -------------------------------------------------------
    def _build_settings_tab(self):
        page = self.settings_tab

        scope = GroupBox()
        scope.Text = "  Route scope  "
        scope.Font = Font("Segoe UI", 9, FontStyle.Bold)
        scope.ForeColor = self.BLUE
        scope.Location = Point(16, 16)
        scope.Size = Size(450, 150)
        page.Controls.Add(scope)

        mode_lbl = Label()
        mode_lbl.Text = "Scope mode:"
        mode_lbl.Location = Point(16, 28)
        mode_lbl.Size = Size(90, 20)
        scope.Controls.Add(mode_lbl)

        self.mode_combo = ComboBox()
        self.mode_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.mode_combo.Location = Point(115, 25)
        self.mode_combo.Size = Size(310, 24)
        for _, label in MODE_CHOICES:
            self.mode_combo.Items.Add(label)
        scope.Controls.Add(self.mode_combo)

        self.end_fittings_check = CheckBox()
        self.end_fittings_check.Text = (
            "Include two-port fittings at the ends of the selected route"
        )
        self.end_fittings_check.Location = Point(16, 62)
        self.end_fittings_check.Size = Size(410, 24)
        scope.Controls.Add(self.end_fittings_check)

        scope_note = Label()
        scope_note.Text = (
            "Selected route counts only the selection plus fittings that "
            "connect it.\nFull network follows every connected branch."
        )
        scope_note.ForeColor = Color.Gray
        scope_note.Location = Point(16, 92)
        scope_note.Size = Size(410, 44)
        scope.Controls.Add(scope_note)

        allow = GroupBox()
        allow.Text = "  Allowances  "
        allow.Font = Font("Segoe UI", 9, FontStyle.Bold)
        allow.ForeColor = self.BLUE
        allow.Location = Point(16, 184)
        allow.Size = Size(450, 130)
        page.Controls.Add(allow)

        fitting_lbl = Label()
        fitting_lbl.Text = "Fitting allowance (%):"
        fitting_lbl.Location = Point(16, 30)
        fitting_lbl.Size = Size(160, 20)
        allow.Controls.Add(fitting_lbl)

        self.fitting_input = NumericUpDown()
        self.fitting_input.DecimalPlaces = 1
        self.fitting_input.Minimum = Decimal(0)
        self.fitting_input.Maximum = Decimal(100)
        self.fitting_input.Increment = _to_decimal(0.5)
        self.fitting_input.Location = Point(190, 27)
        self.fitting_input.Size = Size(90, 24)
        allow.Controls.Add(self.fitting_input)

        design_lbl = Label()
        design_lbl.Text = "Design allowance (%):"
        design_lbl.Location = Point(16, 66)
        design_lbl.Size = Size(160, 20)
        allow.Controls.Add(design_lbl)

        self.design_input = NumericUpDown()
        self.design_input.DecimalPlaces = 1
        self.design_input.Minimum = Decimal(0)
        self.design_input.Maximum = Decimal(100)
        self.design_input.Increment = _to_decimal(0.5)
        self.design_input.Location = Point(190, 63)
        self.design_input.Size = Size(90, 24)
        allow.Controls.Add(self.design_input)

        allow_note = Label()
        allow_note.Text = (
            "Fitting allowance applies to fitting lengths only.\n"
            "Design allowance applies to route and grand totals."
        )
        allow_note.ForeColor = Color.Gray
        allow_note.Location = Point(16, 96)
        allow_note.Size = Size(410, 30)
        allow.Controls.Add(allow_note)

        display = GroupBox()
        display.Text = "  Display  "
        display.Font = Font("Segoe UI", 9, FontStyle.Bold)
        display.ForeColor = self.BLUE
        display.Location = Point(480, 16)
        display.Size = Size(370, 150)
        display.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        page.Controls.Add(display)

        precision_lbl = Label()
        precision_lbl.Text = "Decimal precision:"
        precision_lbl.Location = Point(16, 30)
        precision_lbl.Size = Size(130, 20)
        display.Controls.Add(precision_lbl)

        self.precision_combo = ComboBox()
        self.precision_combo.DropDownStyle = ComboBoxStyle.DropDownList
        self.precision_combo.Location = Point(150, 27)
        self.precision_combo.Size = Size(180, 24)
        for _, label in PRECISION_CHOICES:
            self.precision_combo.Items.Add(label)
        self.precision_combo.SelectedIndexChanged += (
            self._on_precision_changed
        )
        display.Controls.Add(self.precision_combo)

        display_note = Label()
        display_note.Text = (
            "The display unit is selected at the top of the window.\n"
            "Project units follow the length units set in the Revit project."
        )
        display_note.ForeColor = Color.Gray
        display_note.Location = Point(16, 64)
        display_note.Size = Size(330, 46)
        display.Controls.Add(display_note)

        apply_btn = Button()
        apply_btn.Text = "Apply && Recalculate"
        apply_btn.Font = Font("Segoe UI", 9, FontStyle.Bold)
        apply_btn.Size = Size(190, 34)
        apply_btn.Location = Point(16, 332)
        apply_btn.BackColor = self.BLUE
        apply_btn.ForeColor = Color.White
        apply_btn.FlatStyle = FlatStyle.Flat
        apply_btn.FlatAppearance.BorderSize = 0
        apply_btn.Click += self._on_apply_settings
        page.Controls.Add(apply_btn)

        reset_btn = Button()
        reset_btn.Text = "Restore Defaults"
        reset_btn.Font = Font("Segoe UI", 9)
        reset_btn.Size = Size(140, 34)
        reset_btn.Location = Point(216, 332)
        reset_btn.Click += self._on_reset_settings
        page.Controls.Add(reset_btn)

        self.settings_status = Label()
        self.settings_status.Location = Point(376, 338)
        self.settings_status.Size = Size(460, 22)
        self.settings_status.ForeColor = Color.Gray
        self.settings_status.Anchor = (
            AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right
        )
        page.Controls.Add(self.settings_status)

    # ------------------------------------------------------------------
    # Options / units
    # ------------------------------------------------------------------
    def _selected_combo_value(self, combo, choices, default):
        index = combo.SelectedIndex
        if index < 0 or index >= len(choices):
            return default
        return choices[index][0]

    def _set_combo_value(self, combo, choices, value):
        for index, (choice_value, _) in enumerate(choices):
            if choice_value == value:
                combo.SelectedIndex = index
                return
        combo.SelectedIndex = 0

    def _resolved_unit(self):
        unit = self.options.get("unit", "m")
        if unit != "project":
            return unit
        if self._resolved_unit_cache:
            return self._resolved_unit_cache
        resolved = None
        if self.unit_resolver is not None:
            try:
                resolved = self.unit_resolver()
            except Exception:
                resolved = None
        if resolved not in ("m", "cm", "mm", "ft", "in", "ft_in", "yd"):
            resolved = "m"
        self._resolved_unit_cache = resolved
        return resolved

    def _precision(self):
        value = self.options.get("precision", "auto")
        if value in (None, "", "auto"):
            return None
        return int(value)

    def _fmt(self, feet):
        return units.format_length(
            feet, self._resolved_unit(), self._precision()
        )

    def _fmt_value(self, feet):
        return units.format_length_value(
            feet, self._resolved_unit(), self._precision()
        )

    def _unit_text(self):
        if self.options.get("unit") == "project":
            return "Project units ({})".format(self._resolved_unit())
        return units.unit_label(self._resolved_unit())

    def current_options(self):
        """Return normalized options reflecting the controls."""
        options = dict(self.options)
        options["unit"] = self._selected_combo_value(
            self.unit_combo, UNIT_CHOICES, options.get("unit", "m")
        )
        options["mode"] = self._selected_combo_value(
            self.mode_combo, MODE_CHOICES, options.get("mode", "selected")
        )
        options["precision"] = self._selected_combo_value(
            self.precision_combo, PRECISION_CHOICES,
            options.get("precision", "auto")
        )
        options["include_end_fittings"] = bool(
            self.end_fittings_check.Checked
        )
        options["fitting_allowance_pct"] = float(self.fitting_input.Value)
        options["design_allowance_pct"] = float(self.design_input.Value)
        options["window_width"] = self.Width
        options["window_height"] = self.Height
        return settings.normalize(options)

    def _sync_setting_controls(self):
        self._syncing = True
        try:
            self._set_combo_value(
                self.unit_combo, UNIT_CHOICES,
                self.options.get("unit", "m")
            )
            self._set_combo_value(
                self.mode_combo, MODE_CHOICES,
                self.options.get("mode", "selected")
            )
            self._set_combo_value(
                self.precision_combo, PRECISION_CHOICES,
                self.options.get("precision", "auto")
            )
            self.end_fittings_check.Checked = bool(
                self.options.get("include_end_fittings", True)
            )
            self.fitting_input.Value = _to_decimal(
                self.options.get("fitting_allowance_pct", 0.0)
            )
            self.design_input.Value = _to_decimal(
                self.options.get("design_allowance_pct", 0.0)
            )
        finally:
            self._syncing = False

    # ------------------------------------------------------------------
    # Refresh
    # ------------------------------------------------------------------
    def _refresh_all(self):
        self._resolved_unit_cache = None
        self.total_value.Text = self._fmt(self.report.total_ft)
        self.hv_value.Text = "Horizontal: {}     Vertical: {}".format(
            self._fmt(self.report.horiz_ft),
            self._fmt(self.report.vert_ft),
        )
        if self.report.design_allowance_pct:
            self.design_value.Text = "Design total (including +{}%): {}".format(
                self.report.design_allowance_pct,
                self._fmt(self.report.design_total_ft),
            )
        else:
            self.design_value.Text = (
                "Design allowance is off; showing measured route length only."
            )

        self.scope_label.Text = "Scope: {}   |   Display: {}".format(
            dict(MODE_CHOICES).get(self.report.mode, self.report.mode),
            self._unit_text(),
        )

        self._refresh_summary()
        self._refresh_routes()
        self._refresh_filter()
        self._refresh_elements()
        self._refresh_report()
        self._refresh_diagnostics()
        self.settings_status.Text = ""
        self._set_status(
            "{} route(s), {} element(s), {} warning(s), {} error(s).".format(
                self.report.route_count,
                self.report.processed_count,
                self.report.warning_count,
                self.report.error_count,
            )
        )

    def _refresh_summary(self):
        self.counts_labels["routes"].Text = str(self.report.route_count)
        self.counts_labels["elements"].Text = str(
            self.report.processed_count
        )
        self.counts_labels["conduits"].Text = str(
            self.report.conduit_count
        )
        self.counts_labels["trays"].Text = str(
            self.report.cable_tray_count
        )
        self.counts_labels["fittings"].Text = "{} / {}".format(
            self.report.selected_fitting_count,
            self.report.auto_fitting_count,
        )
        self.counts_labels["skipped"].Text = str(self.report.skipped_count)

        if self.report.error_count:
            self.status_summary.Text = "{} error(s) - see warnings".format(
                self.report.error_count
            )
            self.status_summary.ForeColor = self.RED
        elif self.report.warning_count:
            self.status_summary.Text = "{} warning(s) - review before use".format(
                self.report.warning_count
            )
            self.status_summary.ForeColor = self.AMBER
        else:
            self.status_summary.Text = "OK - no warnings"
            self.status_summary.ForeColor = self.GREEN

        self.warning_box.Text = export.warnings_text(self.report)

        notes = []
        if self.report.category_counts:
            notes.append(
                "Combined totals include: {}.".format(
                    ", ".join(
                        "{} {}".format(count, category)
                        for category, count in self.report.category_counts
                    )
                )
            )
        if self.report.skipped_count:
            notes.append(
                "{} selected element(s) were not supported MEP elements and "
                "were skipped.".format(self.report.skipped_count)
            )
        if self.report.mode == "selected":
            notes.append(
                "Scope is the selected route. Unselected branches connected "
                "through a tee or cross are excluded. Use Settings > Route "
                "scope > Full connected network to include them."
            )
        else:
            notes.append(
                "Scope is the full connected network. Every branch reachable "
                "from the selection through containment fittings is included."
            )
        if self.report.fitting_allowance_pct:
            notes.append(
                "Fitting allowance: +{}% applied to fitting lengths.".format(
                    self.report.fitting_allowance_pct
                )
            )
        if self.report.design_allowance_pct:
            notes.append(
                "Design allowance: +{}% applied to route and grand "
                "totals.".format(self.report.design_allowance_pct)
            )
        notes.append(
            "Route labels are numbered in ascending element-id order for "
            "repeatable reports."
        )
        self.notes_box.Text = "\r\n".join(notes)

    def _refresh_routes(self):
        selected_id = None
        if self.routes_list.SelectedItems.Count:
            selected_id = self.routes_list.SelectedItems[0].Tag

        self.routes_list.BeginUpdate()
        try:
            self.routes_list.Items.Clear()
            for route in self.report.routes:
                item = ListViewItem(route.label)
                item.SubItems.Add(str(len(route.elements)))
                item.SubItems.Add(self._fmt(route.horiz_ft))
                item.SubItems.Add(self._fmt(route.vert_ft))
                item.SubItems.Add(self._fmt(route.total_ft))
                item.SubItems.Add(route.status)
                if route.status == models.STATUS_ERROR:
                    item.ForeColor = self.RED
                elif route.status == models.STATUS_WARNING:
                    item.ForeColor = self.AMBER
                item.Tag = route.route_id
                self.routes_list.Items.Add(item)
        finally:
            self.routes_list.EndUpdate()

        target_index = 0
        if selected_id is not None:
            for index, item in enumerate(self.routes_list.Items):
                if item.Tag == selected_id:
                    target_index = index
                    break
        if self.routes_list.Items.Count:
            self.routes_list.Items[target_index].Selected = True
            self.routes_list.Items[target_index].Focused = True
            self._show_route_details()
        else:
            self.route_details.Text = "No routes to display."

    def _show_route_details(self):
        if not self.routes_list.SelectedItems.Count:
            self.route_details.Text = "Select a route to see its details."
            return
        route_id = self.routes_list.SelectedItems[0].Tag
        route = None
        for candidate in self.report.routes:
            if candidate.route_id == route_id:
                route = candidate
                break
        if route is None:
            self.route_details.Text = ""
            return
        self.route_details.Text = export.route_details_text(
            route,
            unit=self._resolved_unit(),
            precision=self._precision(),
            mode=self.report.mode,
        )

    def _refresh_filter(self):
        previous = None
        if self.route_filter.SelectedIndex > 0:
            previous = str(self.route_filter.SelectedItem)

        self.route_filter.SelectedIndexChanged -= self._on_filter_changed
        try:
            self.route_filter.Items.Clear()
            self.route_filter.Items.Add("All routes")
            for route in self.report.routes:
                self.route_filter.Items.Add(route.label)
        finally:
            self.route_filter.SelectedIndexChanged += self._on_filter_changed

        index = 0
        if previous is not None:
            for candidate_index in range(1, self.route_filter.Items.Count):
                if str(self.route_filter.Items[candidate_index]) == previous:
                    index = candidate_index
                    break
        if self.route_filter.Items.Count:
            self.route_filter.SelectedIndex = index

    def _filtered_elements(self):
        index = self.route_filter.SelectedIndex
        if index <= 0 or index > len(self.report.routes):
            return list(self.report.elements)
        route = self.report.routes[index - 1]
        return list(route.elements)

    def _refresh_elements(self):
        self.elements_list.BeginUpdate()
        try:
            self.elements_list.Items.Clear()
            for element in self._filtered_elements():
                item = ListViewItem(
                    str(element.route_id)
                    if element.route_id is not None else ""
                )
                item.SubItems.Add(str(element.element_id))
                item.SubItems.Add(element.category_label)
                item.SubItems.Add("Yes" if element.auto_added else "")
                item.SubItems.Add(element.type_name or "-")
                item.SubItems.Add(self._fmt_value(element.length_ft))
                item.SubItems.Add(self._fmt_value(element.horiz_ft))
                item.SubItems.Add(self._fmt_value(element.vert_ft))
                item.SubItems.Add(element.source)
                item.SubItems.Add(element.status)
                item.SubItems.Add(element.message or "")
                if element.status == models.STATUS_ERROR:
                    item.ForeColor = self.RED
                elif element.status == models.STATUS_WARNING:
                    item.ForeColor = self.AMBER
                item.Tag = element.element_id
                self.elements_list.Items.Add(item)
        finally:
            self.elements_list.EndUpdate()

        total = self.elements_list.Items.Count
        visible = len(self.report.elements)
        if total == visible:
            self.element_count_label.Text = "{} element(s)".format(visible)
        else:
            self.element_count_label.Text = "{} of {} element(s)".format(
                total, visible
            )

    def _refresh_report(self):
        self.report_box.Text = export.report_text(
            self.report,
            unit=self._resolved_unit(),
            precision=self._precision(),
        )

    def _refresh_diagnostics(self):
        self.diagnostics_summary.Text = (
            "{} warning(s), {} error(s) across {} route(s).".format(
                self.report.warning_count,
                self.report.error_count,
                self.report.route_count,
            )
        )
        if self.report.error_count:
            self.diagnostics_summary.ForeColor = self.RED
        elif self.report.warning_count:
            self.diagnostics_summary.ForeColor = self.AMBER
        else:
            self.diagnostics_summary.ForeColor = self.GREEN

        labels = dict(
            (route.route_id, route.label) for route in self.report.routes
        )
        self.diagnostics_list.BeginUpdate()
        try:
            self.diagnostics_list.Items.Clear()
            for warning in self.report.warnings:
                item = ListViewItem(str(warning.severity).upper())
                item.SubItems.Add(labels.get(warning.route_id, ""))
                item.SubItems.Add(
                    str(warning.element_id)
                    if warning.element_id is not None else ""
                )
                item.SubItems.Add(warning.code)
                item.SubItems.Add(warning.message)
                if warning.severity == models.SEVERITY_ERROR:
                    item.ForeColor = self.RED
                else:
                    item.ForeColor = self.AMBER
                self.diagnostics_list.Items.Add(item)
        finally:
            self.diagnostics_list.EndUpdate()

    def _set_status(self, text):
        self.status_label.Text = text

    # ------------------------------------------------------------------
    # Events
    # ------------------------------------------------------------------
    def _on_unit_changed(self, sender, args):
        if self._syncing:
            return
        self.options["unit"] = self._selected_combo_value(
            self.unit_combo, UNIT_CHOICES, "m"
        )
        self._resolved_unit_cache = None
        self._refresh_all()
        if self.save_settings is not None:
            try:
                self.save_settings(self.current_options())
            except Exception:
                pass

    def _on_precision_changed(self, sender, args):
        if self._syncing:
            return
        self.options["precision"] = self._selected_combo_value(
            self.precision_combo, PRECISION_CHOICES, "auto"
        )
        self._refresh_all()
        if self.save_settings is not None:
            try:
                self.save_settings(self.current_options())
            except Exception:
                pass

    def _on_route_selected(self, sender, args):
        self._show_route_details()

    def _on_route_double_click(self, sender, args):
        if not self.routes_list.SelectedItems.Count:
            return
        route_id = self.routes_list.SelectedItems[0].Tag
        for index, route in enumerate(self.report.routes):
            if route.route_id == route_id:
                self.route_filter.SelectedIndex = index + 1
                self.tabs.SelectedTab = self.elements_tab
                return

    def _on_filter_changed(self, sender, args):
        self._refresh_elements()

    def _on_copy_report(self, sender, args):
        try:
            Clipboard.SetText(self.report_box.Text)
            self._set_status("Report copied to the clipboard.")
        except Exception as ex:
            show_warning(
                "Could not copy the report to the clipboard.\n\n{}".format(ex)
            )

    def _on_copy_total(self, sender, args):
        text = self._fmt_value(self.report.total_ft)
        try:
            Clipboard.SetText(text)
            self._set_status("Total length copied: {}".format(text))
        except Exception as ex:
            show_warning(
                "Could not copy the total length.\n\n{}".format(ex)
            )

    def _on_copy_summary(self, sender, args):
        lines = [
            "Total: {}".format(self._fmt(self.report.total_ft)),
            "Horizontal: {}".format(self._fmt(self.report.horiz_ft)),
            "Vertical: {}".format(self._fmt(self.report.vert_ft)),
            "Routes: {}".format(self.report.route_count),
        ]
        if self.report.design_allowance_pct:
            lines.append("Design total (+{}%): {}".format(
                self.report.design_allowance_pct,
                self._fmt(self.report.design_total_ft),
            ))
        try:
            Clipboard.SetText("\r\n".join(lines))
            self._set_status("Length summary copied to the clipboard.")
        except Exception as ex:
            show_warning(
                "Could not copy the summary.\n\n{}".format(ex)
            )

    def _on_copy_diagnostics(self, sender, args):
        try:
            Clipboard.SetText(export.diagnostics_text(self.report))
            self._set_status("Diagnostics copied to the clipboard.")
        except Exception as ex:
            show_warning(
                "Could not copy the diagnostics.\n\n{}".format(ex)
            )

    def _on_open_project_page(self, sender, args):
        url = (
            "https://github.com/yosifkhalifa66/"
            "Containment-Length-Calculator-Revit-Plugin"
        )
        try:
            from System.Diagnostics import Process, ProcessStartInfo
            start_info = ProcessStartInfo(url)
            start_info.UseShellExecute = True
            Process.Start(start_info)
        except Exception as ex:
            show_warning(
                "Could not open the project page.\n\n{}\n\n{}".format(url, ex)
            )

    def _on_save_report(self, sender, args):
        dialog = SaveFileDialog()
        dialog.Title = "Save containment length report"
        dialog.Filter = "Text files (*.txt)|*.txt|All files (*.*)|*.*"
        dialog.FileName = "Containment Length Report.txt"
        if dialog.ShowDialog() != DialogResult.OK:
            return
        try:
            units.write_text_file(dialog.FileName, self.report_box.Text)
            self._set_status("Report saved to {}".format(dialog.FileName))
        except Exception as ex:
            show_error(
                "Could not save the report.\n\n{}".format(ex)
            )

    def _on_apply_settings(self, sender, args):
        options = self.current_options()
        if self.recalculate is None:
            self.options = options
            self._refresh_all()
            self.settings_status.Text = "Settings updated."
            return

        self.settings_status.Text = "Recalculating..."
        self.settings_status.ForeColor = Color.Gray
        self.UseWaitCursor = True
        try:
            report = self.recalculate(options)
        except Exception as ex:
            self.UseWaitCursor = False
            self.settings_status.Text = "Recalculation failed."
            self.settings_status.ForeColor = self.RED
            show_error(
                "Could not recalculate with the new settings.\n\n{}".format(ex)
            )
            return
        finally:
            self.UseWaitCursor = False

        self.options = options
        self.report = report
        self._refresh_all()
        self.settings_status.Text = "Settings applied; results refreshed."
        self.settings_status.ForeColor = self.GREEN
        if self.save_settings is not None:
            try:
                self.save_settings(options)
            except Exception:
                pass

    def _on_reset_settings(self, sender, args):
        defaults = settings.normalize({})
        self.options.update(defaults)
        self._sync_setting_controls()
        self._resolved_unit_cache = None
        self._refresh_all()
        self.settings_status.Text = (
            "Defaults restored. Click Apply & Recalculate to use them."
        )
        self.settings_status.ForeColor = Color.Gray

    def _on_form_closing(self, sender, args):
        if self.save_settings is None:
            return
        try:
            self.save_settings(self.current_options())
        except Exception:
            pass
