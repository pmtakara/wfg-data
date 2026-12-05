"""Recent form from Basketball-Reference daily box scores (data/daily/d_YYYY-MM-DD.html).
Why: Sleeper's weekly stats endpoint (/stats/nba/regular/{season}/{week}) returns only each week's LAST game, not a weekly
average, so it can't be used for recent form (found Dec 5, 2026). Window = the last 3 league weeks (current week and the
two before it). League week 1 = Tue Oct 20-Sun Oct 25, 2026; week 2 starts Mon Oct 26; each later week starts 7 days on.
Output: data/recent.json {sleeper_id: {gp, min, pts, ast, stl, blk, to, fgm, tpm, oreb, dreb}} (totals over the window)."""
import json, os, re, datetime, unicodedata
from collections import defaultdict
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
P = json.load(open(f"{D}/players.json")); WEEK = json.load(open(f"{D}/league.json"))["settings"]["leg"]
W2 = datetime.date(2026, 10, 26)
start = datetime.date(2026, 10, 20) if WEEK - 2 <= 1 else W2 + datetime.timedelta(days=7 * (WEEK - 4))
def norm(n):
    n = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[^a-z ]", "", n); return " ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n).split())
ids = {}
for pid, p in P.items():
    if p.get("full_name") and p.get("team"): ids.setdefault(norm(p["full_name"]), pid)
MAP = dict(pts="pts", ast="ast", stl="stl", blk="blk", tov="to", fg="fgm", fg3="tpm", orb="oreb", drb="dreb")
out = defaultdict(lambda: defaultdict(float))
early = defaultdict(lambda: [0, 0.0])          # games, minutes before the window (for absent-teammate check)
team_of = {}; team_days = defaultdict(set); played = defaultdict(set)
for f in sorted(os.listdir(f"{D}/daily")):
    d = datetime.date.fromisoformat(f[2:12])
    if d < start:
        h = open(f"{D}/daily/{f}", encoding="utf-8", errors="ignore").read()
        for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
            c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
            if "player" not in c: continue
            pid = ids.get(norm(re.sub(r"<.*?>", "", c["player"])))
            mp = re.sub(r"<.*?>", "", c.get("mp", "")); m = int(mp.split(":")[0]) + int(mp.split(":")[1]) / 60 if ":" in mp else 0
            if pid and m > 0:
                early[pid][0] += 1; early[pid][1] += m; team_of[pid] = re.sub(r"<.*?>", "", c.get("team_id", "")).strip()
        continue
    h = open(f"{D}/daily/{f}", encoding="utf-8", errors="ignore").read()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        c = dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
        if "player" not in c or not re.sub(r"<.*?>", "", c.get("pts", "")).strip().isdigit(): continue
        pid = ids.get(norm(re.sub(r"<.*?>", "", c["player"])))
        if not pid: continue
        mp = re.sub(r"<.*?>", "", c.get("mp", "")); m = int(mp.split(":")[0]) + int(mp.split(":")[1]) / 60 if ":" in mp else 0
        if m <= 0: continue
        tm = re.sub(r"<.*?>", "", c.get("team_id", "")).strip(); team_days[tm].add(d); played[pid].add(d); team_of[pid] = tm
        o = out[pid]; o["gp"] += 1; o["min"] += m; o["team"] = tm
        for k, v in MAP.items(): o[v] += float(re.sub(r"<.*?>", "", c.get(k, "")) or 0)
json.dump(out, open(f"{D}/recent.json", "w"))
# absent teammates: 24+ min/game before the window, missed half or more of the team's games in the window
absent = []
for pid, (g, m) in early.items():
    if g >= 8 and m / g >= 24:
        tm = team_of.get(pid); tg = len(team_days.get(tm, ()))
        if tg and len(played.get(pid, ())) <= tg / 2:
            absent.append(dict(id=pid, name=P.get(pid, {}).get("full_name"), team=tm, mpg_before=round(m / g, 1), played=len(played.get(pid, ())), team_games=tg))
json.dump(absent, open(f"{D}/absent.json", "w"), indent=1)
print("absent teammates (24+ min, missed half the window):", ", ".join(f"{a['name']} ({a['team']})" for a in absent))
print("recent form from", start, "for", len(out), "players")
