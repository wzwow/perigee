# Perigee (repo: macro-edge) — LunarPulse macro & sentiment dashboard

Original project (not affiliated with, and not copying, any commercial dashboard). Free public data → transparent scoring → static site.

**Live site:** https://wzwow.github.io/perigee/ · Research tool, not financial advice.

## How it is published
`.github/workflows/refresh-and-deploy.yml` runs on weekdays (UTC cron, plus manual *Run workflow*): it fetches every source on the runner, scores, builds `site/data/` (derived/redistributable subset only), runs the publishing-policy tests and deploys `site/` with the Pages artifact action.
**No fetched data is committed** (`data/` and `site/data/` are git-ignored): raw Yahoo and Cboe series and AAII stay out of the repo; the runner keeps a private Actions cache so a failing source falls back to its last good file (shown as delayed) and the Cboe backfill runs once. See `docs/PUBLISHING.md`.
The repo therefore contains code only; to work locally run the pipeline first (below). `tests/test_scoring.py` and `tests/test_sitegen.py` expect `data/` / `site/data/` to exist.

```bash
python3 -m venv --system-site-packages .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pipeline.run_all                 # everything (~5 min; prints summary table)
.venv/bin/python -m pipeline.run_all --only cot,cboe # subset: cot aaii cboe policy gpr prices options fred national
CBOE_BACKFILL_DAYS=2600 .venv/bin/python -m pipeline.run_all --only cboe   # one-off deep Cboe put/call backfill
FRED_API_KEY=xxxx .venv/bin/python -m pipeline.run_all --only fred         # optional: official FRED API
```
Output: `data/<group>/<series>.json` (+ `data/_manifest.json`). `data/restricted/` is git-ignored (AAII).
Sources, terms and cadence: `docs/SOURCES.md`. Feature-by-feature research and costs: `docs/RESEARCH.md`.
Rules: never invent/interpolate; failures are recorded (`status=error|missing`); a failed refresh keeps the previous good values flagged `delayed`.

## Milestone 2: scoring
```bash
.venv/bin/python -m scoring.run                       # -> data/scores.json, score_history.json, score_live_log.json
.venv/bin/python -m pipeline.run_all --score          # fetch everything, then score
.venv/bin/python -m unittest discover -s tests        # 15 tests incl. a no-look-ahead truncation test
```
Method, weights, lags and caveats: `docs/SCORING.md`. Weight tuning against forward returns (walk-forward, held-out 2024+; mostly negative result): `.venv/bin/python -m research.tune_weights` -> `research/tuning_results.json`, write-up in SCORING.md §9.

## Milestone 3: the site (Perigee)
Static HTML/CSS/JS, no build step, no external requests (fonts self-hosted, charts hand-drawn SVG). It reads only same-origin JSON from `site/data/`.
```bash
.venv/bin/python -m sitegen.export                    # data/ -> site/data/  (sanitised, publishable subset only)
python3 -m http.server -d site 8000                   # then open http://localhost:8000
.venv/bin/pip install playwright                      # one-off, for previews
.venv/bin/python -m sitegen.shoot http://localhost:8000   # console-error check + preview/*.png (git-ignored)
```
Views: Overview (gold hero, Top Setups, all scorecards) · Asset detail (`#/asset/XAUUSD`) · Macro · Sentiment · Method.
What may be published, and the deployment notes: `docs/PUBLISHING.md`. Policy tests: `tests/test_sitegen.py`.


## Pages
`#/` overview · `#/scanner` sortable table · `#/cot` positioning · `#/macro` heatmap, momentum index, carry, spreads · `#/economy` US labour/growth/inflation history · `#/sentiment` put/call, VIX, GPR, option walls · `#/calendar` economic calendar (this week + next, SGT) · `#/evidence` score vs forward returns (in-sample) · `#/method`. See docs/PARITY.md for the feature list and what is unavailable and why.

## QA
`python qa/qa.py http://localhost:8765 [--mobile]` clicks every control and visits every route; `python qa/qa_features.py <url> [--mobile]` checks sort/filter/tabs/downloads. Both run against the live site too.
