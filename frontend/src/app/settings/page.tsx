"use client";

import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { apiFetch, DEMO_TENANT } from "@/lib/api";

interface AlertPrefs {
  workspace_id: string;
  consent_granted: boolean;
  email_enabled: boolean;
  slack_enabled: boolean;
  email_target: string | null;
  slack_configured: boolean;
  weekly_summary: boolean;
  high_priority_findings: boolean;
  cost_anomalies: boolean;
  sync_failures: boolean;
}

export default function SettingsPage() {
  const [prefs, setPrefs] = useState<AlertPrefs | null>(null);
  const [emailTarget, setEmailTarget] = useState("");
  const [savedMsg, setSavedMsg] = useState<string | null>(null);

  useEffect(() => {
    apiFetch<{ cloud_account_id: string }>("/api/demo/bootstrap?full=true", DEMO_TENANT, { method: "POST" })
      .then(() => apiFetch<AlertPrefs>("/api/workspaces/demo/alerts", DEMO_TENANT))
      .then((p) => {
        setPrefs(p);
        setEmailTarget(p.email_target || "");
      });
  }, []);

  const savePrefs = async () => {
    if (!prefs) return;
    const updated = await apiFetch<AlertPrefs>("/api/workspaces/demo/alerts", DEMO_TENANT, {
      method: "PUT",
      body: JSON.stringify({ ...prefs, email_target: emailTarget || null }),
    });
    setPrefs(updated);
    setSavedMsg("Alert preferences saved.");
  };

  return (
    <AppShell activeNav="settings" isDemo>
      <header style={{ marginBottom: 16 }}>
        <h1 style={{ margin: 0, fontSize: "1.45rem" }}>Alerts & Exports</h1>
        <p style={{ margin: "2px 0 0", color: "var(--ink-secondary)", fontSize: "0.9rem" }}>
          Notifications are disabled by default and require explicit opt-in consent.
        </p>
      </header>

      {prefs && (
        <section className="panel" style={{ display: "grid", gap: 12, maxWidth: 640 }}>
          <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="checkbox"
              checked={prefs.consent_granted}
              onChange={(e) => setPrefs({ ...prefs, consent_granted: e.target.checked })}
            />
            <strong>I consent to receiving configured CloudLeak alerts</strong>
          </label>
          <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input
              type="checkbox"
              checked={prefs.email_enabled}
              onChange={(e) => setPrefs({ ...prefs, email_enabled: e.target.checked })}
            />
            Enable email notifications
          </label>
          <input
            className="input"
            placeholder="alerts@company.com"
            value={emailTarget}
            onChange={(e) => setEmailTarget(e.target.value)}
          />
          <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input type="checkbox" checked={prefs.weekly_summary} onChange={(e) => setPrefs({ ...prefs, weekly_summary: e.target.checked })} />
            Weekly summary report
          </label>
          <label style={{ display: "flex", gap: 8, alignItems: "center" }}>
            <input type="checkbox" checked={prefs.cost_anomalies} onChange={(e) => setPrefs({ ...prefs, cost_anomalies: e.target.checked })} />
            Cost anomaly notifications
          </label>
          <div>
            <button type="button" className="btn btn-primary" onClick={savePrefs}>
              Save preferences
            </button>
            {savedMsg && <span style={{ marginLeft: 12, color: "var(--accent-teal)" }}>{savedMsg}</span>}
          </div>
        </section>
      )}
    </AppShell>
  );
}
