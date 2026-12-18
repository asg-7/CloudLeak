export interface TenantHeaders {
  tenantId: string;
  workspaceId: string;
}

export const DEMO_TENANT: TenantHeaders = {
  tenantId: "demo",
  workspaceId: "demo",
};

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

export async function apiFetch<T>(
  path: string,
  tenant: TenantHeaders,
  init?: RequestInit
): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      "X-Tenant-Id": tenant.tenantId,
      "X-Workspace-Id": tenant.workspaceId,
      ...(init?.headers || {}),
    },
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`API ${res.status}: ${text}`);
  }
  return res.json() as Promise<T>;
}

export interface CollectorHealth {
  collector_name: string;
  status: string;
  last_success_at: string | null;
  last_run_at: string | null;
  error: string | null;
  api_calls_used: number;
}

export interface SyncStatusResponse {
  cloud_account_id: string;
  partial_coverage: boolean;
  collectors: CollectorHealth[];
  request_id: string;
}

export interface ResourceSummary {
  id: string;
  cloud_account_id: string;
  provider: string;
  account_id: string;
  region: string;
  resource_type: string;
  native_id: string;
  arn: string | null;
  name: string | null;
  state: string;
  tags: Record<string, string>;
  first_observed_at: string;
  last_observed_at: string;
  collected_at: string;
  source: string;
}

export interface PaginatedResources {
  items: ResourceSummary[];
  total: number;
  limit: number;
  next_cursor: string | null;
  request_id: string;
}

export interface ResourceDetail extends ResourceSummary {
  ownership: Record<string, string | null>;
  native_payload: Record<string, unknown>;
  related_resource_ids: string[];
  available_metrics_summary: Array<{
    metric_name: string;
    stat_type: string;
    value: number | null;
    unit: string;
    memory_available: boolean;
    window_start: string;
    window_end: string;
    source: string;
  }>;
  cost_provenance: {
    status: string;
    estimated_monthly_cost: number | null;
    currency: string | null;
    cost_basis: string | null;
    billing_period: string | null;
    source: string | null;
    note: string;
  };
  linked_finding_ids: string[];
}
