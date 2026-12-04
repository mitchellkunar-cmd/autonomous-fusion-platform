"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

interface NavSection {
  title: string;
  items: NavItem[];
}

interface NavItem {
  label: string;
  href: string;
}

const navSections: NavSection[] = [
  {
    title: "Overview",
    items: [{ label: "Dashboard", href: "/" }],
  },
  {
    title: "Agents",
    items: [
      { label: "Agent Workspace", href: "/workspace" },
      { label: "Data Explorer", href: "/explorer" },
      { label: "Actions", href: "/actions" },
      { label: "FBDI Studio", href: "/fbdi" },
      { label: "Setup Planner", href: "/setup" },
    ],
  },
  {
    title: "Testing",
    items: [{ label: "Test Center", href: "/tests" }],
  },
  {
    title: "Governance",
    items: [
      { label: "Audit Trail", href: "/audit" },
      { label: "Policy Manager", href: "/policies" },
    ],
  },
  {
    title: "System",
    items: [
      { label: "Knowledge Base", href: "/knowledge-base" },
      { label: "Settings", href: "/settings" },
    ],
  },
];

export default function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex w-[240px] flex-col bg-bg border-r border-border">
      {/* Logo */}
      <div className="flex h-14 items-center px-5">
        <div>
          <p className="font-heading text-[15px] font-bold text-text-primary tracking-tight">
            AFP
          </p>
          <p className="text-[10px] font-medium text-text-faint tracking-wide">
            Autonomous Fusion Platform
          </p>
        </div>
      </div>

      {/* Navigation */}
      <nav className="flex-1 overflow-y-auto px-3 py-3">
        {navSections.map((section) => (
          <div key={section.title} className="mb-5">
            <p className="mb-1 px-3 text-[10px] font-semibold uppercase tracking-widest text-text-faint">
              {section.title}
            </p>
            {section.items.map((item) => {
              const active =
                item.href === "/"
                  ? pathname === "/"
                  : pathname.startsWith(item.href);
              return (
                <Link
                  key={item.href}
                  href={item.href}
                  className={`flex items-center rounded-card px-3 py-[7px] text-[13px] font-medium transition-colors ${
                    active
                      ? "border-l-2 border-accent text-text-primary bg-bg-card"
                      : "border-l-2 border-transparent text-text-muted hover:text-text-secondary hover:bg-bg-card"
                  }`}
                >
                  {item.label}
                </Link>
              );
            })}
          </div>
        ))}
      </nav>

      {/* Footer */}
      <div className="border-t border-border px-5 py-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="dot dot-ok" />
            <span className="text-xs text-text-muted">Gateway</span>
          </div>
          <span className="text-[10px] text-text-faint">v1.1.0</span>
        </div>
      </div>
    </aside>
  );
}
