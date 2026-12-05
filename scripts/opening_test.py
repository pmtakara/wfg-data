"""In-season 'opening now' test on past seasons' daily box scores.
Decision dates T: every 7 days from Nov 20 to Feb 26. Pool at T: age <= 24, 8+ games before T, under 26 min/game and
under 22 league pts/game before the recent window (not already broken out). Recent window = the 21 days before T.
Outcome = rest of the season after T (10+ games): breakout = 22+ min and 22+ pts/game; also 'role kept' = rest-of-season
minutes within 2 of the recent window's.
Signals: minutes jump (recent minus earlier), games in the window, a teammate with 24+ earlier min/game missing half or more
of the team's recent games (injury/absence opening), and the radar score at T (50% talent + 50% youth, percentiles at T)."""
import re, os, sys, glob, datetime, collections, numpy as np
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=.25, fg3=.5, orb=1.5, drb=1)
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except ValueError: return 0.0
def ages_from_totals(path):
    h = open(path, encoding="utf-8", errors="ignore").read(); out = {}
    t = re.search(r'<table[^>]*id="totals_stats"[^>]*>(.*?)</table>', h, re.S).group(1)
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S):
        c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        n = re.sub(r"<.*?>", "", c.get("name_display", "")).strip()
        if n and n not in out and c.get("age"): out[n] = num(c["age"])
    return out
def load(folder):
    G = collections.defaultdict(list); team_days = collections.defaultdict(set)
    for f in sorted(glob.glob(f"{folder}/d_*.html")):
        d = datetime.date.fromisoformat(f[-15:-5]); h = open(f, encoding="utf-8", errors="ignore").read()
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
            if "player" not in c or not re.sub(r"<.*?>", "", c.get("pts", "")).strip().isdigit(): continue
            mp = re.sub(r"<.*?>", "", c.get("mp", "")); m = int(mp.split(":")[0]) + int(mp.split(":")[1]) / 60 if ":" in mp else 0
            if m <= 0: continue
            team = re.sub(r"<.*?>", "", c.get("team_id", "")).strip(); n = re.sub(r"<.*?>", "", c["player"]).strip()
            G[n].append((d, team, m, sum(num(c.get(k)) * v for k, v in W.items()))); team_days[team].add(d)
    return G, team_days
def pct(vals):
    o = np.argsort(np.argsort(vals)); return 100 * o / max(len(vals) - 1, 1)
def build(folder, totals, season_start_year):
    G, TD = load(folder); AGE = ages_from_totals(totals); rows = []
    y = season_start_year; T = datetime.date(y, 11, 20); end = datetime.date(y + 1, 2, 26)
    while T <= end:
        R0 = T - datetime.timedelta(days=21); pool = []
        for n, g in G.items():
            age = AGE.get(n)
            if age is None or age > 24: continue
            early = [x for x in g if x[0] < R0]; rec = [x for x in g if R0 <= x[0] < T]; fut = [x for x in g if x[0] >= T]
            before = early + rec
            if len(before) < 8: continue
            em = np.mean([x[2] for x in early]) if early else 0.0; ef = np.mean([x[3] for x in early]) if early else 0.0
            if em >= 26 or ef >= 22: continue
            team = rec[-1][1] if rec else before[-1][1]
            team_rec = [d for d in TD[team] if R0 <= d < T]
            rm = np.mean([x[2] for x in rec]) if rec else 0.0; rf = np.mean([x[3] for x in rec]) if rec else 0.0
            # absent teammates: 24+ min/game before the window, missed half or more of the team's recent games
            opened = False
            for m2, g2 in G.items():
                if m2 == n: continue
                e2 = [x for x in g2 if x[0] < R0 and x[1] == team]
                if len(e2) < 8 or np.mean([x[2] for x in e2]) < 24: continue
                played = sum(1 for x in g2 if R0 <= x[0] < T and x[1] == team)
                if team_rec and played <= len(team_rec) / 2: opened = True; break
            fm = np.mean([x[2] for x in fut]) if fut else 0.0; ff = np.mean([x[3] for x in fut]) if fut else 0.0
            mins = sum(x[2] for x in before)
            pool.append(dict(season=y, T=T, name=n, age=age, n_rec=len(rec), early_m=em, rec_m=rm, jump=rm - em, early_f=ef, rec_f=rf,
                             f36=sum(x[3] for x in before) / mins * 36, opened=opened, fut_g=len(fut), fut_m=fm, fut_f=ff,
                             brk=int(len(fut) >= 10 and fm >= 22 and ff >= 22), kept=int(len(fut) >= 10 and fm >= rm - 2)))
        if pool:
            tp = pct(np.array([p["f36"] for p in pool])); yp = pct(np.array([-p["age"] for p in pool]) + np.random.RandomState(0).rand(len(pool)) * 1e-3)
            for p, a, b in zip(pool, tp, yp): p["score"] = 0.5 * a + 0.5 * b
        rows += pool; T += datetime.timedelta(days=7)
    return rows
if __name__ == "__main__":
    import json
    rows = []
    for folder, totals, y in (("d2024", "/tmp/dh/data/totals_2024.html", 2023), ("d2025", "/tmp/dh/data/totals_2025.html", 2024)):
        if len(glob.glob(f"{folder}/d_*.html")) > 150: rows += build(folder, totals, y)
    json.dump([{k: (str(v) if isinstance(v, datetime.date) else v) for k, v in r.items()} for r in rows], open("opening_rows.json", "w"))
    print("rows", len(rows), "player-dates;", len({(r['season'], r['name']) for r in rows}), "players")
