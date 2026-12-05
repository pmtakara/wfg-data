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
