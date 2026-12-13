function normalizeSiteUrl(value: string): string {
  const trimmed = value.trim().replace(/\/$/, "");
  return /^https?:\/\//i.test(trimmed) ? trimmed : `https://${trimmed}`;
}

const configuredSiteUrl =
  process.env.NEXT_PUBLIC_SITE_URL ??
  process.env.VERCEL_PROJECT_PRODUCTION_URL ??
  process.env.VERCEL_URL;

export const SITE_URL = configuredSiteUrl
  ? normalizeSiteUrl(configuredSiteUrl)
  : "http://localhost:3000";

export const GITHUB_URL =
  "https://github.com/salariumsegue/salarium-1.0";

export const RELEASE_BRANCH_URL =
  GITHUB_URL;

export const MODEL_CARD_URL =
  `${GITHUB_URL}/blob/main/docs/SALARIUM_1_0_MODEL_CARD.md`;

export const RELEASE_NOTES_URL =
  `${GITHUB_URL}/blob/main/docs/RELEASE_NOTES_1_0.md`;

export const LINKEDIN_URL = "https://www.linkedin.com/in/niallgillen";

export const ISSUES_URL = `${GITHUB_URL}/issues/new`;

// Optional public contact address. Set NEXT_PUBLIC_CONTACT_EMAIL once the
// mailbox actually receives mail; until then the site links LinkedIn and GitHub.
export const CONTACT_EMAIL = process.env.NEXT_PUBLIC_CONTACT_EMAIL?.trim() || null;

// Captured once when the module loads, i.e. at build time for static pages.
export const BUILD_TIME_MS = Date.now();

// Every public page, grouped. The mobile menu and the footer list all of them,
// so no page depends on a hover menu to be found.
export const NAV_GROUPS = [
  {
    label: "Results",
    href: "/research/performance",
    items: [
      { href: "/research/performance", label: "Did it work? Full results" },
      { href: "/dashboard", label: "Paper portfolios" },
      { href: "/replay", label: "Past rebalances" },
    ],
  },
  {
    label: "Research",
    href: "/research",
    items: [
      { href: "/research", label: "Research overview" },
      { href: "/lab", label: "Research lab" },
      { href: "/lab/discovery", label: "Discovery engine" },
      { href: "/research/experiments", label: "Experiments, including failures" },
      { href: "/research/courtroom", label: "The oil hedge decision" },
      { href: "/research/ai-buildout", label: "The AI build-out test" },
    ],
  },
  {
    label: "Method",
    href: "/methodology",
    items: [
      { href: "/methodology", label: "Model settings" },
      { href: "/about", label: "About and contact" },
      { href: "/disclosures", label: "Disclosures" },
    ],
  },
] as const;

// Shown in the desktop header. Short, plain labels; no dropdowns.
export const PRIMARY_LINKS = [
  { href: "/research/performance", label: "Results" },
  { href: "/dashboard", label: "Paper portfolios" },
  { href: "/research", label: "Research" },
  { href: "/lab", label: "Lab" },
  { href: "/methodology", label: "Method" },
  { href: "/about", label: "About" },
] as const;

export const DATA_LINKS = [
  { href: "/data/paper_portfolios.json", label: "4 paper accounts" },
  { href: "/data/paper_portfolio_ai.json", label: "AI build-out paper account" },
  { href: "/data/ai_buildout_research.json", label: "AI build-out backtest" },
  { href: "/data/forward_paper_snapshot.json", label: "Forward paper snapshot" },
  { href: "/data/release_snapshot.json", label: "Release snapshot" },
  { href: "/data/release_rankings_snapshot.json", label: "20D release rankings" },
  { href: "/data/candidate_funnel_snapshot.json", label: "Candidate snapshot" },
] as const;
