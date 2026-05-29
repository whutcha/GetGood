# GetGood — What We Built

GetGood is a Windows desktop app that reads your World of Warcraft arena match
history and turns it into interactive stats, charts, and AI-powered insights.
It pulls data directly from the ArenaAnalytics addon's save file — no copying,
no spreadsheets required.

---

## Where it started

The project began as a basic script called "ArenaAnalytics Viewer" that could
read the addon file and spit out a win/loss count. The goal from the start was
to make something that actually helps you **get good** — understanding not just
whether you're winning, but why.

---

## What's been built

### The core app
A clean desktop window with filters at the top (partner, season, bracket, date
range) that cascade — every filter is aware of the others, so your options
always reflect real data. All views update instantly as you change filters.

### Analysis tab
Your overall record and win percentage for the filtered period, plus a
breakdown of win rate against every enemy class composition you've faced.
Comps you beat are highlighted green; ones that beat you are red.

Also shows:
- Average rating change per win and per loss
- Your highest and lowest rating in the period

### Raw Data tab
Every individual match as a sortable table — date, bracket, map, outcome,
rating, your spec, your partner, both teams' classes, enemy players, and season.
Click any column header to sort. Reflects whatever filters are active.

### Top Opponents tab
Your most-faced individual players and enemy team compositions, with full
win/loss records. Useful for spotting teams you keep running into.

### Rating Over Time tab
A chart of your arena rating across the filtered matches. Wins plot as green
dots, losses as red. Any match where your rating changed by an unusually large
amount — compared to your typical game — is flagged with an orange star.
Includes a zoom/pan toolbar so you can dig into specific stretches.

### Insights tab
Automatically generated bullet points every time the filters change:

- **Best matchup** — the enemy comp you win against most (minimum 5 games)
- **Toughest matchup** — the comp that gives you the most trouble
- **Most faced** — who you see the most, and your win rate against them
- **Best time to play** — whether you win more in the morning, afternoon, or evening
- **Current streak** — how many wins or losses in a row heading into your last session
- **Best session** — your best single day of arenas
- **Rating trend** — whether your rating is climbing or falling over your last 10 games
- **Biggest threat** — the individual player you've lost to the most
- **Easiest farm** — a player you consistently beat

There's also an **"Analyze with Claude" button** that sends a summary of your
stats to an AI and gets back a narrative breakdown — specific matchup advice,
timing patterns, threats worth watching, and what your rating trend suggests.
Requires a (cheap) Anthropic API key; the call only happens when you click it.

### Excel dashboard
Exports a fully interactive `.xlsx` file with live filters built in using
spreadsheet formulas — no macros, no addons. Includes all the same stats
plus a Top Players and Top Teams sheet showing win/loss records against your
most-faced opponents.

---

## Other things worth knowing

- **Rated matches only.** Skirmishes and wargames are filtered out automatically
  so they never skew your stats.
- **No internet required** (except for the optional Claude analysis button).
  Everything runs locally on your machine.
- **Refresh button** re-reads the addon file after you play more games —
  just log out of WoW first so it saves, then hit Refresh.
- The app remembers your file path between sessions.

---

## What's coming

- **Combat log analysis** — tracking spell-level data during matches (did the
  warlock land fears on the druid? did the rogue get the opener sap or get
  sapped first?) to go beyond win/loss and into *how* matches are being played.
  This requires enabling Advanced Combat Logging in WoW and typing `/combatlog`
  before queuing — the data capture pipeline is designed and ready to build
  once a sample session is recorded.
