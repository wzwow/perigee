"""Daily OHLC prices for trend scores via Yahoo Finance's unofficial chart endpoint (keyless).
RELIABILITY/TERMS: undocumented API, Yahoo ToS limit use to personal/non-commercial; can break or rate-limit
without notice -> flagged terms_risk. Stooq now serves a JS bot-challenge (not scriptable). Alternatives in docs/SOURCES.md."""
import datetime as dt, time, requests
from .common import get, record, failed, write_record, BROWSER_UA

SYMS = {
    "EURUSD": ("EURUSD=X", "EUR/USD"), "GBPUSD": ("GBPUSD=X", "GBP/USD"), "USDJPY": ("USDJPY=X", "USD/JPY"),
    "USDCHF": ("USDCHF=X", "USD/CHF"), "USDCAD": ("USDCAD=X", "USD/CAD"), "AUDUSD": ("AUDUSD=X", "AUD/USD"),
    "NZDUSD": ("NZDUSD=X", "NZD/USD"), "DXY": ("DX-Y.NYB", "ICE US Dollar Index (DXY)"),
    "GOLD_FUT": ("GC=F", "Gold futures (COMEX front month; continuous, roll gaps)"),
    "SILVER_FUT": ("SI=F", "Silver futures (COMEX front month)"), "WTI_FUT": ("CL=F", "WTI crude futures (NYMEX front month)"),
    "SPX": ("^GSPC", "S&P 500 index"), "NDX": ("^NDX", "Nasdaq-100 index"), "DJI": ("^DJI", "Dow Jones Industrial Average"),
    "US10Y_YLD": ("^TNX", "US 10Y yield % (CBOE ^TNX; Yahoo now quotes in % directly - verify scale before use)"),
    "GLD": ("GLD", "SPDR Gold Shares ETF"), "SPY": ("SPY", "SPDR S&P 500 ETF"), "QQQ": ("QQQ", "Invesco QQQ ETF"),
}


def run():
    res = []
    sess = requests.Session()
    sess.headers['User-Agent'] = BROWSER_UA
    for key, (sym, name) in SYMS.items():
        sid = f"price_{key}"
        url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}"
        try:
            j = get(url, params={"range": "10y", "interval": "1d"}, session=sess, retries=2).json()
            res0 = j["chart"]["result"][0]
            ts, q = res0["timestamp"], res0["indicators"]["quote"][0]
            vals = []
            for i, t in enumerate(ts):
                c = q["close"][i]
                if c is None:
                    continue  # no interpolation: skip missing bars
                vals.append({"date": dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d"),
                             "open": q["open"][i], "high": q["high"][i], "low": q["low"][i], "close": c, "volume": q["volume"][i]})
            meta = res0.get("meta", {})
            asof = vals[-1]["date"] if vals else None
            rec = record(sid, name, vals, "Yahoo Finance chart API (unofficial)", url, source_asof=asof, max_age_days=5, terms_risk=True,
                         extra={"yahoo_symbol": sym, "regular_market_time_utc": dt.datetime.fromtimestamp(meta["regularMarketTime"], dt.timezone.utc).isoformat() if meta.get("regularMarketTime") else None,
                                "currency": meta.get("currency")},
                         notes="Unofficial endpoint; personal use only; last bar may be intraday-partial.")
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, name, "Yahoo Finance chart API (unofficial)", url, e, terms_risk=True, extra={"yahoo_symbol": sym})
        write_record(rec, "prices"); res.append(rec)
        time.sleep(2.5)
    return res
