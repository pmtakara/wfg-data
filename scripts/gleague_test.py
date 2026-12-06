"""Does G League production predict NBA breakouts beyond what the radar already sees? (Dec 6, 2026)
Usage: python3 gleague_test.py <folder with NBA totals_YYYY.html> <folder with gleague_YYYY_totals.html> <folder with adv_YYYY.html>
Pool (season Y, file year = season end): age <= 24 in the G League table, 300+ G League minutes (regular season + Showcase Cup;
playoffs and exhibitions excluded), not already an NBA breakout in season Y.
Outcome: NBA breakout in Y+1 or Y+2 (10+ games, 22+ minutes AND 22+ league points a game). Seasons Y = 2009..2024.
G League player IDs are the NBA IDs with a trailing 'd'."""
import re, sys, os, collections
import numpy as np
NBA, GL, ADV = sys.argv[1], sys.argv[2], sys.argv[3]
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=.25, fg3=.5, orb=1.5, drb=1)
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except ValueError: return None
def rows_of(t):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        yield tr, dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
def load_nba(y):
    h = open(f"{NBA}/totals_{y}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    t = re.search(r'<table[^>]*id="totals_stats"[^>]*>(.*?)</table>', h, re.S).group(1); out = {}
    for tr, c in rows_of(t):
        pid = re.search(r'data-append-csv="([^"]+)"', tr)
        if not pid or pid.group(1) in out: continue
        v = {k: num(c.get(k)) for k in ("age", "games", "mp", *W)}
        if not v["games"] or not v["mp"]: continue
        v["fp"] = sum((v[k] or 0) * w for k, w in W.items()); out[pid.group(1)] = v
    return out
def load_adv(y):
    p = f"{ADV}/adv_{y}.html"
    if not os.path.exists(p): return {}
    h = open(p, encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    m = re.search(r'<table[^>]*id="advanced[^"]*"[^>]*>(.*?)</table>', h, re.S); out = {}
    for tr, c in rows_of(m.group(1) if m else ""):
        pid = re.search(r'data-append-csv="([^"]+)"', tr)
        if pid and pid.group(1) not in out: out[pid.group(1)] = num(c.get("bpm"))
    return out
def load_gl(y):
    h = open(f"{GL}/gleague_{y}_totals.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    agg = {}; sc = {}
    for tid in ("totals_stats_reg", "totals_stats_sc"):
        m = re.search(r'<table[^>]*id="%s"[^>]*>(.*?)</table>' % tid, h, re.S)
        if not m: continue
        seen_tot = set()
        for tr, c in rows_of(m.group(1)):
            pid = re.search(r"/gleague/players/\w/(\w+?)d\.html", tr)
            if not pid: continue
            pid = pid.group(1); team = re.sub(r"<.*?>", "", c.get("team_id", "")).strip()
            v = {k: num(c.get(k)) or 0 for k in ("mp", "games" if "games" in c else "g", *W)}
            v["mp"] = v["mp"]; age = num(c.get("age"))
            key = (tid, pid)
            if team == "TOT": seen_tot.add(pid); agg.setdefault(key, {})["tot"] = (v, age); continue
            agg.setdefault(key, {}).setdefault("rows", []).append((v, age))
        # resolve per table: TOT row if present else sum of team rows
    out = {}
    for (tid, pid), d in agg.items():
        rows = [d["tot"]] if "tot" in d else d.get("rows", [])
        s = collections.Counter(); age = None
        for v, a in rows:
            for k, x in v.items(): s[k] += x
            age = a if a is not None else age
        o = out.setdefault(pid, dict(mp=0.0, fp=0.0, bonus=0.0, age=None, sc_mp=0.0, sc_fp=0.0))
        fp = sum(s[k] * w for k, w in W.items())
        o["mp"] += s["mp"]; o["fp"] += fp; o["bonus"] += 2 * s["stl"] + 2 * s["blk"] + 1.5 * s["orb"]
        o["age"] = o["age"] if o["age"] is not None else age
        if tid == "totals_stats_sc": o["sc_mp"] += s["mp"]; o["sc_fp"] += fp
    return out
N = {y: load_nba(y) for y in range(2009, 2027)}
A = {y: load_adv(y) for y in range(2009, 2027)}
G = {y: load_gl(y) for y in range(2009, 2027)}
def brk(v): return v is not None and v["games"] >= 10 and v["mp"] / v["games"] >= 22 and v["fp"] / v["games"] >= 22
def best_next(pid, y):
    b = 0.0
    for k in (y + 1, y + 2):
        v = N.get(k, {}).get(pid)
        if v and v["games"] >= 10: b = max(b, v["fp"] / v["games"])
    return b
R = []
for y in range(2009, 2025):
    for pid, g in G[y].items():
        if g["age"] is None or g["age"] > 24 or g["mp"] < 300: continue
        nv = N[y].get(pid)
        if brk(nv): continue
        out = int(brk(N[y + 1].get(pid)) or brk(N[y + 2].get(pid)))
        role = int(any((N[k].get(pid) or {}).get("games", 0) >= 20 and (N[k][pid]["mp"] / N[k][pid]["games"]) >= 15 for k in (y + 1, y + 2) if pid in N[k]))
        nmp = nv["mp"] if nv else 0.0
        R.append(dict(y=y, pid=pid, age=g["age"], gmp=g["mp"], g40=40 * g["fp"] / g["mp"], gb40=40 * g["bonus"] / g["mp"],
                      sc40=(40 * g["sc_fp"] / g["sc_mp"]) if g["sc_mp"] >= 100 else None,
                      nmp=nmp, n40=(40 * nv["fp"] / nv["mp"]) if nv and nv["mp"] >= 120 else None,
                      bpm=A[y].get(pid) if nv and nv["mp"] >= 120 else None, out=out, role=role, best=best_next(pid, y)))
print(f"Pool: {len(R)} player-seasons (G League {min(r['y'] for r in R)}-{max(r['y'] for r in R)}), {sum(r['out'] for r in R)} later NBA breakouts "
      f"({np.mean([r['out'] for r in R]):.1%}); NBA rotation role (20+ games, 15+ min) {np.mean([r['role'] for r in R]):.1%}")
train = [r for r in R if r["y"] <= 2017]; test = [r for r in R if r["y"] >= 2018]
q1, q2 = np.percentile([r["g40"] for r in train], [100 / 3, 200 / 3])
print(f"\n1) Breakout rate by G League points per 40 (tier cut-offs set on 2009-17: {q1:.1f} / {q2:.1f}; checked on 2018-24)")
for lab, S in (("2009-17", train), ("2018-24", test)):
    for lo, hi, t in ((q2, 999, "top third"), (q1, q2, "middle"), (-99, q1, "bottom third")):
        g = [r for r in S if lo <= r["g40"] < hi]
        print(f"   {lab} {t:12s} n={len(g):4d} breakout {np.mean([r['out'] for r in g]):5.1%}  role {np.mean([r['role'] for r in g]):5.1%}")
top = sorted(R, key=lambda r: -r["g40"]);
for k in (0.05, 0.10):
    g = [r for r in test if r["g40"] >= np.percentile([s["g40"] for s in train], 100 * (1 - k))]
    print(f"   2018-24, top {k:.0%} by 2009-17 cut-off: n={len(g)} breakout {np.mean([r['out'] for r in g]):.1%}")
def pairs(rows, key, same):
    w = t = 0; by = collections.defaultdict(list)
    for r in rows: by[r["y"]].append(r)
    for g in by.values():
        for i, a in enumerate(g):
            for b in g[i + 1:]:
                if not same(a, b) or a[key] == b[key] or a["best"] == b["best"]: continue
                hi, lo = (a, b) if a[key] > b[key] else (b, a); t += 1; w += hi["best"] > lo["best"]
    return w, t
print("\n2) Head-to-head (same season): the one with the higher G League points per 40 has the better best NBA season over the next 2")
for lab, S in (("all", R), ("2009-17", train), ("2018-24", test)):
    w, t = pairs(S, "g40", lambda a, b: abs(a["age"] - b["age"]) <= 1); print(f"   {lab:8s} age within 1 year: {w / t:.1%} of {t}")
both = [r for r in R if r["n40"] is not None]
print(f"\n3) Players who also played 120+ NBA minutes that season (n={len(both)}): does G League add to NBA per-minute production?")
for lab, S in (("all", both), ("2009-17", [r for r in both if r["y"] <= 2017]), ("2018-24", [r for r in both if r["y"] >= 2018])):
    w, t = pairs(S, "g40", lambda a, b: abs(a["age"] - b["age"]) <= 1 and abs(a["n40"] - b["n40"]) <= 3)
    w2, t2 = pairs(S, "n40", lambda a, b: abs(a["age"] - b["age"]) <= 1 and abs(a["g40"] - b["g40"]) <= 3)
    print(f"   {lab:8s} higher G League (NBA per 40 within 3): {w / t:.1%} of {t}   |   higher NBA per 40 (G League within 3): {w2 / t2:.1%} of {t2}")
# held-out-season logistic: age + NBA info (what the radar sees) vs + G League
def fit(X, y, l2=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = np.c_[np.ones(len(X)), (X - mu) / sd]; w = np.zeros(Z.shape[1])
    for _ in range(40):
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        H = Z.T @ (Z * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(H, g)
    return lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ w))
def feats(r, gl):
    f = [r["age"], r["nmp"] / 1000, r["n40"] or 0, 1.0 if r["n40"] is not None else 0.0, r["bpm"] or 0]
    return f + ([r["g40"], r["gb40"]] if gl else [])
def skill(rows, gl):
    Y = np.array([r["out"] for r in rows], float); X = np.array([feats(r, gl) for r in rows]); P = np.zeros(len(rows)); B = np.zeros(len(rows))
    ys = sorted({r["y"] for r in rows})
    for y in ys:
        tr = [i for i, r in enumerate(rows) if r["y"] != y]; te = [i for i, r in enumerate(rows) if r["y"] == y]
        P[te] = fit(X[tr], Y[tr])(X[te]); B[te] = Y[tr].mean()
    return 1 - ((P - Y) ** 2).mean() / ((B - Y) ** 2).mean(), P
s0, P0 = skill(R, False); s1, P1 = skill(R, True)
print(f"\n4) Held-out seasons, prediction skill vs the base rate (higher = better): age + NBA minutes/per-40/box plus-minus {s0:.3f}; + G League per 40 and bonus {s1:.3f}")
for lab, rng in (("2009-17", range(2009, 2018)), ("2018-24", range(2018, 2025))):
    idx = [i for i, r in enumerate(R) if r["y"] in rng]; Y = np.array([R[i]["out"] for i in idx], float)
    base = Y.mean(); b = ((base - Y) ** 2).mean()
    print(f"   {lab}: without G League {1 - ((P0[idx] - Y) ** 2).mean() / b:.3f}  with {1 - ((P1[idx] - Y) ** 2).mean() / b:.3f}")
print("   top 30 flagged by each model (2018-24): breakouts caught", end=" ")
idx = [i for i, r in enumerate(R) if r["y"] >= 2018]
for P, lab in ((P0, "without"), (P1, "with")):
    top = sorted(idx, key=lambda i: -P[i])[:30]; print(f"{lab} {sum(R[i]['out'] for i in top)}/30", end="; ")
print()
nog = [r for r in R if r["n40"] is None]
print(f"\n5) Pure G League players (under 120 NBA minutes that season, n={len(nog)}, breakout {np.mean([r['out'] for r in nog]):.1%}):")
for lo, t in ((q2, "top third"), (-99, "rest")):
    g = [r for r in nog if (r["g40"] >= q2) == (lo == q2)]
    print(f"   {t:10s} n={len(g)} breakout {np.mean([r['out'] for r in g]):.1%}  role {np.mean([r['role'] for r in g]):.1%}")
sc = [r for r in R if r["sc40"] is not None]
if sc:
    a = np.array([r["sc40"] for r in sc]); b = np.array([r["g40"] for r in sc])
    print(f"\n6) Early read (Showcase/Tip-Off games, Nov-Dec; 2022-24 only, n={len(sc)}): correlation with full-season per 40 = {np.corrcoef(a, b)[0, 1]:.2f}")
print("\nTop-third breakouts 2018-24 (examples):", ", ".join(f"{r['pid']} {r['y']}" for r in test if r["out"] and r["g40"] >= q2)[:400])
