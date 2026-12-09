import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import PortfolioDashboard from "@/components/portfolio-dashboard";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
export const metadata: Metadata = {
  title: "4 paper portfolios",
  alternates: { canonical: "/dashboard" },
};
export default function DashboardPage() {
  const data = JSON.parse(
    fs.readFileSync(
      path.join(process.cwd(), "public/data/paper_portfolios.json"),
      "utf8",
    ),
  ) as PaperPortfolios;
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <h1>The 4 paper portfolios</h1>
        <p className="research-lead">
          Core, Defensive, Drawdown Control and the experimental Oil Diversifier
          each started with $100,000 on the same day and follow their own published
          rules against the same market closes. No broker, no real money.
        </p>
        <PortfolioDashboard data={data} />
      </section>
    </main>
  );
}
