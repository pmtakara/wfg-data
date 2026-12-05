"""Positional height and length test. History = college players drafted 2010-2022 (lens_history), heights from college pages,
combine measurements (official NBA draft combine, via github BryanDfor3/nba-draft-combine-command-center)."""
import json, csv, re, math, random, unicodedata, sys, collections
import numpy as np
H = json.load(open(sys.argv[1])); F = H["fields"]; R = [dict(zip(F, r)) for r in H["rows"]]
HT = json.load(open(sys.argv[2])); C = list(csv.DictReader(open(sys.argv[3], encoding="utf-8", errors="ignore")))
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s); return re.sub(r"[^a-z]", "", s)
comb = collections.defaultdict(list)
for c in C:
    try: comb[norm(c["PLAYER_NAME"])].append((int(c["SEASON"]), float(c["HEIGHT_WO_SHOES"] or 'nan'), float(c["WINGSPAN"] or 'nan'), float(c["STANDING_REACH"] or 'nan')))
    except ValueError: pass
R = [r for r in R if f"{r['name']}|{r['cls']}" in HT]  # players without a listed height (e.g. a newly added class not yet in college_heights.json) are skipped
for r in R:
    h = HT[f"{r['name']}|{r['cls']}"]; r["ht"] = h["ht"]; r["pos"] = h["pos"]
    m = [x for x in comb.get(norm(r["name"]), []) if x[0] <= r["cls"] and not math.isnan(x[2])]
    if m:
        y, hw, ws, sr = max(m); r["cht"], r["ws"], r["sr"] = hw, ws, sr
    else: r["cht"] = r["ws"] = r["sr"] = None
n_c = sum(r["ws"] is not None for r in R)
print(f"players {len(R)}; with combine wingspan {n_c} ({n_c/len(R):.0%})")
by = collections.Counter(r["pos"] for r in R); print("positions", dict(by))
# positional averages (college listed height; combine height for length measures)
def posavg(key):
    d = collections.defaultdict(list)
    for r in R:
        if r.get(key) is not None and not (isinstance(r[key], float) and math.isnan(r[key])): d[r["pos"]].append(r[key])
    return {k: np.mean(v) for k, v in d.items()}
A = posavg("ht"); print("avg college height by position", {k: round(v, 1) for k, v in A.items()})
S = posavg("sr")
for r in R:
    r["pht"] = r["ht"] - A[r["pos"]]
    r["ape"] = (r["ws"] - r["cht"]) if r["ws"] is not None and not math.isnan(r["cht"]) else None
    r["preach"] = (r["sr"] - S[r["pos"]]) if r["sr"] is not None and not math.isnan(r["sr"]) else None
    r["pws"] = None
W = posavg("ws")
for r in R:
    if r["ws"] is not None: r["pws"] = r["ws"] - W[r["pos"]]
def pairs(key, lo=8, hi=45, gap=3, rows=None, cls_sample=None):
    rows = rows or R; win = tot = 0
    rs = [r for r in rows if lo <= r["pick"] <= hi and r.get(key) is not None and r["best"] is not None]
    if cls_sample is not None:
        rs = [dict(r, _k=i) for i, c in enumerate(cls_sample) for r in rs if r["cls"] == c]
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            if a["cls"] != b["cls"] or a.get("_k") != b.get("_k") or abs(a["pick"] - b["pick"]) > gap or a[key] == b[key]: continue
            hi_, lo_ = (a, b) if a[key] > b[key] else (b, a)
            if hi_["best"] == lo_["best"]: continue
            tot += 1; win += hi_["best"] > lo_["best"]
    return win, tot
def boot(key, **kw):
    cl = sorted({r["cls"] for r in R}); random.seed(1); out = []
    for _ in range(300):
        w, t = pairs(key, cls_sample=[random.choice(cl) for _ in cl], **kw)
        if t: out.append(w / t)
    out.sort(); return out[int(.05 * len(out))], out[int(.95 * len(out))]
print("\nHead-to-head (picks 8-45, drafted within 3 picks): share where the player with MORE of X had the better best season")
tests = [("pht", "height vs his position's average"), ("ape", "wingspan minus height"), ("pws", "wingspan vs position average"),
         ("preach", "standing reach vs position average"), ("bpm", "box plus-minus (reference)")]
res = {}
for key, lab in tests:
    w, t = pairs(key); lo, hi = boot(key); res[key] = (w, t)
    print(f"  {lab:38s} {w/t:5.1%} of {t:3d} pairs  (90% range {lo:.0%}-{hi:.0%})")
print("\nBy position (pairs where both are bigs = Forward/Center, or both guards)")
for grp, ps in (("guards", {"Guard"}), ("bigs", {"Forward", "Center"})):
    rows = [r for r in R if r["pos"] in ps]
    for key, lab in tests[:4]:
        w, t = pairs(key, rows=rows)
        if t: print(f"  {grp:6s} {lab:38s} {w/t:5.1%} of {t:3d}")
# does it add to draft slot? held-out-class logistic, useful/star, players with combine data only
def fit(X, y, l2=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = np.c_[np.ones(len(X)), (X - mu) / sd]; w = np.zeros(Z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hs = Z.T @ (Z * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(Hs, g)
    return (lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ w))), w
def edge(rows, fx, tgt):
    Y = np.array([r[tgt] for r in rows], float); X = np.array([fx(r) for r in rows], float); P = np.zeros(len(rows))
    for c in sorted({r["cls"] for r in rows}):
        tr = [i for i, r in enumerate(rows) if r["cls"] != c]; te = [i for i, r in enumerate(rows) if r["cls"] == c]
        P[te] = fit(X[tr], Y[tr])[0](X[te])
    base = np.array([Y[[j for j, s in enumerate(rows) if s["cls"] != r["cls"]]].mean() for r in rows])
    return 1 - ((P - Y) ** 2).mean() / ((base - Y) ** 2).mean()
rc = [r for r in R if r["ape"] is not None and r["preach"] is not None]
print(f"\nAdded to draft slot (held-out classes; {len(rc)} players with combine data): edge over guessing")
for tgt in ("useful", "star"):
    s = edge(rc, lambda r: [math.log(r["pick"])], tgt)
    print(f"  {tgt:6s} slot only {s:.1%}", end="")
    for key, lab in (("pht", "+pos height"), ("ape", "+wingspan-height"), ("preach", "+pos reach")):
        print(f" | {lab} {edge(rc, lambda r, k=key: [math.log(r['pick']), r[k]], tgt):.1%}", end="")
    print()
_, w = fit(np.array([[math.log(r["pick"]), r["ape"]] for r in rc]), np.array([r["useful"] for r in rc], float))
print("  useful-model weights (slot, wingspan-height):", np.round(w[1:], 2))
# effect size: picks 15-45, top quarter vs rest by wingspan minus height
rs = [r for r in rc if 15 <= r["pick"] <= 45]; q = np.percentile([r["ape"] for r in rs], 75); ql = np.percentile([r["ape"] for r in rs], 25)
for lab, g in (("top quarter", [r for r in rs if r["ape"] >= q]), ("middle", [r for r in rs if ql < r["ape"] < q]), ("bottom quarter", [r for r in rs if r["ape"] <= ql])):
    print(f"  picks 15-45 wingspan-height {lab:14s}: n={len(g):3d} useful {np.mean([r['useful'] for r in g]):.0%} star {np.mean([r['star'] for r in g]):.0%} avg pick {np.mean([r['pick'] for r in g]):.0f}")
print(f"  (cutoffs: top quarter >= +{q:.1f} in, bottom <= +{ql:.1f} in)")
json.dump([{k: r.get(k) for k in ("name", "cls", "pick", "pos", "ht", "pht", "ws", "ape", "preach", "best", "useful", "star")} for r in R], open("length_rows.json", "w"))
