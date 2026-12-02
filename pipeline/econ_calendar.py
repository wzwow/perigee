"""Economic calendar (actual / forecast / previous) from biquote.io's free, keyless endpoint.

Terms (https://biquote.io/terms, last updated 30 Sep 2026, re-read 2026-12-02): free for commercial and non-commercial projects,
data may be used in a product and displayed, cached for the product; NOT allowed: reselling/redistributing the raw feed (own public
API, bulk downloads, competing data service). A credit is appreciated, not required. No SLA, may change at any time.
So we publish only a rolling two-week window (this week + next, Singapore weeks) in the site's own JSON for the Calendar view and
never an archive. Forecasts: the provider does not say where they come from -> the site labels them unverified.

Never invents or fills values: null stays null.
"""
from __future__ import annotations
import datetime as dt
from .common import get, record, failed, write_record

URL = "https://biquote.io/api/calendar"
TERMS = "https://biquote.io/terms"
# Currencies Perigee scores: USD EUR GBP JPY CAD AUD NZD CHF
COUNTRIES = "US,EU,GB,JP,CA,AU,NZ,CH"
SGT = dt.timezone(dt.timedelta(hours=8))
LIMIT = 500
KEEP = ("time", "timeMode", "period", "countryCode", "currency", "name", "importance", "type", "sector", "unit", "multiplier",
        "digits", "actual", "forecast", "previous", "revisedPrevious", "revision")


def window(now: dt.datetime | None = None):
    """Monday 00:00 SGT of the current Singapore week -> 14 days later (this week + next), as UTC datetimes."""
    now = (now or dt.datetime.now(dt.timezone.utc)).astimezone(SGT)
    mon = (now - dt.timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    return mon.astimezone(dt.timezone.utc), (mon + dt.timedelta(days=14)).astimezone(dt.timezone.utc)


def run():
    sid, name = "calendar_biquote", "Economic calendar (biquote.io)"
    a, b = window()
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%SZ")
    try:
        r = get(URL, params={"from": fmt(a), "to": fmt(b), "countries": COUNTRIES, "importance": "low", "limit": LIMIT}, timeout=60)
        rows = r.json()
        if not isinstance(rows, list):
            raise ValueError(f"unexpected response: {str(rows)[:200]}")
        vals = [{k: e.get(k) for k in KEEP} for e in rows if e.get("time")]
        vals.sort(key=lambda e: (e["time"], e["countryCode"], e["name"]))
        truncated = len(rows) >= LIMIT
        notes = ("Free keyless API; terms allow product use and display, not redistribution of the raw feed (https://biquote.io/terms). "
                 "Forecast provenance is not stated by the provider: shown as unverified. Times are UTC as supplied; only timeMode=exact has a real clock time.")
        if truncated:
            notes += f" WARNING: response hit the {LIMIT}-row limit; later events in the window may be missing."
        rec = record(sid, name, vals, "biquote.io economic calendar", URL, source_asof=dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"),
                     notes=notes, extra={"window_from": fmt(a), "window_to": fmt(b), "countries": COUNTRIES.split(","),
                                         "truncated": truncated, "terms_url": TERMS})
        if not vals:
            rec["status"], rec["error"] = "missing", "provider returned no events for the window"
    except Exception as e:  # noqa: BLE001
        rec = failed(sid, name, "biquote.io economic calendar", URL, e)
    write_record(rec, "calendar")
    return [rec]
