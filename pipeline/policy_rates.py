"""Central-bank policy rates for G7 + AUD/NZD/CHF.
Primary: BIS 'Central bank policy rates' dataset (WS_CBPOL, daily, keyless SDMX CSV).
Cross-checks from the central banks directly where they offer keyless APIs (BoE, BoC, SNB, ECB)."""
import csv, io
from .common import get, record, failed, write_record

BIS = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/D.{area}"
AREAS = {"US": "US Fed", "XM": "ECB (euro area)", "GB": "Bank of England", "JP": "Bank of Japan", "CA": "Bank of Canada",
         "AU": "RBA", "NZ": "RBNZ", "CH": "SNB", "DE": "Germany (ECB proxy; BIS lists XM)", "FR": "France (ECB proxy)", "IT": "Italy (ECB proxy)"}
G = ["US", "XM", "GB", "JP", "CA", "AU", "NZ", "CH"]
CCY = {"US": "USD", "XM": "EUR", "GB": "GBP", "JP": "JPY", "CA": "CAD", "AU": "AUD", "NZ": "NZD", "CH": "CHF"}


def _bis(area):
    url = BIS.format(area=area)
    r = get(url, params={"startPeriod": "2000-01-01", "format": "csv"}, timeout=60)
    rows = list(csv.DictReader(io.StringIO(r.text)))
    vals = [{"date": x["TIME_PERIOD"], "value": float(x["OBS_VALUE"])} for x in rows if x.get("OBS_VALUE")]
    vals.sort(key=lambda v: v["date"])
    return vals, url


def _direct():
    """Direct central-bank feeds (cross-check). Each returns (id,name,values,url)."""
    out = []
    # Bank of England (IADB CSV)
    u = "https://www.bankofengland.co.uk/boeapps/iadb/fromshowcolumns.asp"
    try:
        r = get(u, params={"csv.x": "yes", "Datefrom": "01/Jan/2015", "Dateto": "now", "SeriesCodes": "IUDBEDR", "CSVF": "TN", "UsingCodes": "Y"})
        import datetime as dt
        v = [{"date": dt.datetime.strptime(l.split(",")[0], "%d %b %Y").date().isoformat(), "value": float(l.split(",")[1])}
             for l in r.text.strip().splitlines()[1:] if "," in l]
        out.append(("GBP", "Bank of England Official Bank Rate", v, u))
    except Exception as e:  # noqa: BLE001
        out.append(("GBP", "Bank of England Official Bank Rate", e, u))
    # Bank of Canada Valet (target overnight rate)
    u = "https://www.bankofcanada.ca/valet/observations/V39079/json"
    try:
        j = get(u, params={"start_date": "2015-01-01"}).json()
        v = [{"date": o["d"], "value": float(o["V39079"]["v"])} for o in j["observations"]]
        out.append(("CAD", "Bank of Canada target overnight rate", v, u))
    except Exception as e:  # noqa: BLE001
        out.append(("CAD", "Bank of Canada target overnight rate", e, u))
    # SNB data portal
    u = "https://data.snb.ch/api/cube/snbgwdzid/data/csv/en"
    try:
        t = get(u).text.splitlines()
        i = next(n for n, l in enumerate(t) if l.startswith('"Date"'))
        v = [{"date": p[0].strip('"'), "value": float(p[2].strip('"'))} for p in (l.split(";") for l in t[i + 1:])
             if len(p) >= 3 and p[2].strip('"') and p[1].strip('"') == "LZ"]
        v = [x for x in v if x["date"] >= "2015-01-01"]
        out.append(("CHF", "SNB policy rate", v, u))
    except Exception as e:  # noqa: BLE001
        out.append(("CHF", "SNB policy rate", e, u))
    # ECB deposit facility rate
    u = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"
    try:
        r = get(u, params={"format": "csvdata", "startPeriod": "2015-01-01"})
        v = [{"date": x["TIME_PERIOD"], "value": float(x["OBS_VALUE"])} for x in csv.DictReader(io.StringIO(r.text))]
        out.append(("EUR", "ECB deposit facility rate", v, u))
    except Exception as e:  # noqa: BLE001
        out.append(("EUR", "ECB deposit facility rate", e, u))
    return out


def run():
    res = []
    for a in G:
        sid, name = f"policy_{CCY[a]}", f"{AREAS[a]} policy rate % (BIS daily, end of period)"
        try:
            vals, url = _bis(a)
            rec = record(sid, name, vals, "BIS central bank policy rates (WS_CBPOL)", url, source_asof=vals[-1]["date"] if vals else None,
                         max_age_days=60, notes="BIS data; free to use with attribution. Rate is the level in force on the date.")
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, name, "BIS central bank policy rates (WS_CBPOL)", BIS.format(area=a), e)
        write_record(rec, "policy_rates"); res.append(rec)
    for ccy, name, v, url in _direct():
        sid = f"policy_direct_{ccy}"
        if isinstance(v, Exception):
            rec = failed(sid, name, "Central bank direct", url, v)
        else:
            rec = record(sid, name, v, "Central bank direct", url, source_asof=v[-1]["date"] if v else None, max_age_days=60)
        write_record(rec, "policy_rates"); res.append(rec)
    return res
