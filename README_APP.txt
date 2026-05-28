# Arena Analytics Viewer — Windows Setup

A small desktop app that reads your WoW **ArenaAnalytics.lua** SavedVariables file
and shows your arena win/loss stats with live filters (partner, season, bracket,
match type, date range). Skirmishes are excluded by default. Click **Refresh**
after playing to pull in new matches — no Excel needed.

---

## What's in this folder
- `arena_app.py` — the app itself
- `arena_core.py` — the decoder that reads the .lua file (the app needs this next to it)
- `build_excel.py` — generates the full interactive Excel dashboard (used by the app's "Export full dashboard" button, or run on its own)
- `Setup_FirstTime.bat` — installs the required packages (run once)
- `Run_Arena_Viewer.bat` — double-click to launch the app
- `Build_EXE.bat` — optional: turns the app into a single .exe so Python isn't needed

---

## First-time setup (about 2 minutes)

1. **Install Python** (if you don't have it): get it from https://www.python.org/downloads/
   On the first install screen, **check the box "Add Python to PATH"**, then click Install.

2. **Install the packages:** double-click **`Setup_FirstTime.bat`**.
   A black window appears, installs three packages, and says "Done." Close it.

That's it. You only do this once.

---

## Using the app

1. Double-click **`Run_Arena_Viewer.bat`**.
2. The app tries to find your `ArenaAnalytics.lua` automatically. If it doesn't,
   click **Browse…** and point it at:
   ```
   World of Warcraft\_classic_\WTF\Account\<ACCOUNT>\<Realm>\<Character>\SavedVariables\ArenaAnalytics.lua
   ```
   (use `_retail_` instead of `_classic_` if you're on retail). It remembers the
   file next time.
3. Set the filters at the top. The summary line and the enemy-comp table update
   instantly. Click any column header to sort.
4. Use the tabs to switch views:
   - **Analysis** — win %, record, and the enemy-comp breakdown.
   - **Raw Data** — every match as a sortable table (date, bracket, map, outcome,
     rating, your spec, partner, both team classes, season). It respects the same
     filters, so what you see matches what you're analyzing. Click a column header
     to sort by it.
5. After you play more arenas, **fully exit WoW** (the game only writes the .lua
   file on logout/reload), then click **Refresh** in the app.

### Buttons
- **Refresh** — re-read the .lua file (after playing more games).
- **Export current view to Excel** — saves just the filtered matches.
- **Export full dashboard** — regenerates the full interactive .xlsx dashboard.

> **Note:** WoW only saves the .lua file when you log out or `/reload`. If new
> games aren't showing, log out of the character first, then hit Refresh.

---

## Optional: make a true double-click .exe

If you'd rather not deal with Python every time, double-click **`Build_EXE.bat`**
once. When it finishes, you'll have:
```
dist\ArenaAnalyticsViewer.exe
```
Copy that .exe anywhere and double-click it to run — no Python required. (You
still need Python installed to *build* the exe, but not to run it.)

---

## Troubleshooting
- **"py is not recognized"** — Python isn't on PATH. Reinstall Python and tick
  "Add Python to PATH", or use `python` instead of `py` in the .bat files.
- **"ArenaAnalyticsDB not found"** — you picked the wrong .lua. It must be the one
  in a `SavedVariables` folder named exactly `ArenaAnalytics.lua`.
- **Numbers look off** — check the **Match Type** filter; it defaults to `rated`.
  Set it to `(All)` to include skirmishes.
