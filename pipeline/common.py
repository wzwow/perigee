"""Shared helpers: HTTP with retries, the normalised record schema, JSON writer.

Record schema (one JSON file per series group, see write_record):
  series_id, name, values [{date, value | fields...}], source_name, source_url,
  fetched_at (UTC ISO), source_asof (source's own last-updated / latest obs date),
  status (ok|delayed|missing|error), error (str|null), notes, terms_risk
Rule: never invent or interpolate. Failures are recorded as status=missing/error.
"""
from __future__ import annotations
import json, os, time, datetime as dt
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
UA = "LunarPulse-macro-edge/0.1 (personal research; contact: owner)"
# Yahoo 429s long spoofed-browser UAs but accepts a short honest one; we identify ourselves.
BROWSER_UA = "Mozilla/5.0 (compatible; LunarPulse-macro-edge/0.1)"


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get(url, *, params=None, headers=None, retries=3, timeout=45, session=None):
    """GET with retry/backoff. Raises last exception on failure."""
    s = session or requests
    h = {"User-Agent": UA}
    h.update(headers or {})
    last = None
    for i in range(retries):
        try:
            r = s.get(url, params=params, headers=h, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                raise requests.HTTPError(f"HTTP {r.status_code}", response=r)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            if isinstance(e, requests.HTTPError) and e.response is not None and e.response.status_code in (401, 403, 404):
                break  # no point retrying a hard refusal
            time.sleep(2 * (i + 1))
    raise last  # type: ignore[misc]


def period_end(s: str) -> dt.date:
    """'2026-11-24' | '2026-10' | '2026-Q3' -> last day of the period."""
    s = s.strip()
    if "-Q" in s:
        y, q = s.split("-Q"); m = 3 * int(q); y = int(y)
        return (dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1))
    if len(s) == 7:
        y, m = int(s[:4]), int(s[5:7])
        return dt.date(y + (m == 12), m % 12 + 1, 1) - dt.timedelta(days=1)
    return dt.date.fromisoformat(s[:10])


def record(series_id, name, values, source_name, source_url, source_asof=None,
           status=None, error=None, notes=None, max_age_days=None, terms_risk=False, extra=None):
    """Build a normalised record. status auto-derived when not given."""
    if status is None:
        if not values:
            status = "missing"
        else:
            status = "ok"
            if max_age_days is not None and source_asof:
                age = (dt.date.today() - period_end(str(source_asof))).days
                if age > max_age_days:
                    status = "delayed"
    rec = {
        "series_id": series_id, "name": name, "values": values,
        "source_name": source_name, "source_url": source_url,
        "fetched_at": now_utc(), "source_asof": source_asof,
        "status": status, "error": error, "notes": notes, "terms_risk": terms_risk,
    }
    if extra:
        rec.update(extra)
    return rec


def failed(series_id, name, source_name, source_url, exc, **kw):
    msg = f"{type(exc).__name__}: {exc}"[:400]
    st = "error"
    return record(series_id, name, [], source_name, source_url, status=st, error=msg, **kw)


def write_record(rec, subdir=""):
    d = DATA / subdir
    d.mkdir(parents=True, exist_ok=True)
    fn = d / (rec["series_id"].replace("/", "_") + ".json")
    if rec["status"] in ("error", "missing") and not rec["values"] and fn.exists():
        # Keep the last GOOD data (never invented, never overwritten by an empty failure) but flag it honestly.
        try:
            old = json.loads(fn.read_text())
            if old.get("values"):
                rec = {**old, "status": "delayed", "last_error": rec["error"], "last_error_at": rec["fetched_at"],
                       "error": f"refresh failed, serving previous fetch from {old['fetched_at']}: {rec['error']}"}
        except Exception:  # noqa: BLE001
            pass
    fn.write_text(json.dumps(rec, indent=1, ensure_ascii=False))
    return fn


def last_value(rec):
    if not rec["values"]:
        return None, None
    v = rec["values"][-1]
    for k in ("value", "net_noncomm", "close", "pc_ratio", "gpr", "gprd", "spread"):
        if k in v:
            return v.get("date"), v[k]
    return v.get("date"), None
