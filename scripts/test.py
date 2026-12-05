"""Does the talent-count model add anything beyond NBA draft slot?
Model = full-season version (final college season, like the March/after-draft read): production/40 in league scoring,
steals+blocks/40, minutes, age, height, schedule strength. Chances are out-of-sample (leave one draft class out).
Outcomes within first 4 NBA seasons: star = top 30 in league pts/game, useful = top 100, best = best season pts/game (10+ games)."""
import re, os, json, math, random, statistics as st
import numpy as np
from sklearn.linear_model import LogisticRegression
B = os.path.dirname(os.path.abspath(__file__)); D = f"{B}/data"; C = f"{D}/cbb"
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=0.25, fg3=0.5, orb=1.5, drb=1)
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except: return None
def norm(s):
    import unicodedata
    return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
def trs(h):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        yield tr, dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
season = {}
for y in range(2009, 2027):
    h = open(f"{D}/totals_{y}.html", encoding="utf-8").read()
    m = re.search(r'<table[^>]*id="totals_stats".*?</table>', h, re.S); seen = {}
    for tr, c in trs(m.group(0)):
        pid = re.search(r'/players/\w/(\w+)\.html', tr)
        if not pid or pid.group(1) in seen: continue
        g = num(c.get("games")) or 0
        if not g: continue
        fp = sum((num(c.get(k)) or 0) * v for k, v in W.items())
        seen[pid.group(1)] = dict(g=g, fpg=fp / g, age=num(c.get("age")))
    gmax = max(v["g"] for v in seen.values())
    q = sorted((v["fpg"] for v in seen.values() if v["g"] >= gmax / 2), reverse=True)
    season[y] = dict(p=seen, cut30=q[29], cut100=q[99], gmin=gmax / 2)
SOS = {}
for y in range(2008, 2023):
    h = open(f"{C}/ratings_{y}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    for tr, c in trs(h):
        sch = re.sub(r"<.*?>", "", c.get("school_name", "")).strip()
        if sch and num(c.get("sos")) is not None: SOS[(y, norm(sch))] = num(c.get("sos"))
CLASS_AGE = {"FR": 19.4, "SO": 20.4, "JR": 21.4, "SR": 22.4, "GR": 23.2}
idx = json.load(open(f"{D}/index.json"))
rows = []
for p in idx.values():
    y = p["draft"]; s = None; height = sos = cls = None
    if p.get("slug"):
        h = open(f"{C}/{p['slug']}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
        ht = re.search(r'>(\d)-(\d+)</span>', h); height = int(ht.group(1)) * 12 + int(ht.group(2)) if ht else None
        m = re.search(r'<table[^>]*id="players_totals".*?</table>', h, re.S)
        yid = f"{y-1}-{str(y)[2:]}"; tot = {}
        for tr, c in (trs(m.group(0)) if m else []):
            if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() != yid: continue
            team = re.sub(r"<.*?>", "", c.get("team_name_abbr", "")).strip()
            cls = re.sub(r"<.*?>", "", c.get("class", "")).strip().upper() or cls
            sos = SOS.get((y, norm(team)), sos)
            for k in ("games", "mp", "pts", "ast", "stl", "blk", "tov", "fg", "fg3", "orb", "trb"):
                tot[k] = tot.get(k, 0) + (num(c.get(k)) or 0)
            tot["has_orb"] = num(c.get("orb")) is not None
        if tot.get("mp", 0) >= 100 and tot.get("games", 0) >= 5:
            orb = tot["orb"] if tot.get("has_orb") else 0.3 * tot["trb"]
            fp = tot["pts"] + tot["ast"] + 2 * tot["stl"] + 2 * tot["blk"] - tot["tov"] + 0.25 * tot["fg"] + 0.5 * tot["fg3"] + 1.5 * orb + (tot["trb"] - orb)
            s = dict(fp40=fp / tot["mp"] * 40, stk40=(tot["stl"] + tot["blk"]) / tot["mp"] * 40, mpg=tot["mp"] / tot["games"])
    nba = [season.get(y + i, {}).get("p", {}).get(p.get("bbr") or "") for i in range(1, 5)]
    age = None
    for i, v in enumerate(nba):
        if v and v.get("age"): age = v["age"] - i - 0.6; break
    if age is None: age = CLASS_AGE.get(cls, 21.4)
    star = useful = 0; best = 0.0
    for i, v in enumerate(nba):
        S = season.get(y + i + 1)
        if v and S:
            if v["g"] >= S["gmin"]: star |= v["fpg"] >= S["cut30"]; useful |= v["fpg"] >= S["cut100"]
            if v["g"] >= 10: best = max(best, v["fpg"])
    rows.append(dict(name=p["name"], cls=y, pick=p["pick"], s=s, age=age, height=height, sos=sos, star=int(star), useful=int(useful), best=best))
have = [r for r in rows if r["s"]]
fill = dict(height=st.median(r["height"] for r in have if r["height"]), sos=st.median(r["sos"] for r in have if r["sos"] is not None))
def X(r): s = r["s"]; return [s["fp40"], s["stk40"], s["mpg"], r["age"], r["height"] or fill["height"], r["sos"] if r["sos"] is not None else fill["sos"]]
years = sorted({r["cls"] for r in have})
for key in ("star", "useful"):
    for y in years:
        tr = [r for r in have if r["cls"] != y]; te = [r for r in have if r["cls"] == y]
        Xt = np.array([X(r) for r in tr]); mu, sd = Xt.mean(0), Xt.std(0) + 1e-9
        m = LogisticRegression(C=0.5, max_iter=3000).fit((Xt - mu) / sd, [r[key] for r in tr])
        for r, q in zip(te, m.predict_proba((np.array([X(r) for r in te]) - mu) / sd)[:, 1]): r["p_" + key] = float(q)
lg = lambda q: math.log(max(q, 1e-4) / (1 - max(q, 1e-4)))
out = {"players": len(rows), "with_college_stats": len(have), "matched_pages": sum(1 for p in idx.values() if p.get("slug"))}
# Test 1: does model chance add to draft slot? Nested out-of-sample comparison.
def ll(y, q): return -(y * math.log(q) + (1 - y) * math.log(1 - q))
for key in ("star", "useful"):
    base, both = [], []
    for y in years:
        tr = [r for r in have if r["cls"] != y]; te = [r for r in have if r["cls"] == y]
        f1 = LogisticRegression(C=10, max_iter=3000).fit([[math.log(r["pick"])] for r in tr], [r[key] for r in tr])
        f2 = LogisticRegression(C=10, max_iter=3000).fit([[math.log(r["pick"]), lg(r["p_" + key])] for r in tr], [r[key] for r in tr])
        for r in te:
            q1 = f1.predict_proba([[math.log(r["pick"])]])[0, 1]; q2 = f2.predict_proba([[math.log(r["pick"]), lg(r["p_" + key])]])[0, 1]
            base.append(ll(r[key], min(max(q1, 1e-4), 1 - 1e-4))); both.append(ll(r[key], min(max(q2, 1e-4), 1 - 1e-4)))
    fall = LogisticRegression(C=10, max_iter=3000).fit([[math.log(r["pick"]), lg(r["p_" + key])] for r in have], [r[key] for r in have])
    out[f"test1_{key}"] = dict(miss_slot_only=round(st.mean(base), 4), miss_slot_plus_model=round(st.mean(both), 4),
                               improvement_pct=round(100 * (st.mean(base) - st.mean(both)) / st.mean(base), 1),
                               model_weight=round(float(fall.coef_[0][1]), 2), slot_weight=round(float(fall.coef_[0][0]), 2))
# Test 2: Peter's range (NBA picks 8-35). Same-class pairs drafted within 3 picks: does the player the model liked more do better?
for lo, hi, lab in ((8, 35, "picks 8-35"), (1, 45, "all picks 1-45")):
    win = tie = n = 0; win_big = n_big = 0
    for y in years:
        cl = [r for r in have if r["cls"] == y and lo <= r["pick"] <= hi]
        for i in range(len(cl)):
            for j in range(i + 1, len(cl)):
                a, b = cl[i], cl[j]
                if abs(a["pick"] - b["pick"]) > 3: continue
                if a["best"] == b["best"]: tie += 1; continue
                hiM, loM = (a, b) if a["p_useful"] > b["p_useful"] else (b, a)
                n += 1; win += hiM["best"] > loM["best"]
                if hiM["p_useful"] >= 1.5 * loM["p_useful"]:
                    n_big += 1; win_big += hiM["best"] > loM["best"]
    out[f"test2_pairs_{lab}"] = dict(pairs=n, model_pick_did_better_pct=round(100 * win / n, 1), both_zero_ties=tie,
                                     clear_disagreements=n_big, clear_model_pick_better_pct=round(100 * win_big / max(n_big, 1), 1))
# Test 3: within picks 8-35, split by model chance relative to what's normal for the slot
rng = [r for r in have if 8 <= r["pick"] <= 35]
fit = np.polyfit([math.log(r["pick"]) for r in have], [lg(r["p_useful"]) for r in have], 1)
for r in rng: r["resid"] = lg(r["p_useful"]) - np.polyval(fit, math.log(r["pick"]))
rng.sort(key=lambda r: r["resid"]); k = len(rng) // 3
for lab, grp in (("model liked less than slot", rng[:k]), ("middle", rng[k:2 * k]), ("model liked more than slot", rng[2 * k:])):
    out[f"test3_{lab}"] = dict(n=len(grp), avg_pick=round(st.mean(r["pick"] for r in grp), 1), useful_pct=round(100 * st.mean(r["useful"] for r in grp), 1),
                               star_pct=round(100 * st.mean(r["star"] for r in grp), 1), avg_best_season=round(st.mean(r["best"] for r in grp), 1))
# by era check (stability): first half vs second half of classes, test 2 pairs picks 8-35
for era, yy in (("2008-2014", range(2008, 2015)), ("2015-2022", range(2015, 2023))):
    win = n = 0
    for y in yy:
        cl = [r for r in have if r["cls"] == y and 8 <= r["pick"] <= 35]
        for i in range(len(cl)):
            for j in range(i + 1, len(cl)):
                a, b = cl[i], cl[j]
                if abs(a["pick"] - b["pick"]) > 3 or a["best"] == b["best"]: continue
                hiM, loM = (a, b) if a["p_useful"] > b["p_useful"] else (b, a); n += 1; win += hiM["best"] > loM["best"]
    out[f"test2_era_{era}"] = dict(pairs=n, model_pick_did_better_pct=round(100 * win / max(n, 1), 1))
# examples: picks 8-35, biggest model-over-slot players, and how they turned out
ex = sorted(rng, key=lambda r: -r["resid"])[:12]
out["examples_model_liked_more"] = [(r["name"], r["cls"], r["pick"], round(r["p_useful"], 2), r["best"] and round(r["best"], 1), "useful" if r["useful"] else "") for r in ex]
json.dump(out, open(f"{D}/test_result.json", "w"), indent=1)
print(json.dumps(out, indent=1))
