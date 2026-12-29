"""Build players_v7.json for the Team Needs Engine v7.

Differences from build_data.py (all requested by Dika, 2026-12-27):
  * AM split into W (wingers / wide midfielders) and AM (attacking midfield)  [G4]
  * 14 extra FBref metrics + transparent indices                              [G9]
  * percentile vs Top-5 same role (pm) AND vs same league same role (lp), raw values (rw)   [G2]
  * speed from EA FC 27 (snapshot 2026-09-12) with FC 26 fallback              [G10]
  * big-game package C minus 80+ goals / matchday>=10                          [pending task]
  * pre-2012 league goals/assists (beridzeg45 dataset)                         [G5]
  * modal starting-XI positions per club formation from Transfermarkt lineups  [G13]
  * all-leagues goals/assists per 90 averages per role (Transfermarkt)         [G2 level 4]
Usage: python build_v7.py <cache_dir> <out.json> [h2k_dir] [fc_dir]
"""
import os, sys, os, json, re, io, zipfile, collections
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
CACHE = sys.argv[1] if len(sys.argv) > 1 else "cache/tm"
OUT = sys.argv[2] if len(sys.argv) > 2 else "players_v7.json"
H2K = sys.argv[3] if len(sys.argv) > 3 else "cache/h2k"
FC = sys.argv[4] if len(sys.argv) > 4 else "cache/fc"
sys.argv = ["x", CACHE, OUT]
import numpy as np
import pandas as pd
import build_data as B
from build_data import norm, fetch, kaggle_csv, TM, _pg, LG

ROLE7 = dict(B.ROLE)
for k in ("Left Midfield", "Right Midfield", "Left Winger", "Right Winger"):
    ROLE7[k] = "W"
B.ROLE = ROLE7            # tm_features() reads the module global

NEW = [
    ("err", "Errors leading to a shot /90", "DF MF", False, _pg("Err")),
    ("lost", "Dribbled past /90", "DF MF", False, _pg("Lost")),
    ("fls", "Fouls committed /90", "DF MF FW", False, _pg("Fls")),
    ("fld", "Fouls drawn /90", "DF MF FW", True, _pg("Fld_stats_misc")),
    ("tklw", "Tackles won /90", "DF MF", True, _pg("TklW")),
    ("tkl3", "Defensive-third tackles /90", "DF MF", True, _pg("Def 3rd")),
    ("aerw", "Aerial duels won /90", "DF MF FW", True, _pg("Won")),
    ("prgcd", "Progressive carry distance /90", "DF MF FW", True, _pg("PrgDist_stats_possession")),
    ("prgpd", "Progressive pass distance /90", "DF MF FW", True, _pg("PrgDist")),
    ("sw", "Switches of play /90", "DF MF FW", True, _pg("Sw")),
    ("tb", "Through balls /90", "DF MF FW", True, _pg("TB")),
    ("ppa", "Passes into penalty area /90", "DF MF FW", True, _pg("PPA")),
    ("cpa", "Carries into penalty area /90", "DF MF FW", True, _pg("CPA")),
    ("mis", "Miscontrols /90", "DF MF FW", False, _pg("Mis")),
]
METRICS = B.METRICS + NEW

def _ratio(a, b):
    return lambda d: d[a] / d[b]

# Extra metrics added 2026-12-28 (Dika: complete the filter parameters). All from the FBref 2024/25 file already used.
# They are appended AFTER spd/acc, flagged x=1, and are NOT part of the "Overall quality" index.
EXTRA = [
    ("sotp", "Shots on target %", "MF FW", True, lambda d: d["SoT%"], "A"),
    ("sot90", "Shots on target /90", "MF FW", True, lambda d: d["SoT/90"], "A"),
    ("npxgsh", "Non-penalty xG per shot", "MF FW", True, lambda d: d["npxG/Sh"], "A"),
    ("gxg", "Non-penalty goals minus xG /90 (finishing)", "MF FW", True, lambda d: d["np:G-xG"] / d["90s"], "A"),
    ("npg90", "Non-penalty goals /90 (2024/25)", "MF FW", True, _pg("G-PK"), "A"),
    ("npxgxag", "Non-penalty xG + xAG /90", "DF MF FW", True, lambda d: d["npxG+xAG"] / d["90s"], "A"),
    ("gca", "Goal-creating actions /90", "DF MF FW", True, lambda d: d["GCA90"], "A"),
    ("xa", "Expected assists (xA) /90", "DF MF FW", True, _pg("xA"), "A"),
    ("prgr", "Progressive passes received /90", "MF FW", True, _pg("PrgR"), "A"),
    ("tch", "Touches /90", "DF MF FW", True, _pg("Touches"), "A"),
    ("tch3", "Attacking-third touches /90", "DF MF FW", True, _pg("Att 3rd_stats_possession"), "A"),
    ("pasa", "Passes attempted /90", "DF MF", True, _pg("Att"), "A"),
    ("pasc", "Passes completed /90", "DF MF", True, _pg("Cmp"), "A"),
    ("pdist", "Total pass distance /90", "DF MF FW", True, _pg("TotDist"), "A"),
    ("crspa", "Crosses into penalty area /90", "DF MF FW", True, _pg("CrsPA"), "A"),
    ("ck", "Corner kicks taken /90", "DF MF FW", True, _pg("CK"), "A"),
    ("dead", "Dead-ball passes /90", "DF MF FW", True, _pg("Dead"), "A"),
    ("car", "Carries /90", "DF MF FW", True, _pg("Carries"), "A"),
    ("car3", "Carries into final third /90", "DF MF FW", True, _pg("1/3_stats_possession"), "A"),
    ("succp", "Take-on success %", "DF MF FW", True, lambda d: d["Succ%"], "A"),
    ("tkldp", "Tackled during take-on % (lower = better)", "DF MF FW", False, lambda d: d["Tkld%"], "A"),
    ("tkl90", "Tackles /90", "DF MF FW", True, _pg("Tkl"), "A"),
    ("tklm", "Middle-third tackles /90", "DF MF FW", True, _pg("Mid 3rd"), "A"),
    ("tkla", "Attacking-third tackles /90", "DF MF FW", True, _pg("Att 3rd"), "A"),
    ("shblk", "Shots blocked /90", "DF MF", True, _pg("Sh_stats_defense"), "A"),
    ("pblk", "Passes blocked /90", "DF MF", True, _pg("Pass"), "A"),
    ("aerc", "Aerial duels contested /90", "DF MF FW", True, lambda d: (d["Won"] + d["Lost_stats_misc"]) / d["90s"], "A"),
    ("xgpm", "Team xG difference per 90 while on pitch", "DF MF FW", True, lambda d: d["xG+/-90"], "A"),
    ("onoff", "Team goal difference per 90, on minus off", "DF MF FW", True, lambda d: d["On-Off"], "A"),
    ("ga90", "Goals against /90", "GK", False, lambda d: d["GA90"], "A"),
    ("psxgsot", "Post-shot xG per shot on target faced", "GK", True, lambda d: d["PSxG/SoT"], "A"),
    ("gklaunch", "Share of passes launched long % (style)", "GK", True, lambda d: d["Launch%"], "A"),
    ("gklen", "Average pass length, yards (style)", "GK", True, lambda d: d["AvgLen"], "A"),
    ("gkdist", "Average distance of defensive actions, yards (style)", "GK", True, lambda d: d["AvgDist"], "A"),
    ("gkpk", "Penalty save %", "GK", True, lambda d: d["PKsv"] / d["PKatt_stats_keeper"].where(d["PKatt_stats_keeper"] > 0), "A"),
]
EXKEYS = [e[0] for e in EXTRA]
INDICES = [
    {"key": "ix_build", "label": "Build-up index", "m": ["prgp", "ftp", "prgpd", "sw", "pas"]},
    {"key": "ix_carry", "label": "Ball-carrying index", "m": ["prgc", "prgcd", "cpa", "drb"]},
    {"key": "ix_def", "label": "Defending index", "m": ["tklint", "tklp", "tklw", "lost", "err", "blk", "int"]},
    {"key": "ix_air", "label": "Aerial index", "m": ["aer", "aerw"]},
    {"key": "ix_create", "label": "Chance-creation index", "m": ["xag", "sca", "kp", "ppa", "tb"]},
    {"key": "ix_secure", "label": "Ball-security index", "m": ["dis", "mis"]},
    {"key": "ix_threat", "label": "Goal-threat index", "m": ["npxg", "sh", "pen"]},
]


def pct_rank(s):
    return s.rank(pct=True).mul(100)


def tm_career7(pids):
    """Career totals per bucket (dataset starts 2012/13) + big-game package C (no 80+ goals, no matchday limit)."""
    comp = pd.read_csv(fetch(TM % "competitions", f"{CACHE}/tm_competitions.csv.gz"))
    ctype = dict(zip(comp.competition_id, comp.type))
    cb = {r.competition_id: B.BUCKET.get(r.type, "OT") for r in comp.itertuples()}
    for c, b in (("CL", "UCL"), ("CLQ", "UCL"), ("EL", "UEL"), ("ELQ", "UEL"), ("UCOL", "UEL"), ("ECLQ", "UEL")):
        cb[c] = b
    g = pd.read_csv(fetch(TM % "games", f"{CACHE}/tm_games.csv.gz"),
                    usecols=["game_id", "competition_id", "round", "home_club_id", "home_club_position", "away_club_position"])
    a = pd.read_csv(fetch(TM % "appearances", f"{CACHE}/tm_appearances.csv.gz"),
                    usecols=["game_id", "player_id", "player_club_id", "goals", "assists", "minutes_played"])
    a = a[a.player_id.isin(pids)].merge(g, on="game_id")
    a["b"] = a.competition_id.map(cb).fillna("OT")
    rnd = a["round"].fillna("").str.lower()
    ctyp = a.competition_id.map(ctype)
    opp = np.where(a.player_club_id == a.home_club_id, a.away_club_position, a.home_club_position)
    uefa = a.competition_id.isin(["CL", "EL", "UCOL"])
    a["fin"] = rnd.str.strip().eq("final")
    a["uko"] = uefa & ~rnd.str.contains("group|league phase|qualif") & rnd.str.contains(B.UEFA_KO)
    a["ugr"] = uefa & rnd.str.contains("group|league phase")
    a["t4"] = (ctyp == "domestic_league") & (pd.Series(opp, index=a.index) <= 4)
    a["dsf"] = (ctyp == "domestic_cup") & rnd.str.contains("semi")
    a["nt"] = ctyp == "national_team_competition"
    out = {}
    for pid, d in a.groupby("player_id"):
        by = {b: [int(x.goals.sum()), int(x.assists.sum()), int(len(x))] for b, x in d.groupby("b")}
        o = {"car": [int(d.goals.sum()), int(d.assists.sum()), int(len(d))], "cp": by,
             "bg": {k: [int(d[d[k]].goals.sum()), int(d[d[k]].assists.sum()), int(d[k].sum())]
                    for k in ("fin", "uko", "ugr", "t4", "dsf", "nt")}}
        out[pid] = o
    return out


def speed_table():
    """EA FC 27 (snapshot 2026-09-12, men) first, FC 26 as fallback. Game ratings, NOT measured speed."""
    res = {}
    p27 = f"{FC}/mikedpad_ea-sports-fc27-player-ratings/players.csv"
    p26 = f"{FC}/justdhia_ea-sports-fc-26-player-ratings/ea_fc26_outfield.csv"
    if os.path.exists(p26):
        d = pd.read_csv(p26, low_memory=False)
        d["k"] = d.commonName.fillna(d.firstName + " " + d.lastName).map(norm)
        d["k2"] = (d.firstName + " " + d.lastName).map(norm)
        for kk in ("k2", "k"):
            u = d.drop_duplicates(kk, keep=False)
            for r in u.itertuples():
                res[getattr(r, kk)] = (int(r.sprintSpeed), int(r.acceleration), "FC26")
    if os.path.exists(p27):
        d = pd.read_csv(p27, low_memory=False)
        d = d[d.gender == "Men's Football"].copy()
        d["k"] = d.common_name.fillna(d.first_name + " " + d.last_name).map(norm)
        d["k2"] = (d.first_name + " " + d.last_name).map(norm)
        for kk in ("k2", "k"):
            u = d.drop_duplicates(kk, keep=False)
            for r in u.itertuples():
                if not pd.isna(r.movement_sprint_speed):
                    res[getattr(r, kk)] = (int(r.movement_sprint_speed), int(r.movement_acceleration), "FC27")
    return res


def pre2012(rows):
    """League-only goals/assists/minutes 2000/01-2011/12 for the pool (beridzeg45 dataset; licence 'Other')."""
    p = None
    for root, _, fs in os.walk(H2K):
        for f in fs:
            if f == "standard_stats.csv":
                p = os.path.join(root, f)
    if not p:
        z = [os.path.join(H2K, x) for x in os.listdir(H2K) if x.endswith(".zip")] if os.path.isdir(H2K) else []
        if not z:
            return {}
        zf = zipfile.ZipFile(z[0]); name = [n for n in zf.namelist() if n.endswith("standard_stats.csv")][0]
        d = pd.read_csv(io.BytesIO(zf.read(name)), low_memory=False)
    else:
        d = pd.read_csv(p, low_memory=False)
    pl, ag = "Unnamed: 0_level_0_Player", "Unnamed: 3_level_0_Age"
    d["k"] = d[pl].map(norm)
    d["y"] = pd.to_numeric(d["Season"].astype(str).str[:4], errors="coerce")
    d = d[d.y <= 2011].copy()
    d["y"] = d.y.astype(int)
    d["G"] = pd.to_numeric(d["Performance_Gls"], errors="coerce").fillna(0)
    d["A"] = pd.to_numeric(d["Performance_Ast"], errors="coerce").fillna(0)
    d["M"] = pd.to_numeric(d["Playing Time_Min"].astype(str).str.replace(",", ""), errors="coerce").fillna(0)
    d["age"] = pd.to_numeric(d[ag].astype(str).str[:2], errors="coerce")
    out = {}
    byk = {k: x for k, x in d.groupby("k")}
    for r in rows:
        x = byk.get(norm(r["n"]))
        if x is None or r.get("a") is None:
            continue
        # birth-year sanity: season end year - age must match pool age within 1 year
        born_pool = 2026 - r["a"]
        if x.age.notna().any() and ((x.y + 1 - x.age) - born_pool).abs().median() > 1.5:
            continue
        out[(r["n"], r["c"])] = [int(x.G.sum()), int(x.A.sum()), int(x.M.sum()), int(x.y.nunique())]
    return out


def lineups_fm():
    """Modal starting-XI position multiset per (club, formation), 2025/26 (Transfermarkt)."""
    g = pd.read_csv(fetch(TM % "games", f"{CACHE}/tm_games.csv.gz"),
                    usecols=["game_id", "season", "home_club_id", "away_club_id", "home_club_formation", "away_club_formation",
                             "home_club_name", "away_club_name"])
    g = g[g.season == 2025]
    h = g[["game_id", "home_club_id", "home_club_formation", "home_club_name"]].set_axis(["game_id", "club_id", "fm", "club"], axis=1)
    w = g[["game_id", "away_club_id", "away_club_formation", "away_club_name"]].set_axis(["game_id", "club_id", "fm", "club"], axis=1)
    gm = pd.concat([h, w]).dropna(subset=["fm"])
    gm["fm"] = gm.fm.str.extract(r"(\d(?:-\d)+)")[0]
    gm = gm.dropna(subset=["fm"])
    l = pd.read_csv(fetch(TM % "game_lineups", f"{CACHE}/tm_lineups.csv.gz"), usecols=["game_id", "club_id", "type", "position"], low_memory=False)
    l = l[l.type == "starting_lineup"].merge(gm, on=["game_id", "club_id"])
    short = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "LB", "Right-Back": "RB", "Defensive Midfield": "DM",
             "Central Midfield": "CM", "Attacking Midfield": "AM", "Left Midfield": "LM", "Right Midfield": "RM",
             "Left Winger": "LW", "Right Winger": "RW", "Centre-Forward": "ST", "Second Striker": "SS"}
    out = {}
    for (club, fm, gid), d in l.groupby(["club", "fm", "game_id"]):
        if len(d) != 11:
            continue
        key = tuple(sorted(short.get(p, "?") for p in d.position))
        out.setdefault(club, {}).setdefault(fm, collections.Counter())[key] += 1
    res = {}
    for club, fms in out.items():
        res[club] = {fm: list(c.most_common(1)[0][0]) for fm, c in fms.items() if sum(c.values()) >= 3}
    return res


def tm_league_avgs(tm_players):
    """Goals and assists per 90 for every first-division player in Transfermarkt leagues, 2025/26, per role and league."""
    comp = pd.read_csv(fetch(TM % "competitions", f"{CACHE}/tm_competitions.csv.gz"))
    leagues = comp[comp.type == "domestic_league"].set_index("competition_id").name.to_dict()
    g = pd.read_csv(fetch(TM % "games", f"{CACHE}/tm_games.csv.gz"), usecols=["game_id", "competition_id", "season"])
    g = g[(g.season == 2025) & g.competition_id.isin(leagues)]
    a = pd.read_csv(fetch(TM % "appearances", f"{CACHE}/tm_appearances.csv.gz"),
                    usecols=["game_id", "player_id", "goals", "assists", "minutes_played"]).merge(g, on="game_id")
    s = a.groupby(["player_id", "competition_id"]).agg(G=("goals", "sum"), A=("assists", "sum"), M=("minutes_played", "sum")).reset_index()
    s = s[s.M >= 900]
    role = tm_players.drop_duplicates("player_id").set_index("player_id").sub_position.map(ROLE7)
    s["rg"] = s.player_id.map(role)
    s = s.dropna(subset=["rg"])
    s["g90"], s["a90"] = s.G / (s.M / 90), s.A / (s.M / 90)
    res = {}
    for rg, d in s.groupby("rg"):
        res[rg] = {"ALL": [round(float(d.g90.mean()), 3), round(float(d.a90.mean()), 3), int(len(d))]}
        for c, x in d.groupby("competition_id"):
            if len(x) >= 15:
                res[rg][leagues[c]] = [round(float(x.g90.mean()), 3), round(float(x.a90.mean()), 3), int(len(x))]
    return res


def main():
    f25 = kaggle_csv("2025-2026"); f24 = kaggle_csv("2024-2025")
    tm = pd.read_csv(fetch(TM % "players", f"{CACHE}/tm_players.csv.gz"))
    tm_players = tm.copy()
    tm_all = tm[tm.last_season >= 2024].copy()
    tm = tm[tm.last_season >= 2025]
    for d, c in ((f25, "Player"), (f24, "Player"), (tm, "name"), (tm_all, "name")):
        d["k"] = d[c].map(norm)
    p = f24[(f24.Min >= 900)].copy()
    p["g"] = p.Pos.str[:2]
    tmall_u = tm_all.drop_duplicates("k", keep=False).set_index("k")
    p["rg"] = p.k.map(lambda k: ROLE7.get(tmall_u.at[k, "sub_position"]) if k in tmall_u.index else None)
    p["rk"] = p.rg.fillna(p.g)
    pcols, lcols = {}, {}
    for key, _, grp, hib, fn in METRICS + [e[:5] for e in EXTRA]:
        v = fn(p).replace([np.inf, -np.inf], np.nan)
        v = v.where(p.g.isin(grp.split()))
        p[key] = v
        r = p.groupby("rk")[key].rank(pct=True).mul(100)
        p["p_" + key] = (r if hib else 100 - r).round()
        r2 = p.groupby(["Comp", "rk"])[key].rank(pct=True).mul(100)
        p["l_" + key] = (r2 if hib else 100 - r2).round()
    p = p.drop_duplicates("k", keep=False).set_index("k")
    tmu = tm.drop_duplicates("k", keep=False).set_index("k")
    feats = B.tm_features(fetch)
    base = f25[(f25.Min >= 900)].copy()
    nm = len(METRICS)
    rows = []
    for _, r in base.iterrows():
        k = r.k; t = tmu.loc[k] if k in tmu.index else None
        has = k in p.index
        def pick(prefix, rnd=None):
            out = []
            for m in METRICS:
                x = p.at[k, prefix + m[0]] if has else np.nan
                out.append(None if pd.isna(x) else (int(x) if rnd is None else round(float(x), rnd)))
            return out
        pm, lp, rw = pick("p_"), pick("l_"), pick("", 3)
        ce = None
        if t is not None and isinstance(t.contract_expiration_date, str):
            ce = int(t.contract_expiration_date[:4])
        row = {
            "_k": k,
            "n": r.Player, "c": r.Squad, "lg": LG.get(r.Comp, r.Comp), "g": str(r.Pos)[:2],
            "a": None if pd.isna(r.Age) else int(r.Age), "m": int(r.Min),
            "pos": None if t is None else t.sub_position,
            "rg": None if t is None else ROLE7.get(t.sub_position),
            "f": None if t is None or pd.isna(t.foot) else t.foot,
            "h": None if t is None or pd.isna(t.height_in_cm) else int(t.height_in_cm),
            "v": None if t is None or pd.isna(t.market_value_in_eur) else int(t.market_value_in_eur),
            "ce": ce, "pm": pm, "lp": lp, "rw": rw,
            "cap": None if t is None or pd.isna(t.international_caps) else int(t.international_caps),
            "ngl": None if t is None or pd.isna(t.international_goals) else int(t.international_goals),
            "nat": None if t is None or pd.isna(t.country_of_citizenship) else t.country_of_citizenship,
            "m24": int(p.at[k, "Min"]) if has else None,
            "pid": None if t is None else int(t.player_id),
            "cn": None if t is None or pd.isna(t.current_club_name) else t.current_club_name}
        if not any(x is not None for x in pm):
            row["pm"] = row["lp"] = row["rw"] = None
        if t is not None and int(t.player_id) in feats:
            row.update(feats[int(t.player_id)])
        rows.append(row)
    # goals / assists per 90 (2025/26, Transfermarkt): percentile inside role, league-level percentile and raw
    for key in ("gp90", "ap90"):
        src = "g25" if key == "gp90" else "a25"
        for r in rows:
            if r["pm"] is None:
                r["pm"] = [None] * nm; r["lp"] = [None] * nm; r["rw"] = [None] * nm
            r["pm"].append(None); r["lp"].append(None); r["rw"].append(None)
        for by, tgt in ((lambda r: r["rg"] or r["g"], "pm"), (lambda r: (r["lg"], r["rg"] or r["g"]), "lp")):
            grp = {}
            for r in rows:
                if r.get(src) is not None and r["g"] != "GK":
                    grp.setdefault(by(r), []).append(r)
            for gname, rs in grp.items():
                vals = sorted(x[src] / (x["m"] / 90) for x in rs)
                for r in rs:
                    v = r[src] / (r["m"] / 90); lo = sum(1 for x in vals if x < v); eq = sum(1 for x in vals if x == v)
                    r[tgt][-1] = int(round((lo + (eq - 1) / 2) / max(1, len(vals) - 1) * 100))
        for r in rows:
            if r.get(src) is not None and r["g"] != "GK":
                r["rw"][-1] = round(r[src] / (r["m"] / 90), 3)
    # careers, transfers, speed, pre-2012
    pidset = {r["pid"] for r in rows if r.get("pid")}
    car = tm_career7(pidset)
    trmap, trdf = B.transfers_2627(fetch)
    spd = speed_table()
    pre = pre2012(rows)
    for r in rows:
        pid = r.get("pid")
        if pid in car: r.update(car[pid])
        if pid in trmap: r["tr"] = trmap[pid]
        k = norm(r["n"])
        s = spd.get(k)
        r["sp"] = list(s) if s else None
        if (r["n"], r["c"]) in pre: r["pre"] = pre[(r["n"], r["c"])]
        r["d"] = 1 if r["m24"] is not None else 0
    # speed percentiles (game rating) inside role -> appended as metrics spd/acc
    for ii, key in ((0, "spd"), (1, "acc")):
        for r in rows:
            r["pm"] = r["pm"] or [None] * (nm + 2 + ii); r["lp"] = r["lp"] or [None] * (nm + 2 + ii); r["rw"] = r["rw"] or [None] * (nm + 2 + ii)
            r["pm"].append(None); r["lp"].append(None); r["rw"].append(r["sp"][ii] if r["sp"] else None)
        for by, tgt in ((lambda r: r["rg"] or r["g"], "pm"), (lambda r: (r["lg"], r["rg"] or r["g"]), "lp")):
            gp = {}
            for r in rows:
                if r["sp"] and r["g"] != "GK": gp.setdefault(by(r), []).append(r)
            for gname, rs in gp.items():
                vals = sorted(x["sp"][ii] for x in rs)
                for r in rs:
                    v = r["sp"][ii]; lo = sum(1 for x in vals if x < v); eq = sum(1 for x in vals if x == v)
                    r[tgt][-1] = int(round((lo + (eq - 1) / 2) / max(1, len(vals) - 1) * 100))
    # extra metrics appended after spd/acc (positions of earlier metrics do not move)
    for ei, (ekey, _, _, ehib, _, _) in enumerate(EXTRA):
        L = nm + 4 + ei
        for r in rows:
            r["pm"] = r["pm"] or [None] * L; r["lp"] = r["lp"] or [None] * L; r["rw"] = r["rw"] or [None] * L
            kk = r["_k"]; ok = kk in p.index
            for arr, pre_, rnd in ((r["pm"], "p_", None), (r["lp"], "l_", None), (r["rw"], "", 3)):
                x = p.at[kk, pre_ + ekey] if ok else np.nan
                arr.append(None if pd.isna(x) else (int(x) if rnd is None else round(float(x), rnd)))
    for r in rows:
        r.pop("_k", None)
    # metric applicability per role: >=60% of the role's players have a value
    keys = [m[0] for m in METRICS] + ["gp90", "ap90", "spd", "acc"] + EXKEYS
    rm = {}
    for role in ("GK", "CB", "FB", "DM", "CM", "AM", "W", "ST"):
        rs = [r for r in rows if r["rg"] == role and r["pm"] and r["d"] == 1]
        if not rs: continue
        rm[role] = [k for i, k in enumerate(keys) if sum(1 for r in rs if r["pm"][i] is not None) / len(rs) >= 0.6]
    metrics = [{"key": m[0], "label": m[1], "g": m[2].split(), "hib": bool(m[3]), "src": "FBref 2024/25"} for m in METRICS] + [
        {"key": "gp90", "label": "Goals /90 (2025/26)", "g": ["DF", "MF", "FW"], "hib": True, "src": "Transfermarkt 2025/26"},
        {"key": "ap90", "label": "Assists /90 (2025/26)", "g": ["DF", "MF", "FW"], "hib": True, "src": "Transfermarkt 2025/26"},
        {"key": "spd", "label": "Sprint speed (game rating)", "g": ["DF", "MF", "FW"], "hib": True, "src": "EA FC 27 / FC 26 rating (game, not measured)"},
        {"key": "acc", "label": "Acceleration (game rating)", "g": ["DF", "MF", "FW"], "hib": True, "src": "EA FC 27 / FC 26 rating (game, not measured)"}] + [
        {"key": e[0], "label": e[1], "g": e[2].split(), "hib": bool(e[3]), "src": "FBref 2024/25", "x": 1} for e in EXTRA]
    for m_ in metrics:
        if m_["key"] == "gkpas":   # FBref keeper_adv Cmp% is the LAUNCHED (>40 yd) pass completion, not all passes
            m_["label"] = "Launched (long) pass accuracy %"
    meta = {"metrics": metrics, "roleMetrics": rm, "indices": INDICES, "season_basic": "2025/26", "season_deep": "2024/25",
            "speed_note": "EA FC 27 (snapshot 2026-09-12) with FC 26 as fallback; game rating, not measured speed",
            "tmAvg": tm_league_avgs(tm_players), "lineups": lineups_fm(),
            "sources": {"attributes": "Transfermarkt (CC0)", "basic": "FBref 2025/26", "deep": "FBref 2024/25",
                        "pre2012": "Kaggle beridzeg45/top-league-footballer-stats-2000-2023-seasons (licence: Other; league only, 7 leagues)"}}
    fees = {}
    for r in rows:
        if r.get("tr") and r["tr"]["fee"] and r["rg"]: fees.setdefault(r["rg"], []).append(r["tr"]["fee"])
    meta["fees"] = {k: {"n": len(v), "med": int(np.median(v)), "p25": int(np.percentile(v, 25)), "p75": int(np.percentile(v, 75))} for k, v in fees.items() if len(v) >= 5}
    json.dump({f"{r['n']}|{r['c']}": r.get("pid") for r in rows}, open(OUT + ".pid.json", "w"), ensure_ascii=False)
    for r in rows: r.pop("pid", None)
    json.dump({"meta": meta, "players": rows}, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(rows), "players;", sum(1 for x in rows if x["d"]), "deep;", sum(1 for x in rows if x.get("pre")), "with pre-2012;",
          sum(1 for x in rows if x["sp"]), "with speed;", collections.Counter(r["rg"] for r in rows))


if __name__ == "__main__":
    main()
