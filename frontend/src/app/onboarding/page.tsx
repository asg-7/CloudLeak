"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { OnboardingWizard } from "@/components/OnboardingWizard";
import { API_BASE } from "@/lib/api";

export default function OnboardingPage() {
  const [policies, setPolicies] = useState<Record<string, unknown>>({});

  useEffect(() => {
    fetch(`${API_BASE}/api/policies`)
      .then((r) => r.json())
      .then(setPolicies)
      .catch(() => {});
  }, []);

  return (
    <AppShell activeNav="onboarding" isDemo={false}>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Connect Read-Only AWS Account</h1>
      </header>
      <OnboardingWizard policies={policies} />
    </AppShell>
  );
}
