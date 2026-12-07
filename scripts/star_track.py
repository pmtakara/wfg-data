"""Star track: chance that a young NBA player (22 or under; Basketball-Reference age as of Feb 1) becomes a star (top 30 in our league's points per game)
or useful (top 100) within the next 4 seasons, from his current NBA season.
Inputs: age (Basketball-Reference season age), draft slot (log; undrafted = 61), league points per 40, minutes per game,
and box plus-minus. Fit on 2009-2022 seasons with 300+ minutes, ages 22 and under (widened from 21 on Dec 7 so players like Derik Queen,
21 in December but 22 by Feb 1, are covered; same held-out quality: 28% star / 26% useful, box plus-minus adds 3-4 points) (players already at star level that season are left out).
Held-out test (Dec 7, 2026; one season left out at a time): edge over guessing — stars 30% with box plus-minus vs 25%
without; useful 28% vs 24%. Box plus-minus alone (18% / 16%) beats draft slot alone (9% / 8%).

Usage:
  fit:   python3 star_track.py fit <folder with totals_YYYY.html(.gz), adv_YYYY.html(.gz), draft_YYYY.html(.gz)> <out params.json>
         needs seasons 2009..(last-1) totals + advanced and draft pages 2005..last
  score: python3 star_track.py score <params.json> <totals_CUR.html> <adv_CUR.html> <folder with draft_YYYY.html(.gz)>
         <Sleeper players.json> <Sleeper rosters.json> <out.md>
         Scores every player 22 or under with 150+ minutes this season. Under 300 minutes = "low sample" (box plus-minus is noisy).
"""
import os, re, sys, json, gzip, glob, math
MAXAGE = 22
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=0.25, fg3=0.5, orb=1.5, drb=1)
def read(p):
    if os.path.exists(p): return open(p, encoding="utf-8", errors="ignore").read()
    if os.path.exists(p + ".gz"): return gzip.open(p + ".gz", "rt", encoding="utf-8", errors="ignore").read()
    return None
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except: return None
def table(h, tid):
    m = re.search(r'<table[^>]*id="%s".*?</table>' % tid, h.replace("<!--", "").replace("-->", ""), re.S)
    out = {}
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", m.group(0) if m else "", re.S):
        pid = re.search(r'data-append-csv="([\w.]+)"', tr)
        if not pid or pid.group(1) in out: continue  # first row = combined line for traded players
        out[pid.group(1)] = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
    return out
def season(folder, y):
    t, a = read(f"{folder}/totals_{y}.html"), read(f"{folder}/adv_{y}.html")
    if not t or not a: return None
    T, A = table(t, "totals_stats"), table(a, "advanced")
    out = {}
    for pid, c in T.items():
        g, mp = num(c.get("games")) or 0, num(c.get("mp")) or 0
        if not g: continue
        out[pid] = dict(name=re.sub(r"<.*?>", "", c.get("name_display", c.get("player", ""))).strip(), age=num(c.get("age")),
                        g=g, mp=mp, fp=sum((num(c.get(k)) or 0) * v for k, v in W.items()), bpm=num(A.get(pid, {}).get("bpm")))
    return out
def picks(folder):
    pk = {}
    for f in glob.glob(f"{folder}/draft_*.html") + glob.glob(f"{folder}/draft_*.html.gz"):
        h = read(f.replace(".gz", ""))
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            p = re.search(r'data-stat="pick_overall"[^>]*>(?:<a[^>]*>)?(\d+)', tr); pid = re.search(r"/players/\w/([\w.]+)\.html", tr)
            if p and pid: pk[pid.group(1)] = int(p.group(1))
    return pk
def feats(v, pick): return [v["age"], math.log(pick), v["fp"] / v["mp"] * 40, v["mp"] / v["g"], v["bpm"]]
NAMES = ["age", "log draft slot", "league points per 40", "minutes per game", "box plus-minus"]

if sys.argv[1] == "fit":
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    folder, outp = sys.argv[2], sys.argv[3]
    S = {y: s for y in range(2009, 2031) if (s := season(folder, y))}
    last = max(S); pk = picks(folder)
    cut = {}
    for y, s in S.items():
        gmax = max(v["g"] for v in s.values()); q = sorted((v["fp"] / v["g"] for v in s.values() if v["g"] >= gmax / 2), reverse=True)
        cut[y] = (q[29], q[99], gmax / 2)
    rows = []
    for y in S:
        if y + 4 > last: continue  # needs 4 later seasons
        for pid, v in S[y].items():
            if v["age"] is None or v["age"] > MAXAGE or v["mp"] < 300 or v["bpm"] is None: continue
            star = useful = 0
            for k in range(y + 1, y + 5):
                w = S[k].get(pid)
                if w and w["g"] >= cut[k][2]: star |= w["fp"] / w["g"] >= cut[k][0]; useful |= w["fp"] / w["g"] >= cut[k][1]
            if star and v["fp"] / v["g"] >= cut[y][0]: continue
            rows.append((feats(v, pk.get(pid, 61)), star, useful))
    X = np.array([r[0] for r in rows]); mu, sd = X.mean(0), X.std(0)
    P = dict(built=f"seasons 2009-{last - 4}, {len(rows)} player-seasons", names=NAMES, mu=mu.tolist(), sd=sd.tolist(), models={})
    for i, key in ((1, "star"), (2, "useful")):
        m = LogisticRegression(C=1, max_iter=2000).fit((X - mu) / sd, [r[i] for r in rows])
        P["models"][key] = dict(coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), base_rate=float(np.mean([r[i] for r in rows])))
    json.dump(P, open(outp, "w"), indent=1); print(P["built"], {k: [round(c, 2) for c in v["coef"]] for k, v in P["models"].items()})
else:
    P = json.load(open(sys.argv[2])); tf, af, dfold, plp, rp, outp = sys.argv[3:9]
    folder = os.path.dirname(tf); y = int(re.search(r"(\d{4})", os.path.basename(tf)).group(1))
    T, A = table(read(tf), "totals_stats"), table(read(af), "advanced"); pk = picks(dfold)
    import unicodedata
    def norm(n):
        n = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower(); n = re.sub(r"[^a-z ]", "", n)
        return " ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n).split())
    PL, R = json.load(open(plp)), json.load(open(rp))
    first = {1: "Chad", 2: "Peter", 3: "Vance", 4: "Saka", 5: "Trevor", 6: "Jordan", 7: "Jason", 8: "Nick", 9: "Conlan", 10: "Dave"}
    own = {}
    for r in R:
        for k in ("players", "taxi", "reserve"):
            for p in r.get(k) or []:
                if p in PL: own[norm(PL[p].get("full_name"))] = first.get(r["roster_id"], str(r["roster_id"]))
    def prob(key, x):
        m = P["models"][key]; z = m["intercept"] + sum(c * (v - mu) / sd for c, v, mu, sd in zip(m["coef"], x, P["mu"], P["sd"]))
        return 1 / (1 + math.exp(-z))
    out = []
    for pid, c in T.items():
        g, mp, age, bpm = num(c.get("games")) or 0, num(c.get("mp")) or 0, num(c.get("age")), num(A.get(pid, {}).get("bpm"))
        if not g or age is None or age > MAXAGE or mp < 150 or bpm is None: continue
        v = dict(age=age, g=g, mp=mp, fp=sum((num(c.get(k)) or 0) * w for k, w in W.items()), bpm=bpm)
        name = re.sub(r"<.*?>", "", c.get("name_display", c.get("player", ""))).strip()
        x = feats(v, pk.get(pid, 61))
        out.append(dict(name=name, owner=own.get(norm(name), "free agent"), age=int(age), pick=pk.get(pid), mpg=round(x[3], 1),
                        p40=round(x[2], 1), bpm=bpm, mp=int(mp), star=prob("star", x), useful=prob("useful", x)))
    out.sort(key=lambda r: -r["star"])
    L = [f"**Star track ({y - 1}-{str(y)[2:]} season to date)** — chance of becoming a top-30 (star) or top-100 (useful) player in our scoring within 4 seasons. Model: {P['built']}; base rates {P['models']['star']['base_rate']:.0%} / {P['models']['useful']['base_rate']:.0%}. Under 300 minutes = low sample.", "",
         "| # | Player | Owner | Age | NBA pick | Min/g | Pts per 40 | Box +/- | Star | Useful |", "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for i, r in enumerate(out, 1):
        L.append(f"| {i} | {r['name']}{' (low sample)' if r['mp'] < 300 else ''} | {r['owner']} | {r['age']} | {r['pick'] or 'undrafted'} | {r['mpg']} | {r['p40']} | {r['bpm']:+.1f} | {r['star']:.0%} | {r['useful']:.0%} |")
    open(outp, "w").write("\n".join(L) + "\n"); json.dump(out, open(outp.replace(".md", ".json"), "w"), indent=1)
    print("\n".join(L[:4] + [l for l in L[4:] if "| Peter |" in l]))
