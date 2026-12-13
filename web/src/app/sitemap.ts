import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site-config";

const routes = ["", "/portfolios", "/portfolios/core", "/core", "/core/results", "/core/rebalances", "/lab", "/lab/discovery", "/lab/data", "/lab/forecasts", "/research", "/research/courtroom", "/research/ai-buildout", "/methodology", "/about", "/disclosures", "/tools", "/tools/ticker", "/tools/strategy"];

export default function sitemap(): MetadataRoute.Sitemap {
  return routes.map((route) => ({
    url: `${SITE_URL}${route}`,
    changeFrequency: route === "" ? "weekly" : "monthly",
    priority: route === "" ? 1 : 0.75,
  }));
}
