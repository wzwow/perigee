import { load } from "../data.js";
import { esc, fmtDate, fmtSGT, statusChip } from "../ui.js";

export async function render(main, _a, { scores: sc, meta }) {
  const [src, man] = await Promise.all([load("sources"), load("manifest")]);
  main.innerHTML = `
  <section aria-labelledby="t"><p class="eyebrow">Method</p><h1 id="t">How Perigee scores a market</h1>
    <p class="lede">No black box. Each score is a weighted average of a few plain components, every one computed from open data you can check. Method v${esc(meta.method_version)}.</p></section>

  <div class="prose">
    <h3>The scale</h3>
    <p>Every component and every total runs from <b>−10 (as bearish as it gets)</b> to <b>+10 (as bullish)</b> for the asset <i>as quoted</i> — so a positive USDJPY score favours USD/JPY rising, and for the US 10Y we score the <i>yield</i>.</p>
    <div class="scale" role="img" aria-label="Bias bands: strong bearish at or below minus 5, bearish at or below minus 2, neutral between, bullish at or above 2, strong bullish at or above 5">
      <div style="background:#ff8f7e33;color:#ffb3a7">Strong bearish<small>≤ −5</small></div><div style="background:#ff8f7e1a;color:#ffb3a7">Bearish<small>≤ −2</small></div><div style="background:#ffffff10">Neutral<small>−2 … +2</small></div><div style="background:#62d6b41a;color:#8fe6cc">Bullish<small>≥ +2</small></div><div style="background:#62d6b433;color:#8fe6cc">Strong bullish<small>≥ +5</small></div></div>
    <p>The moon beside each score shows the same thing visually: new moon = most bearish, half = neutral, full = most bullish. The number and label are always shown too.</p>

    <h3>The components</h3>
    <ol class="steps">
      <li><div><b>Positioning (COT).</b> Where large speculators sit in CFTC futures, as a share of open interest, compared with their own last three years, plus how fast it’s changing. Net long reads bullish. FX pairs use base minus quote (USD counted as zero).</div></li>
      <li><div><b>Trend.</b> How far price sits above or below its 50- and 200-day averages, and risk-adjusted momentum over about 1, 3 and 6 months. Computed privately; only the derived score and “% vs average” are shown.</div></li>
      <li><div><b>Rates &amp; carry (FX).</b> The gap between the two central banks’ policy rates and whether it’s widening or narrowing.</div></li>
      <li><div><b>Macro momentum.</b> Perigee’s own index: is jobs, inflation and growth data strengthening or weakening compared with that country’s own history? It’s not a surprise index and doesn’t use forecasts.</div></li>
      <li><div><b>Real yield &amp; US dollar (gold, silver).</b> Higher or rising 10-year real yields and a stronger dollar are headwinds; gold also gets a small boost from high geopolitical risk.</div></li>
      <li><div><b>Sentiment.</b> Gold: geopolitical risk. Indices: put/call, VIX and a weekly investor survey, read contrarian. Retail positioning would sit here but is unavailable.</div></li>
    </ol>
    <table class="tbl" style="margin:10px 0 4px"><caption class="sr">Nominal weights by asset group</caption><thead><tr><th>Group</th><th>Nominal weights</th></tr></thead><tbody>
      <tr><td>FX majors &amp; crosses</td><td>COT 25 · Trend 30 · Rates 20 · Macro 15 · Retail 10</td></tr>
      <tr><td>Gold, silver</td><td>COT 25 · Trend 25 · Real yield 20 · USD 12 · Sentiment 8 · Retail 10</td></tr>
      <tr><td>WTI crude</td><td>Macro 80 · USD 20 <span class="faint">(COT, Trend, Sentiment at 0: shown for reference)</span> · v1.0 was COT 25 · Trend 30 · Macro 15 · USD 15 · Sentiment 15</td></tr>
      <tr><td>S&amp;P 500, Nasdaq-100, Dow</td><td>Sentiment 100 <span class="faint">(COT, Trend, Macro at 0: shown for reference; the three indices therefore share one score)</span> · v1.0 was COT 25 · Trend 30 · Macro 20 · Sentiment 25</td></tr>
      <tr><td>US 10Y yield</td><td>COT 35 · Trend 40 · Macro 25</td></tr></tbody></table>
    <p class="small muted">Version 1.0 weights were judgement calls. Version 1.1 re-weighted energy and indices using a pre-registered walk-forward test; FX, gold, silver and the 10Y kept their v1.0 weights because tuning did not beat them out of sample. Even so, no set of weights has shown a reliable edge: see the <a href="#/evidence">Evidence page</a> for in-sample and out-of-sample results, including the unflattering ones.</p>

    <h3>When data is missing or late</h3>
    <p>If a component has no data, or its latest reading is too old, it’s <b>dropped</b> and the remaining weights are rescaled — never filled with zero or guessed. <b>Coverage</b> shows how much of the nominal weight was available; below 60% the asset reads “Insufficient data”. <b>Agreement</b> shows how much of the available weight points the same way as the total.</p>

    <h3>Top setups</h3>
    <p>Markets with at least 60% coverage and |score| of 2 or more, ranked by |score| × agreement. “Long/short bias” describes the score’s direction, not a trade signal.</p>

    <h3>History &amp; honesty</h3>
    <ul>
      <li>The history charts are <b>reconstructed</b>: each day uses only data that had been published by then (COT lagged to its release, macro to typical publication delays). They are not a record of what the dashboard showed at the time.</li>
      <li>Macro series are today’s revised values, so past macro scores have mild hindsight. A live, append-only log starts from the first scheduled run.</li>
      <li>Gold, silver and oil use front-month futures, which jump when contracts roll. Spot gold has no free source.</li>
      <li>Not covered yet: Japan and Swiss inflation (the free OECD series is stale), 2-year differentials outside the US, retail sentiment, and live option flow. The economic calendar is a rolling two-week view whose forecasts are unverified.</li>
      <li>The <a href="#/evidence">Evidence page</a> shows how scores lined up with later price moves in the reconstructed history. It is in-sample and not a profitability test. Perigee is a way to see macro context at a glance, not a signal service.</li>
    </ul>
  </div>


  <section class="sec" aria-labelledby="gl">
    <div class="sec-h"><div><h2 id="gl">Glossary</h2><p>Short definitions for the terms used across the site.</p></div></div>
    <div class="card"><dl class="kv gloss">${GLOSS.map(([t, d]) => `<div><dt>${esc(t)}</dt><dd>${esc(d)}</dd></div>`).join("")}</dl></div>
  </section>

  <section class="sec" aria-labelledby="ds">
    <div class="sec-h"><div><h2 id="ds">Data sources</h2><p>All free. The site only reads pre-built files from its own server — your browser never calls these APIs.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Data sources table"><table class="tbl"><thead><tr><th>Source</th><th>Cadence</th><th>Used for</th><th>Key?</th><th>What we publish</th></tr></thead><tbody>
      ${src.map((s) => `<tr><td><a href="${esc(s.url)}" target="_blank" rel="noopener noreferrer">${esc(s.name)}</a></td><td>${esc(s.cadence)}</td><td>${esc(s.use)}</td><td>${esc(s.key)}</td><td>${esc(s.publish)}</td></tr>`).join("")}</tbody></table></div></div>
  </section>

  <section class="sec" aria-labelledby="fr">
    <div class="sec-h"><div><h2 id="fr">Data freshness</h2><p>Latest fetch of every series behind the scores. “Data to” is the newest observation in that series. Built ${fmtSGT(meta.built_at)}.</p></div></div>
    <div class="card"><div class="tscroll" tabindex="0" role="region" aria-label="Series freshness table" style="max-height:460px;overflow:auto"><table class="tbl"><thead><tr><th>Series</th><th>Status</th><th>Data to</th><th>Fetched (SGT)</th></tr></thead><tbody>
      ${man.filter((m) => !/aaii/i.test(m.series_id)).map((m) => `<tr><td><a href="${esc(m.source_url)}" target="_blank" rel="noopener noreferrer">${esc(m.series_id)}</a>${m.terms_risk ? ' <span class="chip warn">derived only</span>' : ""}</td><td>${m.status === "ok" ? '<span class="chip bull">ok</span>' : statusChip(m.status)}</td><td class="mono">${fmtDate(m.source_asof)}</td><td class="mono small">${fmtSGT(m.fetched_at)}</td></tr>`).join("")}</tbody></table></div></div>
  </section>

  <section class="sec"><div class="card flat"><h3 style="margin-bottom:6px">Credits &amp; licences</h3><p class="note">Geopolitical risk: Caldara &amp; Iacoviello (2022), “Measuring Geopolitical Risk”, <i>American Economic Review</i> 112(4). FRED® is a service of the Federal Reserve Bank of St. Louis; ICE BofA indices © ICE Data Indices, LLC (latest value and percentile only). Eurostat data © European Union (CC BY 4.0). ONS data under the Open Government Licence v3.0. BIS data free with attribution. Fonts: Instrument Sans, Instrument Serif, DM Mono (SIL OFL). Perigee is an independent project and is not affiliated with any data provider.</p></div></section>`;
  return "Method";
}

const GLOSS = [
  ["COT (Commitments of Traders)", "A weekly CFTC report of who holds futures positions. “Non-commercial” traders are mostly speculators such as funds."],
  ["Open interest (OI)", "The number of futures or option contracts still open. Net position as a share of open interest lets markets of different size be compared."],
  ["Percentile", "Where today’s value sits within its own history: 90 means higher than 90% of the readings in the window (three years for positioning)."],
  ["z-score", "How many standard deviations a value is from its own recent average. Used for the macro momentum index so different indicators are comparable."],
  ["Policy rate", "The central bank’s main interest rate. The gap between two currencies’ policy rates is the simple carry measure used here."],
  ["Carry", "The income from holding the higher-yielding currency against the lower-yielding one, before the exchange rate moves."],
  ["Real yield (TIPS)", "The yield on inflation-protected US Treasuries: the interest rate after expected inflation. Gold tends to struggle when it rises."],
  ["Breakeven inflation", "The market’s implied inflation: the nominal Treasury yield minus the TIPS yield of the same maturity."],
  ["Yield-curve spread", "The 10-year minus 2-year (or 3-month) Treasury yield. Below zero is an inverted curve, historically a recession warning."],
  ["OAS (credit spread)", "Option-adjusted spread: the extra yield corporate bonds pay over Treasuries. Wider spreads mean more perceived credit risk."],
  ["Put/call ratio", "Put option volume divided by call volume. A high reading means traders are buying protection; Perigee reads it contrarian."],
  ["Option wall", "A strike price with unusually large open interest. Dealers hedging those contracts can make such levels act like magnets or barriers."],
  ["VIX", "The Cboe volatility index: the market’s expected 30-day swing in the S&P 500, a fear gauge."],
  ["GPR", "The Caldara–Iacoviello Geopolitical Risk index, built from newspaper coverage of geopolitical tension."],
  ["Coverage / agreement", "Coverage is the share of nominal weight with data. Agreement is how many of the available components point the same way as the total."],
  ["Reconstructed history", "Past scores recomputed with today’s rules using only data that would have been published by each date. Not a live record."],
];
