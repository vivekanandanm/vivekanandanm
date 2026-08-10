"""yfinance data fetching helpers with chunking and error handling."""
import logging
import time

import yfinance as yf

logger = logging.getLogger(__name__)

CHUNK_SIZE = 100


def fetch_history(symbols: list, period: str = "1y", interval: str = "1d", pause: float = 1.0) -> dict:
    """Downloads OHLCV history for bare NSE symbols (appends .NS internally).

    Returns a dict of symbol -> DataFrame, containing only symbols for which
    usable data was returned. Symbols with missing/empty data are skipped
    and logged, never raise.
    """
    tickers = [f"{s}.NS" for s in symbols]
    data = {}
    failed = []

    for i in range(0, len(tickers), CHUNK_SIZE):
        chunk = tickers[i : i + CHUNK_SIZE]
        try:
            raw = yf.download(
                chunk,
                period=period,
                interval=interval,
                group_by="ticker",
                threads=True,
                progress=False,
                auto_adjust=False,
            )
        except Exception as e:
            logger.warning("Chunk download failed for %d symbols: %s", len(chunk), e)
            failed.extend(t.replace(".NS", "") for t in chunk)
            continue

        for ticker in chunk:
            symbol = ticker.replace(".NS", "")
            try:
                df = raw if len(chunk) == 1 else raw[ticker]
                df = df.dropna(how="all")
                if df.empty or "Close" not in df.columns or df["Close"].dropna().empty:
                    failed.append(symbol)
                    continue
                data[symbol] = df
            except Exception:
                failed.append(symbol)

        if i + CHUNK_SIZE < len(tickers):
            time.sleep(pause)

    if failed:
        preview = ", ".join(failed[:20])
        more = f" (+{len(failed) - 20} more)" if len(failed) > 20 else ""
        logger.info("No usable data for %d/%d symbols: %s%s", len(failed), len(tickers), preview, more)

    return data


def fetch_index(symbol: str = "^NSEI", period: str = "3mo", interval: str = "1d"):
    """Downloads index history (e.g. Nifty 50). Raises on failure/empty data - callers should handle."""
    df = yf.download(symbol, period=period, interval=interval, progress=False, auto_adjust=False)
    if df is None or df.empty:
        raise ValueError(f"No data returned for index {symbol}")
    return df
