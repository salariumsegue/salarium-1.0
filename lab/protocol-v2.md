# Salarium 2.0 • prospective protocol 01

Registered December 12, 2026 for the first eligible forecast produced before the next market open. The clock starts at the actual publication of the dated forecast. Use previously sealed market scores and annual filings only. No investment authority. Existing accounts are separate.

## What could fail

1. Machine learning. Mean percentile of expanding, three-year rolling and 90-day half-life ridge forecasts has positive partial rank IC.
2. Fundamentals. Annual net income/assets rank less liabilities/assets rank has positive partial rank IC.
3. Adaptive combination. The weighted average of four ranks has positive partial rank IC.
4. Updating those weights beats the fixed equal blend on the same names, measured by paired IC differences.
5. The adaptive combination beats the frozen Core rank on the same names by the same measure.

## Predictions and learning

Use the exact intersection of dated model scores and annual reports with valid profitability and leverage. Require 150 names. A company needs three USD facts from the same US-GAAP 10-K accession and fiscal year end, filed strictly before the signal date, with a fiscal end no more than 550 days old. Use the most recent eligible record in the available archive. The initial archive was collected through August 2026 and cannot reconstruct arbitrary earlier vintages. No zero filling. Coverage and industry composition can bias results.

First forecast uses equal weights. For each resolved daily forecast regress percentile ranks of each score and subsequent total return separately on an intercept and the ranks of market beta, 12–1 momentum, 20-session momentum and 20-session volatility. Standardize each residual series to unit root mean square. Record mean squared differences from standardized realized residual ranks. Their cross-sectional dot product divided by sample size gives partial rank IC. Exclude incomplete labels only when at least 95% are available. Otherwise stop and flag the gap. The score evaluates ordering, not dollar returns or calibrated probabilities.

Use the last 63 matured forecast dates whose labels were recorded strictly before the new signal day. Average each expert's loss with a 21-observation half-life, apply softmax of negative four times that average, then blend 50% with uniform weights. Each weight therefore stays between 12.5% and 62.5%. The algorithm is fixed, the weights change. Daily learning examples overlap. Their count is not a validation sample size.

## Independent adjudication

The first eligible forecast enters the test. Select the first published eligible signal at least 20 SPY sessions after the last selected signal. Exclude missed dates and never reconstruct predictions. Entry is the next close after the signal, exit is 20 further sessions later. The forecast must be recorded before 9 a.m. New York time on entry day. Use same-vintage adjusted prices. Successive windows may share a boundary price only. Store all realized returns and recompute effects independently of training errors.

The first 36 disjoint cohorts are the only test sample. No interim decision, early stopping for success, replacement of failed cohorts or repeat tests. Two-sided 95% family coverage uses Bonferroni over the five locked tests, t(35) reference and Bartlett HAC with three lags, floored at the ordinary sample-mean variance. These are approximate intervals. A strictly positive lower bound supports the stated direction, a strictly negative upper bound contradicts it, otherwise the result is inconclusive. Constant effects are inconclusive. Code or source drift requires review and a separately registered version.

The independent validator does not fit models or choose trials. This is sequential out-of-sample evaluation of a prespecified adaptive policy. Earlier resolved forecasts can teach later forecasts. It is neither a permanently withheld dataset nor replication by an outside party. The weekly development search cannot enter this family. All claims remain conditional on the fixed universe and measured controls. Costs, capacity, industry risk, delistings and point-in-time universe reconstruction require separate evidence. No result promotes a model automatically.
