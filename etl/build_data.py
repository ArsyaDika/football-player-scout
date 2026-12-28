"""Build players.json for the Team Needs Engine.
Sources (real statistics, no game ratings):
  - FBref 2025/26 via Kaggle hubertsidorowicz/football-players-stats-2025-2026 (basic stats, minutes)
  - FBref 2024/25 via Kaggle hubertsidorowicz/football-players-stats-2024-2025 (full Opta stats)
  - Transfermarkt datasets (dcaribou, CC0): foot, height, market value, contract, sub-position
Output keeps only derived percentiles + public attributes (licence option A), no raw FBref counts.
Usage: python build_data.py [cache_dir] [out_json]
"""
import sys, os, json, re, unicodedata, subprocess, zipfile, io
import pandas as pd, numpy as np

CACHE = sys.argv[1] if len(sys.argv) > 1 else "cache"
OUT = sys.argv[2] if len(sys.argv) > 2 else "players.json"
KAGGLE = "https://www.kaggle.com/api/v1/datasets/download/hubertsidorowicz/football-players-stats-%s"
TM = "https://pub-e682421888d945d684bcae8890b0ec20.r2.dev/data/%s.csv.gz"

def fetch(url, path):
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        subprocess.run(["curl", "-sL", "-m", "180", "-o", path, url], check=True)
    return path

def kaggle_csv(season):
    z = fetch(KAGGLE % season, f"{CACHE}/fbref_{season}.zip")
    with zipfile.ZipFile(z) as zf:
        name = [n for n in zf.namelist() if n.startswith("players_data-")][0]
        return pd.read_csv(io.BytesIO(zf.read(name)))

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", "", s).strip()

# key, label, applies-to groups, higher-is-better, formula on the 2024/25 table
def _pg(c): return lambda d: d[c] / d["90s"]
METRICS = [
    ("tklint", "Tackles + interceptions /90", "DF MF", True, lambda d: d["Tkl+Int"] / d["90s"]),
    ("clr", "Clearances /90", "DF", True, _pg("Clr")),
    ("aer", "Aerial duels won %", "DF MF FW", True, lambda d: d["Won%"]),
    ("pas", "Pass completion %", "DF MF", True, lambda d: d["Cmp%"]),
    ("prgp", "Progressive passes /90", "DF MF FW", True, _pg("PrgP")),
    ("prgc", "Progressive carries /90", "DF MF FW", True, _pg("PrgC")),
    ("ftp", "Passes into final third /90", "DF MF", True, _pg("1/3")),
    ("npxg", "Non-penalty xG /90", "MF FW", True, _pg("npxG")),
    ("xag", "Expected assisted goals /90", "DF MF FW", True, _pg("xAG")),
    ("sca", "Shot-creating actions /90", "DF MF FW", True, lambda d: d["SCA90"]),
    ("sh", "Shots /90", "MF FW", True, lambda d: d["Sh/90"]),
    ("drb", "Successful dribbles /90", "DF MF FW", True, _pg("Succ")),
    ("rec", "Ball recoveries /90", "DF MF", True, _pg("Recov")),
    ("blk", "Blocks /90", "DF", True, _pg("Blocks_stats_defense")),
    ("int", "Interceptions /90", "DF MF", True, _pg("Int")),
    ("kp", "Key passes /90", "MF FW", True, _pg("KP")),
    ("crs", "Crosses /90", "DF MF FW", True, _pg("Crs")),
    ("pen", "Touches in opposition box /90", "MF FW", True, _pg("Att Pen")),
    ("tklp", "Tackle success %", "DF MF", True, lambda d: d["Tkl%"]),
    ("dis", "Ball security (fewer times dispossessed)", "DF MF FW", False, _pg("Dis")),
    ("save", "Save %", "GK", True, lambda d: d["Save%"]),
    ("psxg", "Post-shot xG minus goals conceded /90", "GK", True, lambda d: d["/90"]),
    ("cs", "Clean sheet %", "GK", True, lambda d: d["CS%"]),
    ("stp", "Crosses stopped %", "GK", True, lambda d: d["Stp%"]),
    ("opa", "Sweeper actions outside box /90", "GK", True, lambda d: d["#OPA/90"]),
    ("gkpas", "Passing accuracy %", "GK", True, lambda d: d["Cmp%_stats_keeper_adv"]),
]
ROLE = {"Goalkeeper": "GK", "Centre-Back": "CB", "Left-Back": "FB", "Right-Back": "FB",
        "Defensive Midfield": "DM", "Central Midfield": "CM", "Attacking Midfield": "AM",
        "Left Midfield": "AM", "Right Midfield": "AM", "Left Winger": "AM", "Right Winger": "AM",
        "Centre-Forward": "ST", "Second Striker": "ST"}
LG = {"eng Premier League": "Premier League", "es La Liga": "La Liga", "it Serie A": "Serie A",
      "de Bundesliga": "Bundesliga", "fr Ligue 1": "Ligue 1"}


def tm_features(fetch_fn):
    """Per Transfermarkt player_id: goals/assists/cards, availability, versatility, value trend (CC0 data)."""
    comp = pd.read_csv(fetch_fn(TM % "competitions", f"{CACHE}/tm_competitions.csv.gz"))
    leagues = set(comp[comp.type == "domestic_league"].competition_id)
    g = pd.read_csv(fetch_fn(TM % "games", f"{CACHE}/tm_games.csv.gz"), usecols=["game_id", "competition_id", "season", "home_club_id", "away_club_id"])
    g = g[g.competition_id.isin(leagues) & g.season.isin([2023, 2024, 2025])]
    per = pd.concat([g[["competition_id", "season", "home_club_id"]].rename(columns={"home_club_id": "c"}),
                     g[["competition_id", "season", "away_club_id"]].rename(columns={"away_club_id": "c"})])
    poss = per.groupby(["competition_id", "season", "c"]).size().groupby(["competition_id", "season"]).max()
    a = pd.read_csv(fetch_fn(TM % "appearances", f"{CACHE}/tm_appearances.csv.gz"),
                    usecols=["game_id", "player_id", "goals", "assists", "minutes_played", "yellow_cards", "red_cards"])
    a = a.merge(g[["game_id", "competition_id", "season"]], on="game_id")
    out = {}
    for pid, d in a.groupby("player_id"):
        o = {}
        av = []
        for s in (2023, 2024, 2025):
            x = d[d.season == s]
            if x.empty: av.append(None); continue
            possible = sum(poss.get((c, s), 0) for c in x.competition_id.unique()[:1]) * 90 or 1
            av.append(int(min(100, round(x.minutes_played.sum() / possible * 100))))
            if s == 2025:
                o.update(g25=int(x.goals.sum()), a25=int(x.assists.sum()), y25=int(x.yellow_cards.sum()), r25=int(x.red_cards.sum()))
        o["av"] = av; out[pid] = o
    l = pd.read_csv(fetch_fn(TM % "game_lineups", f"{CACHE}/tm_lineups.csv.gz"), usecols=["game_id", "player_id", "type", "position"], low_memory=False)
    l = l[l.type == "starting_lineup"].merge(g[g.season == 2025][["game_id"]], on="game_id")
    l["role"] = l.position.map(ROLE)
    for pid, d in l.dropna(subset=["role"]).groupby("player_id"):
        c = d.role.value_counts(); tot = int(c.sum())
        roles = [r for r, n in c.items() if n >= 3 and n / tot >= 0.10]
        out.setdefault(pid, {})["vers"] = roles
    v = pd.read_csv(fetch_fn(TM % "player_valuations", f"{CACHE}/tm_valuations.csv.gz"))
    v["date"] = pd.to_datetime(v.date)
    for pid, d in v.sort_values("date").groupby("player_id"):
        last = d.iloc[-1]; ref = d[d.date <= last.date - pd.Timedelta(days=365)]
        if len(ref) and ref.iloc[-1].market_value_in_eur > 0:
            out.setdefault(pid, {})["vt"] = int(round((last.market_value_in_eur / ref.iloc[-1].market_value_in_eur - 1) * 100))
    return out


BUCKET = {"domestic_league": "LG", "domestic_cup": "DC", "national_team_competition": "NT"}
UEFA_KO = re.compile(r"last 16|quarter|semi|final|knockout|intermediate|play", re.I)

def tm_career(fetch_fn, pids):
    """Career (dataset starts 2012/13): totals per competition bucket and big-game contributions."""
    comp = pd.read_csv(fetch_fn(TM % "competitions", f"{CACHE}/tm_competitions.csv.gz"))
    cb = {r.competition_id: BUCKET.get(r.type, "OT") for r in comp.itertuples()}
    for c, b in (("CL", "UCL"), ("CLQ", "UCL"), ("EL", "UEL"), ("ELQ", "UEL"), ("UCOL", "UEL"), ("ECLQ", "UEL")): cb[c] = b
    ctype = dict(zip(comp.competition_id, comp.type))
    g = pd.read_csv(fetch_fn(TM % "games", f"{CACHE}/tm_games.csv.gz"),
                    usecols=["game_id", "competition_id", "round", "home_club_id", "home_club_position", "away_club_position"])
    a = pd.read_csv(fetch_fn(TM % "appearances", f"{CACHE}/tm_appearances.csv.gz"),
                    usecols=["game_id", "player_id", "player_club_id", "goals", "assists", "minutes_played"])
    a = a[a.player_id.isin(pids)].merge(g, on="game_id")
    a["b"] = a.competition_id.map(cb).fillna("OT")
    opp_pos = np.where(a.player_club_id == a.home_club_id, a.away_club_position, a.home_club_position)
    md = pd.to_numeric(a["round"].str.extract(r"^(\d+)\.")[0], errors="coerce")
    a["fin"] = a["round"].str.strip().str.lower().eq("final")
    a["ko"] = a.competition_id.isin(["CL", "EL", "UCOL"]) & a["round"].str.contains(UEFA_KO) & ~a["round"].str.contains("group", case=False)
    a["t4"] = (a.competition_id.map(ctype) == "domestic_league") & (opp_pos <= 4) & (md >= 10)
    ev = pd.read_csv(fetch_fn(TM % "game_events", f"{CACHE}/tm_events.csv.gz"), usecols=["game_id", "minute", "type", "player_id"])
    ev = ev[(ev.type == "Goals") & ev.player_id.isin(pids) & (ev.minute >= 80)]
    late = ev.groupby("player_id").size()
    out = {}
    for pid, d in a.groupby("player_id"):
        by = {}
        for b, x in d.groupby("b"):
            by[b] = [int(x.goals.sum()), int(x.assists.sum()), int(len(x))]
        o = {"car": [int(d.goals.sum()), int(d.assists.sum()), int(len(d))], "cp": by,
             "bg": {k: [int(d[d[k]].goals.sum()), int(d[d[k]].assists.sum())] for k in ("fin", "ko", "t4")}}
        o["bg"]["late"] = int(late.get(pid, 0))
        out[pid] = o
    return out

def transfers_2627(fetch_fn):
    t = pd.read_csv(fetch_fn(TM % "transfers", f"{CACHE}/tm_transfers.csv.gz"))
    t = t[t.transfer_season == "26/27"].sort_values("transfer_date")
    return {int(r.player_id): {"f": r.from_club_name, "t": r.to_club_name,
            "fee": None if pd.isna(r.transfer_fee) else int(r.transfer_fee), "d": str(r.transfer_date)[:10]}
            for r in t.itertuples()}, t

def fc25_speed(fetch_fn):
    z = fetch_fn("https://www.kaggle.com/api/v1/datasets/download/nyagami/ea-sports-fc-25-database-ratings-and-stats", f"{CACHE}/fc25.zip")
    with zipfile.ZipFile(z) as zf:
        d = pd.read_csv(io.BytesIO(zf.read("male_players.csv")), low_memory=False)
    d["k"] = d.Name.map(norm)
    d = d.drop_duplicates("k", keep=False).set_index("k")
    return d[["Sprint Speed", "Acceleration"]]

def main():
    f25 = kaggle_csv("2025-2026"); f24 = kaggle_csv("2024-2025")
    tm = pd.read_csv(fetch(TM % "players", f"{CACHE}/tm_players.csv.gz"))
    tm_all = tm[tm.last_season >= 2024].copy()
    tm = tm[tm.last_season >= 2025]
    for d, c in ((f25, "Player"), (f24, "Player"), (tm, "name"), (tm_all, "name")):
        d["k"] = d[c].map(norm)
    # 2024/25 percentiles inside position group (min 900 min)
    p = f24[(f24.Min >= 900)].copy()
    p["g"] = p.Pos.str[:2]
    tmall_u = tm_all.drop_duplicates("k", keep=False).set_index("k")
    p["rg"] = p.k.map(lambda k: ROLE.get(tmall_u.at[k, "sub_position"]) if k in tmall_u.index else None)
    p["rk"] = p.rg.fillna(p.g)
    for key, _, grp, hib, fn in METRICS:
        v = fn(p).replace([np.inf, -np.inf], np.nan)
        v = v.where(p.g.isin(grp.split()))
        p[key] = v
        r = p.groupby("rk")[key].rank(pct=True).mul(100)
        p["p_" + key] = (r if hib else 100 - r).round()
    p = p.drop_duplicates("k", keep=False).set_index("k")
    tmu = tm.drop_duplicates("k", keep=False).set_index("k")
    feats = tm_features(fetch)
    base = f25[(f25.Min >= 900)].copy()
    rows = []
    for _, r in base.iterrows():
        k = r.k; t = tmu.loc[k] if k in tmu.index else None
        pm = [None if (k not in p.index or pd.isna(p.at[k, "p_" + m[0]])) else int(p.at[k, "p_" + m[0]]) for m in METRICS]
        ce = None
        if t is not None and isinstance(t.contract_expiration_date, str):
            ce = int(t.contract_expiration_date[:4])
        rows.append({
            "n": r.Player, "c": r.Squad, "lg": LG.get(r.Comp, r.Comp), "g": str(r.Pos)[:2],
            "a": None if pd.isna(r.Age) else int(r.Age), "m": int(r.Min),
            "pos": None if t is None else t.sub_position,
            "rg": None if t is None else ROLE.get(t.sub_position),
            "f": None if t is None or pd.isna(t.foot) else t.foot,
            "h": None if t is None or pd.isna(t.height_in_cm) else int(t.height_in_cm),
            "v": None if t is None or pd.isna(t.market_value_in_eur) else int(t.market_value_in_eur),
            "ce": ce, "pm": pm if any(x is not None for x in pm) else None,
            "cap": None if t is None or pd.isna(t.international_caps) else int(t.international_caps),
            "nat": None if t is None or pd.isna(t.country_of_citizenship) else t.country_of_citizenship,
            "m24": int(p.at[k, "Min"]) if k in p.index else None,
            "pid": None if t is None else int(t.player_id),
            "cn": None if t is None or pd.isna(t.current_club_name) else t.current_club_name})
        if t is not None and int(t.player_id) in feats:
            rows[-1].update(feats[int(t.player_id)])
    # Basic per-90 production for EVERY player (Transfermarkt league games, 2025/26)
    grp = {}
    for r in rows:
        r["pm"] = r["pm"] if r["pm"] else [None] * len(METRICS)
        if r.get("g25") is not None and r["g"] != "GK":
            grp.setdefault(r["rg"] or r["g"], []).append(r)
    for key, getter in (("gp90", lambda r: r["g25"] / (r["m"] / 90)), ("ap90", lambda r: r["a25"] / (r["m"] / 90))):
        for r in rows: r["pm"].append(None)
        for g, rs in grp.items():
            vals = sorted(getter(r) for r in rs)
            for r in rs:
                v = getter(r); lo = sum(1 for x in vals if x < v); eq = sum(1 for x in vals if x == v)
                r["pm"][-1] = int(round((lo + (eq - 1) / 2) / max(1, len(vals) - 1) * 100))
    for r in rows:
        r["d"] = 1 if r["m24"] is not None else 0
    # careers, 2026/27 transfers, game-rating speed (proxy, clearly labelled in UI)
    pidset = {r["pid"] for r in rows if r.get("pid")}
    car = tm_career(fetch, pidset)
    trmap, trdf = transfers_2627(fetch)
    spd = fc25_speed(fetch)
    for r in rows:
        pid = r.get("pid")
        if pid in car: r.update(car[pid])
        if pid in trmap: r["tr"] = trmap[pid]
        k = norm(r["n"])
        r["sp"] = [int(spd.at[k, "Sprint Speed"]), int(spd.at[k, "Acceleration"])] if k in spd.index else None
    for ii, key in ((0, "spd"), (1, "acc")):
        for r in rows: r["pm"].append(None)
        gp = {}
        for r in rows:
            if r["sp"] and r["g"] != "GK": gp.setdefault(r["rg"] or r["g"], []).append(r)
        for gname, rs in gp.items():
            vals = sorted(x["sp"][ii] for x in rs)
            for r in rs:
                v = r["sp"][ii]; lo = sum(1 for x in vals if x < v); eq = sum(1 for x in vals if x == v)
                r["pm"][-1] = int(round((lo + (eq - 1) / 2) / max(1, len(vals) - 1) * 100))
    meta = {"metrics": [{"key": m[0], "label": m[1], "g": m[2].split(), "src": "FBref 2024/25"} for m in METRICS] + [
        {"key": "gp90", "label": "Goals per 90 (2025/26)", "g": ["DF", "MF", "FW"], "src": "Transfermarkt 2025/26"},
        {"key": "ap90", "label": "Assists per 90 (2025/26)", "g": ["DF", "MF", "FW"], "src": "Transfermarkt 2025/26"},
        {"key": "spd", "label": "Sprint speed (game rating)", "g": ["DF", "MF", "FW"], "src": "EA FC 25 rating (game, not measured)"},
        {"key": "acc", "label": "Acceleration (game rating)", "g": ["DF", "MF", "FW"], "src": "EA FC 25 rating (game, not measured)"}],
            "season_basic": "2025/26", "season_deep": "2024/25",
            "sources": {"attributes": "Transfermarkt (CC0)", "basic": "FBref 2025/26", "deep": "FBref 2024/25"}}
    fees = {}
    for r in rows:
        if r.get("tr") and r["tr"]["fee"] and r["rg"]: fees.setdefault(r["rg"], []).append(r["tr"]["fee"])
    meta["fees"] = {k: {"n": len(v), "med": int(np.median(v)), "p25": int(np.percentile(v, 25)), "p75": int(np.percentile(v, 75))} for k, v in fees.items() if len(v) >= 5}
    meta["fees_note"] = "Fees of Big-5 players (2025/26 pool) who moved in the 2026/27 window, Transfermarkt"
    json.dump({f"{r['n']}|{r['c']}": r.get("pid") for r in rows}, open(sys.argv[2] + ".pid.json", "w"), ensure_ascii=False)
    for r in rows: r.pop("pid", None)
    json.dump({"meta": meta, "players": rows}, open(OUT, "w"), ensure_ascii=False, separators=(",", ":"))
    print(len(rows), "players;", sum(1 for x in rows if x["d"]), "with deep metrics;",
          sum(1 for x in rows if x["f"]), "with foot")

if __name__ == "__main__":
    main()
