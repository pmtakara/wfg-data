"""College signals as tiebreakers among players drafted close together (same pairs test as box plus-minus):
year-over-year improvement in league points per 40, free-throw %, offensive rebounds per 40, assist-to-turnover ratio,
plus steals+blocks and 3-point attempts for reference. Data: lens_history + archived college pages."""
import json, re, sys, os, random, collections
import numpy as np
H = json.load(open(sys.argv[1])); F = H["fields"]; R = [dict(zip(F, r)) for r in H["rows"]]
idx = json.load(open(sys.argv[2])); CBB = sys.argv[3]
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=.25, fg3=.5, orb=1.5, drb=1)
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except ValueError: return None
for r in R:
    r["imp"] = None; e = idx.get(f"{r['name']}|{r['cls']}")
    if e and e.get("slug") and os.path.exists(f"{CBB}/{e['slug']}.html"):
        h = open(f"{CBB}/{e['slug']}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
        m = re.search(r'<table[^>]*id="players_totals"[^>]*>(.*?)</table>', h, re.S); seas = []
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(1) if m else "", re.S):
            c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S)); yr = re.sub(r"<.*?>", "", c.get("year_id", "")).strip()
            mp = num(c.get("mp"))
            if re.match(r"\d{4}-\d{2}$", yr) and mp and int(yr[:4]) + 1 <= r["cls"]:
                seas.append((yr, mp, sum((num(c.get(k)) or 0) * w for k, w in W.items()) / mp * 40))
        seas.sort()
        if len(seas) >= 2 and seas[-2][1] >= 200: r["imp"] = seas[-1][2] - seas[-2][2]
        r["nseas"] = len(seas)
    r["ato"] = (r["ast40"] / r["tov40"]) if r["ast40"] is not None and r["tov40"] else None
    r["stk"] = (r["stl40"] or 0) + (r["blk40"] or 0)
def pairs(key, rows, lo=8, hi=45, gap=3, cls_sample=None):
    w = t = 0; rs = [r for r in rows if lo <= r["pick"] <= hi and r.get(key) is not None and r["best"] is not None]
    if cls_sample is not None: rs = [dict(r, _k=i) for i, c in enumerate(cls_sample) for r in rs if r["cls"] == c]
    for i, a in enumerate(rs):
        for b in rs[i + 1:]:
            if a["cls"] != b["cls"] or a.get("_k") != b.get("_k") or abs(a["pick"] - b["pick"]) > gap or a[key] == b[key] or a["best"] == b["best"]: continue
            h, l = (a, b) if a[key] > b[key] else (b, a); t += 1; w += h["best"] > l["best"]
    return w, t
def boot(key, rows):
    cl = sorted({r["cls"] for r in R}); random.seed(1); out = []
    for _ in range(300):
        w, t = pairs(key, rows, cls_sample=[random.choice(cl) for _ in cl])
        if t: out.append(w / t)
    out.sort(); return out[int(.05 * len(out))], out[int(.95 * len(out))]
print(f"players {len(R)}; with a prior college season of 200+ minutes: {sum(r['imp'] is not None for r in R)}")
tests = [("imp", "improvement vs previous college season", R), ("ft", "free-throw %", R), ("oreb40", "offensive rebounds per 40", R),
         ("ato", "assist-to-turnover ratio", R), ("stk", "steals + blocks per 40", R), ("fg3a40", "3-point attempts per 40", R), ("bpm", "box plus-minus (reference)", R)]
print("Head-to-head (picks 8-45, drafted within 3 picks): the player with MORE of X had the better best season")
for key, lab, rows in tests:
    w, t = pairs(key, rows); lo, hi = boot(key, rows)
    eras = " | ".join(f"{a}-{str(b)[2:]}: {ww/tt:.0%}" for a, b in ((2010, 2015), (2016, 2022)) for ww, tt in [pairs(key, [r for r in rows if a <= r["cls"] <= b])] if tt)
    print(f"  {lab:40s} {w/t:5.1%} of {t:3d} (90% range {lo:.0%}-{hi:.0%}; {eras})")
print("Within position groups:")
for grp in ("G", "F"):
    rows = [r for r in R if r["grp"] == grp]
    print(f"  {'guards' if grp=='G' else 'forwards/centers':16s}", " | ".join(f"{lab.split(' ')[0]} {w/t:.0%} of {t}" for key, lab, _ in tests[:4] for w, t in [pairs(key, rows)] if t))
