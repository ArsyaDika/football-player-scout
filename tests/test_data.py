"""Data-quality tests for the Team Needs Engine build. Run: python -m pytest tests -q   (or: python tests/test_data.py)
Expects the build outputs in ./build (see Makefile)."""
import json, os, re, sys
B = os.environ.get('TNE_BUILD', os.path.join(os.path.dirname(__file__), '..', 'build'))
def load(n): return json.load(open(os.path.join(B, n)))
ROLES = {'GK', 'CB', 'FB', 'DM', 'CM', 'W', 'AM', 'ST', None}

def test_players_basic():
    d = load('players_v7.json'); P = d['players']
    assert len(P) >= 1400, len(P)
    assert all(p['rg'] in ROLES for p in P)
    assert len({(p['n'], p['c']) for p in P}) == len(P), 'duplicate player/club keys'

def test_percentiles_in_range_and_null_not_zero():
    d = load('players_v7.json'); n = len(d['meta']['metrics'])
    for p in d['players']:
        if p.get('pm'):
            assert len(p['pm']) == n
            assert all(x is None or 0 <= x <= 100 for x in p['pm']), p['n']
        if p.get('rw'):
            assert len(p['rw']) == n

def test_per90_not_negative():
    d = load('players_v7.json'); idx = {m['key']: i for i, m in enumerate(d['meta']['metrics'])}
    for p in d['players']:
        if p.get('rw'):
            for k in ('npxg', 'xag', 'sca', 'kp'):
                x = p['rw'][idx[k]]
                assert x is None or x >= 0, (p['n'], k, x)

def test_wowy_consistency():
    w = load('wowy.json')
    assert len(w) >= 1300
    for k, r in w.items():
        for sc, (on, off) in r['w'].items():
            for a in (on, off):
                assert a[1] + a[2] + a[3] == a[0], (k, sc, a)   # W+D+L = games
                assert 0 <= a[6] <= a[0]                         # clean sheets <= games

def test_backtest_files_present():
    for n in ('backtest_m2.json', 'bt_all.json'):
        assert os.path.exists(os.path.join(B, n)), n

def test_no_local_paths_or_secrets_in_html():
    h = open(os.path.join(B, 'v7.html'), encoding='utf-8').read()
    for bad in ('/tmp/', '/mnt/', 'E:\\', 'C:\\Users', 'api_key', 'API_KEY', 'bot_token'):
        assert bad not in h, bad

if __name__ == '__main__':
    fails = 0
    for n, f in list(globals().items()):
        if n.startswith('test_'):
            try: f(); print('ok  ', n)
            except AssertionError as e: fails += 1; print('FAIL', n, e)
    sys.exit(1 if fails else 0)
