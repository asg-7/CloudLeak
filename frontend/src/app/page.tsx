"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { InventoryView } from "@/components/InventoryView";
import { SyncStatusBanner } from "@/components/SyncStatusBanner";
import {
  apiFetch,
  DEMO_TENANT,
  type PaginatedResources,
  type ResourceSummary,
  type SyncStatusResponse,
} from "@/lib/api";

export default function HomePage() {
  const [accountId, setAccountId] = useState<string>("demo-aws-1");
  const [resources, setResources] = useState<ResourceSummary[]>([]);
  const [total, setTotal] = useState(0);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [syncStatus, setSyncStatus] = useState<SyncStatusResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [demoReady, setDemoReady] = useState(false);

  const loadDemo = async () => {
    try {
      setError(null);
      const boot = await apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap?full=true", DEMO_TENANT, {
        method: "POST",
      });
      setAccountId(boot.cloud_account_id);
      const [inv, status] = await Promise.all([
        apiFetch<PaginatedResources>(`/api/accounts/${boot.cloud_account_id}/resources?limit=25`, DEMO_TENANT),
        apiFetch<SyncStatusResponse>(`/api/accounts/${boot.cloud_account_id}/sync-status`, DEMO_TENANT),
      ]);
      setResources(inv.items);
      setTotal(inv.total);
      setNextCursor(inv.next_cursor);
      setSyncStatus(status);
      setDemoReady(true);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load demo workspace");
    }
  };

  useEffect(() => {
    loadDemo();
  }, []);

  const loadNextPage = async () => {
    if (!nextCursor) return;
    const inv = await apiFetch<PaginatedResources>(
      `/api/accounts/${accountId}/resources?limit=25&cursor=${encodeURIComponent(nextCursor)}`,
      DEMO_TENANT
    );
    setResources((prev) => [...prev, ...inv.items]);
    setNextCursor(inv.next_cursor);
  };

  return (
    <AppShell activeNav="inventory" isDemo>
      <header
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          marginBottom: 16,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Cloud Infrastructure Inventory</h1>
          <p style={{ margin: "2px 0 0", color: "var(--ink-secondary)", fontSize: "0.9rem" }}>
            Normalized multi-region resources with source attribution and coverage health.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={loadDemo}>
          {demoReady ? "Refresh demo" : "Explore demo"}
        </button>
      </header>

      {error && (
        <div className="panel" style={{ marginBottom: 16, borderColor: "var(--danger-crimson)", color: "var(--danger-crimson)" }}>
          {error}
        </div>
      )}

      <SyncStatusBanner status={syncStatus} />
      <InventoryView
        resources={resources}
        total={total}
        hasNextPage={Boolean(nextCursor)}
        onNextPage={loadNextPage}
      />
    </AppShell>
  );
}
