"""Out-of-sample test of the short-extreme-spike rule on ALL US-listed stocks with a Wikipedia page.

The rule was fixed BEFORE looking at these stocks (chosen on the original 29 stocks, 2019-22):
    spike day:  Wikipedia attention z >= 3, volume >= 15x normal, price up >= 8%
    trade:      short at next open; cover at +25% (stop), -50% (target) or after 10 days
    costs:      0.2% per side + 20%/yr borrow cost
Tradability filter, also fixed in advance: price >= $3 and normal daily dollar volume >= $1m.

    python wide_test.py      (after download_wide.py)
"""

from pathlib import Path

import numpy as np
import pandas as pd

from hype import config as C
from hype.backtest import portfolio, short_trades, stats
from hype.signals import add_features

ROOT = Path(__file__).resolve().parent
WIDE = ROOT / "data" / "wide"
RULE = dict(attn_z=3.0, vol=15.0, ret=0.08, stop_up=0.25, target_down=0.50, max_days=10)
MIN_PRICE, MIN_DOLLAR_VOL = 3.0, 1_000_000
SPLIT = pd.Timestamp("2023-01-01")
rng = np.random.default_rng(7)


def load(t):
    p, v = WIDE / "prices" / f"{t}.csv", WIDE / "views" / f"{t}.csv"
    if not (p.exists() and v.exists()):
        return None
    px = pd.read_csv(p, index_col=0, parse_dates=True)
    views = pd.read_csv(v, index_col=0, parse_dates=True)
    if len(px) < 150 or views.empty or views.iloc[:, 0].notna().sum() < 150:
        return None
    px = px[["Open", "High", "Low", "Close", "Volume"]].dropna()
    px = px[(px["Open"] > 0) & (px["Volume"] >= 0)]
    df = add_features(px, views.iloc[:, 0], C.SIGNAL["lookback"])
    df["dollar_vol"] = (df["Close"] * df["Volume"]).shift(1).rolling(60, min_periods=30).median()
    return df


def spikes(df, vol):
    m = ((df.attn_z >= RULE["attn_z"]) & (df.vol_ratio >= vol) & (df.ret >= RULE["ret"])
         & (df.Close >= MIN_PRICE) & (df.dollar_vol >= MIN_DOLLAR_VOL))
    return df.index[m.fillna(False)]


def describe(x, label):
    x = np.asarray(x)
    if len(x) < 5:
        print(f"  {label}: only {len(x)} trades")
        return
    boot = [rng.choice(x, len(x)).mean() for _ in range(10_000)]
    lo, hi = np.percentile(boot, [2.5, 97.5])
    print(f"  {label}: {len(x):4d} trades, win {np.mean(x > 0):.0%}, avg {x.mean():+.1%}, "
          f"median {np.median(x):+.1%}, 95% range of avg {lo:+.1%} to {hi:+.1%}")


u = pd.read_csv(WIDE / "universe.csv")
original = set(C.UNIVERSE)
data = {}
for t in u["ticker"]:
    df = load(t)
    if df is not None:
        data[t] = df
print(f"Usable stocks: {len(data)} of {len(u)} (need 150+ days of prices and attention)")

rows = []
for t, df in data.items():
    for tr in short_trades(df, spikes(df, RULE["vol"]), t, RULE["stop_up"], RULE["target_down"], RULE["max_days"]):
        tr["vol_ratio"] = df.loc[tr["signal"], "vol_ratio"]
        rows.append(tr)
T = pd.DataFrame(rows)
T["new_stock"] = ~T["ticker"].isin(original)
T.to_csv(ROOT / "output" / "wide_short_trades.csv", index=False)
N = T[T["new_stock"]]

print(f"\n1) The fixed rule on {N['ticker'].nunique()} NEW stocks (none of the original 29):")
describe(N["net"], "All 2019-26")
describe(N.loc[N.signal < SPLIT, "net"], "2019-22    ")
describe(N.loc[N.signal >= SPLIT, "net"], "2023-26    ")
print("  For comparison, the original 29 stocks:")
describe(T.loc[~T.new_stock, "net"], "Original 29")

print("\n2) Placebo: short the same new stocks on random days, same exits (500 runs):")
pool = [(t, d) for t in N["ticker"].unique() for d in data[t].index[60:-11]]
means = []
for _ in range(500):
    res = []
    for k in rng.choice(len(pool), len(N), replace=False):
        t, d = pool[k]
        res += [z["net"] for z in short_trades(data[t], [d], t, RULE["stop_up"], RULE["target_down"], RULE["max_days"])]
    means.append(np.mean(res))
means = np.array(means)
print(f"  random-day average {means.mean():+.1%}; signal beats {np.mean(means < N['net'].mean()):.0%} of runs")

print("\n3) Does a more extreme volume spike mean a better short? (new stocks, same exits)")
for v in (5, 7, 10, 15, 25):
    r = []
    for t, df in data.items():
        if t in original:
            continue
        r += [z["net"] for z in short_trades(df, spikes(df, v), t, RULE["stop_up"], RULE["target_down"], RULE["max_days"])]
    describe(r, f"volume > {v:>2}x")

print("\n4) By year (new stocks):")
for y, g in N.groupby(N["signal"].dt.year):
    print(f"  {y}: {len(g):3d} trades, win {(g.net > 0).mean():.0%}, avg {g.net.mean():+.1%}")

print("\n5) Clustering: busiest months (new stocks):",
      ", ".join(f"{p} ({n})" for p, n in N["signal"].dt.to_period("M").value_counts().head(5).items()))

print("\n6) Portfolio (all stocks, 10% per trade) vs S&P 500:")
spy = pd.read_csv(ROOT / "data" / "prices.csv", parse_dates=["Date"])
spy = spy[spy.Ticker == C.BENCHMARK].set_index("Date")["Close"]
cal = spy.index[spy.index >= T["entry_date"].min()]
for size in (0.05, 0.10, 0.20):
    s = stats(portfolio(T.sort_values("entry_date").reset_index(drop=True), cal, size, C.START_CAPITAL))
    print(f"  {size:.0%} per trade: {s['cagr']:+.1%}/yr, worst drop {s['max_dd']:.0%}, Sharpe {s['sharpe']:.2f}")
b = stats(spy.reindex(cal).ffill())
print(f"  S&P 500:        {b['cagr']:+.1%}/yr, worst drop {b['max_dd']:.0%}, Sharpe {b['sharpe']:.2f}")
print(f"\nTrades saved to output/wide_short_trades.csv")
