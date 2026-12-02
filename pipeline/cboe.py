"""Cboe put/call ratios + VIX history (keyless, cdn.cboe.com).
 * Archive CSVs (totalpc/equitypc/indexpc/spxpc/vixpc) STOP at 2019-10-04 (verified) -> used for deep history only.
 * Current ratios: per-day JSON  cdn.cboe.com/data/us/options/market_statistics/daily/YYYY-MM-DD_daily_options
   (the feed behind Cboe's Daily Market Statistics page). Cached incrementally in data/cboe/_pc_daily_cache.json.
   Default backfill CBOE_BACKFILL_DAYS=400; set e.g. 2500 once to fill the 2019-10 -> today gap (≈1800 small requests).
 Dates in the gap that were never fetched stay absent (never interpolated)."""
import time, csv, io, json, os, datetime as dt
from concurrent.futures import ThreadPoolExecutor
from .common import get, record, failed, write_record, DATA

BASE = "https://cdn.cboe.com/resources/options/volume_and_call_put_ratios"
DAILY = "https://cdn.cboe.com/data/us/options/market_statistics/daily/{d}_daily_options"
PC = {  # key: (archive csv, label, name inside daily JSON 'ratios')
    "total": ("totalpc.csv", "Cboe total put/call ratio", ("TOTAL PUT/CALL RATIO",)),
    "equity": ("equitypc.csv", "Cboe equity put/call ratio", ("EQUITY PUT/CALL RATIO",)),
    "index": ("indexpc.csv", "Cboe index put/call ratio", ("INDEX PUT/CALL RATIO",)),
    "spx": ("spxpc.csv", "Cboe SPX+SPXW put/call ratio", ("SPX + SPXW PUT/CALL RATIO", "SPX + SPXW + SPXO PUT/CALL RATIO")),
    "vix": ("vixpc.csv", "Cboe VIX options put/call ratio", ("CBOE VOLATILITY INDEX (VIX) PUT/CALL RATIO",)),
}
VIX_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"
CACHE = DATA / "cboe" / "_pc_daily_cache.json"
SRC = "Cboe Global Markets (public CDN files)"
NOTE = "Cboe: data 'for informational purposes'; no accuracy guarantee; subject to Cboe website T&Cs (no redistribution without licence)."


def _pd(s):
    for f in ("%m/%d/%Y", "%Y-%m-%d"):
        try:
            return dt.datetime.strptime(s.strip(), f).date().isoformat()
        except ValueError:
            pass
    return None


def _archive(text):
    lines = text.splitlines()
    i = next(n for n, l in enumerate(lines) if l.strip().upper().startswith("DATE"))
    out = {}
    for r in csv.reader(lines[i + 1:]):
        r = [c.strip() for c in r]
        if len(r) < 2:
            continue
        d = _pd(r[0])
        if not d:
            continue
        hdr = [h.strip().upper() for h in lines[i].split(",")]
        try:
            pc = float(r[hdr.index(next(h for h in hdr if "RATIO" in h))])
        except (StopIteration, ValueError, IndexError):
            continue
        out[d] = {"date": d, "pc_ratio": pc}
    return out


def _fetch_day(d):
    try:
        r = get(DAILY.format(d=d), retries=1, timeout=20)
        return d, r.json()
    except Exception:  # 403/404 = weekend, holiday or not yet published
        return d, None


def _update_cache():
    cache = json.loads(CACHE.read_text()) if CACHE.exists() else {"days": {}, "no_file": []}
    back = int(os.environ.get("CBOE_BACKFILL_DAYS", "400"))
    today = dt.date.today()
    start = today - dt.timedelta(days=back)
    have = set(cache["days"]) | set(cache["no_file"])
    todo = []
    d = start
    while d <= today:
        ds = d.isoformat()
        # always retry the last 4 days (publication lag); skip weekends; skip known-missing older days
        recent = (today - d).days <= 4
        if d.weekday() < 5 and (ds not in have or (recent and ds not in cache["days"])):
            todo.append(ds)
        d += dt.timedelta(days=1)
    # newest first, in chunks, with a time budget (CBOE_BUDGET_S, default 900s): a slow/throttled host can't stall the whole run;
    # whatever is still untried is simply picked up by the next run (the cache persists).
    todo.sort(reverse=True)
    budget = float(os.environ.get("CBOE_BUDGET_S", "900"))
    t0 = time.time()
    with ThreadPoolExecutor(6) as ex:
        for i in range(0, len(todo), 60):
            if time.time() - t0 > budget:
                print(f"[cboe] backfill paused after {time.time()-t0:.0f}s: {len(todo)-i} days left for the next run", flush=True)
                break
            for ds, j in ex.map(_fetch_day, todo[i:i + 60]):
                if j and "ratios" in j:
                    ratios = {x["name"].upper(): float(x["value"]) for x in j["ratios"] if x.get("value") not in (None, "")}
                    oi = {k: v for k, v in (j.get("SUM OF ALL PRODUCTS") or [{}, {}])[1].items() if k in ("call", "put", "total")} if j.get("SUM OF ALL PRODUCTS") else {}
                    cache["days"][ds] = {"ratios": ratios, "total_oi": oi}
                    if ds in cache["no_file"]:
                        cache["no_file"].remove(ds)
                elif (today - dt.date.fromisoformat(ds)).days > 4 and ds not in cache["no_file"]:
                    cache["no_file"].append(ds)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache))
    return cache


def run():
    res = []
    try:
        cache = _update_cache()
        cache_err = None
    except Exception as e:  # noqa: BLE001
        cache, cache_err = {"days": {}, "no_file": []}, e
    for k, (fn, label, dname) in PC.items():
        sid, url = f"cboe_pc_{k}", f"{BASE}/{fn}"
        try:
            arch = _archive(get(url).text)
            merged = dict(arch)
            for ds, v in cache["days"].items():
                key = next((n for n in dname if n in v["ratios"]), None)
                if key:
                    merged[ds] = {"date": ds, "pc_ratio": v["ratios"][key]}
            vals = [merged[d] for d in sorted(merged)]
            asof = vals[-1]["date"] if vals else None
            first_daily = min(cache["days"]) if cache["days"] else None
            rec = record(sid, label, vals, SRC, url, source_asof=asof, max_age_days=5, terms_risk=True,
                         notes=f"{NOTE} Archive CSV ends {max(arch) if arch else 'n/a'}; current values from per-day JSON (cached since {first_daily}). Gap between those is NOT filled unless CBOE_BACKFILL_DAYS is raised.",
                         extra={"daily_json_url_pattern": DAILY, "archive_last_date": max(arch) if arch else None,
                                "daily_cache_first_date": first_daily, "daily_fetch_error": str(cache_err) if cache_err else None})
        except Exception as e:  # noqa: BLE001
            rec = failed(sid, label, SRC, url, e)
        write_record(rec, "cboe"); res.append(rec)
    sid = "cboe_vix"
    try:
        rows = list(csv.DictReader(io.StringIO(get(VIX_URL).text)))
        vals = [{"date": _pd(r["DATE"]), "open": float(r["OPEN"]), "high": float(r["HIGH"]), "low": float(r["LOW"]), "close": float(r["CLOSE"])}
                for r in rows if _pd(r["DATE"])]
        rec = record(sid, "CBOE VIX index daily", vals, SRC, VIX_URL, source_asof=vals[-1]["date"] if vals else None, max_age_days=5, terms_risk=True)
    except Exception as e:  # noqa: BLE001
        rec = failed(sid, "CBOE VIX index daily", SRC, VIX_URL, e)
    write_record(rec, "cboe"); res.append(rec)
    return res
