"""What separates winning hype trades from losing ones? And how reliable is the sample?

    python analyze.py      (run after run.py, uses the cached data)
"""

import numpy as np
import pandas as pd

from hype import config as C
from hype.backtest import ladder_trades
from hype.data import load_attention, load_prices
from hype.signals import add_features, find_events

attention = load_attention(C.UNIVERSE, C.START)
prices = load_prices(list(C.UNIVERSE) + [C.BENCHMARK], C.START)
spy = prices.pop(C.BENCHMARK)
spy_ret20 = spy["Close"].pct_change(20)

rows = []
for t, px in prices.items():
    if t not in attention:
        continue
    df = add_features(px, attention[t], C.SIGNAL["lookback"])
    ev = find_events(df, **C.SIGNAL)
    for tr in ladder_trades(df, ev, t, cost=C.COST, **C.EXIT):
        d = tr["signal"]
        i = df.index.get_loc(d)
        tr.update(
            attn_z=df["attn_z"].iloc[i],
            vol_ratio=df["vol_ratio"].iloc[i],
            spike_ret=df["ret"].iloc[i],
            runup_10d=df["Close"].iloc[i] / df["Close"].iloc[max(i - 10, 0)] - 1,
            gap_next_open=df["Open"].iloc[i + 1] / df["Close"].iloc[i] - 1,
            days_listed=(d - df.index[0]).days if df.index[0] > pd.Timestamp(C.START) + pd.Timedelta(days=5) else 9999,
            market_20d=spy_ret20.reindex([d]).iloc[0],
            year=d.year,
        )
        rows.append(tr)
T = pd.DataFrame(rows)
T["win"] = T["net"] > 0
feats = ["attn_z", "vol_ratio", "spike_ret", "runup_10d", "gap_next_open", "market_20d"]

print(f"{len(T)} trades, win rate {T['win'].mean():.0%}, avg {T['net'].mean():+.1%}\n")
print("1) Correlation of each feature with the trade result (Spearman rank, -1..+1):")
for f in feats:
    rho = T[f].rank().corr(T["net"].rank())   # Spearman = correlation of ranks
    print(f"   {f:14s} {rho:+.2f}")

print("\n2) Win rate and average result by feature, split into thirds (low / mid / high):")
for f in feats:
    q = pd.qcut(T[f], 3, labels=["low", "mid", "high"], duplicates="drop")
    g = T.groupby(q, observed=True)["net"].agg(win=lambda s: (s > 0).mean(), avg="mean", n="size")
    txt = "  ".join(f"{k}: {r.win:.0%} win, {r.avg:+.1%} (n={r.n})" for k, r in g.iterrows())
    print(f"   {f:14s} {txt}")

print("\n3) By year:")
g = T.groupby("year")["net"].agg(win=lambda s: (s > 0).mean(), avg="mean", n="size")
for y, r in g.iterrows():
    print(f"   {y}: {r.win:.0%} win, {r.avg:+.1%} avg, n={r.n}")

print("\n4) Recent listings (IPO / SPAC) vs established stocks:")
listed_late = {t for t, px in prices.items() if px.index[0] > pd.Timestamp(C.START) + pd.Timedelta(days=5)}
print(f"   Stocks listed after {C.START}: {len(listed_late)} of {len(prices)} -> {sorted(listed_late)}")
T["young"] = T["days_listed"] < 365
g = T.groupby("young")["net"].agg(win=lambda s: (s > 0).mean(), avg="mean", n="size")
for k, r in g.iterrows():
    print(f"   {'listed < 1 year' if k else 'listed > 1 year'}: {r.win:.0%} win, {r.avg:+.1%} avg, n={r.n}")

print("\n5) Clustering (are trades independent?):")
m = T["entry_date"].dt.to_period("M").value_counts()
print(f"   Busiest months: " + ", ".join(f"{p} ({n})" for p, n in m.head(5).items()))
share = m.head(5).sum() / len(T)
print(f"   {share:.0%} of all trades fall in just 5 months")

print("\n6) Is the result just luck? Bootstrap of the average trade:")
rng = np.random.default_rng(0)
boots = [rng.choice(T["net"].to_numpy(), len(T)).mean() for _ in range(10_000)]
lo, hi = np.percentile(boots, [2.5, 97.5])
print(f"   95% range for the average trade: {lo:+.1%} to {hi:+.1%}")

T.to_csv("output/trades_with_features.csv", index=False)


# Chart for the README: the volume finding, learned on 2019-22 and tested on 2023-26
import plotly.graph_objects as go
early, late = T[T["signal"] < "2023-01-01"], T[T["signal"] >= "2023-01-01"]
cut = early["vol_ratio"].quantile(2 / 3)
labels, wins = [], {"Normal spikes": [], "Extreme volume spikes": []}
for name, d in [("2019-2022 (cut-off learned here)", early), ("2023-2026 (unseen test data)", late)]:
    labels.append(name)
    wins["Normal spikes"].append((d.loc[d["vol_ratio"] <= cut, "net"] > 0).mean() * 100)
    wins["Extreme volume spikes"].append((d.loc[d["vol_ratio"] > cut, "net"] > 0).mean() * 100)
fig = go.Figure()
for (k, v), color in zip(wins.items(), ["#257de0", "#f47230"]):
    fig.add_trace(go.Bar(name=k, x=labels, y=v, marker_color=color,
                         text=[f"{x:.0f}%" for x in v], textposition="outside"))
fig.update_layout(template="plotly_white", barmode="group", bargap=0.3, bargroupgap=0.08,
                  title=f"Win rate: extreme volume spikes (> {cut:.1f}x normal) vs the rest",
                  yaxis_ticksuffix="%", yaxis_range=[0, 55], legend=dict(orientation="h", y=1.1),
                  font=dict(family="Helvetica, Arial", size=14), margin=dict(t=90, l=60, r=30, b=50))
print(f"\nVolume cut-off learned on 2019-22: {cut:.1f}x normal")
if "--images" in __import__("sys").argv:
    fig.write_image("docs/volume_finding.png", width=1000, height=480, scale=2)
