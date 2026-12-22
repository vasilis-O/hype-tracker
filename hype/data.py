"""Download and cache prices (Yahoo Finance) and attention (Wikipedia page views)."""

from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote

import time

import pandas as pd
import requests
import yfinance as yf

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
HEADERS = {"User-Agent": "HypeTrackerResearch/0.1 (student research project)"}


def _get(url, **kw):
    """GET with polite retries on rate limits (HTTP 429) and network drops."""
    for attempt in range(8):
        try:
            r = requests.get(url, headers=HEADERS, timeout=30, **kw)
        except (requests.ConnectionError, requests.Timeout):
            time.sleep(min(2 ** attempt, 60))  # network blip (e.g. laptop slept): wait and retry
            continue
        if r.status_code != 429:
            r.raise_for_status()
            return r
        time.sleep(2 ** attempt)
    raise RuntimeError(f"gave up after 8 tries: {url}")


def _resolve_titles(titles: list) -> dict:
    """Follow Wikipedia redirects (one request for all titles) so we count views of the real article."""
    q = _get("https://en.wikipedia.org/w/api.php", params={
        "action": "query", "titles": "|".join(titles), "redirects": 1, "format": "json"}).json()["query"]
    mapping = {t: t for t in titles}
    for step in ("normalized", "redirects"):
        for m in q.get(step, []):
            for k, v in mapping.items():
                if v == m["from"]:
                    mapping[k] = m["to"]
    missing = {p["title"] for p in q["pages"].values() if "missing" in p}
    return {k: (None if v in missing else v) for k, v in mapping.items()}


def _pageviews(title: str, start: str, end: str) -> pd.Series:
    article = quote(title.replace(" ", "_"), safe="")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"en.wikipedia/all-access/user/{article}/daily/{start}/{end}"
    )
    items = _get(url).json()["items"]
    time.sleep(0.5)
    return pd.Series(
        {pd.Timestamp(i["timestamp"][:8]): i["views"] for i in items}, dtype="float64"
    )


def load_attention(universe: dict, start: str, refresh: bool = False) -> pd.DataFrame:
    """Daily Wikipedia views, one column per ticker."""
    path = DATA_DIR / "attention.csv"
    cached = pd.DataFrame()
    if path.exists() and not refresh:
        cached = pd.read_csv(path, index_col=0, parse_dates=True)
        todo = {t: v for t, v in universe.items() if t not in cached.columns}
        if not todo:
            return cached
        universe = todo        # only download the stocks that are missing from the cache
    end = (date.today() - timedelta(days=1)).strftime("%Y%m%d")
    cols, resolved = {}, _resolve_titles(list(universe.values()))
    for ticker, title in universe.items():
        real = resolved[title]
        if real is None:
            print(f"  ! {ticker}: no Wikipedia article '{title}', skipped")
            continue
        try:
            cols[ticker] = _pageviews(real, start.replace("-", ""), end)
            print(f"  {ticker}: {real} ({len(cols[ticker])} days)")
        except requests.HTTPError as e:
            print(f"  ! {ticker}: page views failed ({e})")
    df = pd.concat([cached, pd.DataFrame(cols)], axis=1).sort_index()
    DATA_DIR.mkdir(exist_ok=True)
    df.to_csv(path)
    return df


def load_prices(tickers: list, start: str, refresh: bool = False) -> dict:
    """Split- and dividend-adjusted daily OHLCV, one DataFrame per ticker."""
    path = DATA_DIR / "prices.csv"
    if path.exists() and not refresh:
        long = pd.read_csv(path, parse_dates=["Date"])
    else:
        raw = yf.download(
            tickers, start=start, auto_adjust=True, group_by="ticker",
            progress=False, threads=True,
        )
        frames = []
        for t in tickers:
            if t not in raw.columns.get_level_values(0):
                continue
            d = raw[t].dropna(subset=["Close"]).copy()
            if d.empty:
                print(f"  ! {t}: no price data")
                continue
            d["Ticker"] = t
            frames.append(d.reset_index())
        long = pd.concat(frames, ignore_index=True)
        DATA_DIR.mkdir(exist_ok=True)
        long.to_csv(path, index=False)
    out = {}
    for t, d in long.groupby("Ticker"):
        out[t] = (
            d.drop(columns="Ticker").set_index("Date").sort_index()
            [["Open", "High", "Low", "Close", "Volume"]]
        )
    return out
