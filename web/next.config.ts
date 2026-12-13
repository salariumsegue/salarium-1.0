import type { NextConfig } from "next";

const securityHeaders = [
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "strict-origin-when-cross-origin" },
  {
    key: "Permissions-Policy",
    value: "camera=(), microphone=(), geolocation=(), browsing-topics=()",
  },
  {
    key: "Cross-Origin-Opener-Policy",
    value: "same-origin",
  },
];

const nextConfig: NextConfig = {
  poweredByHeader: false,
  reactStrictMode: true,
  async redirects() {
    // Pages retired in the December 2026 trim keep their old links working.
    return [
      { source: "/architecture", destination: "/methodology", permanent: true },
      { source: "/dependencies", destination: "/portfolios", permanent: true },
      { source: "/candidates", destination: "/research", permanent: true },
      // December 2026 restructure into Portfolios, Core model, Research lab,
      // Studies and Method. Old addresses move to their new homes.
      { source: "/dashboard", destination: "/portfolios/core", permanent: true },
      { source: "/research/performance", destination: "/core/results", permanent: true },
      { source: "/replay", destination: "/core/rebalances", permanent: true },
      { source: "/results", destination: "/core/results", permanent: true },
      { source: "/history", destination: "/about", permanent: true },
      // December 2026 consolidation into Overview, Laboratory, Performance,
      // Research and Methodology. Merged pages keep their old links working.
      { source: "/evolution", destination: "/about", permanent: true },
      { source: "/lab/runs", destination: "/lab", permanent: true },
      { source: "/research/experiments", destination: "/research", permanent: true },
      { source: "/tools/challenge", destination: "/tools", permanent: true },
    ];
  },
  async headers() {
    return [
      {
        source: "/:path*",
        headers: securityHeaders,
      },
    ];
  },
};

export default nextConfig;
