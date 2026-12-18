"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { CostDashboardView, type CostFilterValues } from "@/components/CostDashboardView";
import { API_BASE, apiFetch, DEMO_TENANT, type AnomaliesResponse, type CostsAggregate } from "@/lib/api";

export default function CostsPage() {
  const [accountId, setAccountId] = useState("demo-aws-1");
  const [costs, setCosts] = useState<CostsAggregate | null>(null);
  const [anomalies, setAnomalies] = useState<AnomaliesResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  const fetchCosts = async (aid: string, filters?: CostFilterValues) => {
    const params = new URLSearchParams();
    if (filters) {
      Object.entries(filters).forEach(([k, v]) => {
        if (v) params.set(k, v);
      });
    }
    const qs = params.toString();
    const data = await apiFetch<CostsAggregate>(
      `/api/accounts/${aid}/costs${qs ? `?${qs}` : ""}`,
      DEMO_TENANT
    );
    setCosts(data);
  };

  useEffect(() => {
    apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap?full=true", DEMO_TENANT, { method: "POST" })
      .then((b) => {
        setAccountId(b.cloud_account_id);
        return Promise.all([
          fetchCosts(b.cloud_account_id),
          apiFetch<AnomaliesResponse>(`/api/accounts/${b.cloud_account_id}/anomalies`, DEMO_TENANT).then(setAnomalies),
        ]);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load cost dashboard"));
  }, []);

  const handleExport = (format: "csv" | "pdf", filters: CostFilterValues) => {
    const params = new URLSearchParams({ format });
    if (filters.region) params.set("region", filters.region);
    if (filters.service) params.set("service", filters.service);
    window.open(`${API_BASE}/api/accounts/${accountId}/exports/costs?${params.toString()}`, "_blank");
  };

  return (
    <AppShell activeNav="costs" isDemo>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Cost Dashboard</h1>
        <p style={{ margin: "2px 0 0", color: "var(--ink-secondary)", fontSize: "0.9rem" }}>
          Server-side billing aggregates with explicit cost basis and unallocated spend attribution.
        </p>
      </header>
      {error && <div className="panel">{error}</div>}
      {costs && (
        <CostDashboardView
          costs={costs}
          anomalies={anomalies}
          onApplyFilters={(f) => fetchCosts(accountId, f)}
          onExport={handleExport}
        />
      )}
    </AppShell>
  );
}
