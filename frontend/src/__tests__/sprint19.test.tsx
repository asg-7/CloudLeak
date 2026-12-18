import React from "react";
import { render, screen, fireEvent } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { InventoryView } from "@/components/InventoryView";
import { OnboardingWizard } from "@/components/OnboardingWizard";

describe("Sprint 19 Multi-Provider UI (AWS + Azure)", () => {
  it("supports provider selection in onboarding and provider filter + badge in inventory", () => {
    render(<OnboardingWizard policies={{ inventory: {}, billing: {}, metrics: {} }} />);
    const providerSelect = screen.getByLabelText("Cloud provider");
    fireEvent.change(providerSelect, { target: { value: "azure" } });
    expect(screen.getByText(/Assign Read-Only Azure RBAC Roles/i)).toBeInTheDocument();

    render(
      <InventoryView
        total={2}
        resources={[
          {
            id: "r1",
            cloud_account_id: "a1",
            provider: "aws",
            account_id: "123456789012",
            region: "us-east-1",
            resource_type: "ec2_instance",
            native_id: "i-1",
            arn: null,
            name: "aws-node",
            state: "running",
            tags: { owner: "ops" },
            first_observed_at: "2026-12-01T00:00:00Z",
            last_observed_at: "2026-12-18T00:00:00Z",
            collected_at: "2026-12-18T00:00:00Z",
            source: "ec2:DescribeInstances",
          },
          {
            id: "r2",
            cloud_account_id: "a2",
            provider: "azure",
            account_id: "sub-1",
            region: "eastus",
            resource_type: "azure_vm",
            native_id: "vm-1",
            arn: null,
            name: "az-node",
            state: "Succeeded",
            tags: { owner: "ops" },
            first_observed_at: "2026-12-01T00:00:00Z",
            last_observed_at: "2026-12-18T00:00:00Z",
            collected_at: "2026-12-18T00:00:00Z",
            source: "azure:Microsoft.Compute/virtualMachines",
          },
        ]}
      />
    );

    expect(screen.getAllByText("AZURE").length).toBeGreaterThanOrEqual(1);
    fireEvent.change(screen.getByLabelText("Filter by provider"), { target: { value: "azure" } });
    expect(screen.getByText(/Showing 1 of 2 observed resources/i)).toBeInTheDocument();
  });
});
