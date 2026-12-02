"""Options open interest by strike (for put/call walls) -- EXPERIMENTAL.
Keyless candidates tested: Cboe delayed-quote JSON (cdn.cboe.com) -> HTTP 403 from this box; Yahoo options
(needs cookie+crumb, unofficial, ToS-restricted). We implement Yahoo for GLD/SPY/QQQ/SLV/USO/IWM/DIA, flagged terms_risk,
as a stop-gap until a licensed feed (see docs/SOURCES.md). Stores raw OI by strike for the nearest expiries."""
import datetime as dt, requests
from .common import get, record, failed, write_record, BROWSER_UA

TICKERS = ["GLD", "SPY", "QQQ", "SLV", "USO", "IWM", "DIA"]
N_EXP = 6


def run():
    res = []
    s = requests.Session()
    s.headers["User-Agent"] = BROWSER_UA
    crumb = None
    try:
        s.get("https://fc.yahoo.com", timeout=20)
        crumb = s.get("https://query1.finance.yahoo.com/v1/test/getcrumb", timeout=20).text
        if not crumb or "<" in crumb or len(crumb) > 40:
            raise RuntimeError(f"bad crumb: {crumb[:60]!r}")
    except Exception as e:  # noqa: BLE001
        for t in TICKERS:
            rec = failed(f"options_{t}", f"{t} options OI by strike", "Yahoo Finance options (unofficial)", "https://finance.yahoo.com/quote/%s/options" % t, e, terms_risk=True)
            write_record(rec, "options"); res.append(rec)
        return res
    for t in TICKERS:
        url = f"https://query2.finance.yahoo.com/v7/finance/options/{t}"
        try:
            j = get(url, params={"crumb": crumb}, session=s).json()["optionChain"]["result"][0]
            exps = j["expirationDates"][:N_EXP]
            spot = j["quote"].get("regularMarketPrice")
            vals = []
            for e in exps:
                jj = get(url, params={"crumb": crumb, "date": e}, session=s).json()["optionChain"]["result"][0]["options"][0]
                strikes = {}
                for side, key in (("calls", "call_oi"), ("puts", "put_oi")):
                    for c in jj.get(side, []):
                        d = strikes.setdefault(c["strike"], {"strike": c["strike"], "call_oi": None, "put_oi": None})
                        d[key] = c.get("openInterest")
                vals.append({"date": dt.datetime.fromtimestamp(e, dt.timezone.utc).strftime("%Y-%m-%d"),
                             "expiry": dt.datetime.fromtimestamp(e, dt.timezone.utc).strftime("%Y-%m-%d"),
                             "strikes": [strikes[k] for k in sorted(strikes)]})
            snap = dt.datetime.fromtimestamp(j["quote"].get("regularMarketTime", 0), dt.timezone.utc).strftime("%Y-%m-%d") if j["quote"].get("regularMarketTime") else None
            rec = record(f"options_{t}", f"{t} option open interest by strike (nearest {N_EXP} expiries)", vals,
                         "Yahoo Finance options (unofficial)", url, source_asof=snap, max_age_days=5, terms_risk=True,
                         extra={"underlying_price": spot, "snapshot_note": "OI is prior-day settled; one snapshot only (no history) -> must be accumulated daily"})
        except Exception as e:  # noqa: BLE001
            rec = failed(f"options_{t}", f"{t} options OI", "Yahoo Finance options (unofficial)", url, e, terms_risk=True)
        write_record(rec, "options"); res.append(rec)
    return res
