# Innovation evidence

Run python -m innovation.collect then python -m innovation.research with the existing Phase 2 inputs, membership and verified attribution ledger. The weekly workflow independently checks the frozen ledger before generating evidence. The archived supplement is reused. It covers 19 selected patent owners, not all S&P companies. Each fresh acquisition limits response bodies to 64 MB combined.

## Measurement

The [SEC company facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) supplies annual USD amounts with filing dates and accessions. Earliest reported amounts win. Fiscal-year observations must be public before June 30 of the next year and before 2020. Missing means no eligible amount for the field and period. A numeric zero means the issuer reported zero for that precise concept. It does not prove absence of related expenditures. Common and total dividends, broader equity and common repurchases, and alternative R&D definitions remain distinct. The older discovery record stays frozen.

The [IPO report](https://ptacts.uspto.gov/ptacts/public-informations/petitions/1488494/download-documents?artifactId=kduCs86NnqS9v4Dl5U5ySxtEFFbexeUScWJo9pGEKwk3p4-l2frlan8#page=2) published May 30, 2017 supplies 2016 US utility grants. Divide by 2015 R&D in billions of dollars where positive. Subsidiary attribution, acquisition history and research lags differ. This is a selected, patent-heavy cross-section. Grant counts do not measure quality. No returns are used.

For each fiscal year 2010–17 select historical members at the following June 30, with one ticker per mapped CIK. Require adjacent fiscal years. Compare R&D over positive revenue with next-year sales growth using Spearman correlation. Report median change in gross profit divided by positive R&D separately. Missing next-year data can bias results. These are descriptive associations, not causal estimates.

## Mechanism agents

Three regression trees learn conditional paths for sales growth, operating margin changes and cash margin changes. The inputs are annual ranks of financial amounts relative to sales. Tree training can route missing values but each proposed contrast requires every named input. Thresholds and direction come from 2010–14 fiscal cohorts. Skip 2015 and evaluate on 2016–17. Compare mean outcome ranks against the remaining eligible peers within each year. At least ten observations per side, three early years and two later years are required for a directional comparison. Correlated paths and repeated searches preclude inference. No automated promotion. The hypotheses are predictive conditions that need a separate causal explanation and independent validation.
