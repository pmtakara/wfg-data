"""Calibration check: are the model's star/useful chances honest? Leave-one-class-out on drafted college players 2010-2022 (picks 1-45).
College-only model (no draft slot): production per 40 in our scoring, steals+blocks per 40, rebounds per 40 (size stand-in), age.
Also a draft-slot-only model for comparison."""
import json, math, sys, numpy as np
H = json.load(open(sys.argv[1])); F = H["fields"]; R = [dict(zip(F, r)) for r in H["rows"]]
R = [r for r in R if r["fp40"] is not None and r["age"] is not None]
def feats(r, kind):
    if kind == "college": return [r["fp40"], (r["stl40"] or 0) + (r["blk40"] or 0), r["reb40"] or 0, r["age"]]
    if kind == "slot": return [math.log(r["pick"])]
    return [r["fp40"], (r["stl40"] or 0) + (r["blk40"] or 0), r["reb40"] or 0, r["age"], math.log(r["pick"])]
def fit(X, y, l2=1.0):
    mu, sd = X.mean(0), X.std(0) + 1e-9; Z = np.c_[np.ones(len(X)), (X - mu) / sd]; w = np.zeros(Z.shape[1])
    for _ in range(50):
        p = 1 / (1 + np.exp(-Z @ w)); g = Z.T @ (p - y) + l2 * np.r_[0, w[1:]]
        Hs = Z.T @ (Z * (p * (1 - p))[:, None]) + l2 * np.diag(np.r_[0, np.ones(len(w) - 1)]); w -= np.linalg.solve(Hs, g)
    return lambda Xn: 1 / (1 + np.exp(-np.c_[np.ones(len(Xn)), (Xn - mu) / sd] @ w))
classes = sorted({r["cls"] for r in R}); out = {}
for kind in ("college", "slot", "both"):
    for tgt in ("star", "useful"):
        P = np.zeros(len(R)); Y = np.array([r[tgt] for r in R], float)
        for c in classes:
            tr = [i for i, r in enumerate(R) if r["cls"] != c]; te = [i for i, r in enumerate(R) if r["cls"] == c]
            X = np.array([feats(r, kind) for r in R], float)
            P[te] = fit(X[tr], Y[tr])(X[te])
        # baseline guess = training base rate (leave-one-out)
        base = np.array([Y[[j for j, s in enumerate(R) if s["cls"] != r["cls"]]].mean() for r in R])
        skill = 1 - ((P - Y) ** 2).mean() / ((base - Y) ** 2).mean()
        out[(kind, tgt)] = (P, Y, skill)
cuts = {"star": [0, .05, .10, .20, .35, 1.01], "useful": [0, .15, .30, .50, .70, 1.01]}
for kind in ("college", "slot", "both"):
    print(f"\n=== {kind} ===")
    for tgt in ("star", "useful"):
        P, Y, skill = out[(kind, tgt)]
        print(f"{tgt}: edge over guessing {skill*100:.0f}%  (players {len(Y)}, actual {int(Y.sum())})")
        c = cuts[tgt]
        for a, b in zip(c, c[1:]):
            m = (P >= a) & (P < b)
            if m.sum(): print(f"  said {a*100:.0f}-{min(b,1)*100:.0f}%: n={m.sum():3d}  model avg {P[m].mean()*100:4.1f}%  actual {Y[m].mean()*100:4.1f}%  ({int(Y[m].sum())})")
# split halves: is calibration stable over time?
P, Y, _ = out[("college", "star")]; cl = np.array([r["cls"] for r in R])
for lo, hi in ((2010, 2015), (2016, 2022)):
    m = (cl >= lo) & (cl <= hi); top = m & (P >= .2)
    print(f"college star {lo}-{hi}: said>=20% n={top.sum()} model {P[top].mean()*100:.0f}% actual {Y[top].mean()*100:.0f}%; overall model {P[m].mean()*100:.1f}% actual {Y[m].mean()*100:.1f}%")
