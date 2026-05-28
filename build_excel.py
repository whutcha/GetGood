"""Build the interactive Excel dashboard from an ArenaAnalytics.lua file.
Usage: python build_excel.py [path_to_lua] [output_xlsx]
Skirmishes/wargames are included as data but the dashboard's Match Type filter
defaults to 'rated'."""
import sys, datetime
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation
from core import load_matches

LUA = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/ArenaAnalytics.lua"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/mnt/user-data/outputs/ArenaAnalytics_Dashboard.xlsx"

df = load_matches(LUA)
cols = ["MatchID","Date","MatchType","Bracket","Map","Outcome","DurationSec","MyRating",
        "RatingChange","EnemyMMR","MySpec","Partners","Partner1","Partner2",
        "MyTeamComp","MyTeamClasses","EnemyComp","EnemyClasses",
        "EnemyPlayers","EnemyPlayerSpecs","EnemyTeamKey","Season","Session"]
df = df[cols].copy()

wb = Workbook()
NAVY=PatternFill("solid",fgColor="2F4B7C"); HEAD_FONT=Font(bold=True,color="FFFFFF",name="Arial",size=10)
CELL=Font(name="Arial",size=10); BOLD=Font(bold=True,name="Arial",size=10)
WIN=PatternFill("solid",fgColor="E2EFDA"); LOSS=PatternFill("solid",fgColor="FCE4E4")
YELLOW=PatternFill("solid",fgColor="FFF2CC"); INPUT_FONT=Font(bold=True,color="0000FF",name="Arial",size=11)
thin=Side(style="thin",color="D9D9D9"); BORDER=Border(left=thin,right=thin,top=thin,bottom=thin)
TITLE=Font(bold=True,size=16,name="Arial",color="2F4B7C"); SUB=Font(bold=True,size=12,name="Arial",color="2F4B7C")
CENTER=Alignment(horizontal="center",vertical="center")
def style_header(ws,row,c1,c2):
    for c in range(c1,c2+1):
        cell=ws.cell(row,c); cell.fill=NAVY; cell.font=HEAD_FONT; cell.alignment=CENTER

# ---------------- Matches sheet ----------------
ws=wb.active; ws.title="Matches"; ws.append(cols); style_header(ws,1,1,len(cols))
for _,r in df.iterrows():
    vals=[]
    for c in cols:
        v=r[c]
        if c=="Date" and isinstance(v,(pd.Timestamp,datetime.datetime)):
            v=v.to_pydatetime() if isinstance(v,pd.Timestamp) else v
        elif pd.isna(v): v=""
        vals.append(v)
    ws.append(vals)
last=ws.max_row; oc_idx=cols.index("Outcome")+1; date_idx=cols.index("Date")+1
for row in range(2,last+1):
    oc=ws.cell(row,oc_idx).value
    fill=WIN if oc=="Win" else (LOSS if oc=="Loss" else None)
    for c in range(1,len(cols)+1):
        cell=ws.cell(row,c); cell.font=CELL; cell.border=BORDER
        if fill: cell.fill=fill
    ws.cell(row,date_idx).number_format="yyyy-mm-dd hh:mm"
widths={"MatchID":8,"Date":17,"MatchType":11,"Bracket":8,"Map":20,"Outcome":8,"DurationSec":11,
    "MyRating":9,"RatingChange":12,"EnemyMMR":9,"MySpec":20,"Partners":26,"Partner1":15,
    "Partner2":15,"MyTeamComp":34,"MyTeamClasses":24,"EnemyComp":34,"EnemyClasses":24,
    "EnemyPlayers":40,"EnemyPlayerSpecs":48,"EnemyTeamKey":40,"Season":7,"Session":8}
for i,c in enumerate(cols,1): ws.column_dimensions[get_column_letter(i)].width=widths.get(c,12)
ws.freeze_panes="A2"; ws.auto_filter.ref=f"A1:{get_column_letter(len(cols))}{last}"

L={c:get_column_letter(i+1) for i,c in enumerate(cols)}
def rng(c): return f"Matches!${L[c]}$2:${L[c]}${last}"
R_DATE=rng("Date");R_TYPE=rng("MatchType");R_BRK=rng("Bracket");R_OUT=rng("Outcome")
R_SEA=rng("Season");R_PART=rng("Partners");R_ENC=rng("EnemyClasses");R_MYS=rng("MySpec");R_DELTA=rng("RatingChange")
R_RATING=rng("MyRating");R_ETK=rng("EnemyTeamKey")

# ---------------- Dashboard ----------------
d=wb.create_sheet("Dashboard",0)
d["A1"]="Arena Analytics Dashboard"; d["A1"].font=TITLE
d["A2"]="Change the blue filter cells; all numbers recalculate. Match Type defaults to 'rated' (skirmishes excluded)."
d["A2"].font=Font(italic=True,name="Arial",size=10)
d["A4"]="FILTERS"; d["A4"].font=SUB
labels=["Start date","End date","Partner","Season","Bracket","Match Type"]
for i,lab in enumerate(labels):
    r=5+i; d.cell(r,1,lab).font=BOLD
    c=d.cell(r,2); c.font=INPUT_FONT; c.fill=YELLOW; c.border=BORDER; c.alignment=CENTER
dmin=df["Date"].min().to_pydatetime(); dmax=df["Date"].max().to_pydatetime()
d["B5"]=dmin.replace(hour=0,minute=0,second=0); d["B5"].number_format="yyyy-mm-dd"
d["B6"]=dmax.replace(hour=23,minute=59,second=59); d["B6"].number_format="yyyy-mm-dd"
d["B7"]="(All)"; d["B8"]="(All)"; d["B9"]="(All)"; d["B10"]="rated"
notes=["earliest game date","latest game date","partner name or (All)","1, 2 or (All)",
       "2v2 / 3v3 / 5v5 / shuffle or (All)","rated / skirmish / wargame / (All)"]
for i,nt in enumerate(notes):
    d.cell(5+i,3,nt).font=Font(italic=True,size=9,name="Arial",color="808080")

# Lists (hidden) for dropdowns
partners_sorted=sorted(set(p for s in df["Partners"] for p in str(s).split(", ") if p))
lst=wb.create_sheet("Lists"); lst.sheet_state="hidden"
lst["A1"]="(All)"
for i,p in enumerate(partners_sorted,2): lst.cell(i,1,p)
plast=len(partners_sorted)+1
lst["B1"]="(All)"; lst["B2"]=1; lst["B3"]=2
lst["C1"]="(All)"; lst["C2"]="2v2"; lst["C3"]="3v3"; lst["C4"]="5v5"; lst["C5"]="shuffle"
lst["D1"]="rated"; lst["D2"]="skirmish"; lst["D3"]="wargame"; lst["D4"]="(All)"
dv_part=DataValidation(type="list",formula1=f"=Lists!$A$1:$A${plast}",allow_blank=True)
dv_sea=DataValidation(type="list",formula1="=Lists!$B$1:$B$3",allow_blank=True)
dv_brk=DataValidation(type="list",formula1="=Lists!$C$1:$C$5",allow_blank=True)
dv_typ=DataValidation(type="list",formula1="=Lists!$D$1:$D$4",allow_blank=True)
for dv in (dv_part,dv_sea,dv_brk,dv_typ): d.add_data_validation(dv)
dv_part.add(d["B7"]); dv_sea.add(d["B8"]); dv_brk.add(d["B9"]); dv_typ.add(d["B10"])

def cond(outcome=None, prefix=""):
    p=lambda cell: f"{prefix}{cell}"
    parts=[f'({R_DATE}>={p("$B$5")})',f'({R_DATE}<={p("$B$6")})',
        f'(({p("$B$7")}="(All)")+(ISNUMBER(SEARCH({p("$B$7")},{R_PART}))))',
        f'(({p("$B$8")}="(All)")+({R_SEA}={p("$B$8")}))',
        f'(({p("$B$9")}="(All)")+({R_BRK}={p("$B$9")}))',
        f'(({p("$B$10")}="(All)")+({R_TYPE}={p("$B$10")}))']
    if outcome: parts.append(f'({R_OUT}="{outcome}")')
    return "*".join(parts)

d["A12"]="RESULTS (filtered)"; d["A12"].font=SUB
res=[("Wins",f"=SUMPRODUCT({cond('Win')})"),("Losses",f"=SUMPRODUCT({cond('Loss')})"),
     ("Draws",f"=SUMPRODUCT({cond('Draw')})"),("Total games","=B13+B14+B15"),
     ("Win %",'=IF((B13+B14)=0,"",B13/(B13+B14))')]
for i,(lab,f) in enumerate(res):
    r=13+i; d.cell(r,1,lab).font=BOLD
    c=d.cell(r,2,f); c.font=CELL; c.border=BORDER; c.alignment=CENTER
d["B17"].number_format="0.0%"; d["B17"].font=Font(bold=True,size=12,name="Arial")
d.cell(13,4,"Avg rating change/game").font=BOLD
c=d.cell(13,5,f'=IFERROR(SUMPRODUCT({cond()}*{R_DELTA})/B16,"")')
c.number_format="0.0"; c.border=BORDER; c.font=CELL; c.alignment=CENTER
for rr,(lab,formula,fmt) in enumerate([
        ("Avg win",  f'=IFERROR(SUMPRODUCT({cond("Win")}*{R_DELTA})/SUMPRODUCT({cond("Win")}),"")',  "+0.0;-0.0"),
        ("Avg loss", f'=IFERROR(SUMPRODUCT({cond("Loss")}*{R_DELTA})/SUMPRODUCT({cond("Loss")}),"")', "+0.0;-0.0"),
        ("Max rating", f'=IFERROR(AGGREGATE(14,6,{R_RATING}/({cond()}),1),"")', "0"),
        ("Min rating", f'=IFERROR(AGGREGATE(15,6,{R_RATING}/({cond()}),1),"")', "0"),
    ], start=14):
    d.cell(rr,4,lab).font=BOLD
    c=d.cell(rr,5,formula); c.number_format=fmt; c.border=BORDER; c.font=CELL; c.alignment=CENTER

d["A19"]="WIN % BY ENEMY CLASS COMPOSITION (filtered)"; d["A19"].font=SUB
hdr=20
for i,h in enumerate(["Enemy Comp (classes)","Games","Wins","Losses","Win %"],1): d.cell(hdr,i,h)
style_header(d,hdr,1,5)
enemy_comps=sorted(set(x for x in df["EnemyClasses"] if x))
r=hdr+1
for comp in enemy_comps:
    d.cell(r,1,comp).font=CELL
    d.cell(r,2,f"=C{r}+D{r}")
    d.cell(r,3,f"=SUMPRODUCT({cond('Win')}*({R_ENC}=$A{r}))")
    d.cell(r,4,f"=SUMPRODUCT({cond('Loss')}*({R_ENC}=$A{r}))")
    d.cell(r,5,f'=IF(B{r}=0,"",C{r}/B{r})')
    for c in range(1,6):
        d.cell(r,c).border=BORDER
        if c>1: d.cell(r,c).font=CELL; d.cell(r,c).alignment=CENTER
    d.cell(r,5).number_format="0.0%"; r+=1
comp_last=r-1
d.freeze_panes="A21"; d.auto_filter.ref=f"A{hdr}:E{comp_last}"
d.column_dimensions["A"].width=34
for col in ["B","C","D","E"]: d.column_dimensions[col].width=11

# ---------------- By My Spec ----------------
sp=wb.create_sheet("By My Spec")
sp["A1"]="Win % by the spec YOU played (respects Dashboard filters)."; sp["A1"].font=Font(italic=True,name="Arial",size=10)
hdr=3
for i,h in enumerate(["My Spec","Games","Wins","Losses","Win %"],1): sp.cell(hdr,i,h)
style_header(sp,hdr,1,5)
specs=sorted(set(x for x in df["MySpec"] if x)); r=hdr+1
for s in specs:
    sp.cell(r,1,s).font=CELL
    sp.cell(r,2,f"=C{r}+D{r}")
    sp.cell(r,3,f"=SUMPRODUCT({cond('Win',prefix='Dashboard!')}*({R_MYS}=$A{r}))")
    sp.cell(r,4,f"=SUMPRODUCT({cond('Loss',prefix='Dashboard!')}*({R_MYS}=$A{r}))")
    sp.cell(r,5,f'=IF(B{r}=0,"",C{r}/B{r})')
    for c in range(1,6):
        sp.cell(r,c).border=BORDER
        if c>1: sp.cell(r,c).font=CELL; sp.cell(r,c).alignment=CENTER
    sp.cell(r,5).number_format="0.0%"; r+=1
sp.column_dimensions["A"].width=22
for col in ["B","C","D","E"]: sp.column_dimensions[col].width=11
sp.auto_filter.ref=f"A{hdr}:E{r-1}"

# ---------------- Top Opponents (live; respects Dashboard filters) ----------------
# Lists are capped to the most-faced opponents (by rated games) so the workbook stays
# responsive; each row's W/L/Win% still recalculate live with the filter cells.
from collections import Counter
rated_wl = df[(df["MatchType"] == "rated") & (df["Outcome"].isin(["Win", "Loss"]))]

player_faced, player_comp = Counter(), {}
team_faced, team_comp = Counter(), {}
for _, r in rated_wl.iterrows():
    for pair in str(r.get("EnemyPlayerSpecs", "")).split(", "):
        if "|" in pair:
            nm, sp = pair.split("|", 1)
            nm = nm.strip()
            if nm and nm not in player_comp:
                player_comp[nm] = sp.strip()
    for nm in str(r.get("EnemyPlayers", "")).split(", "):
        nm = nm.strip()
        if nm:
            player_faced[nm] += 1
    tk = str(r.get("EnemyTeamKey", "")).strip()
    if tk:
        team_faced[tk] += 1
        if tk not in team_comp:
            team_comp[tk] = r.get("EnemyClasses", "")

TOP_N = 40
top_players = [p for p, _ in player_faced.most_common(TOP_N)]
top_teams = [t for t, _ in team_faced.most_common(TOP_N)]

# Hidden helper: one row per (match, enemy player), carrying the filterable fields so
# per-player counts can be computed exactly (no fragile substring matching on names).
eg = wb.create_sheet("EnemyGames"); eg.sheet_state = "hidden"
eg.append(["Date", "Partners", "Season", "Bracket", "MatchType", "Outcome", "Player"])
for _, r in df.iterrows():
    players = [x.strip() for x in str(r.get("EnemyPlayers", "")).split(", ") if x.strip()]
    if not players:
        continue
    dt = r["Date"]
    dval = dt.to_pydatetime() if isinstance(dt, pd.Timestamp) else (dt if isinstance(dt, datetime.datetime) else "")
    season = "" if pd.isna(r["Season"]) else r["Season"]
    for nm in players:
        eg.append([dval, r["Partners"], season, r["Bracket"], r["MatchType"], r["Outcome"], nm])
eg_last = eg.max_row
for row in range(2, eg_last + 1):
    eg.cell(row, 1).number_format = "yyyy-mm-dd hh:mm"

def egr(col): return f"EnemyGames!${col}$2:${col}${eg_last}"
EG_DATE, EG_PART, EG_SEA = egr("A"), egr("B"), egr("C")
EG_BRK, EG_TYPE, EG_OUT, EG_PLR = egr("D"), egr("E"), egr("F"), egr("G")

def cond_eg(outcome=None):
    parts = [f'({EG_DATE}>=Dashboard!$B$5)', f'({EG_DATE}<=Dashboard!$B$6)',
        f'((Dashboard!$B$7="(All)")+(ISNUMBER(SEARCH(Dashboard!$B$7,{EG_PART}))))',
        f'((Dashboard!$B$8="(All)")+({EG_SEA}=Dashboard!$B$8))',
        f'((Dashboard!$B$9="(All)")+({EG_BRK}=Dashboard!$B$9))',
        f'((Dashboard!$B$10="(All)")+({EG_TYPE}=Dashboard!$B$10))']
    if outcome:
        parts.append(f'({EG_OUT}="{outcome}")')
    return "*".join(parts)

def opponents_sheet(title, intro, keys, comp_of, win_formula, loss_formula, name_w, comp_w):
    sh = wb.create_sheet(title)
    sh["A1"] = intro; sh["A1"].font = Font(italic=True, name="Arial", size=10)
    h = 3
    for i, head in enumerate(["Opponent", "Class / Comp", "Faced", "Wins", "Losses", "Win %"], 1):
        sh.cell(h, i, head)
    style_header(sh, h, 1, 6)
    rr = h + 1
    for key in keys:
        sh.cell(rr, 1, key).font = CELL
        sh.cell(rr, 2, comp_of.get(key, "")).font = CELL
        sh.cell(rr, 3, f"=D{rr}+E{rr}")
        sh.cell(rr, 4, win_formula(rr))
        sh.cell(rr, 5, loss_formula(rr))
        sh.cell(rr, 6, f'=IF(C{rr}=0,"",D{rr}/C{rr})')
        for c in range(1, 7):
            sh.cell(rr, c).border = BORDER
            if c > 2:
                sh.cell(rr, c).font = CELL; sh.cell(rr, c).alignment = CENTER
        sh.cell(rr, 6).number_format = "0.0%"
        rr += 1
    sh.column_dimensions["A"].width = name_w
    sh.column_dimensions["B"].width = comp_w
    for col in ["C", "D", "E", "F"]:
        sh.column_dimensions[col].width = 10
    sh.auto_filter.ref = f"A{h}:F{max(rr - 1, h)}"
    sh.freeze_panes = f"A{h + 1}"

opponents_sheet(
    "Top Players",
    f"Most-faced individual opponents (top {TOP_N} by rated games). Respects Dashboard filters; use a column's filter arrow to sort/re-rank.",
    top_players, player_comp,
    lambda rr: f"=SUMPRODUCT({cond_eg('Win')}*({EG_PLR}=$A{rr}))",
    lambda rr: f"=SUMPRODUCT({cond_eg('Loss')}*({EG_PLR}=$A{rr}))",
    24, 22)

opponents_sheet(
    "Top Teams",
    f"Most-faced enemy teams (top {TOP_N} by rated games). Respects Dashboard filters; use a column's filter arrow to sort/re-rank.",
    top_teams, team_comp,
    lambda rr: f"=SUMPRODUCT({cond('Win', prefix='Dashboard!')}*({R_ETK}=$A{rr}))",
    lambda rr: f"=SUMPRODUCT({cond('Loss', prefix='Dashboard!')}*({R_ETK}=$A{rr}))",
    42, 26)

wb.save(OUT)
print("saved", OUT, "| matches", last - 1,
      "| top players", len(top_players), "| top teams", len(top_teams))
