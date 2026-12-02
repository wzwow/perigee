# LunarPulse scoring method (v1.0) — original, transparent, point-in-time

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
| WTI | COT .25 · Trend .30 · Macro .15 · USD .15 · Sentiment(VIX) .15 |
| SPX, NDX, DJI | COT .25 · Trend .30 · Macro .20 · Sentiment .25 |
| US10Y (yield) | COT .35 · Trend .40 · Macro .25 |
Weights are judgement calls, not fitted. The history file lets you backtest/tune them later (beware overfitting).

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
* The weights/thresholds are untuned heuristics; backtest before relying on them. COT "contrarian at extremes" is flagged, not scored.
* Gaps: Japan/Swiss inflation (stale free series), 2Y differentials, retail sentiment, put/call walls and net options flow (not in v1 scores).
