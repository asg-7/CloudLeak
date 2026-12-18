import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { FindingDetailView } from "@/components/FindingDetailView";
import type { FindingDetail } from "@/lib/api";

const sampleFinding: FindingDetail = {
  id: "f-1",
  cloud_account_id: "demo-aws-1",
  resource_id: "res-ec2-2",
  region: "us-east-1",
  rule_id: "idle_ec2",
  rule_version: "1.0.0",
  title: "Review candidate: sustained low utilization on staging-worker-idle",
  status: "open",
  confidence_category: "low",
  estimated_monthly_cost: null,
  cost_basis_note: "not available",
  explanation: "Instance i-0demo000000000002 showed CPUUtilization=1.40% over 14d.",
  recommended_investigation: "Confirm workload schedule before taking any action.",
  caveats: ["Memory utilization unavailable (no CloudWatch Agent metric observed)."],
  assigned_to: null,
  collected_at: "2026-12-18T12:00:00Z",
  source: "rule:idle_ec2",
  evidence: [
    {
      metric_name: "CPUUtilization",
      window: "14d",
      threshold: "< 5.0%",
      observed_value: "1.40%",
      sample_count: 14,
      source: "cloudwatch:GetMetricData",
      collected_at: "2026-12-18T12:00:00Z",
    },
  ],
  status_history: [
    {
      id: "h-1",
      from_status: null,
      to_status: "open",
      reason: null,
      note: "Initial deterministic rule evaluation",
      actor: "system",
      collected_at: "2026-12-18T12:00:00Z",
    },
  ],
  request_id: "req-f1",
};

describe("Sprint 8 Finding Detail & Review Controls", () => {
  it("renders evidence window, caveats, optional explain button, and dispatches dismiss action with reason", () => {
    const onReview = vi.fn();
    const onExplain = vi.fn();
    render(<FindingDetailView finding={sampleFinding} onReviewAction={onReview} onExplain={onExplain} />);

    expect(screen.getByText("14d")).toBeInTheDocument();
    expect(screen.getByText("< 5.0%")).toBeInTheDocument();
    expect(screen.getByText(/Memory utilization unavailable/i)).toBeInTheDocument();

    fireEvent.click(screen.getByText("Explain in plain language"));
    expect(onExplain).toHaveBeenCalledTimes(1);

    fireEvent.change(screen.getByLabelText("Dismissal reason"), { target: { value: "scheduled_workload" } });
    fireEvent.click(screen.getByText("Dismiss"));
    expect(onReview).toHaveBeenCalledWith(
      expect.objectContaining({ action: "dismiss", reason: "scheduled_workload" })
    );
  });
});
