"""Build data/lens_history.json: drafted college players 2010-2022, final college season stats (per 40, league scoring)
and NBA outcomes in first 4 seasons. Compact: field list + rows. Run in the history workspace after fetch.py."""
import re, json
exec(open("test.py").read().split("have = [r for r in rows")[0])
def num2(x):
    try: return float(re.sub(r"<.*?>", "", x or "").strip())
    except: return None
def trs2(h):
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        yield dict(re.findall(r'data-stat="([a-z_0-9]+)"[^>]*>(.*?)</t[dh]>', tr, re.S))
def cseason(path, yid):
    h = open(path, encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    t = {}; pos = None
    m = re.search(r'<table[^>]*id="players_totals".*?</table>', h, re.S)
    for c in (trs2(m.group(0)) if m else []):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() != yid: continue
        pos = re.sub(r"<.*?>", "", c.get("pos", "")).strip() or pos
        for k in ("games", "mp", "pts", "ast", "stl", "blk", "tov", "fg", "fg3", "fg3a", "ft", "fta", "orb", "trb"):
            t[k] = t.get(k, 0) + (num2(c.get(k)) or 0)
        t["has_orb"] = num2(c.get("orb")) is not None
    if not t or t.get("mp", 0) < 100: return None
    bpm = None
    m = re.search(r'<table[^>]*id="players_advanced".*?</table>', h, re.S)
    for c in (trs2(m.group(0)) if m else []):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() == yid: bpm = num2(c.get("bpm"))
    orb = t["orb"] if t["has_orb"] else 0.3 * t["trb"]
    fp = t["pts"] + t["ast"] + 2 * t["stl"] + 2 * t["blk"] - t["tov"] + 0.25 * t["fg"] + 0.5 * t["fg3"] + 1.5 * orb + (t["trb"] - orb)
    p = lambda v: round(v / t["mp"] * 40, 2)
    return dict(grp=(pos or "?")[0], fp40=p(fp), stl40=p(t["stl"]), blk40=p(t["blk"]), oreb40=p(orb) if t["has_orb"] else None, reb40=p(t["trb"]),
                ast40=p(t["ast"]), tov40=p(t["tov"]), fg3a40=p(t["fg3a"]), fg3=round(t["fg3"] / t["fg3a"], 3) if t["fg3a"] >= 10 else None,
                ft=round(t["ft"] / t["fta"], 3) if t["fta"] >= 15 else None, bpm=bpm)
byname = {(p["name"], p["draft"]): p for p in idx.values()}
F = ["name", "cls", "pick", "grp", "age", "fp40", "stl40", "blk40", "oreb40", "reb40", "ast40", "tov40", "fg3a40", "fg3", "ft", "bpm", "best", "useful", "star"]
out = []
for r in rows:
    p = byname.get((r["name"], r["cls"]))
    if not p or not p.get("slug") or r["cls"] < 2010: continue
    s = cseason(f"{C}/{p['slug']}.html", f"{r['cls']-1}-{str(r['cls'])[2:]}")
    if not s: continue
    d = dict(r, **s); d["age"] = round(d["age"], 1); d["best"] = round(d["best"], 1)
    out.append([d.get(f) for f in F])
json.dump(dict(built="2026-12-05", note="College players drafted 2010-2022, picks 1-45; final college season per 40 min in WFG Lock-In scoring; best = best NBA season pts/game (10+ games) in first 4 seasons; useful = top 100, star = top 30 in our pts/game (half-season games)", fields=F, rows=out), open("data/lens_history.json", "w"), separators=(",", ":"))
from collections import Counter
print(len(out), Counter(r[3] for r in out))
