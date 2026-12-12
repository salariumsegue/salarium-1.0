# What the Salarium score contributed

Exploratory analysis, 12 December 2026. This uses historical Liquid-500 research outputs. The universe and the decisions made after viewing these years limit what the results can establish.

## Position sizing

All 139 stock baskets matched between the 0% and 25% score blends in the maximum-diversification strategy with legacy risk scaling. Annualized net return rose from 46.13% to 48.22%, Sharpe moved from 1.2989 to 1.2979 and drawdown deepened from 47.97% to 49.56%. The paired mean net improvement per ten sessions was 7.6 basis points (approximate 95% interval −3.4 to +18.7). Both policies used model selection.

## Ranking

On each rebalance date, rank the 20-session out-of-sample score and future 20-session return among names with available history. Regress each set of ranks on the same ranks of trailing 20-session volatility, 20-session momentum and 252-to-21-session momentum. Correlate the two residuals, then average across dates with equal date weights. This removes linear rank exposures before any portfolio construction. Sector and other nonlinear exposures remain.

| Dates | Rebalances | Raw mean rank correlation | Adjusted mean | Adjusted 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Jan 2021 to May 2026 | 139 | 0.01071 | 0.00171 | −0.01181 to 0.01523 |
| Jan 2024 onward | 62 | 0.04931 | 0.00873 | −0.01281 to 0.03026 |

Both intervals include zero. The recent window is a subset. Neither result establishes independent predictive power or rules out a small edge. This measures cross-sectional ranking across the eligible sample. 
## Matched selection comparison

On the same eligible names, select ten by score, 12–1 momentum or 20-session momentum. Retain holdings ranked through 15. Fully invest at equal weights at the next session close with 10 bps per dollar traded, including initial purchases. Let weights drift between rebalances. The end value uses marked holdings without liquidation. These controls intentionally remove Core’s exposure and weighting rules.

Across 138 adjacent intervals (1,355 sessions) the model earned 76.48% annualized, 12–1 momentum 74.11% and 20-session momentum 68.33%. These high historical figures share survivorship bias and full stock exposure. They are unsuitable as forecasts. Average paired model advantages per interval were 0.281 percentage points versus 12–1 (95% interval −1.339 to +1.900) and 0.362 versus short momentum (−1.300 to +2.025). Neither difference excludes zero.

The saved rebalance calendar includes three short year-end intervals of 2, 1 and 2 sessions. This comparison stops each holding period at the next execution, avoiding double-counting across those boundaries. The original simulator (scripts/evaluate_signal_aware_covariance.py) takes every tenth date separately within each test year, assigns each a full ten-session outcome, and annualizes at 25.2 observations per year. Dec 30, 2021, Dec 30, 2022 and Dec 30, 2024 therefore overlap January by 8, 9 and 8 sessions respectively. The published estimates need a continuous-calendar rerun. The direction of the return bias is unknown.

Run `python scripts/audit_rank_signal.py` from the research checkout with the three local CSV inputs named in the script. Large inputs are outside the public release. Intervals use Bartlett HAC with four lags and a normal approximation to account for overlapping targets.

## AI exposure

The programmed equity target is min(75%, max(0, 3 × (1 − 0.78 × peak / NAV))). With NAV at or below its high the largest possible target is 66%. At drawdowns of 10%, 15%, 20% and 22%, the targets are 40%, 24.71%, 7.5% and zero. At zero, recovery depends on Treasury income until the next allocation. A gap can still breach the floor.

The historical 19.02% average therefore reflects a path-dependent rule. The full-investment variant returned 22.6% with a 68.8% maximum loss versus 14.1% and 21.9% under the controller. Removing cash and the controller together cannot identify their separate effects. A matched replay across all 137 rebalances returned 18.84% with 51.55% drawdown at fixed 66% and 20.16% with 56.67% drawdown at fixed 75%. Sharpe fell from 0.89 to 0.69 and 0.68 respectively. The controller spent 588 of 1,367 sessions below 10% equity. Run `python -m scripts.audit_ai_exposure` to reproduce. Keep these exploratory comparisons separate from the original gates. The experimental paper account uses momentum, so it cannot validate the model-ranked backtest.
