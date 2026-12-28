# Pipeline

`make all` downloads the open sources (Transfermarkt CC0, FBref via Kaggle, EA FC rating snapshots, pre-2012 league data) into `cache/`, builds the player table, team results, league-strength index and backtests, assembles one static page (`build/v7.html`) and runs the data-quality tests.

| Step | Script | Output |
|---|---|---|
| Player table, percentiles, indices | `etl/build_v7.py` | `players_v7.json` |
| Team results with/without a player | `etl/build_wowy.py` | `wowy.json` |
| League strength from UEFA results | `etl/build_league_strength.py` | `ls.json` |
| Backtests | `etl/backtest_2025.py`, `etl/backtest_all_leagues.py` | `backtest_*.json`, `bt_all.json` |
| Page | `etl/assemble_v7.py` | `v7.html` |

Tests (`tests/test_data.py`) check ranges, no zeros standing in for missing values, W+D+L = games, clean sheets ≤ games, and no local paths or secrets in the page. This folder has not been pushed to GitHub.
