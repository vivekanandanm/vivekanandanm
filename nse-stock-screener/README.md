# NSE Stock Screener (Nifty 500)

A Python screener for NSE-listed stocks (Nifty 500 universe) built on
[yfinance](https://github.com/ranaroussi/yfinance). Not financial advice —
purely a technical shortlisting tool.

## Setup

```bash
cd nse-stock-screener
pip install -r requirements.txt
```

All commands below assume you're running them from inside this
`nse-stock-screener/` directory.

## Usage

### Daily mode (default)

Scans the Nifty 500 universe for stocks where:

- Yesterday's volume > 1.5x the 20-day average volume
- Price is between ₹50 and ₹5000
- ATR(14) / price > 1.5%
- Close is above both the 20-day and 50-day SMA
- RSI(14) is between 40 and 70
- 5-day return beats the Nifty 50's 5-day return

```bash
python main.py
```

### Weekly mode

Same universe, weekly timeframe:

- Weekly 20 SMA > weekly 200 SMA
- Weekly volume > 20-week average volume
- Weekly RSI(14) between 45 and 65

```bash
python main.py --weekly
```

### Gap check mode

Re-filters a previously saved shortlist CSV by opening gap, keeping only
stocks that gapped between -3% and +5%. Meant to be run around 9:20 AM IST,
shortly after the market opens, to drop names that gapped too far overnight.

```bash
# uses the most recently saved shortlist in output/
python main.py --gapcheck

# or target a specific shortlist file
python main.py --gapcheck output/daily_shortlist_2026-08-03_1530.csv
```

### Other options

```bash
python main.py --limit 50            # scan only the first 50 symbols (fast smoke test)
python main.py --universe-file my_list.csv   # use your own symbol list (needs a 'Symbol' column)
python main.py --refresh-universe    # force re-download of the Nifty 500 list from NSE
```

## Output

Each run prints a ranked table to the terminal and saves a date/time-stamped
CSV under `output/` (e.g. `output/daily_shortlist_2026-08-03_1530.csv`).
Daily-mode results are ranked by relative strength vs. the Nifty 50; weekly
results by volume surge; gap-check results by gap %.

## Nifty 500 universe list

Symbols are resolved in this order:

1. `--universe-file`, if supplied.
2. A local cache (`data/nifty500_cache.csv`), if less than 30 days old.
3. A live download of the official list from NSE archives.
4. `data/nifty500_fallback.csv` — a **bundled sample** of well-known
   NSE large/mid-cap symbols, used only if the live download fails (no
   internet, or NSE blocking the request). It is **not a complete or
   guaranteed up-to-date Nifty 500 list** — for accuracy, let the live
   download succeed, or pass `--universe-file` pointing at a fresh copy of
   NSE's official CSV.

## Notes & limitations

- yfinance tickers use the `.NS` suffix for NSE (e.g. `RELIANCE.NS`); the
  screener adds this automatically — universe files should list bare
  symbols (`RELIANCE`, not `RELIANCE.NS`).
- Symbols with missing, delisted, or insufficient history are skipped with a
  logged warning rather than crashing the run.
- Weekly mode requires ~4 years of history (200 weeks) per stock to compute
  the 200-week SMA; newer listings will be skipped.
- Gap-check mode relies on yfinance's daily bar for "today", which is
  populated once the market opens; running it too early may show stale data
  for some symbols.
