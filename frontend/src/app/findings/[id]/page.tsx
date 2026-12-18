"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { FindingDetailView } from "@/components/FindingDetailView";
import { apiFetch, DEMO_TENANT, type FindingDetail } from "@/lib/api";

export default function FindingDetailPage({ params }: { params: { id: string } }) {
  const [finding, setFinding] = useState<FindingDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<FindingDetail>(`/api/findings/${params.id}`, DEMO_TENANT)
      .then(setFinding)
      .catch((e) => setError(e instanceof Error ? e.message : "Failed to load finding"));
  }, [params.id]);

  const handleReview = async (payload: { action: string; reason?: string; note: string }) => {
    const updated = await apiFetch<FindingDetail>(`/api/findings/${params.id}/review`, DEMO_TENANT, {
      method: "POST",
      body: JSON.stringify(payload),
    });
    setFinding(updated);
  };

  return (
    <AppShell activeNav="findings" isDemo>
      <div style={{ marginBottom: 12 }}>
        <Link href="/findings" style={{ color: "var(--accent-teal)", textDecoration: "none", fontWeight: 600 }}>
          Back to findings
        </Link>
      </div>
      {error && <div className="panel">{error}</div>}
      {finding && <FindingDetailView finding={finding} onReviewAction={handleReview} />}
    </AppShell>
  );
}
