import json, sys, numpy as np, collections
R = json.load(open(sys.argv[1]))
print(f"{len(R)} player-dates, {len({(r['season'], r['name']) for r in R})} young players; base breakout rate (rest of season) {np.mean([r['brk'] for r in R]):.1%}")
def show(lab, g):
    if not g: print(f"  {lab:52s} n=0"); return
    print(f"  {lab:52s} n={len(g):5d} breakout {np.mean([r['brk'] for r in g]):5.1%}  role kept {np.mean([r['kept'] for r in g]):5.1%}  rest-of-season {np.mean([r['fut_m'] for r in g]):4.1f} min / {np.mean([r['fut_f'] for r in g]):4.1f} pts")
print("\nBy minutes jump (last 21 days vs earlier):")
for lo, hi in ((-99, 0), (0, 3), (3, 6), (6, 10), (10, 99)):
    show(f"jump {lo} to {hi}", [r for r in R if lo <= r["jump"] < hi])
print("\nJump 3+ by number of games in the window:")
for lo, hi in ((1, 4), (4, 7), (7, 99)):
    show(f"{lo}-{hi-1 if hi < 99 else '+'} games", [r for r in R if r["jump"] >= 3 and lo <= r["n_rec"] < hi])
print("\nJump 3+ with vs without an absent teammate (24+ min) opening the role:")
show("absent teammate", [r for r in R if r["jump"] >= 3 and r["opened"]])
show("no absent teammate", [r for r in R if r["jump"] >= 3 and not r["opened"]])
print("\nRadar score x minutes jump:")
for s_lab, s in (("score 75+", lambda r: r["score"] >= 75), ("score 50-75", lambda r: 50 <= r["score"] < 75), ("score under 50", lambda r: r["score"] < 50)):
    for j_lab, j in (("jump 3+", lambda r: r["jump"] >= 3), ("no jump", lambda r: r["jump"] < 3)):
        show(f"{s_lab}, {j_lab}", [r for r in R if s(r) and j(r)])
print("\nRecent points vs minutes: among jump 3+, does a points jump matter too?")
for lab, f in (("points also up 5+", lambda r: r["rec_f"] - r["early_f"] >= 5), ("points up under 5", lambda r: r["rec_f"] - r["early_f"] < 5)):
    show(lab, [r for r in R if r["jump"] >= 3 and f(r)])
# first-flag timing: for players who broke out, when did the jump 3+ flag first fire relative to their breakout becoming obvious
