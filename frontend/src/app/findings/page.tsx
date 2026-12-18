"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { FindingsView } from "@/components/FindingsView";
import { apiFetch, DEMO_TENANT, type FindingSummary } from "@/lib/api";

export default function FindingsPage() {
  const [findings, setFindings] = useState<FindingSummary[]>([]);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap", DEMO_TENANT, { method: "POST" })
      .then((b) =>
        apiFetch<{ items: FindingSummary[] }>(`/api/accounts/${b.cloud_account_id}/findings`, DEMO_TENANT)
      )
      .then((res) => setFindings(res.items))
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load findings"));
  }, []);

  return (
    <AppShell activeNav="findings" isDemo>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Findings Review</h1>
      </header>
      {error && <div className="panel">{error}</div>}
      <FindingsView findings={findings} />
    </AppShell>
  );
}
