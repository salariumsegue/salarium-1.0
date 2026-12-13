import type { Metadata, Viewport } from "next";
import type { ReactNode } from "react";
import { Analytics } from "@vercel/analytics/next";
import { SpeedInsights } from "@vercel/speed-insights/next";

import "@fontsource/ibm-plex-sans/latin-400.css";
import "@fontsource/ibm-plex-sans/latin-500.css";
import "@fontsource/ibm-plex-sans/latin-600.css";
import "@fontsource/ibm-plex-mono/latin-400.css";
import "@fontsource/ibm-plex-mono/latin-500.css";
import "@fontsource/barlow/latin-500.css";
import "@fontsource/barlow/latin-600.css";
import "./globals.css";

import SiteFooter from "@/components/site-footer";
import SiteHeader from "@/components/site-header";
import { buildNavSections } from "@/lib/navigation";
import { SITE_URL } from "@/lib/site-config";
import { loadReleaseSnapshot } from "@/lib/site-data";

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  title: {
    default: "Salarium — Open Stock Research Lab",
    template: "%s | Salarium",
  },
  description:
    "Open Quantitative Research on stock selection: a lab that proposes ideas every week, attacks each one and publishes the failures, with a frozen control model and paper accounts.",
  applicationName: "Salarium",
  authors: [{ name: "Niall Gillen" }],
  creator: "Niall Gillen",
  publisher: "Salarium",
  category: "Finance and quantitative research",
  keywords: [
    "quantitative finance",
    "equity research",
    "machine learning",
    "portfolio construction",
    "walk-forward backtest",
    "risk management",
    "open source",
  ],
  alternates: { canonical: "/" },
  manifest: "/manifest.webmanifest",
  icons: {
    icon: "/salarium-mark.svg",
    shortcut: "/salarium-mark.svg",
    apple: "/salarium-mark.svg",
  },
  openGraph: {
    type: "website",
    url: SITE_URL,
    siteName: "Salarium",
    title: "Salarium — Open Stock Research Lab",
    description:
      "Review research candidates, paper portfolios, model rules, and historical results.",
    images: [{ url: "/opengraph-image", width: 1200, height: 630 }],
  },
  twitter: {
    card: "summary_large_image",
    title: "Salarium — Open Stock Research Lab",
    description:
      "Review research candidates, paper portfolios, model rules, and historical results.",
    images: ["/opengraph-image"],
  },
  robots: {
    index: true,
    follow: true,
  },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  colorScheme: "dark",
  themeColor: "#000000",
};

export default function RootLayout({ children }: Readonly<{ children: ReactNode }>) {
  const release = loadReleaseSnapshot();
  const navSections = buildNavSections();
  const structuredData = {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "Salarium",
    applicationCategory: "FinanceApplication",
    operatingSystem: "Web",
    description: metadata.description,
    url: SITE_URL,
    author: {
      "@type": "Person",
      name: "Niall Gillen",
    },
    codeRepository: "https://github.com/salariumsegue/salarium-1.0",
    softwareVersion: release.release.version,
    isAccessibleForFree: true,
  };

  return (
    <html lang="en">
      <body>
        <a href="#main-content" className="skip-link">Skip to content</a>
        <div className="flex min-h-screen flex-col">
          <SiteHeader version={release.release.version} status={release.release.status} sections={navSections} />
          <div className="flex-1">{children}</div>
          <SiteFooter sections={navSections} commit={release.provenance.git_commit} generatedAt={release.generated_at_utc} />
        </div>
        <script
          type="application/ld+json"
          dangerouslySetInnerHTML={{ __html: JSON.stringify(structuredData) }}
        />
        <Analytics />
        <SpeedInsights />
      </body>
    </html>
  );
}
