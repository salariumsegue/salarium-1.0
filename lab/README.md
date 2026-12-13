# Salarium research lab

## Salarium 2.0

The [registered protocol](protocol-v2.md) describes the prospective five-test family. The nightly job refreshes a rotating batch of 25 SEC issuers before computing the existing market predictions. The research close stage uses the same adjusted-price feed and adds one forecast per qualifying date under `study_ledger/v2`. The public summary is `web/public/data/study.json`. The earlier eight model accounts keep their existing investment rules.

Run `python -m lab.fundamentals` with a declared SEC_USER_AGENT for a local update. The main workflow uses the project identifier and public issue tracker unless a repository secret overrides it. No secret is needed for offline research. The rotating cache records retrieval dates separately from filing dates. If a request fails, check the workflow's attempted and updated counts. The seed alone will age out. Below 150 names or 95% outcome coverage the study stops and the last report stays visible. A failed study step leaves the verified chart and original forecast ledger publishable.

Run `python -m lab.close` in a clean research checkout to generate a candidate close. This writes files. Only the main workflow publishes dated outputs. Compare summary hashes with the archived prediction and review any drift before rerunning. Never delete a failed cohort. The formula lock includes the code, seeds and protocol. New candidate definitions require a separate study version. No secrets, broker credentials, or generated executable code are stored in the forecast ledger.

## Operating boundary

The forward model and original four account files remain untouched. The independent research close runs at 19:15 and retries at 22:15 New York time on weekdays. The second run is idempotent. A weekend recovery can record the last completed close with the actual generation timestamp. There is no broker path. No score triggers a Core change.

## Calendar and chart

The archived 139-window simulator restarted its ten-session sampling and holdings each January. It overlapped 25 sessions. Reproducing this logic returned 48.205% annualized versus the archive's 48.219%. Optimizer differences remain. Keeping a continuous cadence and position buffer produces 137 complete intervals. The change affects most downstream selection dates and cannot be attributed just to 25 duplicated returns. The calculation inherits the original fixed universe, price-based labels and research assumptions. It is not an independent investment record.

Run from the research root with the original local horizon scores, return pickle and SPY adjusted price CSV. The public repository includes the derived series and content digests. The large original training datasets remain local.

```sh
python scripts/evaluate_signal_aware_covariance.py --output-directory results/continuous --risk-anchors shrinkage_max_diversification --signal-blends 0 .25
python -m lab.calendar_report results/continuous data/cache/crisis_diversifier/9e9ea820e7f3412a9fb7.csv > web/public/data/continuous.json
python -m lab.replay data/cache/covariance_research/liquid500_daily_returns.pkl data/cache/crisis_diversifier/9e9ea820e7f3412a9fb7.csv
```

The extension starts with the historical ending value in BIL on June 18. At the following close it buys the prior signal's ten-stock basket with 75% of NAV. The remaining 25% tracks BIL. Rebalance every ten sessions with a ten basis point charge per dollar traded. Mark adjusted prices each day and carry drifted weights. The replay starts with a fresh basket. It uses a model published August 12, including training labels that mature after the historical chart cutoff. This makes the extension retrospective. It is excluded from backtest statistics and paper performance. SPY holds continuously. Only derived observations are committed.

## Feedback loop

Each dated signal captures the exact frozen scores and the matched challenger inputs. The control in this lab uses Core scores with 20 equal positions for comparison. A missed execution is skipped. No agent may generate a historical paper prediction. Outcomes use the next close through the twentieth subsequent session. Delayed labels enter a separate file and never revise signals. Only labels recorded strictly before the relevant fit cutoff may enter the model. History uses sufficient statistics instead of storing an executable fitted object. Updating the seed requires a new experiment version.

The research masks use a deterministic one-variable mutation search. Every weekly generation logs parents and error reductions. This is adaptive feature selection, not an LLM getting trained. The seven roles are programmatic. The fundamentals role reads archived, dated leverage measurements for coverage and a descriptive median only. The seed is built from return features and excludes accounting variables. The SEC coverage file is derived from the last known assets and liabilities in the local point-in-time factor panel through June 18. Industry caps use only prior SIC filings available for part of the universe. Historical challenger comparisons have no sector controls.

The search score reuses a development window. Repeated trials, correlated observations, the frozen stock list, and limited industry coverage make all development results exploratory. Cross-sectional residual returns control for market beta, 12–1 and 20-session momentum and volatility. They do not identify sector-independent alpha. Confidence intervals use a four-lag Bartlett estimate. Positions have no leverage. The research account is separate from the preregistered oil study.

## Promotion policy

Always blocked in code. Any proposed promotion must first survive a new point-in-time universe replay, independent evidence on at least twelve months of forward observations, multiple-testing adjustment across all tried variants, matched costs and controls, and human approval. Never treat the highest development score as a passing result.
