"""All the settings for the Hype Tracker in one place.

Change these and re-run `python run.py` to test a different version of the strategy.
"""

START = "2019-01-01"          # first day of data to download
BENCHMARK = "SPY"             # S&P 500 ETF, used as "the market"

# Stocks to scan, with the English Wikipedia article we use to measure attention.
# Redirects are resolved automatically, so the title only has to be close.
UNIVERSE = {
    # Classic 2021 meme stocks
    "GME": "GameStop",
    "AMC": "AMC Theatres",
    "BB": "BlackBerry Limited",
    "KOSS": "Koss Corporation",
    "NOK": "Nokia",
    "CLOV": "Clover Health",
    "TLRY": "Tilray",
    # Retail-favourite growth / story stocks
    "PLTR": "Palantir Technologies",
    "SPCE": "Virgin Galactic",
    "RIVN": "Rivian",
    "LCID": "Lucid Group",
    "NIO": "Nio Inc.",
    "HOOD": "Robinhood Markets",
    "SOFI": "SoFi",
    "COIN": "Coinbase",
    "MSTR": "Strategy (company)",
    "NVAX": "Novavax",
    "PTON": "Peloton Interactive",
    "CVNA": "Carvana",
    "UPST": "Upstart (company)",
    "BYND": "Beyond Meat",
    "OPEN": "Opendoor",
    # AI / space / quantum hype names
    "AI": "C3.ai",
    "SMCI": "Super Micro Computer",
    "IONQ": "IonQ",
    "RKLB": "Rocket Lab",
    "SOUN": "SoundHound AI",
    "DJT": "Trump Media & Technology Group",
    "RDDT": "Reddit",
}

# What counts as a "hype spike" on day t (all measured with data up to day t's close):
SIGNAL = dict(
    lookback=60,        # trading days used to define "normal" attention and volume
    attn_z=3.0,         # Wikipedia views at least 3 standard deviations above normal (log scale)
    vol_ratio=3.0,      # trading volume at least 3x its normal (median) level
    min_return=0.08,    # the stock rose at least 8% that day
)

# How we trade a spike: buy at the NEXT day's open, then sell in chunks ("ladder").
EXIT = dict(
    targets=[0.15, 0.30, 0.50],     # sell when price is +15%, +30%, +50% above entry
    fractions=[1 / 3, 1 / 3, 1 / 3],  # ...selling a third of the position each time
    stop=-0.15,                     # sell everything if price falls 15% below entry
    max_days=20,                    # sell whatever is left after 20 trading days
)

COST = 0.002            # 0.2% per trade side (commission + bid/ask spread + slippage)
POSITION_SIZE = 0.10    # each trade uses 10% of the portfolio
START_CAPITAL = 10_000
