"""Combine athletic tests as a tiebreaker among players drafted close together (same method as length.py).
Each test is compared with the average at the player's college position; times are flipped so higher = better."""
import json, csv, re, math, random, unicodedata, sys, collections
import numpy as np
H = json.load(open(sys.argv[1])); F = H["fields"]; R = [dict(zip(F, r)) for r in H["rows"]]
HT = json.load(open(sys.argv[2])); C = list(csv.DictReader(open(sys.argv[3], encoding="utf-8", errors="ignore")))
R = [r for r in R if f"{r['name']}|{r['cls']}" in HT]
for r in R: r["pos"] = HT[f"{r['name']}|{r['cls']}"]["pos"]
def norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s); return re.sub(r"[^a-z]", "", s)
TESTS = [("STANDING_VERTICAL_LEAP", 1, "standing vertical"), ("MAX_VERTICAL_LEAP", 1, "max vertical"),
         ("LANE_AGILITY_TIME", -1, "lane agility (faster)"), ("THREE_QUARTER_SPRINT", -1, "3/4-court sprint (faster)"),
         ("MODIFIED_LANE_AGILITY_TIME", -1, "shuttle (faster)"), ("BENCH_PRESS", 1, "bench press reps")]
comb = collections.defaultdict(list)
for c in C:
    try: y = int(c["SEASON"])
    except ValueError: continue
    vals = {}
    for k, sgn, _ in TESTS:
        try: vals[k] = sgn * float(c[k])
        except (ValueError, KeyError): pass
    comb[norm(c["PLAYER_NAME"])].append((y, vals))
for r in R:
    m = [x for x in comb.get(norm(r["name"]), []) if x[0] <= r["cls"]]
    r["t"] = {}
    for y, vals in sorted(m):  # latest measurement wins
        r["t"].update(vals)
for k, _, _ in TESTS:
    avg = collections.defaultdict(list)
    for r in R:
        if k in r["t"]: avg[r["pos"]].append(r["t"][k])
    A = {p: np.mean(v) for p, v in avg.items()}
    for r in R: r[k] = r["t"][k] - A[r["pos"]] if k in r["t"] else None
# composite: average z-score of available tests (needs 3+)
Z = {}
for k, _, _ in TESTS:
    v = [r[k] for r in R if r[k] is not None]; Z[k] = (np.mean(v), np.std(v))
for r in R:
    zs = [(r[k] - Z[k][0]) / Z[k][1] for k, _, _ in TESTS[:4] if r[k] is not None]
    r["ath"] = float(np.mean(zs)) if len(zs) >= 3 else None
def pairs(key, rows=None, lo=8, hi=45, gap=3, cls_sample=None):
    rows = rows or R; w = t = 0
    rs = [r for r in rows if lo <= r["pick"] <= hi and r.get(key) is not None and r["best"] is not None]
    if cls_sample is not None: rs = [dict(r, _k=i) for i, c in enumerate(cls_sample) for r in rs if r["cls"] == c]
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            if a["cls"] != b["cls"] or a.get("_k") != b.get("_k") or abs(a["pick"] - b["pick"]) > gap or a[key] == b[key] or a["best"] == b["best"]: continue
            h, l = (a, b) if a[key] > b[key] else (b, a); t += 1; w += h["best"] > l["best"]
    return w, t
def boot(key, **kw):
    cl = sorted({r["cls"] for r in R}); random.seed(1); out = []
    for _ in range(300):
        w, t = pairs(key, cls_sample=[random.choice(cl) for _ in cl], **kw)
        if t: out.append(w / t)
    out.sort(); return out[int(.05 * len(out))], out[int(.95 * len(out))]
print(f"players {len(R)}; tested in each event:", {lab: sum(r[k] is not None for r in R) for k, _, lab in TESTS}, "| composite (3+ of the first 4):", sum(r['ath'] is not None for r in R))
print("Head-to-head (picks 8-45, within 3 picks), better-than-position-average athlete wins:")
for k, _, lab in TESTS + [("ath", 1, "athletic composite (verticals, agility, sprint)"), ("bpm", 1, "box plus-minus (reference)")]:
    w, t = pairs(k); lo, hi = boot(k)
    e = [f"{a}-{str(b)[2:]}: {ww/tt:.0%}" for a, b in ((2010, 2015), (2016, 2022)) for ww, tt in [pairs(k, rows=[r for r in R if a <= r['cls'] <= b])] if tt]
    print(f"  {lab:48s} {w/t:5.1%} of {t:3d}  (90% range {lo:.0%}-{hi:.0%}; {', '.join(e)})")
for grp, ps in (("guards", {"Guard"}), ("bigs", {"Forward", "Center"})):
    w, t = pairs("ath", rows=[r for r in R if r["pos"] in ps]); print(f"  composite, {grp} only: {w/t:.0%} of {t}")
# with box plus-minus: when they agree vs disagree
both = dis = wb = wd = 0
rs = [r for r in R if 8 <= r["pick"] <= 45 and r["bpm"] is not None and r["ath"] is not None and r["best"] is not None]
for i, a in enumerate(rs):
    for b in rs[i + 1:]:
        if a["cls"] != b["cls"] or abs(a["pick"] - b["pick"]) > 3 or a["bpm"] == b["bpm"] or a["best"] == b["best"]: continue
        hb = a if a["bpm"] > b["bpm"] else b; ha = a if a["ath"] > b["ath"] else b; win = a if a["best"] > b["best"] else b
        if hb is ha: both += 1; wb += win is hb
        else: dis += 1; wd += win is hb
print(f"Box plus-minus and athleticism agree: higher-plus-minus player wins {wb/both:.0%} of {both}; disagree: plus-minus side wins {wd/dis:.0%} of {dis}")
