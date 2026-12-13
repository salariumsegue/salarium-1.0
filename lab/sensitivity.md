# Sensitivity check for persistent errors

Added December 12, 2026 after the first forecast was sealed and before its entry or any outcome. The registered estimator, sample, model weights and five hypotheses stay unchanged. This supplemental check has veto power only. Both sets of intervals will be visible.

## Why add a second check?

Run `python -m lab.stress`. For each scenario, simulate 10,000 families of five independent null effects, each with 36 observations. Errors are stationary Gaussian AR(1), with marginal standard deviation 0.05. Use seed 20261212. Count any nonzero directional finding in the family. The numbers below are simulation diagnostics, unrelated to investment performance.

| Lag-one correlation | Registered test alone | After additional check |
| --- | ---: | ---: |
| 0 | 380 | 0 |
| 0.3 | 1,605 | 1 |
| 0.6 | 3,504 | 457 |

The approximate HAC test is overconfident when short samples contain persistent errors. The additional check is conservative near independence, which reduces power. These scenarios informed the safeguard. They are not independent evidence that real forecasts follow the same distribution.

## Rule

For each effect, take the envelope of generalized least squares t intervals over all stationary Gaussian AR(1) correlations between −0.60 and +0.60. The calculation bounds the entire continuum within each 0.01 cell. It uses the same Bonferroni adjustment and 35 degrees of freedom. A registered positive finding only survives when the entire envelope lies above zero. Negative findings require the opposite. All other outcomes are inconclusive. The extra check never rescues an inconclusive claim.

This model cannot guarantee coverage under larger persistence, changing variance, structural breaks, non-Gaussian errors or data selection. No simulation or statistical outcome authorizes deployment.
