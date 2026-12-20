"""Turn prices + attention into "hype spike" events."""

import numpy as np
import pandas as pd


def add_features(px: pd.DataFrame, views: pd.Series, lookback: int) -> pd.DataFrame:
    """Add attention z-score, volume ratio and daily return to a price table.

    Everything on day t only uses data up to day t (no peeking into the future):
    the "normal" level is measured over the `lookback` days BEFORE t.
    """
    df = px.copy()
    # Weekend/holiday views are averaged into the next trading day (average daily views).
    v = views.dropna()
    bucket = df.index[np.searchsorted(df.index, v.index).clip(0, len(df.index) - 1)]
    v = v[v.index <= df.index[-1]]
    bucket = bucket[: len(v)]
    df["views"] = v.groupby(bucket).mean().reindex(df.index)

    logv = np.log1p(df["views"])
    base = logv.shift(1).rolling(lookback, min_periods=lookback // 2)
    df["attn_z"] = (logv - base.mean()) / base.std()

    vol_base = df["Volume"].shift(1).rolling(lookback, min_periods=lookback // 2).median()
    df["vol_ratio"] = df["Volume"] / vol_base
    df["ret"] = df["Close"].pct_change()
    return df


def find_events(df: pd.DataFrame, attn_z: float, vol_ratio: float, min_return: float, **_) -> pd.DatetimeIndex:
    """Days where attention, volume and price all spike together."""
    hit = (df["attn_z"] >= attn_z) & (df["vol_ratio"] >= vol_ratio) & (df["ret"] >= min_return)
    return df.index[hit.fillna(False)]


def event_paths(df: pd.DataFrame, events, before: int = 10, after: int = 30) -> pd.DataFrame:
    """Price path around each event, as % change vs the event day's close."""
    rows = {}
    close = df["Close"].to_numpy()
    for d in events:
        i = df.index.get_loc(d)
        if i - before < 0 or i + after >= len(df):
            continue
        rows[d] = close[i - before : i + after + 1] / close[i] - 1
    return pd.DataFrame(rows, index=range(-before, after + 1))
