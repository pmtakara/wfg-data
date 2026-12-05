"""Fetch history for the model-vs-draft-slot test. Resumable. Plain curl, 3.8 s apart.
BBR drafts 2008-2022 + NBA totals 2009-2026; SR team ratings 2008-2022; SR player pages for drafted college players (picks 1-45)."""
import re, os, json, time, subprocess, unicodedata
B = os.path.dirname(os.path.abspath(__file__)); D = f"{B}/data"; os.makedirs(f"{D}/cbb", exist_ok=True)
def get(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 5000: return True
    r = subprocess.run(["curl", "-s", "-o", path, "-w", "%{http_code}", url], capture_output=True, text=True); time.sleep(3.8)
    if r.stdout.strip() != "200":
        if os.path.exists(path): os.remove(path)
        return False
    return True
def norm(s): return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower())
ALIAS = {"USC": "southern-california", "UNC": "north-carolina", "LSU": "louisiana-state", "UConn": "connecticut", "VCU": "virginia-commonwealth",
         "UAB": "alabama-birmingham", "Ole Miss": "mississippi", "UCLA": "ucla", "UNLV": "nevada-las-vegas", "SMU": "southern-methodist",
         "BYU": "brigham-young", "TCU": "texas-christian", "UCF": "central-florida", "Pitt": "pittsburgh", "UTEP": "texas-el-paso", "St. John's": "st-johns-ny",
         "Miami (FL)": "miami-fl", "NC State": "north-carolina-state", "UMass": "massachusetts", "UC Santa Barbara": "california-santa-barbara"}
def bases(name):
    n = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[.'’]", "", n); parts = n.split()
    full = "-".join(re.sub(r"[^a-z-]", "", p) for p in parts)
    nosuf = "-".join(re.sub(r"[^a-z-]", "", p) for p in parts if p not in ("jr", "sr", "ii", "iii", "iv"))
    return [nosuf, full] if nosuf != full else [full]
for y in range(2008, 2023): get(f"https://www.basketball-reference.com/draft/NBA_{y}.html", f"{D}/draft_{y}.html")
for y in range(2009, 2027): get(f"https://www.basketball-reference.com/leagues/NBA_{y}_totals.html", f"{D}/totals_{y}.html")
for y in range(2008, 2023): get(f"https://www.sports-reference.com/cbb/seasons/men/{y}-ratings.html", f"{D}/cbb/ratings_{y}.html")
print("base pages done", flush=True)
idx_path = f"{D}/index.json"; idx = json.load(open(idx_path)) if os.path.exists(idx_path) else {}
todo = []
for y in range(2008, 2023):
    h = open(f"{D}/draft_{y}.html", encoding="utf-8").read()
    for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", h, re.S):
        pk = re.search(r'data-stat="pick_overall" csk="(\d+)"', tr); col = re.search(r'data-stat="college_name" csk="([^"]+)"', tr)
        pl = re.search(r"data-stat=\"player\"[^>]*>(?:<a href=['\"]/players/\w/(\w+)\.html['\"]>)?([^<]+)", tr)
        if pk and pl and col and col.group(1).strip() and int(pk.group(1)) <= 45:
            todo.append(dict(draft=y, pick=int(pk.group(1)), bbr=pl.group(1), name=pl.group(2), college=col.group(1)))
print("college players picks 1-45:", len(todo), flush=True)
for i, p in enumerate(todo):
    key = f'{p["name"]}|{p["draft"]}'
    if p["college"] == "Zzz": idx[key] = dict(p, slug=None, intl=True); continue
    if key in idx and (idx[key].get("slug") or idx[key].get("tried_bbr")): continue
    found = None
    for base in bases(p["name"]):
        for k in (1, 2, 3):
            slug = f"{base}-{k}"; path = f"{D}/cbb/{slug}.html"
            if not get(f"https://www.sports-reference.com/cbb/players/{slug}.html", path): break
            h = open(path, encoding="utf-8", errors="ignore").read()
            schools = norm(" ".join(re.findall(r'href="/cbb/schools/([a-z-]+)/', h)))
            yrs = re.findall(r'data-stat="year_id"[^>]*>(?:<a[^>]*>)?(\d{4})-\d{2}', h)
            okyear = bool(yrs) and abs(int(yrs[-1]) + 1 - p["draft"]) <= 1
            c = norm(ALIAS.get(p["college"], p["college"]))
            if okyear and (c[:5] in schools or any(w[:5] in schools for w in re.findall(r"[a-z]{5,}", p["college"].lower()))):
                found = slug; break
        if found: break
    if not found and p.get("bbr"):  # fallback: Basketball-Reference player page links the right college page
        bp = f"{D}/bbr_{p['bbr']}.html"
        if get(f"https://www.basketball-reference.com/players/{p['bbr'][0]}/{p['bbr']}.html", bp):
            m = re.search(r"sports-reference\.com/cbb/players/([a-z0-9-]+)\.html", open(bp, encoding="utf-8", errors="ignore").read())
            if m and get(f"https://www.sports-reference.com/cbb/players/{m.group(1)}.html", f"{D}/cbb/{m.group(1)}.html"): found = m.group(1)
        p["tried_bbr"] = True
    p["slug"] = found; idx[key] = p
    json.dump(idx, open(idx_path, "w"))
    if i % 25 == 0: print(i, "of", len(todo), "matched", sum(1 for v in idx.values() if v.get("slug")), flush=True)
print("ALL DONE matched", sum(1 for v in idx.values() if v.get("slug")), "of", len(idx), flush=True)
