"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { ResourceDetailView } from "@/components/ResourceDetailView";
import { ResourceGraphView, type ResourceGraph } from "@/components/ResourceGraphView";
import { apiFetch, DEMO_TENANT, type ResourceDetail } from "@/lib/api";

export default function ResourceDetailPage({ params }: { params: { id: string } }) {
  const [resource, setResource] = useState<ResourceDetail | null>(null);
  const [graph, setGraph] = useState<ResourceGraph | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    Promise.all([
      apiFetch<ResourceDetail>(`/api/resources/${params.id}`, DEMO_TENANT).then(setResource),
      apiFetch<ResourceGraph>(`/api/resources/${params.id}/graph?depth=2`, DEMO_TENANT).then(setGraph),
    ]).catch((e) => setError(e instanceof Error ? e.message : "Failed to load resource"));
  }, [params.id]);

  return (
    <AppShell activeNav="inventory" isDemo>
      <div style={{ marginBottom: 12 }}>
        <Link href="/" style={{ color: "var(--accent-teal)", textDecoration: "none", fontWeight: 600 }}>
          Back to inventory
        </Link>
      </div>
      {error && <div className="panel">{error}</div>}
      <div style={{ display: "grid", gap: 16 }}>
        {resource && <ResourceDetailView resource={resource} />}
        {graph && <ResourceGraphView graph={graph} />}
      </div>
    </AppShell>
  );
}
