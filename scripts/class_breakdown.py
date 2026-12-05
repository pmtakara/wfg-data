"""Why is the 2027 class scored where it is? (Monday report, run right after talent_weekly.py.)
Uses the pages talent_weekly.py already downloaded (data/cbb/), data/talent_params.json and
history/class_baseline.json (past drafted college players by pick tier, shifted to the December date).
Prints and writes data/class_breakdown.md:
  1) 2027 board tiers (1-10, 11-30, 31-60) vs past draft tiers: minutes, production per 40, age (draft day).
  2) What-if scores: the class star total if one input were normal (minutes by tier, top-10 age, schedule, all inputs).
  3) Freshmen to watch: board top-30 freshmen (age < 19.8 on draft day) with minutes and production per 40.
Usage: python3 class_breakdown.py <workspace with data/> <path to history/class_baseline.json>
No downloads."""
import os, re, sys, json, math, datetime, unicodedata, statistics as st
B = sys.argv[1] if len(sys.argv) > 1 else "."; D = f"{B}/data"; C = f"{D}/cbb"
BASE = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "history/class_baseline.json"))
W = dict(pts=1, ast=1, stl=2, blk=2, tov=-1, fg=0.25, fg3=0.5, orb=1.5, drb=1)
P = json.load(open(f"{D}/talent_params.json")); board = P["board"]
def num(x):
    x = re.sub(r"<.*?>", "", x or "").strip()
    try: return float(x)
    except: return None
def norm(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
def trs(h):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        yield dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
read = lambda p: open(p, encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
h = read(f"{C}/ratings_2027.html")
SOS = {norm(re.sub(r"<.*?>", "", c.get("school_name", ""))): num(c.get("sos")) for c in trs(h) if c.get("school_name")}
today = datetime.date.today(); md = today.strftime("%m-%d")
order = lambda k: (0 if k >= "10-01" else 1, k)
keys = sorted((k for k in P if re.match(r"\d\d-\d\d", k)), key=order)
cand = [k for k in keys if order(k) <= order(md)] if not ("04-01" <= md <= "09-30") else []
mode = cand[-1] if cand else ("full" if "04-01" <= md <= "09-30" else keys[0])
M = P[mode]
rows = []  # (name, board rank, [fp40, stk40, mpg, age_dec, height, sos, 0])
for b in board:
    if b.get("intl") or not b.get("slug"): continue
    try: ph, gh = read(f"{C}/{b['slug']}.html"), read(f"{C}/gl_{b['slug']}_2027.html")
    except FileNotFoundError: continue
    ht = re.search(r'>(\d)-(\d+)</span>', ph); height = int(ht.group(1)) * 12 + int(ht.group(2)) if ht else M["fill"]["height"]
    sos = None
    for c in trs(ph):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() == "2026-27":
            sos = SOS.get(norm(re.sub(r"<.*?>", "", c.get("team_name_abbr", ""))))
    m = re.search(r'<table[^>]*id="player_game_log"[^>]*>(.*?)</table>', gh, re.S)
    g = mp = fp = stk = 0.0
    for c in (trs(m.group(1)) if m else []):
        d = re.sub(r"<.*?>", "", c.get("date", "")).strip(); t = re.sub(r"<.*?>", "", c.get("mp", "")).strip()
        if not re.match(r"\d{4}-\d{2}-\d{2}", d) or not t: continue
        mins = float(t.split(":")[0]) + (float(t.split(":")[1]) / 60 if ":" in t else 0)
        if mins <= 0: continue
        g += 1; mp += mins; fp += sum((num(c.get(k)) or 0) * v for k, v in W.items()); stk += (num(c.get("stl")) or 0) + (num(c.get("blk")) or 0)
    if g < 3 or mp < 40: continue  # same rule as talent_weekly: no stats, not scored
    rows.append((b["name"], b["rank"], [fp / mp * 40, stk / mp * 40, mp / g, b["age"] - 0.55, height, sos if sos is not None else M["fill"]["sos"], 0]))
def prob(mm, x): return 1 / (1 + math.exp(-(mm["intercept"] + sum(c * (v - mu) / sd for c, v, mu, sd in zip(mm["coef"], x, mm["mu"], mm["sd"])))))
def score(rs, key="star"): return sum(sorted((prob(M["models"][key], x) for _, _, x in rs), reverse=True)[:30])
tier = lambda r: "1-10" if r <= 10 else "11-30" if r <= 30 else "31-60"
avg = {k: sum(M["models"][k]["hist_scores"].values()) / len(M["models"][k]["hist_scores"]) for k in ("star", "useful")}
base = score(rows)
def shift(fn):
    out = []
    for n, r, x in rows:
        y = list(x); fn(r, y); out.append((n, r, y))
    return out
tmean = {t: {i: st.mean(x[i] for _, r, x in rows if tier(r) == t) for i in range(6)} for t in BASE["tiers"]}
def fix_minutes(r, y): y[2] += BASE["tiers"][tier(r)]["mpg"] - tmean[tier(r)][2]
def fix_top10_age(r, y):
    if r <= 10: y[3] += BASE["tiers"]["1-10"]["age"] - (tmean["1-10"][3] + 0.55)
def fix_sos(r, y): y[5] += M["models"]["star"]["mu"][5] - st.mean(x[5] for _, _, x in rows)
def fix_all(r, y):
    for i in range(6): y[i] += M["models"]["star"]["mu"][i] - st.mean(x[i] for _, _, x in rows)
lines = [f"**Class breakdown ({today}, history cut at {mode})** — star total {base:.2f} vs {avg['star']:.2f} average.", "",
         "| Board tier | Players | Minutes (2027 / past) | Production per 40 (2027 / past) | Age on draft day (2027 / past) |", "| --- | --- | --- | --- | --- |"]
for t, hb in BASE["tiers"].items():
    n = sum(1 for _, r, _ in rows if tier(r) == t)
    lines.append(f"| {t} | {n} | {tmean[t][2]:.1f} / {hb['mpg']} | {tmean[t][0]:.1f} / {hb['fp40']} | {tmean[t][3] + 0.55:.1f} / {hb['age']:.1f} |")
lines += ["", "What-if star totals (one input set to normal): " + "; ".join(f"{lab} {score(shift(fn)):.2f}" for lab, fn in (
    ("minutes by tier", fix_minutes), ("top-10 age", fix_top10_age), ("schedule", fix_sos), ("all inputs", fix_all))) + f" (now {base:.2f}).", ""]
fr = sorted(((r, n, x) for n, r, x in rows if r <= 30 and x[3] + 0.55 < 19.8), key=lambda t: t[0])
fb = BASE["freshmen_top30"]
lines.append(f"Board top-30 freshmen ({len(fr)}; a past top 30 had {fb['per_class']}, at {fb['mpg']} min and {fb['fp40']} per 40): " +
             ", ".join(f"{n} (#{r}) {x[2]:.0f} min / {x[0]:.1f}" for r, n, x in fr) + ".")
open(f"{D}/class_breakdown.md", "w").write("\n".join(lines) + "\n")
print("\n".join(lines))
