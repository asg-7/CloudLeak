"use client";

import React from "react";

export interface ResourceGraph {
  root_resource_id: string;
  depth: number;
  max_nodes: number;
  truncated: boolean;
  nodes: Array<{
    id: string;
    resource_type: string;
    native_id: string;
    name: string | null;
    region: string;
    state: string;
  }>;
  edges: Array<{
    id: string;
    source_resource_id: string;
    target_resource_id: string;
    edge_type: string;
    source_api: string;
    collected_at: string;
    provenance_note: string;
  }>;
  disclaimer: string;
}

export function ResourceGraphView({ graph }: { graph: ResourceGraph }) {
  const byId = new Map(graph.nodes.map((n) => [n.id, n]));

  return (
    <section className="panel" aria-label="Infrastructure neighborhood graph">
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 8 }}>
        <h2 style={{ margin: 0, fontSize: "1rem" }}>Focused Relationship Neighborhood (depth={graph.depth})</h2>
        {graph.truncated && <span className="badge badge-warn">Truncated at {graph.max_nodes} nodes</span>}
      </div>
      <p style={{ fontSize: "0.82rem", color: "var(--ink-secondary)", marginTop: 4 }}>{graph.disclaimer}</p>

      {graph.edges.length === 0 ? (
        <p style={{ color: "var(--ink-secondary)", margin: 0 }}>No relationship edges recorded within depth {graph.depth}.</p>
      ) : (
        <table className="data-table">
          <thead>
            <tr>
              <th>Source</th>
              <th>Relationship</th>
              <th>Target</th>
              <th>Provenance</th>
            </tr>
          </thead>
          <tbody>
            {graph.edges.map((e) => {
              const src = byId.get(e.source_resource_id);
              const tgt = byId.get(e.target_resource_id);
              return (
                <tr key={e.id} title={`${e.source_api} @ ${e.collected_at}`}>
                  <td className="mono">{src?.name || src?.native_id || e.source_resource_id}</td>
                  <td>
                    <span className="badge badge-neutral">{e.edge_type}</span>
                  </td>
                  <td className="mono">{tgt?.name || tgt?.native_id || e.target_resource_id}</td>
                  <td className="mono" style={{ fontSize: "0.78rem" }} title={e.provenance_note}>
                    {e.source_api} ({e.collected_at})
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
    </section>
  );
}
