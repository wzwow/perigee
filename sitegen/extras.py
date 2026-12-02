"""Extra exports: US economic history (FRED) and the in-sample score-vs-forward-return evidence table.

Publishing policy: economy.json carries open US-government series (FRED) as series. backtest.json carries ONLY aggregate
statistics (bucket means, hit rates, rank correlations) -- never prices -- so no Yahoo data is republished."""
from __future__ import annotations
import json
import numpy as np
import pandas as pd
from scoring.inputs import DATA, load_price
from scoring import assets as A

START_ECON = "2010-01-01"
TRAIN_END = "2023-12-31"      # last day of the tuning window (see docs/SCORING.md section 9)


def J(p):
    return json.loads((DATA / p).read_text())


def _s(sid):
    r = J(f"fred/fred_{sid}.json")
    if not r.get("values"):
        raise ValueError(f"{sid}: no values")
    s = pd.Series({pd.Timestamp(v["date"]): v["value"] for v in r["values"]}).sort_index()
    return s, r


def _meta(r):
    return {"series_id": r["series_id"], "source_name": r["source_name"], "source_url": r["source_url"], "source_asof": r.get("source_asof"),
            "fetched_at": r["fetched_at"], "status": r["status"], "error": r.get("error"), "terms_risk": False}


def _pack(s, freq):
    s = s.dropna()
    s = s[s.index >= START_ECON]
    d = [(x.strftime("%Y-%m-%d") if freq != "M" and freq != "Q" else x.strftime("%Y-%m-%d")) for x in s.index]
    return {"d": d, "v": [round(float(x), 3) for x in s.values]}


# id, tab, title, how (transform), unit, freq, blurb
ECON = [
    ("UNRATE", "labour", "Unemployment rate", "level", "%", "M", "Share of the labour force without a job and looking for one (headline U-3)."),
    ("U6RATE", "labour", "U-6 underemployment", "level", "%", "M", "Broader measure: includes discouraged and involuntary part-time workers."),
    ("PAYEMS", "labour", "Nonfarm payrolls, monthly change", "diff", "thousand jobs", "M", "Jobs added or lost in the month (first difference of the payroll level)."),
    ("CES0500000003", "labour", "Average hourly earnings, y/y", "yoy", "% y/y", "M", "Wage growth for all private employees, computed from the dollar level."),
    ("ICSA", "labour", "Initial jobless claims (4-week average)", "ma4", "claims", "W", "Weekly new unemployment-insurance claims, seasonally adjusted."),
    ("JTSJOL", "labour", "Job openings (JOLTS)", "level", "thousand", "M", "Unfilled positions at the end of the month."),
    ("CIVPART", "labour", "Labour-force participation", "level", "%", "M", "Share of the working-age population in the labour force."),
    ("A191RL1Q225SBEA", "growth", "Real GDP growth, q/q annualised", "level", "% SAAR", "Q", "Quarterly growth of real output at an annual rate (BEA)."),
    ("GDPC1", "growth", "Real GDP, y/y", "yoy", "% y/y", "Q", "Growth of real output versus the same quarter a year earlier."),
    ("INDPRO", "growth", "Industrial production, y/y", "yoy", "% y/y", "M", "Output of factories, mines and utilities (Fed G.17)."),
    ("RSAFS", "growth", "Retail sales, y/y", "yoy", "% y/y", "M", "Advance estimate of retail and food-services sales, nominal."),
    ("CPIAUCSL", "inflation", "CPI, all items, y/y", "yoy", "% y/y", "M", "Consumer prices versus a year earlier (BLS), computed from the index."),
    ("CPILFESL", "inflation", "Core CPI, y/y", "yoy", "% y/y", "M", "CPI excluding food and energy."),
    ("PCEPI", "inflation", "PCE price index, y/y", "yoy", "% y/y", "M", "The Fed's preferred gauge, headline."),
    ("PCEPILFE", "inflation", "Core PCE, y/y", "yoy", "% y/y", "M", "PCE excluding food and energy."),
    ("PPIFIS", "inflation", "PPI final demand, y/y", "yoy", "% y/y", "M", "Producer prices for goods, services and construction sold for final demand."),
    ("T10YIE", "inflation", "10Y breakeven inflation", "level", "%", "D", "Market-implied inflation over ten years (nominal minus TIPS yield)."),
]


def _transform(s, how):
    if how == "level":
        return s
    if how == "diff":
        return s.diff()
    if how == "yoy":
        return (s / s.shift(12) * 100 - 100) if len(s) and s.index.to_series().diff().dt.days.median() < 45 else (s / s.shift(4) * 100 - 100)
    if how == "ma4":
        return s.rolling(4).mean()
    raise ValueError(how)


def export_economy():
    out = {"series": {}, "missing": []}
    for sid, tab, title, how, unit, freq, blurb in ECON:
        try:
            s, r = _s(sid)
            t = _transform(s, how).dropna()
            if freq == "D":
                t = t[t.groupby(t.index.to_period("W")).cumcount(ascending=False) == 0]   # last observation of each week, keeping its own date
            if len(t) < 5:
                raise ValueError("too few observations")
            last = t.iloc[-1]
            prev = t.iloc[-2]
            p = _pack(t, freq)
            out["series"][sid] = {"tab": tab, "title": title, "unit": unit, "freq": freq, "blurb": blurb, "how": how, "meta": _meta(r),
                                  "latest": round(float(last), 3), "prev": round(float(prev), 3), "latest_date": t.index[-1].strftime("%Y-%m-%d"),
                                  "pct10y": round(float(100 * (t.iloc[-120 if freq == 'M' else -520:] <= last).mean()), 0), **p}
        except Exception as e:  # noqa: BLE001
            print(f"  [export] economy {sid}: unavailable ({type(e).__name__}: {e})")
            out["missing"].append({"id": sid, "title": title, "tab": tab, "reason": f"{type(e).__name__}: {e}"})
    if not out["series"]:
        raise ValueError("no economy series")
    return out


# ---------------------------------------------------------------- evidence (in-sample)
PRICE_FILE = {**{k: f"price_{k}" for k in A.MAJORS}, "XAUUSD": "price_GOLD_FUT", "XAGUSD": "price_SILVER_FUT", "WTI": "price_WTI_FUT",
              "SPX": "price_SPX", "NDX": "price_NDX", "DJI": "price_DJI"}
BUCKETS = [("Strong bearish", -99, -5), ("Bearish", -5, -2), ("Neutral", -2, 2), ("Bullish", 2, 5), ("Strong bullish", 5, 99)]
HORIZONS = (5, 21)


def _spearman(a, b):
    return a.rank().corr(b.rank())


def export_backtest():
    h = J("score_history.json")
    dates = pd.to_datetime(h["dates"])
    rows = []
    per = {}
    for k, pf in PRICE_FILE.items():
        if k not in h["assets"]:
            continue
        try:
            px = load_price(f"prices/{pf}.json").s
        except Exception as e:  # noqa: BLE001
            print(f"  [export] evidence {k}: no price ({e})")
            continue
        sc = pd.Series(h["assets"][k]["total"], index=dates, dtype="float64")
        df = pd.DataFrame({"score": sc})
        df["px"] = px.reindex(df.index).ffill(limit=3)
        for hz in HORIZONS:
            df[f"r{hz}"] = (df["px"].shift(-hz) / df["px"] - 1) * 100
        df = df.dropna(subset=["score", "px"])
        df["asset"] = k
        rows.append(df)
        d = df.dropna(subset=["r21"])
        if len(d) > 250:
            di, do = d[d.index <= pd.Timestamp(TRAIN_END)], d[d.index > pd.Timestamp(TRAIN_END)]
            per[k] = {"n": int(len(d)),
                      "rank_corr_21d_in_sample": round(float(_spearman(di["score"], di["r21"])), 3) if len(di) > 100 else None,
                      "rank_corr_21d_oos": round(float(_spearman(do["score"], do["r21"])), 3) if len(do) > 100 else None, "rank_corr_21d": round(float(_spearman(d["score"], d["r21"])), 3),
                      "mean_ret_bull_21d": round(float(d.loc[d.score >= 2, "r21"].mean()), 3) if (d.score >= 2).any() else None,
                      "mean_ret_bear_21d": round(float(d.loc[d.score <= -2, "r21"].mean()), 3) if (d.score <= -2).any() else None,
                      "n_bull": int((d.score >= 2).sum()), "n_bear": int((d.score <= -2).sum()), "from": d.index[0].strftime("%Y-%m-%d"), "to": d.index[-1].strftime("%Y-%m-%d")}
    if not rows:
        raise ValueError("no price history available")
    al = pd.concat(rows)

    def bucket_table(frame):
        out = []
        for name, lo, hi in BUCKETS:
            b = frame[(frame.score >= lo) & (frame.score < hi)]
            row = {"bucket": name, "lo": lo if lo > -99 else None, "hi": hi if hi < 99 else None, "days": int(len(b))}
            for hz in HORIZONS:
                r = b[f"r{hz}"].dropna()
                n_eff = max(1, len(r) // hz)
                sd = float(r.std()) if len(r) > 2 else float("nan")
                row[f"h{hz}"] = {"n": int(len(r)), "mean": round(float(r.mean()), 3) if len(r) else None, "median": round(float(r.median()), 3) if len(r) else None,
                                 "se": round(sd / np.sqrt(n_eff), 3) if len(r) > 2 else None,
                                 "up_share": round(float((r > 0).mean() * 100), 1) if len(r) else None}
            out.append(row)
        return out
    cut = pd.Timestamp(TRAIN_END)
    buckets = bucket_table(al)
    buckets_is, buckets_oos = bucket_table(al[al.index <= cut]), bucket_table(al[al.index > cut])
    corr_is = _spearman(al[al.index <= cut].dropna(subset=["r21"])["score"], al[al.index <= cut].dropna(subset=["r21"])["r21"])
    corr_oos = _spearman(al[al.index > cut].dropna(subset=["r21"])["score"], al[al.index > cut].dropna(subset=["r21"])["r21"])
    d21 = al.dropna(subset=["r21"])
    return {"kind": "in-sample and held-out, reconstructed history", "horizons": list(HORIZONS), "buckets": buckets, "buckets_in_sample": buckets_is, "buckets_oos": buckets_oos,
            "split": str(pd.Timestamp(TRAIN_END).date()), "pooled_rank_corr_21d_in_sample": round(float(corr_is), 3), "pooled_rank_corr_21d_oos": round(float(corr_oos), 3), "per_asset": per,
            "pooled_rank_corr_21d": round(float(_spearman(d21["score"], d21["r21"])), 3),
            "assets": sorted(per), "from": al.index.min().strftime("%Y-%m-%d"), "to": al.index.max().strftime("%Y-%m-%d"),
            "note": ("Weights for energy and indices were tuned on 2018-2023 only, so 2024 onward is out of sample for them; FX, gold, silver and the 10Y use the original hand-set weights. Average forward price change after days when the score sat in each bucket, pooled over the assets listed. "
                     "Horizons are trading days (5 ≈ 1 week, 21 ≈ 1 month). Windows overlap, so the standard error is computed with n ÷ horizon effective observations "
                     "and is still optimistic. The score history is a reconstruction run with today’s rules over past data, so this is an in-sample description, "
                     "not a forecast or a trading result: no costs, no sizing, no out-of-sample test. Prices are used here only to compute these aggregates and are not published.")}


def export_tuning():
    """research/tuning_results.json is a committed artefact of `python -m research.tune_weights` (aggregates only: weights, rank IC,
    hit rates, bucket means; no prices). It is copied to the site unchanged."""
    from pathlib import Path
    p = Path(__file__).resolve().parent.parent / "research" / "tuning_results.json"
    r = json.loads(p.read_text())
    if "groups" not in r:
        raise ValueError("tuning_results.json malformed")
    return r


# ------------------------------------------------------------ economic calendar
import re as _re

# Events that move gold (US). (label, regex on event name). First match wins.
GOLD_RULES = [
    ("CPI", _re.compile(r"\bCPI\b", _re.I)),
    ("PCE", _re.compile(r"\bPCE\b", _re.I)),
    ("Jobs report (NFP)", _re.compile(r"^(Nonfarm Payrolls|Private Nonfarm Payrolls|Unemployment Rate|Average Hourly Earnings m/m)$", _re.I)),
    ("FOMC", _re.compile(r"\bFOMC\b|^Fed Interest Rate Decision$", _re.I)),
    ("Fed speaker", _re.compile(r"^Fed (Chair|Governor|Vice Chair|President|Vice Chair for Supervision|Chairman)\b.*\b(Speech|Speaks|Testifies|Testimony|Remarks)\b", _re.I)),
    ("US GDP", _re.compile(r"^GDP (q/q|Annualized|Price Index)|^GDP q/q", _re.I)),
]
RANK = {"high": 3, "medium": 2, "low": 1, "none": 0}


def gold_tag(ev):
    """Label for US events that matter for gold, else None. Rule-based on the provider's own event name; nothing inferred."""
    if ev.get("countryCode") != "US":
        return None
    n = ev.get("name") or ""
    if _re.search(r"Auction|Core CPI n\.s\.a|Expectations|Sentiment", n, _re.I) and not _re.search(r"\bCPI\b|\bPCE\b", n):
        return None
    for label, rx in GOLD_RULES:
        if rx.search(n):
            return label
    return None


def export_calendar():
    r = J("calendar/calendar_biquote.json")
    evs = []
    for e in r.get("values", []):
        d = {k: e.get(k) for k in ("time", "timeMode", "period", "countryCode", "currency", "name", "importance", "type", "sector",
                                   "unit", "multiplier", "digits", "actual", "forecast", "previous", "revisedPrevious")}
        g = gold_tag(e)
        if g:
            d["gold"] = g
        evs.append(d)
    return {
        "meta": {"series_id": r["series_id"], "source_name": r["source_name"], "source_url": r["source_url"], "terms_url": r.get("terms_url"),
                 "source_asof": r.get("source_asof"), "fetched_at": r["fetched_at"], "status": r["status"], "error": r.get("error"),
                 "terms_risk": False, "credit": "Calendar data by biquote.io"},
        "window_from": r.get("window_from"), "window_to": r.get("window_to"), "truncated": r.get("truncated", False),
        "currencies": ["USD", "EUR", "GBP", "JPY", "CAD", "AUD", "NZD", "CHF"],
        "forecast_notice": "Forecasts are unverified: the provider doesn't state where they come from.",
        "events": evs,
    }
