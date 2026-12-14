# AI exposure audit

Run `python -m scripts.audit_ai_exposure` from the project root. It uses the actual target function and the two public JSON records. No downloads, simulation changes or orders.

The January 4, 2021 to June 12, 2026 backtest reports 19.018% mean daily exposure. The separate December 11, 2026 paper launch held 66% stocks and 34% BIL. Do not infer current exposure from the historical mean.

The target at drawdown d equals min(0.75, max(0, 3 × (1 − 0.78 / (1 − d)))). Its effective ceiling is 66%. Changing the nominal cap above this has no effect. At 10%, 15% and 20% losses, targets are 40%, 24.71% and 7.50%. At a 22% loss the target is zero. The cash proxy must help rebuild the cushion. A 22% cushion does not guarantee a maximum loss because positions can drift between ten-session rebalances.

## Persistent underparticipation

With only month-end marks, the observed peak cannot exceed the daily peak. The target computed at each sampled NAV therefore bounds a hypothetical reset from above, within rounding. Actual weights can differ. The monthly data alone cannot verify the daily low-exposure count. Thresholds of 10% and 25% yielded zero monthly upper bounds below those levels. This descriptive audit also checks 40%, the target after a 10% loss.

Of 65 completed months (the June 2026 partial month is excluded), 30 had a reset bound below 40%, including 27 consecutive marks from March 2021 through May 2023. In the 15 following months when the full-equity comparison rose, mean returns were +0.74% governed versus +11.48% full. In the other 15 they were −0.33% versus −8.77%. These are retrospective arithmetic averages grouped by realized outcomes. They cannot identify tradable timing or causal effects.

The full historical comparison increased annualized return from 14.14% to 22.60% while worsening peak loss from 21.91% to 68.81% and reducing Sharpe from 0.89 to 0.66. Leave the frozen policy intact. A separately registered challenger should test recovery speed and downside together against identical baskets and costs.
