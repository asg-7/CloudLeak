"use client";

import React, { useMemo, useState } from "react";
import Link from "next/link";
import type { ResourceSummary } from "@/lib/api";

interface Props {
  resources: ResourceSummary[];
  total: number;
  hasNextPage?: boolean;
  onNextPage?: () => void;
  onFilterChange?: (filters: { resource_type: string; region: string; state: string; tag: string }) => void;
}

export function InventoryView({
  resources,
  total,
  hasNextPage,
  onNextPage,
  onFilterChange,
}: Props) {
  const [providerFilter, setProviderFilter] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [region, setRegion] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [tagFilter, setTagFilter] = useState("");

  const filtered = useMemo(() => {
    return resources.filter((r) => {
      if (providerFilter && r.provider !== providerFilter) return false;
      if (resourceType && r.resource_type !== resourceType) return false;
      if (region && r.region !== region) return false;
      if (stateFilter && r.state !== stateFilter) return false;
      if (tagFilter) {
        const tags = r.tags || {};
        if (tagFilter.includes(":")) {
          const [k, v] = tagFilter.split(":", 2);
          if (tags[k] !== v) return false;
        } else if (!(tagFilter in tags)) {
          return false;
        }
      }
      return true;
    });
  }, [resources, providerFilter, resourceType, region, stateFilter, tagFilter]);

  const providers = Array.from(new Set(resources.map((r) => r.provider))).sort();
  const types = Array.from(new Set(resources.map((r) => r.resource_type))).sort();
  const regions = Array.from(new Set(resources.map((r) => r.region))).sort();
  const states = Array.from(new Set(resources.map((r) => r.state))).sort();

  const applyFilter = (next: {
    resource_type?: string;
    region?: string;
    state?: string;
    tag?: string;
  }) => {
    const merged = {
      resource_type: next.resource_type ?? resourceType,
      region: next.region ?? region,
      state: next.state ?? stateFilter,
      tag: next.tag ?? tagFilter,
    };
    if (onFilterChange) onFilterChange(merged);
  };

  return (
    <div className="panel">
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 12,
          marginBottom: 14,
        }}
      >
        <div>
          <h2 style={{ margin: 0, fontSize: "1.05rem" }}>Resource Inventory</h2>
          <p style={{ margin: "2px 0 0", color: "var(--ink-secondary)", fontSize: "0.85rem" }}>
            Showing {filtered.length} of {total} observed resources (read-only metadata).
          </p>
        </div>

        <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
          <select
            aria-label="Filter by provider"
            className="select"
            value={providerFilter}
            onChange={(e) => setProviderFilter(e.target.value)}
          >
            <option value="">All providers</option>
            {providers.map((p) => (
              <option key={p} value={p}>
                {p.toUpperCase()}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by resource type"
            className="select"
            value={resourceType}
            onChange={(e) => {
              setResourceType(e.target.value);
              applyFilter({ resource_type: e.target.value });
            }}
          >
            <option value="">All types</option>
            {types.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by region"
            className="select"
            value={region}
            onChange={(e) => {
              setRegion(e.target.value);
              applyFilter({ region: e.target.value });
            }}
          >
            <option value="">All regions</option>
            {regions.map((reg) => (
              <option key={reg} value={reg}>
                {reg}
              </option>
            ))}
          </select>

          <select
            aria-label="Filter by state"
            className="select"
            value={stateFilter}
            onChange={(e) => {
              setStateFilter(e.target.value);
              applyFilter({ state: e.target.value });
            }}
          >
            <option value="">All states</option>
            {states.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </select>

          <input
            aria-label="Filter by tag"
            className="input"
            placeholder="Tag (key or key:value)"
            value={tagFilter}
            onChange={(e) => {
              setTagFilter(e.target.value);
              applyFilter({ tag: e.target.value });
            }}
          />
        </div>
      </div>

      <div style={{ overflowX: "auto" }}>
        <table className="data-table">
          <thead>
            <tr>
              <th>Name / Native ID</th>
              <th>Provider</th>
              <th>Type</th>
              <th>Region</th>
              <th>State</th>
              <th>Owner Tag</th>
              <th>Source</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((r) => (
              <tr key={r.id}>
                <td>
                  <Link
                    href={`/resources/${r.id}`}
                    style={{ color: "var(--accent-teal)", fontWeight: 600, textDecoration: "none" }}
                  >
                    {r.name || r.native_id}
                  </Link>
                  <div className="mono" style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>
                    {r.native_id}
                  </div>
                </td>
                <td>
                  <span className="badge badge-neutral mono">{r.provider.toUpperCase()}</span>
                </td>
                <td className="mono">{r.resource_type}</td>
                <td className="mono">{r.region}</td>
                <td>
                  <span className="badge badge-neutral">{r.state}</span>
                </td>
                <td>
                  {r.tags?.owner || r.tags?.Owner ? (
                    <span className="badge badge-ok">{r.tags.owner || r.tags.Owner}</span>
                  ) : (
                    <span className="badge badge-warn">Missing owner</span>
                  )}
                </td>
                <td className="mono" style={{ fontSize: "0.78rem", color: "var(--ink-secondary)" }}>
                  {r.source}
                </td>
              </tr>
            ))}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={6} style={{ color: "var(--ink-secondary)", textAlign: "center", padding: 24 }}>
                  No resources match the selected filters.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>

      {hasNextPage && onNextPage && (
        <div style={{ marginTop: 14, display: "flex", justifyContent: "flex-end" }}>
          <button type="button" className="btn" onClick={onNextPage}>
            Load next page
          </button>
        </div>
      )}
    </div>
  );
}
