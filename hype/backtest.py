"""Simulate trading the hype spikes, and build a portfolio equity curve."""

import pandas as pd


def ladder_trades(df, events, ticker, targets, fractions, stop, max_days, cost):
    """Buy at the next day's open, sell in chunks at price targets, with a stop-loss.

    Conservative fill rules on daily bars:
      * if the stop and a target are both touched on the same day, assume the stop hit first;
      * if the price opens beyond a level (gap), fill at the open, not the level.
    One position per stock at a time: spikes during an open trade are ignored.
    """
    trades, free_from = [], 0
    o, h, l, c = (df[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    for d in events:
        i = df.index.get_loc(d) + 1          # enter the day AFTER the spike
        if i >= len(df) or i < free_from:
            continue
        entry = o[i]
        stop_px = entry * (1 + stop)
        levels = [entry * (1 + t) for t in targets]
        hit = [False] * len(targets)
        left, proceeds, reason = 1.0, 0.0, "time"
        last = min(i + max_days, len(df)) - 1
        j = i
        for j in range(i, last + 1):
            if l[j] <= stop_px:
                proceeds += left * min(o[j], stop_px)
                left, reason = 0.0, "stop"
                break
            for k, lvl in enumerate(levels):
                if not hit[k] and h[j] >= lvl:
                    proceeds += fractions[k] * max(o[j], lvl)
                    left -= fractions[k]
                    hit[k] = True
            if left <= 1e-9:
                left, reason = 0.0, "all targets"
                break
        if left > 0:
            proceeds += left * c[j]
        gross = proceeds / entry - 1
        net = proceeds * (1 - cost) / (entry * (1 + cost)) - 1
        trades.append(dict(
            ticker=ticker, signal=d, entry_date=df.index[i], exit_date=df.index[j],
            entry=entry, days=j - i + 1, targets_hit=sum(hit), exit_reason=reason,
            gross=gross, net=net,
        ))
        free_from = j + 1
    return trades


def short_trades(df, events, ticker, stop_up, target_down, max_days, cost=0.002, borrow=0.20):
    """Short at next open; cover if price rises `stop_up` (stop), falls `target_down`, or after max_days.
    `borrow` is the yearly cost of borrowing the shares (hyped stocks are expensive to borrow)."""
    out, free_from = [], 0
    o, h, l, c = (df[k].to_numpy() for k in ("Open", "High", "Low", "Close"))
    for d in events:
        i = df.index.get_loc(d) + 1
        if i >= len(df) or i < free_from:
            continue
        e, stop, tgt = o[i], o[i] * (1 + stop_up), o[i] * (1 - target_down)
        last = min(i + max_days, len(df)) - 1
        cover, j = None, i
        for j in range(i, last + 1):
            if h[j] >= stop:                      # stop first (conservative)
                cover = max(o[j], stop)
                break
            if l[j] <= tgt:
                cover = min(o[j], tgt)
                break
        if cover is None:
            cover = c[j]
        days = j - i + 1
        net = (e - cover) / e - 2 * cost - borrow / 252 * days
        out.append(dict(ticker=ticker, signal=d, entry_date=df.index[i], exit_date=df.index[j], net=net))
        free_from = j + 1
    return out


def simple_trades(df, events, ticker, hold, cost, side="long"):
    """Benchmarks: buy (or short) at next open and close after `hold` days."""
    out, free_from = [], 0
    for d in events:
        i = df.index.get_loc(d) + 1
        j = i + hold - 1
        if j >= len(df) or i < free_from:
            continue
        r = df["Close"].iloc[j] / df["Open"].iloc[i] - 1
        r = r if side == "long" else -r
        out.append(dict(ticker=ticker, entry_date=df.index[i], exit_date=df.index[j],
                        net=r - 2 * cost))
        free_from = j + 1
    return out


def portfolio(trades: pd.DataFrame, calendar: pd.DatetimeIndex, size: float, capital: float) -> pd.Series:
    """Each trade gets `size` x current equity (if cash allows). Positions are held at cost
    until they close, so the curve moves when trades are closed."""
    cash, open_pos, curve = capital, {}, []
    entries = trades.groupby("entry_date")
    exits = trades.groupby("exit_date")
    for day in calendar:
        if day in exits.groups:
            for idx in exits.groups[day]:
                if idx in open_pos:
                    cash += open_pos.pop(idx) * (1 + trades.at[idx, "net"])
        if day in entries.groups:
            for idx in entries.groups[day]:
                equity = cash + sum(open_pos.values())
                alloc = min(size * equity, cash)
                if alloc > 0:
                    cash -= alloc
                    open_pos[idx] = alloc
                    if trades.at[idx, "exit_date"] == day:      # same-day exit
                        cash += open_pos.pop(idx) * (1 + trades.at[idx, "net"])
        curve.append(cash + sum(open_pos.values()))
    return pd.Series(curve, index=calendar)


def stats(curve: pd.Series) -> dict:
    years = (curve.index[-1] - curve.index[0]).days / 365.25
    total = curve.iloc[-1] / curve.iloc[0] - 1
    dd = (curve / curve.cummax() - 1).min()
    daily = curve.pct_change().dropna()
    sharpe = daily.mean() / daily.std() * 252 ** 0.5 if daily.std() > 0 else float("nan")
    return dict(total=total, cagr=(1 + total) ** (1 / years) - 1, max_dd=dd, sharpe=sharpe)
