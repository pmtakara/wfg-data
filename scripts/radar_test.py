"""Back-test of the breakout radar's talent score on NBA season totals.
Pool (season Y): age <= 24, 120+ minutes, <= 26 minutes a game (radar rules).
Talent score = percentile within the pool: 60% league points per 36, 30% (rebounds + 2x(steals+blocks)) per 36, 10% assists per 36.
Outcome (season Y+1, 10+ games): breakout = 22+ minutes AND 22+ league points a game; also top-100 in league points a game."""
import re, sys, glob, os, math, json, random, collections
import numpy as np
D = sys.argv[1]
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=.25, fg3=.5, orb=1.5, drb=1)
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except ValueError: return None
def load(y):
    h = open(f"{D}/totals_{y}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    t = re.search(r'<table[^>]*id="totals_stats"[^>]*>(.*?)</table>', h, re.S).group(1); out = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        pid = re.search(r'data-append-csv="([^"]+)"', tr)
        if not pid or pid.group(1) in out: continue  # first row = season total for traded players
        c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S)); v = {k: num(c.get(k)) for k in ("age", "games", "mp", *W)}
        if not v["games"] or not v["mp"]: continue
        v["fp"] = sum((v[k] or 0) * w for k, w in W.items()); v["name"] = re.sub(r"<.*?>", "", c.get("name_display", "")).strip()
        out[pid.group(1)] = v
    return out
S = {y: load(y) for y in range(2009, 2027) if os.path.exists(f"{D}/totals_{y}.html")}
def pct(vals):
    order = np.argsort(np.argsort(vals)); return 100 * order / max(len(vals) - 1, 1)
rows = []
for y in sorted(S):
    if y + 1 not in S: continue
    pool = [(pid, v) for pid, v in S[y].items() if v["age"] is not None and v["age"] <= 24 and v["mp"] >= 120 and v["mp"] / v["games"] <= 26]
    fp36 = np.array([v["fp"] / v["mp"] * 36 for _, v in pool]); st36 = np.array([((v["orb"] or 0) + (v["drb"] or 0) + 2 * ((v["stl"] or 0) + (v["blk"] or 0))) / v["mp"] * 36 for _, v in pool])
    as36 = np.array([(v["ast"] or 0) / v["mp"] * 36 for _, v in pool])
    talent = pct(0.6 * pct(fp36) + 0.3 * pct(st36) + 0.1 * pct(as36))
    # next-season top-100 line
    nxt = sorted((w["fp"] / w["games"] for w in S[y + 1].values() if w["games"] >= 10), reverse=True); top100 = nxt[99]
    for (pid, v), t, f36 in zip(pool, talent, fp36):
        n = S[y + 1].get(pid); ok = n is not None and n["games"] >= 10
        fpg1 = n["fp"] / n["games"] if ok else 0.0; mpg1 = n["mp"] / n["games"] if ok else 0.0
        rows.append(dict(y=y, pid=pid, name=v["name"], age=v["age"], mpg=v["mp"] / v["games"], fpg=v["fp"] / v["games"], fp36=f36, talent=t,
                         fpg1=fpg1, mpg1=mpg1, brk=int(fpg1 >= 22 and mpg1 >= 22), top100=int(ok and fpg1 >= top100), gone=int(not ok)))
R = rows
print(f"seasons {min(S)}-{max(S)}; pool rows {len(R)} (player-seasons, outcome = next season)")
print("\nBreakout rate next season by talent tier (radar tags use 75+ and 60-75):")
for lo, hi, lab in ((75, 101, "75+ (BUY NOW / STASH tier)"), (60, 75, "60-75 (WATCH tier)"), (0, 60, "under 60")):
    g = [r for r in R if lo <= r["talent"] < hi]
    print(f"  {lab:28s} n={len(g):4d}  breakout {np.mean([r['brk'] for r in g]):5.1%}  top-100 next yr {np.mean([r['top100'] for r in g]):5.1%}  out of league {np.mean([r['gone'] for r in g]):4.0%}  avg now {np.mean([r['fpg'] for r in g]):.1f} pts/g")
# same current points: does talent add? pairs within same season, current pts/game within 2, minutes within 4
def pairs(key, rows, lo_m=0, hi_m=26):
    w = t = 0
    by = collections.defaultdict(list)
    for r in rows:
        if lo_m <= r["mpg"] <= hi_m: by[r["y"]].append(r)
    for g in by.values():
        for i, a in enumerate(g):
            for b in g[i + 1:]:
                if abs(a["fpg"] - b["fpg"]) > 2 or a[key] == b[key] or a["fpg1"] == b["fpg1"]: continue
                h, l = (a, b) if a[key] > b[key] else (b, a); t += 1; w += h["fpg1"] > l["fpg1"]
    return w, t
print("\nHead-to-head: two young players with about the same points a game now (within 2) — the one with the higher X scores more next season:")
for key, lab in (("talent", "radar talent score"), ("fp36", "points per 36 alone"), ("age", "OLDER (vs younger)")):
    w, t = pairs(key, R); print(f"  {lab:28s} {w/t:5.1%} of {t} pairs")
for lo, hi in ((0, 15), (15, 26)):
    w, t = pairs("talent", R, lo, hi); print(f"  talent score, players at {lo}-{hi} min/game: {w/t:.1%} of {t}")
yrs = sorted({r['y'] for r in R}); half = yrs[len(yrs)//2]
for a, b in ((yrs[0], half - 1), (half, yrs[-1])):
    w, t = pairs("talent", [r for r in R if a <= r["y"] <= b]); print(f"  talent score, seasons {a}-{b}: {w/t:.1%} of {t}")
# held-out-season logistic: what league mates see (pts/game, minutes, age) vs + talent
def fit(X, y, l2=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = np.c_[np.ones(len(X)), (X - mu) / sd]; w = np.zeros(Z.shape[1])
    for _ in range(40):
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hh = Z.T @ (Z * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(Hh, g)
    return (lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ w))), w
def edge(fx, tgt):
    Y = np.array([r[tgt] for r in R], float); X = np.array([fx(r) for r in R], float); P = np.zeros(len(R))
    for y in yrs:
        tr = [i for i, r in enumerate(R) if r["y"] != y]; te = [i for i, r in enumerate(R) if r["y"] == y]
        P[te] = fit(X[tr], Y[tr])[0](X[te])
    base = np.array([Y[[j for j, s in enumerate(R) if s["y"] != r["y"]]].mean() for r in R])
    return 1 - ((P - Y) ** 2).mean() / ((base - Y) ** 2).mean()
print("\nPredicting next-season breakout, one season held out at a time (edge over guessing):")
for tgt in ("brk", "top100"):
    a = edge(lambda r: [r["fpg"], r["mpg"], r["age"]], tgt); b = edge(lambda r: [r["fpg"], r["mpg"], r["age"], r["talent"]], tgt)
    print(f"  {tgt:6s} what the league sees (pts/game, minutes, age) {a:.1%}  ->  plus radar talent score {b:.1%}")
_, w = fit(np.array([[r["fpg"], r["mpg"], r["age"], r["talent"]] for r in R]), np.array([r["brk"] for r in R], float))
print("  breakout weights per standard deviation (pts/g, min/g, age, talent):", np.round(w[1:], 2))
# examples: top talent, low current output, who broke out
ex = sorted([r for r in R if r["talent"] >= 85 and r["fpg"] < 18], key=lambda r: -r["fpg1"])[:10]
print("\nTalent 85+ with under 18 pts/game now — biggest next-season jumps:", "; ".join(f"{r['name']} {r['y']} ({r['fpg']:.0f} -> {r['fpg1']:.0f})" for r in ex))
g = [r for r in R if r["talent"] >= 85 and r["fpg"] < 18]; h = [r for r in R if r["talent"] < 60 and r["fpg"] < 18]
print(f"Under 18 pts/game now: talent 85+ broke out {np.mean([r['brk'] for r in g]):.0%} of {len(g)}; talent under 60: {np.mean([r['brk'] for r in h]):.0%} of {len(h)}")

print("\nAdding age to the radar (same-points pairs):")
for wt in (0.0, 0.3, 0.5, 0.7):
    for y in yrs:
        g = [r for r in R if r["y"] == y]; ages = np.array([-r["age"] for r in g]); ap = pct(ages + np.random.RandomState(0).rand(len(g)) * 1e-3)
        for r, a in zip(g, ap): r[f"mix{wt}"] = (1 - wt) * r["talent"] + wt * a
    w, t = pairs(f"mix{wt}", R); w2, t2 = pairs(f"mix{wt}", R, 0, 15)
    print(f"  {int(wt*100)}% youth / {int((1-wt)*100)}% talent: {w/t:.1%} of {t} pairs (players under 15 min: {w2/t2:.1%})")
for tgt in ("brk", "top100"):
    print(f"  edge {tgt}: league view + age already included above; league view + talent + youth mix(0.5): {edge(lambda r: [r['fpg'], r['mpg'], r['age'], r['mix0.5']], tgt):.1%}")
g = [r for r in R if r["fpg"] < 18 and r["age"] <= 21 and r["talent"] >= 75]; h = [r for r in R if r["fpg"] < 18 and r["age"] >= 23 and r["talent"] >= 75]
print(f"Under 18 pts/game, talent 75+: age 21 or younger broke out {np.mean([r['brk'] for r in g]):.0%} of {len(g)}; age 23-24: {np.mean([r['brk'] for r in h]):.0%} of {len(h)}")
