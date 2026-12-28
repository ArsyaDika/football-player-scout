"""Backtest on ALL summer-2025 transfers (every first-division league in the Transfermarkt dataset).
Only metrics available everywhere: goals/90 and assists/90 (Transfermarkt appearances), percentile within role over all leagues (>=900 min).
Usage: python backtest_all_leagues.py <cache_dir> <out.json>
Pre-move info only: 2024/25 per-90 percentiles, destination club's 2024/25 same-role squad profile (>=2 mates, without the player).
Outcome (no survivor bias): 2025/26 league minutes share at destination (0 if never played) and market-value change."""
import sys, json, os
import numpy as np, pandas as pd
from scipy import stats
C, OUTF = sys.argv[1:3]
ROLE = {'Centre-Back': 'CB', 'Left-Back': 'FB', 'Right-Back': 'FB', 'Defensive Midfield': 'DM', 'Central Midfield': 'CM',
        'Attacking Midfield': 'AM', 'Left Winger': 'W', 'Right Winger': 'W', 'Left Midfield': 'W', 'Right Midfield': 'W',
        'Centre-Forward': 'ST', 'Second Striker': 'ST'}
BIG5 = {'GB1', 'ES1', 'IT1', 'L1', 'FR1'}
comp = pd.read_csv(f'{C}/tm_competitions.csv.gz'); lg = set(comp[comp.type == 'domestic_league'].competition_id) if 'type' in comp else set(comp.competition_id)
ap = pd.read_csv(f'{C}/tm_appearances.csv.gz', usecols=['game_id', 'player_id', 'player_club_id', 'date', 'competition_id', 'goals', 'assists', 'minutes_played'])
ap = ap[ap.competition_id.isin(lg)].copy(); ap['date'] = pd.to_datetime(ap.date)
a24 = ap[(ap.date >= '2024-07-01') & (ap.date < '2025-07-01')]; a25 = ap[(ap.date >= '2025-07-01')]
pl = pd.read_csv(f'{C}/tm_players.csv.gz', usecols=['player_id', 'name', 'sub_position'])
pl['role'] = pl.sub_position.map(ROLE); pl = pl.dropna(subset=['role']).set_index('player_id')
g = a24.groupby(['player_id', 'player_club_id']).agg(m=('minutes_played', 'sum'), g=('goals', 'sum'), a=('assists', 'sum'), n=('game_id', 'nunique'), comp=('competition_id', 'first')).reset_index()
tot = g.groupby('player_id').agg(m=('m', 'sum'), g=('g', 'sum'), a=('a', 'sum'), n=('n', 'sum'))
tot = tot[tot.m >= 900].join(pl, how='inner'); tot['g90'] = tot.g / tot.m * 90; tot['a90'] = tot.a / tot.m * 90
tot['mpa'] = tot.m / tot.n  # minutes per appearance (starter-ness)
for k in ('g90', 'a90', 'mpa'): tot['p_' + k] = tot.groupby('role')[k].rank(pct=True) * 100
main = g.sort_values('m').drop_duplicates('player_id', keep='last').set_index('player_id')  # club with most minutes in 2024/25
tot['club24'] = main.player_club_id.reindex(tot.index)
games25 = a25.groupby('player_club_id').game_id.nunique()
mins25 = a25.groupby(['player_id', 'player_club_id']).minutes_played.sum()
val = pd.read_csv(f'{C}/player_valuations.csv.gz', usecols=['player_id', 'date', 'market_value_in_eur']); val['date'] = pd.to_datetime(val.date)
vs = {k: v.sort_values('date') for k, v in val.groupby('player_id')}
tr = pd.read_csv(f'{C}/transfers.csv.gz'); tr['transfer_date'] = pd.to_datetime(tr.transfer_date)
tr = tr[(tr.transfer_date >= '2025-06-01') & (tr.transfer_date <= '2025-09-02')].drop_duplicates('player_id', keep='last')
clubcomp = a25.groupby('player_club_id').competition_id.agg(lambda s: s.value_counts().index[0])
KS = ['p_g90', 'p_a90', 'p_mpa'] if os.environ.get('EXTRA') else ['p_g90', 'p_a90']
def prof(club, role, excl):
    m = tot[(tot.club24 == club) & (tot.role == role) & (tot.index != excl)]
    if len(m) < 2: return None
    return {k: float(np.average(m[k], weights=m.m)) for k in KS}
def fit(r, t):
    w = {k: max(abs(t[k] - 50), 5) for k in KS}
    return 100 - sum(w[k] * abs(r[k] - t[k]) for k in KS) / sum(w.values())
rows = []
for r in tr.itertuples():
    pid = r.player_id
    if pid not in tot.index or r.to_club_id not in games25.index or tot.at[pid, 'club24'] == r.to_club_id: continue
    role = tot.at[pid, 'role']; t = prof(r.to_club_id, role, pid)
    if t is None: continue
    cand = tot[(tot.role == role) & (tot.club24 != r.to_club_id)]
    sc = cand.apply(lambda x: fit(x, t), axis=1)
    mine = fit(tot.loc[pid], t); pct = float((sc < mine).mean() * 100)
    mn = float(mins25.get((pid, r.to_club_id), 0)); share = min(1.0, mn / (games25[r.to_club_id] * 90))
    v = vs.get(pid); dv = None
    if v is not None:
        a = v[v.date <= '2025-06-30']; b = v[v.date > '2025-06-30']
        if len(a) and len(b): dv = float(b.market_value_in_eur.iloc[-1] / a.market_value_in_eur.iloc[-1] - 1)
    rows.append(dict(n=r.player_name, role=role, frm=r.from_club_name, to=r.to_club_name, big5=clubcomp.get(r.to_club_id) in BIG5,
                     fee=float(r.transfer_fee) if pd.notna(r.transfer_fee) else None, fit=round(mine, 1), pct=round(pct, 1), share=share, mins=mn, dv=dv))
df = pd.DataFrame(rows)
def summ(d):
    if len(d) < 5: return dict(n=int(len(d)))
    o = dict(n=int(len(d)), mean_pct=float(d.pct.mean()), top25=float((d.pct >= 75).mean()))
    rng = np.random.default_rng(7); sims = rng.uniform(0, 100, (5000, len(d))).mean(1); o['p_value_mean'] = float((sims >= o['mean_pct']).mean())
    r1, p1 = stats.spearmanr(d.pct, d.share); o['rho_share'] = float(r1); o['p_share'] = float(p1)
    d2 = d.dropna(subset=['dv'])
    if len(d2) > 8: r2, p2 = stats.spearmanr(d2.pct, d2.dv); o['rho_dv'] = float(r2); o['p_dv'] = float(p2); o['n_dv'] = int(len(d2))
    o['q'] = {str(q): dict(n=int(len(x)), share=float(x.share.median()), dv=float(x.dv.median()) if x.dv.notna().any() else None)
              for q, x in d.assign(q=pd.cut(d.pct, [-1, 25, 50, 75, 100], labels=['Q1 (lowest fit)', 'Q2', 'Q3', 'Q4 (highest fit)'])).groupby('q', observed=True)}
    return o
res = dict(all=summ(df), big5=summ(df[df.big5]), non_big5=summ(df[~df.big5]), by_role={r: summ(x) for r, x in df.groupby('role')},
           metrics='goals/90 and assists/90 only', note='share = minutes at destination / (club league games x 90), 0 if never played')
res['rows'] = df.sort_values('pct', ascending=False).head(12).to_dict('records')
json.dump(res, open(OUTF, 'w'), indent=1, default=float)
print(json.dumps({k: v for k, v in res.items() if k != 'rows'}, default=float)[:2500])
