"""Career index (real data only): Transfermarkt CC0 appearances since 2012/13 (club games).
Usage: build_career.py <cache> <players_v7.json> <pid.json> <others.json> <out career.json>
Output: {tm_player_id: {key: value}} for every pool player (Big-5 deep pool + other leagues).
Club competitions only (national-team games are excluded from per-90 and season counts)."""
import json, sys
import numpy as np, pandas as pd

C, PV, PID, OTH, OUT = sys.argv[1:6]
pids = set(json.load(open(PID)).values()) | {p["pid"] for p in json.load(open(OTH)) if p.get("pid")}
g = pd.read_csv(f"{C}/tm_games.csv.gz", usecols=["game_id", "season", "competition_type"])
g = g[(g.season >= 2012) & (g.competition_type != "national_team_competition")]
a = pd.read_csv(f"{C}/tm_appearances.csv.gz", usecols=["game_id", "player_id", "player_club_id", "goals", "assists", "minutes_played", "yellow_cards"])
a = a[a.player_id.isin(pids)].merge(g[["game_id", "season"]], on="game_id")
LAST = int(g.season.max())
out = {}
for pid, d in a.groupby("player_id"):
    s = d.groupby("season").agg(y=("yellow_cards", "sum"), m=("minutes_played", "sum"), g=("goals", "sum"), a=("assists", "sum"))
    tot = float(s.m.sum())
    r = {"cmin": int(tot), "sn": int((s.m >= 900).sum()), "s15": int((s.m >= 1500).sum()), "cl": int(d.player_club_id.nunique()),
         "yrs": int(LAST - s.index.min() + 1)}
    if tot >= 900:
        r["yc"] = round(float(s.y.sum() / tot * 90), 3)
        r["cga"] = round(float((s.g.sum() + s.a.sum()) / tot * 90), 3)
        r["cg"] = round(float(s.g.sum() / tot * 90), 3)
    q = s[s.m >= 900]
    if len(q):
        ga = (q.g + q.a) / q.m * 90
        r["bga"] = round(float(ga.max()), 3)
        if len(q) >= 3: r["sdga"] = round(float(ga.std(ddof=0)), 3)
    st = 0
    for y in range(LAST, 2011, -1):                      # streak of seasons >=1500 min ending in the latest season played
        if y in s.index and s.m[y] >= 1500: st += 1
        elif st or y == LAST: break
    r["st15"] = st
    out[int(pid)] = r
json.dump(out, open(OUT, "w"), separators=(",", ":"))
print(len(out), "players;", sum("cga" in x for x in out.values()), "with career g+a/90;", sum("yc" in x for x in out.values()), "with yellow-card rate")
