import registry from "../../public/data/paper_account_registry.json";

import { NAV_SECTIONS, type NavSection } from "@/lib/site-config";

export type RegistryGroup = { key: string; label: string; href: string; summary: string };
export type RegistryAccount = {
  key: string;
  name: string;
  group: string;
  source: string;
  href: string;
  role: string;
  note: string;
  origin: string;
  hypothesis_id: string | null;
};
export type AccountRegistry = { schema_version: number; updated: string; note: string; groups: RegistryGroup[]; accounts: RegistryAccount[] };

export const ACCOUNT_REGISTRY = registry as AccountRegistry;

// The static sections, with one Portfolios link per registry group. The group
// link carries its account count, so a growing list of lab accounts adds to a
// number instead of lengthening the menu.
export function buildNavSections(): NavSection[] {
  const groupLinks = ACCOUNT_REGISTRY.groups.map((group) => {
    const count = ACCOUNT_REGISTRY.accounts.filter((account) => account.group === group.key).length;
    return { href: group.href, label: `${group.label} (${count})`, note: group.summary };
  });
  return NAV_SECTIONS.map((section) =>
    section.key === "performance"
      ? { ...section, items: [...section.items.slice(0, 2), ...groupLinks, ...section.items.slice(2)] }
      : section,
  );
}
