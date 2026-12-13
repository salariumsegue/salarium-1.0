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

// Every public page, grouped into the five sections of the header. The header
// dropdowns, the mobile menu and the footer all render from this list, so no page
// depends on a hover menu to be found. The Portfolios section also gains one link
// per group in data/paper_account_registry.json (see lib/navigation.ts), so
// accounts the research lab opens appear without a code change.
export type NavItem = { href: string; label: string; note?: string };
export type NavSection = { key: string; label: string; href: string; summary: string; items: NavItem[] };

export const NAV_SECTIONS: NavSection[] = [
  {
    key: "lab",
    label: "Research lab",
    href: "/lab",
    summary: "Salarium 2.0: new stock ideas proposed and attacked every week, with the failures kept on the record.",
    items: [
      { href: "/lab", label: "Overview", note: "How an idea becomes a paper account" },
      { href: "/lab/discovery", label: "Discovery engine", note: "Every idea tested and why it failed" },
      { href: "/lab/runs", label: "Weekly runs", note: "The automated schedule and each generation" },
      { href: "/lab/data", label: "Data sources", note: "Prices, filings, insider trades and estimates" },
      { href: "/lab/forecasts", label: "Forecast study", note: "Dated forecasts and competing models" },
    ],
  },
  {
    key: "tools",
    label: "Try it",
    href: "/tools",
    summary: "Put the model to work: look up a stock, build your own strategy, or pick stocks against it.",
    items: [
      { href: "/tools/ticker", label: "Test a ticker", note: "Any stock's rank, signals and past forecasts" },
      { href: "/tools/strategy", label: "Build a strategy", note: "Your settings against the Core control" },
      { href: "/tools/challenge", label: "Forecast challenge", note: "Beat the model over 20 trading days" },
    ],
  },
  {
    key: "portfolios",
    label: "Portfolios",
    href: "/portfolios",
    summary: "The live experiment record: paper accounts that follow published rules against real closes. No broker, no real money.",
    items: [
      { href: "/portfolios", label: "All paper accounts", note: "Every account, its value and its status" },
    ],
  },
  {
    key: "core",
    label: "Core model",
    href: "/core",
    summary: "The lab's first experiment, frozen since August 2026 and kept running as the control every new idea is measured against.",
    items: [
      { href: "/core", label: "Overview", note: "What Core is and why it stays frozen" },
      { href: "/core/results", label: "Did it work?", note: "Return, risk and drawdown against SPY" },
      { href: "/core/rebalances", label: "Past rebalances", note: "What the model ranked and held on each date" },
      { href: "/methodology", label: "Model settings", note: "Every setting and why it was chosen" },
    ],
  },
  {
    key: "studies",
    label: "Studies",
    href: "/research",
    summary: "Finished research questions, including the ones that failed.",
    items: [
      { href: "/research", label: "All studies", note: "Every finished question in one list" },
      { href: "/research/experiments", label: "Experiment log", note: "Each test, its result and the decision" },
      { href: "/research/courtroom", label: "The oil hedge decision", note: "Why the oil sleeve was rejected" },
      { href: "/research/ai-buildout", label: "The AI build-out test", note: "A public thesis, tested with rules" },
    ],
  },
  {
    key: "method",
    label: "Method",
    href: "/methodology",
    summary: "How results are produced, how the model has changed and what the figures cannot show.",
    items: [
      { href: "/methodology", label: "Methodology", note: "Data, ranking, weighting and risk limits" },
      { href: "/evolution", label: "Model history", note: "From the 1.0 release to the 2.0 lab" },
      { href: "/disclosures", label: "Disclosures", note: "Research and education only" },
    ],
  },
];

// A plain link beside the dropdowns.
export const ABOUT_LINK: NavItem = { href: "/about", label: "About" };

export const DATA_LINKS = [
  { href: "/data/paper_account_registry.json", label: "Paper account registry" },
  { href: "/data/paper_portfolios.json", label: "4 paper accounts" },
  { href: "/data/paper_portfolio_ai.json", label: "AI build-out paper account" },
  { href: "/data/ai_buildout_research.json", label: "AI build-out backtest" },
  { href: "/data/forward_paper_snapshot.json", label: "Forward paper snapshot" },
  { href: "/data/release_snapshot.json", label: "Release snapshot" },
  { href: "/data/release_rankings_snapshot.json", label: "20D release rankings" },
  { href: "/data/candidate_funnel_snapshot.json", label: "Candidate snapshot" },
] as const;
