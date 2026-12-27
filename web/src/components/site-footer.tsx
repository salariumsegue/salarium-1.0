import Link from "next/link";

import { CONTACT_EMAIL, DATA_LINKS, FOOTER_LINKS, GITHUB_URL, ISSUES_URL, LINKEDIN_URL, MODEL_CARD_URL, RELEASE_NOTES_URL, type NavSection } from "@/lib/site-config";
import { formatDate } from "@/lib/format";

export default function SiteFooter({ sections, commit, generatedAt }: { sections: NavSection[]; commit: string; generatedAt: string }) {
  return (
    <footer className="site-footer">
      <div className="site-container site-footer-grid">
        {sections.map((section) => (
          <div key={section.key}>
            <h2><Link href={section.href}>{section.label}</Link></h2>
            <ul>
              {(section.key === "research" ? FOOTER_LINKS.filter(item => item.href.startsWith("/research/")) : section.items.filter((item) => item.href !== section.href)).map((item) => <li key={item.href + item.label}><Link href={item.href}>{item.label}</Link></li>)}
            </ul>
          </div>
        ))}
        <div>
          <h2>Data and code</h2>
          <ul>
            {DATA_LINKS.map((link) => <li key={link.href}><a href={link.href}>{link.label} (JSON)</a></li>)}
            <li><a href={GITHUB_URL} target="_blank" rel="noreferrer">Source code on GitHub</a></li>
            <li><a href={MODEL_CARD_URL} target="_blank" rel="noreferrer">Model card</a></li>
            <li><a href={RELEASE_NOTES_URL} target="_blank" rel="noreferrer">Release notes</a></li>
          </ul>
        </div>
        <div>
          <h2>Contact</h2>
          <ul>
            {CONTACT_EMAIL && <li><a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a></li>}
            <li><a href={LINKEDIN_URL} target="_blank" rel="noreferrer">Niall Gillen on LinkedIn</a></li>
            <li><a href={ISSUES_URL} target="_blank" rel="noreferrer">Report an error on GitHub</a></li>
          </ul>
        </div>
        <div>
          <h2>More</h2>
          <ul>
            {FOOTER_LINKS.filter((item) => item.href !== "/disclosures" && !item.href.startsWith("/research/")).map((item) => <li key={item.href}><Link href={item.href}>{item.label}</Link></li>)}
            <li><Link href="/disclosures">Disclosures and limitations</Link></li>
          </ul>
        </div>
      </div>
      <div className="site-container site-footer-base">
        <span>Research and education only. No live trading, no investment advice.</span>
        <span>Release data {formatDate(generatedAt.slice(0, 10))} · commit {commit.slice(0, 7)} · MIT license · © 2026 Niall Gillen</span>
      </div>
    </footer>
  );
}
