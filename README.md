# Hype Tracker: can you profit from retail hype before it fades?

**A Halcyon Research project**

When a stock suddenly goes viral, newer traders pile in and the price spikes. The idea behind this
project: **buy the spike, sell in steps on the way up, and get out before the speculation unwinds.**

This repository tests that idea on real data. It measures retail attention with daily Wikipedia page
views, detects "hype spikes" in 29 heavily traded retail-favourite stocks from 2019 to 2026, and
backtests several ways of trading them against simply holding the S&P 500.

**Short answer:** hype does fade, but by the time it is visible most of the move has already
happened. None of the strategies tested beat the S&P 500. Extreme volume spikes tend to mark the
top, and **shorting** them looked very strong on the original 29 stocks, but on a scan of 3,190
US-listed companies that edge mostly disappeared: it was largely a meme-stock effect. Only the very
largest spikes (volume above 25x normal) still showed a modest edge, which now needs a live test.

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

### 4. Shorting extreme spikes looked great, until it was tested more widely

Rules chosen on 2019–2022 only: short at the next open when volume is at least 15x normal, cover at
−50%, stop at +25%, at most 10 days (0.2% costs per side, 20%/year borrow cost). On the 29 original
stocks it won 84% of the time in the 2023–2026 test period (+13.8% per trade), beat 100% of
random-day placebo runs, and 99% of 162 nearby settings were profitable.

The fair test was to apply the **same fixed rule** to every US-listed company with a Wikipedia page
(3,190 from Wikidata; 1,324 with enough data), excluding the original 29:

| Shorting rule, same exits | Trades | Win rate | Avg trade | 95% range of avg |
|---|---|---|---|---|
| Original 29 stocks, volume > 15x | 23 | 74% | +13.8% | +2.6% to +25.2% |
| **123 new stocks, volume > 15x** | 208 | 50% | **+1.4%** | −1.7% to +4.5% |
| New stocks, random days (placebo) | – | – | −1.9% | – |
| New stocks, volume > 5x | 788 | 46% | −1.2% | −2.3% to 0.0% |
| New stocks, volume > 10x | 344 | 47% | −0.9% | −3.1% to +1.3% |
| New stocks, volume > 25x | 114 | 55% | +5.3% | +0.6% to +9.9% |

- **The headline result did not generalise.** On new stocks the 15x rule is close to a coin flip, and
  as a portfolio (10% per trade) it made +7.0%/year with a −32% worst drop, against +14.8%/year for
  the S&P 500.
- **A weaker, real-looking pattern remains:** the bigger the volume spike, the better the short,
  step by step, and the 25x group was positive in both 2019–22 (+6.5%, 68 trades) and 2023–26
  (+4.8%, 44 trades) across 76 different stocks. But this threshold was picked **after** seeing the
  results, so it has to be confirmed on new data before it means anything.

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
- **Daily data** cannot show the order of moves within a day. Short trades include a flat 20%/year
  borrow cost, but hard-to-borrow fees on hyped stocks can be far higher, and some cannot be shorted
  at all.
- **The wide scan** only includes companies that are listed today and have an English Wikipedia page,
  so it still misses delisted stocks.

## Next steps

1. **Paper-trade the 25x-volume short signal live** for several months: the only honest test of a
   threshold chosen after looking at the data.
2. **Add delisted stocks** to the wide scan to remove survivorship bias.
3. **Catch hype earlier:** use the acceleration of attention before the big price move.

## Run it yourself

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python run.py              # downloads data, backtests, builds output/dashboard.html
.venv/bin/python analyze.py          # what predicts winning trades + robustness checks
.venv/bin/python run.py --images     # also re-exports the README charts (needs Google Chrome)
.venv/bin/python experiments.py      # strategy variants: choose on 2019-22, test on 2023-26
.venv/bin/python download_wide.py    # wide scan data: ~3,200 US stocks (about 2 hours, resumable)
.venv/bin/python wide_test.py        # fixed short rule on the wide scan, placebo, dose-response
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
| `experiments.py` | Strategy variants with a train/test split |
| `download_wide.py` | Builds the wide universe from Wikidata and downloads its data |
| `wide_test.py` | Tests the fixed short rule on stocks it was not designed on |

## Authors

Vasileios Orfanos, BSc International Economics and Management, Bocconi University.
