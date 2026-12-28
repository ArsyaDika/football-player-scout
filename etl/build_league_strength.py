"""League-strength index from results of clubs from different leagues in UEFA competitions (Transfermarkt, CC0).
Usage: python build_league_strength.py <cache_dir> <out.json> [since_date]
Method: ridge regression of goal difference on league dummies (home club's league minus away club's league), neutral venue ignored.
Index: 100 = mean of the Big-5; points above/below are goal-difference-per-game units x 100 shifted to that scale (indicative, noisy for leagues with few games)."""
import sys, json
import numpy as np, pandas as pd
C, OUT = sys.argv[1:3]; SINCE = sys.argv[3] if len(sys.argv) > 3 else '2021-07-01'
g = pd.read_csv(f'{C}/tm_games.csv.gz', usecols=['game_id', 'date', 'home_club_id', 'away_club_id', 'home_club_goals', 'away_club_goals', 'competition_type', 'competition_id'])
comp = pd.read_csv(f'{C}/tm_competitions.csv.gz')
g['date'] = pd.to_datetime(g.date)
dl = g[g.competition_type == 'domestic_league'].copy()
home = dl.groupby('home_club_id').competition_id.agg(lambda s: s.value_counts().index[0])
club_lg = home.to_dict()
uefa = g[(g.competition_type == 'international_cup') & (g.date >= SINCE)].copy()
uefa['lh'] = uefa.home_club_id.map(club_lg); uefa['la'] = uefa.away_club_id.map(club_lg)
uefa = uefa.dropna(subset=['lh', 'la']); uefa = uefa[uefa.lh != uefa.la]
L = sorted(set(uefa.lh) | set(uefa.la)); ix = {l: i for i, l in enumerate(L)}
X = np.zeros((len(uefa), len(L)))
for r, (a, b) in enumerate(zip(uefa.lh, uefa.la)): X[r, ix[a]] += 1; X[r, ix[b]] -= 1
y = (uefa.home_club_goals - uefa.away_club_goals).values.astype(float)
Xh = np.column_stack([X, np.ones(len(uefa))])  # home advantage
lam = 3.0; A = Xh.T @ Xh + lam * np.diag([1] * len(L) + [0]); beta = np.linalg.solve(A, Xh.T @ y)
r = beta[:len(L)]; n = np.abs(X).sum(0)
name = dict(zip(comp.competition_id, comp.name))
big5 = [ix[c] for c in ('GB1', 'ES1', 'IT1', 'L1', 'FR1') if c in ix]
base = r[big5].mean()
rng = np.random.default_rng(1); boots = []
for _ in range(200):
    idx = rng.integers(0, len(uefa), len(uefa)); bb = np.linalg.solve(Xh[idx].T @ Xh[idx] + lam * np.diag([1] * len(L) + [0]), Xh[idx].T @ y[idx])[:len(L)]
    boots.append(100 + (bb - bb[big5].mean()) * 100)
se = np.std(boots, axis=0)
out = {l: dict(name=name.get(l, l), index=round(float(100 + (r[ix[l]] - base) * 100), 1), se=round(float(se[ix[l]]), 1), games=int(n[ix[l]])) for l in L}
json.dump(out, open(OUT, 'w'), indent=1)
for l in sorted(out, key=lambda k: -out[k]['index'])[:14]: print(l, out[l])
print('games', len(uefa))
