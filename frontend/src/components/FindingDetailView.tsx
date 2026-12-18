"use client";

import React, { useState } from "react";
import type { FindingDetail } from "@/lib/api";

export function FindingDetailView({
  finding,
  onReviewAction,
  onExplain,
  explanationText,
}: {
  finding: FindingDetail;
  onReviewAction?: (payload: { action: string; reason?: string; note: string }) => void;
  onExplain?: () => void;
  explanationText?: string | null;
}) {
  const [note, setNote] = useState("");
  const [reason, setReason] = useState("intentional_standby");

  return (
    <div style={{ display: "grid", gap: 16 }}>
      <section className="panel">
        <div style={{ display: "flex", justifyContent: "space-between", flexWrap: "wrap", gap: 12 }}>
          <div>
            <h1 style={{ margin: 0, fontSize: "1.3rem" }}>{finding.title}</h1>
            <div className="mono" style={{ color: "var(--ink-secondary)", fontSize: "0.82rem", marginTop: 4 }}>
              {finding.rule_id} v{finding.rule_version} · {finding.region} · Confidence: {finding.confidence_category}
            </div>
          </div>
          <span className="badge badge-neutral">Status: {finding.status}</span>
        </div>

        <p style={{ marginTop: 12 }}>{finding.explanation}</p>
        <div style={{ fontSize: "0.9rem" }}>
          <strong>Recommended investigation:</strong> {finding.recommended_investigation}
        </div>
        <div style={{ fontSize: "0.9rem", marginTop: 6 }}>
          <strong>Estimated monthly cost:</strong>{" "}
          <span className="mono">
            {finding.estimated_monthly_cost !== null
              ? `$${finding.estimated_monthly_cost.toFixed(2)} (${finding.cost_basis_note})`
              : finding.cost_basis_note}
          </span>
        </div>
        {onExplain && (
          <div style={{ marginTop: 12 }}>
            <button type="button" className="btn" onClick={onExplain}>
              Explain in plain language
            </button>
            {explanationText && (
              <p style={{ marginTop: 8, padding: 10, background: "var(--bg-subtle)", borderRadius: 6, fontSize: "0.88rem" }}>
                {explanationText}
              </p>
            )}
          </div>
        )}
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 8px", fontSize: "1rem" }}>Evidence Window & Thresholds</h2>
        <table className="data-table">
          <thead>
            <tr>
              <th>Metric</th>
              <th>Observation Window</th>
              <th>Threshold</th>
              <th>Observed Value</th>
              <th>Samples</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {finding.evidence.map((e, i) => (
              <tr key={`${e.metric_name}-${i}`}>
                <td className="mono">{e.metric_name}</td>
                <td className="mono">{e.window}</td>
                <td className="mono">{e.threshold}</td>
                <td className="mono">{e.observed_value}</td>
                <td className="mono">{e.sample_count}</td>
                <td className="mono" style={{ fontSize: "0.78rem" }}>{e.source}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="panel" style={{ borderColor: "var(--warn-amber)" }}>
        <h2 style={{ margin: "0 0 8px", fontSize: "1rem" }}>Caveats & Limitations</h2>
        <ul style={{ margin: 0, paddingLeft: 20 }}>
          {finding.caveats.map((c, idx) => (
            <li key={idx}>{c}</li>
          ))}
        </ul>
      </section>

      <section className="panel">
        <h2 style={{ margin: "0 0 10px", fontSize: "1rem" }}>Human Review Controls</h2>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap", alignItems: "center" }}>
          <input
            aria-label="Review note"
            className="input"
            style={{ minWidth: 260 }}
            placeholder="Investigation note..."
            value={note}
            onChange={(e) => setNote(e.target.value)}
          />
          <select
            aria-label="Dismissal reason"
            className="select"
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          >
            <option value="intentional_standby">Intentional standby</option>
            <option value="compliance">Required for compliance</option>
            <option value="scheduled_workload">Scheduled workload</option>
            <option value="inaccurate_cost">Cost estimate inaccurate</option>
            <option value="false_positive">False positive</option>
            <option value="other">Other</option>
          </select>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => onReviewAction?.({ action: "review", note })}
          >
            Mark reviewed
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => onReviewAction?.({ action: "dismiss", reason, note })}
          >
            Dismiss
          </button>
          <button
            type="button"
            className="btn"
            onClick={() => onReviewAction?.({ action: "reopen", note })}
          >
            Reopen
          </button>
        </div>

        <h3 style={{ margin: "16px 0 8px", fontSize: "0.92rem" }}>Status History</h3>
        <table className="data-table">
          <thead>
            <tr>
              <th>Transition</th>
              <th>Reason</th>
              <th>Note</th>
              <th>Actor</th>
            </tr>
          </thead>
          <tbody>
            {finding.status_history.map((h) => (
              <tr key={h.id}>
                <td className="mono">
                  {h.from_status || "init"} → {h.to_status}
                </td>
                <td>{h.reason || "—"}</td>
                <td>{h.note || "—"}</td>
                <td>{h.actor}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>
    </div>
  );
}
