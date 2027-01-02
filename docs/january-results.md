# January 1 research review

**Recommendation.** Keep Core unchanged. Collect the next scheduled ten-session comparison on January 13 using the December 28 roster. Keep the separate forecast study on its own 36-cohort schedule.

## First ranking comparison

On the December 11 signal, 489 of 496 ranked names had both a 12–1 momentum measure and a usable, previously filed industry code. The December 14 to December 29 comparison used the same stocks, dates, 75% equity exposure and 25% BIL sleeve for each method. Ten equal-weight stock positions were selected at entry. Each account paid 10 basis points per dollar traded, including initial purchases. No liquidation cost was charged at the terminal mark.

| Ranking rule | Net change | Core advantage |
|---|---:|---:|
| Core | +8.197% | — |
| 12–1 momentum | +6.917% | +1.280 pp |
| Momentum with Core’s sector counts | +6.612% | +1.586 pp |

This single retrospective interval cannot establish skill. It uses a fixed current universe and coarse SIC divisions. Seven of Core's ten selections were classified as manufacturing. The diagnostic excludes actual-account risk weights and holding buffers. It has no role in selection, promotion or the locked prospective study.

The original filing file matched 94 tickers. The expanded file uses the existing frozen SEC seed identifiers and [SEC quarterly submissions](https://www.sec.gov/data-research/sec-markets-data/financial-statement-data-sets) from 2026 Q1 through Q3. Require a filing strictly before the signal. AEP, AZN, BP, NU, NVO and VIK lacked a seed link. XOM lacked a usable classification. December 23 additionally lacked paired scores for DHR, MDT, PBR, RL and STX. The other 11 archived dates each covered 489 names. This verifies availability under the frozen links, with no guarantee against stale identifier mappings.

All 489 stock entry and exit closes matched the December 31 visitor archive to its four-decimal precision. Both BIL marks agreed with the Core book. The same Yahoo provider underlies both checks. All 490 series included the 11 expected closes. Dividend events explained the adjustment changes within 0.00001 in ratio units. No non-dividend action was reported in the window. Raw market data remain local.

## Governed paper accounts

From October 6 through December 31, Core trailed the SPY paper benchmark by $11,956.75 on a common $100,000 initial balance. Stock holdings accounted for −$13,216.65, BIL for +$1,791.81, growth of the existing difference for −$298.51 and subsequent trades for −$233.40. Forty-six earlier missing sessions preclude daily reconstruction. No prices or ledger entries were changed.

Rechecking October 6 through December 11 against a single later Yahoo chart vintage matched CRDO and MARA at both ends. CTVA’s archived entry of 13.9085 compares with 13.82435 adjusted in the later series, which reports a $0.05 dividend on December 1. The [Vylor distribution](https://www.sec.gov/Archives/edgar/data/2128626/000119312526417083/d332956d8k.htm) preceded entry. RBLX’s archived 45.58 compares with 45.56. Exit marks matched. Holding initial dollars fixed, the two later adjustments would add about $33.89 and $6.10 to the first interval, respectively. These are sensitivities only. They explain little of the deficit.

The oil protocol’s configuration digest matched and 12 of 252 common intervals were available without a new calendar gap. No early verdict.

## Discovery and data

The [preregistered diagnostics](january-diagnostics.md) leave all tests and prior outcomes intact. Across 62 registrations through Generation 7, 62 missed the multiple-testing cutoff and 60 failed placebo. Zero were rejected solely by placebo. Generation 7’s best raw and controlled statistics were 0.903 and 0.8719. No holdout openings or new accounts. A label-free Generation 8 preview with the December 26 input vintage produced seven eligible ideas, zero post-selection deferrals and support from 51.16% to 61.83%. The next refresh can change that set. At 69 trials the cutoff would be 3.380. No new trial was registered here.

RDY-02 reproduced 7.492% strict coverage with no month reaching 50 firms. Keep it closed.

| December 26 input vintage, 2012–2019 | Raw | Existing reviewed aliases | Added |
|---|---:|---:|---:|
| Priced member-months | 36,424 | 37,895 | 1,471 |
| Quoted next entries with a scheduled in-window exit | 35,563 | 37,003 | 1,440 |
| Also quoted at the 21-session exit | 35,563 | 37,003 | 1,440 |

These reproduce existing recoveries. The incremental number of newly approved histories is zero. Observed exit quotes alone do not verify delisting proceeds. Of 683 development members, 186 had no priced month and seven had partial history. The [exclusion list](historical-gaps-jan01.csv) separates these from the 204 symbols absent from the broader provider manifest. Keep missing names in the denominator.

The [prior issuer documents and overlaps](legacy-review-2026-12-27.json) link GPS to GAP, LB to BBWI, FBHS to FBIN and FII to FHI. The new 2012–2019 in-membership Yahoo check found 31, 33, 14 and 4 dividend events respectively, no split events and no unexplained adjustment jumps above one basis point. Feed consistency cannot independently confirm all distributions. Quarantine all four. FII still lacks independent overlapping prices.

## Filing pilot

[Metadata evidence](january-event-evidence.json) covers 54 of 64 sampled issuers. Seven yielded no original 8-K and three failed metadata checks. Deferred firms remain unknown. Peers require a prior month-end within 35 days, the same broad sector and market cap from 0.5 to 2 times the issuer’s. Current CIK links, incomplete archives and unverified event contamination make these counts upper bounds.

| Event | Filings | Issuers | Filings with a possible peer |
|---|---:|---:|---:|
| Impairment | 11 | 6 | 9 |
| Restructuring | 16 | 8 | 11 |
| Non-reliance | 5 | 4 | 2 |
| Mixed | 2 | 2 | 1 |

Shelve the return test. Even the largest group falls far short of the illustrative 117 independent events in the planning calculation. No event returns were evaluated.

## Reproduction

Base commit 20f587d3e9b43a044a6830b4dfdc9dcb1faa3732. Phase 2 inputs b300e8827b3bed474dc029f51ef38f1a04518d1b and alternative data 01d354b7bd9bdbb4681eb3716bd1dd9357229b75. Use the repository requirements, the rehearsal workflow’s input layout and an empty local output directory.

```bash
python -m scripts.reconcile_discovery
python -m scripts.audit_placebo --through 7
python -m audits.core_gap --through 2026-12-31
python -m audits.historical_support --out gaps.json
python -m scripts.audit_rd_support
python -m lab.discovery.rehearse
python -m lab.discovery.event_agent --issuers data/phase2/inputs/cik_map.csv --limit 64 --out events.json
python -m audits.event_support events.json
python -m audits.core_panel --roster roster.json
python -m audits.verify_panel roster.json marks 2027-01-02Z returns.csv
python -m audits.core_panel --roster roster.json --returns returns.csv --through 2026-12-31 --panel first.csv
```

The last two commands use local Yahoo daily chart responses in marks/TICKER.json, including BIL, adjusted closes and dividend, split and capital gain events. Use December 14 inclusive through December 30 exclusive. The retrieval date in UTC was January 2. Later provider revisions may differ. Rebuild industry data by passing the three quarterly sub.txt paths via --sub to the roster command. Retain only derived metadata and summaries.

- Frozen roster SHA-256 at the reviewed commit with the new SIC file was f021a417c5c6c3db1012cdc414970077db35ad9cbe79f316c3ddc3b8b9433ebc.
- Verified input CSV SHA-256 was e72a8ae63e0c7f5733b0076cfce5735843dbfd96501245ea6445719f4101b2ea.
