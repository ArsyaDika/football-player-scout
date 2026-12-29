# Team Needs Engine: one-command rebuild. Needs Python 3.10+, pandas, numpy, scipy; Playwright only for the browser smoke test.
CACHE ?= cache
BUILD ?= build
PY ?= python3
all: $(BUILD)/v7.html test
$(BUILD)/players_v7.json: etl/build_v7.py etl/build_data.py
	mkdir -p $(BUILD) && $(PY) etl/build_v7.py $(CACHE) $(BUILD)/players_v7.json
$(BUILD)/wowy.json: $(BUILD)/players_v7.json etl/build_wowy.py
	$(PY) etl/build_wowy.py $(CACHE) $(BUILD)/players_v7.json.pid.json $@
$(BUILD)/ls.json: etl/build_league_strength.py
	$(PY) etl/build_league_strength.py $(CACHE) $@
$(BUILD)/backtests: $(BUILD)/players_v7.json
	MINMATES=2 $(PY) etl/backtest_2025.py $(CACHE) $(BUILD)/players_v7.json $(BUILD)/backtest_m2.json
	MINMATES=3 $(PY) etl/backtest_2025.py $(CACHE) $(BUILD)/players_v7.json $(BUILD)/backtest_m3.json
	$(PY) etl/backtest_all_leagues.py $(CACHE) $(BUILD)/bt_all.json
	touch $@
$(BUILD)/others.json: $(BUILD)/players_v7.json etl/build_other_leagues.py
	$(PY) etl/build_other_leagues.py $(CACHE) $(BUILD)/players_v7.json $(BUILD)/players_v7.json.pid.json $(FC) $@

$(BUILD)/career.json: etl/build_career.py
	$(PY) etl/build_career.py $(CACHE)/tm $(BUILD)/players_v7.json $(BUILD)/players_v7.json.pid.json $(BUILD)/others.json $@

$(BUILD)/uefa.json: etl/build_uefa.py
	$(PY) etl/build_uefa.py $(CACHE) $@

$(BUILD)/v7.html: $(BUILD)/career.json $(BUILD)/players_v7.json $(BUILD)/wowy.json $(BUILD)/ls.json $(BUILD)/backtests site/v7.template.html etl/assemble_v7.py
	$(PY) etl/assemble_v7.py $(BUILD)/players_v7.json site/v7.template.html $@ $(BUILD)/wowy.json $(BUILD)/ls.json $(BUILD)/others.json $(BUILD)/wowy_o.json $(BUILD)/uefa.json $(BUILD)/career.json
test:
	TNE_BUILD=$(BUILD) $(PY) tests/test_data.py
	node tests/test_browser.js $(BUILD)/v7.html
.PHONY: all test
