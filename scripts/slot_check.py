"""How early do standings predict the next rookie draft order? Uses Sleeper matchups for a finished season and that
season's following rookie draft order. Usage: python3 slot_check.py <season_league_id> <next_draft_id>"""
import json, sys, urllib.request, collections, numpy as np
get = lambda p: json.load(urllib.request.urlopen("https://api.sleeper.app/v1" + p, timeout=60))
L, DR = sys.argv[1], sys.argv[2]
slot = {v: int(k) for k, v in get(f"/draft/{DR}")["slot_to_roster_id"].items()}
pf, wins = collections.Counter(), collections.Counter()
sp = lambda a, b: np.corrcoef(np.argsort(np.argsort(a)), np.argsort(np.argsort(b)))[0, 1]
for w in range(1, 22):
    m = get(f"/league/{L}/matchups/{w}") or []; g = collections.defaultdict(list)
    for x in m: pf[x["roster_id"]] += x.get("points") or 0; g[x["matchup_id"]].append(x)
    for mid, pp in g.items():
        if mid is not None and len(pp) == 2:
            a, b = pp; wins[a["roster_id"] if a["points"] > b["points"] else b["roster_id"]] += 1
    R = sorted(slot)
    for lab, key in (("record", lambda r: (wins[r], pf[r])), ("points scored", lambda r: pf[r])):
        rk = {r: i + 1 for i, r in enumerate(sorted(R, key=key))}
        print(f"week {w:2d} {lab:13s}: correlation {sp([rk[r] for r in R], [slot[r] for r in R]):+.2f}, off by {np.mean([abs(rk[r]-slot[r]) for r in R]):.1f} slots")
