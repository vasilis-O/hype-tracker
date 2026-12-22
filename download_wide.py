"""Download prices + Wikipedia attention for EVERY US-listed company with an English Wikipedia page.

The list comes from Wikidata (NASDAQ, NYSE, NYSE American listings with a Wikipedia article).
Everything is cached per stock in data/wide/, so the script can be stopped and restarted.

    python download_wide.py
"""

import time
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import requests
import yfinance as yf

from hype import config as C
from hype.data import HEADERS, _get, _pageviews

WIDE = Path(__file__).resolve().parent / "data" / "wide"
VIEWS, PRICES = WIDE / "views", WIDE / "prices"
EXCHANGES = {"Q82059": "NASDAQ", "Q13677": "NYSE", "Q846626": "NYSE American"}


def universe() -> pd.DataFrame:
    path = WIDE / "universe.csv"
    if path.exists():
        return pd.read_csv(path)
    rows = []
    for qid, name in EXCHANGES.items():
        q = f"""SELECT ?ticker ?article WHERE {{
          ?company p:P414 ?st . ?st ps:P414 wd:{qid} ; pq:P249 ?ticker .
          FILTER NOT EXISTS {{ ?st pq:P582 ?end }}
          ?article schema:about ?company ; schema:isPartOf <https://en.wikipedia.org/> . }}"""
        for attempt in range(5):
            try:
                r = requests.post("https://query.wikidata.org/sparql", data={"query": q, "format": "json"},
                                  headers={**HEADERS, "Accept": "application/sparql-results+json"}, timeout=180)
                r.raise_for_status()
                break
            except requests.RequestException:
                time.sleep(15)
        for b in r.json()["results"]["bindings"]:
            title = requests.utils.unquote(b["article"]["value"].rsplit("/wiki/", 1)[1]).replace("_", " ")
            rows.append(dict(ticker=b["ticker"]["value"].strip().upper().replace(".", "-"),
                             exchange=name, title=title))
    df = pd.DataFrame(rows).drop_duplicates("ticker")
    df = df[df["ticker"].str.fullmatch(r"[A-Z\-]{1,6}")]
    WIDE.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return df


def download_views(u: pd.DataFrame):
    VIEWS.mkdir(parents=True, exist_ok=True)
    end = (date.today() - timedelta(days=1)).strftime("%Y%m%d")
    todo = [r for r in u.itertuples() if not (VIEWS / f"{r.ticker}.csv").exists()]
    print(f"Attention: {len(todo)} stocks to download")
    for k, r in enumerate(todo, 1):
        try:
            s = _pageviews(r.title, C.START.replace("-", ""), end)
        except RuntimeError:
            continue                                     # network kept failing: skip now, retried on next run
        except requests.HTTPError:
            s = pd.Series(dtype="float64")              # no data: save empty so we don't retry forever
        s.rename("views").to_csv(VIEWS / f"{r.ticker}.csv")
        if k % 100 == 0:
            print(f"  attention {k}/{len(todo)}", flush=True)


def download_prices(u: pd.DataFrame, batch: int = 100):
    PRICES.mkdir(parents=True, exist_ok=True)
    todo = [t for t in u["ticker"] if not (PRICES / f"{t}.csv").exists()]
    print(f"Prices: {len(todo)} stocks to download")
    for k in range(0, len(todo), batch):
        chunk = todo[k:k + batch]
        for attempt in range(3):
            try:
                raw = yf.download(chunk, start=C.START, auto_adjust=True, group_by="ticker",
                                  progress=False, threads=True)
                break
            except Exception:
                time.sleep(30)
        for t in chunk:
            try:
                d = raw[t].dropna(subset=["Close"])
            except KeyError:
                d = pd.DataFrame()
            d.to_csv(PRICES / f"{t}.csv")
        print(f"  prices {min(k + batch, len(todo))}/{len(todo)}", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    u = universe()
    print(f"Universe: {len(u)} US-listed companies with a Wikipedia article")
    download_prices(u)
    download_views(u)
    print("Done.")
