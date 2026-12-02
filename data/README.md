# Data

This folder holds the only market-data input to the project: Apple Inc. (AAPL) daily closing prices for the last five years.

## Current dataset (used for the published results)

`aapl_history.csv` holds daily data for **Apple Inc. (AAPL, NASDAQ)** from 2 December 2021 to 2 December 2026, 1,255 trading days. **Source:** Yahoo Finance, AAPL Historical Data page (https://finance.yahoo.com/quote/AAPL/history). **Collection method:** CSV downloaded manually from that page. It was not retrieved by the notebook or with yfinance. **Price field:** the raw closing price (`Close`, not dividend-adjusted). The file as supplied has columns `Date`, `High`, `Low` and `Close`. The model uses only `Close`, while `High` and `Low` were used to verify the closes. No split falls in the window, so returns are correct price returns, but dividends are excluded. Yahoo's page also offers an adjusted close, which would give total returns.

Before use, the file was checked:
- every close lies within its high–low range;
- there are no duplicates, missing values or weekend rows;
- US market holidays are absent;
- 17 closes match independently published values.

The checks and the full provenance are recorded in `aapl_history_metadata.json`. Its `retrieved_utc` field records when the downloaded file was provided to the project (2 December 2026); the exact download time was not recorded.

## Refreshing the data

| File | Created by | Contents |
|---|---|---|
| `aapl_history.csv` | currently: manual CSV download from Yahoo Finance (see above); after a refresh: the notebook | `Date` plus `Close` (current) or `Adj Close` (refreshed) |
| `aapl_history_metadata.json` | currently: written for the manual download; after a refresh: the notebook | Source, timestamp (UTC), adjustment status, verification results |

### How the notebook retrieves data (fully programmatic)

1. **Saved snapshot.** If `data/aapl_history.csv` exists and `FORCE_DOWNLOAD = False`, it is reused, so the published results can be reproduced exactly.
2. **yfinance** (first choice): `yf.Ticker("AAPL").history(..., auto_adjust=True)`. The close is adjusted for splits and dividends.
3. **Yahoo Finance v8 chart endpoint** (if yfinance fails or its data fail verification):
   `https://query2.finance.yahoo.com/v8/finance/chart/AAPL?period1=…&period2=…&interval=1d&events=div,split&includeAdjustedClose=true`
   This route needs only the Python standard library. It uses the `adjclose` series, which is also adjusted for splits and dividends.
4. **Verification** runs before any download is accepted. The checks are:
   - dates strictly increasing with no duplicates;
   - all prices positive, with at most 1% missing;
   - no calendar gap longer than 5 days;
   - no daily move with |log return| ≥ 0.35, which would indicate an unadjusted split;
   - an observation count within ±10% of 252 per year;
   - first and last dates within 7 days of the requested window.

   A download that fails any check is rejected and the next route is tried. If a download includes a live, not-yet-closed session for today, that observation is dropped.
5. **If every route fails**, the notebook stops and reports why each route failed. It **never** generates or substitutes artificial prices.

The saved snapshot is verified again every time it is loaded.

### Offline alternative

On a machine with no access to Yahoo Finance, you can place a file at `data/aapl_history.csv` yourself. It needs a `Date` column and an `Adj Close` column (`Adj_Close`, `AdjClose` or `adj_close` are also accepted). The same verification applies. If there is no metadata file, the source is labelled "CSV supplied without metadata file", and the file's modification time is used as the retrieval date.

### Notes on adjusted prices

Adjusted closing prices are back-adjusted for stock splits and cash dividends, so returns computed from them are **total returns** (dividends reinvested). The two routes can differ in the last decimal places, because each provider applies adjustments slightly differently. Whenever a new dividend is paid, all earlier adjusted prices are rescaled slightly. Keep the snapshot used for any published results.
