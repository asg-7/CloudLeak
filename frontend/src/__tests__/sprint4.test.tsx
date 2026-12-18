import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { InventoryView } from "@/components/InventoryView";
import { ResourceDetailView } from "@/components/ResourceDetailView";
import { SyncStatusBanner } from "@/components/SyncStatusBanner";
import type { ResourceDetail, ResourceSummary, SyncStatusResponse } from "@/lib/api";
import demoFixture from "../../../fixtures/demo/basic_demo.json";

const demoResources: ResourceSummary[] = demoFixture.resources.map((r) => ({
  id: r.id,
  cloud_account_id: "demo-aws-1",
  provider: "aws",
  account_id: "123456789012",
  region: r.region,
  resource_type: r.resource_type,
  native_id: r.native_id,
  arn: r.arn,
  name: r.name,
  state: r.state,
  tags: r.tags as Record<string, string>,
  first_observed_at: "2026-11-18T12:00:00Z",
  last_observed_at: "2026-12-18T12:00:00Z",
  collected_at: "2026-12-18T12:00:00Z",
  source: r.source,
}));

describe("Sprint 4 Inventory, Detail, Sync Banner, and Zero-Secret Storage", () => {
  it("renders 12 demo resources and supports type filtering", () => {
    render(<InventoryView resources={demoResources} total={12} />);
    expect(screen.getByText(/Showing 12 of 12 observed resources/i)).toBeInTheDocument();
    const select = screen.getByLabelText("Filter by resource type");
    fireEvent.change(select, { target: { value: "ec2_instance" } });
    expect(screen.getByText(/Showing 3 of 12 observed resources/i)).toBeInTheDocument();
  });

  it("renders partial coverage banner when a collector fails", () => {
    const status: SyncStatusResponse = {
      cloud_account_id: "demo-aws-1",
      partial_coverage: true,
      request_id: "req-1",
      collectors: [
        { collector_name: "ec2", status: "ok", last_success_at: null, last_run_at: null, error: null, api_calls_used: 2 },
        { collector_name: "rds", status: "failed", last_success_at: null, last_run_at: null, error: "AccessDenied", api_calls_used: 1 },
      ],
    };
    render(<SyncStatusBanner status={status} />);
    expect(screen.getByText(/Partial coverage/i)).toBeInTheDocument();
    expect(screen.getByText(/rds: failed \(AccessDenied\)/i)).toBeInTheDocument();
  });

  it("renders resource detail fields and keeps browser storage free of secrets", () => {
    const detail: ResourceDetail = {
      ...demoResources[0],
      ownership: { owner: "platform", environment: "prod", cost_center: "eng-core" },
      native_payload: { instance_type: "t3.large" },
      related_resource_ids: ["res-ebs-1"],
      available_metrics_summary: [
        {
          metric_name: "CPUUtilization",
          stat_type: "p95",
          value: 42.5,
          unit: "Percent",
          memory_available: false,
          window_start: "2026-12-04T12:00:00Z",
          window_end: "2026-12-18T12:00:00Z",
          source: "cloudwatch:GetMetricData",
        },
      ],
      cost_provenance: {
        status: "service_level_context_only",
        estimated_monthly_cost: 202.0,
        currency: "USD",
        cost_basis: "unblended",
        billing_period: "2026-12-11..2026-12-18",
        source: "ce:GetCostAndUsage",
        note: "Service-level aggregate context only",
      },
      linked_finding_ids: [],
    };
    render(<ResourceDetailView resource={detail} />);
    expect(screen.getByText("api-gateway-prod")).toBeInTheDocument();
    expect(screen.getByText(/res-ebs-1/)).toBeInTheDocument();
    expect(screen.getByText(/Unavailable \(no CWAgent\)/)).toBeInTheDocument();
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });
});
