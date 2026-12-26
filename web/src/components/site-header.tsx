"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { SalariumLogo } from "@/components/edge-glyph";
import { CloseIcon, MenuIcon } from "@/components/icons";
import { ABOUT_LINK, FOOTER_LINKS, type NavSection } from "@/lib/site-config";

const pathOf = (href: string) => href.split("#", 1)[0];

export default function SiteHeader({ version, sections }: { version: string; sections: NavSection[]; status?: string }) {
  const pathname = usePathname();
  const tools = sections.find((s) => s.key === "tools");
  const menus = sections.filter((s) => s.key !== "tools");
  const [open, setOpen] = useState(false);
  const [menu, setMenu] = useState<string | null>(null);
  const toggleRef = useRef<HTMLButtonElement>(null);
  const panelRef = useRef<HTMLDivElement>(null);
  const navRef = useRef<HTMLElement>(null);
  // True when the open menu was opened by hovering, so the click that usually
  // follows a hover does not immediately close it again.
  const hoverOpened = useRef(false);

  // Mobile panel: Escape closes it and returns focus to the toggle.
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

  // Desktop menus: Escape or a click elsewhere closes the open one.
  useEffect(() => {
    if (!menu) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        navRef.current?.querySelector<HTMLButtonElement>(`[data-menu="${menu}"]`)?.focus();
        setMenu(null);
      }
    };
    const onPointerDown = (event: PointerEvent) => {
      if (!navRef.current?.contains(event.target as Node)) setMenu(null);
    };
    window.addEventListener("keydown", onKeyDown);
    window.addEventListener("pointerdown", onPointerDown);
    return () => {
      window.removeEventListener("keydown", onKeyDown);
      window.removeEventListener("pointerdown", onPointerDown);
    };
  }, [menu]);

  const isCurrent = (href: string) => (pathname === pathOf(href) && !href.includes("#") ? "page" : undefined);
  // One section is marked current: the one whose own address prefixes the
  // page, or failing that the first whose menu links to it.
  const activeKey =
    sections.find((section) => pathname === section.href || pathname.startsWith(`${section.href}/`))?.key ??
    sections.find((section) => section.items.some((item) => pathOf(item.href) === pathname))?.key;
  const inSection = (section: NavSection) => section.key === activeKey;
  const close = () => {
    setMenu(null);
    setOpen(false);
  };

  return (
    <header className="site-header">
      <div className="site-container site-header-inner">
        <Link href="/" onClick={close} aria-label="Salarium home">
          <SalariumLogo />
        </Link>

        <nav ref={navRef} className="site-nav" aria-label="Primary navigation">
          {menus.map((section) => {
            if (section.items.length === 1 && section.items[0].href === section.href) {
              return <Link className="nav-plain" key={section.key} href={section.href} aria-current={isCurrent(section.href)} onClick={close}>{section.label}</Link>;
            }
            const expanded = menu === section.key;
            return (
              <div
                key={section.key}
                className="nav-menu"
                onMouseEnter={() => {
                  hoverOpened.current = true;
                  setMenu(section.key);
                }}
                onMouseLeave={() => setMenu((current) => (current === section.key ? null : current))}
              >
                <button
                  type="button"
                  className="nav-trigger"
                  data-menu={section.key}
                  data-active={inSection(section) || undefined}
                  aria-expanded={expanded}
                  aria-controls={`menu-${section.key}`}
                  onClick={() => {
                    setMenu(expanded && !hoverOpened.current ? null : section.key);
                    hoverOpened.current = false;
                  }}
                >
                  {section.label}
                  <svg aria-hidden="true" viewBox="0 0 10 6" width="10" height="6"><path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.3" /></svg>
                </button>
                <div id={`menu-${section.key}`} className="nav-panel" hidden={!expanded}>
                  <p>{section.summary}</p>
                  <ul>
                    {section.items.map((item) => (
                      <li key={item.href + item.label}>
                        <Link href={item.href} aria-current={isCurrent(item.href)} onClick={close}>
                          <span>{item.label}</span>
                          {item.note && <small>{item.note}</small>}
                        </Link>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            );
          })}
          <Link className="nav-plain" href={ABOUT_LINK.href} aria-current={isCurrent(ABOUT_LINK.href)} onClick={close}>{ABOUT_LINK.label}</Link>
        </nav>

        <div className="site-header-tools">
          <span className="release-tag">Model {version}</span>
          {tools && (
            <Link href={tools.href} className="try-nav" onClick={close} aria-current={isCurrent(tools.href)}>
              {tools.label}<span aria-hidden="true">↗</span>
            </Link>
          )}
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
            {(tools ? [tools, ...menus] : menus).map((section) => (
              <div key={section.key}>
                <h2>{section.label}</h2>
                <ul>
                  {section.items.map((item) => (
                    <li key={item.href + item.label}>
                      <Link href={item.href} aria-current={isCurrent(item.href)} onClick={() => setOpen(false)}>{item.label}</Link>
                    </li>
                  ))}
                </ul>
              </div>
            ))}
            <div>
              <h2>More</h2>
              <ul>
                {FOOTER_LINKS.map((item) => (
                  <li key={item.href}><Link href={item.href} aria-current={isCurrent(item.href)} onClick={() => setOpen(false)}>{item.label}</Link></li>
                ))}
              </ul>
            </div>
          </nav>
        </div>
      )}
    </header>
  );
}
