"""Loaders: turn data/*.json (pipeline output) into pandas series with a 'known' date (no look-ahead)."""
from __future__ import annotations
import json
from dataclasses import dataclass, field
from pathlib import Path
import pandas as pd
from pipeline.common import period_end

DATA = Path(__file__).resolve().parent.parent / "data"

# Conservative publication lags (days after the END of the reference period / after the observation date).
LAG = {"cot": 4, "price": 0, "fred_daily": 1, "cboe": 0, "gpr": 1, "aaii": 1, "policy": 0,
       "us_jobs": 10, "us_cpi": 20, "us_gdp": 35, "ea_unemp": 35, "ea_cpi": 20, "ea_gdp": 45,
       "uk_unemp": 50, "uk_cpi": 20, "uk_gdp": 50, "oecd_mirror": 60, "oecd_unemp": 45, "oecd_cpi": 30, "oecd_gdp": 70}


CUTOFF: pd.Timestamp | None = None   # test hook: pretend "today" is this date (drops anything not yet known)


def _cut(s: "Series") -> "Series":
    if CUTOFF is None:
        return s
    keep = s.known <= CUTOFF
    s.s, s.known = s.s[keep], s.known[keep]
    if s.df is not None:
        s.df = s.df.loc[s.df.index.isin(s.s.index)]
    return s


@dataclass
class Src:
    series_id: str
    source_name: str = ""
    source_url: str = ""
    source_asof: str | None = None
    status: str = ""
    fetched_at: str = ""
    terms_risk: bool = False

    def asdict(self):
        return self.__dict__.copy()


@dataclass
class Series:
    s: pd.Series            # indexed by observation date (datetime), sorted
    src: Src
    df: pd.DataFrame | None = None  # all columns when multi-field
    known: pd.Series | None = None  # known date per observation (same index)


def _raw(path: str):
    p = DATA / path
    if not p.exists():
        raise FileNotFoundError(path)
    return json.loads(p.read_text())


def _src(r):
    return Src(r["series_id"], r.get("source_name", ""), r.get("source_url", ""), r.get("source_asof"),
               r.get("status", ""), r.get("fetched_at", ""), bool(r.get("terms_risk")))


def load_values(path: str, col: str = "value", lag: int = 0, period: bool = False) -> Series:
    """period=True: 'date' is a reference PERIOD string (YYYY-MM or YYYY-Qn) -> obs date = last day of the period.
    period=False: 'date' is the observation date itself."""
    r = _raw(path)
    if not r["values"]:
        raise ValueError(f"{path}: no values (status={r['status']}: {r.get('error')})")
    df = pd.DataFrame(r["values"])
    df["obs"] = pd.to_datetime([period_end(str(d)) for d in df["date"]]) if period else pd.to_datetime(df["date"])
    df = df.sort_values("obs").drop_duplicates("obs", keep="last").set_index("obs")
    return _cut(Series(df[col].astype(float), _src(r), df, pd.Series(df.index + pd.Timedelta(days=lag), index=df.index)))


def fred_period_end(path: str, freq: str, lag: int) -> Series:
    """FRED monthly ('M') / quarterly ('Q') series are dated at period START -> shift to period end."""
    r = _raw(path)
    if not r["values"]:
        raise ValueError(f"{path}: no values")
    df = pd.DataFrame(r["values"])
    start = pd.to_datetime(df["date"])
    end = (start + pd.offsets.MonthEnd(0)) if freq == "M" else (start + pd.offsets.QuarterEnd(0))
    df["obs"] = end
    df = df.sort_values("obs").drop_duplicates("obs", keep="last").set_index("obs")
    return _cut(Series(df["value"].astype(float), _src(r), df, pd.Series(df.index + pd.Timedelta(days=lag), index=df.index)))


def load_price(path: str) -> Series:
    """Daily close. The last bar is dropped if dated on/after the fetch date (UTC): it may be an unfinished session."""
    r = _raw(path)
    if not r["values"]:
        raise ValueError(f"{path}: no values (status={r['status']}: {r.get('error')})")
    df = pd.DataFrame(r["values"])
    df["obs"] = pd.to_datetime(df["date"])
    fetch_date = pd.Timestamp(r["fetched_at"][:10])
    df = df[df["obs"] < fetch_date].sort_values("obs").drop_duplicates("obs", keep="last").set_index("obs")
    s = df["close"].astype(float).dropna()
    s = s[s > 0]
    return _cut(Series(s, _src(r), df, pd.Series(s.index, index=s.index)))
