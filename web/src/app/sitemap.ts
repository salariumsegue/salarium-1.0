import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site-config";

const routes = ["", "/portfolios", "/portfolios/core", "/core", "/core/results", "/core/rebalances", "/lab", "/lab/discovery", "/lab/runs", "/lab/data", "/lab/forecasts", "/research", "/research/experiments", "/research/courtroom", "/research/ai-buildout", "/methodology", "/evolution", "/about", "/disclosures", "/tools", "/tools/ticker", "/tools/strategy", "/tools/challenge"];

export default function sitemap(): MetadataRoute.Sitemap {
  return routes.map((route) => ({
    url: `${SITE_URL}${route}`,
    changeFrequency: route === "" ? "weekly" : "monthly",
    priority: route === "" ? 1 : 0.75,
  }));
}
