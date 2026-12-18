"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { ScenarioSimulatorView } from "@/components/ScenarioSimulatorView";
import { apiFetch, DEMO_TENANT, type ScenarioResult } from "@/lib/api";

export default function ScenariosPage() {
  const [accountId, setAccountId] = useState("demo-aws-1");
  const [result, setResult] = useState<ScenarioResult | null>(null);

  useEffect(() => {
    apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap?full=true", DEMO_TENANT, { method: "POST" }).then((b) =>
      setAccountId(b.cloud_account_id)
    );
  }, []);

  const runScenario = async (payload: {
    scenario_type: string;
    pricing_region: string;
    operating_hours: number;
    current_config: Record<string, unknown>;
    proposed_config: Record<string, unknown>;
  }) => {
    const res = await apiFetch<ScenarioResult>("/api/scenarios", DEMO_TENANT, {
      method: "POST",
      body: JSON.stringify({ ...payload, cloud_account_id: accountId }),
    });
    setResult(res);
  };

  return (
    <AppShell activeNav="scenarios" isDemo>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>What-If Cost Simulator</h1>
      </header>
      <ScenarioSimulatorView result={result} onRunScenario={runScenario} />
    </AppShell>
  );
}
