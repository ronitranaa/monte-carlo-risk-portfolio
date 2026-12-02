"""Build research_report.pdf from the results of an executed notebook run.

The report reads ONLY results/metrics.json and the charts in results/charts/, which
monte_carlo_aapl.ipynb writes. Every number in the PDF therefore comes from the
notebook run; no figures are typed into this file.

Usage (after running the notebook from top to bottom):
    python build_report.py
"""
from __future__ import annotations

import io
import json
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parent
METRICS = ROOT / "results" / "metrics.json"
CHARTS = ROOT / "results" / "charts"
OUTPUT = ROOT / "research_report.pdf"
TITLE = "Monte Carlo Simulation and Downside Risk Analysis of Apple Inc. (AAPL)"
AUTHOR = "Ronit Rana"
REQUIRED_CHARTS = ["01_historical_price.png", "02_historical_return_distribution.png",
                   "03_simulated_price_paths.png", "05_simulated_return_distribution.png",
                   "06_var_cvar.png"]

# ----------------------------------------------------------------------------- checks
if not METRICS.exists():
    sys.exit("results/metrics.json not found. Run monte_carlo_aapl.ipynb from top to bottom first.")
R = json.loads(METRICS.read_text(encoding="utf-8"))
if not R.get("validation_passed"):
    sys.exit("The notebook's validation tests did not all pass; refusing to build the report.")
missing = [c for c in REQUIRED_CHARTS if not (CHARTS / c).exists()]
if missing:
    sys.exit(f"Missing charts {missing}. Re-run the notebook.")

S, D, H, M = R["settings"], R["data"], R["historical"], R["model"]
SIM, CF, SE, PCT = R["simulation"], R["closed_form"], R["mc_standard_errors"], R["terminal_percentiles"]
V0 = S["initial_investment"]
N_TESTS = {8: "eight", 9: "nine", 10: "ten"}.get(len(R["validation_tests"]), str(len(R["validation_tests"])))

# ----------------------------------------------------------------------------- fonts
# DejaVu fonts ship with Matplotlib, so they are available wherever the notebook runs.
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
try:
    for name, file in [("Serif", "DejaVuSerif.ttf"), ("Serif-Bold", "DejaVuSerif-Bold.ttf"),
                       ("Serif-Italic", "DejaVuSerif-Italic.ttf"),
                       ("Sans", "DejaVuSans.ttf"), ("Sans-Bold", "DejaVuSans-Bold.ttf")]:
        pdfmetrics.registerFont(TTFont(name, str(FONT_DIR / file)))
    pdfmetrics.registerFontFamily("Serif", normal="Serif", bold="Serif-Bold",
                                  italic="Serif-Italic", boldItalic="Serif-Bold")
    BODY, BOLD, SANS, SANSB = "Serif", "Serif-Bold", "Sans", "Sans-Bold"
except Exception:  # fall back to built-in fonts (Greek letters may not render)
    BODY, BOLD, SANS, SANSB = "Times-Roman", "Times-Bold", "Helvetica", "Helvetica-Bold"

INK, MUTED, RULE = colors.HexColor("#191919"), colors.HexColor("#555555"), colors.HexColor("#cccccc")
st = {
    "title": ParagraphStyle("title", fontName=SANSB, fontSize=17, leading=22, alignment=TA_CENTER,
                            textColor=INK, spaceAfter=8),
    "meta": ParagraphStyle("meta", fontName=SANS, fontSize=9.5, leading=13, alignment=TA_CENTER,
                           textColor=MUTED),
    "h1": ParagraphStyle("h1", fontName=SANSB, fontSize=12.5, leading=16, textColor=INK,
                         spaceBefore=12, spaceAfter=5, keepWithNext=1),
    "h2": ParagraphStyle("h2", fontName=SANSB, fontSize=10.5, leading=14, textColor=INK,
                         spaceBefore=7, spaceAfter=3, keepWithNext=1),
    "body": ParagraphStyle("body", fontName=BODY, fontSize=10.2, leading=14.2, alignment=TA_JUSTIFY,
                           textColor=INK, spaceAfter=6),
    "abstract": ParagraphStyle("abstract", fontName=BODY, fontSize=9.8, leading=13.6,
                               alignment=TA_JUSTIFY, leftIndent=0.8 * cm, rightIndent=0.8 * cm,
                               textColor=INK, spaceAfter=6),
    "bullet": ParagraphStyle("bullet", fontName=BODY, fontSize=10.2, leading=14.2, leftIndent=14,
                             bulletIndent=3, alignment=TA_JUSTIFY, textColor=INK, spaceAfter=3),
    "caption": ParagraphStyle("caption", fontName=SANS, fontSize=8.6, leading=11.5, textColor=MUTED,
                              spaceBefore=3, spaceAfter=10),
    "cell": ParagraphStyle("cell", fontName=SANS, fontSize=8.6, leading=11, textColor=INK),
    "cellb": ParagraphStyle("cellb", fontName=SANSB, fontSize=8.6, leading=11, textColor=INK),
    "ref": ParagraphStyle("ref", fontName=BODY, fontSize=9.2, leading=12.6, leftIndent=14,
                          firstLineIndent=-14, spaceAfter=4, textColor=INK),
}


# ----------------------------------------------------------------------------- helpers
def usd(x, d=0):
    return f"{'−' if x < 0 else ''}${abs(x):,.{d}f}"


def pct(x, d=1, sign=False):
    s = f"{x:+.{d}%}" if sign else f"{x:.{d}%}"
    return s.replace("-", "−")


def date_long(iso):
    return datetime.strptime(iso[:10], "%Y-%m-%d").strftime("%d %B %Y").lstrip("0")


def P(text, style="body"):
    return Paragraph(text, st[style])


def bullets(items):
    return [Paragraph(t, st["bullet"], bulletText="•") for t in items]


def figure(file, caption, width_cm=13.0):
    path = CHARTS / file
    img = Image(str(path))
    ratio = img.imageHeight / img.imageWidth
    img.drawWidth, img.drawHeight = width_cm * cm, width_cm * cm * ratio
    return KeepTogether([img, P(caption, "caption")])


def equation(tex, fontsize=12.5):
    """Render a LaTeX-style formula with Matplotlib mathtext and return it as an image."""
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f"${tex}$", fontsize=fontsize, color="#191919")
    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=300, bbox_inches="tight", pad_inches=0.04, transparent=True)
    plt.close(fig)
    buf.seek(0)
    img = Image(buf)
    scale = 72 / 300
    img.drawWidth, img.drawHeight = img.imageWidth * scale, img.imageHeight * scale
    img.hAlign = "CENTER"
    return KeepTogether([Spacer(1, 2), img, Spacer(1, 5)])


def table(rows, col_widths, header=True, align_right_from=1):
    data = [[Paragraph(str(c), st["cellb" if (header and i == 0) else "cell"]) for c in r]
            for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * cm for w in col_widths], hAlign="CENTER")
    style = [
        ("LINEABOVE", (0, 0), (-1, 0), 0.9, INK),
        ("LINEBELOW", (0, -1), (-1, -1), 0.9, INK),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f5f6f8")]),
    ]
    if header:
        style.append(("LINEBELOW", (0, 0), (-1, 0), 0.5, INK))
    t.setStyle(TableStyle(style))
    return t


def on_page(canvas, doc):
    canvas.saveState()
    canvas.setFont(SANS, 7.8)
    canvas.setFillColor(MUTED)
    canvas.drawString(2.2 * cm, 1.2 * cm, f"{TITLE}")
    canvas.drawRightString(A4[0] - 2.2 * cm, 1.2 * cm, f"Page {doc.page}")
    canvas.setStrokeColor(RULE)
    canvas.line(2.2 * cm, 1.5 * cm, A4[0] - 2.2 * cm, 1.5 * cm)
    canvas.restoreState()


# ----------------------------------------------------------------------------- derived values
first, last = date_long(D["first_date"]), date_long(D["last_date"])
retrieved = date_long(D["retrieved_utc"])
run_date = date_long(R["run_timestamp_utc"])
median_value = V0 * SIM["median_terminal_price"] / M["S0"]
sens = R["sensitivity"]
zero_key = next(k for k in sens if k.startswith("μ = 0"))
base_key = next(k for k in sens if "base case" in k)
minus_key = next(k for k in sens if "−" in k)
plus_key = next(k for k in sens if "+" in k)
var_word = ("a loss of at least" if SIM["var_95"] > 0 else "an outcome no better than a gain of")
from_yahoo = D.get("source_type") in ("yfinance", "yahoo_chart_api", "yahoo_manual_csv")
ADJ = bool(D.get("dividend_adjusted", True))
PRICE_DESC = "adjusted daily closing prices" if ADJ else "daily closing prices (not dividend-adjusted)"
source_label = ({"yfinance": "Yahoo Finance via the open-source yfinance library",
                 "yahoo_chart_api": "Yahoo Finance's public v8 chart data endpoint (adjusted close)",
                 "yahoo_manual_csv": "Yahoo Finance's Apple Inc. (AAPL, NASDAQ) Historical Data page, as a "
                                     "manually downloaded CSV file"}
                .get(D.get("source_type")) if from_yahoo
                else D.get("source", "a user-supplied CSV file"))

# ----------------------------------------------------------------------------- content
story = []
story += [
    Spacer(1, 0.3 * cm),
    P(TITLE, "title"),
    P(f"{AUTHOR} &nbsp;·&nbsp; Educational quantitative finance research project", "meta"),
    P(f"Data: AAPL {'adjusted ' if ADJ else ''}daily closing prices, {first} to {last} (obtained {retrieved}) "
      f"&nbsp;·&nbsp; Notebook run: {run_date}", "meta"),
    Spacer(1, 0.4 * cm),
    P("Abstract", "h2"),
    P(
        f"This study estimates the one-year distribution of outcomes and the downside risk of a "
        f"{usd(V0)} investment in Apple Inc. (AAPL). Using {D['n_prices']:,} {PRICE_DESC} "
        f"from {first} to {last}, we estimate an annualised volatility of {pct(M['sigma'])} "
        f"and a Geometric Brownian Motion (GBM) drift of {pct(M['mu'])}, and simulate "
        f"{S['n_simulations']:,} price paths over {S['horizon_trading_days']} trading days. Under the "
        f"calibrated model, the expected investment value is {usd(SIM['expected_investment_value'])} "
        f"(expected return {pct(SIM['expected_return'], sign=True)}), the median value is "
        f"{usd(median_value)}, and the probability of a loss is {pct(SIM['prob_loss'])}. The one-year "
        f"95% Value at Risk is {usd(SIM['var_95'])} ({pct(SIM['var_95'] / V0)} of the investment), "
        f"the 99% VaR is {usd(SIM['var_99'])} and the 95% Conditional VaR (Expected Shortfall) is "
        f"{usd(SIM['cvar_95'])}. Monte Carlo estimates agree with closed-form GBM values to within "
        f"sampling error, and {N_TESTS} validation tests confirm the implementation. However, the drift "
        f"is estimated with a standard error of about {pct(H['se_mean_log_annual'])}, and the "
        f"historical returns show fat tails (excess kurtosis {H['excess_kurtosis']:.2f}), which GBM "
        f"does not capture. The results are therefore model-based scenarios, not forecasts. The "
        f"expected-return figures are highly uncertain, and normal shocks with constant volatility can "
        f"understate extreme losses, although not necessarily in every scenario.", "abstract"),
]

story += [P("1. Introduction", "h1"), P(
    "Monte Carlo simulation is one of the main tools of quantitative risk management. When the "
    "distribution of a future outcome is hard to derive analytically, it can be approximated by "
    "simulating a large number of random scenarios from a model and studying the results "
    "(Boyle, 1977; Glasserman, 2003). This report applies the technique to the simplest "
    "realistic investment problem: buying a single stock and holding it for one year."),
    P("The model is Geometric Brownian Motion, the continuous-time process that underlies the "
      "Black–Scholes framework (Black and Scholes, 1973; Hull, 2022). We calibrate it to five "
      "years of Apple's price history and summarise the simulated outcomes with standard "
      "risk measures: the probability of loss, Value at Risk (VaR) and Conditional Value at Risk "
      "(CVaR) (Jorion, 2007; Rockafellar and Uryasev, 2000). We also assess how far the model's "
      "assumptions are supported by the data. The analysis is implemented in a single, "
      "reproducible Jupyter notebook, and every number reported here is produced by that notebook.")]

story += [P("2. Research Objectives", "h1"), P(
    f"The central question is: <i>for a {usd(V0)} investment in AAPL held for "
    f"{S['horizon_trading_days']} trading days, what distribution of outcomes and downside risk "
    f"does a GBM model calibrated to recent history imply?</i> It is broken down into five "
    f"objectives:")]
story += bullets([
    "<b>RQ1</b>: describe Apple's historical return, volatility and drawdown profile;",
    "<b>RQ2</b>: estimate the expected and median terminal price and investment value;",
    "<b>RQ3</b>: estimate the probabilities of any loss, a loss above 10% and a loss above 20%;",
    "<b>RQ4</b>: quantify tail risk with 95%/99% VaR, 95% CVaR and simulated drawdowns;",
    "<b>RQ5</b>: assess how robust these conclusions are to the model's inputs and assumptions.",
])

# --- 3. Data and methodology
story += [P("3. Data and Methodology", "h1"), P("3.1 Data", "h2"), P(
    f"The dataset consists of AAPL {PRICE_DESC}, obtained on {retrieved} from {source_label}. It "
    f"covers {first} to {last} ({D['n_prices']:,} trading days, {D['span_years']:.2f} years). "
    + ("Adjusted prices correct for stock splits and treat dividends as reinvested, so the returns "
       "computed from them are total returns. " if ADJ else
       "No stock split occurred in this window (the verification step would detect one), so raw "
       "closes give correct price returns. Dividends are not included: the returns are price returns, "
       "and the estimated drift understates the total return by roughly Apple's dividend yield (below "
       "1% a year over this period), which is small relative to the drift's standard error. ")
    + (f"{D['verification_note']} " if D.get("verification_note") else "")
    + f"Observations with missing "
    f"or non-positive prices, and duplicate dates, are removed and reported, never filled in. "
    f"For this dataset the cleaning step removed "
    f"{D['cleaning']['dropped_missing_prices']} missing, {D['cleaning']['dropped_non_positive']} "
    f"non-positive and {D['cleaning']['dropped_duplicate_dates']} duplicate observations. The raw "
    f"data snapshot and its retrieval metadata are stored with the project so that the results "
    f"can be reproduced exactly.")]

story += [P("3.2 Historical analysis", "h2"), P(
    "Daily log returns are computed as r<sub>t</sub> = ln(S<sub>t</sub>/S<sub>t−1</sub>). Their "
    "sample mean and standard deviation are annualised with a 252-trading-day convention: the "
    "mean is multiplied by 252 and the standard deviation by √252, because variance grows linearly "
    "with time when returns are independent. Table 1 reports the results.")]
story.append(table([
    ["Statistic", "Value"],
    ["Mean daily log return", f"{H['mean_log_daily']:.5f} ({pct(H['mean_log_daily'], 3)})"],
    ["Daily volatility", f"{H['vol_daily']:.5f} ({pct(H['vol_daily'], 3)})"],
    ["Annualised mean log return (252 × daily mean)", pct(H["mean_log_annual"], 2)],
    ["Annualised volatility σ (√252 × daily std. dev.)", pct(H["vol_annual"], 2)],
    ["GBM drift μ = mean log return + σ²/2", pct(H["mu_annual"], 2)],
    ["Compound annual growth rate", pct(H["cagr"], 2)],
    ["Standard error of annualised mean log return", "±" + pct(H["se_mean_log_annual"], 2)],
    ["Historical maximum drawdown", f"{pct(H['max_drawdown'], 2)} "
     f"({date_long(H['max_drawdown_peak_date'])} → {date_long(H['max_drawdown_trough_date'])})"],
    ["Skewness / excess kurtosis of daily log returns",
     f"{H['skewness']:.3f} / {H['excess_kurtosis']:.3f}"],
    ["Days with |move| > 3σ (observed vs. normal)",
     f"{H['n_3sigma_days']} vs. {H['expected_3sigma_days_normal']:.1f}"],
], [9.5, 6.5]))
story.append(P(f"Table 1. Historical statistics of AAPL daily log returns, {first} to {last}.",
               "caption"))
story.append(figure("01_historical_price.png",
                    f"Figure 1. AAPL daily {'adjusted ' if ADJ else ''}closing price; the shaded area marks the period of "
                    "maximum drawdown."))
story.append(P(
    f"Two empirical observations matter for the modelling. First, the distribution of daily "
    f"returns (Figure 2) has an excess kurtosis of {H['excess_kurtosis']:.2f}, and moves larger "
    f"than three standard deviations occurred on {H['n_3sigma_days']} days, against about "
    f"{H['expected_3sigma_days_normal']:.1f} expected under normality. These fat tails are a "
    f"well-documented stylised fact of asset returns (Mandelbrot, 1963; Cont, 2001). Second, the "
    f"largest single-day moves were {pct(H['worst_day_return'], 2)} "
    f"({date_long(H['worst_day'])}) and {pct(H['best_day_return'], 2, sign=True)} "
    f"({date_long(H['best_day'])}), larger than a normal model with the same volatility would "
    f"make plausible."))
story.append(figure("02_historical_return_distribution.png",
                    "Figure 2. Distribution of daily log returns compared with a normal "
                    "distribution with the same mean and standard deviation."))

story += [P("3.3 Simulation design", "h2"), P(
    f"The simulation starts at the last observed closing price, S<sub>0</sub> = {usd(M['S0'], 2)}, "
    f"and generates {S['n_simulations']:,} independent paths of {S['horizon_trading_days']} daily "
    f"steps (Δt = 1/{S['periods_per_year']}). It uses NumPy's PCG64 generator with fixed seed "
    f"{S['random_seed']}, so the results are fully reproducible. The code is vectorised: a "
    f"{S['n_simulations']:,} × {S['horizon_trading_days']} matrix of standard normal draws is "
    f"converted into log-price increments, cumulatively summed and exponentiated. Before the main "
    f"run, {N_TESTS} validation tests with known answers are applied (notebook Section 6.1). They cover "
    f"the zero-volatility case, seed reproducibility, theoretical moments, parameter recovery and "
    f"annualisation, VaR/CVaR against known and closed-form values, maximum drawdown, and the "
    f"data-retrieval parser. All {N_TESTS} tests passed.")]

# --- 4. Mathematical model
story += [P("4. Mathematical Model", "h1"), P(
    "Under GBM, the stock price S<sub>t</sub> follows the stochastic differential equation")]
story.append(equation(r"dS_t = \mu\, S_t\, dt + \sigma\, S_t\, dW_t"))
story.append(P(
    "where μ is the annualised drift (the expected rate of return), σ the annualised volatility "
    "and W<sub>t</sub> a standard Brownian motion. Applying Itô's lemma to ln S<sub>t</sub> gives "
    "the exact solution over one time step, which is the simulation's update rule:"))
story.append(equation(r"S_{t+\Delta t} = S_t \exp\left[\left(\mu - \dfrac{\sigma^2}{2}\right)\Delta t"
                      r" + \sigma\sqrt{\Delta t}\, Z\right], \qquad Z \sim N(0,1)"))
story.append(P(
    "Because this update is exact, the simulated prices have no discretisation error. The term "
    "−σ²/2 is the <i>volatility drag</i>: the expected log return per year is μ − σ²/2, so the "
    "historical mean log return estimates μ − σ²/2 rather than μ itself. The parameters are "
    "therefore estimated as"))
story.append(equation(r"\hat{\sigma} = s\sqrt{252}, \qquad \hat{\mu} = 252\,\bar{r} + "
                      r"\dfrac{\hat{\sigma}^2}{2}"))
story.append(P(
    "where r̄ and s are the sample mean and standard deviation of daily log returns. Over a "
    "horizon T, ln(S<sub>T</sub>/S<sub>0</sub>) is normally distributed with mean "
    "m = (μ − σ²/2)T and standard deviation σ√T. This yields closed-form benchmarks against "
    "which the simulation is checked: E[S<sub>T</sub>] = S<sub>0</sub>e<super>μT</super>, a median "
    "of S<sub>0</sub>e<super>m</super>, and P(R<sub>T</sub> &lt; x) = Φ((ln(1+x) − m)/(σ√T))."))
story += [P("Risk measures", "h2"), P(
    f"With V<sub>0</sub> = {usd(V0)} and terminal value V<sub>T</sub> = V<sub>0</sub>S<sub>T</sub>/"
    f"S<sub>0</sub>, losses are defined as L = V<sub>0</sub> − V<sub>T</sub>, so that a positive "
    f"number is a loss. The same convention is used for both risk measures:")]
story.append(equation(r"\mathrm{VaR}_\alpha = q_\alpha(L), \qquad "
                      r"\mathrm{CVaR}_\alpha = \mathrm{E}\left[\,L \;|\; L \geq "
                      r"\mathrm{VaR}_\alpha\,\right]"))
story.append(P(
    "VaR is the α-quantile of the loss distribution. CVaR (Expected Shortfall) is the average "
    "loss in the worst (1−α) of scenarios. CVaR is a coherent risk measure (Artzner et al., 1999), "
    "and it replaced VaR in the Basel market-risk framework (Basel Committee on Banking "
    "Supervision, 2019). In the simulation, VaR is the empirical quantile of the simulated losses, "
    "and CVaR is the mean of the losses at or above it. Under GBM both also have closed forms, "
    "with z = Φ<super>−1</super>(1−α) and s = σ√T:"))
story.append(equation(r"\mathrm{VaR}_\alpha = V_0\left(1 - e^{\,m + s z}\right), \qquad "
                      r"\mathrm{CVaR}_\alpha = V_0\left(1 - \dfrac{e^{\mu T}\,\Phi(z - s)}"
                      r"{1-\alpha}\right)"))
story.append(P(
    "Maximum drawdown, MDD = max<sub>t</sub>(1 − S<sub>t</sub>/max<sub>u≤t</sub> S<sub>u</sub>), "
    "is computed for every simulated path. Because it depends on the whole path, it has no "
    "simple closed form (Magdon-Ismail et al., 2004)."))

# --- 5. Simulation results
p = PCT
story += [P("5. Simulation Results", "h1"), P(
    f"Figure 3 shows a sample of the simulated paths together with the median path and the "
    f"5th–95th percentile range across all {S['n_simulations']:,} paths. The range widens with "
    f"the square root of time. Table 2 summarises the distribution of terminal outcomes. The "
    f"distribution is right-skewed: the median terminal price ({usd(SIM['median_terminal_price'], 2)}) "
    f"lies below the mean ({usd(SIM['expected_terminal_price'], 2)}), so the typical investor "
    f"does worse than the average investor.")]
story.append(figure("03_simulated_price_paths.png",
                    f"Figure 3. Monte Carlo GBM price paths: 100 sample paths, median path and "
                    f"5th–95th percentile range across all {S['n_simulations']:,} simulations."))
story.append(table(
    [["Percentile", "Terminal price", "Investment value", "One-year return"]] +
    [[f"{k[1:]}th", usd(v["price"], 2), usd(v["value"]), pct(v["return"], 1, sign=True)]
     for k, v in p.items()],
    [3.5, 4, 4, 4]))
story.append(P(f"Table 2. Percentiles of the simulated one-year outcome for a {usd(V0)} investment.",
               "caption"))
story.append(figure("05_simulated_return_distribution.png",
                    "Figure 4. Distribution of simulated one-year returns; loss outcomes are shown "
                    "in red, and the dotted lines mark the −10% and −20% thresholds."))

# --- 6. Risk metrics
rows = [["Metric", "Monte Carlo", "MC std. error", "GBM closed form"]]
def r_(name, key, f, se=True):
    rows.append([name, f(SIM[key]), f(SE[key]) if (se and key in SE) else "–",
                 f(CF[key]) if key in CF else "path-dependent"])
r_("1. Expected terminal price", "expected_terminal_price", lambda x: usd(x, 2))
r_("2. Median terminal price", "median_terminal_price", lambda x: usd(x, 2))
r_("3. Expected investment value", "expected_investment_value", usd)
r_("4. Expected investment return", "expected_return", lambda x: pct(x, 2))
r_("5. Probability of a loss", "prob_loss", lambda x: pct(x, 2))
r_("6. Probability of losing more than 10%", "prob_loss_gt_10pct", lambda x: pct(x, 2))
r_("7. Probability of losing more than 20%", "prob_loss_gt_20pct", lambda x: pct(x, 2))
r_("8. 95% VaR (one year)", "var_95", lambda x: f"{usd(x)} ({pct(x / V0)})")
r_("9. 99% VaR (one year)", "var_99", lambda x: f"{usd(x)} ({pct(x / V0)})")
r_("10. 95% CVaR (Expected Shortfall)", "cvar_95", lambda x: f"{usd(x)} ({pct(x / V0)})")
r_("11. Maximum simulated drawdown (worst path)", "max_drawdown_worst", lambda x: pct(x))

story += [P("6. Risk Metrics", "h1"), P(
    f"Table 3 reports the eleven required metrics. The Monte Carlo standard error measures only "
    f"the simulation noise from using {S['n_simulations']:,} paths. It does not capture parameter or "
    f"model uncertainty. Wherever a closed-form GBM value exists, the simulated estimate lies close "
    f"to it, which confirms the implementation. The tail measures are the noisiest, because the "
    f"99% VaR is determined by only about 1% of the paths.")]
story.append(KeepTogether([table(rows, [6.4, 3.6, 2.6, 3.6]), P(
    f"Table 3. Return and risk metrics for a {usd(V0)} AAPL investment over "
    f"{S['horizon_trading_days']} trading days ({S['n_simulations']:,} simulations, seed "
    f"{S['random_seed']}). Losses are positive numbers.", "caption")]))
story.append(P(
    f"The 95% VaR of {usd(SIM['var_95'])} means that, under the model, there is a 5% probability "
    f"of {var_word} {usd(abs(SIM['var_95']))} over the year. In that worst 5% of scenarios the "
    f"average loss is {usd(SIM['cvar_95'])} ({pct(SIM['cvar_95'] / V0)}), the 95% CVaR. At 99% "
    f"confidence the VaR rises to {usd(SIM['var_99'])} and the CVaR to {usd(SIM['cvar_99'])}. "
    f"Path risk is substantial even in scenarios that end with a gain: the median simulated path "
    f"has a maximum drawdown of {pct(SIM['max_drawdown_median'])} during the year, 5% of paths "
    f"exceed {pct(SIM['max_drawdown_p95'])}, and the worst of the {S['n_simulations']:,} paths "
    f"falls {pct(SIM['max_drawdown_worst'])} from its peak. That last figure is an extreme order "
    f"statistic and depends on the number of simulations and on the seed."))
story.append(figure("06_var_cvar.png",
                    "Figure 5. Simulated one-year loss distribution (positive = loss) with the 95% "
                    "VaR, 95% CVaR and 99% VaR. The red region is the worst 5% of outcomes."))

sens_intro = [P("Sensitivity to the drift", "h2"), P(
    "Because the drift is estimated imprecisely, Table 4 recomputes the main measures with the "
    "closed-form formulas, varying μ while holding σ fixed.")]
srow = [["Scenario", "Drift μ", "Exp. return", "P(loss)", "P(loss > 20%)", "95% VaR", "95% CVaR"]]
for key, label in [(minus_key, "Historical μ − 1 s.e."), (zero_key, "μ = 0"),
                   (base_key, "Historical μ (base case)"), (plus_key, "Historical μ + 1 s.e.")]:
    v = sens[key]
    srow.append([label, pct(v["Drift μ"]), pct(v["Expected return"], 1, sign=True),
                 pct(v["P(loss)"]), pct(v["P(loss > 20%)"]), usd(v["95% VaR"]), usd(v["95% CVaR"])])
story.append(KeepTogether(sens_intro + [table(srow, [4.4, 1.8, 2.1, 1.7, 2.2, 1.9, 1.9]),
    P("Table 4. Closed-form GBM risk measures under alternative drift assumptions "
      "(σ held at its historical estimate).", "caption")]))

# --- 7. Interpretation
z = sens[zero_key]
story += [P("7. Interpretation", "h1")]
story += bullets([
    f"<b>Central outcome.</b> Calibrated to the {first[-4:]}–{last[-4:]} history, the model implies "
    f"an expected one-year return of {pct(SIM['expected_return'], sign=True)} and a probability of "
    f"loss of {pct(SIM['prob_loss'])}. Both depend mainly on a drift that is uncertain by "
    f"±{pct(H['se_mean_log_annual'])} (one standard error; Merton, 1980; see Section 9).",
    f"<b>Drift dominates the loss probability.</b> With zero drift, the closed-form probability of "
    f"loss would be {pct(z['P(loss)'])} rather than {pct(sens[base_key]['P(loss)'])} "
    f"({pct(SIM['prob_loss'])} in the simulation), and the 95% VaR {usd(z['95% VaR'])} rather than "
    f"{usd(sens[base_key]['95% VaR'])}. The choice of drift matters far more than any Monte Carlo error.",
    f"<b>Volatility dominates tail risk.</b> VaR and CVaR depend mainly on σ = {pct(M['sigma'])}, "
    f"which is estimated far more precisely than μ. Normal shocks and constant volatility can "
    f"underestimate extreme downside risk given Apple's fat tails (Section 3.2), especially at 99% "
    f"and in turbulent periods. This is not guaranteed: a crisis-inclusive σ can overstate calm-period "
    f"risk, and at 95% or over one year a normal model may give similar or larger figures. VaR and "
    f"CVaR are estimates, not bounds.",
    "<b>Mean versus median.</b> The log-normal terminal distribution puts the mean above the median: "
    "a few large gains raise the average, so the typical outcome is more modest.",
    "<b>Model-based, not guaranteed.</b> All probabilities are conditional on the model being "
    "correct; they describe outcomes consistent with its assumptions, not predictions.",
])

# --- 8. Limitations
story += [P("8. Model Limitations", "h1")]
story += bullets([
    "<b>Constant volatility.</b> Real volatility clusters and rises sharply in crises. A single "
    "average σ cannot represent turbulent regimes. GARCH or stochastic-volatility models relax "
    "this assumption.",
    "<b>Normal returns.</b> Normal shocks underweight extreme daily moves (Section 3.2), so extreme "
    "downside risk can be understated, though not in every case; Student-<i>t</i> or bootstrapped "
    "shocks would test this.",
    "<b>No jumps or crashes.</b> Prices in GBM move continuously. Earnings gaps and market-wide "
    "crashes are not modelled explicitly (cf. the jump-diffusion model of Merton, 1976).",
    "<b>Parameter uncertainty.</b> μ and σ are treated as known constants; μ in particular is "
    "highly uncertain and window-dependent (Section 9).",
    "<b>Scope.</b> One stock, buy-and-hold, no transaction costs, taxes, currency effects or "
    "portfolio diversification.",
    "<b>Precision is not accuracy.</b> Ten thousand simulations estimate the <i>model's</i> answer "
    "precisely. They do not make the model correct.",
])

# --- 9. Conclusion
story += [P("9. Conclusion", "h1"), P(
    f"Under the calibrated GBM, the {usd(V0)} investment has an expected value of "
    f"{usd(SIM['expected_investment_value'])}, a {pct(SIM['prob_loss'])} probability of loss, a 95% VaR "
    f"of {usd(SIM['var_95'])} and a 95% CVaR of {usd(SIM['cvar_95'])}, and the implementation is "
    f"validated against known answers and closed-form results. The study's main lesson, however, "
    f"concerns the <b>drift</b>. The estimated μ of {pct(M['mu'])} has a standard error of "
    f"{pct(H['se_mean_log_annual'])}, only {M['mu'] / H['se_mean_log_annual']:.1f} standard errors "
    f"from zero. An approximate 95% confidence interval (μ ± 1.96 s.e.) runs from "
    f"{pct(M['mu'] - 1.96 * H['se_mean_log_annual'], 0)} to "
    f"{pct(M['mu'] + 1.96 * H['se_mean_log_annual'], 0)} a year, because the noise in an average "
    f"return shrinks only with the square root of the sample length. Five years of data therefore "
    f"cannot establish whether Apple's expected return is high, modest or negative. One standard "
    f"error either way moves the expected one-year return from "
    f"{pct(sens[base_key]['Expected return'], sign=True)} to between "
    f"{pct(sens[minus_key]['Expected return'], sign=True)} and "
    f"{pct(sens[plus_key]['Expected return'], sign=True)}. Under zero drift, the probability of loss "
    f"rises from {pct(sens[base_key]['P(loss)'])} to {pct(z['P(loss)'])} and the 95% VaR from "
    f"{usd(sens[base_key]['95% VaR'])} to {usd(z['95% VaR'])} (closed form). The return figures are "
    f"conditional on past growth continuing, not forecasts. The tail figures rest mainly on the "
    f"better-estimated σ, but their normality and constant-volatility assumptions can understate "
    f"extreme losses, though not necessarily in every scenario. Natural extensions are fat-tailed "
    f"shocks, GARCH volatility, VaR backtesting and a multi-asset portfolio.")]

# --- References
story += [P("References", "h1")]
refs = [
    "Artzner, P., Delbaen, F., Eber, J.-M. and Heath, D. (1999) 'Coherent measures of risk', "
    "<i>Mathematical Finance</i>, 9(3), pp. 203–228.",
    "Basel Committee on Banking Supervision (2019) <i>Minimum capital requirements for market "
    "risk</i>. Basel: Bank for International Settlements.",
    "Black, F. and Scholes, M. (1973) 'The pricing of options and corporate liabilities', "
    "<i>Journal of Political Economy</i>, 81(3), pp. 637–654.",
    "Boyle, P.P. (1977) 'Options: a Monte Carlo approach', <i>Journal of Financial Economics</i>, "
    "4(3), pp. 323–338.",
    "Cont, R. (2001) 'Empirical properties of asset returns: stylized facts and statistical "
    "issues', <i>Quantitative Finance</i>, 1(2), pp. 223–236.",
    "Glasserman, P. (2003) <i>Monte Carlo Methods in Financial Engineering</i>. New York: Springer.",
    "Hull, J.C. (2022) <i>Options, Futures, and Other Derivatives</i>. 11th edn. Harlow: Pearson.",
    "Jorion, P. (2007) <i>Value at Risk: The New Benchmark for Managing Financial Risk</i>. 3rd "
    "edn. New York: McGraw-Hill.",
    "Magdon-Ismail, M., Atiya, A.F., Pratap, A. and Abu-Mostafa, Y.S. (2004) 'On the maximum "
    "drawdown of a Brownian motion', <i>Journal of Applied Probability</i>, 41(1), pp. 147–161.",
    "Mandelbrot, B. (1963) 'The variation of certain speculative prices', <i>The Journal of "
    "Business</i>, 36(4), pp. 394–419.",
    "Merton, R.C. (1976) 'Option pricing when underlying stock returns are discontinuous', "
    "<i>Journal of Financial Economics</i>, 3(1–2), pp. 125–144.",
    "Merton, R.C. (1980) 'On estimating the expected return on the market: an exploratory "
    "investigation', <i>Journal of Financial Economics</i>, 8(4), pp. 323–361.",
    "Rockafellar, R.T. and Uryasev, S. (2000) 'Optimization of conditional value-at-risk', "
    "<i>Journal of Risk</i>, 2(3), pp. 21–41.",
    (f"Yahoo Finance ({retrieved[-4:]}) <i>Apple Inc. (AAPL) historical data</i> [Data set: daily prices, "
     f"{first} to {last}{', downloaded manually as CSV' if D.get('source_type') == 'yahoo_manual_csv' else ''}]. "
     f"Available at: https://finance.yahoo.com/quote/AAPL/history (Accessed: {retrieved})." if from_yahoo else
     f"Price data: {D.get('source', 'user-supplied CSV')}, obtained {retrieved}."),
]
if D.get("source_type") == "yfinance":
    refs.insert(0, "Aroussi, R. (n.d.) <i>yfinance: download market data from Yahoo! Finance's API</i> "
                   "[software]. Available at: https://github.com/ranaroussi/yfinance.")
story += [P(r, "ref") for r in refs]

doc = SimpleDocTemplate(str(OUTPUT), pagesize=A4, leftMargin=2.2 * cm, rightMargin=2.2 * cm,
                        topMargin=2.0 * cm, bottomMargin=2.1 * cm, title=TITLE, author=AUTHOR,
                        subject="Monte Carlo GBM risk analysis of AAPL")
doc.build(story, onFirstPage=on_page, onLaterPages=on_page)
print(f"Wrote {OUTPUT.name} from results of notebook run {R['run_timestamp_utc']}.")

# ----------------------------------------------------------------------------- README findings
# Keep the README's "Main findings" block in sync with the same metrics.json.
readme = ROOT / "README.md"
start, end = "<!-- FINDINGS:START", "<!-- FINDINGS:END -->"
if readme.exists():
    text = readme.read_text(encoding="utf-8")
    if start in text and end in text:
        head = text[:text.index(start)]
        header_line = text[text.index(start):].split("\n", 1)[0]
        tail = text[text.index(end):]
        block = "\n".join([
            header_line,
            f"*Notebook run {run_date}; data {first} to {last} ({D['n_prices']:,} trading days, "
            f"{'retrieved' if from_yahoo else 'obtained'} {retrieved}; source: {D.get('source', 'not stated')}).*",
            "",
            "| Metric | Result (model-based) |",
            "|---|---|",
            f"| Annualised volatility σ / GBM drift μ | {pct(M['sigma'])} / {pct(M['mu'])} "
            f"(drift s.e. ±{pct(H['se_mean_log_annual'])}) |",
            f"| Historical maximum drawdown | {pct(H['max_drawdown'])} |",
            f"| Expected / median value of $10,000 after 1 year | {usd(SIM['expected_investment_value'])}"
            f" / {usd(median_value)} |",
            f"| Expected one-year return | {pct(SIM['expected_return'], sign=True)} |",
            f"| P(loss) / P(loss > 10%) / P(loss > 20%) | {pct(SIM['prob_loss'])} / "
            f"{pct(SIM['prob_loss_gt_10pct'])} / {pct(SIM['prob_loss_gt_20pct'])} |",
            f"| 95% VaR / 99% VaR (1 year) | {usd(SIM['var_95'])} / {usd(SIM['var_99'])} |",
            f"| 95% CVaR (Expected Shortfall) | {usd(SIM['cvar_95'])} |",
            f"| Simulated max drawdown: median path / worst path | {pct(SIM['max_drawdown_median'])} / "
            f"{pct(SIM['max_drawdown_worst'])} |",
            f"| Zero-drift sensitivity (closed form): P(loss) / 95% VaR | {pct(z['P(loss)'])} / "
            f"{usd(z['95% VaR'])} (base case: {pct(sens[base_key]['P(loss)'])} / {usd(sens[base_key]['95% VaR'])}) |",
            "",
        ])
        readme.write_text(head + block + tail, encoding="utf-8")
        print("Updated the 'Main findings' section of README.md.")
