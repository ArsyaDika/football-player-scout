"""Basic-data tier: players in the other first-division leagues of the Transfermarkt dataset (outside the Big-5 pool).
Usage: python build_other_leagues.py <cache_dir> <players_v7.json> <players_v7.json.pid.json> <fc_dir> <out.json> [min_minutes]
Fields: attributes, value, 2025/26 league minutes/goals/assists, game-rating speed (FC27), team results with/without (reuses build_wowy on request).
Percentiles for goals/90 and assists/90 are placed on the SAME-ROLE Top-5 distribution so they stay comparable with the pool. d = 2 marks 'basic data only'."""
import sys, json, re, unicodedata, os, glob, zipfile, io
import numpy as np, pandas as pd
C, PJ, PID, FC, OUT = sys.argv[1:6]; MINM = int(sys.argv[6]) if len(sys.argv) > 6 else 1200
D = json.load(open(PJ)); pid = json.load(open(PID)); M = D['meta']; P = D['players']
inpool = {v for v in pid.values() if v}
ROLE = {'Centre-Back': 'CB', 'Left-Back': 'FB', 'Right-Back': 'FB', 'Defensive Midfield': 'DM', 'Central Midfield': 'CM', 'Attacking Midfield': 'AM',
        'Left Winger': 'W', 'Right Winger': 'W', 'Left Midfield': 'W', 'Right Midfield': 'W', 'Centre-Forward': 'ST', 'Second Striker': 'ST'}
comp = pd.read_csv(f'{C}/tm_competitions.csv.gz'); lg = comp[comp.type == 'domestic_league'].set_index('competition_id')
ap = pd.read_csv(f'{C}/tm_appearances.csv.gz', usecols=['player_id', 'date', 'competition_id', 'goals', 'assists', 'minutes_played', 'player_club_id'])
ap = ap[(ap.date >= '2025-07-01') & ap.competition_id.isin(lg.index)]
agg = ap.groupby('player_id').agg(m=('minutes_played', 'sum'), g=('goals', 'sum'), a=('assists', 'sum'), comp=('competition_id', lambda s: s.value_counts().index[0]))
agg = agg[(agg.m >= MINM) & ~agg.index.isin(inpool)]
pl = pd.read_csv(f'{C}/tm_players.csv.gz').set_index('player_id')
agg = agg.join(pl, how='inner'); agg['rg'] = agg.sub_position.map(ROLE); agg = agg.dropna(subset=['rg'])
keys = [m['key'] for m in M['metrics']]; KI = {k: i for i, k in enumerate(keys)}
ref = {}
for role in ('CB', 'FB', 'DM', 'CM', 'AM', 'W', 'ST'):
    rs = [p for p in P if p['rg'] == role and p.get('rw') and p['rw'][KI['gp90']] is not None]
    ref[role] = (sorted(p['rw'][KI['gp90']] for p in rs), sorted(p['rw'][KI['ap90']] for p in rs if p['rw'][KI['ap90']] is not None))
def pct(vals, v):
    if not vals: return None
    lo = sum(1 for x in vals if x < v); eq = sum(1 for x in vals if x == v)
    return int(round((lo + (eq - 1) / 2) / max(1, len(vals) - 1) * 100))
def nm(s): return re.sub(r'[^a-z ]', '', unicodedata.normalize('NFKD', str(s)).encode('ascii', 'ignore').decode().lower()).strip()

def speed_table():
    res = {}
    p26 = f"{FC}/justdhia_ea-sports-fc-26-player-ratings/ea_fc26_outfield.csv"; p27 = f"{FC}/mikedpad_ea-sports-fc27-player-ratings/players.csv"
    if os.path.exists(p26):
        d = pd.read_csv(p26, low_memory=False); d["k"] = d.commonName.fillna(d.firstName + " " + d.lastName).map(nm); d["k2"] = (d.firstName + " " + d.lastName).map(nm)
        for kk in ("k2", "k"):
            for r in d.drop_duplicates(kk, keep=False).itertuples(): res[getattr(r, kk)] = (int(r.sprintSpeed), int(r.acceleration), "FC26")
    if os.path.exists(p27):
        d = pd.read_csv(p27, low_memory=False); d = d[d.gender == "Men's Football"].copy(); d["k"] = d.common_name.fillna(d.first_name + " " + d.last_name).map(nm); d["k2"] = (d.first_name + " " + d.last_name).map(nm)
        for kk in ("k2", "k"):
            for r in d.drop_duplicates(kk, keep=False).itertuples():
                if not pd.isna(r.movement_sprint_speed): res[getattr(r, kk)] = (int(r.movement_sprint_speed), int(r.movement_acceleration), "FC27")
    return res
spd_by_name = speed_table()
age = lambda d: None if pd.isna(d) else int((pd.Timestamp('2026-07-01') - pd.Timestamp(d)).days // 365.25)
rows = []
for pid_, r in agg.iterrows():
    g90, a90 = r.g / r.m * 90, r.a / r.m * 90
    n = len(keys); pm = [None] * n; rw = [None] * n
    rg_, ra_ = ref[r.rg]
    pm[KI['gp90']] = pct(rg_, g90); pm[KI['ap90']] = pct(ra_, a90); rw[KI['gp90']] = round(g90, 3); rw[KI['ap90']] = round(a90, 3)
    rows.append({'n': r['name'], 'c': r.current_club_name, 'lg': str(lg.at[r.comp, 'name']).replace('-', ' ').title() + ' (' + str(lg.at[r.comp, 'country_name']) + ')', 'g': {'CB': 'DF', 'FB': 'DF', 'DM': 'MF', 'CM': 'MF', 'AM': 'MF', 'W': 'MF', 'ST': 'FW'}[r.rg],
                 'a': age(r.date_of_birth), 'm': int(r.m), 'pos': r.sub_position, 'rg': r.rg, 'f': None if pd.isna(r.foot) else str(r.foot).lower(),
                 'h': None if pd.isna(r.height_in_cm) else int(r.height_in_cm), 'v': None if pd.isna(r.market_value_in_eur) else int(r.market_value_in_eur),
                 'ce': None if pd.isna(r.contract_expiration_date) else int(str(r.contract_expiration_date)[:4]), 'pm': pm, 'lp': [None] * n, 'rw': rw,
                 'cap': None if pd.isna(r.international_caps) else int(r.international_caps), 'ngl': None if pd.isna(r.international_goals) else int(r.international_goals),
                 'nat': None if pd.isna(r.country_of_citizenship) else r.country_of_citizenship, 'g25': int(r.g), 'a25': int(r.a), 'sp': spd_by_name.get(nm(r['name'])), 'd': 2, 'pid': int(pid_)})
json.dump(rows, open(OUT, 'w'), separators=(',', ':'), ensure_ascii=False)
print(len(rows), 'players;', pd.Series([x['lg'] for x in rows]).value_counts().head(8).to_dict(), pd.Series([x['rg'] for x in rows]).value_counts().to_dict())
