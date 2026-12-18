"use client";

import React from "react";
import Link from "next/link";

export function AppShell({
  activeNav,
  isDemo = true,
  children,
}: {
  activeNav: "inventory" | "costs" | "findings" | "scenarios" | "onboarding" | "settings";
  isDemo?: boolean;
  children: React.ReactNode;
}) {
  const links: Array<{ id: typeof activeNav; href: string; label: string }> = [
    { id: "inventory", href: "/", label: "Inventory" },
    { id: "costs", href: "/costs", label: "Cost Dashboard" },
    { id: "findings", href: "/findings", label: "Findings Review" },
    { id: "scenarios", href: "/scenarios", label: "What-If Simulator" },
    { id: "onboarding", href: "/onboarding", label: "Connect Account" },
    { id: "settings", href: "/settings", label: "Alerts & Exports" },
  ];

  return (
    <div className="shell">
      <aside className="rail">
        <div>
          <div style={{ fontWeight: 700, fontSize: "1.15rem", letterSpacing: "-0.02em" }}>CloudLeak</div>
          <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>
            Read-only cloud intelligence
          </div>
          {isDemo && (
            <div style={{ marginTop: 8 }}>
              <span className="badge badge-ok">Demo Workspace (No AWS)</span>
            </div>
          )}
        </div>
        <nav aria-label="Primary navigation" style={{ display: "grid", gap: 4 }}>
          {links.map((l) => (
            <Link
              key={l.id}
              href={l.href}
              className={`nav-link ${activeNav === l.id ? "nav-link-active" : ""}`}
            >
              {l.label}
            </Link>
          ))}
        </nav>
      </aside>
      <main className="main-pane">{children}</main>
    </div>
  );
}
