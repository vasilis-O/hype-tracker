# Hype Tracker: can you profit from retail hype before it fades?

When a stock suddenly goes viral, newer traders pile in and the price spikes. The idea behind this
project: **buy the spike, sell in steps on the way up, and get out before the speculation unwinds.**

This repository tests that idea on real data. It measures retail attention with daily Wikipedia page
views, detects "hype spikes" in 29 heavily traded retail-favourite stocks from 2019 to 2026, and
backtests several ways of trading them against simply holding the S&P 500.

**Short answer:** hype does fade, but by the time it is visible most of the move has already
happened. None of the strategies tested beat the S&P 500. One finding held up on unseen data:
**extreme volume spikes mark the top** (10–17% win rate).

> Research and education only. This is not investment advice, and the project never posts about or
> promotes stocks.

---

## Key findings

### 1. Hype arrives late, then fades for the typical stock

![Price around 184 hype spikes](docs/hype_curve.png)

- By the spike day, the typical stock has already risen about 40% in two weeks.
- After the spike, the **median** stock drifts about 10% lower over 30 trading days.
- The **average** looks better only because of a few enormous squeezes (such as GameStop in January
  2021). Most traders experience the median, not the average.

### 2. Trading the spike does not beat the market

![Strategy vs S&P 500](docs/equity_vs_sp500.png)

| Strategy (2019–2026, 0.2% costs per side) | Trades | Win rate | Avg trade | Median trade | Per year |
|---|---|---|---|---|---|
| Ladder: sell 1/3 at +15/+30/+50%, stop −15%, max 20 days | 165 | 32% | −2.6% | −15.3% | −6.0% |
| Buy the spike, sell after 5 days | 150 | 42% | −0.8% | −3.6% | −2.7% |
| Buy the spike, sell after 20 days | 137 | 40% | +5.9% | −7.9% | +3.1% |
| Fade: short the spike, cover after 10 days | 144 | 60% | −3.2% | +3.2% | −14.9% |
| S&P 500 buy and hold | – | – | – | – | **+15.3%** |

Shorting the spike wins 60% of the time but still loses money: the rare squeeze wipes out many small
gains. Buying and holding for 20 days has a positive average but a negative median, which is the
signature of a lottery ticket.

### 3. The more extreme the frenzy, the worse it is to buy

![Extreme volume spikes](docs/volume_finding.png)

Of six spike features tested, trading volume separated winners from losers most clearly. The cut-off
(volume above 15.5x normal) was chosen using **2019–2022 only** and then tested on **2023–2026**, data it
had never seen. Extreme-volume spikes won 17% of the time in the first period and **10%** in the test
period, against 38–40% for the others. How far attention rose above normal made no difference.

### What a trade looks like

![GameStop example](docs/example_gme.png)

---

## How it works

| Step | Method |
|---|---|
| **Attention** | Daily English Wikipedia page views per company (free, public, available since 2015). |
| **Hype spike on day t** | Views ≥ 3 standard deviations above the previous 60 days (log scale), volume ≥ 3x its 60-day median, and the stock up ≥ 8% that day. |
| **Entry** | Next day's open, so no future information is used. |
| **Exit (ladder)** | Sell a third at +15%, +30% and +50%; stop-loss at −15%; sell the rest after 20 trading days. If a stop and a target are touched on the same day, the stop is assumed first (conservative). |
| **Portfolio** | 10% of capital per trade, 0.2% cost per side, starting capital 10,000. |
| **Robustness** | Out-of-sample test (learn on 2019–22, test on 2023–26) and a bootstrap of the average trade (95% range: −5.3% to +0.1%). |

## Limits

- **Survivorship bias:** the stock list was chosen today, so delisted companies (for example Bed Bath
  & Beyond and Nikola) are missing. Most collapsed after their hype, so including them would likely make
  buying hype look worse.
- **Hindsight in stock selection:** these are stocks known today for being hyped. A fairer test scans
  all small caps.
- **Small, clustered sample:** 165 trades, a quarter of them in just five months (22 in January–February
  2021 alone), so the trades are not independent.
- **Wikipedia is a proxy** for social-media attention, not a direct measure.
- **Daily data** cannot show the order of moves within a day; shorting costs are ignored.

## Next steps

1. **Catch hype earlier:** use the acceleration of attention before the big price move.
2. **Fade only extreme-volume spikes**, with a stop to cap squeeze losses.
3. **Scan a wide, unbiased universe**, including delisted stocks.
4. **Paper-trade the signals live** for several months before risking any money.

## Run it yourself

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py              # downloads data, backtests, builds output/dashboard.html
.venv/bin/python analyze.py          # what predicts winning trades + robustness checks
.venv/bin/python run.py --images     # also re-exports the README charts (needs Google Chrome)
```

Open `output/dashboard.html` for the full interactive dashboard. All settings (stock list, spike
thresholds, exit ladder, costs) are in [`hype/config.py`](hype/config.py).

| File | Purpose |
|---|---|
| `hype/config.py` | All settings |
| `hype/data.py` | Downloads prices (Yahoo Finance) and Wikipedia page views, cached in `data/` |
| `hype/signals.py` | Attention z-score, volume ratio, spike detection |
| `hype/backtest.py` | Trade simulation and portfolio equity curve |
| `hype/dashboard.py` | Interactive HTML dashboard |
| `run.py` | Runs the full pipeline |
| `analyze.py` | Feature analysis, out-of-sample test, bootstrap |

## Authors

Vasileios Orfanos, BSc International Economics and Management, Bocconi University.
