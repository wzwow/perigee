"""G7 heatmap inputs from national/regional statistical agencies (keyless):
 * Eurostat SDMX-CSV: HICP y/y, unemployment (SA), real GDP q/q for DE, FR, IT and euro area.
 * ONS 'generator' CSV (UK CPI y/y, unemployment 16+, GDP q/q) -- the old api.ons.gov.uk was retired 2024-11-25.
 Not covered keylessly from this box: Japan (e-Stat needs free appId), Canada (StatCan blocks scripted access with a bot check),
 US comes from FRED (fred.py)."""
import csv, io
from .common import get, record, failed, write_record

EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/sdmx/2.1/data"
GEOS = {"DE": "Germany", "FR": "France", "IT": "Italy", "EA21": "Euro area (EA21)"}
DS = {
    "cpi_yoy": ("prc_hicp_minr", "M.RCH_A.TOTAL.{g}", "HICP inflation % y/y (ECOICOP v2; old prc_hicp_manr frozen at 2025-12)"),
    "unemployment": ("une_rt_m", "M.SA.TOTAL.PC_ACT.T.{g}", "unemployment rate % (SA)"),
    "gdp_qoq": ("namq_10_gdp", "Q.CLV_PCH_PRE.SCA.B1GQ.{g}", "real GDP growth % q/q (SA)"),
}
ONS = {
    "cpi_yoy": ("/economy/inflationandpriceindices/timeseries/d7g7/mm23", "UK CPI inflation % y/y", 60),
    "unemployment": ("/employmentandlabourmarket/peoplenotinwork/unemployment/timeseries/mgsx/lms", "UK unemployment rate % (16+, SA)", 60),
    "gdp_qoq": ("/economy/grossdomesticproductgdp/timeseries/ihyq/qna", "UK real GDP growth % q/q", 150),
}


def run():
    res = []
    for ds, (flow, key, label) in DS.items():
        for g, gname in GEOS.items():
            sid = f"eurostat_{ds}_{g}"
            gg = g
            url = f"{EUROSTAT}/{flow}/{key.format(g=gg)}"
            try:
                t = get(url, params={"format": "SDMX-CSV", "startPeriod": "2000"}, timeout=60).text
                rows = list(csv.DictReader(io.StringIO(t)))
                vals = [{"date": r["TIME_PERIOD"], "value": float(r["OBS_VALUE"])} for r in rows if r.get("OBS_VALUE")]
                upd = rows[-1]["LAST UPDATE"] if rows else None
                rec = record(sid, f"{gname} {label}", vals, "Eurostat", url, source_asof=vals[-1]["date"] if vals else None,
                             max_age_days=130 if ds == "gdp_qoq" else 75, extra={"source_last_update": upd},
                             notes="Eurostat data reuse permitted with attribution (CC BY 4.0).")
            except Exception as e:  # noqa: BLE001
                rec = failed(sid, f"{gname} {label}", "Eurostat", url, e)
            write_record(rec, "national"); res.append(rec)
    for ds, (uri, label, age) in ONS.items():
        sid = f"ons_{ds}_GB"
        url = f"https://www.ons.gov.uk/generator?format=csv&uri={uri}"
        try:
            t = get(url, timeout=60).text
            vals = []
            for r in csv.reader(io.StringIO(t)):
                if len(r) == 2 and r[0][:4].isdigit() and r[1].strip():
                    p = r[0].strip()
                    if len(p) == 8 and p[5:7] == "Q":
                        pass
                    vals.append((p, r[1]))
            import datetime as dt
            out = []
            for p, v in vals:
                try:
                    if " Q" in p:
                        y, q = p.split(" Q"); d = f"{y}-Q{q}"
                    elif len(p) == 8:  # 2026 SEP
                        d = dt.datetime.strptime(p.title(), "%Y %b").strftime("%Y-%m")
                    else:
                        continue  # skip annual rows
                    out.append({"date": d, "value": float(v)})
                except ValueError:
                    continue
            rec = record(sid, label, out, "UK Office for National Statistics", url, source_asof=out[-1]["date"] if out else None,
                         max_age_days=age, notes="Open Government Licence v3.0.")
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, label, "UK Office for National Statistics", url, e)
        write_record(rec, "national"); res.append(rec)
    return res
