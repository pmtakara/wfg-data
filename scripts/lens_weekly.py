"""Two-lens prospect report for the 2027 top 30 (Monday report, after talent_weekly.py).
Lens 1 (this class): percentile vs the other 2027 board college players at the same position group.
Lens 2 (history): percentile vs college players drafted 2010-2022 at the same position group in his likely draft range,
plus the 3 closest past matches and how they turned out (best NBA season in our scoring within 4 years).
Needs: data/lens_history.json (Project doc claude/lens-history.json), data/talent_params.json, data/talent_list_table.md.
Downloads every board college player's Sports-Reference page fresh (plain curl, 3.6 s apart, ~3.5 minutes).
Writes data/prospect_lens.md. Percentile = share of the group he beats (for turnovers: share he turns it over less than)."""
import os, re, json, math, time, subprocess, statistics as st, datetime
B = os.path.dirname(os.path.abspath(__file__)); D = f"{B}/data"; C = f"{D}/cbb"; os.makedirs(C, exist_ok=True)
H = json.load(open(f"{D}/lens_history.json")); F = H["fields"]
hist = [dict(zip(F, r)) for r in H["rows"]]
for h in hist: h["grp"] = "G" if h["grp"] == "G" else "F"          # forwards and centers = frontcourt
P = json.load(open(f"{D}/talent_params.json")); board = P["board"]
top = re.findall(r"^\| \d+ \| (.+?) \((\d+)\) \|", open(f"{D}/talent_list_table.md").read(), re.M)
def get(url, path):
    subprocess.run(["curl", "-s", "-o", path, url]); time.sleep(3.6)
def num(x):
    try: return float(re.sub(r"<.*?>", "", x or "").strip())
    except: return None
def trs(h):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        yield dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
def cseason(path, yid="2026-27"):
    h = open(path, encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    t = {}; pos = None
    m = re.search(r'<table[^>]*id="players_totals".*?</table>', h, re.S)
    for c in (trs(m.group(0)) if m else []):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() != yid: continue
        pos = re.sub(r"<.*?>", "", c.get("pos", "")).strip() or pos
        for k in ("games", "mp", "pts", "ast", "stl", "blk", "tov", "fg", "fg3", "fg3a", "ft", "fta", "orb", "trb"):
            t[k] = t.get(k, 0) + (num(c.get(k)) or 0)
    if not t or t.get("mp", 0) < 40 or t.get("games", 0) < 3: return None
    bpm = None
    m = re.search(r'<table[^>]*id="players_advanced".*?</table>', h, re.S)
    for c in (trs(m.group(0)) if m else []):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() == yid: bpm = num(c.get("bpm"))
    fp = t["pts"] + t["ast"] + 2 * t["stl"] + 2 * t["blk"] - t["tov"] + 0.25 * t["fg"] + 0.5 * t["fg3"] + 1.5 * t["orb"] + (t["trb"] - t["orb"])
    p = lambda v: v / t["mp"] * 40
    return dict(grp="G" if (pos or "F").startswith("G") else "F", g=int(t["games"]), mpg=t["mp"] / t["games"], fp40=p(fp), stl40=p(t["stl"]), blk40=p(t["blk"]),
                oreb40=p(t["orb"]), reb40=p(t["trb"]), ast40=p(t["ast"]), tov40=p(t["tov"]), fg3a40=p(t["fg3a"]),
                fg3=t["fg3"] / t["fg3a"] if t["fg3a"] >= 10 else None, ft=t["ft"] / t["fta"] if t["fta"] >= 15 else None, bpm=bpm)
cls = []
for b in board:
    if b.get("intl") or not b.get("slug"): continue
    path = f"{C}/{b['slug']}.html"
    if not os.environ.get("NOFETCH"): get(f"https://www.sports-reference.com/cbb/players/{b['slug']}.html", path)
    s = cseason(path) if os.path.exists(path) else None
    if s: cls.append(dict(name=b["name"], rank=b["rank"], age=b["age"], **s))
STATS = {"G": [("fp40", "Pts/40", 1), ("stl40", "Stl/40", 1), ("ast40", "Ast/40", 1), ("tov40", "TO/40", -1), ("fg3a40", "3PA/40", 1),
               ("fg3", "3P%", 1), ("ft", "FT%", 1), ("bpm", "BPM", 1)],
         "F": [("fp40", "Pts/40", 1), ("reb40", "Reb/40", 1), ("oreb40", "OReb/40", 1), ("blk40", "Blk/40", 1), ("stl40", "Stl/40", 1),
               ("fg3a40", "3PA/40", 1), ("ft", "FT%", 1), ("bpm", "BPM", 1)]}
COMP = {"G": ["fp40", "stl40", "ast40", "fg3a40", "ft", "bpm"], "F": ["fp40", "reb40", "blk40", "stl40", "fg3a40", "bpm"]}
def pct(pool, k, v, sg):
    vals = [x[k] for x in pool if x.get(k) is not None]
    if v is None or not vals: return None
    return round(100 * sum((x < v) if sg > 0 else (x > v) for x in vals) / len(vals))
def rng(n):  # history only covers picks 1-45
    lo, hi = (1, 8) if n <= 5 else (max(1, n - 8), n + 10)
    return min(lo, 35), min(hi, 45)
fmt = lambda k, v: "—" if v is None else (f"{v:.0%}" if k in ("fg3", "ft") else f"{v:.1f}")
out = [f"# 2027 top 30 — two-lens report ({datetime.date.today()})", "",
       "Each stat: value (history % | class %). History % = share of college players at his position group drafted 2010–2022 in his likely range "
       "(board rank ±, e.g. rank 26 → picks 18–36) that he beats; class % = share of the other 2027 board college players at his position group he beats. "
       "For turnovers, beating = fewer. Comps: the 3 closest past players in range (pick → best season in our scoring within 4 NBA years). "
       "Early-season numbers come from few games, mostly against weak teams; the mid-March read is the one to act on.", ""]
names = [n for n, _ in top]
for n, rk in top:
    me = next((x for x in cls if x["name"] == n), None)
    if not me: out.append(f"**{n} ({rk})** — no current college stats"); continue
    lo, hi = rng(int(rk)); g = me["grp"]
    hp = [x for x in hist if x["grp"] == g and lo <= x["pick"] <= hi]
    cp = [x for x in cls if x["grp"] == g and x["name"] != n]
    pc = lambda v: "—" if v is None else v
    cells = [f"{lab} {fmt(k, me.get(k))} ({pc(pct(hp, k, me.get(k), sg))}|{pc(pct(cp, k, me.get(k), sg))})" for k, lab, sg in STATS[g]]
    feats = [f for f in COMP[g] if me.get(f) is not None]
    pool = [x for x in hp if all(x.get(f) is not None for f in feats)]
    comps = []
    if len(pool) >= 5:
        sd = {f: (st.pstdev([x[f] for x in pool]) or 1) for f in feats}
        dist = lambda x: math.sqrt(sum(((x[f] - me[f]) / sd[f]) ** 2 for f in feats) + ((x["age"] - (me["age"] - 0.3)) / 1.2) ** 2)
        comps = sorted(pool, key=dist)[:3]
    useful = round(100 * st.mean(x["useful"] for x in hp)) if hp else None
    out.append(f"**{n} ({rk}, {'guard' if g == 'G' else 'frontcourt'}, {me['g']} g, {me['mpg']:.0f} min, age {me['age']})** — " + " · ".join(cells))
    out.append(f"   Comps: " + ", ".join(f"{c['name']} ({c['pick']} → {c['best']})" for c in comps) +
               f" | Past {('guards' if g == 'G' else 'frontcourt players')} drafted {lo}–{hi}: {useful}% useful, median best season {st.median(x['best'] for x in hp):.1f}")
    out.append("")
open(f"{D}/prospect_lens.md", "w").write("\n".join(out) + "\n")
print("\n".join(out))
