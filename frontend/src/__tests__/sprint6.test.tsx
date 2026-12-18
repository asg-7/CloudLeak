import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { CostDashboardView } from "@/components/CostDashboardView";
import type { CostsAggregate } from "@/lib/api";

const sampleCosts: CostsAggregate = {
  cloud_account_id: "demo-aws-1",
  total: 284.3,
  unallocated_amount: 9.75,
  unallocated_explanation: "Shared or service-level costs without allocation tags; not attributable to a single resource.",
  currency: "USD",
  cost_basis: "unblended",
  billing_period: { start: "2026-12-11", end: "2026-12-17" },
  last_successful_billing_sync: "2026-12-18T12:00:00Z",
  by_service: [
    { key: "Amazon Elastic Compute Cloud - Compute", amount: 202.0 },
    { key: "AWS Support (Developer)", amount: 9.75 },
  ],
  by_region: [
    { key: "us-east-1", amount: 271.4 },
    { key: "global", amount: 9.75 },
  ],
  daily_series: [
    { date: "2026-12-11", amount: 52.1 },
    { date: "2026-12-12", amount: 35.9 },
  ],
  month_over_month: {
    status: "insufficient_history",
    current_30d_amount: null,
    previous_30d_amount: null,
    delta_amount: null,
    delta_pct: null,
    note: "Insufficient history for month-over-month comparison (7 days available; requires >= 60 days).",
  },
  request_id: "req-s6",
};

describe("Sprint 6 Cost Dashboard", () => {
  it("renders total, unallocated callout, anomaly badge, insufficient-history placeholder, and triggers single filter/export callback", () => {
    const onFilter = vi.fn();
    const onExport = vi.fn();
    render(
      <CostDashboardView
        costs={sampleCosts}
        anomalies={{
          cloud_account_id: "demo-aws-1",
          anomaly_count: 1,
          request_id: "req-anom",
          items: [
            {
              observed_amount: 140,
              expected_range_low: 85,
              expected_range_high: 125,
              deviation_pct: 40,
              period_start: "2026-12-15",
              period_end: "2026-12-15",
              service: "Amazon EC2",
              region: "us-east-1",
              data_completeness: "complete",
              is_anomaly: true,
            },
          ],
        }}
        onApplyFilters={onFilter}
        onExport={onExport}
      />
    );

    expect(screen.getByText(/USD 284\.30/)).toBeInTheDocument();
    expect(screen.getAllByText(/USD 9\.75/).length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText(/Shared or service-level costs without allocation tags/i)).toBeInTheDocument();
    expect(screen.getByText("Insufficient history")).toBeInTheDocument();
    expect(screen.getByText(/1 anomaly detected/i)).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Filter region"), { target: { value: "us-east-1" } });
    expect(onFilter).toHaveBeenCalledTimes(1);
    expect(onFilter).toHaveBeenCalledWith(expect.objectContaining({ region: "us-east-1" }));

    fireEvent.click(screen.getByText("Export CSV"));
    expect(onExport).toHaveBeenCalledWith("csv", expect.objectContaining({ region: "us-east-1" }));
  });
});
