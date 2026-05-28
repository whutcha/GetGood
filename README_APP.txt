# GetBetter — Arena Analytics — Windows Setup

A small desktop app that reads your WoW **ArenaAnalytics.lua** SavedVariables file
and shows your arena win/loss stats with live filters (partner, season, bracket,
and date range). Only rated matches are shown — skirmishes and wargames are
excluded. Click **Refresh** after playing to pull in new matches — no Excel needed.

---

## What's in this folder
- `app.py` — the app itself
- `core.py` — the decoder that reads the .lua file (the app needs this next to it)
- `build_excel.py` — generates the full interactive Excel dashboard (used by the app's "Export full dashboard" button, or run on its own)
- `Setup_FirstTime.bat` — installs the required packages (run once)
- `Run_GetBetter.bat` — double-click to launch the app
- `Build_EXE.bat` — optional: turns the app into a single .exe so Python isn't needed

---

## First-time setup (about 2 minutes)

1. **Install Python** (if you don't have it): get it from https://www.python.org/downloads/
   On the first install screen, **check the box "Add Python to PATH"**, then click Install.

2. **Install the packages:** double-click **`Setup_FirstTime.bat`**.
   A black window appears, installs four packages, and says "Done." Close it.

That's it. You only do this once.

---

## Using the app

1. Double-click **`Run_GetBetter.bat`**.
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
   - **Top Opponents** — your most-faced individual players and full enemy teams,
     with win/loss records, also respecting the filters.
   - **Rating Over Time** — a chart of your arena rating across the filtered
     matches. Wins are green, losses red. Matches with an unusually large rating
     swing (z-score > 2 across the filtered set) are highlighted with an orange
     star. Use the toolbar at the bottom to zoom or pan.
   - **Insights** — auto-generated bullet points: best/worst matchup, most-faced
     comp, time-of-day win %, current streak, best session, rating trend, biggest
     threat, and easiest farm. All update when filters change. Paste your Anthropic
     API key and click "Analyze with Claude" for a richer narrative analysis (the
     key is saved locally; the call is never automatic).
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
dist\GetBetter.exe
```
Copy that .exe anywhere and double-click it to run — no Python required. (You
still need Python installed to *build* the exe, but not to run it.)

---

## Troubleshooting
- **"py is not recognized"** — Python isn't on PATH. Reinstall Python and tick
  "Add Python to PATH", or use `python` instead of `py` in the .bat files.
- **"ArenaAnalyticsDB not found"** — you picked the wrong .lua. It must be the one
  in a `SavedVariables` folder named exactly `ArenaAnalytics.lua`.
- **Numbers look lower than in-game** — the app analyzes **rated matches only**
  (skirmishes and wargames are excluded), and the addon is an event-based
  reconstruction, so small differences from WoW's own totals are normal. The Excel
  dashboard *does* have a Match Type filter if you want to include skirmishes there.
