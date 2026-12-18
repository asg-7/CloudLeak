"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { ResourceDetailView } from "@/components/ResourceDetailView";
import { apiFetch, DEMO_TENANT, type ResourceDetail } from "@/lib/api";

export default function ResourceDetailPage({ params }: { params: { id: string } }) {
  const [resource, setResource] = useState<ResourceDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<ResourceDetail>(`/api/resources/${params.id}`, DEMO_TENANT)
      .then(setResource)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load resource"));
  }, [params.id]);

  return (
    <AppShell activeNav="inventory" isDemo>
      <div style={{ marginBottom: 12 }}>
        <Link href="/" style={{ color: "var(--accent-teal)", textDecoration: "none", fontWeight: 600 }}>
          Back to inventory
        </Link>
      </div>
      {error && <div className="panel">{error}</div>}
      {resource && <ResourceDetailView resource={resource} />}
    </AppShell>
  );
}
