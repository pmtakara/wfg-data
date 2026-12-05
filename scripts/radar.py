"""Breakout radar v3 (approved by Peter Dec 5, 2026; back-tests in breakout-radar.md).
Pool: age <= 24, 5+ games and 120+ minutes this season, under 26 min/game.
Radar score = 1/3 talent + 1/3 youth + 1/3 box plus-minus (each a percentile within the pool; missing box plus-minus = 50).
  Talent = 60% league points per 36, 30% (rebounds + 2x(steals+blocks)) per 36, 10% assists per 36 (percentiles).
Confirmed opening = over the last 3 league weeks (data/recent.json, box scores): 7+ games, minutes up 3+ and league
  points up 5+ versus the rest of the season. Fewer than 7 games with a 3+ minute jump = UNCONFIRMED (not acted on).
Absent teammate (data/absent.json): a 24+ minute teammate who missed half or more of the team's recent games — shown as
  context (injury openings broke out more often, not less).
Tags: BUY NOW = score 75+ and confirmed opening (~45% broke out, 2023-25); WATCH = score 65-75 and confirmed opening (~30%);
  STASH = score 75+ without an opening (~27%); UNCONFIRMED = any 3+ minute jump on fewer than 7 games.
Also lists the wide net: any score with a confirmed opening (~20%; catches over half of breakouts) for cheap waiver fliers.
Inputs: data/players.json, data/league.json, data/rosters.json, data/users.json, data/stats_season.json
  (Sleeper /v1/stats/nba/regular/<season>), data/recent.json + data/absent.json (recent_box.py), data/bbr.json (bbr.py, optional).
Output: data/radar.json."""
import json, os, re, unicodedata
from collections import defaultdict
D = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")
L = lambda n: json.load(open(os.path.join(D, n + ".json")))
P, league, S = L("players"), L("league"), L("stats_season")
SC = league["scoring_settings"]
K = {"pts": "pts", "ast": "ast", "stl": "stl", "blk": "blk", "to": "to", "fgm": "fgm", "tpm": "tpm", "oreb": "oreb", "dreb": "dreb"}
fp = lambda s: sum((s.get(k, 0) or 0) * SC.get(k, 0) for k in K)
REC = L("recent"); ABS = L("absent")
users = {u["user_id"]: u["display_name"] for u in L("users")}
owner = {p: users.get(r["owner_id"], "?") for r in L("rosters") for p in (r.get("players") or [])}
def norm(n):
    n = unicodedata.normalize("NFKD", n or "").encode("ascii", "ignore").decode().lower(); n = re.sub(r"[^a-z ]", "", n)
    return " ".join(re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n).split())
bbr = json.load(open(os.path.join(D, "bbr.json"))) if os.path.exists(os.path.join(D, "bbr.json")) else {}
def adv(name): return (bbr.get(norm(name)) or {}).get("adv", {})
def fnum(x):
    try: return float(x)
    except (TypeError, ValueError): return None
absent_by_team = defaultdict(list)
for a in ABS: absent_by_team[a["team"]].append(f'{a["name"]} (missed {a["team_games"] - a["played"]} of {a["team_games"]})')
young = []
for pid, s in S.items():
    gp, mn = s.get("gp") or 0, s.get("min") or 0; p = P.get(pid, {})
    if gp < 5 or mn < 120 or not p.get("team") or (p.get("age") or 99) > 24 or mn / gp >= 26: continue
    per = 36 / mn; r = REC.get(pid, {}); rg = r.get("gp", 0) or 0
    eg = gp - rg; em = (mn - r.get("min", 0)) / eg if eg > 0 else None; ef = (fp(s) - fp(r)) / eg if eg > 0 else None
    rm = r["min"] / rg if rg else None; rf = fp(r) / rg if rg else None
    a = adv(p.get("full_name"))
    young.append(dict(id=pid, name=p.get("full_name"), team=p.get("team"), box_team=r.get("team"), age=p.get("age"), owner=owner.get(pid, "FREE AGENT"),
                      inj=p.get("injury_status"), gp=int(gp), mpg=mn / gp, fpg=fp(s) / gp, f36=fp(s) * per,
                      stable36=((s.get("oreb", 0) or 0) + (s.get("dreb", 0) or 0) + 2 * ((s.get("stl", 0) or 0) + (s.get("blk", 0) or 0))) * per,
                      ast36=(s.get("ast", 0) or 0) * per, rg=int(rg), rmpg=rm, rfpg=rf, empg=em, efpg=ef,
                      bpm=fnum(a.get("bpm")), ts=a.get("ts"), contract=None))
def pct(vals, v): return 100 * sum(x <= v for x in vals) / len(vals)
for key in ("f36", "stable36", "ast36"):
    vals = [b[key] for b in young]
    for b in young: b[key + "_p"] = pct(vals, b[key])
ages = [-b["age"] for b in young]; bp = [b["bpm"] for b in young if b["bpm"] is not None]
for b in young:
    b["talent"] = round(0.6 * b["f36_p"] + 0.3 * b["stable36_p"] + 0.1 * b["ast36_p"])
    b["youth_p"] = pct(ages, -b["age"]); b["bpm_p"] = pct(bp, b["bpm"]) if (b["bpm"] is not None and bp) else 50.0
    b["score"] = round((b["talent"] + b["youth_p"] + b["bpm_p"]) / 3)
    jump = (b["rmpg"] - b["empg"]) if (b["rmpg"] is not None and b["empg"] is not None) else 0
    pjump = (b["rfpg"] - b["efpg"]) if (b["rfpg"] is not None and b["efpg"] is not None) else 0
    b["min_jump"], b["pts_jump"] = round(jump, 1), round(pjump, 1)
    b["confirmed"] = b["rg"] >= 7 and jump >= 3 and pjump >= 5
    b["unconfirmed"] = jump >= 3 and b["rg"] < 7
    b["absent_teammates"] = absent_by_team.get(b["box_team"] or b["team"], [])
    if b["score"] >= 75 and b["confirmed"]: b["tag"] = "BUY NOW"
    elif 65 <= b["score"] < 75 and b["confirmed"]: b["tag"] = "WATCH"
    elif b["score"] >= 75: b["tag"] = "STASH"
    elif b["unconfirmed"]: b["tag"] = "UNCONFIRMED"
    elif b["confirmed"]: b["tag"] = "WIDE NET"
    else: b["tag"] = None
order = {"BUY NOW": 0, "WATCH": 1, "STASH": 2, "UNCONFIRMED": 3, "WIDE NET": 4}
yrs = {"y1": "2026-27", "y2": "2027-28", "y3": "2028-29", "y4": "2029-30", "y5": "2030-31", "y6": "2031-32"}
out = []
for b in sorted([b for b in young if b["tag"]], key=lambda b: (order[b["tag"]], -b["score"])):
    yy = ((bbr.get(norm(b["name"])) or {}).get("contract") or {}).get("years", [])
    b["contract"] = ", ".join(f'{yrs.get(y["col"], y["col"])} {y["salary"]}' + (f' ({y["option"]})' if y["option"] else "") for y in yy) or None
    out.append({k: (round(v, 1) if isinstance(v, float) else v) for k, v in b.items() if k not in ("f36_p", "stable36_p", "ast36_p", "box_team")})
json.dump(out, open(os.path.join(D, "radar.json"), "w"), indent=1)
for r in out:
    print(f'{r["tag"]:11s} | {r["name"]:24s} {r["team"]} {r["age"]} | {r["owner"]:11s} | score {r["score"]} (talent {r["talent"]}, box+/- {r["bpm"]}) | '
          f'{r["fpg"]} pts, {r["mpg"]} min | last 3 wks {r["rg"]} g: min {r["min_jump"]:+}, pts {r["pts_jump"]:+} | absent: {"; ".join(r["absent_teammates"]) or "-"}')
