"""Backtest of the Team Needs Engine fit score on real club changes 2024/25 -> 2025/26 (Big-5 to Big-5).
Usage: python backtest_2025.py <cache_dir> <players_v7.json> <out.json>
Uses ONLY pre-move information: player percentiles from 2024/25, destination-club profile from its 2024/25 squad (without the player).
Outcome: 2025/26 league minutes and market-value change (Transfermarkt valuations) since the move. Baseline: random draws of same-role candidates."""
import os, sys, json, random, os
MINM=int(os.environ.get('MINMATES','3'))
sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[2:]
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_data as B
cache, pj, OUTF = sys.argv[1:4]
D = json.load(open(pj)); M = D['meta']; P = D['players']
pid = json.load(open(pj + '.pid.json'))
KI = {m['key']: i for i, m in enumerate(M['metrics'])}
f24 = B.kaggle_csv('2024-2025'); f24['k'] = f24.Player.map(B.norm)
sq = f24.drop_duplicates('k', keep=False).set_index('k')
val = pd.read_csv(f'{cache}/player_valuations.csv.gz', usecols=['player_id', 'date', 'market_value_in_eur']); val['date'] = pd.to_datetime(val.date)
for p in P: p['k'] = B.norm(p['n']); p['squad24'] = sq.Squad.get(p['k']) if p['k'] in sq.index else None
def mean_w(rows, ks):
    t = {}
    for k in ks:
        s = w = 0
        for p in rows:
            x = p['pm'][KI[k]]
            if x is not None: s += x * (p['m24'] or 900); w += (p['m24'] or 900)
        t[k] = s / w if w else None
    return t
def fit(p, t, wt, ks):
    s = sw = 0
    for k in ks:
        x = p['pm'][KI[k]]
        if x is not None and t[k] is not None: s += wt[k] * abs(x - t[k]); sw += wt[k]
    return 100 - s / sw if sw else None
rng = random.Random(7); rows = []
for role in ['CB', 'FB', 'DM', 'CM', 'W', 'AM', 'ST']:
    pool = [p for p in P if p['rg'] == role and p['d'] == 1 and p['pm']]
    ks = [k for k in M['roleMetrics'][role] if k not in ('spd', 'acc')]
    movers = [p for p in pool if p['squad24'] and p['squad24'] != p['c']]
    for p in movers:
        X = p['c']
        mates = [q for q in pool if q['squad24'] == X and q is not p]
        if len(mates) < MINM: continue
        t = mean_w(mates, ks); wt = {k: max(abs(t[k] - 50), 5) if t[k] is not None else 0 for k in ks}
        cands = [q for q in pool if q['squad24'] != X]  # everyone who was not already in club X
        sc = [(fit(q, t, wt, ks), q) for q in cands]; sc = [(s, q) for s, q in sc if s is not None]
        mine = fit(p, t, wt, ks)
        if mine is None or len(sc) < 20: continue
        below = sum(1 for s, _ in sc if s < mine) / len(sc) * 100
        pid_ = pid.get(p['n'] + '|' + p['c'])
        dv = None
        if pid_:
            v = val[val.player_id == pid_].sort_values('date')
            a = v[v.date <= '2025-06-30']; b = v[v.date > '2025-06-30']
            if len(a) and len(b): dv = float(b.market_value_in_eur.iloc[-1] / a.market_value_in_eur.iloc[-1] - 1)
        gaps={k:abs(p['pm'][KI[k]]-t[k]) for k in ks if p['pm'][KI[k]] is not None and t[k] is not None}
        pcs={k:p['pm'][KI[k]] for k in ks if p['pm'][KI[k]] is not None}
        rows.append(dict(gaps=gaps, pcs=pcs, avgpct=float(np.mean(list(pcs.values()))), n=p['n'], role=role, frm=p['squad24'], to=X, nmates=len(mates), fit=round(mine, 1), pct=round(below, 1), mins=p['m'], dv=dv))
df = pd.DataFrame(rows)
GAPS = df.pop('gaps'); PCS = df.pop('pcs')
res = dict(n=len(df), mean_pct=float(df.pct.mean()), top25=float((df.pct >= 75).mean()), top10=float((df.pct >= 90).mean()), bottom25=float((df.pct <= 25).mean()))
# permutation baseline: percentile of a random same-role mover is ~uniform; test mean via simulated uniform draws
sims = [np.mean([rng.uniform(0, 100) for _ in range(len(df))]) for _ in range(5000)]
res['p_value_mean'] = float(np.mean([s >= res['mean_pct'] for s in sims]))
res['baseline_mean'] = 50.0
res['spearman_fit_mins'] = float(df[['fit', 'mins']].corr(method='spearman').iloc[0, 1])
res['spearman_pct_mins'] = float(df[['pct', 'mins']].corr(method='spearman').iloc[0, 1])
d2 = df.dropna(subset=['dv'])
res['n_value'] = len(d2); res['spearman_pct_valuechg'] = float(d2[['pct', 'dv']].corr(method='spearman').iloc[0, 1]) if len(d2) > 5 else None
res['by_role'] = {r: dict(n=int(len(g)), mean_pct=float(g.pct.mean())) for r, g in df.groupby('role')}
# quartile outcome table
df['q'] = pd.cut(df.pct, [-1, 25, 50, 75, 100], labels=['Q1 (lowest fit)', 'Q2', 'Q3', 'Q4 (highest fit)'])
res['quartiles'] = {str(q): dict(n=int(len(g)), mins=float(g.mins.median()), dv=float(g.dv.median()) if g.dv.notna().any() else None) for q, g in df.groupby('q', observed=True)}
res['min_mates']=MINM
from scipy import stats
def bh(ps):
    o=sorted(range(len(ps)),key=lambda i:ps[i]);m=len(ps);q=[None]*m;prev=1
    for r,i in reversed(list(enumerate(o,1))):
        prev=min(prev,ps[i]*m/r);q[i]=prev
    return q
tests=[]
for k in sorted({k for g in GAPS for k in g}):
    idx=[i for i in range(len(df)) if k in GAPS[i]]
    if len(idx)<12: continue
    for out in ('mins','dv'):
        d3=df.iloc[idx].dropna(subset=[out]);ii=[i for i in idx if i in d3.index]
        if len(ii)<12: continue
        x=[GAPS[i][k] for i in ii];y=df.loc[ii,out].tolist();z=[PCS[i][k] for i in ii]
        r1,p1=stats.spearmanr(x,y);r2,p2=stats.spearmanr(z,y)
        tests.append(dict(metric=k,outcome=out,n=len(ii),r_gap=float(r1),p_gap=float(p1),r_level=float(r2),p_level=float(p2)))
for i,qv in enumerate(bh([t['p_gap'] for t in tests])): tests[i]['q_gap']=qv
for i,qv in enumerate(bh([t['p_level'] for t in tests])): tests[i]['q_level']=qv
res['metric_tests']=tests
# overall fit vs outcome, controlling for general quality (avg percentile)
for out in ('mins','dv'):
    d4=df.dropna(subset=[out]);rf=stats.rankdata(d4.fit);rq=stats.rankdata(d4.avgpct);ro=stats.rankdata(d4[out])
    def resid(a,b):
        c=np.polyfit(b,a,1);return a-np.polyval(c,b)
    r,pv=stats.pearsonr(resid(rf,rq),resid(ro,rq))
    res['partial_'+out]=dict(r=float(r),p=float(pv),n=int(len(d4)))
res['rows'] = df.sort_values('pct', ascending=False).to_dict('records')
json.dump(res, open(OUTF, 'w'), indent=1, default=float)
print({k: v for k, v in res.items() if k not in ('rows','metric_tests')})
