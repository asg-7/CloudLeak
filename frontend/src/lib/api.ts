export interface TenantHeaders {
  tenantId: string;
  workspaceId: string;
}

export const DEMO_TENANT: TenantHeaders = {
  tenantId: "demo",
  workspaceId: "demo",
};

export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : typeof window !== "undefined" &&
        window.location.hostname !== "localhost" &&
        window.location.hostname !== "127.0.0.1"
      ? ""
      : "http://localhost:8000";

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

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
  request_id: string;
}

export interface FindingSummary {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  rule_id: string;
  rule_version: string;
  title: string;
  status: string;
  confidence_category: string;
  estimated_monthly_cost: number | null;
  cost_basis_note: string;
  explanation: string;
  recommended_investigation: string;
  caveats: string[];
  assigned_to: string | null;
  collected_at: string;
  source: string;
}

export interface FindingDetail extends FindingSummary {
  evidence: Array<{
    metric_name: string;
    window: string;
    threshold: string;
    observed_value: string;
    sample_count: number;
    source: string;
    collected_at: string;
  }>;
  status_history: Array<{
    id: string;
    from_status: string | null;
    to_status: string;
    reason: string | null;
    note: string;
    actor: string;
    collected_at: string;
  }>;
  request_id: string;
}

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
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

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
  request_id: string;
}

export interface FindingSummary {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  rule_id: string;
  rule_version: string;
  title: string;
  status: string;
  confidence_category: string;
  estimated_monthly_cost: number | null;
  cost_basis_note: string;
  explanation: string;
  recommended_investigation: string;
  caveats: string[];
  assigned_to: string | null;
  collected_at: string;
  source: string;
}

export interface FindingDetail extends FindingSummary {
  evidence: Array<{
    metric_name: string;
    window: string;
    threshold: string;
    observed_value: string;
    sample_count: number;
    source: string;
    collected_at: string;
  }>;
  status_history: Array<{
    id: string;
    from_status: string | null;
    to_status: string;
    reason: string | null;
    note: string;
    actor: string;
    collected_at: string;
  }>;
  request_id: string;
}

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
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

export interface CostsAggregate {
  cloud_account_id: string;
  total: number;
  unallocated_amount: number;
  unallocated_explanation: string;
  currency: string;
  cost_basis: string;
  billing_period: { start: string | null; end: string | null };
  last_successful_billing_sync: string | null;
  by_service: Array<{ key: string; amount: number }>;
  by_region: Array<{ key: string; amount: number }>;
  daily_series: Array<{ date: string; amount: number }>;
  month_over_month: {
    status: "available" | "insufficient_history";
    current_30d_amount: number | null;
    previous_30d_amount: number | null;
    delta_amount: number | null;
    delta_pct: number | null;
    note: string;
  };
  request_id: string;
}

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
  request_id: string;
}

export interface FindingSummary {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  rule_id: string;
  rule_version: string;
  title: string;
  status: string;
  confidence_category: string;
  estimated_monthly_cost: number | null;
  cost_basis_note: string;
  explanation: string;
  recommended_investigation: string;
  caveats: string[];
  assigned_to: string | null;
  collected_at: string;
  source: string;
}

export interface FindingDetail extends FindingSummary {
  evidence: Array<{
    metric_name: string;
    window: string;
    threshold: string;
    observed_value: string;
    sample_count: number;
    source: string;
    collected_at: string;
  }>;
  status_history: Array<{
    id: string;
    from_status: string | null;
    to_status: string;
    reason: string | null;
    note: string;
    actor: string;
    collected_at: string;
  }>;
  request_id: string;
}

export interface AnomalyItem {
  observed_amount: number;
  expected_range_low: number;
  expected_range_high: number;
  deviation_pct: number;
  period_start: string;
  period_end: string;
  service: string;
  region: string;
  data_completeness: string;
  is_anomaly: boolean;
}

export interface AnomaliesResponse {
  cloud_account_id: string;
  anomaly_count: number;
  items: AnomalyItem[];
  request_id: string;
}

export interface ScenarioResult {
  id: string;
  cloud_account_id: string;
  resource_id: string | null;
  region: string;
  scenario_type: string;
  estimate_status: string;
  current_cost_estimate: number | null;
  scenario_cost_estimate: number | null;
  estimated_difference: number | null;
  assumptions: {
    operating_hours: number;
    pricing_version: string;
    pricing_source_timestamp: string | null;
    excluded_costs: string[];
    parameters: Record<string, unknown>;
  };
  limitations: string[];
  collected_at: string;
  request_id: string;
}
