"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FindingsView } from "@/components/FindingsView";
import { API_BASE, apiFetch, DEMO_TENANT, type FindingSummary } from "@/lib/api";

export default function FindingsPage() {
  const [accountId, setAccountId] = useState("demo-aws-1");
  const [findings, setFindings] = useState<FindingSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap?full=true", DEMO_TENANT, { method: "POST" })
      .then((b) => {
        setAccountId(b.cloud_account_id);
        return apiFetch<{ items: FindingSummary[] }>(`/api/accounts/${b.cloud_account_id}/findings`, DEMO_TENANT);
      })
      .then((res) => setFindings(res.items))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load findings"));
  }, []);

  const handleExport = (format: "csv" | "pdf", filters: { rule_id: string; status: string }) => {
    const params = new URLSearchParams({ format });
    if (filters.rule_id) params.set("rule_id", filters.rule_id);
    if (filters.status) params.set("status", filters.status);
    window.open(`${API_BASE}/api/accounts/${accountId}/exports/findings?${params.toString()}`, "_blank");
  };

  return (
    <AppShell activeNav="findings" isDemo>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Findings Review</h1>
      </header>
      {error && <div className="panel">{error}</div>}
      <FindingsView findings={findings} onExport={handleExport} />
    </AppShell>
  );
}
