"""Caldara & Iacoviello Geopolitical Risk (GPR) index. Free for research with citation:
Caldara & Iacoviello (2022), 'Measuring Geopolitical Risk', AER 112(4). https://www.matteoiacoviello.com/gpr.htm"""
import io
import pandas as pd
from .common import get, record, failed, write_record

FILES = {"monthly": "https://www.matteoiacoviello.com/gpr_files/data_gpr_export.xls",
         "daily": "https://www.matteoiacoviello.com/gpr_files/data_gpr_daily_recent.xls"}


def run():
    res = []
    for k, url in FILES.items():
        sid = f"gpr_{k}"
        name = f"Geopolitical Risk index ({k})"
        try:
            df = pd.read_excel(io.BytesIO(get(url, timeout=90).content), engine="xlrd")
            dcol = next(c for c in df.columns if str(c).lower() in ("month", "date", "day"))
            df[dcol] = pd.to_datetime(df[dcol].astype(str), errors="coerce")
            df = df.dropna(subset=[dcol])
            keep = [c for c in df.columns if str(c).upper() in ("GPR", "GPRT", "GPRA", "GPRD", "GPRD_MA30", "GPRD_MA7")]
            vals = []
            for _, r in df.iterrows():
                row = {"date": r[dcol].strftime("%Y-%m-%d")}
                for c in keep:
                    if pd.notna(r[c]):
                        row[str(c).lower()] = round(float(r[c]), 4)
                vals.append(row)
            if k == "daily":
                vals = [v for v in vals if v["date"] >= "2015-01-01"]
            rec = record(sid, name, vals, "Caldara-Iacoviello GPR (matteoiacoviello.com)", url,
                         source_asof=vals[-1]["date"] if vals else None, max_age_days=45 if k == "monthly" else 14,
                         notes="Cite Caldara & Iacoviello (2022, AER). Free for research use; check site for commercial terms.",
                         extra={"columns": [str(c) for c in keep]})
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, name, "Caldara-Iacoviello GPR", url, e)
        write_record(rec, "geopolitics"); res.append(rec)
    return res
