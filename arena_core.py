"""
arena_core.py — ArenaAnalytics SavedVariables decoder.

Reads a World of Warcraft ArenaAnalytics.lua SavedVariables file and returns a
clean pandas DataFrame, one row per arena match. Used by both the Excel builder
and the desktop app. Skirmishes/wargames are tagged via MatchType so callers can
filter them out (default analysis = rated only).

Requires: lupa, pandas
"""
import datetime
import pandas as pd
from lupa import LuaRuntime

# ---------------------------------------------------------------- lookup tables
CLASS_NAMES = {0:"Druid",10:"Paladin",20:"Shaman",30:"Death Knight",40:"Hunter",
    50:"Mage",60:"Rogue",70:"Warlock",80:"Warrior",90:"Priest",100:"Monk",
    110:"Demon Hunter",120:"Evoker"}
SPEC_NAMES = {1:"Restoration",2:"Feral",3:"Balance",4:"Guardian",11:"Holy",
    12:"Protection",13:"Preg",14:"Retribution",21:"Restoration",22:"Elemental",
    23:"Enhancement",31:"Unholy",32:"Frost",33:"Blood",41:"Beast Mastery",
    42:"Marksmanship",43:"Survival",51:"Frost",52:"Fire",53:"Arcane",61:"Subtlety",
    62:"Assassination",63:"Combat",64:"Outlaw",71:"Affliction",72:"Destruction",
    73:"Demonology",81:"Protection",82:"Arms",83:"Fury",91:"Discipline",92:"Holy",
    93:"Shadow",101:"Mistweaver",102:"Brewmaster",103:"Windwalker",111:"Vengeance",
    112:"Havoc",113:"Devourer",121:"Preservation",122:"Augmentation",123:"Devastation"}
MAP_NAMES = {1:"Blade's Edge Arena",2:"Ruins of Lordaeron",3:"Nagrand Arena",
    4:"Ring of Valor",5:"Dalaran Arena",6:"The Tiger's Peak",7:"Tol'Viron Arena",
    8:"Ashamane's Fall",9:"Black Rook Hold Arena",10:"Hook Point",11:"Kul Tiras Arena",
    12:"Mugambala",13:"The Robodrome",14:"Empyrean Domain",15:"Enigma Crucible",
    16:"Maldraxxus Coliseum",17:"Nokhudon Proving Grounds",18:"Cage of Carnage"}
BRACKETS = {1:"2v2",2:"3v3",3:"5v5",4:"shuffle"}
OUTCOMES = {0:"Loss",1:"Win",2:"Draw"}
MATCH_TYPES = {1:"rated",2:"skirmish",3:"wargame"}

MK = dict(date=0,duration=-1,map=-2,bracket=-3,match_type=-4,rating=-5,
    rating_delta=-6,mmr=-7,enemy_rating=-8,enemy_mmr=-10,season=-11,session=-12,
    outcome=-13,team=-14,enemy_team=-15,comp=-16,enemy_comp=-17)
PK = dict(name=0,realm=-1,spec=-3,is_self=-5)

# ---------------------------------------------------------------- helpers
def _class_of(s): return None if s is None else (s // 10) * 10

def _spec_label(s):
    if s is None: return "Unknown"
    c = CLASS_NAMES.get(_class_of(s), "?")
    sp = SPEC_NAMES.get(s)
    return f"{sp} {c}" if sp else c

def _comp_label(cs):
    if not cs: return ("", "")
    ids = [int(x) for x in str(cs).split("|") if x != ""]
    specs = " + ".join(_spec_label(i) for i in ids)
    classes = " + ".join(CLASS_NAMES.get(_class_of(i), "?") for i in ids)
    return specs, classes

def _get(t, k, d=None):
    try:
        v = t[k]
        return v if v is not None else d
    except Exception:
        return d


def load_matches(lua_path):
    """Parse an ArenaAnalytics.lua file -> DataFrame (one row per match)."""
    lua = LuaRuntime(unpack_returned_tuples=True)
    with open(lua_path, "r", encoding="utf-8") as f:
        lua.execute(f.read())
    db = lua.globals().ArenaAnalyticsDB
    if db is None:
        raise ValueError("ArenaAnalyticsDB not found in file. Is this the right .lua file?")
    names = _get(db, "names")
    realms = _get(db, "realms")
    def name_of(i): return _get(names, i, "") if i else ""
    def realm_of(i): return _get(realms, i, "") if i else ""
    def full_name(p):
        nm = name_of(_get(p, PK["name"]))
        rl = realm_of(_get(p, PK["realm"]))
        if not nm: return ""
        return f"{nm}-{rl}" if rl else nm

    rows = []
    n = 1
    while True:
        m = _get(db, n)
        if m is None:
            break
        date = _get(m, MK["date"])
        dt = datetime.datetime.fromtimestamp(date) if date else None
        my_specs, my_classes = _comp_label(_get(m, MK["comp"]))
        en_specs, en_classes = _comp_label(_get(m, MK["enemy_comp"]))
        my_spec = None
        partners = []
        team = _get(m, MK["team"]); j = 1
        while team is not None:
            p = _get(team, j)
            if p is None: break
            if _get(p, PK["is_self"]):
                my_spec = _get(p, PK["spec"])
            else:
                nm = name_of(_get(p, PK["name"]))
                if nm: partners.append(nm)
            j += 1
        # enemy team player names (with realm to disambiguate)
        enemies = []
        enemy_specs = {}   # full_name -> spec label
        eteam = _get(m, MK["enemy_team"]); k = 1
        while eteam is not None:
            p = _get(eteam, k)
            if p is None: break
            fn = full_name(p)
            if fn:
                enemies.append(fn)
                enemy_specs[fn] = _spec_label(_get(p, PK["spec"]))
            k += 1
        enemy_team_key = " + ".join(sorted(enemies)) if enemies else ""
        enemy_player_specs = ", ".join(
            f"{e}|{enemy_specs.get(e,'')}" for e in enemies) if enemies else ""
        rows.append(dict(
            MatchID=n,
            Date=dt,
            MatchType=MATCH_TYPES.get(_get(m, MK["match_type"]), "unknown"),
            Bracket=BRACKETS.get(_get(m, MK["bracket"]), _get(m, MK["bracket"])),
            Map=MAP_NAMES.get(_get(m, MK["map"]), _get(m, MK["map"])),
            Outcome=OUTCOMES.get(_get(m, MK["outcome"]), _get(m, MK["outcome"])),
            DurationSec=_get(m, MK["duration"]),
            MyRating=_get(m, MK["rating"]),
            RatingChange=_get(m, MK["rating_delta"]),
            EnemyMMR=_get(m, MK["enemy_mmr"]),
            MySpec=_spec_label(my_spec) if my_spec is not None else "",
            Partners=", ".join(partners),
            Partner1=partners[0] if len(partners) > 0 else "",
            Partner2=partners[1] if len(partners) > 1 else "",
            MyTeamComp=my_specs,
            MyTeamClasses=my_classes,
            EnemyComp=en_specs,
            EnemyClasses=en_classes,
            EnemyPlayers=", ".join(enemies),
            EnemyPlayerSpecs=enemy_player_specs,
            EnemyTeamKey=enemy_team_key,
            Season=_get(m, MK["season"]),
            Session=_get(m, MK["session"]),
        ))
        n += 1
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import sys
    df = load_matches(sys.argv[1] if len(sys.argv) > 1
                       else "/mnt/user-data/uploads/ArenaAnalytics.lua")
    print(f"Parsed {len(df)} matches")
    print(df["MatchType"].value_counts().to_dict())
    rated = df[(df.MatchType == "rated") & (df.Outcome.isin(["Win", "Loss"]))]
    w = (rated.Outcome == "Win").sum()
    print(f"Rated record: {w}W {(rated.Outcome=='Loss').sum()}L  "
          f"({w/len(rated)*100:.1f}%)")
