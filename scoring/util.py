"""Small numeric helpers. All functions are causal (use only data up to each row)."""
from __future__ import annotations
import numpy as np
import pandas as pd

# total >= 5 Strong Bullish; >= 2 Bullish; (-2, 2) Neutral; <= -2 Bearish; <= -5 Strong Bearish
MIN_COVERAGE = 0.60


def clip(x, lim=10.0):
    return np.clip(x, -lim, lim)


def bias_label(total: float | None, coverage: float | None) -> str:
    if total is None or coverage is None or np.isnan(total) or coverage < MIN_COVERAGE:
        return "Insufficient data"
    if total >= 5.0:
        return "Strong Bullish"
    if total >= 2.0:
        return "Bullish"
    if total > -2.0:
        return "Neutral"
    if total > -5.0:
        return "Bearish"
    return "Strong Bearish"


def rolling_pct(s: pd.Series, window: int, min_periods: int) -> pd.Series:
    """Percentile rank (0..100) of each value within its trailing `window` observations (inclusive of itself)."""
    return s.rolling(window, min_periods=min_periods).apply(lambda x: 100.0 * np.mean(x <= x[-1]), raw=True)


def rolling_z(s: pd.Series, window: int, min_periods: int) -> pd.Series:
    m = s.rolling(window, min_periods=min_periods).mean()
    sd = s.rolling(window, min_periods=min_periods).std()
    return (s - m) / sd.replace(0, np.nan)


def asof_daily(obs: pd.DataFrame, cal: pd.DatetimeIndex, max_age_days: int) -> pd.DataFrame:
    """Project observations onto a daily calendar with as-of (last-known) semantics.

    obs: columns ['known', 'obs', <value cols...>]; `known` = first date the value was publicly available,
    `obs` = the date the value refers to. On each calendar date we take the latest observation with known <= date
    (no look-ahead). If that observation refers to a date more than `max_age_days` before the calendar date it is
    treated as MISSING (NaN) - never carried further. Returns a frame indexed by `cal` with an 'obs' column.
    """
    o = obs.dropna(subset=["known"]).sort_values("known")
    left = pd.DataFrame({"date": cal})
    m = pd.merge_asof(left, o, left_on="date", right_on="known", direction="backward")
    age = (m["date"] - m["obs"]).dt.days
    bad = age > max_age_days
    vcols = [c for c in o.columns if c not in ("known", "obs")]
    m.loc[bad | m["obs"].isna(), vcols + ["obs"]] = np.nan
    m = m.set_index("date")
    m["obs"] = pd.to_datetime(m["obs"])
    return m[vcols + ["obs"]]
