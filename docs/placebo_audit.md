# Discovery placebo audit through Generation 6

Run `python -m scripts.audit_placebo` from the repository root to reproduce
the counts from the registration ledger and recorded discovery attacks.
Add `--through 7` once that batch is complete. The command reads no holdout
results, trains no models and does not update any ledger.

## What stopped the 53 historical trials

The placebo check rejected 52 trials, with median reported p of 0.7363.
It was the sole reason for rejection in **zero** cases. All 53 failed
the multiple-testing threshold. Of the 49 that missed the directional
signal threshold, Low leverage was the lone placebo pass (p = 0.005,
t = −2.053). Its return relationship ran against the registered prediction.

All four trials above the directional threshold relied on R&D. All four
also failed coverage and the multiple-testing threshold.

| Trial | Directional t | Month-shuffle p |
| --- | ---: | ---: |
| R&D intensity | 2.325 | 0.4627 |
| R&D intensity and shareholder yield | 2.767 | 0.2090 |
| Same pair after factor controls | 2.225 | 0.4179 |
| Low capital expenditure intensity and high R&D intensity | 2.286 | 0.5672 |

The Generation 4 pair covered 32.21% of point-in-time membership. Its
reported p corresponds to 41 of 200 shuffles matching or beating the
absolute mean rank correlation after the plus-one correction, (41 + 1) / 201.
The five-percent rule permits at most nine such draws. These are related
trials. Counting passes as independent coin flips would overstate precision.

## What the shuffle measures

The code shuffles return months while preserving company identity. It
compares the absolute mean monthly Spearman correlation with 200 shuffled
means. The directional t statistic instead uses the sign and sampling
variability of the original monthly correlations. A low two-sided placebo
p can occur in either direction.

With a fixed universe and unchanging company ranks, shuffling the months
simply reorders the correlations. Their mean stays the same even if the
signal has a strong cross-sectional association. The synthetic test
compares fixed and rotating ranks with identical original correlations
using the production function and a shortened test-only draw count.
This illustrates a possible effect of persistent annual accounting inputs.
The stored summaries do not identify how much of each rejection it explains.

## Limitations and safeguards

- Shuffles can match a month to itself. Adjacent months can have similar
  rankings. Neither issue alone establishes a coding error.
- The return side is filtered for available signals in its own month too.
  Intersecting ticker sets can change which firms and months contribute
  to each shuffle, particularly for sparsely reported metrics.
- The current implementation substitutes zero for a draw with no eligible
  intersections. A constant rank vector can generate an undefined correlation,
  making the draw mean undefined. Such a draw compares false against the
  observed absolute mean yet still counts in the denominator. Both paths
  can make a placebo pass too easy. They do not explain excess failures.
  Stored results lack draw-level logs to quantify incidence.

Keep the existing verdicts. For future validation, preregister a diagnostic
recording median rank persistence, matched-company counts, valid months and
undefined draws before evaluating new results. Flag any undefined draw for
review before considering promotion. A separate within-month shuffle of
company identities could measure a different hypothesis about stock
selection. It should not replace the timing test after seeing these results.
