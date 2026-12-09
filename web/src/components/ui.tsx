import Link from "next/link";
import type { ReactNode } from "react";

import { ArrowRightIcon, ArrowUpRightIcon } from "@/components/icons";

export function PageIntro({
  eyebrow,
  title,
  description,
  aside,
}: {
  eyebrow: string;
  title: string;
  /** Kept for older call sites; no longer shown. A second muted headline line was decoration. */
  muted?: string;
  description: string;
  aside?: ReactNode;
}) {
  return (
    <div className="grid gap-8 border-b border-rule pb-10 lg:grid-cols-[1fr_auto] lg:items-end">
      <div className="max-w-4xl">
        <p className="eyebrow text-gain">{eyebrow}</p>
        <h1 className="mt-5 max-w-[20ch] text-4xl font-semibold leading-[0.96] tracking-[-0.045em] sm:text-5xl lg:text-6xl">
          {title}
        </h1>
        <p className="mt-6 max-w-3xl text-base leading-7 text-ink-2 sm:text-lg">{description}</p>
      </div>
      {aside}
    </div>
  );
}

export function SectionHeading({
  eyebrow,
  title,
  description,
  action,
}: {
  eyebrow: string;
  title: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="mb-7 flex flex-col gap-5 md:flex-row md:items-end md:justify-between">
      <div className="max-w-2xl">
        <p className="eyebrow">{eyebrow}</p>
        <h2 className="mt-3 text-2xl font-semibold tracking-[-0.035em] sm:text-3xl">{title}</h2>
        {description && <p className="mt-3 text-sm leading-6 text-ink-2">{description}</p>}
      </div>
      {action}
    </div>
  );
}

export function MetricCard({
  label,
  value,
  detail,
  tone = "default",
}: {
  label: string;
  value: string;
  detail: string;
  tone?: "default" | "positive" | "negative";
}) {
  const color = tone === "positive" ? "text-gain" : tone === "negative" ? "text-loss" : "text-ink";
  return (
    <div className="metric-card">
      <p className="text-xs font-medium tracking-normal text-ink-3">{label}</p>
      <p className={`mt-5 tabular-nums text-2xl tracking-[-0.04em] sm:text-3xl ${color}`}>{value}</p>
      <p className="mt-2 text-xs leading-5 text-ink-3">{detail}</p>
    </div>
  );
}

export function StatusBadge({ children, tone = "neutral" }: { children: ReactNode; tone?: "positive" | "negative" | "neutral" }) {
  const classes = tone === "positive"
    ? "border-gain/25 bg-gain/[0.06] text-gain"
    : tone === "negative"
      ? "border-loss/25 bg-loss/[0.06] text-loss"
      : "border-rule bg-ink/[0.03] text-ink-2";
  return <span className={`inline-flex items-center border px-2.5 py-1 tabular-nums text-xs tracking-normal ${classes}`}>{children}</span>;
}

export function InternalCta({ href, children, secondary = false }: { href: string; children: ReactNode; secondary?: boolean }) {
  return (
    <Link href={href} className={secondary ? "button-secondary" : "button-primary"}>
      {children}<ArrowRightIcon className="h-4 w-4" />
    </Link>
  );
}

export function ExternalCta({ href, children, secondary = true }: { href: string; children: ReactNode; secondary?: boolean }) {
  return (
    <a href={href} target="_blank" rel="noreferrer" className={secondary ? "button-secondary" : "button-primary"}>
      {children}<ArrowUpRightIcon className="h-4 w-4" />
    </a>
  );
}

export function PlainEnglish({ children }: { children: ReactNode }) {
  return (
    <div className="border-l-2 border-gain/50 bg-gain/[0.035] px-5 py-4">
      <p className="text-xs font-semibold tracking-normal text-gain">In plain English</p>
      <div className="mt-2 text-sm leading-6 text-ink-2">{children}</div>
    </div>
  );
}

export function DisclosurePanel({ items }: { items: string[] }) {
  return (
    <section className="border border-loss/20 bg-loss/[0.025] p-6 sm:p-8">
      <div className="grid gap-6 lg:grid-cols-[220px_1fr]">
        <div>
          <p className="eyebrow text-loss">Read the limits</p>
          <p className="mt-3 text-sm leading-6 text-ink-3">What these figures include, and what they leave out.</p>
        </div>
        <div className="grid gap-3 md:grid-cols-2">
          {items.map((item) => (
            <div key={item} className="flex gap-3 text-sm leading-6 text-ink-2">
              <span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-loss" />
              <span>{item}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  );
}
