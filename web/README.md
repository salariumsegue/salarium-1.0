# Salarium Public Product

This directory contains the production-facing Salarium 1.0 website. It is a Next.js application that presents committed research artifacts without claiming that the data is live or that simulated results are investment advice.

## Public routes

The header has five sections. Each section's links live in `NAV_SECTIONS` in `src/lib/site-config.ts`; the header dropdowns, mobile menu and footer all render from that one list.

| Section | Route | Purpose |
|---|---|---|
| | `/` | Home: the question, the verdict, the paper record |
| Portfolios | `/portfolios` | Every paper account, grouped, from the account registry |
| | `/portfolios/core` | Holdings, trades and costs for the four release accounts |
| Core model | `/core` | What the frozen Salarium 1.0 model is, with return and risk against SPY |
| | `/core/results` | Full results and limitations |
| | `/core/rebalances` | Past rebalance replay |
| Research lab | `/lab` | Salarium 2.0: how an idea becomes a paper account |
| | `/lab/discovery` | Discovery engine: every idea and the attacks it faced |
| | `/lab/runs` | Weekly automated schedule and each generation |
| | `/lab/data` | Data sources and their status |
| | `/lab/forecasts` | Dated forecast study |
| Studies | `/research` | Finished studies |
| | `/research/experiments`, `/research/courtroom`, `/research/ai-buildout` | Individual studies |
| Method | `/methodology`, `/evolution`, `/disclosures` | Settings, model history, disclosures |
| | `/about` | About and contact |

Moved URLs keep permanent redirects in `next.config.ts` (`/dashboard`, `/research/performance`, `/replay`).

## Adding a paper account

`public/data/paper_account_registry.json` lists every paper account the site shows. The Portfolios menu adds one link per registry group, with its account count, so new accounts never need a code change. When the research lab opens an account for an idea that passed its holdout, append an entry with `"group": "discovery"`, `"origin": "discovery"`, the `hypothesis_id`, and `source` set to the account's JSON file in `public/data` (its `portfolio.key` or one of its `portfolios[].key` must equal the entry's `key`). `npm run validate:site` and the pytest contract check that every entry resolves.

`public/data/lab_data_families.json` drives `/lab/data`. Change a family's `status` to `collecting` or `in_use` as its fetch and its use in the discovery engine come online.

## Local development

From `web/`:

```bash
npm ci
npm run dev
```

Open `http://localhost:3000`.

## Production release gate

```bash
npm run check
```

The command runs:

1. ESLint.
2. Static route, link, button, placeholder, and data-contract validation.
3. A full optimized Next.js build.
4. A production-server smoke test across every public route, data artifact, and 404 behavior.

## Data contracts

The site reads three committed JSON artifacts:

- `public/data/release_snapshot.json` — locked architecture, mandate results, yearly evidence, decision ledger, governance, and provenance.
- `public/data/release_rankings_snapshot.json` — top 25 names from the final 20D model’s latest committed Liquid-500 out-of-sample cross-section, with rank, score percentile, risk state, and provenance.
- `public/data/candidate_funnel_snapshot.json` — evidence-governed candidate research packet.

The public ranking artifact is regenerated from the governed 20D out-of-sample score stream, then the release artifact is rebuilt from committed research reports:

```bash
../venv/bin/python ../scripts/export_release_rankings.py
../venv/bin/python ../scripts/export_release_snapshot.py
```

## Deployment

The application is designed for Vercel with `web/` as the project root. Set `NEXT_PUBLIC_SITE_URL` to the canonical production URL so metadata, robots, sitemap, and social images resolve correctly.

After deployment, verify the actual public origin—not just the local build:

```bash
npm run check:deployment -- https://your-production-domain.example
```

The deployment checker opens every public route and data artifact, follows every rendered internal link, verifies the security headers, and confirms custom 404 behavior.

The site deliberately contains no brokerage integration, order routing, user accounts, or personalized portfolio recommendations.
