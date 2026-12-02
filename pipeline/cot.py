"""CFTC Commitments of Traders via the CFTC Public Reporting (Socrata) API. Keyless.
Datasets: Legacy futures-only (6dca-aqww), TFF futures-only (gpe5-46if),
Disaggregated futures-only (72hh-3qpy).  Report date = Tuesday positions, released Friday.
"""
from .common import get, record, failed, write_record

BASE = "https://publicreporting.cftc.gov/resource"
SINCE = "2010-01-01T00:00:00.000"

# key -> (CFTC contract market code, label, dataset family for extra detail)
MARKETS = {
    "EUR": ("099741", "Euro FX (CME)", "tff"),
    "GBP": ("096742", "British Pound (CME)", "tff"),
    "JPY": ("097741", "Japanese Yen (CME)", "tff"),
    "CHF": ("092741", "Swiss Franc (CME)", "tff"),
    "CAD": ("090741", "Canadian Dollar (CME)", "tff"),
    "AUD": ("232741", "Australian Dollar (CME)", "tff"),
    "NZD": ("112741", "NZ Dollar (CME)", "tff"),
    "USD_INDEX": ("098662", "USD Index (ICE US)", "tff"),
    "GOLD": ("088691", "Gold (COMEX)", "disagg"),
    "SILVER": ("084691", "Silver (COMEX)", "disagg"),
    "WTI": ("067651", "WTI-Physical (NYMEX)", "disagg"),
    "SP500": ("13874A", "E-mini S&P 500 (CME)", "tff"),
    "NASDAQ100": ("209742", "Nasdaq Mini / E-mini Nasdaq-100 (CME)", "tff"),
    "DOW": ("124603", "DJIA x $5 (CBOT)", "tff"),
    "UST10Y": ("043602", "UST 10Y Note (CBOT)", "tff"),
}
DATASETS = {"legacy": "6dca-aqww", "tff": "gpe5-46if", "disagg": "72hh-3qpy"}
LEG_F = {"open_interest": "open_interest_all", "noncomm_long": "noncomm_positions_long_all",
         "noncomm_short": "noncomm_positions_short_all", "comm_long": "comm_positions_long_all",
         "comm_short": "comm_positions_short_all", "nonrept_long": "nonrept_positions_long_all",
         "nonrept_short": "nonrept_positions_short_all"}
EXTRA_F = {
    "tff": {"lev_long": "lev_money_positions_long", "lev_short": "lev_money_positions_short",
            "assetmgr_long": "asset_mgr_positions_long", "assetmgr_short": "asset_mgr_positions_short"},
    "disagg": {"mm_long": "m_money_positions_long_all", "mm_short": "m_money_positions_short_all",
               "prod_long": "prod_merc_positions_long", "prod_short": "prod_merc_positions_short"},
}


def _rows(ds, code):
    r = get(f"{BASE}/{DATASETS[ds]}.json", params={
        "$where": f"cftc_contract_market_code='{code}' AND report_date_as_yyyy_mm_dd >= '{SINCE}'",
        "$order": "report_date_as_yyyy_mm_dd ASC", "$limit": 5000})
    return r.json()


def _num(x):
    try:
        return int(float(x))
    except (TypeError, ValueError):
        return None


def _one(item):
    key, (code, label, fam) = item
    if True:
        sid = f"cot_{key}"
        url = f"{BASE}/{DATASETS['legacy']}.json?cftc_contract_market_code={code}"
        try:
            leg = {r["report_date_as_yyyy_mm_dd"][:10]: r for r in _rows("legacy", code)}
            extra = {}
            try:
                extra = {r["report_date_as_yyyy_mm_dd"][:10]: r for r in _rows(fam, code)}
            except Exception:  # extra detail is optional; legacy is the core series
                extra = {}
            vals = []
            for d in sorted(leg):
                r = leg[d]
                row = {"date": d}
                for k, f in LEG_F.items():
                    row[k] = _num(r.get(f))
                if row["noncomm_long"] is not None and row["noncomm_short"] is not None:
                    row["net_noncomm"] = row["noncomm_long"] - row["noncomm_short"]
                    if row["open_interest"]:
                        row["net_noncomm_pct_oi"] = round(100 * row["net_noncomm"] / row["open_interest"], 2)
                e = extra.get(d)
                if e:
                    for k, f in EXTRA_F[fam].items():
                        row[k] = _num(e.get(f))
                vals.append(row)
            last = vals[-1]["date"] if vals else None
            rec = record(sid, f"COT {label} (legacy futures-only; {fam} detail merged)", vals,
                         "CFTC Commitments of Traders (Public Reporting API)", url, source_asof=last,
                         max_age_days=11, extra={"cftc_code": code, "release_note": "Positions as of Tuesday; published Friday ~15:30 ET"})
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, f"COT {label}", "CFTC Commitments of Traders (Public Reporting API)", url, e)
        write_record(rec, "cot")
        return rec


def run():
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(_one, MARKETS.items()))
