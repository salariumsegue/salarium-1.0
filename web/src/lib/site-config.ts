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

// The five header sections. The header dropdowns, the mobile menu and the
// footer all render from this list, so no page depends on a hover menu to be
// found. The Performance section also gains one link per group in
// data/paper_account_registry.json (see lib/navigation.ts), so accounts the
// discovery engine opens appear without a code change.
export type NavItem = { href: string; label: string; note?: string };
export type NavSection = { key: string; label: string; href: string; summary: string; items: NavItem[] };

export const NAV_SECTIONS: NavSection[] = [
  {
    key: "overview",
    label: "Overview",
    href: "/",
    summary: "What Salarium is investigating, what it has found, whether it works and how hard it has been tested.",
    items: [
      { href: "/", label: "Salarium", note: "The open quantitative research lab" },
      { href: "/#status", label: "Research status", note: "Hypotheses tested, survivors and thresholds" },
      { href: "/#findings", label: "Latest findings", note: "What held up and what was rejected" },
      { href: "/#integrity", label: "Research integrity", note: "Independent validation and known limits" },
    ],
  },
  {
    key: "lab",
    label: "Laboratory",
    href: "/lab",
    summary: "Autonomous discovery, machine learning and symbolic search, with every rejected hypothesis kept on the record.",
    items: [
      { href: "/lab", label: "Research intelligence", note: "Generations, models, symbolic search and the weekly schedule" },
      { href: "/lab/discovery", label: "Tested and rejected ideas", note: "Every hypothesis and the attack that killed it" },
      { href: "/lab/data", label: "Data sources", note: "Prices, filings, insider trades and estimates" },
    ],
  },
  {
    key: "performance",
    label: "Performance",
    href: "/portfolios",
    summary: "The Core backtest, live paper accounts and forward forecast validation, each against a benchmark. No broker, no real money.",
    items: [
      { href: "/core/results", label: "Core backtest", note: "Return, risk and drawdown against SPY" },
      { href: "/portfolios", label: "Paper portfolios", note: "Every account, its value and its status" },
      { href: "/lab/forecasts", label: "Forward validation", note: "Dated forecasts scored after the fact" },
      { href: "/core", label: "Core model", note: "The frozen control every idea is measured against" },
      { href: "/core/rebalances", label: "Past rebalances", note: "What Core ranked and held on each date" },
    ],
  },
  {
    key: "research",
    label: "Research",
    href: "/research",
    summary: "Completed studies and the archive of every design experiment, including the ones that failed.",
    items: [
      { href: "/research", label: "Completed studies", note: "Finished questions and the experiment archive" },
      { href: "/research/courtroom", label: "Oil hedge (archived)", note: "Improved drawdown, failed the recovery gate" },
      { href: "/research/ai-buildout", label: "AI infrastructure (archived)", note: "A public thesis, tested with rules" },
    ],
  },
  {
    key: "method",
    label: "Methodology",
    href: "/methodology",
    summary: "Statistical standards, data quality, model architecture and limitations, explained once.",
    items: [
      { href: "/methodology#standards", label: "Statistical standards", note: "Thresholds, holdouts and which pipelines can open accounts" },
      { href: "/methodology#data-quality", label: "Data quality", note: "Survivorship, coverage and point-in-time limits" },
      { href: "/methodology", label: "Model architecture", note: "Core's settings and why each was chosen" },
    ],
  },
  {
    key: "tools",
    label: "Try it",
    href: "/tools",
    summary: "Put the frozen Core model to work yourself. Sandboxes for intuition, not evidence.",
    items: [
      { href: "/tools", label: "All tools", note: "What each tool does and its limits" },
      { href: "/tools/ticker", label: "Test a ticker", note: "Any stock's rank, signals and past forecasts" },
      { href: "/tools/strategy", label: "Build a strategy", note: "Your settings against the Core control" },
    ],
  },
];

// A plain link beside the dropdowns.
export const ABOUT_LINK: NavItem = { href: "/about", label: "About" };

// Secondary pages, reached from the footer and the mobile menu.
export const FOOTER_LINKS: NavItem[] = [
  { href: "/about", label: "About, history and contact" },
  { href: "/disclosures", label: "Disclosures" },
];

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
