# Publishing Perigee (site/) — what goes public

`site/` is the whole website (static). `site/data/*.json` is produced by `python -m sitegen.export` from `data/` and is the **only** data the site reads.

## Publish policy (enforced by `sitegen/export.py`, checked by `tests/test_sitegen.py`)
| Source | On the site |
|---|---|
| CFTC COT, BIS policy rates, Eurostat, ONS, GPR, FRED US-gov/OECD series | full series (cited) |
| ICE BofA credit spreads (FRED) | latest value + 3y percentile only (no history) |
| Cboe put/call | latest values + derived percentile history; raw ratio history not republished |
| Yahoo prices / options | derived only: "% vs 50/200-day average", top-5 call/put OI strikes (dated snapshot). No price series, no full chains, no spot level |
| AAII, anything in `data/restricted/` | not published (the weekly survey is one hidden input to index sentiment; the site says so) |

## How deployment works (live)
* Repo: https://github.com/wzwow/perigee (public). Site: https://wzwow.github.io/perigee/ (Pages source = GitHub Actions).
* `refresh-and-deploy.yml`: checkout → `pipeline.run_all --score` → `sitegen.export` → policy tests (gate) → upload **`site/` only** → deploy. Weekdays 01:17, 07:17, 13:17, 21:17 UTC (= 09:17, 15:17, 21:17, 05:17 SGT) and on demand.
* `data/` and `site/data/` are git-ignored: nothing fetched is ever committed. The git history was started fresh for publishing; the earlier private local history (which contained raw Yahoo/Cboe files) is kept only on the author's box as branch `private-history` and must never be pushed.
* Runner-side cache (`actions/cache`, key `perigee-data-<run>`) holds `data/` minus `data/restricted/` so failures fall back to last-good (flagged delayed). It is not part of the repo, but a workflow running from a fork PR could in principle read the default-branch cache; approve first-time-contributor workflow runs by hand and do not add `pull_request` triggers.
* If a source is blocked from GitHub's IPs (Yahoo and AAII are the likeliest), its series become missing/stale; scoring drops the component, the site shows "unavailable" panels and an overview notice.
* **FRED from GitHub runners:** the keyless `fredgraph.csv` host (fred.stlouisfed.org) is unreachable from GitHub-hosted runner IPs, but the official `api.stlouisfed.org` host works. Create a free key at https://fred.stlouisfed.org/docs/api/api_key.html and add it as the repository secret `FRED_API_KEY` (Settings → Secrets and variables → Actions). The workflow already passes it to the pipeline; without it, every FRED-sourced input (real yield, broad USD, VIX chart, US macro, spreads, credit) is shown as unavailable.
* Observed on the first runs (2 Dec 2026): CFTC, BIS, GPR, Eurostat, ONS, Yahoo prices/options, Cboe and AAII all fetched fine from the runner; only FRED failed. The "Connectivity probe" step in each run prints the reachability of key hosts.
* Yahoo's endpoints are unofficial and personal-use only. Using them from a public project's scheduled job is a terms risk the owner accepted; derived outputs only are published.
* No licence file is included yet (all rights reserved by default). Add one deliberately if you want others to reuse the code.
## Fonts
Instrument Sans, Instrument Serif and DM Mono (SIL OFL 1.1), Latin subsets in `site/assets/fonts/`.
