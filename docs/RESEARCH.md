# Feature → data source research (2026-12-02)

Prices marked **[page]** were read on the vendor page this session; **[3rd-party]** came from a web-search snippet of a review/comparison page (verify before paying).

| Feature | Best free source | Keyed / paid option (USD/mo) | Recommendation |
|---|---|---|---|
| Asset & FX scorecards, Top Setups, score history | Derived from the series below. History depth: COT 2010+, FRED 2000+, Yahoo prices 10y, Cboe P/C 2006+, AAII 1987+, BIS rates 2000+ | — | Build scores in milestone 2 from our own JSON; snapshot daily so retail-sentiment/options history accumulates (no free history exists for those). |
| COT | CFTC Public Reporting API (works, 15 markets, as of 2026-11-24) | none needed | Done. |
| Retail sentiment (XAUUSD etc.) | Myfxbook community-outlook API: free (100 req/24h, own account login, session IP-bound) [page: myfxbook.com/api]. IG: `/clientsentiment/{marketId}` needs IG account + API key [3rd-party]. Dukascopy SWFX: free widget/embed on site; JForex API terms forbid redistribution [3rd-party]. | Myfxbook paid tier 2,880 req/day (price not found) | Ask user for a free Myfxbook account (email+password into GH secret); poll ~hourly. Not implemented: terms for redistribution unclear. Embed Dukascopy widget as optional UI element only. |
| Put/call ratio | Cboe per-day JSON + archive CSVs (works; latest 2026-12-01 total 0.88, equity 0.56, index 1.10) | — | Done. |
| Put/call walls (OI by strike) | Yahoo options chain (works now for GLD/SPY/QQQ via cookie+crumb; unofficial, ToS-restricted). Cboe delayed-quote JSON = 403 from this box. | Massive (ex-Polygon) options: Starter 29 / Developer 79 / Advanced 199 [3rd-party, OptionStack/DeskTested read of massive.com/pricing; page is JS-rendered]. Tradier: API included free with a (free "Lite") brokerage account, chains with OI; sandbox delayed 15 min [page: docs.tradier.com, tradier.com/pricing]. ORATS Delayed Data API 199 [page: orats.com/data-api]. Cboe DataShop option EOD summary ~300 (420 with greeks) [3rd-party snippet of datashop.cboe.com] | Start with Yahoo for GLD/SPY/QQQ (stop-gap) + daily archive; for reliability get Tradier token (cost 0 if user is willing to open an account) or Massive Starter $29. Gold *futures* option walls (GC) need CME data: paid, defer; GLD walls are a good proxy. |
| Net options flow | none | Unusual Whales API: Starter 99 / Basic 150 / Advanced 375, 7-day trial needs card [3rd-party read 2026-11-16 of unusualwhales.com/pricing; page itself is JS-rendered]. Massive Developer 79 adds 15-min-delayed trades (no quotes -> can't classify aggressor). | Defer. Highest cost/lowest value. If wanted: UW Starter 99. |
| AAII | Official xls (works intermittently, Incapsula bot wall; ToS restricts redistribution) | none | Keep private; show only latest reading with attribution + link, or ask AAII. |
| Economic surprise / strength indexes | Strength index: build from actual releases (FRED, Eurostat, ONS) with z-scores — free. Surprise needs consensus: no clearly-licensed free source. `biquote.io/api/calendar` is keyless and returns actual/forecast/previous (e.g. EU CPI 3.8 vs 3.6 f'cast, 2026-12-01) and its terms allow product use, but forecast provenance is unstated and no SLA [page: biquote.io/terms]. | Trading Economics API: Standard 199 (500 req/mo), Professional 399; **calendar API is Enterprise-only** [3rd-party reads of tradingeconomics.com/api/pricing.aspx; direct fetch was 403]. FXMacroData: Individual 50, free USD tier 100 req/day [3rd-party]. | Build own "Macro Momentum" (actual-data z-score) now; pilot surprise index on biquote and validate against another source; consider FXMacroData $50 if consensus quality matters. Don't call it Citi ESI. |
| G7 heatmaps (jobs, inflation, growth) | US: FRED (UNRATE 4.1, PAYEMS, CPI). DE/FR/IT/EA21: Eurostat (works). UK: ONS generator CSV (works; unemployment to 2026-08, CPI 2026-10). Japan/Canada: FRED OECD mirrors only for unemployment (JP 2026-09, CA 2026-10); their CPI mirrors are stale (JP 2021-06). | Japan e-Stat free appId; StatCan blocks scripts -> use their CSV downloads manually or FRED/OECD; Trading Economics 199+ would cover all | Good enough free for US/EU/UK; ask user for e-Stat appId (free) for Japan; Canada CPI/GDP remains a gap. |
| Market spreads | FRED: 2s10s (T10Y2Y 0.19), 10Y-3M, HY OAS 3.60, IG OAS 0.96, BBB OAS 1.21 (all 2026-11-30). Note FRED/ICE only exposes ~3 years of OAS history (784 obs). Cross-country 10Y: monthly OECD via FRED. | Daily non-US yields: ECB yield-curve API (EA, free), others paid (Tradingeconomics/Refinitiv) | OK for US spreads; cross-country spreads monthly-only on free tier. |
| Carry scanner | BIS policy rates daily for all 8 currencies (USD 3.875, EUR 2.5, GBP 4.0, JPY 1.25, CAD 2.5, AUD 4.85, NZD 2.75, CHF 0.0). 2Y yields: US only free (FRED DGS2 4.74). | — | Use policy-rate differentials for v1 (label it so); add 2Y later. |
| Geopolitical risk | Caldara-Iacoviello GPR monthly (2026-11 = 119.0, partial month) + daily (2026-12-01 = 119.5); GDELT DOC API = HTTP 429 | — | Use GPR; revisit GDELT with slower polling. |
| Trend score (prices) | Yahoo chart API (works with a short honest UA + session; unofficial, personal-use). FRED H.10 FX, SP500, NASDAQ100, DJIA, WTI as official fallbacks | Not checked this session: Twelve Data, Alpha Vantage, Tiingo, Massive currencies; (prices unverified, so not quoted) | Use Yahoo + FRED fallback now; request one keyed FX/gold price API key as insurance. |

## Gold (XAUUSD) coverage — priority asset
| Need | Status | Latest |
|---|---|---|
| COT gold (COMEX) | ok (legacy + managed money) | 2026-11-24: non-comm net +157,349 (42.1% OI), MM long 122,882 / short 21,471 |
| Real yield DFII10 / breakeven T10YIE | ok (FRED) | 2.78 / 2.15 (2026-11-30) |
| USD: ICE DXY / Fed broad index | ok (Yahoo / FRED DTWEXBGS) | 104.756 (2026-12-02) / 123.988 (2026-11-27) |
| Price | GC=F futures + GLD ok; **spot XAUUSD has no free keyless source** (Yahoo XAUUSD=X 404, LBMA 403, Stooq bot-wall) | GC=F 3,609.1 (2026-12-02, partial day), GLD 330.62 (2026-12-01) |
| GLD options OI / walls | ok via Yahoo (snapshot) | nearest expiry 2026-12-02: big put OI 294 (1,295), call OI 355 (3,681) |
| Put/call (market-wide) | ok | total 0.88 (2026-12-01); GLD-specific P/C needs chain volume (Yahoo gives it) |
| Retail sentiment XAUUSD | needs Myfxbook login (or IG key); not implemented | — |
| Other: VIX 19.26 (2026-12-01), GPR, policy rates | ok | |

## Hosting
* **GitHub Pages (user wzwow) + scheduled GitHub Actions** (recommended MVP): Actions cron runs `pipeline.run_all`, commits/publishes `data/*.json`; the site is static and only reads same-origin JSON, so no CORS problem and no keys in the browser. Keys (FRED, Myfxbook, Tradier…) live in repo Secrets. Pages limits [page: docs.github.com/pages/…/github-pages-limits]: site ≤1 GB, ~100 GB/month soft bandwidth, soft 10 builds/hour (not for custom Actions deploys), not for commercial SaaS. Calling FRED/CFTC/Yahoo/Cboe directly from the browser is a bad idea: CORS isn't guaranteed, keys would leak, Yahoo throttles.
* Caveats: (1) runner IPs are shared datacentre IPs — Yahoo / AAII (Incapsula) / Cboe may block them; **untested from Actions**. (2) A public repo/site republishes the data -> don't publish `data/restricted/` (AAII) and check Cboe/ICE/Yahoo terms; consider publishing only derived scores. (3) From general knowledge, not verified today: cron timing is best-effort and scheduled workflows pause after 60 days of repo inactivity.
* Fallback: a small VPS (~$5/mo) with cron, or Cloudflare Workers/Pages + cron triggers (free tier, unverified today) if Actions IPs get blocked; a Worker can also proxy keyed feeds and hide keys.

## Keys / accounts to request from the user (priority order)
1. FRED API key — free (reliability; `last_updated`).
2. Myfxbook free account login — for XAUUSD/FX retail sentiment (needs GH secret; check terms for display).
3. Tradier brokerage account token (free Lite plan) or Massive Options Starter $29 — option-chain OI for walls.
4. e-Stat (Japan) free appId.
5. Optional: one FX/gold price API key (Twelve Data / Alpha Vantage free tiers — not verified here); FXMacroData $50 or Trading Economics $199 only if consensus quality for surprise index is wanted; Unusual Whales $99+ only if net flow is wanted.
