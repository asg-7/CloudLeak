import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ScenarioSimulatorView } from "@/components/ScenarioSimulatorView";
import type { ScenarioResult } from "@/lib/api";

const sampleScenario: ScenarioResult = {
  id: "sc-1",
  cloud_account_id: "demo-aws-1",
  resource_id: "res-ec2-2",
  region: "us-east-1",
  scenario_type: "instance_family_change",
  estimate_status: "estimated",
  current_cost_estimate: 70.08,
  scenario_cost_estimate: 30.37,
  estimated_difference: 39.71,
  assumptions: {
    operating_hours: 730,
    pricing_version: "2026.12.01",
    pricing_source_timestamp: "2026-12-01T00:00:00Z",
    excluded_costs: ["data_transfer", "ancillary"],
    parameters: {},
  },
  limitations: ["Estimated difference only; excludes data transfer and ancillary charges."],
  collected_at: "2026-12-18T12:00:00Z",
  request_id: "req-sc1",
};

describe("Sprint 11 What-If Simulator", () => {
  it("displays assumptions panel prominently and never labels output guaranteed savings", () => {
    render(<ScenarioSimulatorView result={sampleScenario} />);
    expect(screen.getByLabelText("Assumptions panel")).toBeInTheDocument();
    expect(screen.getByText(/Pricing catalog version: 2026\.12\.01/)).toBeInTheDocument();
    expect(screen.getByText(/data_transfer, ancillary/)).toBeInTheDocument();
    expect(screen.queryByText(/guaranteed savings/i)).not.toBeInTheDocument();
  });
});
