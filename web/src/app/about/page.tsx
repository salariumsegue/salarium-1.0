import type { Metadata } from "next";

import Link from "next/link";

import ModelHistory from "./model-history";
import { CONTACT_EMAIL, GITHUB_URL, ISSUES_URL, LINKEDIN_URL, MODEL_CARD_URL, RELEASE_NOTES_URL } from "@/lib/site-config";

export const metadata: Metadata = {
  title: "About",
  description:
    "Why I built Salarium, how it changed from the 1.0 release to the research lab, and how to get in touch.",
  alternates: { canonical: "/about" },
};

export default function AboutPage() {
  return (
    <main id="main-content" className="site-main research-page">
      <section className="site-container">
        <div className="research-credit">Salarium <span aria-hidden="true">/</span> About</div>
        <h1>Who runs this and why</h1>
        <p className="research-lead">
          I&apos;m Niall Gillen, a finance student at Indiana University&apos;s Kelley School of Business. I built Salarium to find out whether a stock-ranking model holds up once every test, cost and failure is published next to it.
        </p>

        <section className="rs-section" aria-labelledby="what-title">
          <h2 id="what-title">What it is now</h2>
          <ul className="hp-links">
            <li><Link href="/lab">A research lab</Link><span>Each week it proposes new stock-selection ideas and attacks them. Most fail, and the failures stay published.</span></li>
            <li><Link href="/core">A frozen control</Link><span>The first model, Core, has been locked since August 2026. Every new idea is measured against it.</span></li>
            <li><Link href="/portfolios">Paper accounts</Link><span>Rules run against real closes with no broker and no real money.</span></li>
          </ul>
          <p className="hp-note" style={{ marginTop: "1rem" }}>
            It is not a fund and gives no investment advice. <Link href="/methodology">How results are tested</Link> · <Link href="/disclosures">Disclosures</Link> · <a href={GITHUB_URL} target="_blank" rel="noreferrer">Source code</a> · <a href={MODEL_CARD_URL} target="_blank" rel="noreferrer">Model card</a> · <a href={RELEASE_NOTES_URL} target="_blank" rel="noreferrer">Release notes</a>
          </p>
        </section>

        <section className="rs-section" aria-labelledby="name-title">
          <h2 id="name-title">The name</h2>
          <p>From the Latin <em>salarium</em>, the root of &ldquo;salary&rdquo;. Here it stands for careful decisions about money.</p>
        </section>
      </section>

      <ModelHistory />

      <section className="site-container rs-section hp-contact" id="contact" aria-labelledby="contact-title">
        <h2 id="contact-title">Questions or corrections</h2>
        <p>If a number here looks wrong, or you want to talk through the method, get in touch.</p>
        <dl>
          {CONTACT_EMAIL && <><dt>Email</dt><dd><a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></dd></>}
          <dt>LinkedIn</dt><dd><a href={LINKEDIN_URL} target="_blank" rel="noreferrer">linkedin.com/in/niallgillen</a></dd>
          <dt>Errors</dt><dd><a href={ISSUES_URL} target="_blank" rel="noreferrer">Open an issue on GitHub</a></dd>
        </dl>
      </section>
    </main>
  );
}

