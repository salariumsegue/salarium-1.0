# Research review, December 27, 2026

[Diagnostic run](https://github.com/salariumsegue/salarium-1.0/actions/runs/52148809581) used the December 26 archive. The protocol and scripts were recorded in 217c8db before analysis. No public forecasts, portfolio weights or historical verdicts were revised.

## RDY-02 decision

Stop. Matching all three flows to one fiscal period left 3,537 observations across 94 eligible months, averaging 7.492% of historical members. No month reached 50 firms. With another 90 days of disclosure delay, coverage fell to 6.332%. Controls would reduce the sample further.

The diagnostic replay had 11,902 observations, of which 8,593 lacked at least one payout component. Its median one-month rank correlation was 0.9948 and its twelve-month correlation was 0.8510. Company ranks therefore change very little when shuffling nearby months. This finding helps interpret the placebo, without establishing why any particular draw beat the observed association. No new return statistic was calculated. The revised data and calendar differ from the original 96-month trial.

## Historical availability

Within 2012–2019, applying existing reviewed aliases raised month-end price availability from 36,424 to 37,895 member-months. Of 683 distinct historical members, 186 still had no priced month and seven had only partial histories. The provider count of 204 includes a different date range and precedes these repairs. Coverage is measured before requiring an exit.

## Event proposals

Of 24 sampled issuers, 21 had usable item metadata and three were deferred. The program identified six impairment filings from two issuers and two restructuring filings from two issuers. The sample is too small for return inference. No eligible non-reliance proposal emerged.

## Prospective evidence

December 14 and 22 have no dated source signal or forecast. Leave both sessions missing. Reconcile the chain and schedule after every close. Every additional gap issues a warning. A stale publication, a broken chain or an overdue settlement fails the check.

## Generation 7 results

The [discovery run](https://github.com/salariumsegue/salarium-1.0/actions/runs/52148546178) tested the nine identifiers from the rehearsal. The registry now contains 62 trials. All nine cleared coverage and none reached the t threshold of 3.351. The 53 earlier t statistics are unchanged. No holdout was opened.

| Registered proposal | Months | Coverage | t | Controlled t | Placebo p |
|---|---:|---:|---:|---:|---:|
| Joint strength · asset turnover / low filing length change | 94 | 62.7% | 0.903 | 0.872 | 0.8507 |
| Joint strength · industry cash yield / insider breadth | 94 | 58.9% | 0.524 | 0.781 | 0.9851 |
| Joint strength · cash profitability / repurchase intensity | 94 | 57.3% | 0.444 | 0.133 | 0.9950 |
| Unexplained variation · volume pressure / cash to assets | 94 | 69.8% | 0.421 | -0.051 | 0.6418 |
| Random forest · low asset growth / cash profitability / stress resilience | 70 | 57.2% | 0.104 | -0.470 | 0.8955 |
| Joint strength · sales to price / turnover change | 94 | 58.1% | -0.043 | -0.401 | 0.9900 |
| Joint strength · liquidity / operating profitability | 94 | 52.1% | -0.767 | -1.232 | 0.1095 |
| Gradient boosting · cash profitability / liquidity recovery / lottery avoidance | 70 | 57.4% | -1.450 | -1.489 | 0.0945 |
| Volatility rotation · stress resilience / roa change | 94 | 63.9% | -1.696 | -2.434 | 0.0348 |

Across all seven numbered rounds and the initial baseline, 60 trials failed placebo and all 62 missed the multiplicity threshold. Both placebo passes had negative t statistics. The volatility rotation test, for example, scored −1.696 despite a placebo p of 0.0348. Its registered direction stands.

## Historical quote review

[Recovery run](https://github.com/salariumsegue/salarium-1.0/actions/runs/52149236792) used documented name changes and tested price changes against the pinned archive. [Review metadata](legacy-review-2026-12-27.json) retains the two source identifiers, filings, counts and hashes needed for a future comparison. A local run of `python -m phase3.legacy_prices` retrieves the four series and saves them in the quarantine directory. No raw quote files are redistributed here.

| Historical symbol | Provider | Daily rows in membership | Overlapping changes | Within 20 bp |
|---|---|---:|---:|---:|
| GPS | GAP | 2516 | 1258 | 99.05% |
| FII | FHI | 754 | 0 | No overlap |
| FBHS | FBIN | 886 | 408 | 100.00% |
| LB | BBWI | 2516 | 1258 | 99.52% |

The cross-check concerns daily close changes only. Validate corporate actions and adjustments before using total returns. None of these 6,672 records changed model inputs or previous tests. FII needs a second source covering its earlier membership.

The [forward reconciliation](https://github.com/salariumsegue/salarium-1.0/actions/runs/52149236845) confirmed eight dated predictions and zero mature observations at the December 24 close. The exchange calendar puts the first scheduled outcome on January 13, 2027. Test decisions remain deferred until the locked sample of 36 non-overlapping cohorts is complete.
