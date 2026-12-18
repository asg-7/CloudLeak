"use client";

import React from "react";
import type { SyncStatusResponse } from "@/lib/api";

export function SyncStatusBanner({ status }: { status: SyncStatusResponse | null }) {
  if (!status) {
    return null;
  }

  const failed = status.collectors.filter((c) => c.status !== "ok");
  return (
    <section
      aria-label="Collection health"
      className="panel"
      style={{
        marginBottom: 16,
        borderColor: status.partial_coverage ? "var(--warn-amber)" : "var(--border-hairline)",
        background: status.partial_coverage ? "#fffbeb" : "var(--bg-surface)",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
        }}
      >
        <div>
          <strong style={{ fontSize: "0.9rem" }}>
            {status.partial_coverage
              ? "Partial coverage: one or more collectors did not complete cleanly"
              : "Collection health: all configured collectors healthy"}
          </strong>
          {failed.length > 0 && (
            <div style={{ fontSize: "0.82rem", color: "var(--warn-amber)", marginTop: 4 }}>
              {failed.map((c) => (
                <span key={c.collector_name} style={{ marginRight: 12 }}>
                  {c.collector_name}: {c.status}
                  {c.error ? ` (${c.error})` : ""}
                </span>
              ))}
            </div>
          )}
        </div>
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
          {status.collectors.map((c) => (
            <span
              key={c.collector_name}
              className={`badge ${
                c.status === "ok"
                  ? "badge-ok"
                  : c.status === "failed"
                  ? "badge-danger"
                  : "badge-warn"
              }`}
            >
              {c.collector_name}: {c.status}
            </span>
          ))}
        </div>
      </div>
    </section>
  );
}
