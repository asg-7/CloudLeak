"use client";

import React from "react";
import type { ResourceDetail } from "@/lib/api";

export function ResourceDetailView({ resource }: { resource: ResourceDetail }) {
  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section className="panel">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.35rem" }}>{resource.name || resource.native_id}</h1>
            <div className="mono" style={{ color: "var(--ink-secondary)", fontSize: "0.85rem", marginTop: 4 }}>
              {resource.provider.toUpperCase()} · {resource.resource_type} · {resource.native_id} · {resource.region}
            </div>
          </div>
          <span className="badge badge-neutral">State: {resource.state}</span>
        </div>

        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(auto-fit, minmax(220px, 1fr))",
            gap: 12,
            marginTop: 16,
          }}
        >
          <div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Account ID</div>
            <div className="mono">{resource.account_id}</div>
          </div>
          <div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Owner / Environment</div>
            <div>
              {resource.ownership.owner || "Unassigned"} / {resource.ownership.environment || "Unspecified"}
            </div>
          </div>
          <div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>First Observed</div>
            <div className="mono" style={{ fontSize: "0.82rem" }}>
              {resource.first_observed_at}
            </div>
          </div>
          <div>
            <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Last Observed</div>
            <div className="mono" style={{ fontSize: "0.82rem" }}>
              {resource.last_observed_at}
            </div>
          </div>
        </div>
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 8px", fontSize: "1rem" }}>Cost Provenance</h2>
        <div style={{ fontSize: "0.9rem" }}>
          <div>
            <strong>Status:</strong> {resource.cost_provenance.status}
          </div>
          {resource.cost_provenance.estimated_monthly_cost !== null && (
            <div className="mono">
              Service context: {resource.cost_provenance.currency} {resource.cost_provenance.estimated_monthly_cost} (
              {resource.cost_provenance.cost_basis}, {resource.cost_provenance.billing_period})
            </div>
          )}
          <div style={{ color: "var(--ink-secondary)", marginTop: 4 }}>{resource.cost_provenance.note}</div>
        </div>
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 8px", fontSize: "1rem" }}>Available Utilisation Metrics</h2>
        {resource.available_metrics_summary.length === 0 ? (
          <p style={{ color: "var(--ink-secondary)", margin: 0 }}>
            No metric samples recorded for this resource.
          </p>
        ) : (
          <table className="data-table">
            <thead>
              <tr>
                <th>Metric</th>
                <th>Stat</th>
                <th>Value</th>
                <th>Memory Available</th>
                <th>Source</th>
              </tr>
            </thead>
            <tbody>
              {resource.available_metrics_summary.map((m, idx) => (
                <tr key={`${m.metric_name}-${idx}`}>
                  <td className="mono">{m.metric_name}</td>
                  <td>{m.stat_type}</td>
                  <td className="mono">
                    {m.value !== null ? `${m.value} ${m.unit}` : "not available"}
                  </td>
                  <td>{m.memory_available ? "Yes" : "Unavailable (no CWAgent)"}</td>
                  <td className="mono" style={{ fontSize: "0.78rem" }}>
                    {m.source}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 8px", fontSize: "1rem" }}>Related Resources & Tags</h2>
        <div style={{ fontSize: "0.88rem" }}>
          <strong>Related IDs:</strong>{" "}
          <span className="mono">
            {resource.related_resource_ids.length > 0 ? resource.related_resource_ids.join(", ") : "None recorded"}
          </span>
        </div>
        <div style={{ marginTop: 8, display: "flex", gap: 6, flexWrap: "wrap" }}>
          {Object.entries(resource.tags).map(([k, v]) => (
            <span key={k} className="badge badge-neutral mono">
              {k}={v}
            </span>
          ))}
        </div>
      </section>
    </div>
  );
}
