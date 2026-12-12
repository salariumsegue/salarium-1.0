# Oil sleeve v2 | prospective paper study

Registered in Git before collecting the evaluation window. The prior 8/9 result remains rejected. No historical retuning or change to the four portfolios is authorized by this study.

**Question.** Does the existing 20% USO allocation improve realized downside protection relative to Core after costs without materially delaying recovery or sacrificing return? The estimand is the complete allocation change, including the 20% proportional equity reduction. It cannot separate oil from reduced stock risk.

**Sample.** Start with the first common recorded close on or after 2026-12-14. Rebase both published NAVs to 100. Use the next 252 common close-to-close intervals, strictly ordered. Freeze the existing policy configuration hash below. No interpolation, retrospective prices, early stop, or parameter changes. A missing scheduled US equity session, changed policy, unmatched calendar, or nonpositive NAV invalidates the confirmatory result. Audit the ledger dates against exchange sessions at completion. Retain any interrupted record and register a new study before restarting.

**Decision.** Require all of the following at the single terminal evaluation. Core must experience a drawdown of at least 10% or the test is inconclusive. Oil must improve absolute maximum drawdown by at least 5 percentage points, shorten the longest underwater spell by at least 20%, and give up at most 2 percentage points of cumulative net return. Count consecutive closes below the running peak including unfinished spells through the last close. Any unfinished terminal spell leaves recovery inconclusive. Report every metric even on failure. No automatic promotion.

**Secondary analysis.** Report mean daily return differential on days when SPY falls at least 2%, and the count. Fewer than ten such days is descriptive only. No secondary result can override the decision. USO includes ETF-specific effects. This is a prospective, descriptive risk test with one market path.

Frozen paper config SHA-256 `abaeaa3750f19d80c5c40b37f42da5065cd1b1869e7fb17c2282101bdac8471a`.
