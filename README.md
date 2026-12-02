# Monte Carlo Simulation and Downside Risk Analysis of Apple Inc. (AAPL)

An educational quantitative finance research project. It uses **Geometric Brownian Motion (GBM)** and **Monte Carlo simulation** to estimate the one-year distribution of outcomes and the downside risk (VaR, CVaR, drawdowns) of a **$10,000 investment in Apple Inc. (NASDAQ: AAPL)**.

> All forward-looking figures are outputs of a model calibrated to historical data. They are not forecasts and not investment advice.

## Project objective

The project answers one question: *if Apple's returns over the next 252 trading days behave like a GBM with the drift and volatility observed over the last five years, what range of outcomes, and how much downside risk, should a $10,000 investor expect?*

| Setting | Value |
|---|---|
| Stock | Apple Inc. (AAPL) |
| Initial investment | $10,000 |
| Horizon | 252 trading days (1 year) |
| Simulations | 10,000 paths, fixed seed 42 |
| Historical data | Yahoo Finance, AAPL (NASDAQ) Historical Data page, CSV downloaded manually: 1,255 daily raw closes (not dividend-adjusted), 2 Dec 2021 – 2 Dec 2026 |
| Model | Geometric Brownian Motion |

## Research methodology

1. **Data.** The published results use `data/aapl_history.csv`, a CSV of daily prices for Apple Inc. (AAPL, NASDAQ) **downloaded manually from Yahoo Finance's Historical Data page**. It covers 2 December 2021 – 2 December 2026, 1,255 trading days. The model uses the **raw closing price (not dividend-adjusted)**, so returns are price returns with dividends excluded; no stock split falls in the window. The dataset was **not** retrieved with yfinance. Before use, the file was verified: every close lies within its high–low range, the dates follow the NYSE calendar, and a sample of closes matched independently published values. See `data/aapl_history_metadata.json`. The notebook can also refresh the data automatically (yfinance, then Yahoo Finance's v8 chart endpoint, with verification), but that route was not used for the published results.
2. **Historical analysis.** Compute daily log returns, the annualised mean log return (×252), annualised volatility (×√252), the GBM drift μ = mean log return + σ²/2, CAGR, maximum drawdown, and skewness/kurtosis to test the normality assumption.
3. **Model.** Simulate GBM with the exact update `S(t+1) = S(t)·exp[(μ − σ²/2)Δt + σ√Δt·Z]`, Δt = 1/252, using a vectorised NumPy implementation.
4. **Validation.** Nine automated tests with known answers (zero-volatility case, seed reproducibility, theoretical moments, parameter recovery and annualisation, VaR/CVaR on a known distribution, VaR/CVaR against closed-form GBM, maximum drawdown on known series, data-retrieval parser and verification). The Monte Carlo estimates are also compared with closed-form GBM results.
5. **Risk analysis.** Expected and median terminal price, expected value and return, probabilities of a loss / a loss above 10% / a loss above 20%, 95% and 99% VaR, 95% CVaR (Expected Shortfall) and simulated maximum drawdowns. VaR and CVaR use one **loss-based convention** (L = V₀ − V_T, positive = loss). Monte Carlo standard errors and a drift-sensitivity analysis are included.
6. **Reporting.** The notebook saves every number to `results/metrics.json` and every chart to `results/charts/`. `build_report.py` creates the PDF report **only** from those files, so the report always matches the notebook.

## Repository structure

```
monte-carlo-risk-portfolio/
├── README.md                 # this file
├── requirements.txt          # Python dependencies
├── monte_carlo_aapl.ipynb    # main deliverable: the full analysis with explanations
├── build_report.py           # builds research_report.pdf from the notebook's saved results
├── research_report.pdf       # 5–8 page research report (generated)
├── data/
│   └── README.md             # data source, retrieval and verification
├── results/
│   ├── metrics.json          # all numerical results of the last notebook run (generated)
│   └── charts/               # the six charts used in the notebook and report (generated)
└── .gitignore
```

## Technology

Python 3.10+, Jupyter Notebook, NumPy, pandas, Matplotlib and ReportLab (for the PDF). yfinance is needed only for the optional automatic data refresh. The standard-library `statistics.NormalDist` provides the normal CDF and its inverse, so SciPy is not needed.

## Installation

```bash
git clone <your-repo-url> monte-carlo-risk-portfolio   # or download the folder
cd monte-carlo-risk-portfolio
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## How to run

```bash
# 1. Run the whole notebook from top to bottom (interactive)
jupyter notebook monte_carlo_aapl.ipynb        # then: Kernel → Restart & Run All

#    ...or headless, saving the outputs into the notebook:
jupyter nbconvert --to notebook --execute --inplace monte_carlo_aapl.ipynb

# 2. Build the PDF report from the notebook's results
python build_report.py
```

**Data:** the repository ships with the dataset used for the published results (`data/aapl_history.csv`, manually downloaded from Yahoo Finance) and its provenance file. Re-running the notebook reuses this snapshot, so the results are identical. To refresh the data instead, set `FORCE_DOWNLOAD = True` (or remove the CSV). The notebook then retrieves ~5 years of data automatically, with yfinance first and Yahoo Finance's v8 chart endpoint if yfinance fails, verifies it, and saves it with new metadata. Set `END_DATE = "YYYY-MM-DD"` to freeze the estimation window.

**If a refresh fails on both routes** (no internet, firewall, Yahoo rate limit), the notebook stops and reports why each route failed. It never substitutes artificial data.

## Main findings

<!-- FINDINGS:START (generated by build_report.py from results/metrics.json - do not edit by hand) -->
*Notebook run 2 December 2026; data 2 December 2021 to 2 December 2026 (1,255 trading days, retrieved 2 December 2026; source: Yahoo Finance, Apple Inc. (AAPL) Historical Data page (CSV downloaded manually)).*

| Metric | Result (model-based) |
|---|---|
| Annualised volatility σ / GBM drift μ | 28.0% / 19.3% (drift s.e. ±12.5%) |
| Historical maximum drawdown | 33.4% |
| Expected / median value of $10,000 after 1 year | $12,159 / $11,676 |
| Expected one-year return | +21.6% |
| P(loss) / P(loss > 10%) / P(loss > 20%) | 28.8% / 17.5% / 8.7% |
| 95% VaR / 99% VaR (1 year) | $2,628 / $3,778 |
| 95% CVaR (Expected Shortfall) | $3,350 |
| Simulated max drawdown: median path / worst path | 21.8% / 76.2% |
| Zero-drift sensitivity (closed form): P(loss) / 95% VaR | 55.6% / $3,931 (base case: 29.1% / $2,640) |
<!-- FINDINGS:END -->

How to read these findings:
- **Volatility drives the tail-risk measures (VaR, CVaR), and the drift drives the upside measures** (expected return, probability of loss). Volatility is estimated precisely. The drift is not: the 19.3% estimate has a standard error of about 12.5 percentage points (approximate 95% interval −5% to +44%), and with zero drift the probability of loss would be 55.6% rather than about 29%.
- **The mean outcome exceeds the median outcome**, because GBM terminal values are log-normal (right-skewed).
- **Apple's daily returns are fat-tailed** compared with the normal distribution GBM assumes, and their volatility varies over time. Normal shocks with constant volatility can therefore understate extreme downside risk, especially at 99% and in turbulent periods. This is not guaranteed in every scenario, so the VaR and CVaR are model-based estimates, not bounds.

## Limitations

- **Constant volatility.** GBM ignores volatility clustering and crisis regimes.
- **Normal log returns.** The model ignores the fat tails and skewness visible in the data, so extreme losses are under-represented.
- **No jumps.** Earnings gaps and crashes are not modelled explicitly.
- **Parameter uncertainty.** μ in particular is estimated imprecisely and depends on the chosen window.
- **Scope.** One stock, buy-and-hold, no costs, taxes, FX or diversification.
- **Model output, not a forecast.** Monte Carlo precision (10,000 paths) is not the same as accuracy.

The notebook (Section 10) and the report (Section 8) discuss each of these.

## References (selection)

Black, F. and Scholes, M. (1973) 'The pricing of options and corporate liabilities', *Journal of Political Economy*, 81(3), pp. 637–654.
Glasserman, P. (2003) *Monte Carlo Methods in Financial Engineering*. New York: Springer.
Hull, J.C. (2022) *Options, Futures, and Other Derivatives*. 11th edn. Harlow: Pearson.
Jorion, P. (2007) *Value at Risk*. 3rd edn. New York: McGraw-Hill.
Rockafellar, R.T. and Uryasev, S. (2000) 'Optimization of conditional value-at-risk', *Journal of Risk*, 2(3), pp. 21–41.

The full Harvard-style reference list is in the notebook (Section 12) and the report.

---
*Author: Ronit Rana. Educational project; not investment advice.*
