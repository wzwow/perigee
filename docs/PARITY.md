# Feature parity with the public feature list of comparable macro-bias dashboards

Scope: **functionality only**, from the vendor's public marketing pages. Perigee's design, wording, colours, scoring formulas
and code are its own; nothing is copied. "Done" means a working feature built on free, redistributable data.

| Advertised capability (paraphrased) | Perigee | Status | Note |
|---|---|---|---|
| Per-market bias scorecards (FX, indices, commodities, metals, bonds) | Overview cards + Scanner table, 28 markets | Done | Dense/detailed toggle; each score shows components, weights, sources, as-of |
| Forex scorecard | Scanner "FX majors / crosses", 21 pairs | Done | |
| Top setups ranking | Overview list + Scanner table (sortable, "top setups only" filter) | Done | |
| Sortable / filterable scanner | `#/scanner`: sort every column, group, bias, search, density, CSV export | Done | |
| Asset detail with tabs | `#/asset/KEY/<tab>`: Breakdown, History, Positioning, Drivers, Evidence | Done | Deep-linkable, keyboard arrows |
| COT reports | `#/cot` (15 CFTC markets: net % OI, 3y percentile, 1w/4w change, crowding flag, charts) + per-asset tab | Done | CFTC public API |
| Score-history indicator | Score history chart with component toggles and 1Y/3Y/5Y/All | Partial | Score line only; **price overlay is withheld** because Yahoo terms forbid republishing prices |
| Retail sentiment | Explicit "Not available" panel | Missing | Needs a login or paid API; component is dropped and re-weighted |
| Put/call ratio | Cboe put/call, 3y percentile, history of the percentile | Done | Raw ratios are not republished (derived only) |
| Put & call walls | 7 ETFs (GLD SLV USO SPY QQQ IWM DIA): top strikes, nearest vs all expiries | Done | Dated snapshot of open interest, not live |
| Net options flow | Explicit "Not available" panel | Missing | Signed trade flow is paid data; OI walls are the free substitute |
| AAII sentiment | Used privately as one small input; panel explains why nothing is shown | Partial | Members' content: not republished |
| Economic surprise index | Explicit "Not available" panel; own momentum index instead | Missing | Needs licensed consensus forecasts |
| Economic strength index | Perigee momentum index, 8 currencies, monthly history | Done | Own method, documented in docs/SCORING.md |
| Economic data heatmaps | Country heatmap: US, UK, DE, FR, IT, EA, JP, CA, AU, NZ, CH (jobs, inflation, growth) | Partial | Japan and Swiss inflation: the free OECD series is stale, shown as "missing" with the reason |
| Historical labour data | `#/economy` Labour: unemployment, U-6, payrolls change, wages y/y, claims, JOLTS, participation | Done | US only (FRED) |
| Historical growth data | `#/economy` Growth: GDP q/q and y/y, industrial production, retail sales | Done | US only |
| Historical inflation data | `#/economy` Inflation: CPI, core CPI, PCE, core PCE, PPI, 10Y breakeven | Done | US only |
| Market spreads | Macro page: 10Y-2Y, 10Y-3M, real yield, breakeven, credit OAS (latest + percentile), dollar | Done | |
| Carry trade scanner | Policy-rate carry table, sortable | Done | Policy-rate gaps (2Y yields are free for the US only) |
| Geopolitical risk tracker | GPR daily 30-day average with percentile | Done | Caldara-Iacoviello |
| Economic calendar | `#/calendar` (this week + next, SGT with local time, 8 scored currencies), gold events highlighted, next gold-moving US events on Overview and the gold page | Done (with caveat) | Free keyless feed (biquote.io); forecasts are unverified (provider does not state their origin) and say so; two-week window only; refreshes with each build, not live |
| Learning material / tooltips | "How this is scored" on every component, Glossary on Method, chart tooltips | Done | |
| Evidence that scores mean something | `#/evidence`: forward-return table by score bucket, per market | Extra | In-sample vs out-of-sample (2024+) and weight-tuning results labelled; the result is weak and says so (method v1.1, `docs/SCORING.md` §9) |
