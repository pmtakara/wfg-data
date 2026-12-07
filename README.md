# wfg-data

Data store for Peter's WFG Basketball dynasty league reports (Sleeper league 1346940031792599040).
The reports live in the claude.ai Project "WFG NBA Dynasty League"; this repository only holds data and scripts,
so scheduled runs can load them without re-downloading. Private.

## Layout
| Path | What | Updated |
| --- | --- | --- |
| `nba/daily-2026-27/d_YYYY-MM-DD.html.gz` | Basketball-Reference daily leaders page for each game day (box scores for every player) | Every Monday report: adds the days since the last file |
| `nba/season-totals/totals_YYYY.html.gz` | Basketball-Reference season totals, 2018-19 through 2025-26 (file year = season end) | Each summer: add the season just finished |
| `history/lens_history.json` | Drafted college players 2010-2022: final college season per 40 in league scoring + NBA outcomes (the history lens) | Each summer |
| `history/draft-history.tar.gz.part-*` | Raw history behind the tests: NBA draft pages 2008-2022, NBA totals 2009-2026, college pages and index (fetch.py output) | Each summer |
| `talent/talent_params.json` | Talent-count model settings + 2027 board (copy of the Project doc) | Monthly board refresh |
| `scripts/` | lens_weekly.py (two-lens report), fetch.py, test.py, build_lens_history.py, darling.py | When scripts change |

## Restore in a fresh workspace
```bash
mkdir -p data/daily data/hist
for f in nba/daily-2026-27/*.gz; do gunzip -c "$f" > data/daily/$(basename "$f" .gz); done
for f in nba/season-totals/*.gz; do gunzip -c "$f" > data/hist/$(basename "$f" .gz); done
cat history/draft-history.tar.gz.part-* | tar -xz      # only when rebuilding the history (summer)
```
Pages come from Basketball-Reference and Sports-Reference, kept here for personal analysis only.

## Size and length (added Dec 5, 2026)
- history/college_heights.json — listed college height (inches) and position for every lens-history player (from the archived college pages).
- history/combine_measurements.csv — official NBA draft combine measurements 2000–2025 (height without shoes, wingspan, standing reach, athletic tests), copied from github.com/BryanDfor3/nba-draft-combine-command-center. Add each new year after the May combine.
- scripts/length.py — positional height and length tiebreaker test: `python3 scripts/length.py history/lens_history.json history/college_heights.json history/combine_measurements.csv`
- scripts/radar_test.py — breakout radar back-test on season totals (`python3 scripts/radar_test.py <folder with totals_YYYY.html>`; restore the draft-history archive first, its data/ has totals 2009–2026)
- scripts/college_signals.py — improvement, free-throw %, offensive rebounds, assist-to-turnover as tiebreakers (`python3 scripts/college_signals.py history/lens_history.json data/index.json data/cbb` after restoring the archive)
- scripts/slot_check.py — how early standings predict the rookie draft order (Sleeper)
- league/trades_2025_2026.json — every completed league trade 2025–Dec 2026 (date, teams, players, picks)
- scripts/radar.py — breakout radar v3 (approved Dec 5, 2026): score = ⅓ talent + ⅓ youth + ⅓ box plus-minus; confirmed opening = 7+ games, minutes +3, points +5 over the last 3 league weeks. Replaces the radar.py in the Project's tools doc.
- scripts/recent_box.py — recent form (last 3 league weeks) from the daily box scores → data/recent.json, plus data/absent.json (24+ minute players who missed half or more of their team's recent games). Use this, not Sleeper's weekly stats endpoint, which returns only each week's last game (found Dec 5, 2026)
- scripts/calib.py — calibration check: `python3 scripts/calib.py history/lens_history.json`

## Radar reassessment data (added Dec 5, 2026)
- nba/daily-2023-24/, nba/daily-2024-25/ — every daily box-score page of those regular seasons (same format as the current season).
- nba/advanced/adv_YYYY.html.gz — Basketball-Reference advanced stats 2009–2026 (true shooting, box plus-minus, usage, rates).
- scripts/opening_test.py + scripts/opening_report.py — in-season minutes-jump / absent-teammate test on past seasons (unzip the two daily folders to d2024/ and d2025/ first; needs totals_2024/2025 from the draft-history archive).
- scripts/adv_test.py — advanced stats vs next-season improvement for the radar pool (uses scripts/radar_test.py and nba/advanced/).

## Class breakdown (added Dec 5, 2026)
- scripts/class_breakdown.py — why the 2027 class scores where it does. Run after talent_weekly.py, no downloads: `python3 scripts/class_breakdown.py <workspace with data/> history/class_baseline.json` → data/class_breakdown.md (board tiers vs past draft tiers, what-if scores, top-30 freshmen).
- history/class_baseline.json — past drafted college players (2008–2022) by pick tier: minutes, production per 40, draft-day age, shifted to the model's December date. Rebuild each summer with the new class.

## G League (added Dec 6, 2026)
- history/gleague/gleague_YYYY_totals.html.gz — Basketball-Reference G League season totals 2008-09 through 2026-27 (file year = season end; tables: regular season, Showcase Cup / Tip-Off Tournament from 2021-22, playoffs). G League player IDs = NBA IDs + "d". The current season's file is a snapshot (Dec 6, 2026). The official G League stats site and RealGM are blocked from the workspace; Basketball-Reference works.
- scripts/gleague_test.py — does G League production predict NBA breakouts beyond what the radar sees? `python3 scripts/gleague_test.py <NBA totals folder> <G League folder> <advanced folder>` (NBA totals 2009–2026 from the draft-history archive; advanced from nba/advanced/). Result Dec 6, 2026: not adopted as a radar signal (see the Project's breakout-radar doc).

## Star track (added Dec 7, 2026)
- scripts/star_track.py — chance a young NBA player (21 or under) becomes a star (top 30 in our points per game) or useful (top 100) within 4 seasons, from age, draft slot, league points per 40, minutes and NBA box plus-minus.
  - Fit (each July 31): `python3 scripts/star_track.py fit <folder with totals_YYYY, adv_YYYY, draft_YYYY pages> history/star_track_params.json` (restore the draft-history archive for totals 2009–2026, nba/advanced for adv, history/draft_pages for drafts 2005–2026; add the new draft page each summer).
  - Score (Monday report): download `https://www.basketball-reference.com/leagues/NBA_2027_totals.html` and `.../NBA_2027_advanced.html` (4 s apart), then `python3 scripts/star_track.py score history/star_track_params.json totals_2027.html adv_2027.html history/draft_pages <players.json> <rosters.json> data/star_track.md` (draft pages may be .gz).
- history/star_track_params.json — fitted settings (seasons 2009–2022, 560 player-seasons).
- history/draft_pages/ — NBA draft pages 2005–2026.
- league/star_track_YYYY-MM-DD.md/.json — saved reads.
