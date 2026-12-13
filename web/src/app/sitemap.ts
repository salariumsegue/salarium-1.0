import type { MetadataRoute } from "next";

import { SITE_URL } from "@/lib/site-config";

const routes = ["/dashboard", "/replay", "/research/courtroom", "/research/ai-buildout", "", "/methodology", "/research", "/research/performance", "/research/experiments", "/lab/discovery", "/about", "/disclosures"];

export default function sitemap(): MetadataRoute.Sitemap {
  return routes.map((route) => ({
    url: `${SITE_URL}${route}`,
    changeFrequency: route === "" ? "weekly" : "monthly",
    priority: route === "" ? 1 : 0.75,
  }));
}
