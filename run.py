"""Run the whole Hype Tracker: download data, find spikes, backtest, build the dashboard.

    python run.py            # uses cached data in data/ if present
    python run.py --refresh  # re-downloads everything
"""

import sys
from pathlib import Path

import pandas as pd

from hype import config as C
from hype.backtest import ladder_trades, portfolio, simple_trades, stats
from hype.dashboard import build, by_ticker, equity, histogram, hype_curve, ticker_chart
from hype.data import load_attention, load_prices
from hype.signals import add_features, event_paths, find_events

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"


def main(refresh: bool):
    print("Downloading attention (Wikipedia page views)...")
    attention = load_attention(C.UNIVERSE, C.START, refresh)
    print("Downloading prices (Yahoo Finance)...")
    prices = load_prices(list(C.UNIVERSE) + [C.BENCHMARK], C.START, refresh)
    spy = prices.pop(C.BENCHMARK)

    feats, events, trades, paths = {}, {}, [], []
    hold5, hold20, fade10 = [], [], []
    for t, px in prices.items():
        if t not in attention:
            continue
        df = add_features(px, attention[t], C.SIGNAL["lookback"])
        ev = find_events(df, **C.SIGNAL)
        feats[t], events[t] = df, ev
        trades += ladder_trades(df, ev, t, cost=C.COST, **C.EXIT)
        hold5 += simple_trades(df, ev, t, 5, C.COST)
        hold20 += simple_trades(df, ev, t, 20, C.COST)
        fade10 += simple_trades(df, ev, t, 10, C.COST, side="short")
        p = event_paths(df, ev)
        p.columns = [f"{t} {d.date()}" for d in p.columns]
        paths.append(p)

    trades = pd.DataFrame(trades).sort_values("entry_date").reset_index(drop=True)
    paths = pd.concat(paths, axis=1)
    n_events = sum(len(e) for e in events.values())
    print(f"{n_events} hype spikes in {len(feats)} stocks, {len(trades)} trades taken")

    cal = spy.index[spy.index >= trades["entry_date"].min()]
    curves = {"Hype ladder strategy": portfolio(trades, cal, C.POSITION_SIZE, C.START_CAPITAL)}
    spy_curve = spy["Close"].reindex(cal).ffill()
    curves["S&P 500 (SPY)"] = spy_curve / spy_curve.iloc[0] * C.START_CAPITAL
    s, b = stats(curves["Hype ladder strategy"]), stats(curves["S&P 500 (SPY)"])

    def row(name, tr):
        tr = pd.DataFrame(tr)
        if tr.empty:
            return dict(Strategy=name, Trades=0)
        cv = portfolio(tr, cal, C.POSITION_SIZE, C.START_CAPITAL)
        st = stats(cv)
        return {"Strategy": name, "Trades": len(tr),
                "Win rate": f"{(tr['net'] > 0).mean():.0%}",
                "Avg trade": f"{tr['net'].mean():+.1%}", "Median trade": f"{tr['net'].median():+.1%}",
                "Portfolio total": f"{st['total']:+.0%}", "Per year": f"{st['cagr']:+.1%}",
                "Worst drop": f"{st['max_dd']:.0%}"}

    comparison = pd.DataFrame([
        row("Ladder: sell 1/3 at +15/+30/+50%, stop -15%, max 20 days", trades),
        row("Buy spike, sell after 5 days", hold5),
        row("Buy spike, sell after 20 days", hold20),
        row("Fade: short spike, cover after 10 days", fade10),
        {"Strategy": "S&P 500 buy and hold", "Trades": "-", "Win rate": "-", "Avg trade": "-",
         "Median trade": "-", "Portfolio total": f"{b['total']:+.0%}", "Per year": f"{b['cagr']:+.1%}",
         "Worst drop": f"{b['max_dd']:.0%}"},
    ])

    kpis = [
        ("Hype spikes found", f"{n_events}"),
        ("Trades taken", f"{len(trades)}"),
        ("Win rate", f"{(trades['net'] > 0).mean():.0%}"),
        ("Average trade (after costs)", f"{trades['net'].mean():+.1%}"),
        ("Strategy, per year", f"{s['cagr']:+.1%}"),
        ("S&P 500, per year", f"{b['cagr']:+.1%}"),
        ("Strategy worst drop", f"{s['max_dd']:.0%}"),
    ]

    top = trades["ticker"].value_counts().head(4).index
    figures = [
        ("1. Does hype fade?", hype_curve(paths)),
        ("2. Strategy vs the market", equity(curves)),
        ("3. Trade results", histogram(trades)),
        ("4. Which stocks worked", by_ticker(trades)),
    ] + [(f"Example: {t}", ticker_chart(t, feats[t], trades, C.SIGNAL["attn_z"])) for t in top]

    notes = f"""
<p><b>Signal.</b> A stock is flagged on day t when, compared with the previous {C.SIGNAL['lookback']} trading days,
its English Wikipedia page views are at least {C.SIGNAL['attn_z']} standard deviations above normal (log scale),
its trading volume is at least {C.SIGNAL['vol_ratio']}x normal, and it rose at least {C.SIGNAL['min_return']:.0%} that day.
Wikipedia views are a free, public proxy for retail attention.</p>
<p><b>Trade.</b> Buy at the next day's open (so no future information is used). Sell a third at
+15%, +30% and +50%; sell everything if the price falls 15% below entry; sell what is left after
{C.EXIT['max_days']} trading days. Costs of {C.COST:.1%} per side. Each trade uses {C.POSITION_SIZE:.0%} of the portfolio.
When a stop and a target are touched on the same day, the stop is assumed to come first (conservative).</p>
<p><b>Limits.</b> The stock list was chosen today, so it only includes companies that still trade
(survivorship bias). Daily prices cannot show intraday order. Shorting costs and borrow availability
are ignored in the fade test. Past results do not predict future returns. This is research, not
investment advice, and the project never promotes or posts about stocks.</p>"""

    OUT.mkdir(exist_ok=True)
    trades.to_csv(OUT / "trades.csv", index=False)
    comparison.to_csv(OUT / "strategy_comparison.csv", index=False)
    build(OUT / "dashboard.html", kpis, figures, comparison, trades, notes)
    if "--images" in sys.argv:          # static PNGs for the GitHub README (needs kaleido + Chrome)
        docs = ROOT / "docs"
        docs.mkdir(exist_ok=True)
        names = ["hype_curve", "equity_vs_sp500", "trade_results", "by_stock"]
        for name, (_, fig) in zip(names, figures):
            fig.write_image(docs / f"{name}.png", width=1100, height=fig.layout.height or 420, scale=2)
        if "GME" in feats:
            ticker_chart("GME", feats["GME"], trades, C.SIGNAL["attn_z"]).write_image(
                docs / "example_gme.png", width=1100, height=560, scale=2)
        print(f"Images saved in {docs}")
    print(comparison.to_string(index=False))
    print(f"\nDashboard: {OUT / 'dashboard.html'}")


if __name__ == "__main__":
    main(refresh="--refresh" in sys.argv)
