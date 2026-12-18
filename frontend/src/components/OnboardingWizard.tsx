"use client";

import React, { useState } from "react";

export interface OnboardingProps {
  policies: Record<string, unknown>;
  onConnect?: (payload: { display_name: string; account_id: string; role_arn: string }) => Promise<{
    id: string;
    external_id: string;
  }>;
  onTest?: (accountId: string) => Promise<{
    status: string;
    permissions: Array<{ collector_name: string; status: string; missing_actions: string[] }>;
  }>;
  onDisconnect?: (accountId: string) => Promise<{ revocation_instructions: string[] }>;
}

export function OnboardingWizard({ policies, onConnect, onTest, onDisconnect }: OnboardingProps) {
  const [provider, setProvider] = useState<"aws" | "azure">("aws");
  const [step, setStep] = useState<1 | 2 | 3 | 4>(1);
  const [activeTab, setActiveTab] = useState<"inventory" | "billing" | "metrics">("inventory");
  const [displayName, setDisplayName] = useState("");
  const [accountId, setAccountId] = useState("");
  const [roleArn, setRoleArn] = useState("");
  const [externalId, setExternalId] = useState("Generated on connect");
  const [createdId, setCreatedId] = useState<string | null>(null);
  const [perms, setPerms] = useState<Array<{ collector_name: string; status: string; missing_actions: string[] }>>([]);
  const [revokeSteps, setRevokeSteps] = useState<string[]>([]);

  const handleConnect = async () => {
    if (!onConnect) return;
    const res = await onConnect({ display_name: displayName, account_id: accountId, role_arn: roleArn });
    setCreatedId(res.id);
    setExternalId(res.external_id);
    setStep(3);
  };

  const handleTest = async () => {
    if (!onTest || !createdId) return;
    const res = await onTest(createdId);
    setPerms(res.permissions);
  };

  const handleDisconnect = async () => {
    if (!onDisconnect || !createdId) return;
    const res = await onDisconnect(createdId);
    setRevokeSteps(res.revocation_instructions);
    setStep(4);
  };

  return (
    <div className="panel" style={{ display: "grid", gap: 16 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          {[1, 2, 3, 4].map((n) => (
            <button
              key={n}
              type="button"
              className={`btn ${step === n ? "btn-primary" : ""}`}
              onClick={() => setStep(n as 1 | 2 | 3 | 4)}
            >
              Step {n}
            </button>
          ))}
        </div>
        <select
          aria-label="Cloud provider"
          className="select"
          value={provider}
          onChange={(e) => setProvider(e.target.value as "aws" | "azure")}
        >
          <option value="aws">AWS (Read-Only IAM Role)</option>
          <option value="azure">Azure (Reader + Cost Management Reader)</option>
        </select>
      </div>

      {step === 1 && provider === "azure" && (
        <div>
          <h2 style={{ margin: "0 0 8px", fontSize: "1.05rem" }}>1. Assign Read-Only Azure RBAC Roles</h2>
          <p style={{ fontSize: "0.88rem", color: "var(--ink-secondary)" }}>
            Create a Service Principal and assign only <strong>Reader</strong> and{" "}
            <strong>Cost Management Reader</strong> on the target Subscription. Contributor and Owner roles are rejected.
          </p>
          <button type="button" className="btn btn-primary" onClick={() => setStep(2)}>
            Continue to Subscription Setup
          </button>
        </div>
      )}

      {step === 1 && provider === "aws" && (
        <div>
          <h2 style={{ margin: "0 0 8px", fontSize: "1.05rem" }}>1. Attach Read-Only IAM Policies</h2>
          <div style={{ display: "flex", gap: 8, marginBottom: 10 }}>
            {(["inventory", "billing", "metrics"] as const).map((tab) => (
              <button
                key={tab}
                type="button"
                className={`btn ${activeTab === tab ? "btn-primary" : ""}`}
                onClick={() => setActiveTab(tab)}
              >
                {tab}
              </button>
            ))}
          </div>
          <pre
            className="mono"
            style={{
              background: "var(--bg-subtle)",
              padding: 12,
              borderRadius: 6,
              overflowX: "auto",
              fontSize: "0.78rem",
            }}
          >
            {JSON.stringify(policies[activeTab] || {}, null, 2)}
          </pre>
          <button type="button" className="btn btn-primary" onClick={() => setStep(2)}>
            Continue to Role Setup
          </button>
        </div>
      )}

      {step === 2 && (
        <div style={{ display: "grid", gap: 10, maxWidth: 540 }}>
          <h2 style={{ margin: 0, fontSize: "1.05rem" }}>2. Enter Cross-Account Role ARN & External ID</h2>
          <input
            aria-label="Account display name"
            className="input"
            placeholder="Display name (e.g. Prod AWS)"
            value={displayName}
            onChange={(e) => setDisplayName(e.target.value)}
          />
          <input
            aria-label="AWS Account ID"
            className="input"
            placeholder="12-digit AWS Account ID"
            value={accountId}
            onChange={(e) => setAccountId(e.target.value)}
          />
          <input
            aria-label="IAM Role ARN"
            className="input"
            placeholder="arn:aws:iam::123456789012:role/CloudLeakReadOnlyRole"
            value={roleArn}
            onChange={(e) => setRoleArn(e.target.value)}
          />
          <div style={{ fontSize: "0.84rem" }}>
            <strong>External ID:</strong> <span className="mono">{externalId}</span>
          </div>
          <button type="button" className="btn btn-primary" onClick={handleConnect}>
            Create connection
          </button>
        </div>
      )}

      {step === 3 && (
        <div style={{ display: "grid", gap: 10 }}>
          <h2 style={{ margin: 0, fontSize: "1.05rem" }}>3. Live Permission Checklist</h2>
          <div style={{ display: "flex", gap: 8 }}>
            <button type="button" className="btn btn-primary" onClick={handleTest}>
              Verify read-only permissions
            </button>
            <button type="button" className="btn" onClick={handleDisconnect}>
              Disconnect & Revoke
            </button>
          </div>
          {perms.length > 0 && (
            <table className="data-table">
              <thead>
                <tr>
                  <th>Collector</th>
                  <th>Status</th>
                  <th>Missing Actions</th>
                </tr>
              </thead>
              <tbody>
                {perms.map((p) => (
                  <tr key={p.collector_name}>
                    <td className="mono">{p.collector_name}</td>
                    <td>
                      <span className={`badge ${p.status === "OK" ? "badge-ok" : "badge-danger"}`}>
                        {p.status}
                      </span>
                    </td>
                    <td className="mono">{p.missing_actions.join(", ") || "None"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      )}

      {step === 4 && (
        <div>
          <h2 style={{ margin: "0 0 8px", fontSize: "1.05rem" }}>4. Disconnect & Trust Removal Guide</h2>
          <ol style={{ paddingLeft: 20 }}>
            {(revokeSteps.length > 0
              ? revokeSteps
              : [
                  "Open AWS IAM Console -> Roles -> select your CloudLeak role.",
                  "Remove the trust relationship statement for CloudLeak.",
                  "Detach the read-only inventory, billing, and metrics policies.",
                ]
            ).map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ol>
        </div>
      )}
    </div>
  );
}
