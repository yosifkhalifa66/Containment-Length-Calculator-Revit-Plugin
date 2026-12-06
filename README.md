# Containment Length Calculator Plugin

A **pyRevit** extension for Autodesk Revit that calculates combined route lengths across standard MEP systems — conduits, cable trays, pipes, ducts, flex runs, and fittings — for multidisciplinary takeoffs and cable **Voltage Drop (VD)** / **Short Circuit (SC)** calculations. Connected custom MEP families are included when they expose MEP-domain connectors.

![Revit Add-In](https://img.shields.io/badge/Revit-Add--In-blue)
![pyRevit](https://img.shields.io/badge/pyRevit-Extension-green)
![License](https://img.shields.io/badge/License-MIT-yellow)
![Version](https://img.shields.io/badge/Version-1.2.0-brightgreen)

---

## Features

- **Route-aware results** — disconnected runs are reported as separate routes instead of one grand total
- **Selected route or full network** — count only the selection plus bridging fittings, or follow every connected branch
- **Horizontal & vertical breakdown** — essential for accurate VD/SC calculations
- **Route-aware fittings** — bridge fittings use the pair of ports that actually carries the route; tees and crosses raise an ambiguity warning
- **Multidisciplinary MEP support** — conduit, cable tray, pipe, flex pipe, duct, flex duct, fittings, accessories, and fabrication categories where available
- **Connected custom MEP families** — custom-category families are included only when they expose MEP-domain connectors
- **Combined totals with category breakdowns** — overall route lengths include mixed MEP selections, with per-category counts in results and reports
- **End-fitting option** — optionally include two-port fittings at the ends of the selected run
- **Fitting and design allowances** — apply a percentage to fitting lengths and/or route totals
- **Project units, meters, centimeters, millimeters, feet, inches, feet-and-inches, or yards**
- **Tabbed results window** — Summary, Routes, Elements, Report, Diagnostics, Settings, and About / Help
- **Per-element diagnostics** — one bad element no longer aborts the whole calculation
- **Copy total or summary** — one click copies just the total length or a compact total/H/V block for pasting into a spreadsheet
- **Text report** — copy to the clipboard or save as a `.txt` file
- **Dark theme icon** included for the Revit dark UI

## How It Works

1. **Select** supported MEP elements and/or fittings in your Revit model
2. **Click** the **Calculate Length** button in the **Containment** ribbon tab
3. The plugin builds a connector graph, finds route fittings, and splits the selection into connected routes
4. **Review** the tabs:
   - **Summary** — grand totals, contents, status, and warnings; copy just the total or a compact summary
   - **Routes** — one row per connected route; double-click a route to filter the Elements tab
   - **Elements** — every processed element with length, direction components, source, and status
   - **Report** — plain-text report for copying or saving
   - **Diagnostics** — every warning and error with its route, element, and code
   - **Settings** — scope, end fittings, allowances, and decimal precision
   - **About / Help** — version, usage, scope rules, units, and calculation methods

### Route scope

| Mode | What is counted |
|---|---|
| **Selected route + bridging fittings** (default) | The selected elements plus fittings that connect at least two selected-route elements. Two-port end fittings are included when enabled. Branches through a tee or cross are excluded. |
| **Full connected network** | Everything reachable from the selection through containment fittings, including unselected branches. |

Route labels are numbered in ascending element-id order so repeated runs produce stable reports.

### Fitting behavior

- A fitting connected to exactly two route elements is treated as a **bridge** and measured between those two connecting ports.
- A two-port fitting at the end of a selected run is measured from its route port to its other port when **Include end fittings** is enabled.
- A fitting selected on its own, with no route connections, falls back to its farthest connector pair and raises a warning.
- A fitting connected to three or more route elements is **ambiguous** in selected-route mode; the farthest pair is used and a warning is raised.
- Zero-length and missing-geometry fittings are reported as warnings instead of silently contributing zero.

## Installation

### Quick Install (Recommended)

1. **Download or clone** this repository
2. **Run `install.bat`** (double-click it)
3. The installer will:
   - Remove any stale copied installation of the extension
   - Find your pyRevit extensions directory automatically
   - Register the folder with pyRevit or create a link to the extension
4. **Restart Revit** or use **pyRevit → Reload** — the **Containment** tab will appear in the ribbon

### Manual Install

If the installer can't find pyRevit automatically:

1. Open **pyRevit Settings** in Revit → Custom Extension Directories
2. Add the path to this plugin's root folder (the folder containing `ContainmentLength.extension`)
3. **Reload pyRevit** or restart Revit

### Uninstall

Run `uninstall.bat` or manually delete `ContainmentLength.extension` from your pyRevit extensions directory.

## Requirements

- **Autodesk Revit** 2020 or later
- **pyRevit** 4.x or later (tested with pyRevit 6.5.5 and Revit 2027)
- No additional Python packages

## Project Structure

```
Containment Length Calculator Plugin/
├── install.bat                        # One-click installer
├── uninstall.bat                      # Uninstaller
├── Releases/                          # Distributable release ZIP + checksum
├── README.md                          # This file
├── RELEASE_NOTES.md                   # Version history
├── create_icon.py                     # Icon generator script
├── run_tests.py                       # Pure-Python test runner
├── tests/                             # Engine tests (no Revit required)
└── ContainmentLength.extension/       # pyRevit extension
    ├── extension.json                 # Extension metadata
    ├── lib/containment/               # Reusable calculation package
    │   ├── models.py                  # Plain result/report models
    │   ├── units.py                   # Conversion and formatting
    │   ├── graph.py                   # Connector graph and route logic
    │   ├── calculator.py              # Route-aware aggregation
    │   ├── revit_adapter.py           # Revit API extraction
    │   ├── export.py                  # Plain-text reports
    │   ├── settings.py                # Persisted options
    │   ├── ui.py                      # Tabbed WinForms window
    │   └── ui_helpers.py              # Engine-safe message boxes
    └── Containment.tab/              # Ribbon tab
        └── Length Tools.panel/       # Ribbon panel
            └── Calculate Length.pushbutton/
                ├── bundle.yaml       # Button configuration
                ├── script.py         # Thin pyRevit entry point
                ├── icon.png          # Light theme icon
                └── icon.dark.png     # Dark theme icon
```

## Technical Details

### Length Calculation Methods

1. **Location curve** — straight and flexible MEP curves read their geometry directly
2. **Built-in length parameters** — `CURVE_ELEM_LENGTH` and related built-in parameters, independent of UI language; a localized `Length` lookup is only a last resort
3. **Connector distance** — fittings use the connector pair that carries the route

The curve length is used when both a curve and a Length parameter exist and they disagree; the difference is noted in the element status.

### Direction Decomposition

- **Horizontal** = √(dx² + dy²) — component in the XY plane
- **Vertical** = |dz| — component along the Z axis
- If direction cannot be determined, the element is still counted in the total, excluded from the H/V breakdown, and flagged with a warning (the old behavior silently counted it as horizontal)

### Units

Lengths are stored in Revit's internal feet. Display conversion supports meters, centimeters, millimeters, feet, inches, feet-and-inches, and yards. **Project units** reads the length unit from the active Revit project.

### Error handling

Each element is calculated independently. A failed element is recorded with an error status and a warning instead of aborting the run. Extraction failures are logged to the pyRevit log and included in the results.

## Running the tests

The calculation engine has no Revit dependency:

```bat
python run_tests.py
```

Tests cover unit conversion, route grouping, fitting pair selection, scope modes, allowances, warnings, settings, and report formatting.

## License

MIT License — see [LICENSE](LICENSE) for details.
