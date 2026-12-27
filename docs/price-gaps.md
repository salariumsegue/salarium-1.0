# Historical price coverage

Run `python -m scripts.audit_price_gaps --out /tmp/price-gaps.json` with the
Phase 2 manifest in its usual location. Only metadata is required. Both
vintages are retained in the output. No forecasts, quote files or returns
are read. The list is for evidence collection only.

On December 26, 2026, 645 series included SPY, leaving 644 of 848 member
symbols with any provider history. Of the 204 absent symbol strings, 178
also appeared in the December 19 development audit, 20 were previously
handled as issuer aliases, and six fell outside both lists. Another 36
of the 214 development gaps have some provider history. Verify coverage
during the actual membership spell before marking these resolved.

## First reviews

CA, MON, CSRA and EVHC have at least 100 overlapping archive changes,
95% agreement within 20 basis points, and documented cash consideration.
Verify legal issuer, share class, adjustments, ordinary dividends, final
tradable session and distribution timing before modelling an exit. The
CSRA archive includes the merger date itself. Confirm whether the
settlement is already reflected. RHT, HAR and WFM have cash documentation
but lack a passing overlap check. CELG also distributed stock and a
contingent value right. The cash payment alone understates its payout.

The script links each event to its SEC filing. A confirmed merger amount
is never a substitute for a missing price. No series are admitted or
used to revise prior trials. Keep every unresolved member in the coverage
denominator and retain both archive hashes when refreshing the evidence.
