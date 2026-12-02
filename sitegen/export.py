"""python -m sitegen.export  ->  site/data/*.json

Publishing policy (what the static site is allowed to contain):
  * derived scores / history ...................... published (price levels stripped from inputs)
  * CFTC COT, BIS rates, Eurostat, ONS, GPR, FRED US-gov/OECD series ... published as series (open licences / public data)
  * ICE BofA credit spreads (FRED) ................ latest value + percentile only (licence)
  * Cboe put/call, VIX (Cboe) ..................... latest values + derived percentile history only; VIX chart uses FRED VIXCLS
  * Yahoo prices & options ........................ NEVER raw: only derived metrics (distance from moving averages, option 'walls' = top-OI strikes)
  * Economic calendar (biquote.io) ................ rolling two-week window only (this + next Singapore week), no archive; terms forbid redistributing the raw feed
  * AAII, anything in data/restricted ............. NOT published (not even derived history)
"""
from __future__ import annotations
import json, math, datetime as dt, subprocess
from pathlib import Path
import numpy as np
import pandas as pd
from scoring import METHOD_VERSION
from scoring import components as C
from scoring.inputs import DATA, load_values, fred_period_end, LAG
from scoring.util import rolling_pct

OUT = Path(__file__).resolve().parent.parent / "site" / "data"
START = "2018-01-01"
PRODUCT = "Perigee"


def J(p):
    return json.loads((DATA / p).read_text())


def clean(o):
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if (math.isnan(o) or math.isinf(o)) else round(float(o), 4)
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, pd.Timestamp):
        return o.strftime("%Y-%m-%d")
    return o


def write(name, obj, compact=True):
    OUT.mkdir(parents=True, exist_ok=True)
    s = json.dumps(clean(obj), separators=(",", ":") if compact else None, ensure_ascii=False, allow_nan=False)
    (OUT / name).write_text(s)
    return len(s)


def safe(fn, *a, default=None, what=""):
    """Run one export block; on any failure return default and say so (the site then shows the block as unavailable)."""
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001
        print(f"  [export] {what or getattr(fn, '__name__', 'block')}: unavailable ({type(e).__name__}: {e})")
        return default


def meta_of(r, **kw):
    d = {"series_id": r["series_id"], "source_name": r["source_name"], "source_url": r["source_url"], "source_asof": r.get("source_asof"),
         "fetched_at": r["fetched_at"], "status": r["status"], "error": r.get("error"), "terms_risk": r.get("terms_risk", False)}
    d.update(kw)
    return d


def weekly(rows, col="value", start=START):
    s = pd.Series({pd.Timestamp(r["date"]): r[col] for r in rows if r.get(col) is not None}).sort_index()
    s = s[s.index >= start]
    return s.resample("W-FRI").last().dropna()


def monthly(s):
    return s.resample("ME").last().dropna()


def arr(s):
    return {"d": [d.strftime("%Y-%m-%d") for d in s.index], "v": [None if pd.isna(x) else round(float(x), 4) for x in s.values]}


# ------------------------------------------------------------ scores
DISPLAY = {"XAUUSD": "Gold", "XAGUSD": "Silver", "WTI": "WTI crude", "SPX": "S&P 500", "NDX": "Nasdaq-100", "DJI": "Dow Jones", "US10Y": "US 10Y yield"}
STRIP = {"close", "sma50", "sma200"}


def sanitise_scores():
    sc = J("scores.json")
    for a in sc["assets"].values():
        for c in a["components"].values():
            inp = c["inputs"]
            if "close" in inp and inp.get("sma50") and inp.get("sma200") and inp["close"]:
                inp["vs_sma50_pct"] = round((inp["close"] / inp["sma50"] - 1) * 100, 2)
                inp["vs_sma200_pct"] = round((inp["close"] / inp["sma200"] - 1) * 100, 2)
            for k in list(inp):
                if k in STRIP or k.startswith("aaii"):
                    inp.pop(k, None)
                    if k.startswith("aaii"):
                        c["withheld"] = "AAII survey sub-score (not republished; it is still one equal-weighted input to this component)"
            if c.get("withheld"):
                c["note"] = c["note"].replace("AAII spread (contrarian)", "a weekly investor-survey spread (contrarian; withheld)")
        a["flags"] = [f for f in a["flags"]]
    sc["product"] = PRODUCT
    for k, a in sc["assets"].items():
        a["display"] = DISPLAY.get(k, a["name"])
        a["long_name"] = a["name"]
    return sc


# ------------------------------------------------------------ COT
COT_KEYS = ["EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD", "USD_INDEX", "GOLD", "SILVER", "WTI", "SP500", "NASDAQ100", "DOW", "UST10Y"]


def export_cot():
    out = {}
    for k in COT_KEYS:
        try:
            out[k] = _cot_one(k)
        except Exception as e:  # noqa: BLE001
            print(f"  [export] cot {k}: unavailable ({e})")
    return out


def _cot_one(k):
    if True:
        r = J(f"cot/cot_{k}.json")
        if not r.get("values"):
            raise ValueError(r.get("error") or "no values")
        df = pd.DataFrame(r["values"])
        net = df.set_index(pd.to_datetime(df["date"]))["net_noncomm_pct_oi"]
        pct = rolling_pct(net, 156, 104)
        row = {"meta": meta_of(r, label=r["name"]), "d": [d.strftime("%Y-%m-%d") for d in net.index],
               "net_pct_oi": [round(x, 2) for x in net.values], "pct3y": [None if pd.isna(x) else round(x, 1) for x in pct.values],
               "net": [int(x) for x in df["net_noncomm"]], "oi": [int(x) for x in df["open_interest"]]}
        if "mm_long" in df and df["mm_long"].notna().any():
            row["mm_net"] = [None if pd.isna(a) or pd.isna(b) else int(a - b) for a, b in zip(df["mm_long"], df["mm_short"])]
        return row


# ------------------------------------------------------------ macro
COUNTRIES = [("US", "United States"), ("GB", "United Kingdom"), ("DE", "Germany"), ("FR", "France"), ("IT", "Italy"),
             ("JP", "Japan"), ("CA", "Canada"), ("AU", "Australia"), ("NZ", "New Zealand"), ("CH", "Switzerland"), ("EA", "Euro area")]


def _series(kind, ctry):
    """-> (pd.Series by period-end, record, unit, freq) or None. raw indicator values (not z)."""
    if ctry == "US":
        if kind == "jobs":
            s = fred_period_end("fred/fred_UNRATE.json", "M", 0); return s.s, J("fred/fred_UNRATE.json"), "%", "M"
        if kind == "inflation":
            s = fred_period_end("fred/fred_CPIAUCSL.json", "M", 0); yoy = (s.s / s.s.shift(12) - 1) * 100
            return yoy.dropna(), J("fred/fred_CPIAUCSL.json"), "% y/y (computed from CPI index)", "M"
        s = fred_period_end("fred/fred_A191RL1Q225SBEA.json", "Q", 0); return s.s, J("fred/fred_A191RL1Q225SBEA.json"), "% q/q SAAR", "Q"
    if ctry == "GB":
        f = {"jobs": "ons_unemployment_GB", "inflation": "ons_cpi_yoy_GB", "growth": "ons_gdp_qoq_GB"}[kind]
        s = load_values(f"national/{f}.json", "value", 0, period=True)
        return s.s, J(f"national/{f}.json"), {"jobs": "%", "inflation": "% y/y", "growth": "% q/q"}[kind], "Q" if kind == "growth" else "M"
    if ctry in ("DE", "FR", "IT", "EA"):
        g = "EA21" if ctry == "EA" else ctry
        f = {"jobs": f"eurostat_unemployment_{g}", "inflation": f"eurostat_cpi_yoy_{g}", "growth": f"eurostat_gdp_qoq_{g}"}[kind]
        s = load_values(f"national/{f}.json", "value", 0, period=True)
        return s.s, J(f"national/{f}.json"), {"jobs": "%", "inflation": "% y/y (HICP)", "growth": "% q/q"}[kind], "Q" if kind == "growth" else "M"
    if ctry in ("JP", "CA", "AU", "NZ", "CH"):
        ds = {"jobs": "unemployment", "inflation": "cpi_yoy", "growth": "gdp_qoq"}[kind]
        f = f"oecd_{ds}_{ctry}"
        s = load_values(f"national/{f}.json", "value", 0, period=True)
        fq = "Q" if len(s.s) > 3 and s.s.index.to_series().diff().dt.days.median() > 60 else "M"
        return s.s, J(f"national/{f}.json"), {"jobs": "%", "inflation": "% y/y", "growth": "% q/q"}[kind] + " (OECD)", fq
    return None


def export_macro(cal_end):
    heat = {}
    for code, name in COUNTRIES:
        heat[code] = {"name": name}
        for kind in ("jobs", "inflation", "growth"):
            try:
                res = _series(kind, code)
            except Exception as e:  # noqa: BLE001
                res = None
            if res is not None and (cal_end - res[0].index[-1]).days > 400:
                heat[code][kind] = {"status": "missing", "reason": f"latest observation in the free source is {res[0].index[-1].strftime('%Y-%m')} — too stale to show (not filled)"}
                continue
            if res is None:
                heat[code][kind] = {"status": "missing", "reason": "source unavailable in this build (failed to refresh) — see Method › Data freshness"}
                continue
            s, rec, unit, fq = res
            tk = {"jobs": "unemp", "inflation": "cpi_yoy", "growth": "gdp"}[kind] + ("_q" if fq == "Q" and kind != "growth" else "")
            z, _ = C._transform(tk, s)
            n = 60 if fq == "M" else 20
            s2, z2 = s.iloc[-n:], z.reindex(s.index).iloc[-n:]
            lab = (lambda d: d.strftime("%Y-%m")) if fq == "M" else (lambda d: f"{d.year}-Q{(d.month - 1) // 3 + 1}")
            heat[code][kind] = {"status": "delayed" if rec["status"] == "delayed" else "ok", "unit": unit, "freq": fq,
                                "labels": [lab(d) for d in s2.index], "v": [round(float(x), 3) for x in s2.values],
                                "z": [None if pd.isna(x) else round(float(x), 2) for x in z2.values],
                                "src": meta_of(rec), "asof": lab(s.index[-1])}
    # strength index (monthly sampled)
    cal = pd.bdate_range(START, cal_end)
    strength = {}
    for ccy, name in (("USD", "United States"), ("EUR", "Euro area"), ("GBP", "United Kingdom"), ("JPY", "Japan"), ("CAD", "Canada"),
                      ("AUD", "Australia"), ("NZD", "New Zealand"), ("CHF", "Switzerland")):
        r = safe(C.macro_country, ccy, cal, what=f"strength {ccy}")
        if r is None:
            continue
        df, srcs, obs = r
        m = df.resample("ME").last()
        o = obs.resample("ME").last()
        strength[ccy] = {"name": name, "d": [d.strftime("%Y-%m-%d") for d in m.index],
                         "macro": [None if pd.isna(x) else round(x, 2) for x in m["macro"]],
                         "jobs": [None if pd.isna(x) else round(x, 2) for x in m["jobs"]],
                         "inflation": [None if pd.isna(x) else round(x, 2) for x in m["inflation"]],
                         "growth": [None if pd.isna(x) else round(x, 2) for x in m["growth"]],
                         "n_sub": [int(x) for x in m["n_sub"]],
                         "latest_obs": o.dropna().iloc[-1].strftime("%Y-%m-%d") if o.notna().any() else None,
                         "sources": [s.asdict() for s in srcs]}
    policy = {c: v for c in ("USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD") if (v := safe(_policy_one, c, what=f"policy {c}")) is not None}
    spr_defs = [("T10Y2Y", "10Y − 2Y Treasury spread", "pp"), ("T10Y3M", "10Y − 3M Treasury spread", "pp"),
                ("DFII10", "10Y TIPS real yield", "%"), ("T10YIE", "10Y breakeven inflation", "%"),
                ("DGS2", "2Y Treasury yield", "%"), ("DGS10", "10Y Treasury yield", "%"), ("DTWEXBGS", "Fed broad US dollar index", "index")]
    spreads = {sid: v for sid, l, u in spr_defs if (v := safe(_spread_one, sid, l, u, what=f"spread {sid}")) is not None}
    ice_defs = [("BAMLH0A0HYM2", "US high-yield OAS"), ("BAMLC0A0CM", "US investment-grade OAS"), ("BAMLC0A4CBBB", "BBB OAS")]
    ice = {sid: v for sid, l in ice_defs if (v := safe(_ice_one, sid, l, what=f"credit {sid}")) is not None}
    return {"heat": heat, "strength": strength, "policy": policy, "spreads": spreads, "credit": ice}


def _vals(r):
    if not r.get("values"):
        raise ValueError(r.get("error") or "no values")
    return r["values"]


def _policy_one(ccy):
    r = J(f"policy_rates/policy_{ccy}.json")
    s = pd.Series({pd.Timestamp(v["date"]): v["value"] for v in _vals(r)}).sort_index()
    s = s[s.index >= START]
    a12 = s[:s.index[-1] - pd.Timedelta(days=365)]
    return {"meta": meta_of(r), "latest": float(s.iloc[-1]), "latest_date": s.index[-1].strftime("%Y-%m-%d"),
            "chg_12m": round(float(s.iloc[-1] - a12.iloc[-1]), 3) if len(a12) else None, **arr(monthly(s))}


def _spread_one(sid, label, unit):
    r = J(f"fred/fred_{sid}.json")
    v = _vals(r)
    return {"label": label, "unit": unit, "meta": meta_of(r), "latest": v[-1]["value"], "latest_date": v[-1]["date"], **arr(weekly(v))}


def _ice_one(sid, label):
    r = J(f"fred/fred_{sid}.json")
    s = pd.Series({pd.Timestamp(v["date"]): v["value"] for v in _vals(r)}).sort_index()
    return {"label": label, "unit": "%", "meta": meta_of(r), "latest": float(s.iloc[-1]), "latest_date": s.index[-1].strftime("%Y-%m-%d"),
            "pct_3y": round(float(100 * (s.iloc[-756:] <= s.iloc[-1]).mean()), 1), "history_published": False,
            "note": "ICE Data Indices licence: latest value + percentile only; no history republished."}


# ------------------------------------------------------------ sentiment
def _putcall_one(k, label):
    r = J(f"cboe/cboe_pc_{k}.json")
    s = pd.Series({pd.Timestamp(v["date"]): v["pc_ratio"] for v in _vals(r)}).sort_index()
    m10 = s.rolling(10, min_periods=8).mean()
    pct = rolling_pct(m10, 756, 250)
    ph = pct[pct.index >= START].resample("W-FRI").last().dropna()
    return {"label": label, "meta": meta_of(r), "latest": float(s.iloc[-1]), "latest_date": s.index[-1].strftime("%Y-%m-%d"),
            "mean10": round(float(m10.iloc[-1]), 3), "pct3y": round(float(pct.iloc[-1]), 1), "pct_hist": arr(ph)}  # derived percentile history only


def _vix():
    r = J("fred/fred_VIXCLS.json")
    v = _vals(r)
    return {"meta": meta_of(r), "latest": v[-1]["value"], "latest_date": v[-1]["date"], **arr(weekly(v)), "note": "VIX close (Cboe) as republished by FRED"}


def _gpr():
    g = J("geopolitics/gpr_daily.json")
    s = pd.Series({pd.Timestamp(v["date"]): v["gprd_ma30"] for v in _vals(g)}).sort_index()
    gm = J("geopolitics/gpr_monthly.json")
    return {"meta": meta_of(g), "latest_ma30": float(s.iloc[-1]), "latest_date": s.index[-1].strftime("%Y-%m-%d"),
            "latest_daily": g["values"][-1]["gprd"], "pct3y": round(float(100 * (s.iloc[-1095:] <= s.iloc[-1]).mean()), 1),
            "monthly_latest": gm["values"][-1]["gpr"], "monthly_latest_date": gm["values"][-1]["date"][:7],
            "cite": "Caldara & Iacoviello (2022), Measuring Geopolitical Risk, American Economic Review 112(4).", **arr(s[s.index >= START].resample("W-FRI").last().dropna())}


def _walls(t):
    r = J(f"options/options_{t}.json")
    if not r["values"] or not r.get("underlying_price"):
        return {"meta": meta_of(r), "status": r["status"], "error": r.get("error")}
    spot = r["underlying_price"]
    agg = {}
    for e in r["values"]:
        for st in e["strikes"]:
            a = agg.setdefault(st["strike"], [0, 0])
            a[0] += st["call_oi"] or 0
            a[1] += st["put_oi"] or 0

    def walls(strikes):
        lo, hi = spot * 0.85, spot * 1.15
        ks = [(k, v) for k, v in strikes.items() if lo <= k <= hi]
        calls = sorted(ks, key=lambda kv: -kv[1][0])[:5]
        puts = sorted(ks, key=lambda kv: -kv[1][1])[:5]
        f = lambda k: round((k / spot - 1) * 100, 2)
        return {"call_walls": [{"strike": k, "oi": v[0], "dist_pct": f(k)} for k, v in calls],
                "put_walls": [{"strike": k, "oi": v[1], "dist_pct": f(k)} for k, v in puts],
                "call_oi": sum(v[0] for v in strikes.values()), "put_oi": sum(v[1] for v in strikes.values())}
    near = {st["strike"]: [st["call_oi"] or 0, st["put_oi"] or 0] for st in r["values"][0]["strikes"]}
    return {"meta": meta_of(r), "snapshot_date": r["source_asof"], "expiries": [e["expiry"] for e in r["values"]],
            "nearest_expiry": r["values"][0]["expiry"], "nearest": walls(near), "all_expiries": walls(agg),
            "note": "Snapshot of prior-day open interest (Yahoo, unofficial). Only top strikes shown; full chain not republished. Distances are vs the underlying at snapshot time."}


def export_sentiment():
    pcs = [("total", "Total"), ("equity", "Equity"), ("index", "Index"), ("spx", "SPX + SPXW"), ("vix", "VIX options")]
    out = {"putcall": {k: v for k, l in pcs if (v := safe(_putcall_one, k, l, what=f"put/call {k}")) is not None},
           "vix": safe(_vix, what="vix"), "gpr": safe(_gpr, what="gpr"), "walls": {}}
    for t in ("GLD", "SPY", "QQQ", "SLV", "USO", "IWM", "DIA"):
        w = safe(_walls, t, what=f"walls {t}")
        out["walls"][t] = w if w is not None else {"status": "missing", "error": "options file unavailable"}
    return out


def export_manifest():
    man = J("_manifest.json")
    return [{k: m[k] for k in ("series_id", "status", "source_asof", "fetched_at", "source_name", "source_url", "terms_risk")} for m in man]


SOURCES = [
    {"name": "CFTC Commitments of Traders", "url": "https://publicreporting.cftc.gov/", "cadence": "Weekly (Tue data, Fri release)", "key": "No", "use": "COT component and charts", "publish": "Published as series (US public data)"},
    {"name": "BIS central bank policy rates", "url": "https://stats.bis.org/", "cadence": "Daily series", "key": "No", "use": "Rates / carry", "publish": "Published as series (free with attribution)"},
    {"name": "FRED (St. Louis Fed)", "url": "https://fred.stlouisfed.org/", "cadence": "Daily to quarterly", "key": "No (free key optional)", "use": "Yields, spreads, real yield, US macro, VIX", "publish": "Published, except ICE credit spreads (latest + percentile only)"},
    {"name": "OECD SDMX API", "url": "https://sdmx.oecd.org/", "cadence": "Monthly / quarterly", "key": "No", "use": "JP, CA, AU, NZ, CH jobs, inflation, growth", "publish": "Published (OECD terms: free reuse with attribution)"},
    {"name": "Eurostat", "url": "https://ec.europa.eu/eurostat", "cadence": "Monthly / quarterly", "key": "No", "use": "Euro area, DE/FR/IT macro", "publish": "Published (CC BY 4.0)"},
    {"name": "UK Office for National Statistics", "url": "https://www.ons.gov.uk/", "cadence": "Monthly / quarterly", "key": "No", "use": "UK macro", "publish": "Published (OGL v3)"},
    {"name": "biquote.io economic calendar", "url": "https://biquote.io/calendar/", "cadence": "Each build (weekdays ~4x/day)", "key": "No", "use": "Calendar view, gold event list", "publish": "Rolling two-week window only; terms: https://biquote.io/terms. Forecasts are unverified (provider does not state their origin)"},
    {"name": "Caldara-Iacoviello Geopolitical Risk index", "url": "https://www.matteoiacoviello.com/gpr.htm", "cadence": "Daily / monthly", "key": "No", "use": "Gold sentiment, GPR chart", "publish": "Published with citation"},
    {"name": "Cboe put/call ratios & market statistics", "url": "https://www.cboe.com/us/options/market_statistics/daily/", "cadence": "Daily", "key": "No", "use": "Index sentiment", "publish": "Derived percentiles + latest values only"},
    {"name": "Yahoo Finance (unofficial chart/options endpoints)", "url": "https://finance.yahoo.com/", "cadence": "Daily", "key": "No (unofficial)", "use": "Trend scores; option walls", "publish": "Derived only (no raw prices; walls = top strikes)"},
    {"name": "AAII Investor Sentiment Survey", "url": "https://www.aaii.com/sentimentsurvey", "cadence": "Weekly", "key": "No (members' data)", "use": "One input inside index sentiment score", "publish": "Not published (raw or history)"},
    {"name": "Myfxbook / IG / Dukascopy retail sentiment", "url": "https://www.myfxbook.com/community/outlook", "cadence": "n/a", "key": "Login / API key needed", "use": "Not wired yet", "publish": "Not available"},
]


def main():
    sc = sanitise_scores()
    end = pd.Timestamp(sc["as_of"])
    sizes = {}
    sizes["scores"] = write("scores.json", sc, compact=False)
    h = J("score_history.json")
    h["note"] = h["note"].replace("see docs/SCORING.md", "see the Method page")
    h["names"] = {k: v["display"] for k, v in sc["assets"].items()}
    sizes["history"] = write("score_history.json", h)
    sizes["cot"] = write("cot.json", export_cot())
    sizes["macro"] = write("macro.json", export_macro(end))
    sizes["sentiment"] = write("sentiment.json", export_sentiment())
    from . import extras
    sizes["economy"] = write("economy.json", safe(extras.export_economy, default={"series": {}, "missing": [], "unavailable": True}, what="economy"))
    sizes["calendar"] = write("calendar.json", safe(extras.export_calendar, default={"events": [], "unavailable": True, "currencies": [], "forecast_notice": "Forecasts are unverified: the provider doesn't state where they come from.", "meta": {"status": "missing", "error": "calendar source unavailable", "source_url": "https://biquote.io/calendar/", "credit": "Calendar data by biquote.io", "source_name": "biquote.io economic calendar"}}, what="calendar"))
    sizes["tuning"] = write("tuning.json", safe(extras.export_tuning, default={"unavailable": True}, what="tuning"))
    sizes["backtest"] = write("backtest.json", safe(extras.export_backtest, default={"unavailable": True}, what="evidence"))
    sizes["manifest"] = write("manifest.json", export_manifest())
    sizes["sources"] = write("sources.json", SOURCES)
    try:
        sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True, text=True, cwd=OUT.parent.parent).stdout.strip()
    except Exception:  # noqa: BLE001
        sha = ""
    write("meta.json", {"product": PRODUCT, "built_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "scores_as_of": sc["as_of"],
                        "method_version": METHOD_VERSION, "git": sha,
                        "asset_cot": {"XAUUSD": ["GOLD"], "XAGUSD": ["SILVER"], "WTI": ["WTI"], "SPX": ["SP500"], "NDX": ["NASDAQ100"], "DJI": ["DOW"], "US10Y": ["UST10Y"]},
                        "asset_walls": {"XAUUSD": "GLD", "XAGUSD": "SLV", "WTI": "USO", "SPX": "SPY", "NDX": "QQQ", "DJI": "DIA"}}, compact=False)
    print({k: f"{v/1024:.0f} KB" for k, v in sizes.items()})


if __name__ == "__main__":
    main()
