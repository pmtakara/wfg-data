"""Do advanced stats (true shooting, box plus-minus, usage) predict next-season improvement for the radar pool,
beyond points per game and the radar score (50% talent + 50% youth)? Seasons 2009-2025 -> next season."""
import runpy, sys, io, contextlib, re, numpy as np, collections
sys.argv = ["x", sys.argv[1]]; ADV = sys.argv[0] if False else None
with contextlib.redirect_stdout(io.StringIO()): g = runpy.run_path("/home/claude/score/radar_test.py")
R, pct, fit, yrs = g["R"], g["pct"], g["fit"], g["yrs"]
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except ValueError: return None
A = {}
for y in range(2009, 2027):
    h = open(f"/home/claude/radar2/adv/adv_{y}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    t = re.search(r'<table[^>]*id="advanced"[^>]*>(.*?)</table>', h, re.S).group(1); seen = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        pid = re.search(r'data-append-csv="([^"]+)"', tr)
        if not pid or pid.group(1) in seen: continue
        c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        seen[pid.group(1)] = {k: num(c.get(k)) for k in ("ts_pct", "bpm", "usg_pct", "obpm", "dbpm", "tov_pct", "ast_pct", "stl_pct", "blk_pct", "orb_pct")}
    A[y] = seen
for y in yrs:
    gg = [r for r in R if r["y"] == y]
    ap = pct(np.array([-r["age"] for r in gg]) + np.random.RandomState(0).rand(len(gg)) * 1e-3)
    for r, a in zip(gg, ap): r["score"] = 0.5 * r["talent"] + 0.5 * a
for r in R:
    r.update(A.get(r["y"], {}).get(r["pid"], {}))
print("pool rows", len(R), "with advanced", sum(r.get("ts_pct") is not None for r in R))
def pairs(key, rows, fpg_gap=2, score_gap=None, lo_m=0, hi_m=26):
    w = t = 0; by = collections.defaultdict(list)
    for r in rows:
        if r.get(key) is not None and lo_m <= r["mpg"] <= hi_m: by[r["y"]].append(r)
    for gr in by.values():
        for i, a in enumerate(gr):
            for b in gr[i + 1:]:
                if abs(a["fpg"] - b["fpg"]) > fpg_gap or a[key] == b[key] or a["fpg1"] == b["fpg1"]: continue
                if score_gap is not None and abs(a["score"] - b["score"]) > score_gap: continue
                h, l = (a, b) if a[key] > b[key] else (b, a); t += 1; w += h["fpg1"] > l["fpg1"]
    return w, t
half = yrs[len(yrs) // 2]
print("\nSame points a game now (within 2): the player with MORE of X scores more next season")
print(f"{'stat':28s} {'all':>14s} {'+ similar radar score (±10)':>30s} {'2009-16':>9s} {'2017-25':>9s}")
for key, lab in (("ts_pct", "true shooting"), ("bpm", "box plus-minus"), ("obpm", "offensive box plus-minus"), ("dbpm", "defensive box plus-minus"),
                 ("usg_pct", "usage rate"), ("tov_pct", "turnover rate (more = worse?)"), ("ast_pct", "assist rate"), ("stl_pct", "steal rate"),
                 ("blk_pct", "block rate"), ("orb_pct", "offensive rebound rate"), ("score", "radar score (reference)")):
    w, t = pairs(key, R); w2, t2 = pairs(key, R, score_gap=10)
    e1 = pairs(key, [r for r in R if r["y"] < half]); e2 = pairs(key, [r for r in R if r["y"] >= half])
    print(f"{lab:28s} {w/t:6.1%} of {t:5d}  {w2/t2:6.1%} of {t2:5d}            {e1[0]/e1[1]:6.1%}   {e2[0]/e2[1]:6.1%}")
# low-efficiency warning: TS below pool median vs above, among radar 75+ under 26 min
for lab, sel in (("radar score 75+, true shooting under .520", lambda r: r["score"] >= 75 and r.get("ts_pct") is not None and r["ts_pct"] < .52),
                 ("radar score 75+, true shooting .520-.580", lambda r: r["score"] >= 75 and r.get("ts_pct") is not None and .52 <= r["ts_pct"] < .58),
                 ("radar score 75+, true shooting .580+", lambda r: r["score"] >= 75 and r.get("ts_pct") is not None and r["ts_pct"] >= .58)):
    gg = [r for r in R if sel(r)]
    print(f"{lab:45s} n={len(gg):4d} breakout {np.mean([r['brk'] for r in gg]):5.1%} top-100 {np.mean([r['top100'] for r in gg]):5.1%} out of league {np.mean([r['gone'] for r in gg]):4.0%} avg now {np.mean([r['fpg'] for r in gg]):.1f}")
# held-out edge: league view + score, then + each advanced stat
def edge(fx, tgt, rows):
    Y = np.array([r[tgt] for r in rows], float); X = np.array([fx(r) for r in rows], float); P = np.zeros(len(rows))
    for y in yrs:
        tr = [i for i, r in enumerate(rows) if r["y"] != y]; te = [i for i, r in enumerate(rows) if r["y"] == y]
        if te: P[te] = fit(X[tr], Y[tr])[0](X[te])
    base = np.array([Y[[j for j, s in enumerate(rows) if s["y"] != r["y"]]].mean() for r in rows])
    return 1 - ((P - Y) ** 2).mean() / ((base - Y) ** 2).mean()
rows = [r for r in R if all(r.get(k) is not None for k in ("ts_pct", "bpm", "usg_pct"))]
print(f"\nPredicting next season, one season held out ({len(rows)} rows): edge over guessing")
for tgt in ("brk", "top100"):
    base = lambda r: [r["fpg"], r["mpg"], r["age"], r["score"]]
    out = [f"league view + radar score {edge(base, tgt, rows):.1%}"]
    for k in ("ts_pct", "bpm", "usg_pct"):
        out.append(f"+{k} {edge(lambda r, k=k: base(r) + [r[k]], tgt, rows):.1%}")
    out.append(f"+all three {edge(lambda r: base(r) + [r['ts_pct'], r['bpm'], r['usg_pct']], tgt, rows):.1%}")
    print(f"  {tgt}: " + " | ".join(out))

print("\nBlends (percentiles within each season's pool), same-points pairs and held-out edge:")
for y in yrs:
    gg = [r for r in R if r["y"] == y]
    yp = pct(np.array([-r["age"] for r in gg]) + np.random.RandomState(0).rand(len(gg)) * 1e-3)
    bp = pct(np.array([r["bpm"] if r.get("bpm") is not None else -99 for r in gg]) + np.random.RandomState(1).rand(len(gg)) * 1e-3)
    tp = pct(np.array([r["ts_pct"] if r.get("ts_pct") is not None else 0 for r in gg]) + np.random.RandomState(2).rand(len(gg)) * 1e-3)
    for r, a, b, c in zip(gg, yp, bp, tp): r["yp"], r["bp"], r["tp"] = a, b, c
for wt in ((.5, .5, 0, 0), (1/3, 1/3, 1/3, 0), (.4, .4, .2, 0), (.25, .5, .25, 0), (.3, .4, .3, 0), (.3, .3, .3, .1)):
    for r in R: r["mix"] = wt[0] * r["talent"] + wt[1] * r["yp"] + wt[2] * r["bp"] + wt[3] * r["tp"]
    w, t = pairs("mix", R); w2, t2 = pairs("mix", R, lo_m=0, hi_m=15)
    e1 = pairs("mix", [r for r in R if r["y"] < half]); e2 = pairs("mix", [r for r in R if r["y"] >= half])
    eb = edge(lambda r: [r["fpg"], r["mpg"], r["age"], r["mix"]], "brk", R); et = edge(lambda r: [r["fpg"], r["mpg"], r["age"], r["mix"]], "top100", R)
    print(f"  talent {wt[0]:.2f} youth {wt[1]:.2f} box+/- {wt[2]:.2f} shooting {wt[3]:.2f}: pairs {w/t:.1%} (under 15 min {w2/t2:.1%}; eras {e1[0]/e1[1]:.1%}/{e2[0]/e2[1]:.1%}) | edge breakout {eb:.1%}, top-100 {et:.1%}")
    gg = [r for r in R if r["mix"] >= np.percentile([x["mix"] for x in R], 75)]
    print(f"      top quarter by this score: breakout {np.mean([r['brk'] for r in gg]):.1%}, top-100 {np.mean([r['top100'] for r in gg]):.1%}, avg now {np.mean([r['fpg'] for r in gg]):.1f} pts")
