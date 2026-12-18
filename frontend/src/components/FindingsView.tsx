"use client";

import React, { useState } from "react";
import Link from "next/link";
import type { FindingSummary } from "@/lib/api";

export function FindingsView({
  findings,
  onExport,
}: {
  findings: FindingSummary[];
  onExport?: (format: "csv" | "pdf", filters: { rule_id: string; status: string }) => void;
}) {
  const [statusFilter, setStatusFilter] = useState("");
  const [ruleFilter, setRuleFilter] = useState("");

  const filtered = findings.filter((f) => {
    if (statusFilter && f.status !== statusFilter) return false;
    if (ruleFilter && f.rule_id !== ruleFilter) return false;
    return true;
  });

  const rules = Array.from(new Set(findings.map((f) => f.rule_id))).sort();

  return (
    <div className="panel">
      <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12, marginBottom: 14 }}>
        <div>
          <h2 style={{ margin: 0, fontSize: "1.05rem" }}>Review Candidates</h2>
          <p style={{ margin: "2px 0 0", color: "var(--ink-secondary)", fontSize: "0.85rem" }}>
            Deterministic evidence-backed findings requiring human investigation.
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <select
            aria-label="Filter by rule"
            className="select"
            value={ruleFilter}
            onChange={(e) => setRuleFilter(e.target.value)}
          >
            <option value="">All rules</option>
            {rules.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
          <select
            aria-label="Filter by status"
            className="select"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="open">open</option>
            <option value="reviewed">reviewed</option>
            <option value="dismissed">dismissed</option>
            <option value="reopened">reopened</option>
          </select>
          {onExport && (
            <>
              <button
                type="button"
                className="btn"
                onClick={() => onExport("csv", { rule_id: ruleFilter, status: statusFilter })}
              >
                Export CSV
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => onExport("pdf", { rule_id: ruleFilter, status: statusFilter })}
              >
                Export PDF
              </button>
            </>
          )}
        </div>
      </div>

      <table className="data-table">
        <thead>
          <tr>
            <th>Candidate</th>
            <th>Rule / Version</th>
            <th>Confidence</th>
            <th>Status</th>
            <th>Estimated Monthly Cost</th>
          </tr>
        </thead>
        <tbody>
          {filtered.map((f) => (
            <tr key={f.id}>
              <td>
                <Link
                  href={`/findings/${f.id}`}
                  style={{ color: "var(--accent-teal)", fontWeight: 600, textDecoration: "none" }}
                >
                  {f.title}
                </Link>
                <div style={{ fontSize: "0.8rem", color: "var(--ink-secondary)", marginTop: 2 }}>
                  {f.explanation}
                </div>
              </td>
              <td className="mono">
                {f.rule_id} v{f.rule_version}
              </td>
              <td>
                <span className={`badge ${f.confidence_category === "high" ? "badge-ok" : "badge-warn"}`}>
                  {f.confidence_category}
                </span>
              </td>
              <td>
                <span className="badge badge-neutral">{f.status}</span>
              </td>
              <td className="mono">
                {f.estimated_monthly_cost !== null ? `$${f.estimated_monthly_cost.toFixed(2)}` : f.cost_basis_note}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
