"""Attach club->formation/lineup info (pool club names) to players_v7.json meta and inline into the HTML template."""
import json, os, re, sys, unicodedata
SRC, TPL, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
WO = json.load(open(sys.argv[4])) if len(sys.argv) > 4 else {}
LS = json.load(open(sys.argv[5])) if len(sys.argv) > 5 else {}
OTH = json.load(open(sys.argv[6])) if len(sys.argv) > 6 else []
WOO = json.load(open(sys.argv[7])) if len(sys.argv) > 7 else {}
UEFA = json.load(open(sys.argv[8])) if len(sys.argv) > 8 else {}
CAR = json.load(open(sys.argv[9])) if len(sys.argv) > 9 else {}
PIDS = json.load(open(SRC + ".pid.json")) if CAR else {}
d = json.load(open(SRC)); M = d["meta"]
F = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "formations_2025.json")))
nm = lambda s: re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower())
OV = {"Atlético Madrid": "Atlético de Madrid", "Inter": "Inter Milan", "Leverkusen": "Bayer 04 Leverkusen"}
nF = {nm(k): k for k in F}
def pick(c):
    if c in OV: return OV[c]
    if nm(c) in nF: return nF[nm(c)]
    cand = [k for k in F if nm(c) in nm(k) and "Jets" not in k and "Miami" not in k and "U21" not in k and "II" not in k.split()]
    return max(cand, key=lambda k: sum(x[1] for x in F[k])) if cand else None
cf = {}
for c in sorted({p["c"] for p in d["players"]}):
    t = pick(c)
    if t and t in F:
        cf[c] = {"tm": t, "fm": F[t], "lu": M["lineups"].get(t, {})}
M["clubFm"] = cf
M["uefa"] = UEFA
M["ls"] = {n: [LS[c]["index"], LS[c]["se"]] for n, c in {"Premier League": "GB1", "La Liga": "ES1", "Serie A": "IT1", "Bundesliga": "L1", "Ligue 1": "FR1"}.items() if c in LS}
M["lsAll"] = {c: [v["name"], v["index"], v["se"], v["games"]] for c, v in LS.items()}
for p in d["players"]:
    c = CAR.get(str(PIDS.get(p["n"] + "|" + p["c"])))
    if c: p["cr"] = c
    w = WO.get(p["n"] + "|" + p["c"])
    if w: w.pop("carl", None); p["wo"] = w
    car = (p.get("wo") or {}).get("car")
    if car and car[0] >= 30:
        p.setdefault("cr", {}).update({"ccs": round(car[6] / car[0] * 100, 1), "cwin": round(car[1] / car[0] * 100, 1), "cag": round(car[5] / car[0], 2)})
del M["lineups"]
for p in OTH:
    c = CAR.get(str(p.get("pid")))
    if c: p["cr"] = c
    w = WOO.get(p["n"] + "|" + p["c"])
    if w: w.pop("carl", None); p["wo"] = w
    car = (p.get("wo") or {}).get("car")
    if car and car[0] >= 30:
        p.setdefault("cr", {}).update({"ccs": round(car[6] / car[0] * 100, 1), "cwin": round(car[1] / car[0] * 100, 1), "cag": round(car[5] / car[0], 2)})
    p.pop("pid", None)
d["players"].extend(OTH)
html = open(TPL).read().replace("__DATA__", json.dumps(d, ensure_ascii=False, separators=(",", ":")))
open(OUT, "w").write(html)
print(len(cf), "clubs with formations;", len(html) // 1024, "KB")
