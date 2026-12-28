"""Team results with / without each pool player (Transfermarkt, 2012/13 onwards; no earlier data exists in the dataset).
Usage: python build_wowy.py <cache_dir> <players_v7.json.pid.json> <out.json>
Definitions: ON = player played >= 45 min in that team game; OFF = player did not appear at all while still at the club
(window = first to last appearance for the club in the scope); games with 1-44 min are excluded from both.
OFF games include injuries, suspensions, rotation and tactical choices: it is NOT an injury measure.
Output per 'name|club': {'cl': current club id, 'w': {scope: [on[7], off[7]]}, 'car': career-since-2012 [g,w,d,l,gf,ga,cs]}
7 = [games, wins, draws, losses, goals for, goals against, clean sheets]. Scopes: A_all (all comps, whole spell), A_lg (league only, whole spell), S_all, S_lg (2025/26 season only)."""
import sys, json
import numpy as np, pandas as pd
C, PID, OUT = sys.argv[1:4]
pid = json.load(open(PID))
g = pd.read_csv(f'{C}/tm_games.csv.gz', usecols=['game_id', 'date', 'home_club_id', 'away_club_id', 'home_club_goals', 'away_club_goals', 'competition_type'])
g = g[g.competition_type != 'national_team_competition']; g['date'] = pd.to_datetime(g.date)
h = g.rename(columns={'home_club_id': 'club', 'away_club_id': 'opp', 'home_club_goals': 'gf', 'away_club_goals': 'ga'})[['game_id', 'date', 'club', 'opp', 'gf', 'ga', 'competition_type']].assign(home=1)
a = g.rename(columns={'away_club_id': 'club', 'home_club_id': 'opp', 'away_club_goals': 'gf', 'home_club_goals': 'ga'})[['game_id', 'date', 'club', 'opp', 'gf', 'ga', 'competition_type']].assign(home=0)
tg = pd.concat([h, a]); tg['res'] = np.sign(tg.gf - tg.ga); tg['lg'] = tg.competition_type == 'domestic_league'
tg['pts'] = np.where(tg.res > 0, 3, np.where(tg.res == 0, 1, 0))
tg['sk'] = np.where(tg.date.dt.month >= 7, tg.date.dt.year, tg.date.dt.year - 1)
ppg = tg.groupby(['club', 'sk']).pts.mean().rename('opp_ppg').reset_index()
tg = tg.merge(ppg, left_on=['opp', 'sk'], right_on=['club', 'sk'], how='left', suffixes=('', '_o')).drop(columns=['club_o'])
tg['opp_ppg'] = tg.opp_ppg.fillna(tg.opp_ppg.mean())
ap = pd.read_csv(f'{C}/tm_appearances.csv.gz', usecols=['game_id', 'player_id', 'player_club_id', 'date', 'minutes_played'])
ap['date'] = pd.to_datetime(ap.date)
pids = set(v for v in pid.values() if v)
ap = ap[ap.player_id.isin(pids)]
def agg(x):
    n = len(x)
    return [n, int((x.res > 0).sum()), int((x.res == 0).sum()), int((x.res < 0).sum()), int(x.gf.sum()), int(x.ga.sum()), int((x.ga == 0).sum())]
# career since 2012: games with >=45 min, all clubs
ap45 = ap[ap.minutes_played >= 45].merge(tg, left_on=['game_id', 'player_club_id'], right_on=['game_id', 'club'], suffixes=('', '_g'))
car = {int(k): agg(x) for k, x in ap45.groupby('player_id')}
carl = {int(k): agg(x[x.lg]) for k, x in ap45.groupby('player_id')}
tgby = {int(k): x.sort_values('date') for k, x in tg.groupby('club')}
cur25 = ap[ap.date >= '2025-07-01'].groupby(['player_id', 'player_club_id']).size().reset_index(name='n').sort_values('n').drop_duplicates('player_id', keep='last').set_index('player_id').player_club_id
last = ap.sort_values('date').drop_duplicates('player_id', keep='last').set_index('player_id').player_club_id
res = {}
for key, p in pid.items():
    if not p: continue
    club = int(cur25.get(p, last.get(p, 0)) or 0)
    if not club or club not in tgby: continue
    x = ap[(ap.player_id == p) & (ap.player_club_id == club)]
    if x.empty: continue
    mins = dict(zip(x.game_id, x.minutes_played))
    t0, t1 = x.date.min(), x.date.max()
    T = tgby[club]; T = T[(T.date >= t0) & (T.date <= t1)].copy()
    T['m'] = T.game_id.map(mins)
    w = {}; adj = {}
    for nm, d0, lgonly in (('A_all', None, False), ('A_lg', None, True), ('S_all', '2025-07-01', False), ('S_lg', '2025-07-01', True)):
        D = T[(T.date >= d0)] if d0 else T
        if lgonly: D = D[D.lg]
        w[nm] = [agg(D[D.m >= 45]), agg(D[D.m.isna()])]
        if nm in ('A_all', 'S_all'):
            DD = D[(D.m >= 45) | D.m.isna()]
            non, noff = int((DD.m >= 45).sum()), int(DD.m.isna().sum())
            if non >= 15 and noff >= 5:
                X = np.column_stack([np.ones(len(DD)), (DD.m >= 45).astype(float), DD.opp_ppg, DD.home])
                bga = np.linalg.lstsq(X, DD.ga.values.astype(float), rcond=None)[0][1]
                bpt = np.linalg.lstsq(X, DD.pts.values.astype(float), rcond=None)[0][1]
                adj[nm] = [round(float(bga), 3), round(float(bpt), 3), non, noff]
    res[key] = dict(cl=club, w=w, adj=adj, car=car.get(int(p)), carl=carl.get(int(p)))
json.dump(res, open(OUT, 'w'), separators=(',', ':'))
print(len(res), 'players', sum(1 for r in res.values() if r['w']['A_all'][0][0] > 0), 'with games')
k = next(iter(res)); print(k, res[k])
