# Containment Length Calculator — Release Notes

## v1.2.0 — Multidisciplinary MEP support

- Calculate combined route totals for conduit, cable tray, pipe, flex pipe, duct, flex duct, fittings, accessories, and fabrication categories available in the active Revit version.
- Include custom-category families when they expose MEP-domain connectors; unrelated custom elements without MEP connectors remain excluded.
- Show per-category element counts in summaries and exported route reports.
- Fix pyRevit settings persistence by using a config section name separate from the extension's `ContainmentLength.extension` section.

## v1.1.1 — Settings persistence and copy behavior

- Save the selected display unit before other settings, so a failure in another setting does not prevent the unit from being persisted.
- Log the specific setting or config-file error if pyRevit cannot save settings.
- The **Copy Total** button now copies the formatted number without its unit suffix.

## v1.1.0 — Route-aware results

**Route-aware release** — the calculator now reports each connected containment run separately and gives you control over what counts as a route.

### New

- **Separate routes** — independent runs are no longer summed into a single grand total; each route gets its own row, totals, and report section.
- **Scope modes** — choose **Selected route + bridging fittings** (default) or **Full connected network** in the Settings tab.
- **Route-aware fitting lengths** — bridging fittings are measured between the ports that actually carry the route; multi-port tees/crosses raise an ambiguity warning instead of silently using the farthest pair.
- **End-fitting toggle** — include or exclude two-port fittings at the ends of the selected run.
- **Fitting and design allowances** — percentage adders for fitting lengths and route/grand totals.
- **Tabbed results window** — Summary, Routes, Elements, Report, Diagnostics, Settings, and About / Help tabs.
- **Diagnostics tab** — every warning and error in one table with its route, element, code, and message; copy the whole block.
- **About / Help tab** — version, usage steps, scope rules, units, and calculation methods in one place.
- **Copy total and copy summary** — one click copies just the total length, or a compact total/horizontal/vertical block, for pasting outside Revit.
- **Elements tab** — per-element length, horizontal/vertical components, source, status, and notes, filterable by route.
- **Text report** — copy the full report or save it as a `.txt` file.
- **Project units and more display units** — display in project units, m, cm, mm, ft, in, ft-in, or yd.
- **Per-element error handling** — a single bad element is recorded with an error status and does not abort the run.

### Fixed

- Correct dark-theme icon filename (`icon.dark.png`); the icon now loads in Revit.
- Results no longer call `pyrevit.forms.alert`, which is unavailable in pyRevit's CPython backend.
- Straight lengths are read from built-in parameters first, so the tool works in non-English Revit installations.
- Unknown direction is now reported as a warning and excluded from the horizontal/vertical breakdown instead of being counted as horizontal.
- Curve length takes priority when the curve and Length parameter disagree.
- Fixed a Revit/IronPython 2.7 startup error caused by `System.Decimal` string constructors; the seven-tab results window now opens normally.
- Fixed empty-report logging when no routes are found (integer `0` no longer breaks float formatting).
- Error dialogs now include the full Python traceback so runtime failures are actionable.
- Installer v1.1.0 now removes stale copied installations before registering or linking, preventing an older version from shadowing the release.

### Notes

- Cable sizing, voltage-drop, short-circuit math, linked models, fabrication parts, XLSX export, and modeless highlighting remain out of scope for v1.1.
- Revit 2020+ and both pyRevit IronPython/CPython engines are supported.
- The calculation engine runs without Revit; use `python run_tests.py`.

### Requirements

- Autodesk Revit 2020 or later
- pyRevit 4.x or later

---

## v1.0.0 — First stable release

A pyRevit extension for Autodesk Revit that calculates the total route length of conduits and cable trays (including fittings) for cable **Voltage Drop (VD)** and **Short Circuit (SC)** calculations.

### Features

- **Total route length** of selected conduits, cable trays, and their fittings
- **Horizontal & vertical breakdown** — essential for accurate VD/SC cable calculations
- **Auto-detects connected fittings** — walks the Revit connector graph so you don't have to manually select every elbow and tee
- **Unit switching** — toggle live between Meters (m), Millimeters (mm), and Feet (ft)
- **Copy to clipboard** — formatted text ready for pasting into calculation sheets
- **Mixed selection support** — conduits, cable trays, and all fitting types in one go
- **Dark theme icon** included for Revit dark UI

### Requirements

- **Autodesk Revit** 2020 or later
- **pyRevit** 4.x or later (must be installed and working)

### Installation

1. Download and extract this release
2. **Double-click `install.bat`** — it auto-detects your pyRevit extensions directory
3. **Restart Revit** — a **"Containment"** tab appears in the ribbon
4. Select conduits/trays → click **"Calculate Length"**

### How It Works

| Step | Action |
|---|---|
| 1 | Select conduits, cable trays, and/or fittings in your Revit model |
| 2 | Click **Calculate Length** in the **Containment** ribbon tab |
| 3 | Plugin auto-discovers connected fittings between selected runs |
| 4 | View results: total, horizontal, vertical lengths + per-type breakdown |
| 5 | Switch units or copy results to clipboard |

### Technical Details

#### Length Calculation Methods (priority order)

1. **Location Curve** — reads the geometric curve directly for straight runs
2. **Length Parameter** — falls back to Revit's built-in `Length` parameter
3. **Connector Distance** — calculates distance between connector origins for fittings

#### Direction Decomposition

- **Horizontal** = √(dx² + dy²) — component in the XY plane
- **Vertical** = |dz| — component along the Z axis

---

**Full source code and documentation included. MIT Licensed.**
