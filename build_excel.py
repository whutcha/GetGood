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
from arena_core import load_matches

LUA = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/uploads/ArenaAnalytics.lua"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/mnt/user-data/outputs/ArenaAnalytics_Dashboard.xlsx"

df = load_matches(LUA)
cols = ["MatchID","Date","MatchType","Bracket","Map","Outcome","DurationSec","MyRating",
        "RatingChange","EnemyMMR","MySpec","Partners","Partner1","Partner2",
        "MyTeamComp","MyTeamClasses","EnemyComp","EnemyClasses","Season","Session"]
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
    "Partner2":15,"MyTeamComp":34,"MyTeamClasses":24,"EnemyComp":34,"EnemyClasses":24,"Season":7,"Session":8}
for i,c in enumerate(cols,1): ws.column_dimensions[get_column_letter(i)].width=widths.get(c,12)
ws.freeze_panes="A2"; ws.auto_filter.ref=f"A1:{get_column_letter(len(cols))}{last}"

L={c:get_column_letter(i+1) for i,c in enumerate(cols)}
def rng(c): return f"Matches!${L[c]}$2:${L[c]}${last}"
R_DATE=rng("Date");R_TYPE=rng("MatchType");R_BRK=rng("Bracket");R_OUT=rng("Outcome")
R_SEA=rng("Season");R_PART=rng("Partners");R_ENC=rng("EnemyClasses");R_MYS=rng("MySpec");R_DELTA=rng("RatingChange")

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

wb.save(OUT)
print("saved",OUT,"| matches",last-1)
