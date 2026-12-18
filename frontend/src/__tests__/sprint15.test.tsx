import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi } from "vitest";
import { OnboardingWizard } from "@/components/OnboardingWizard";

describe("Sprint 15 Onboarding Wizard", () => {
  it("renders 3 IAM policy tabs, verifies permissions, and displays disconnect instructions", async () => {
    const onConnect = vi.fn().mockResolvedValue({ id: "acc-1", external_id: "cl-ext-abcdef1234567890" });
    const onTest = vi.fn().mockResolvedValue({
      status: "connected",
      permissions: [
        { collector_name: "inventory", status: "OK", missing_actions: [] },
        { collector_name: "billing", status: "OK", missing_actions: [] },
        { collector_name: "metrics", status: "OK", missing_actions: [] },
      ],
    });
    const onDisconnect = vi.fn().mockResolvedValue({
      revocation_instructions: ["Remove trust relationship from CloudLeakReadOnlyRole."],
    });

    render(
      <OnboardingWizard
        policies={{
          inventory: { Statement: [{ Action: ["ec2:DescribeInstances"] }] },
          billing: { Statement: [{ Action: ["ce:GetCostAndUsage"] }] },
          metrics: { Statement: [{ Action: ["cloudwatch:GetMetricData"] }] },
        }}
        onConnect={onConnect}
        onTest={onTest}
        onDisconnect={onDisconnect}
      />
    );

    expect(screen.getByText("inventory")).toBeInTheDocument();
    expect(screen.getByText("billing")).toBeInTheDocument();
    expect(screen.getByText("metrics")).toBeInTheDocument();

    fireEvent.click(screen.getByText("Continue to Role Setup"));
    fireEvent.change(screen.getByLabelText("Account display name"), { target: { value: "Prod" } });
    fireEvent.change(screen.getByLabelText("AWS Account ID"), { target: { value: "123456789012" } });
    fireEvent.change(screen.getByLabelText("IAM Role ARN"), {
      target: { value: "arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole" },
    });
    fireEvent.click(screen.getByText("Create connection"));

    await waitFor(() => expect(screen.getByText("Verify read-only permissions")).toBeInTheDocument());
    fireEvent.click(screen.getByText("Verify read-only permissions"));
    await waitFor(() => expect(screen.getAllByText("OK").length).toBe(3));

    fireEvent.click(screen.getByText("Disconnect & Revoke"));
    await waitFor(() => expect(screen.getByText(/Remove trust relationship/)).toBeInTheDocument());
  });
});
