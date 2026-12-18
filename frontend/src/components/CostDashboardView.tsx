"use client";

import React, { useState } from "react";
import type { AnomaliesResponse, CostsAggregate } from "@/lib/api";

export interface CostFilterValues {
  date_from: string;
  date_to: string;
  account: string;
  region: string;
  service: string;
  tag: string;
}

export function CostDashboardView({
  costs,
  anomalies,
  onApplyFilters,
  onExport,
}: {
  costs: CostsAggregate;
  anomalies?: AnomaliesResponse | null;
  onApplyFilters?: (filters: CostFilterValues) => void;
  onExport?: (format: "csv" | "pdf", filters: CostFilterValues) => void;
}) {
  const [filters, setFilters] = useState<CostFilterValues>({
    date_from: "",
    date_to: "",
    account: "",
    region: "",
    service: "",
    tag: "",
  });

  const maxSvc = Math.max(1, ...costs.by_service.map((s) => s.amount));
  const maxDaily = Math.max(1, ...costs.daily_series.map((d) => d.amount));

  const updateFilter = (key: keyof CostFilterValues, val: string) => {
    const next = { ...filters, [key]: val };
    setFilters(next);
    if (onApplyFilters) onApplyFilters(next);
  };

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section className="panel">
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <input
            aria-label="Date from"
            type="date"
            className="input"
            value={filters.date_from}
            onChange={(e) => updateFilter("date_from", e.target.value)}
          />
          <input
            aria-label="Date to"
            type="date"
            className="input"
            value={filters.date_to}
            onChange={(e) => updateFilter("date_to", e.target.value)}
          />
          <input
            aria-label="Filter account"
            className="input"
            placeholder="Linked account"
            value={filters.account}
            onChange={(e) => updateFilter("account", e.target.value)}
          />
          <input
            aria-label="Filter region"
            className="input"
            placeholder="Region (e.g. us-east-1)"
            value={filters.region}
            onChange={(e) => updateFilter("region", e.target.value)}
          />
          <input
            aria-label="Filter service"
            className="input"
            placeholder="Service"
            value={filters.service}
            onChange={(e) => updateFilter("service", e.target.value)}
          />
          <input
            aria-label="Filter tag"
            className="input"
            placeholder="Tag (key:value)"
            value={filters.tag}
            onChange={(e) => updateFilter("tag", e.target.value)}
          />
          {onExport && (
            <div style={{ display: "flex", gap: 6, marginLeft: "auto" }}>
              <button type="button" className="btn" onClick={() => onExport("csv", filters)}>
                Export CSV
              </button>
              <button type="button" className="btn" onClick={() => onExport("pdf", filters)}>
                Export PDF
              </button>
            </div>
          )}
        </div>
      </section>

      {anomalies && (
        <section className="panel" aria-label="Cost anomalies">
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
            <strong style={{ fontSize: "0.95rem" }}>Statistical Cost Anomalies</strong>
            <span className={`badge ${anomalies.anomaly_count > 0 ? "badge-warn" : "badge-ok"}`}>
              {anomalies.anomaly_count} {anomalies.anomaly_count === 1 ? "anomaly" : "anomalies"} detected
            </span>
          </div>
          {anomalies.items.filter((a) => a.is_anomaly).length > 0 && (
            <ul style={{ margin: "8px 0 0", paddingLeft: 18, fontSize: "0.84rem" }}>
              {anomalies.items
                .filter((a) => a.is_anomaly)
                .map((a, i) => (
                  <li key={`${a.service}-${a.period_start}-${i}`} className="mono">
                    {a.period_start} · {a.service} ({a.region}): observed {costs.currency} {a.observed_amount.toFixed(2)}{" "}
                    vs expected {a.expected_range_low.toFixed(2)}–{a.expected_range_high.toFixed(2)} (+{a.deviation_pct}%)
                  </li>
                ))}
            </ul>
          )}
        </section>
      )}

      <section
        style={{
          display: "grid",
          gridTemplateColumns: "repeat(auto-fit, minmax(240px, 1fr))",
          gap: 16,
        }}
      >
        <div className="panel">
          <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Total Spend ({costs.cost_basis})</div>
          <div className="mono" style={{ fontSize: "1.75rem", fontWeight: 700, marginTop: 4 }}>
            {costs.currency} {costs.total.toFixed(2)}
          </div>
          <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)", marginTop: 6 }}>
            Period: {costs.billing_period.start || "N/A"} to {costs.billing_period.end || "N/A"}
          </div>
        </div>

        <div className="panel">
          <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Month-over-Month</div>
          {costs.month_over_month.status === "available" ? (
            <>
              <div className="mono" style={{ fontSize: "1.4rem", fontWeight: 700, marginTop: 4 }}>
                {costs.month_over_month.delta_pct !== null
                  ? `${costs.month_over_month.delta_pct > 0 ? "+" : ""}${costs.month_over_month.delta_pct}%`
                  : "N/A"}
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)", marginTop: 6 }}>
                {costs.month_over_month.note}
              </div>
            </>
          ) : (
            <>
              <div style={{ fontSize: "1.05rem", fontWeight: 600, marginTop: 6, color: "var(--warn-amber)" }}>
                Insufficient history
              </div>
              <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)", marginTop: 4 }}>
                {costs.month_over_month.note}
              </div>
            </>
          )}
        </div>

        <div className="panel">
          <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Unallocated / Shared Spend</div>
          <div className="mono" style={{ fontSize: "1.4rem", fontWeight: 700, marginTop: 4 }}>
            {costs.currency} {costs.unallocated_amount.toFixed(2)}
          </div>
          <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)", marginTop: 6 }}>
            {costs.unallocated_explanation}
          </div>
        </div>

        <div className="panel">
          <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Last Successful Billing Sync</div>
          <div className="mono" style={{ fontSize: "0.88rem", marginTop: 6 }}>
            {costs.last_successful_billing_sync || "Never synced"}
          </div>
        </div>
      </section>

      <section style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16 }}>
        <div className="panel">
          <h2 style={{ margin: "0 0 12px", fontSize: "1rem" }}>Spend by Service</h2>
          <div style={{ display: "grid", gap: 10 }}>
            {costs.by_service.map((s) => (
              <div key={s.key}>
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem" }}>
                  <span>{s.key}</span>
                  <span className="mono">
                    {costs.currency} {s.amount.toFixed(2)}
                  </span>
                </div>
                <div style={{ height: 6, background: "var(--bg-subtle)", borderRadius: 4, marginTop: 4 }}>
                  <div
                    style={{
                      width: `${Math.max(3, (s.amount / maxSvc) * 100)}%`,
                      height: "100%",
                      background: "var(--accent-teal)",
                      borderRadius: 4,
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="panel">
          <h2 style={{ margin: "0 0 12px", fontSize: "1rem" }}>Spend by Region</h2>
          <table className="data-table">
            <thead>
              <tr>
                <th>Region</th>
                <th>Amount</th>
              </tr>
            </thead>
            <tbody>
              {costs.by_region.map((r) => (
                <tr key={r.key}>
                  <td className="mono">{r.key}</td>
                  <td className="mono">
                    {costs.currency} {r.amount.toFixed(2)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 12px", fontSize: "1rem" }}>Daily Spend Trend</h2>
        <div style={{ display: "flex", alignItems: "flex-end", gap: 8, height: 120 }}>
          {costs.daily_series.map((d) => (
            <div key={d.date} style={{ flex: 1, display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
              <div
                title={`${d.date}: ${costs.currency} ${d.amount.toFixed(2)}`}
                style={{
                  width: "100%",
                  maxWidth: 36,
                  height: `${Math.max(6, (d.amount / maxDaily) * 84)}px`,
                  background: "var(--accent-teal)",
                  borderRadius: "4px 4px 0 0",
                }}
              />
              <span className="mono" style={{ fontSize: "0.7rem", color: "var(--ink-secondary)" }}>
                {d.date.slice(5)}
              </span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
