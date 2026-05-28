"""
GetBetter — a live desktop app for WoW ArenaAnalytics logs.

Point it at your ArenaAnalytics.lua SavedVariables file. Use the filters to slice
your matches; everything updates instantly. Click Refresh after playing more
arenas to re-read the file. No Excel required.

Run:   python app.py
Build a Windows .exe:  see README_APP.txt
"""
import os, sys, json, datetime, traceback
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# core.py must sit next to this file
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from core import load_matches

CONFIG = os.path.join(os.path.expanduser("~"), ".getbetter.json")
WL = ("Win", "Loss")


def default_lua_guess():
    """Try to locate a WoW SavedVariables ArenaAnalytics.lua automatically."""
    candidates = []
    for base in [r"C:\Program Files (x86)\World of Warcraft",
                 r"C:\Program Files\World of Warcraft",
                 os.path.expanduser("~")]:
        for flavor in ["_retail_", "_classic_", "_classic_era_", "_classic_ptr_"]:
            wtf = os.path.join(base, flavor, "WTF", "Account")
            if os.path.isdir(wtf):
                for root, _, files in os.walk(wtf):
                    if "ArenaAnalytics.lua" in files and "SavedVariables" in root:
                        candidates.append(os.path.join(root, "ArenaAnalytics.lua"))
    return candidates[0] if candidates else ""


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GetBetter — Arena Analytics")
        self.geometry("1060x680")
        self.minsize(900, 560)
        self.df = None
        self.lua_path = self._load_cfg()
        self._build_ui()
        if self.lua_path and os.path.exists(self.lua_path):
            self.reload()
        else:
            guess = default_lua_guess()
            if guess:
                self.lua_path = guess
                self.path_var.set(guess)
                self.reload()

    # ---------- config ----------
    def _load_cfg(self):
        try:
            with open(CONFIG) as f:
                return json.load(f).get("lua_path", "")
        except Exception:
            return ""

    def _load_api_key(self):
        try:
            with open(CONFIG) as f:
                return json.load(f).get("api_key", "")
        except Exception:
            return ""

    def _patch_cfg(self, **updates):
        """Read-modify-write the config so callers only set their own keys."""
        try:
            try:
                with open(CONFIG) as f:
                    cfg = json.load(f)
            except Exception:
                cfg = {}
            cfg.update(updates)
            with open(CONFIG, "w") as f:
                json.dump(cfg, f)
        except Exception:
            pass

    def _save_cfg(self):
        self._patch_cfg(lua_path=self.lua_path)

    # ---------- UI ----------
    def _build_ui(self):
        # Make the notebook tabs larger and more prominent (keeps native theme)
        style = ttk.Style(self)
        style.configure("Big.TNotebook.Tab",
                        font=("Segoe UI", 13, "bold"),
                        padding=[28, 12])
        # Color the selected tab where the active theme allows it (harmless if ignored)
        try:
            style.map("Big.TNotebook.Tab",
                      foreground=[("selected", "#1F3864")],
                      expand=[("selected", [1, 1, 1, 0])])
        except Exception:
            pass

        top = ttk.Frame(self, padding=8); top.pack(fill="x")
        ttk.Label(top, text="Data file:").pack(side="left")
        self.path_var = tk.StringVar(value=self.lua_path)
        ttk.Entry(top, textvariable=self.path_var, width=70).pack(side="left", padx=4)
        ttk.Button(top, text="Browse…", command=self.browse).pack(side="left")
        ttk.Button(top, text="Refresh", command=self.reload).pack(side="left", padx=4)

        f = ttk.LabelFrame(self, text="Filters", padding=8); f.pack(fill="x", padx=8)
        self.vars = {}
        def add_combo(col, label, values, default, width=16):
            ttk.Label(f, text=label).grid(row=0, column=col*2, sticky="e", padx=(8,2), pady=4)
            v = tk.StringVar(value=default)
            cb = ttk.Combobox(f, textvariable=v, values=values, width=width, state="readonly")
            cb.grid(row=0, column=col*2+1, sticky="w")
            cb.bind("<<ComboboxSelected>>", lambda e: self.recompute())
            self.vars[label] = v
            return cb

        self.cb_partner = add_combo(0, "Partner", ["(All)"], "(All)", 20)
        self.cb_season = add_combo(1, "Season", ["(All)"], "(All)", 8)
        self.cb_bracket = add_combo(2, "Bracket", ["(All)","2v2","3v3","5v5","shuffle"], "(All)", 8)
        ttk.Label(f, text="(Rated matches only)", foreground="#666666").grid(
            row=0, column=6, columnspan=2, sticky="w", padx=8)

        # date range
        ttk.Label(f, text="Start (YYYY-MM-DD)").grid(row=1, column=0, sticky="e", padx=(8,2), pady=4)
        self.start_var = tk.StringVar()
        e1 = ttk.Entry(f, textvariable=self.start_var, width=14); e1.grid(row=1, column=1, sticky="w")
        ttk.Label(f, text="End (YYYY-MM-DD)").grid(row=1, column=2, sticky="e", padx=(8,2))
        self.end_var = tk.StringVar()
        e2 = ttk.Entry(f, textvariable=self.end_var, width=14); e2.grid(row=1, column=3, sticky="w")
        e1.bind("<Return>", lambda e: self.recompute()); e2.bind("<Return>", lambda e: self.recompute())
        ttk.Button(f, text="Apply dates", command=self.recompute).grid(row=1, column=5, padx=6)
        ttk.Button(f, text="Reset filters", command=self.reset_filters).grid(row=1, column=6)

        # ===== Tabs: Analysis + Raw Data (share the filters above) =====
        self.nb = ttk.Notebook(self, style="Big.TNotebook")
        self.nb.pack(fill="both", expand=True, padx=8, pady=4)

        # ---- Tab 1: Analysis ----
        tab_an = ttk.Frame(self.nb)
        self.nb.add(tab_an, text="Analysis")

        self.summary = tk.StringVar(value="Load a file to begin.")
        ttk.Label(tab_an, textvariable=self.summary, font=("Segoe UI", 13, "bold"),
                  padding=(8, 6, 8, 0)).pack(fill="x")
        self.stats = tk.StringVar(value="")
        ttk.Label(tab_an, textvariable=self.stats, font=("Segoe UI", 11),
                  foreground="#333333", padding=(8, 0, 8, 6)).pack(fill="x")

        mid = ttk.LabelFrame(tab_an, text="Win % by enemy class composition", padding=4)
        mid.pack(fill="both", expand=True, padx=4, pady=4)
        cols = ("comp","games","wins","losses","winpct")
        self.tree = ttk.Treeview(mid, columns=cols, show="headings", height=16)
        heads = [("comp","Enemy Comp (classes)",320),("games","Games",70),
                 ("wins","Wins",70),("losses","Losses",70),("winpct","Win %",80)]
        for key,txt,w in heads:
            self.tree.heading(key, text=txt, command=lambda k=key: self.sort_by(k))
            self.tree.column(key, width=w, anchor=("w" if key=="comp" else "center"))
        vs = ttk.Scrollbar(mid, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vs.set)
        self.tree.pack(side="left", fill="both", expand=True); vs.pack(side="right", fill="y")
        self.tree.tag_configure("good", background="#E2EFDA")
        self.tree.tag_configure("bad", background="#FCE4E4")

        # ---- Tab 2: Raw Data ----
        tab_raw = ttk.Frame(self.nb)
        self.nb.add(tab_raw, text="Raw Data")
        self.raw_count = tk.StringVar(value="")
        ttk.Label(tab_raw, textvariable=self.raw_count, padding=(8,4)).pack(fill="x")
        rawf = ttk.Frame(tab_raw); rawf.pack(fill="both", expand=True, padx=4, pady=4)
        self.raw_cols = ["Date","Bracket","Map","Outcome","MyRating","RatingChange",
                         "MySpec","Partners","MyTeamClasses","EnemyClasses","EnemyPlayers","Season"]
        self.raw_widths = {"Date":140,"Bracket":55,"Map":150,"Outcome":60,"MyRating":70,
                           "RatingChange":90,"MySpec":150,"Partners":170,
                           "MyTeamClasses":160,"EnemyClasses":160,"EnemyPlayers":220,"Season":55}
        self.raw_tree = ttk.Treeview(rawf, columns=self.raw_cols, show="headings")
        for c in self.raw_cols:
            self.raw_tree.heading(c, text=c, command=lambda k=c: self.sort_raw(k))
            anchor = "w" if c in ("Map","MySpec","Partners","MyTeamClasses","EnemyClasses","EnemyPlayers") else "center"
            self.raw_tree.column(c, width=self.raw_widths.get(c,90), anchor=anchor)
        rvs = ttk.Scrollbar(rawf, orient="vertical", command=self.raw_tree.yview)
        rhs = ttk.Scrollbar(rawf, orient="horizontal", command=self.raw_tree.xview)
        self.raw_tree.configure(yscrollcommand=rvs.set, xscrollcommand=rhs.set)
        self.raw_tree.grid(row=0, column=0, sticky="nsew")
        rvs.grid(row=0, column=1, sticky="ns"); rhs.grid(row=1, column=0, sticky="ew")
        rawf.rowconfigure(0, weight=1); rawf.columnconfigure(0, weight=1)
        self.raw_tree.tag_configure("good", background="#E2EFDA")
        self.raw_tree.tag_configure("bad", background="#FCE4E4")
        self._raw_sort = {}

        # ---- Tab 3: Top Opponents ----
        tab_top = ttk.Frame(self.nb)
        self.nb.add(tab_top, text="Top Opponents")
        ttk.Label(tab_top, text="Top 5 opponents in the filtered range. "
                  "Left: individual players. Right: full enemy teams.",
                  padding=(8,6)).pack(fill="x")
        cont = ttk.Frame(tab_top); cont.pack(fill="both", expand=True, padx=4)
        cont.columnconfigure(0, weight=1); cont.columnconfigure(1, weight=1)

        self.top_trees = {}  # (group, metric) -> Treeview
        def make_block(parent, col, group_title, group_key):
            outer = ttk.LabelFrame(parent, text=group_title, padding=4)
            outer.grid(row=0, column=col, sticky="nsew", padx=4, pady=4)
            for metric, mtitle in [("faced","Most Faced"),
                                   ("wins","Most Wins"),
                                   ("losses","Most Losses")]:
                lf = ttk.LabelFrame(outer, text=mtitle, padding=2)
                lf.pack(fill="x", pady=3)
                cols = ("name","comp","faced","w","l","pct")
                tv = ttk.Treeview(lf, columns=cols, show="headings", height=5)
                for key,txt,wd in [("name","Opponent",185),("comp","Class / Comp",175),
                                   ("faced","Faced",50),("w","W",36),("l","L",36),("pct","Win%",50)]:
                    tv.heading(key, text=txt)
                    tv.column(key, width=wd, anchor=("w" if key in ("name","comp") else "center"))
                tv.pack(fill="x")
                tv.tag_configure("good", background="#E2EFDA")
                tv.tag_configure("bad", background="#FCE4E4")
                self.top_trees[(group_key, metric)] = tv
        make_block(cont, 0, "Individual Players", "players")
        make_block(cont, 1, "Enemy Teams", "teams")

        # ---- Tab 4: Rating Over Time ----
        self._build_rating_tab()

        # ---- Tab 5: Insights ----
        self._build_insights_tab()

        bottom = ttk.Frame(self, padding=8); bottom.pack(fill="x")
        ttk.Button(bottom, text="Export current view to Excel…", command=self.export).pack(side="left")
        ttk.Button(bottom, text="Export full dashboard (.xlsx)…", command=self.export_dashboard).pack(side="left", padx=6)
        self._sort_state = {}

    # ---------- data ----------
    def browse(self):
        p = filedialog.askopenfilename(title="Select ArenaAnalytics.lua",
                                       filetypes=[("Lua SavedVariables","*.lua"),("All files","*.*")])
        if p:
            self.path_var.set(p); self.reload()

    def reload(self):
        path = self.path_var.get().strip()
        if not path or not os.path.exists(path):
            messagebox.showwarning("File not found", "Pick your ArenaAnalytics.lua file.")
            return
        try:
            full = load_matches(path)
            # Rated matches only: skirmishes/wargames are dropped here so they
            # never enter analysis, and their players never reach the dropdown.
            self.df = full[full["MatchType"] == "rated"].reset_index(drop=True)
        except Exception as e:
            messagebox.showerror("Parse error", f"{e}\n\n{traceback.format_exc()}")
            return
        self.lua_path = path; self._save_cfg()
        # populate partner + season dropdowns
        partners = sorted(set(p for s in self.df["Partners"] for p in str(s).split(", ") if p))
        self.cb_partner["values"] = ["(All)"] + partners
        seasons = ["(All)"] + [str(s) for s in sorted(self.df["Season"].dropna().unique())]
        self.cb_season["values"] = seasons
        if self.df["Date"].notna().any():
            self.start_var.set(self.df["Date"].min().strftime("%Y-%m-%d"))
            self.end_var.set(self.df["Date"].max().strftime("%Y-%m-%d"))
        self.recompute()

    def reset_filters(self):
        self.vars["Partner"].set("(All)"); self.vars["Season"].set("(All)")
        self.vars["Bracket"].set("(All)")
        if self.df is not None and self.df["Date"].notna().any():
            self.start_var.set(self.df["Date"].min().strftime("%Y-%m-%d"))
            self.end_var.set(self.df["Date"].max().strftime("%Y-%m-%d"))
        self.recompute()

    def _apply_filters(self, df, exclude=None):
        """Apply all active filters to df, optionally skipping one ('Partner',
        'Season', 'Bracket', or 'Date'). Used both for results and for computing
        what options each dropdown should offer given the others."""
        if df is None: return None
        m = df
        if exclude != "Partner":
            p = self.vars["Partner"].get()
            if p != "(All)": m = m[m["Partners"].str.contains(rf"\b{p}\b", regex=True, na=False)]
        if exclude != "Season":
            s = self.vars["Season"].get()
            if s != "(All)": m = m[m["Season"] == int(s)]
        if exclude != "Bracket":
            b = self.vars["Bracket"].get()
            if b != "(All)": m = m[m["Bracket"] == b]
        if exclude != "Date":
            try:
                sd = datetime.datetime.strptime(self.start_var.get().strip(), "%Y-%m-%d")
                m = m[m["Date"] >= sd]
            except Exception: pass
            try:
                ed = datetime.datetime.strptime(self.end_var.get().strip(), "%Y-%m-%d") + datetime.timedelta(days=1)
                m = m[m["Date"] < ed]
            except Exception: pass
        return m

    def filtered(self):
        return self._apply_filters(self.df)

    def refresh_filter_options(self):
        """Make each dropdown aware of the others: its choices reflect the data
        left after applying every OTHER active filter. A selection that is no
        longer valid is reset to (All)."""
        if self.df is None: return
        self._updating = True
        try:
            # Partner options given season+bracket+date
            sub = self._apply_filters(self.df, exclude="Partner")
            partners = sorted(set(pp for s in sub["Partners"] for pp in str(s).split(", ") if pp))
            self.cb_partner["values"] = ["(All)"] + partners
            if self.vars["Partner"].get() not in (["(All)"] + partners):
                self.vars["Partner"].set("(All)")

            # Season options given partner+bracket+date
            sub = self._apply_filters(self.df, exclude="Season")
            seasons = [str(s) for s in sorted(sub["Season"].dropna().unique())]
            self.cb_season["values"] = ["(All)"] + seasons
            if self.vars["Season"].get() not in (["(All)"] + seasons):
                self.vars["Season"].set("(All)")

            # Bracket options given partner+season+date
            sub = self._apply_filters(self.df, exclude="Bracket")
            order = ["2v2","3v3","5v5","shuffle"]
            brackets = [b for b in order if b in set(sub["Bracket"].dropna())]
            self.cb_bracket["values"] = ["(All)"] + brackets
            if self.vars["Bracket"].get() not in (["(All)"] + brackets):
                self.vars["Bracket"].set("(All)")
        finally:
            self._updating = False

    def recompute(self):
        if getattr(self, "_updating", False):
            return
        self.refresh_filter_options()
        m = self.filtered()
        if m is None: return
        wl = m[m["Outcome"].isin(WL)]
        w = int((wl["Outcome"] == "Win").sum()); l = int((wl["Outcome"] == "Loss").sum())
        d = int((m["Outcome"] == "Draw").sum())
        pct = (w / (w + l) * 100) if (w + l) else 0
        avg = wl["RatingChange"].dropna().mean() if len(wl) else 0
        avg = 0 if avg != avg else avg  # nan guard
        self.summary.set(f"{w}W  {l}L  {d}D    Win {pct:.1f}%    "
                         f"({w+l+d} games, avg rating change {avg:+.1f})")

        # win/loss-specific rating change and rating range
        win_deltas = wl[wl["Outcome"] == "Win"]["RatingChange"].dropna()
        loss_deltas = wl[wl["Outcome"] == "Loss"]["RatingChange"].dropna()
        avg_win = win_deltas.mean() if len(win_deltas) else None
        avg_loss = loss_deltas.mean() if len(loss_deltas) else None
        ratings = m["MyRating"].dropna()
        rmax = int(ratings.max()) if len(ratings) else None
        rmin = int(ratings.min()) if len(ratings) else None
        def f(x, sign=False):
            if x is None or (isinstance(x, float) and x != x): return "—"
            return f"{x:+.1f}" if sign else f"{x}"
        self.stats.set(
            f"Avg win:  {f(avg_win, True)}      "
            f"Avg loss:  {f(avg_loss, True)}      "
            f"Max rating:  {f(rmax)}      "
            f"Min rating:  {f(rmin)}")
        # enemy comp breakdown
        self.tree.delete(*self.tree.get_children())
        rows = []
        for comp, g in wl.groupby("EnemyClasses"):
            ww = int((g["Outcome"] == "Win").sum()); ll = int((g["Outcome"] == "Loss").sum())
            tot = ww + ll
            if tot == 0: continue
            rows.append((comp, tot, ww, ll, ww / tot * 100))
        rows.sort(key=lambda r: -r[1])
        for comp, tot, ww, ll, wp in rows:
            tag = "good" if wp >= 50 else "bad"
            self.tree.insert("", "end", values=(comp, tot, ww, ll, f"{wp:.1f}%"), tags=(tag,))
        self._rows_cache = rows
        self._populate_raw(m)
        self._populate_top(m)
        self._populate_rating_chart(m)
        self._populate_insights(m)

    def _populate_top(self, m):
        from collections import Counter
        wl = m[m["Outcome"].isin(WL)]

        # Lookups: player -> their spec; team key -> class comp
        player_spec = {}
        team_comp = {}
        for _, r in wl.iterrows():
            sp = r.get("EnemyPlayerSpecs", "")
            for pair in str(sp).split(", "):
                if "|" in pair:
                    nm, spec = pair.split("|", 1)
                    nm = nm.strip()
                    if nm and nm not in player_spec:
                        player_spec[nm] = spec.strip()
            tk = r.get("EnemyTeamKey", "")
            if tk and tk not in team_comp:
                team_comp[tk] = r.get("EnemyClasses", "")

        def aggregate(explode_col):
            faced, wins, losses = Counter(), Counter(), Counter()
            for _, r in wl.iterrows():
                val = r.get(explode_col, "")
                if not val: continue
                if explode_col == "EnemyPlayers":
                    items = [x.strip() for x in str(val).split(",") if x.strip()]
                else:
                    items = [str(val)]
                outcome = r["Outcome"]
                for it in items:
                    faced[it] += 1
                    if outcome == "Win": wins[it] += 1
                    elif outcome == "Loss": losses[it] += 1
            return faced, wins, losses

        def comp_for(group_key, name):
            return player_spec.get(name, "") if group_key == "players" else team_comp.get(name, "")

        def fill(group_key, faced, wins, losses):
            def rows_for(counter):
                out = []
                for name, _ in counter.most_common(5):
                    f = faced[name]; w = wins[name]; l = losses[name]
                    pct = (w / (w + l) * 100) if (w + l) else 0
                    out.append((name, comp_for(group_key, name), f, w, l, pct))
                return out
            for metric, counter in [("faced", faced), ("wins", wins), ("losses", losses)]:
                tv = self.top_trees[(group_key, metric)]
                tv.delete(*tv.get_children())
                for name, comp, f, w, l, pct in rows_for(counter):
                    tag = "good" if pct >= 50 else "bad"
                    tv.insert("", "end", values=(name, comp, f, w, l, f"{pct:.0f}%"), tags=(tag,))

        pf, pw, pl = aggregate("EnemyPlayers")
        fill("players", pf, pw, pl)
        tf, tw, tl = aggregate("EnemyTeamKey")
        fill("teams", tf, tw, tl)

    # ---------- insights tab ----------
    def _build_insights_tab(self):
        tab_ins = ttk.Frame(self.nb)
        self.nb.add(tab_ins, text="Insights")

        lf = ttk.LabelFrame(tab_ins, text="Quick Insights  (updates with filters)", padding=8)
        lf.pack(fill="x", padx=6, pady=(6, 3))
        self._insights_text = tk.Text(
            lf, height=11, wrap="word", state="disabled",
            font=("Segoe UI", 10), relief="flat",
            background=self.cget("background"), cursor="arrow")
        self._insights_text.pack(fill="x")
        self._insights_text.tag_configure("bullet", lmargin2=14)
        self._insights_text.tag_configure("label",
            font=("Segoe UI", 10, "bold"), foreground="#1F3864")

        api_row = ttk.Frame(tab_ins, padding=(6, 4))
        api_row.pack(fill="x")
        ttk.Label(api_row, text="Anthropic API key:").pack(side="left")
        self._api_key_var = tk.StringVar(value=self._load_api_key())
        self._api_entry = ttk.Entry(api_row, textvariable=self._api_key_var,
                                    width=52, show="*")
        self._api_entry.pack(side="left", padx=4)
        self._show_key_var = tk.BooleanVar(value=False)
        def toggle_show():
            self._api_entry.config(show="" if self._show_key_var.get() else "*")
        ttk.Checkbutton(api_row, text="Show", variable=self._show_key_var,
                        command=toggle_show).pack(side="left")
        self._claude_btn = ttk.Button(api_row, text="Analyze with Claude ▶",
                                      command=self._analyze_with_claude)
        self._claude_btn.pack(side="left", padx=(8, 0))

        cf = ttk.LabelFrame(tab_ins, text="Claude's Analysis", padding=8)
        cf.pack(fill="both", expand=True, padx=6, pady=(3, 6))
        self._claude_text = tk.Text(
            cf, wrap="word", state="disabled",
            font=("Segoe UI", 10), relief="flat",
            background=self.cget("background"), cursor="arrow")
        cscroll = ttk.Scrollbar(cf, orient="vertical", command=self._claude_text.yview)
        self._claude_text.configure(yscrollcommand=cscroll.set)
        self._claude_text.pack(side="left", fill="both", expand=True)
        cscroll.pack(side="right", fill="y")

    def _populate_insights(self, m):
        if not hasattr(self, "_insights_text"):
            return
        lines = self._compute_local_insights(m)
        w = self._insights_text
        w.config(state="normal")
        w.delete("1.0", "end")
        for line in lines:
            if ": " in line:
                label, rest = line.split(": ", 1)
                w.insert("end", f"  •  {label}:  ", ("bullet", "label"))
                w.insert("end", rest + "\n", "bullet")
            else:
                w.insert("end", f"  •  {line}\n", "bullet")
        w.config(state="disabled")

    def _compute_local_insights(self, m):
        lines = []
        wl = m[m["Outcome"].isin(("Win", "Loss"))].copy()
        if len(wl) == 0:
            return ["No rated win/loss data in the current filter."]

        # 1+2. Best / worst matchup (≥5 games)
        ca = (wl.groupby("EnemyClasses")
                .agg(games=("Outcome", "count"),
                     wins=("Outcome", lambda x: (x == "Win").sum())))
        ca["losses"] = ca["games"] - ca["wins"]
        ca["pct"] = ca["wins"] / ca["games"] * 100
        qual = ca[ca["games"] >= 5]
        if len(qual) >= 1:
            bi = qual["pct"].idxmax(); b = qual.loc[bi]
            lines.append(f"Best matchup: {bi} — "
                         f"{int(b['wins'])}W {int(b['losses'])}L ({b['pct']:.0f}%)")
        if len(qual) >= 2:
            wi = qual["pct"].idxmin(); ww = qual.loc[wi]
            lines.append(f"Toughest matchup: {wi} — "
                         f"{int(ww['wins'])}W {int(ww['losses'])}L ({ww['pct']:.0f}%)")

        # 3. Most faced
        if len(ca) >= 1:
            ti = ca["games"].idxmax(); tr = ca.loc[ti]
            lines.append(f"Most faced: {ti} — "
                         f"{int(tr['games'])} games ({tr['pct']:.0f}% win rate)")

        # 4. Time of day (≥5 games per bucket to be meaningful)
        dated = wl[wl["Date"].notna()].copy()
        if len(dated) >= 10:
            def bucket(h):
                if 6 <= h < 12: return "Morning (6 am–noon)"
                if 12 <= h < 18: return "Afternoon (noon–6 pm)"
                if 18 <= h < 24: return "Evening (6–midnight)"
                return "Late night (midnight–6 am)"
            dated["tod"] = dated["Date"].dt.hour.map(bucket)
            tod = (dated.groupby("tod")
                        .agg(games=("Outcome", "count"),
                             wins=("Outcome", lambda x: (x == "Win").sum())))
            tod["pct"] = tod["wins"] / tod["games"] * 100
            tod_q = tod[tod["games"] >= 5]
            if len(tod_q) >= 2:
                bt = tod_q["pct"].idxmax(); wt = tod_q["pct"].idxmin()
                lines.append(f"Best time to play: {bt} — "
                             f"{tod_q.loc[bt,'pct']:.0f}% "
                             f"({int(tod_q.loc[bt,'games'])} games)")
                if bt != wt:
                    lines.append(f"Worst time to play: {wt} — "
                                 f"{tod_q.loc[wt,'pct']:.0f}% "
                                 f"({int(tod_q.loc[wt,'games'])} games)")

        # 5. Current streak
        outcomes = wl.sort_values("Date")["Outcome"].tolist()
        if outcomes:
            last_o = outcomes[-1]; streak = 0
            for o in reversed(outcomes):
                if o == last_o: streak += 1
                else: break
            if streak >= 3:
                lines.append(f"Current streak: {streak} {last_o.lower()}s in a row")
            else:
                lines.append(f"Last game: {last_o.lower()} "
                             f"({'on a {}-game streak'.format(streak) if streak > 1 else ''})")

        # 6. Best session (calendar day with most wins)
        if dated["Date"].notna().any():
            day_agg = (dated.assign(day=dated["Date"].dt.date)
                           .groupby("day")
                           .agg(games=("Outcome", "count"),
                                wins=("Outcome", lambda x: (x == "Win").sum())))
            day_agg["losses"] = day_agg["games"] - day_agg["wins"]
            best_d = day_agg["wins"].idxmax(); bd = day_agg.loc[best_d]
            lines.append(f"Best session: {best_d} — "
                         f"{int(bd['wins'])}W {int(bd['losses'])}L")

        # 7. Rating trend over last 10 rated games
        rated_wl = wl[wl["RatingChange"].notna()].sort_values("Date")
        if len(rated_wl) >= 5:
            n = min(10, len(rated_wl))
            avg = rated_wl.tail(n)["RatingChange"].mean()
            arrow = "↑" if avg > 0 else "↓"
            lines.append(f"Rating trend: {arrow} avg {avg:+.1f} per game "
                         f"(last {n} rated games)")

        # 8. Biggest threat / easiest farm (≥3 encounters)
        player_rec = {}
        for _, r in wl.iterrows():
            for p in str(r.get("EnemyPlayers", "")).split(","):
                p = p.strip()
                if not p: continue
                if p not in player_rec: player_rec[p] = [0, 0]
                if r["Outcome"] == "Win": player_rec[p][0] += 1
                else: player_rec[p][1] += 1
        enc = [(name, w, l) for name, (w, l) in player_rec.items() if w + l >= 3]
        if enc:
            tname, tw, tl = max(enc, key=lambda x: x[2])
            tpct = tw / (tw + tl) * 100
            lines.append(f"Biggest threat: {tname} — "
                         f"{tw}W {tl}L ({tpct:.0f}% win rate, {tw+tl} encounters)")
            farms = [(n, w, l) for n, w, l in enc if w / (w + l) > 0.60]
            if farms:
                fname, fw, fl = max(farms, key=lambda x: x[1])
                fpct = fw / (fw + fl) * 100
                lines.append(f"Easiest farm: {fname} — "
                             f"{fw}W {fl}L ({fpct:.0f}% win rate)")

        return lines

    def _build_stats_summary(self, m):
        """Compact JSON-serialisable dict sent to the Claude API."""
        import json as _json
        wl = m[m["Outcome"].isin(("Win", "Loss"))]
        wins = int((wl["Outcome"] == "Win").sum())
        losses = int((wl["Outcome"] == "Loss").sum())
        total = wins + losses

        ca = (wl.groupby("EnemyClasses")
                .agg(games=("Outcome", "count"),
                     wins=("Outcome", lambda x: (x == "Win").sum()))
                .sort_values("games", ascending=False).head(12))
        ca["losses"] = ca["games"] - ca["wins"]
        ca["win_pct"] = (ca["wins"] / ca["games"] * 100).round(1)
        top_comps = [
            {"comp": idx, "games": int(r["games"]),
             "wins": int(r["wins"]), "losses": int(r["losses"]),
             "win_pct": float(r["win_pct"])}
            for idx, r in ca.iterrows()
        ]

        tod_data = {}
        dated = wl[wl["Date"].notna()].copy()
        if len(dated):
            def bucket(h):
                if 6 <= h < 12: return "morning"
                if 12 <= h < 18: return "afternoon"
                if 18 <= h < 24: return "evening"
                return "late_night"
            dated["tod"] = dated["Date"].dt.hour.map(bucket)
            tg = (dated.groupby("tod")
                       .agg(games=("Outcome", "count"),
                            wins=("Outcome", lambda x: (x == "Win").sum())))
            for name, row in tg.iterrows():
                tod_data[name] = {"games": int(row["games"]),
                                  "win_pct": round(row["wins"] / row["games"] * 100, 1)}

        rated = wl[wl["MyRating"].notna()].sort_values("Date")
        rating_start = int(rated["MyRating"].iloc[0]) if len(rated) else None
        rating_end = int(rated["MyRating"].iloc[-1]) if len(rated) else None

        player_rec = {}
        for _, r in wl.iterrows():
            for p in str(r.get("EnemyPlayers", "")).split(","):
                p = p.strip()
                if not p: continue
                if p not in player_rec: player_rec[p] = [0, 0]
                if r["Outcome"] == "Win": player_rec[p][0] += 1
                else: player_rec[p][1] += 1
        threats = sorted(
            [(n, w, l) for n, (w, l) in player_rec.items() if w + l >= 3],
            key=lambda x: x[2], reverse=True
        )[:5]

        outcomes = wl.sort_values("Date")["Outcome"].tolist()
        streak_n, streak_type = 0, ""
        if outcomes:
            streak_type = outcomes[-1]
            for o in reversed(outcomes):
                if o == streak_type: streak_n += 1
                else: break

        return {
            "total_wl_games": total, "wins": wins, "losses": losses,
            "win_pct": round(wins / total * 100, 1) if total else 0,
            "bracket_filter": self.vars["Bracket"].get(),
            "season_filter": self.vars["Season"].get(),
            "top_enemy_comps": top_comps,
            "time_of_day": tod_data,
            "rating": {"start": rating_start, "end": rating_end},
            "current_streak": f"{streak_n} {streak_type.lower()}s" if streak_n else "n/a",
            "top_threats_by_losses": [
                {"player": n, "wins_against": w, "losses_against": l}
                for n, w, l in threats
            ],
        }

    def _analyze_with_claude(self):
        m = self.filtered()
        if m is None or len(m[m["Outcome"].isin(("Win", "Loss"))]) == 0:
            messagebox.showinfo("No data", "No rated win/loss matches to analyze.")
            return
        api_key = self._api_key_var.get().strip()
        if not api_key:
            messagebox.showwarning("API key required",
                                   "Enter your Anthropic API key above.")
            return
        self._patch_cfg(api_key=api_key)

        summary = self._build_stats_summary(m)

        self._claude_btn.config(state="disabled", text="Analyzing…")
        self._set_claude_text("Sending your stats to Claude — please wait…")

        import threading, json as _json

        prompt = (
            "You are analyzing World of Warcraft rated arena PvP data.\n\n"
            f"Stats summary:\n{_json.dumps(summary, indent=2)}\n\n"
            "Give 6–8 specific, actionable bullet points. Cover:\n"
            "• Strongest and weakest matchups by enemy class comp\n"
            "• Time-of-day patterns (only if meaningful from the data)\n"
            "• Specific player threats or victims worth noting\n"
            "• Rating trajectory and what it implies\n"
            "• Any other standout pattern\n\n"
            "Use WoW arena terminology. Be direct — interpret the data, "
            "don't restate the numbers. Start each bullet with •."
        )

        def run():
            try:
                import anthropic
                client = anthropic.Anthropic(api_key=api_key)
                msg = client.messages.create(
                    model="claude-haiku-4-5-20251001",
                    max_tokens=1024,
                    messages=[{"role": "user", "content": prompt}],
                )
                result = msg.content[0].text
            except ImportError:
                result = ("anthropic package not installed.\n"
                          "Run Setup_FirstTime.bat  or:  pip install anthropic")
            except Exception as e:
                result = f"Error: {e}"
            self.after(0, lambda: self._finish_claude_analysis(result))

        threading.Thread(target=run, daemon=True).start()

    def _finish_claude_analysis(self, result):
        self._claude_btn.config(state="normal", text="Analyze with Claude ▶")
        self._set_claude_text(result)

    def _set_claude_text(self, text):
        self._claude_text.config(state="normal")
        self._claude_text.delete("1.0", "end")
        self._claude_text.insert("1.0", text)
        self._claude_text.config(state="disabled")

    def _build_rating_tab(self):
        tab_rating = ttk.Frame(self.nb)
        self.nb.add(tab_rating, text="Rating Over Time")
        try:
            from matplotlib.figure import Figure
            from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
            self._rating_fig = Figure(figsize=(10, 4), dpi=96)
            self._rating_fig.patch.set_facecolor("#F0F0F0")
            self._rating_ax = self._rating_fig.add_subplot(111)
            canvas = FigureCanvasTkAgg(self._rating_fig, master=tab_rating)
            toolbar_frame = ttk.Frame(tab_rating)
            toolbar_frame.pack(side="bottom", fill="x")
            NavigationToolbar2Tk(canvas, toolbar_frame)
            canvas.get_tk_widget().pack(fill="both", expand=True)
            self._rating_canvas = canvas
            self._matplotlib_ok = True
        except ImportError:
            ttk.Label(tab_rating,
                      text="matplotlib is required for this chart.\n"
                           "Run Setup_FirstTime.bat  or:  pip install matplotlib",
                      font=("Segoe UI", 11), foreground="#666666",
                      padding=20).pack(expand=True)
            self._matplotlib_ok = False

    def _populate_rating_chart(self, m):
        if not getattr(self, "_matplotlib_ok", False):
            return
        import numpy as np
        import matplotlib.dates as mdates

        ax = self._rating_ax
        ax.clear()

        data = m[m["MyRating"].notna() & m["Date"].notna()].sort_values("Date").copy()

        ax.set_facecolor("#FAFAFA")
        ax.set_ylabel("Rating", fontsize=9)
        ax.grid(True, alpha=0.3, linestyle="--")

        if len(data) < 2:
            ax.text(0.5, 0.5, "Not enough data with a recorded rating to plot.",
                    ha="center", va="center", transform=ax.transAxes,
                    fontsize=10, color="#888888")
            self._rating_fig.tight_layout()
            self._rating_canvas.draw()
            return

        dates = data["Date"].dt.to_pydatetime()
        ratings = data["MyRating"].astype(float).values
        outcomes = data["Outcome"].values

        ax.plot(dates, ratings, color="#CCCCCC", linewidth=1.0, zorder=1)

        for outcome, color, label in [("Win", "#3DAA3D", "Win"),
                                       ("Loss", "#D94040", "Loss")]:
            mask = outcomes == outcome
            if mask.any():
                ax.scatter(dates[mask], ratings[mask], c=color, s=28,
                           zorder=3, label=label, alpha=0.85)

        # Anomaly: z-score > 2 on RatingChange
        rc_vals = data["RatingChange"].values.astype(float)
        valid = ~np.isnan(rc_vals)
        if valid.sum() >= 5:
            rc_valid = rc_vals[valid]
            std_rc = rc_valid.std()
            if std_rc > 0:
                z = np.where(valid, np.abs((rc_vals - rc_valid.mean()) / std_rc), 0)
                anom_mask = z > 2.0
                if anom_mask.any():
                    ax.scatter(dates[anom_mask], ratings[anom_mask],
                               c="#FF9800", s=160, marker="*", zorder=5,
                               label=r"Unusual $\Delta$rating (|z|>2)",
                               edgecolors="#BF6000", linewidths=0.5)

        try:
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%b %d"))
            ax.xaxis.set_major_locator(mdates.AutoDateLocator())
        except Exception:
            pass
        for tick in ax.get_xticklabels():
            tick.set_rotation(30)
            tick.set_ha("right")
            tick.set_fontsize(8)
        ax.yaxis.set_tick_params(labelsize=8)
        ax.legend(fontsize=8, loc="upper left")
        self._rating_fig.tight_layout()
        self._rating_canvas.draw()

    def _fmt_raw(self, m):
        """Yield display tuples for the raw table from filtered DataFrame m."""
        out = []
        for _, r in m.sort_values("Date").iterrows():
            dt = r["Date"]
            ds = dt.strftime("%Y-%m-%d %H:%M") if hasattr(dt, "strftime") else ""
            vals = (ds, r["Bracket"], r["Map"], r["Outcome"],
                    "" if r["MyRating"] in (None, "") or (isinstance(r["MyRating"], float) and r["MyRating"] != r["MyRating"]) else int(r["MyRating"]),
                    "" if r["RatingChange"] in (None, "") or (isinstance(r["RatingChange"], float) and r["RatingChange"] != r["RatingChange"]) else int(r["RatingChange"]),
                    r["MySpec"], r["Partners"], r["MyTeamClasses"], r["EnemyClasses"],
                    r.get("EnemyPlayers", ""),
                    "" if r["Season"] in (None, "") or (isinstance(r["Season"], float) and r["Season"] != r["Season"]) else int(r["Season"]))
            tag = "good" if r["Outcome"] == "Win" else ("bad" if r["Outcome"] == "Loss" else "")
            out.append((vals, tag))
        return out

    def _populate_raw(self, m):
        self.raw_tree.delete(*self.raw_tree.get_children())
        self._raw_cache = self._fmt_raw(m)
        for vals, tag in self._raw_cache:
            self.raw_tree.insert("", "end", values=vals, tags=(tag,) if tag else ())
        self.raw_count.set(f"{len(self._raw_cache)} matches shown (respects the filters above). "
                           f"Click a column header to sort.")

    def sort_raw(self, key):
        if not getattr(self, "_raw_cache", None): return
        idx = self.raw_cols.index(key)
        rev = self._raw_sort.get(key, False)
        self._raw_sort[key] = not rev
        def sortkey(item):
            v = item[0][idx]
            if isinstance(v, int): return (0, v)
            try: return (0, float(v))
            except Exception: return (1, str(v))
        rows = sorted(self._raw_cache, key=sortkey, reverse=rev)
        self.raw_tree.delete(*self.raw_tree.get_children())
        for vals, tag in rows:
            self.raw_tree.insert("", "end", values=vals, tags=(tag,) if tag else ())

    def sort_by(self, key):
        if not getattr(self, "_rows_cache", None): return
        idx = {"comp":0,"games":1,"wins":2,"losses":3,"winpct":4}[key]
        rev = self._sort_state.get(key, True)
        self._sort_state[key] = not rev
        rows = sorted(self._rows_cache, key=lambda r: r[idx], reverse=rev)
        self.tree.delete(*self.tree.get_children())
        for comp, tot, ww, ll, wp in rows:
            tag = "good" if wp >= 50 else "bad"
            self.tree.insert("", "end", values=(comp, tot, ww, ll, f"{wp:.1f}%"), tags=(tag,))

    # ---------- exports ----------
    def export(self):
        m = self.filtered()
        if m is None or len(m) == 0:
            messagebox.showinfo("Nothing to export", "No rows match the current filters."); return
        p = filedialog.asksaveasfilename(defaultextension=".xlsx",
                filetypes=[("Excel","*.xlsx")], initialfile="arena_filtered.xlsx")
        if not p: return
        m.to_excel(p, index=False)
        messagebox.showinfo("Exported", f"Saved {len(m)} matches to:\n{p}")

    def export_dashboard(self):
        if not self.lua_path:
            messagebox.showinfo("No file", "Load a .lua file first."); return
        p = filedialog.asksaveasfilename(defaultextension=".xlsx",
                filetypes=[("Excel","*.xlsx")], initialfile="ArenaAnalytics_Dashboard.xlsx")
        if not p: return
        try:
            import subprocess
            here = os.path.dirname(os.path.abspath(__file__))
            subprocess.run([sys.executable, os.path.join(here, "build_excel.py"),
                            self.lua_path, p], check=True)
            messagebox.showinfo("Exported", f"Full interactive dashboard saved to:\n{p}")
        except Exception as e:
            messagebox.showerror("Export failed", str(e))


if __name__ == "__main__":
    try:
        App().mainloop()
    except Exception:
        # No console window anymore, so surface startup crashes in a dialog
        # and write a log next to the app for troubleshooting.
        import traceback
        err = traceback.format_exc()
        try:
            here = os.path.dirname(os.path.abspath(__file__))
            with open(os.path.join(here, "getbetter_error.log"), "w") as f:
                f.write(err)
        except Exception:
            pass
        try:
            import tkinter.messagebox as mb
            mb.showerror("GetBetter failed to start", err)
        except Exception:
            pass
        raise
