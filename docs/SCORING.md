# LunarPulse scoring method (v1.1) — original, transparent, point-in-time

Research tool, **not investment advice**. Every number is computed from the open data in `data/`; nothing is filled in or interpolated.
Code: `scoring/` (`python -m scoring.run`, or `python -m pipeline.run_all --score`). Tests: `python -m unittest discover -s tests`.

## 1. Scale, bias, coverage
* Each **component** scores **−10 … +10** (+ = bullish for the asset as quoted, e.g. XAUUSD up, USDJPY up, US10Y *yield* up).
* **Total** = weighted mean of the components that are *available that day*, weights renormalised (see §7). Also in −10…+10.
* **Bias**: total ≥ +5 Strong Bullish · ≥ +2 Bullish · (−2, +2) Neutral · ≤ −2 Bearish · ≤ −5 Strong Bearish.
* **Coverage** = available nominal weight ÷ total nominal weight (macro is scaled by its sub-index coverage). If coverage < **60%** the bias is **"Insufficient data"** and the asset is excluded from Top Setups. Missing components are listed per asset with a reason; they are never zero-filled.
* **Agreement** = share of available weight whose sign matches the total's sign.

## 2. Components
Notation: `clip(x)` = clip to ±10. `pct` = percentile rank (0–100) of the latest value inside its trailing window (including itself). `z` = (x − trailing mean)/trailing std.

**COT positioning** (CFTC *legacy* futures-only, non-commercial net % of open interest; `cot/cot_*.json`)
`level = (pct_3y − 50)/5` (3y = 156 weekly obs, ≥104 needed) · `mom = clip(5·(½·z(Δ1w) + ½·z(Δ4w)))` (z vs trailing 3y of the same change) · **COT = clip(0.7·level + 0.3·mom)**. Trend-following reading (net long = bullish). Percentile extremes (≥95 / ≤5) are crowding warnings only — not used in the score. FX pairs: `clip(COT(base) − COT(quote))` with **USD := 0** (currency futures are already quoted against USD); so USDJPY = −COT(JPY). Crosses subtract two currencies. Mapping: EUR/GBP/JPY/CHF/CAD/AUD/NZD futures; GOLD, SILVER, WTI-Physical (NYMEX), E-mini S&P, Nasdaq Mini, DJIA×$5; US10Y uses 10Y T-note futures **inverted** (the asset is the *yield*).

**Trend** (daily closes; Yahoo; `prices/*.json`). With SMA50/SMA200 and σ = stdev of daily log returns over 252 bars:
`A (structure) = 10 · mean( sign(P−SMA50), sign(P−SMA200), sign(SMA50−SMA200) )` ·
`B (momentum) = clip(5 · mean over h∈{21,63,126} of ln(P_t/P_{t−h}) / (σ·√h))` · **Trend = 0.4·A + 0.6·B**. Needs 252 bars. A final bar dated on/after the fetch date (UTC) is dropped as possibly unfinished. Crosses are synthetic: `(base in USD)/(quote in USD)` from the 7 USD pairs on common dates. Gold/silver/WTI use front-month futures (roll gaps, not spot).

**Rates / carry** (FX only; BIS daily policy rates): `diff = rate_base − rate_quote` (pp). **Rates = clip(0.7·clip(2.5·diff) + 0.3·clip(5·Δ6m(diff)))** (Δ over 130 weekdays). 2Y differentials are **not** used: only the US 2Y is available free.

**Real yield** (gold/silver; FRED DFII10): `level = −(pct_5y − 50)/5`, `chg = −4·clip(z(63-bar change), ±2.5)`; **RealYield = clip(0.5·level + 0.5·chg)** (higher/rising real yield = bearish).

**USD** (gold/silver/WTI): **−Trend(DXY)** (same trend formula on ICE DXY).

**Macro strength** (own momentum index; "economic heat", *not* Citi's or anyone's index). Per country, three sub-indices, each the mean of its available indicators, each indicator `4·clip(z, ±2.5)`:
* *Jobs*: unemployment `−(u_t − u_{t−6m})`; US also payrolls 3-month annualised growth. z vs trailing 10y (≥3y).
* *Inflation* (hawkish = positive): 3-month change of y/y inflation (US: headline and core CPI from index; EA21 HICP, UK CPI y/y).
* *Growth*: latest q/q GDP growth vs trailing 10y quarterly (US: SAAR %, EA21, UK q/q).
Country macro = mean of available sub-indices (≥1). Pair macro = `clip(macro_base − macro_quote)`; the component's weight is multiplied by `min(#sub-indices of the two countries)/3`, so a thin series counts less. Indicators older than 150 days (monthly) / 240 days (quarterly) since period end are dropped. Available: **USD, EUR (EA21), GBP full (3/3)**; **JPY, CAD, AUD, NZD, CHF** from the OECD SDMX API (jobs, CPI y/y, GDP q/q; the monthly series is used where it exists, otherwise quarterly with a quarterly transform: 2-quarter unemployment change, 1-quarter CPI change, window 40/min 12). Series that are too old are dropped by the same age limits (Japan CPI ends in 2021, so Japan runs on 2/3; Swiss CPI ends 2025-12 and drops out when older than 150 days). For WTI, indices, US10Y the US index is used (growth proxy).

**Sentiment**
* *Gold/silver*: Caldara-Iacoviello daily GPR, 30d MA, 3y percentile → `(pct − 50)/5` (high geopolitical risk = bullish).
* *Indices*: mean of available: Cboe equity put/call (10d mean, 3y pct, **contrarian** `(pct−50)/5`); VIX vs 20d mean `clip(−40·ln(VIX/SMA20))`; AAII bull-bear spread (3y pct, contrarian `−(pct−50)/5`; used only as a derived input, raw AAII data is never republished).
* *WTI*: the VIX term only (risk appetite).
* **Retail sentiment** (FX, gold, silver): **missing** — no free, terms-compliant source (Myfxbook/IG need the user's login). Weight 10% is renormalised away and listed as missing.

## 3. Weights (nominal)
| class | weights |
|---|---|
| FX majors & minors | COT .25 · Trend .30 · Rates .20 · Macro .15 · Retail .10 |
| Gold, silver | COT .25 · Trend .25 · Real yield .20 · USD .12 · Sentiment(GPR) .08 · Retail .10 |
| WTI (v1.1) | Macro .80 · USD .20 · COT 0 · Trend 0 · Sentiment(VIX) 0 (v1.0: COT .25 · Trend .30 · Macro .15 · USD .15 · Sentiment .15) |
| SPX, NDX, DJI (v1.1) | Sentiment 1.00 · COT 0 · Trend 0 · Macro 0 (v1.0: COT .25 · Trend .30 · Macro .20 · Sentiment .25) |
| US10Y (yield) | COT .35 · Trend .40 · Macro .25 |
v1.0 weights were judgement calls. v1.1 re-weighted **energy and indices only**, by the pre-registered walk-forward procedure in section 9; FX, gold, silver and the US 10Y keep their v1.0 weights because tuning did not beat them out of sample. A weight of 0 keeps the component computed and displayed ("reference only") but it does not move the total. Consequence worth knowing: the three equity indices now share one score (market-wide sentiment), so their agreement figure carries no information.

## 4. Point-in-time rules (no look-ahead)
Each observation has a *known* date = reference date + publication lag; on day D only observations with known ≤ D are used (as-of join), then dropped if older than the age limit.
| input | known from | max age |
|---|---|---|
| COT (Tuesday positions, released Fri 15:30 ET) | report date **+4 days** (Sat, conservative) | 12 d |
| Prices, VIX, put/call | the bar/session date (end of day) | 5 d |
| FRED daily (DFII10) | +1 d | 7 d |
| GPR daily | +1 d | 10 d |
| AAII | survey date +1 d | 14 d |
| BIS policy rates | the date | 60 d |
| US jobs / CPI / GDP | period end +10 / +20 / +35 d | 150 / 150 / 240 d |
| EA21 unemployment / HICP / GDP | +35 / +20 / +45 d | " |
| UK unemployment / CPI / GDP | +50 / +20 / +50 d | " |
| JP, CA unemployment (OECD mirror) | +60 d | 150 d |
All rolling windows/percentiles/z-scores are trailing (causal). **Test**: `test_no_lookahead_truncation` removes every observation not yet known on a past date and checks all 28 assets' totals are identical to the full-data run.

## 5. Outputs
* `data/scores.json` — per asset: total, bias, coverage, agreement, each component (score, weight, effective weight, as-of date, age, inputs, note, source refs incl. URL/as-of/fetched_at/terms_risk), `missing[]` with reasons, flags; plus `top_setups`.
* **Top Setups**: assets with coverage ≥60% and |total| ≥ 2, ranked by `|total| × agreement`; direction LONG/SHORT; top-3 drivers shown.
* `data/score_history.json` — daily (weekday) component and total scores **2018-01-01 → latest**, *reconstructed* (see §8). `data/score_live_log.json` — append-only log of what each real run computed on its own date (the only truly un-hindsighted record; grows from now).

## 6. Universe
FX majors (EURUSD GBPUSD USDJPY USDCHF USDCAD AUDUSD NZDUSD), minors (EURGBP EURJPY GBPJPY AUDJPY CADJPY NZDJPY CHFJPY EURCHF EURAUD EURCAD GBPAUD GBPCHF AUDNZD AUDCAD), XAUUSD, XAGUSD, WTI, SPX, NDX, DJI, US10Y (yield).

## 7. Missing / delayed data
A component that is not available on a day — no data file, too little history, or latest observation older than its age limit — is **dropped for that day**; the remaining weights are renormalised (`total = Σ wᵢsᵢ / Σ wᵢ`). It is listed in `missing[]` with the reason ("stale: …", "insufficient history", "no free source…"). Coverage is reported so a score built on fewer components is visibly less reliable. If a pipeline refresh fails, the previous good file is kept (status `delayed`) and the age limits above decide whether it is still usable.

## 8. Backfill honesty & known caveats
* History is reconstructable from ~2018 because COT starts 2010 (3y percentile warm-up), Yahoo prices 2016-12 (252-bar warm-up), policy rates/FRED 2000.
* **Vintages**: macro series (payrolls, GDP, CPI revisions, OECD mirrors) are today's revised values, so the macro component has mild look-ahead in the backfill; real-time vintages (ALFRED, free key) would fix this — not done.
* Gold/silver/oil prices are continuous futures with roll gaps; XAUUSD spot has no free source. DXY, FX from Yahoo (unofficial; personal use).
* Cboe put/call has a hole 2019-10-04…2019-10-21 (percentile windows tolerate it, nothing is filled). SPX P/C definition changed (SPX+SPXW → +SPXO) — not used in scores.
* EUR macro uses Eurostat's current EA21 aggregate for all years (composition-adjusted back-series).
* Weights: v1.0 hand-set; v1.1 tuned for energy/indices only (section 9). No weight set has shown a statistically reliable edge. COT "contrarian at extremes" is flagged, not scored.
* Gaps: Japan/Swiss inflation (stale free series), 2Y differentials, retail sentiment, put/call walls and net options flow (not in v1 scores).

## 9. Weight tuning against forward returns (method v1.1)
Script: `python -m research.tune_weights` -> `research/tuning_results.json` (aggregates only: weights, IC, hit rates, bucket means; no prices). Generated 2026-12-02.

**Inputs.** The engine's reconstructed point-in-time component scores for all 28 markets (COT lagged to its release, macro lagged to typical publication, prices at the close; macro values are today's revised vintages, so past macro scores carry mild look-ahead, section 8). Only the component *weights* were varied. Forward returns are 5, 20 and 60 weekday price changes from the close of the score date (yield change in pp for the US 10Y); crosses use the synthetic USD-leg price.

**Parameters.** One non-negative weight per component of an asset group, summing to the group's free weight (1 minus the 0.10 reserved for the unavailable retail component in FX/metals), on a 0.05 grid. No sign flips, no negative weights, no per-asset sets beyond the class groups FX (21 pairs), metals (gold and silver together), energy (WTI), indices (SPX, NDX, DJI) and rates (US10Y). Gold was also tuned alone because it is the priority. Component lookbacks were not tuned.

**Protocol (fixed before looking at results).**
1. Objective = mean over the group's markets and over the three horizons of the time-series Spearman rank IC between score and forward return. Forward windows may not cross the end of the fitting period (embargo).
2. (A) Held-out split: fit on 2018-01..2023-12, test on 2024-01..2026-12-01, never touched during fitting.
3. (B) Walk-forward: expanding window, refit each year, out-of-sample years 2021..2026; each year uses weights fitted only on earlier data.
4. Adoption rule: a tuned set replaces the original only if it beats the original's mean IC by >= 0.03 in BOTH (A) and (B), and its held-out IC is > 0. Otherwise the simpler original weights stay. The shipped weights are exactly the ones validated in (A), not refitted on the held-out years.

**Decision.**

| group | decision | weights now (%) | IC 2018-23 orig -> tuned | IC 2024-26 orig -> tuned | walk-forward IC orig -> tuned |
|---|---|---|---|---|---|
| FX (21 pairs) | original kept | cot 25 · trend 30 · rates 20 · macro 15 | -0.10 -> -0.02 | -0.14 -> -0.09 | -0.11 -> -0.09 |
| Gold | original kept | cot 25 · trend 25 · real_yield 20 · usd 12 · sentiment 8 | -0.05 -> +0.01 | +0.16 -> +0.21 | +0.08 -> +0.07 |
| WTI | **tuned shipped** | cot 0 · trend 0 · macro 80 · usd 20 · sentiment 0 | +0.02 -> +0.20 | -0.16 -> +0.10 | -0.03 -> +0.11 |
| SPX/NDX/DJI | **tuned shipped** | cot 0 · trend 0 · macro 0 · sentiment 100 | -0.19 -> +0.10 | -0.23 -> +0.07 | -0.15 -> -0.00 |
| US 10Y | original kept | cot 35 · trend 40 · macro 25 | +0.18 -> +0.20 | +0.03 -> +0.09 | +0.07 -> -0.01 |
| Metals (gold+silver) | original kept | cot 25 · trend 25 · real_yield 20 · usd 12 · sentiment 8 | -0.08 -> +0.01 | +0.18 -> +0.19 | +0.05 -> +0.02 |

### Gold (XAUUSD), the priority
Tuned candidate: cot 40 · trend 0 · real_yield 50 · usd 0 · sentiment 0 (original: cot 25 · trend 25 · real_yield 20 · usd 12 · sentiment 8). **Rejected: original kept.** It looks better in the held-out split (mean IC +0.159 -> +0.211) but not in the walk-forward (+0.080 -> +0.074), and the walk-forward weights moved a lot from year to year (2021: cot 80 · trend 0 · real_yield 10 · usd 0 · sentiment 0; 2022: cot 55 · trend 0 · real_yield 35 · usd 0 · sentiment 0; 2023: cot 45 · trend 0 · real_yield 45 · usd 0 · sentiment 0; 2024: cot 40 · trend 0 · real_yield 50 · usd 0 · sentiment 0; 2025: cot 90 · trend 0 · real_yield 0 · usd 0 · sentiment 0; 2026: cot 90 · trend 0 · real_yield 0 · usd 0 · sentiment 0).

| weights | period | IC 5d | IC 20d | IC 60d | mean IC | hit 20d (abs score >= 2) | gold up-share 20d | bull-day 20d return | bear-day 20d return | turnover (abs change/day) | bias flips/yr |
|---|---|---|---|---|---|---|---|---|---|---|---|
| original | 2018-23 in-sample | -0.00 ±0.06 | -0.07 ±0.11 | -0.07 ±0.20 | -0.048 | 48% | 53% | +0.54% (n=498) | +0.69% (n=441) | 0.35 | 19 |
| original | 2024-26 out-of-sample | +0.08 ±0.08 | +0.25 ±0.16 | +0.15 ±0.29 | +0.159 | 74% | 64% | +3.31% (n=399) | +0.66% (n=49) | 0.30 | 19 |
| tuned (not shipped) | 2018-23 in-sample | +0.04 ±0.06 | -0.03 ±0.11 | +0.03 ±0.20 | +0.013 | 50% | 53% | +0.57% (n=553) | +0.53% (n=692) | 0.35 | 10 |
| tuned (not shipped) | 2024-26 out-of-sample | +0.12 ±0.08 | +0.20 ±0.16 | +0.31 ±0.29 | +0.211 | 60% | 64% | +5.30% (n=70) | +1.27% (n=128) | 0.29 | 20 |

± is about one standard error from the overlapping windows (optimistic). Hit rates are mostly the 2024-26 rally: gold rose in 64% of 20-day windows. Across all 7315 weight combinations the in-sample ranking agreed with the out-of-sample ranking (rank correlation 0.87); the original sat at the 87th percentile of out-of-sample results, the tuned set at the 99th, the grid median IC was +0.08, and the best in hindsight +0.23. 2024-26 is a single strong gold regime, so that agreement is weak evidence.

Sign check (each component alone, mean rank IC over the three horizons):

| component | 2018-23 | 2024-26 |
|---|---|---|
| cot | +0.002 | +0.092 |
| trend | -0.057 | +0.046 |
| real_yield | +0.010 | +0.150 |
| usd | -0.043 | +0.079 |
| sentiment | -0.124 | -0.180 |

Geopolitical risk (gold's 8% sentiment component) was negative in both periods. We did not flip it: it is a small weight, a sign chosen from the same data is tuning on the answer, and the tuned candidate already zeroes it. A follow-up with a pre-registered test would be needed before changing a sign.

### Pooled results (all 28 markets)
| weights | period | IC 5d | IC 20d | IC 60d | mean IC | pooled rank corr 20d | hit 20d | turnover | flips/yr |
|---|---|---|---|---|---|---|---|---|---|
| v1.0 original | 2018-23 in-sample | -0.045 | -0.101 | -0.127 | -0.091 | -0.072 | 47% | 0.35 | 19 |
| v1.0 original | 2024-26 out-of-sample | -0.070 | -0.099 | -0.196 | -0.122 | -0.016 | 50% | 0.34 | 19 |
| v1.0 original | whole history | -0.043 | -0.082 | -0.114 | -0.080 | -0.052 | 48% | 0.34 | 19 |
| v1.1 shipped | 2018-23 in-sample | -0.028 | -0.060 | -0.074 | -0.054 | -0.044 | 47% | 0.38 | 20 |
| v1.1 shipped | 2024-26 out-of-sample | -0.056 | -0.066 | -0.119 | -0.080 | -0.032 | 49% | 0.37 | 19 |
| v1.1 shipped | whole history | -0.027 | -0.046 | -0.059 | -0.044 | -0.039 | 48% | 0.37 | 20 |

**Honest reading.**
* Gold: no change. The original weights have a positive but statistically weak out-of-sample IC; the tuned candidate did not clear the walk-forward test.
* FX (21 of 28 markets) is negative in both periods under the original weights and under the tuned set, and at best about zero for any of the 1,330 weight sets in hindsight (best out-of-sample mean IC +0.03); its COT and trend components have had an *inverse* relationship with 20-60 day returns. The tuned FX set (90% rates differentials) is less wrong but still negative (-0.09 out of sample), so it failed the rule. A contrarian reading of FX positioning/trend is a hypothesis for a separate, pre-registered test, not something adopted here.
* Energy and indices passed the rule, but their out-of-sample IC (+0.10 and +0.07) is positive and inside its error band (about ±0.15 per market), they were selected from 1,771-10,626 candidates on 6 years of data, and the indices set (sentiment only) doubles turnover. They are improvements over a negative baseline, not evidence of skill. The indices set is degenerate in one respect: SPX, NDX and DJI now share a score.
* Mean IC improved out of sample (-0.122 -> -0.080) but the pooled rank correlation, which mixes markets, did not (-0.016 -> -0.032) and hit rates are about 50%.
* The site's pooled 21-day rank correlation (13 markets with a usable price history, Evidence page) moved from -0.044 (v1.0) to -0.008 whole-history, but -0.005 in-sample and -0.025 out-of-sample: part of the whole-history improvement is fitted. Do not read any of this as predictive power.
* Reverting: set `W_OIL` and `W_INDEX` in `scoring/assets.py` back to their `*_V1` dicts and bump `METHOD_VERSION`.

Limitations: one history, six out-of-sample years, heavily overlapping windows (effective sample ~ n/horizon), macro revision look-ahead, futures roll gaps in gold/oil, no costs or sizing, and 231 to 10,626 weight combinations searched per group. Re-run the script when new data arrives; the live append-only log (`score_live_log.json`) is the only truly un-hindsighted record.
