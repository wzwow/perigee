"""FRED via keyless fredgraph.csv (works, but slow/flaky from some networks -> retries).
If env FRED_API_KEY is set, uses the official JSON API instead (more reliable; adds last_updated)."""
import csv, io, os, time
from .common import get, record, failed, write_record

CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv"
API_URL = "https://api.stlouisfed.org/fred/series/observations"
SINCE = "2000-01-01"

# id: (name, max_age_days before 'delayed')
SERIES = {
    # --- US macro
    "CPIAUCSL": ("US CPI all items (index, SA)", 70), "CPILFESL": ("US core CPI (index, SA)", 70),
    "UNRATE": ("US unemployment rate %", 70), "PAYEMS": ("US nonfarm payrolls (thousands)", 70),
    "GDPC1": ("US real GDP (bn chained 2017$, SAAR)", 140), "A191RL1Q225SBEA": ("US real GDP growth q/q SAAR %", 140),
    "PCEPILFE": ("US core PCE price index", 70),
    "PCEPI": ("US PCE price index", 70), "PPIFIS": ("US PPI final demand (index)", 70),
    "CES0500000003": ("US average hourly earnings, all private (USD)", 70), "U6RATE": ("US U-6 underemployment rate %", 70),
    "CIVPART": ("US labour force participation rate %", 70), "ICSA": ("US initial jobless claims (weekly, SA)", 14),
    "JTSJOL": ("US JOLTS job openings (thousands)", 75), "RSAFS": ("US advance retail sales (USD mn, SA)", 70),
    "INDPRO": ("US industrial production index", 70),
    # --- yields / spreads / real yields / dollar / risk
    "DGS2": ("US 2Y Treasury yield %", 7), "DGS10": ("US 10Y Treasury yield %", 7),
    "DFII10": ("US 10Y TIPS real yield % (gold driver)", 7), "T10YIE": ("US 10Y breakeven inflation %", 7),
    "T10Y2Y": ("US 10Y-2Y spread (pp)", 7), "T10Y3M": ("US 10Y-3M spread (pp)", 7),
    "DTWEXBGS": ("Nominal broad USD index (Fed; NOT ICE DXY)", 10), "VIXCLS": ("VIX close", 7),
    "BAMLH0A0HYM2": ("ICE BofA US High Yield OAS %", 7), "BAMLC0A0CM": ("ICE BofA US Corporate OAS %", 7),
    "BAMLC0A4CBBB": ("ICE BofA BBB OAS %", 7),
    "DFEDTARU": ("Fed funds target upper bound %", 10), "DFEDTARL": ("Fed funds target lower bound %", 10),
    # --- price fallbacks (official H.10 FX noon rates, S&P Dow Jones/Nasdaq via FRED, EIA WTI) if Yahoo is throttled
    "DEXUSEU": ("USD per EUR (H.10 noon NY)", 12), "DEXUSUK": ("USD per GBP (H.10)", 12), "DEXJPUS": ("JPY per USD (H.10)", 12),
    "DEXSZUS": ("CHF per USD (H.10)", 12), "DEXCAUS": ("CAD per USD (H.10)", 12), "DEXUSAL": ("USD per AUD (H.10)", 12),
    "DEXUSNZ": ("USD per NZD (H.10)", 12), "SP500": ("S&P 500 close (FRED, ~10y only)", 8), "NASDAQ100": ("Nasdaq-100 close (FRED, ~10y only)", 8),
    "DJIA": ("Dow Jones Industrial Average close (FRED, ~10y only)", 8), "DCOILWTICO": ("WTI spot, Cushing (EIA via FRED)", 10),
    # --- G7 heatmap inputs (OECD MEI mirrors on FRED; may lag or be discontinued -> status tells)
    **{f"LRHUTTTT{c}M156S": (f"{n} unemployment rate % (harmonised)", 120) for c, n in
       [("US", "US"), ("GB", "UK"), ("JP", "Japan"), ("DE", "Germany"), ("FR", "France"), ("IT", "Italy"), ("CA", "Canada")]},
    **{f"IRLTLT01{c}M156N": (f"{n} 10Y government bond yield % (monthly)", 120) for c, n in
       [("US", "US"), ("GB", "UK"), ("JP", "Japan"), ("DE", "Germany"), ("FR", "France"), ("IT", "Italy"), ("CA", "Canada"), ("AU", "Australia")]},
}


def _fetch_csv(sid):
    r = get(CSV_URL, params={"id": sid, "cosd": SINCE}, retries=2, timeout=30)
    rows = list(csv.reader(io.StringIO(r.text)))
    out = []
    for row in rows[1:]:
        if len(row) == 2 and row[1] not in ("", "."):
            out.append({"date": row[0], "value": float(row[1])})
    return out, None


def _fetch_api(sid, key):
    r = get(API_URL, params={"series_id": sid, "api_key": key, "file_type": "json", "observation_start": SINCE}, retries=3)
    out = [{"date": o["date"], "value": float(o["value"])} for o in r.json()["observations"] if o["value"] != "."]
    meta = get("https://api.stlouisfed.org/fred/series", params={"series_id": sid, "api_key": key, "file_type": "json"}).json()["seriess"][0]
    return out, meta.get("last_updated")


def run():
    key = os.environ.get("FRED_API_KEY")
    res = []
    strikes = 0   # consecutive failures: if FRED is unreachable from this network, stop early instead of stalling the whole run
    for sid, (name, age) in SERIES.items():
        url = f"https://fred.stlouisfed.org/series/{sid}"
        if strikes >= 3:
            rec = failed(f"fred_{sid}", name, "FRED (St. Louis Fed)", url, RuntimeError("skipped: 3 consecutive FRED failures (unreachable/throttled from this network); last good file kept if any"), extra={"fred_id": sid})
            write_record(rec, "fred"); res.append(rec)
            continue
        try:
            vals, upd = _fetch_api(sid, key) if key else _fetch_csv(sid)
            strikes = 0
            rec = record(f"fred_{sid}", name, vals, "FRED (St. Louis Fed)", url,
                         source_asof=vals[-1]["date"] if vals else None, max_age_days=age,
                         extra={"fred_id": sid, "fred_last_updated": upd, "via": "api" if key else "fredgraph.csv"},
                         notes="Underlying owner may differ (BLS/BEA/OECD/ICE); check series page for copyright.")
        except Exception as e:  # noqa: BLE001
            strikes += 1
            rec = failed(f"fred_{sid}", name, "FRED (St. Louis Fed)", url, e, extra={"fred_id": sid})
        write_record(rec, "fred"); res.append(rec)
        time.sleep(0.4)
    return res
