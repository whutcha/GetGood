# CLAUDE.md — GetBetter

GetBetter (formerly "Arena Analytics Viewer") is a Windows desktop app that reads a
World of Warcraft **ArenaAnalytics** addon SavedVariables file (`ArenaAnalytics.lua`)
and shows the player's arena win/loss analytics with interactive, cascading filters.
It also generates an interactive Excel dashboard from the same data.

> "GetBetter" is the project's name. "ArenaAnalytics" is the external WoW addon and
> its data file — that name isn't ours, so don't rename references to it.

## Files
- `core.py` — the parser and **single source of decode truth**. `load_matches(lua_path)`
  runs the `.lua` through `lupa`, decodes the addon's compact negative-integer key
  encoding via the lookup tables defined here, and returns a pandas DataFrame with one
  row per match. Both the app and the Excel builder import from it.
- `app.py` — the tkinter GUI (the main deliverable). Three tabs (Analysis, Raw Data,
  Top Opponents) driven by one shared filter set.
- `build_excel.py` — standalone Excel dashboard generator (openpyxl + live SUMPRODUCT
  formulas). Run directly, or via the app's "Export full dashboard" button.
- `Run_GetBetter.bat` (launch), `Setup_FirstTime.bat` (one-time install),
  `Build_EXE.bat` (optional PyInstaller build), `README_APP.txt` (end-user docs).

## Running it
- First time: run `Setup_FirstTime.bat` (installs `lupa pandas openpyxl`).
- Launch: `Run_GetBetter.bat`, or `python app.py`.
- Standalone exe: `Build_EXE.bat` → `dist\GetBetter.exe`.
- Dependencies: `lupa`, `pandas`, `openpyxl` (+ `pyinstaller` only to build the exe).

## Invariants — preserve these
- **Rated matches only (in the app).** `app.py` drops skirmishes/wargames at load, so
  they never enter analysis and their players never appear in dropdowns. (The Excel
  builder keeps a Match Type filter that *defaults* to rated.)
- **`core.py` is the only place that decodes the `.lua`.** The app and Excel builder
  both import from it — don't duplicate decode logic.
- **Filters are shared and cascading** across all app tabs: each dropdown's options
  reflect the other active filters (`_apply_filters(exclude=...)` +
  `refresh_filter_options()`), guarded against reentrancy by `self._updating`.
- **Windowless launch** via `pythonw`; startup crashes are written to
  `getbetter_error.log` and shown in a dialog (there's no console to print to).
- **Colors:** win rows green `#E2EFDA`, loss rows red `#FCE4E4`; win% >= 50 gets the
  "good" (green) tint in summary tables.
- **Opponent names include realm** (`Name-Realm`) so cross-realm players don't merge.

## Data caveat
The addon is an event-based reconstruction and can slightly under-count or misattribute
games. The in-game default UI is the source of truth for aggregate totals — small
discrepancies vs. the app are expected.

## Known limitations
- The Excel `Top Players` / `Top Teams` sheets are capped to the top 40 most-faced
  opponents (by rated games) for performance. Each row's W/L/Win% recalcs live with the
  filter cells, but *membership* of the list is fixed by overall rated frequency — an
  opponent who is only "top" within a narrow filter may not appear.
- The Excel parity formulas were validated structurally (the generator runs and emits
  well-formed formulas referencing the right ranges) but have not been recalculated in
  Excel itself — sanity-check the numbers after generating a dashboard.
