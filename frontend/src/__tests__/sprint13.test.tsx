import React from "react";
import { render, screen } from "@testing-library/react";
import { describe, it, expect } from "vitest";
import { ResourceGraphView } from "@/components/ResourceGraphView";

describe("Sprint 13 Resource Relationship Graph", () => {
  it("renders edge provenance tooltips and truncated badge", () => {
    render(
      <ResourceGraphView
        graph={{
          root_resource_id: "res-ec2-1",
          depth: 2,
          max_nodes: 200,
          truncated: true,
          disclaimer: "Focused neighborhood from observed API relationships; does not imply network reachability.",
          nodes: [
            { id: "res-ec2-1", resource_type: "ec2_instance", native_id: "i-1", name: "api-1", region: "us-east-1", state: "running" },
            { id: "res-ebs-1", resource_type: "ebs_volume", native_id: "vol-1", name: "root-vol", region: "us-east-1", state: "in-use" },
          ],
          edges: [
            {
              id: "e-1",
              source_resource_id: "res-ec2-1",
              target_resource_id: "res-ebs-1",
              edge_type: "attached_volume",
              source_api: "ec2:DescribeInstances",
              collected_at: "2026-12-18T12:00:00Z",
              provenance_note: "Recorded from ec2:DescribeInstances; does not imply network reachability.",
            },
          ],
        }}
      />
    );
    expect(screen.getByText(/Truncated at 200 nodes/)).toBeInTheDocument();
    expect(screen.getByTitle(/ec2:DescribeInstances @ 2026-12-18T12:00:00Z/)).toBeInTheDocument();
  });
});
