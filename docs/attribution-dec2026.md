# What the Salarium score contributed

Exploratory analysis, 12 December 2026. This uses historical Liquid-500 research outputs. The universe and the decisions made after viewing these years limit what the results can establish.

## Position sizing

All 137 baskets matched on the corrected ten-session calendar. With the same selections, switching from risk weights to a 25% score blend moved annualized net return from 21.77% to 21.75% and Sharpe from 0.784 to 0.777. The mean paired ten-session difference was +0.6 basis points (approximate 95% interval −7.3 to +8.5). The geometric return accounts for compounding. This test cannot measure selection skill.

## Ranking

On each rebalance date, rank the 20-session out-of-sample score and future 20-session return among names with available history. Regress each set of ranks on the same ranks of trailing 20-session volatility, 20-session momentum and 252-to-21-session momentum. Correlate the two residuals, then average across dates with equal date weights. This removes linear rank exposures before any portfolio construction. Sector and other nonlinear exposures remain.

| Dates | Rebalances | Raw mean rank correlation | Adjusted mean | Adjusted 95% interval |
| --- | ---: | ---: | ---: | ---: |
| Jan 2021 to June 4, 2026 | 137 | 0.01166 | −0.00526 | −0.01957 to 0.00904 |
| Jan 2024 onward | 61 | 0.06086 | 0.01440 | −0.00140 to 0.03020 |

Both intervals include zero. The recent window is a subset. Neither result establishes independent predictive power or rules out a small edge. This measures cross-sectional ranking across the eligible sample. 
## Matched selection comparison

On the same eligible names, select ten by score, 12–1 momentum or 20-session momentum. Retain holdings ranked through 15. Fully invest at equal weights at the next session close with 10 bps per dollar traded, including initial purchases. Let weights drift between rebalances. The end value uses marked holdings without liquidation. These controls intentionally remove Core’s exposure and weighting rules.

Across 136 adjacent intervals (1,360 sessions) the model earned 39.74% annualized, 12–1 momentum 73.71% and 20-session momentum 73.18%. One new model holding (FISV, November 12, 2025) lacked an execution quote. Its slot stayed in cash at zero interest until the next rebalance. No replacement was selected. All strategies share survivorship bias. Average paired model differences per interval were −0.676 percentage points versus 12–1 (95% interval −1.966 to +0.613) and −0.814 versus short momentum (−2.227 to +0.600). Neither difference excludes zero.

The original annual reset counted 25 sessions twice at three year boundaries. Carrying holdings and the ten-session cadence across years changed the selection dates as well. The earlier 48.22% annualized simulation has been superseded. The matched comparison stops at the last available execution, while the sizing comparison includes the final ten-session outcome.

Build the continuous results following [the research instructions](../lab/README.md), then run `python scripts/audit_rank_signal.py` in the same research checkout. Large inputs remain outside the public release. Intervals use Bartlett HAC with four lags and a normal approximation, without adjustment for model selection.

## AI exposure

The programmed equity target is min(75%, max(0, 3 × (1 − 0.78 × peak / NAV))). With NAV at or below its high the largest possible target is 66%. At drawdowns of 10%, 15%, 20% and 22%, the targets are 40%, 24.71%, 7.5% and zero. At zero, recovery depends on Treasury income until the next allocation. A gap can still breach the floor.

The historical 19.02% average therefore reflects a path-dependent rule. The full-investment variant returned 22.6% with a 68.8% maximum loss versus 14.1% and 21.9% under the controller. Removing cash and the controller together cannot identify their separate effects. A matched replay across all 137 rebalances returned 18.84% with 51.55% drawdown at fixed 66% and 20.16% with 56.67% drawdown at fixed 75%. Sharpe fell from 0.89 to 0.69 and 0.68 respectively. The controller spent 588 of 1,367 sessions below 10% equity. Run `python -m scripts.audit_ai_exposure` to reproduce. Keep these exploratory comparisons separate from the original gates. The experimental paper account uses momentum, so it cannot validate the model-ranked backtest.
