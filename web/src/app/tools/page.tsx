import type { Metadata } from "next";
import Link from "next/link";
import { ToolLaunch } from "@/components/tool-launch";
import latest from "../../../public/data/visitor/latest.json";
import { formatDate } from "@/lib/format";

export const metadata: Metadata = {
  title: "Try it",
  description: "Look up a stock’s Core rank, inspect its forecast record or compare a strategy with Core and SPY.",
  alternates: { canonical: "/tools" },
};

export default function ToolsPage() {
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium <span aria-hidden="true">/</span> Try it</div>
        <h1>Explore the Core model</h1>
        <p className="research-lead">Start with one stock or test an entire portfolio. Both tools use the same stock rankings and leave the published research unchanged.</p>
      </section>
      <ToolLaunch full />
      <section className="site-container rs-section">
        <h2>How to read the results</h2>
        <p>Core’s training data ends on {formatDate(latest.model.training_end)}. Historical simulations use today’s stock universe and can favor survivors. Changing settings repeatedly can make a strategy look stronger by chance.</p>
        <p className="hp-note"><Link href="/lab/forecasts">Forward validation</Link> · <Link href="/methodology">Model methodology</Link> · <Link href="/disclosures">Limitations</Link></p>
      </section>
    </main>
  );
}
