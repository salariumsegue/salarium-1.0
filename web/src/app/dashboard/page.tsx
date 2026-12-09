import fs from "node:fs";
import path from "node:path";
import type { Metadata } from "next";
import Link from "next/link";
import PortfolioDashboard from "@/components/portfolio-dashboard";
import type { PaperPortfolios } from "@/lib/paper-portfolios";
export const metadata: Metadata = {
  title: "Paper portfolios",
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
        <section className="rs-section" aria-labelledby="ai-account">
          <h2 id="ai-account">A fifth, experimental account: AI Compute Build-out</h2>
          <p>
            A separate $100,000 paper account tests a rules-based version of the AI-infrastructure thesis: the 10 strongest chip, memory, networking, server, power and hosting stocks, against SMH. It runs on its own file so it can never change the four accounts above.{" "}
            <Link href="/research/ai-buildout">Read the backtest, the gates and the account&apos;s record</Link>.
          </p>
        </section>
      </section>
    </main>
  );
}
