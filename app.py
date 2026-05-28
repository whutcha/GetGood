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

    def _save_cfg(self):
        try:
            with open(CONFIG, "w") as f:
                json.dump({"lua_path": self.lua_path}, f)
        except Exception:
            pass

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
