"""Do 'analytics darlings' beat their draft slot? Final college season advanced stats (box plus-minus, steal%, block%)
vs NBA outcome (best season pts/game in league scoring within 4 years; useful = top 100), picks 8-45, drafts 2010-2022."""
import re, json, math, statistics as st
exec(open("test.py").read().split("have = [r for r in rows")[0])   # reuse parsing: builds rows with name, cls, pick, star, useful, best
def adv(slug, y):
    h = open(f"{C}/{slug}.html", encoding="utf-8", errors="ignore").read().replace("<!--", "").replace("-->", "")
    m = re.search(r'<table[^>]*id="players_advanced".*?</table>', h, re.S)
    if not m: return None
    yid = f"{y-1}-{str(y)[2:]}"; out = None
    for tr, c in trs(m.group(0)):
        if re.sub(r"<.*?>", "", c.get("year_id", "")).strip() == yid:
            out = {k: num(c.get(k)) for k in ("bpm", "stl_pct", "blk_pct", "ws_per_40", "per", "ts_pct")}
    return out
byname = {(p["name"], p["draft"]): p for p in idx.values()}
data = []
for r in rows:
    p = byname.get((r["name"], r["cls"]))
    if not p or not p.get("slug") or r["cls"] < 2010: continue
    a = adv(p["slug"], r["cls"])
    if a and a["bpm"] is not None: data.append(dict(r, **a))
print("players with college box plus-minus:", len(data))
def pairs(key, lo=8, hi=45, gap=3):
    win = n = 0
    for y in sorted({d["cls"] for d in data}):
        cl = [d for d in data if d["cls"] == y and lo <= d["pick"] <= hi and d[key] is not None]
        for i in range(len(cl)):
            for j in range(i + 1, len(cl)):
                a, b = cl[i], cl[j]
                if abs(a["pick"] - b["pick"]) > gap or a["best"] == b["best"] or a[key] == b[key]: continue
                hi_, lo_ = (a, b) if a[key] > b[key] else (b, a); n += 1; win += hi_["best"] > lo_["best"]
    return n, round(100 * win / max(n, 1), 1)
for d in data: d["stocks"] = (d["stl_pct"] or 0) + (d["blk_pct"] or 0)
for key in ("bpm", "stocks", "ws_per_40"):
    print(key, "pairs within 3 picks, picks 8-45 -> higher one did better %:", pairs(key), "| picks 15-45:", pairs(key, 15, 45))
# 'darlings': top quarter of box plus-minus among their draft range, picks 15-45 (where a Graves-type goes)
rng = [d for d in data if 15 <= d["pick"] <= 45]
cut = sorted(d["bpm"] for d in rng)[int(len(rng) * 0.75)]
dar = [d for d in rng if d["bpm"] >= cut]; rest = [d for d in rng if d["bpm"] < cut]
for lab, g in (("darlings (top 25% box plus-minus)", dar), ("everyone else", rest)):
    print(lab, "n", len(g), "avg pick", round(st.mean(d["pick"] for d in g), 1), "useful %", round(100 * st.mean(d["useful"] for d in g), 1),
          "star %", round(100 * st.mean(d["star"] for d in g), 1), "avg best season", round(st.mean(d["best"] for d in g), 1))
# slot-matched: compare darlings to non-darlings within 5 picks of each other
diffs = []
for d in dar:
    m = [x for x in rest if x["cls"] == d["cls"] and abs(x["pick"] - d["pick"]) <= 5]
    if m: diffs.append(d["best"] - st.mean(x["best"] for x in m))
print("darling minus same-class players within 5 picks, best season pts/game:", round(st.mean(diffs), 1), "n", len(diffs),
      "| share where darling did better:", round(100 * sum(x > 0 for x in diffs) / len(diffs), 1))
top = sorted(dar, key=lambda d: -d["bpm"])[:12]
print([(d["name"], d["cls"], d["pick"], round(d["bpm"], 1), round(d["best"], 1)) for d in top])
