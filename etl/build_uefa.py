"""Clubs that played in the 2025/26 UEFA club competitions (Transfermarkt CC0 games table).
Usage: python build_uefa.py <cache_dir> <out.json>
Output: {"CL": [club names], "EL": [...], "UCOL": [...]} (league phase and knockouts, no qualifying rounds)."""
import sys, json
import pandas as pd
cache, out = sys.argv[1], sys.argv[2]
g = pd.read_csv(f"{cache}/games.csv.gz", usecols=["competition_id", "season", "home_club_id", "away_club_id"])
cl = pd.read_csv(f"{cache}/clubs.csv.gz", usecols=["club_id", "name"]).set_index("club_id").name
res = {}
for comp in ("CL", "EL", "UCOL"):
    x = g[(g.season == 2025) & (g.competition_id == comp)]
    ids = set(x.home_club_id) | set(x.away_club_id)
    res[comp] = sorted({cl[i] for i in ids if i in cl.index})
json.dump(res, open(out, "w"), ensure_ascii=False)
print({k: len(v) for k, v in res.items()})
