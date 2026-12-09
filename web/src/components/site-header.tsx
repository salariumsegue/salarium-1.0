"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { SalariumLogo } from "@/components/edge-glyph";
import { CloseIcon, GitHubIcon, MenuIcon } from "@/components/icons";
import { GITHUB_URL, NAV_GROUPS, PRIMARY_LINKS } from "@/lib/site-config";

export default function SiteHeader({ version }: { version: string; status?: string }) {
  const pathname = usePathname();
  const [open, setOpen] = useState(false);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setOpen(false);
        toggleRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    document.body.style.overflow = "hidden";
    panelRef.current?.querySelector<HTMLAnchorElement>("a")?.focus();
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      document.body.style.overflow = "";
    };
  }, [open]);

  const isCurrent = (href: string) => (pathname === href ? "page" : undefined);

  return (
    <header className="site-header">
      <div className="site-container site-header-inner">
        <Link href="/" onClick={() => setOpen(false)} aria-label="Salarium home">
          <SalariumLogo />
        </Link>

        <nav className="site-nav" aria-label="Primary navigation">
          {PRIMARY_LINKS.map((link) => (
            <Link key={link.href} href={link.href} aria-current={isCurrent(link.href)}>{link.label}</Link>
          ))}
        </nav>

        <div className="site-header-tools">
          <span className="release-tag">Model {version}</span>
          <a href={GITHUB_URL} target="_blank" rel="noreferrer" className="icon-button" aria-label="Salarium source code on GitHub">
            <GitHubIcon className="h-4 w-4" />
          </a>
          <button
            ref={toggleRef}
            type="button"
            className="icon-button mobile-toggle"
            aria-label={open ? "Close menu" : "Open menu"}
            aria-expanded={open}
            aria-controls="mobile-navigation"
            onClick={() => setOpen((value) => !value)}
          >
            {open ? <CloseIcon className="h-5 w-5" /> : <MenuIcon className="h-5 w-5" />}
          </button>
        </div>
      </div>

      {open && (
        <div id="mobile-navigation" ref={panelRef} className="mobile-nav-panel">
          <nav className="site-container" aria-label="All pages">
            {NAV_GROUPS.map((group) => (
              <div key={group.label}>
                <h2>{group.label}</h2>
                <ul>
                  {group.items.map((item) => (
                    <li key={item.href}>
                      <Link href={item.href} aria-current={isCurrent(item.href)} onClick={() => setOpen(false)}>{item.label}</Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
          </nav>
        </div>
      )}
    </header>
  );
}
