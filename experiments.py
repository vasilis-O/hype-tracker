"""Search for a profitable version, without fooling ourselves.

Rule: every choice (thresholds, stops, holding period) is picked using 2019-2022 ONLY.
The chosen rule is then run once on 2023-2026, data it has never seen. Only that
second number counts.

    python experiments.py
"""

import itertools

import numpy as np
import pandas as pd

from hype import config as C
from hype.backtest import ladder_trades, portfolio, short_trades, stats
from hype.data import load_attention, load_prices
from hype.signals import add_features

SPLIT = pd.Timestamp("2023-01-01")

attention = load_attention(C.UNIVERSE, C.START)
prices = load_prices(list(C.UNIVERSE) + [C.BENCHMARK], C.START)
spy = prices.pop(C.BENCHMARK)
F = {t: add_features(px, attention[t], C.SIGNAL["lookback"]) for t, px in prices.items() if t in attention}
for df in F.values():
    df["attn_z_prev"] = df["attn_z"].shift(1)


# ---------------------------------------------------------------- trade simulators
def hold_trades(df, events, ticker, hold, cost=C.COST):
    out, free_from = [], 0
    for d in events:
        i = df.index.get_loc(d) + 1
        j = min(i + hold - 1, len(df) - 1)
        if i >= len(df) or i < free_from:
            continue
        net = df["Close"].iloc[j] / df["Open"].iloc[i] - 1 - 2 * cost
        out.append(dict(ticker=ticker, signal=d, entry_date=df.index[i], exit_date=df.index[j], net=net))
        free_from = j + 1
    return out


def summarize(trades, start, end):
    t = pd.DataFrame(trades)
    if t.empty:
        return dict(n=0)
    t = t[(t["signal"] >= start) & (t["signal"] < end)]
    if len(t) < 5:
        return dict(n=len(t))
    cal = spy.index[(spy.index >= start) & (spy.index < end)]
    st = stats(portfolio(t.reset_index(drop=True), cal, C.POSITION_SIZE, C.START_CAPITAL))
    return dict(n=len(t), win=(t["net"] > 0).mean(), avg=t["net"].mean(), median=t["net"].median(),
                per_year=st["cagr"], worst_drop=st["max_dd"])


def run(name, make_events, simulate, grid):
    """Pick the best parameters on 2019-22, then test once on 2023-26."""
    best, best_score = None, -np.inf
    for params in grid:
        trades = []
        for t, df in F.items():
            trades += simulate(df, make_events(df, params), t, params)
        s = summarize(trades, pd.Timestamp(C.START), SPLIT)
        if s.get("n", 0) >= 15 and s["per_year"] > best_score:
            best, best_score, best_trades = params, s["per_year"], trades
    if best is None:
        print(f"\n{name}: no setting had enough trades")
        return
    train = summarize(best_trades, pd.Timestamp(C.START), SPLIT)
    test = summarize(best_trades, SPLIT, pd.Timestamp("2100-01-01"))
    print(f"\n{name}\n  best setting on 2019-22: {best}")
    for label, s in (("2019-22 (chosen here)", train), ("2023-26 (unseen test)", test)):
        if s.get("n", 0) < 5:
            print(f"  {label}: only {s.get('n', 0)} trades")
            continue
        print(f"  {label}: {s['n']:3d} trades, win {s['win']:.0%}, avg {s['avg']:+.1%}, "
              f"median {s['median']:+.1%}, portfolio {s['per_year']:+.1%}/yr, worst drop {s['worst_drop']:.0%}")
    return test


spy_test = stats(spy["Close"][spy.index >= SPLIT])
print(f"Benchmark S&P 500 in 2023-26: {spy_test['cagr']:+.1%}/yr, worst drop {spy_test['max_dd']:.0%}")
print("All results after 0.2% costs per side; shorts also pay ~20%/yr borrow cost.")

# ---------------------------------------------------------------- A. original, for reference
base = lambda df, p: df.index[((df.attn_z >= 3) & (df.vol_ratio >= 3) & (df.ret >= 0.08)).fillna(False)]
run("A. Original: buy the spike, ladder out", base,
    lambda df, ev, t, p: ladder_trades(df, ev, t, cost=C.COST, **C.EXIT), [{}])

# ---------------------------------------------------------------- B. fade only extreme spikes
def extreme(df, p):
    m = (df.attn_z >= 3) & (df.vol_ratio >= p["vol"]) & (df.ret >= p["ret"])
    return df.index[m.fillna(False)]

grid_b = [dict(vol=v, ret=r, stop_up=s, target_down=g, max_days=d)
          for v, r, s, g, d in itertools.product([10, 15, 20], [0.08, 0.20], [0.15, 0.25, 0.40],
                                                 [0.20, 0.30, 0.50], [5, 10, 20])]
run("B. Fade extreme spikes: short the day after, with a stop", extreme,
    lambda df, ev, t, p: short_trades(df, ev, t, p["stop_up"], p["target_down"], p["max_days"]), grid_b)

# ---------------------------------------------------------------- C. enter earlier
def early(df, p):
    m = ((df.attn_z >= p["z"]) & (df.attn_z_prev < p["z"])           # attention just crossed the line
         & (df.vol_ratio >= p["vol"])
         & (df.ret.between(0, p["max_ret"])))                        # ...but price has not exploded yet
    return df.index[m.fillna(False)]

grid_c = [dict(z=z, vol=v, max_ret=r, hold=h)
          for z, v, r, h in itertools.product([1.5, 2.0, 2.5], [1.5, 2.0, 3.0], [0.03, 0.06], [3, 5, 10, 20])]
run("C. Enter earlier: attention starts rising, price not yet up much", early,
    lambda df, ev, t, p: hold_trades(df, ev, t, p["hold"]), grid_c)

# ---------------------------------------------------------------- D. buy only normal spikes
def normal(df, p):
    m = (df.attn_z >= 3) & (df.vol_ratio.between(3, p["vol_max"])) & (df.ret >= 0.08)
    return df.index[m.fillna(False)]

grid_d = [dict(vol_max=v, hold=h) for v, h in itertools.product([8, 12, 15.5], [3, 5, 10, 20])]
run("D. Buy only spikes WITHOUT extreme volume", normal,
    lambda df, ev, t, p: hold_trades(df, ev, t, p["hold"]), grid_d)
