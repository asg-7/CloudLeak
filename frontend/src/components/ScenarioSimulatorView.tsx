"use client";

import React, { useState } from "react";
import type { ScenarioResult } from "@/lib/api";

export function ScenarioSimulatorView({
  result,
  onRunScenario,
}: {
  result: ScenarioResult | null;
  onRunScenario?: (payload: {
    scenario_type: string;
    pricing_region: string;
    operating_hours: number;
    current_config: Record<string, unknown>;
    proposed_config: Record<string, unknown>;
  }) => void;
}) {
  const [scenarioType, setScenarioType] = useState("instance_family_change");
  const [currentSku, setCurrentSku] = useState("m5.large");
  const [proposedSku, setProposedSku] = useState("t3.medium");
  const [region, setRegion] = useState("us-east-1");
  const [operatingHours, setOperatingHours] = useState(730);

  return (
    <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, alignItems: "start" }}>
      <section className="panel">
        <h2 style={{ margin: "0 0 12px", fontSize: "1.05rem" }}>Scenario Builder</h2>
        <div style={{ display: "grid", gap: 10 }}>
          <label>
            <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Scenario Type</div>
            <select
              aria-label="Scenario type"
              className="select"
              style={{ width: "100%" }}
              value={scenarioType}
              onChange={(e) => setScenarioType(e.target.value)}
            >
              <option value="instance_family_change">Instance family / size change</option>
              <option value="scheduled_stop">Scheduled non-prod stop</option>
              <option value="storage_capacity_change">Storage capacity change</option>
              <option value="retention_change">Snapshot retention change</option>
              <option value="regional_price_comparison">Regional price comparison</option>
            </select>
          </label>
          <label>
            <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Region</div>
            <input
              aria-label="Pricing region"
              className="input"
              style={{ width: "100%" }}
              value={region}
              onChange={(e) => setRegion(e.target.value)}
            />
          </label>
          <label>
            <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Current SKU</div>
            <input
              aria-label="Current SKU"
              className="input"
              style={{ width: "100%" }}
              value={currentSku}
              onChange={(e) => setCurrentSku(e.target.value)}
            />
          </label>
          <label>
            <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Proposed SKU</div>
            <input
              aria-label="Proposed SKU"
              className="input"
              style={{ width: "100%" }}
              value={proposedSku}
              onChange={(e) => setProposedSku(e.target.value)}
            />
          </label>
          <label>
            <div style={{ fontSize: "0.82rem", color: "var(--ink-secondary)" }}>Operating Hours / Month</div>
            <input
              aria-label="Operating hours"
              type="number"
              className="input"
              style={{ width: "100%" }}
              value={operatingHours}
              onChange={(e) => setOperatingHours(Number(e.target.value))}
            />
          </label>
          <button
            type="button"
            className="btn btn-primary"
            onClick={() =>
              onRunScenario?.({
                scenario_type: scenarioType,
                pricing_region: region,
                operating_hours: operatingHours,
                current_config: { sku: currentSku },
                proposed_config: { sku: proposedSku },
              })
            }
          >
            Calculate estimated difference
          </button>
        </div>
      </section>

      <section className="panel" aria-label="Scenario result and assumptions">
        <h2 style={{ margin: "0 0 12px", fontSize: "1.05rem" }}>Scenario Estimate & Visible Assumptions</h2>
        {!result ? (
          <p style={{ color: "var(--ink-secondary)", margin: 0 }}>
            Run a scenario to inspect estimated difference and explicit pricing assumptions.
          </p>
        ) : (
          <div style={{ display: "grid", gap: 12 }}>
            <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
              <div>
                <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Estimated Current Cost</div>
                <div className="mono" style={{ fontWeight: 700, fontSize: "1.1rem" }}>
                  {result.current_cost_estimate !== null ? `$${result.current_cost_estimate.toFixed(2)}` : "not available"}
                </div>
              </div>
              <div>
                <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Estimated Scenario Cost</div>
                <div className="mono" style={{ fontWeight: 700, fontSize: "1.1rem" }}>
                  {result.scenario_cost_estimate !== null ? `$${result.scenario_cost_estimate.toFixed(2)}` : "not available"}
                </div>
              </div>
              <div>
                <div style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>Estimated Difference</div>
                <div className="mono" style={{ fontWeight: 700, fontSize: "1.1rem", color: "var(--accent-teal)" }}>
                  {result.estimated_difference !== null ? `$${result.estimated_difference.toFixed(2)}/mo` : "not available"}
                </div>
              </div>
            </div>

            <div style={{ background: "var(--bg-subtle)", padding: 12, borderRadius: 6 }} aria-label="Assumptions panel">
              <strong style={{ fontSize: "0.88rem" }}>Explicit Assumptions</strong>
              <ul style={{ margin: "6px 0 0", paddingLeft: 18, fontSize: "0.84rem" }}>
                <li>Operating hours: {result.assumptions.operating_hours} hrs/mo</li>
                <li>Pricing catalog version: {result.assumptions.pricing_version}</li>
                <li>Excluded costs (never zeroed silently): {result.assumptions.excluded_costs.join(", ")}</li>
              </ul>
            </div>

            <div>
              <strong style={{ fontSize: "0.86rem" }}>Limitations</strong>
              <ul style={{ margin: "4px 0 0", paddingLeft: 18, fontSize: "0.82rem", color: "var(--ink-secondary)" }}>
                {result.limitations.map((lim, i) => (
                  <li key={i}>{lim}</li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </section>
    </div>
  );
}
