"""AAII Investor Sentiment Survey (weekly). The public xls sits behind Incapsula bot protection
and AAII's Terms of Service restrict redistribution (member data). We make ONE polite request,
identify ourselves honestly, and record 'error: blocked' if refused. No evasion attempted.
Output goes to data/restricted/ (git-ignored) because the data must not be republished publicly."""
import io
import pandas as pd
from .common import get, record, failed, write_record

URL = "https://www.aaii.com/files/surveys/sentiment.xls"


def run():
    sid = "aaii_sentiment"
    name = "AAII Investor Sentiment Survey (bullish/neutral/bearish %)"
    src = "AAII"
    try:
        r = get(URL, retries=1, timeout=45)
        ct = r.headers.get("content-type", "")
        if "excel" not in ct and not r.content[:4] == b"\xd0\xcf\x11\xe0":
            raise RuntimeError(f"blocked by bot protection / not an xls (content-type={ct})")
        df = pd.read_excel(io.BytesIO(r.content), sheet_name=0, header=None)
        df = df.iloc[:, :4]
        df.columns = ["date", "bullish", "neutral", "bearish"]
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df = df.dropna(subset=["date", "bullish", "neutral", "bearish"])
        vals = [{"date": d.strftime("%Y-%m-%d"), "bullish": round(float(b), 4), "neutral": round(float(n), 4),
                 "bearish": round(float(be), 4), "spread": round(float(b - be), 4)}
                for d, b, n, be in zip(df.date, df.bullish, df.neutral, df.bearish)]
        rec = record(sid, name, vals, src, URL, source_asof=vals[-1]["date"] if vals else None, max_age_days=10,
                     terms_risk=True, notes="AAII ToS restricts redistribution; keep local/private; weekly (Thu).")
    except Exception as e:  # noqa: BLE001
        rec = failed(sid, name, src, URL, e, terms_risk=True)
    write_record(rec, "restricted")
    return [rec]
