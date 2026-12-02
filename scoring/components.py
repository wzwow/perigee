"""Component calculators. Each returns a Comp whose `score` is a daily Series in [-10, +10] (NaN = missing/stale)."""
from __future__ import annotations
from dataclasses import dataclass, field
import numpy as np
import pandas as pd
from .inputs import Series, Src, load_values, load_price, fred_period_end, LAG
from .util import clip, rolling_pct, rolling_z, asof_daily

# ---- tunable constants (documented in docs/SCORING.md) ----
COT_WINDOW, COT_MIN = 156, 104          # weeks (3y), min 2y of history
COT_MAX_AGE = 12                        # days since report date
PRICE_MAX_AGE = 5
TREND_W = (0.4, 0.6)                    # structure, momentum
RATE_W = (0.7, 0.3)                     # level differential, 6m change
RATE_DIFF_K, RATE_CHG_K = 2.5, 5.0
POLICY_MAX_AGE = 60
DAILY_MACRO_MAX_AGE = 7
MACRO_MAX_AGE = {"M": 150, "Q": 240}
MACRO_Z_K = 4.0


@dataclass
class Comp:
    score: pd.Series
    inputs: pd.DataFrame
    obs: pd.Series                       # date of the latest underlying observation used (per day)
    srcs: list = field(default_factory=list)
    note: str = ""
    weight_factor: pd.Series | None = None   # optional per-day multiplier on the component weight

    def last(self, d):
        return self.score.get(d, np.nan)


def _neg(c: Comp, note="") -> Comp:
    return Comp(-c.score, c.inputs, c.obs, c.srcs, (c.note + " " + note).strip(), c.weight_factor)


# ------------------------------------------------------------------ COT
def cot_component(key: str, cal, invert=False) -> Comp:
    s = load_values(f"cot/cot_{key}.json", "net_noncomm_pct_oi", LAG["cot"])
    net = s.s
    d1 = net.diff(1)
    d4 = net.diff(4)
    pct = rolling_pct(net, COT_WINDOW, COT_MIN)
    z1 = (d1 - d1.rolling(COT_WINDOW, min_periods=COT_MIN).mean()) / d1.rolling(COT_WINDOW, min_periods=COT_MIN).std()
    z4 = (d4 - d4.rolling(COT_WINDOW, min_periods=COT_MIN).mean()) / d4.rolling(COT_WINDOW, min_periods=COT_MIN).std()
    level = (pct - 50) / 5.0
    mom = clip(5.0 * (0.5 * z1 + 0.5 * z4))
    score = clip(0.7 * level + 0.3 * mom)
    obs = pd.DataFrame({"known": s.known, "obs": net.index, "score": score, "net_pct_oi": net, "pct_3y": pct,
                        "chg_1w": d1, "chg_4w": d4, "level_score": level, "momentum_score": mom})
    m = asof_daily(obs, cal, COT_MAX_AGE)
    comp = Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src], f"CFTC legacy non-commercial net % of OI, futures-only ({key})")
    return _neg(comp, "(inverted: asset is the opposite side of the futures contract)") if invert else comp


# ------------------------------------------------------------------ trend
def trend_series(close: pd.Series) -> pd.DataFrame:
    """Native-calendar trend score from a daily close series (see SCORING.md section 2)."""
    c = close.astype(float)
    sma50, sma200 = c.rolling(50).mean(), c.rolling(200).mean()
    votes = (np.sign(c - sma50) + np.sign(c - sma200) + np.sign(sma50 - sma200)) / 3.0
    A = votes * 10.0
    lr = np.log(c).diff()
    sig = lr.rolling(252).std()
    ms = []
    for h in (21, 63, 126):
        ms.append(np.log(c / c.shift(h)) / (sig * np.sqrt(h)))
    m = pd.concat(ms, axis=1).mean(axis=1, skipna=False)
    B = clip(5.0 * m)
    T = TREND_W[0] * A + TREND_W[1] * B
    return pd.DataFrame({"score": T, "close": c, "sma50": sma50, "sma200": sma200, "structure_score": A, "momentum_score": B,
                         "mom_t": m})


def trend_component(price: Series, cal) -> Comp:
    t = trend_series(price.s).dropna(subset=["score"])
    obs = t.copy()
    obs["known"] = obs.index
    obs["obs"] = obs.index
    m = asof_daily(obs.reset_index(drop=True), cal, PRICE_MAX_AGE)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [price.src],
                "40% MA structure + 60% vol-normalised momentum (21/63/126 bars)")


def trend_from_series(price: pd.Series, src_list, cal, note="") -> Comp:
    t = trend_series(price).dropna(subset=["score"])
    obs = t.copy(); obs["known"] = obs.index; obs["obs"] = obs.index
    m = asof_daily(obs.reset_index(drop=True), cal, PRICE_MAX_AGE)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], src_list, note or "synthetic price")


# ------------------------------------------------------------------ rates / carry
def policy_daily(ccy: str, cal) -> tuple[pd.Series, pd.Series, Src]:
    s = load_values(f"policy_rates/policy_{ccy}.json", "value", LAG["policy"])
    o = pd.DataFrame({"known": s.known, "obs": s.s.index, "rate": s.s})
    m = asof_daily(o, cal, POLICY_MAX_AGE)
    return m["rate"], m["obs"], s.src


def rates_pair(base: str, quote: str, cal) -> Comp:
    rb, ob, sb = policy_daily(base, cal)
    rq, oq, sq = policy_daily(quote, cal)
    diff = rb - rq
    chg = diff - diff.shift(130)    # ~6 calendar months of weekdays
    score = clip(RATE_W[0] * clip(RATE_DIFF_K * diff) + RATE_W[1] * clip(RATE_CHG_K * chg))
    # if the 6m change is not computable yet, fall back to level only? NO - never fill: require both.
    inp = pd.DataFrame({"rate_base": rb, "rate_quote": rq, "diff_pp": diff, "diff_chg_6m": chg})
    return Comp(score, inp, pd.concat([ob, oq], axis=1).min(axis=1), [sb, sq],
                "policy-rate differential (BIS), 2Y differentials unavailable for non-US free")


# ------------------------------------------------------------------ gold-type components
def real_yield_component(cal) -> Comp:
    s = load_values("fred/fred_DFII10.json", "value", LAG["fred_daily"])
    y = s.s
    pct = rolling_pct(y, 1260, 750)
    chg = y - y.shift(63)
    z = rolling_z(chg, 1260, 750)
    lvl = -(pct - 50) / 5.0
    cs = -MACRO_Z_K * clip(z, 2.5)
    score = clip(0.5 * lvl + 0.5 * cs)
    o = pd.DataFrame({"known": s.known, "obs": y.index, "score": score, "real_yield": y, "pct_5y": pct, "chg_63d": chg,
                      "level_score": lvl, "change_score": cs})
    m = asof_daily(o, cal, DAILY_MACRO_MAX_AGE)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src], "10Y TIPS real yield (FRED DFII10): lower/falling = bullish")


def usd_component(cal, dxy_price: Series) -> Comp:
    t = trend_component(dxy_price, cal)
    return _neg(t, "= minus DXY trend score")


def gpr_component(cal) -> Comp:
    s = load_values("geopolitics/gpr_daily.json", "gprd_ma30", LAG["gpr"])
    g = s.s
    pct = rolling_pct(g, 1095, 365)
    score = clip((pct - 50) / 5.0)
    o = pd.DataFrame({"known": s.known, "obs": g.index, "score": score, "gpr_ma30": g, "pct_3y": pct})
    m = asof_daily(o, cal, 10)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src], "Caldara-Iacoviello daily GPR (30d MA), 3y percentile; high = bullish for gold")


# ------------------------------------------------------------------ risk sentiment (indices / oil)
def vix_component(cal) -> Comp:
    s = load_values("cboe/cboe_vix.json", "close", LAG["cboe"])
    v = s.s
    sma = v.rolling(20).mean()
    score = clip(-np.log(v / sma) * 40.0)
    o = pd.DataFrame({"known": s.known, "obs": v.index, "score": score, "vix": v, "sma20": sma})
    m = asof_daily(o, cal, PRICE_MAX_AGE)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src], "VIX vs its 20d mean: falling VIX = bullish risk appetite")


def pc_component(cal) -> Comp:
    s = load_values("cboe/cboe_pc_equity.json", "pc_ratio", LAG["cboe"])
    p = s.s.rolling(10, min_periods=8).mean()
    pct = rolling_pct(p, 756, 250)
    score = clip((pct - 50) / 5.0)      # contrarian: crowded puts (high P/C) = bullish
    o = pd.DataFrame({"known": s.known, "obs": p.index, "score": score, "pc_equity_10d": p, "pct_3y": pct})
    m = asof_daily(o, cal, PRICE_MAX_AGE)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src],
                "Cboe equity put/call, 10d mean, 3y percentile; contrarian (high = bullish)")


def aaii_component(cal) -> Comp:
    s = load_values("restricted/aaii_sentiment.json", "spread", LAG["aaii"])
    sp = s.s
    pct = rolling_pct(sp, 156, 104)
    score = clip(-(pct - 50) / 5.0)     # contrarian
    o = pd.DataFrame({"known": s.known, "obs": sp.index, "score": score, "bull_bear_spread": sp, "pct_3y": pct})
    m = asof_daily(o, cal, 14)
    return Comp(m["score"], m.drop(columns=["score", "obs"]), m["obs"], [s.src],
                "AAII bull-bear spread, 3y percentile; contrarian (high = bearish). Derived only; raw data stays private")


def mean_comp(parts: dict[str, Comp], note: str) -> Comp:
    sc = pd.concat({k: c.score for k, c in parts.items()}, axis=1)
    out = sc.mean(axis=1, skipna=True)
    out[sc.notna().sum(axis=1) == 0] = np.nan
    inp = pd.concat({k: c.score for k, c in parts.items()}, axis=1)
    inp.columns = [f"{k}_score" for k in parts]
    for k, c in parts.items():
        for col in c.inputs.columns:
            inp[f"{k}.{col}"] = c.inputs[col]
        inp[f"{k}.obs"] = c.obs
    obs = pd.concat([c.obs for c in parts.values()], axis=1).min(axis=1)
    return Comp(out, inp, obs, [s for c in parts.values() for s in c.srcs], note)


# ------------------------------------------------------------------ macro strength
# (loader, file, transform kind, lag key).  loader "F:M"/"F:Q" = FRED (dated at period START, monthly/quarterly);
# "P" = Eurostat/ONS (period strings YYYY-MM / YYYY-Qn).
MACRO_SPECS = {
    "USD": {"jobs": [("F:M", "fred/fred_UNRATE.json", "unemp", "us_jobs"), ("F:M", "fred/fred_PAYEMS.json", "payroll", "us_jobs")],
            "inflation": [("F:M", "fred/fred_CPIAUCSL.json", "cpi_index", "us_cpi"), ("F:M", "fred/fred_CPILFESL.json", "cpi_index", "us_cpi")],
            "growth": [("F:Q", "fred/fred_A191RL1Q225SBEA.json", "gdp", "us_gdp")]},
    "EUR": {"jobs": [("P", "national/eurostat_unemployment_EA21.json", "unemp", "ea_unemp")],
            "inflation": [("P", "national/eurostat_cpi_yoy_EA21.json", "cpi_yoy", "ea_cpi")],
            "growth": [("P", "national/eurostat_gdp_qoq_EA21.json", "gdp", "ea_gdp")]},
    "GBP": {"jobs": [("P", "national/ons_unemployment_GB.json", "unemp", "uk_unemp")],
            "inflation": [("P", "national/ons_cpi_yoy_GB.json", "cpi_yoy", "uk_cpi")],
            "growth": [("P", "national/ons_gdp_qoq_GB.json", "gdp", "uk_gdp")]},
    "JPY": {"jobs": [("P", "national/oecd_unemployment_JP.json", "unemp", "oecd_unemp")],
            "inflation": [("P", "national/oecd_cpi_yoy_JP.json", "cpi_yoy", "oecd_cpi")],
            "growth": [("P", "national/oecd_gdp_qoq_JP.json", "gdp", "oecd_gdp")]},
    "CAD": {"jobs": [("P", "national/oecd_unemployment_CA.json", "unemp", "oecd_unemp")],
            "inflation": [("P", "national/oecd_cpi_yoy_CA.json", "cpi_yoy", "oecd_cpi")],
            "growth": [("P", "national/oecd_gdp_qoq_CA.json", "gdp", "oecd_gdp")]},
    "AUD": {"jobs": [("P", "national/oecd_unemployment_AU.json", "unemp", "oecd_unemp")],
            "inflation": [("P", "national/oecd_cpi_yoy_AU.json", "cpi_yoy", "oecd_cpi")],
            "growth": [("P", "national/oecd_gdp_qoq_AU.json", "gdp", "oecd_gdp")]},
    "NZD": {"jobs": [("P", "national/oecd_unemployment_NZ.json", "unemp", "oecd_unemp")],
            "inflation": [("P", "national/oecd_cpi_yoy_NZ.json", "cpi_yoy", "oecd_cpi")],
            "growth": [("P", "national/oecd_gdp_qoq_NZ.json", "gdp", "oecd_gdp")]},
    "CHF": {"jobs": [("P", "national/oecd_unemployment_CH.json", "unemp", "oecd_unemp")],
            "inflation": [("P", "national/oecd_cpi_yoy_CH.json", "cpi_yoy", "oecd_cpi")],
            "growth": [("P", "national/oecd_gdp_qoq_CH.json", "gdp", "oecd_gdp")]},
}


def _transform(kind: str, s: pd.Series) -> tuple[pd.Series, str]:
    if kind == "unemp":
        x = -(s - s.shift(6)); return rolling_z(x, 120, 36), "M"
    if kind == "payroll":
        x = ((s / s.shift(3)) ** 4 - 1) * 100; return rolling_z(x, 120, 36), "M"
    if kind == "cpi_index":
        yoy = (s / s.shift(12) - 1) * 100; return rolling_z(yoy - yoy.shift(3), 120, 36), "M"
    if kind == "cpi_yoy":
        return rolling_z(s - s.shift(3), 120, 36), "M"
    if kind == "unemp_q":      # quarterly job series: same idea, 2 quarters = 6 months
        x = -(s - s.shift(2)); return rolling_z(x, 40, 12), "Q"
    if kind == "cpi_yoy_q":
        return rolling_z(s - s.shift(1), 40, 12), "Q"
    if kind == "gdp":
        return rolling_z(s, 40, 12), "Q"
    raise ValueError(kind)


def macro_country(ccy: str, cal) -> tuple[pd.DataFrame, list, pd.Series] | None:
    spec = MACRO_SPECS.get(ccy)
    if not spec:
        return None
    srcs, subs, obs_all = [], {}, []
    for sub, items in spec.items():
        parts = []
        for loader, path, kind, lagk in items:
            try:
                s = (fred_period_end(path, loader[2], LAG[lagk]) if loader.startswith("F:")
                     else load_values(path, "value", LAG[lagk], period=True))
            except Exception:
                continue   # series missing/empty -> that sub-signal is simply unavailable
            if kind in ("unemp", "cpi_yoy") and len(s.s) > 3 and s.s.index.to_series().diff().dt.days.median() > 60:
                kind = kind + "_q"     # OECD gives some countries only quarterly -> quarterly transform
            z, fq = _transform(kind, s.s)
            sc = (MACRO_Z_K * clip(z, 2.5))
            o = pd.DataFrame({"known": s.known, "obs": s.s.index, "score": sc})
            m = asof_daily(o.dropna(subset=["score"]), cal, MACRO_MAX_AGE[fq])
            parts.append(m)
            srcs.append(s.src)
        if parts:
            subs[sub] = pd.concat([p["score"] for p in parts], axis=1).mean(axis=1, skipna=True)
            obs_all.append(pd.concat([p["obs"] for p in parts], axis=1).max(axis=1))
    if not subs:
        return None
    df = pd.DataFrame(subs).reindex(columns=["jobs", "inflation", "growth"])
    n = df.notna().sum(axis=1)
    df["macro"] = df[["jobs", "inflation", "growth"]].mean(axis=1, skipna=True)
    df.loc[n == 0, "macro"] = np.nan
    df["n_sub"] = n
    obs = pd.concat(obs_all, axis=1).min(axis=1)
    return df, srcs, obs


def macro_pair(base: str, quote: str, cal) -> Comp | None:
    """Pair macro = clip(strength(base) - strength(quote)); weight scaled by min(#sub-indices)/3."""
    def get(c):
        return macro_country(c, cal)
    b, q = get(base), get(quote)
    if b is None or q is None:
        return None
    (bdf, bs, bo), (qdf, qs, qo) = b, q
    score = clip(bdf["macro"] - qdf["macro"])
    n = pd.concat([bdf["n_sub"], qdf["n_sub"]], axis=1).min(axis=1)
    wf = n / 3.0
    wf[score.isna()] = np.nan
    inp = pd.concat([bdf.add_suffix(f"_{base}"), qdf.add_suffix(f"_{quote}")], axis=1)
    return Comp(score, inp, pd.concat([bo, qo], axis=1).min(axis=1), bs + qs,
                "own momentum index: z-scores of job, inflation (hawkish=+) and growth momentum; weight scaled by sub-index coverage",
                weight_factor=wf)


def macro_single(ccy: str, cal) -> Comp | None:
    r = macro_country(ccy, cal)
    if r is None:
        return None
    df, srcs, obs = r
    wf = df["n_sub"] / 3.0
    wf[df["macro"].isna()] = np.nan
    return Comp(df["macro"], df, obs, srcs, f"{ccy} macro momentum index (own method)", weight_factor=wf)
