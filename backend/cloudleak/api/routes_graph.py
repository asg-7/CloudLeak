"""Sprint 13 Focused Neighborhood Relationship Graph API Route."""

from __future__ import annotations

from collections import deque
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session

from cloudleak.api.deps import get_db, get_request_id, get_tenant_context
from cloudleak.config import get_settings
from cloudleak.db.models import Resource, ResourceRelationship
from cloudleak.db.tenant import TenantContext, get_scoped_or_none, scoped_select

router = APIRouter(prefix="/api/resources", tags=["graph"])


class GraphNodeOut(BaseModel):
    id: str
    resource_type: str
    native_id: str
    name: Optional[str] = None
    region: str
    state: str


class GraphEdgeOut(BaseModel):
    id: str
    source_resource_id: str
    target_resource_id: str
    edge_type: str
    source_api: str
    collected_at: datetime
    provenance_note: str


class ResourceGraphOut(BaseModel):
    root_resource_id: str
    depth: int
    max_nodes: int
    truncated: bool
    nodes: list[GraphNodeOut]
    edges: list[GraphEdgeOut]
    disclaimer: str
    request_id: str


@router.get("/{resource_id}/graph", response_model=ResourceGraphOut)
def get_resource_graph(
    resource_id: str,
    request: Request,
    depth: int = Query(2, ge=1, le=4),
    ctx: TenantContext = Depends(get_tenant_context),
    db: Session = Depends(get_db),
) -> ResourceGraphOut:
    root = get_scoped_or_none(db, Resource, ctx, resource_id)
    if root is None:
        raise HTTPException(status_code=404, detail="Resource not found")

    max_nodes = get_settings().graph_max_nodes
    all_rels = (
        db.execute(
            scoped_select(ResourceRelationship, ctx).where(
                ResourceRelationship.cloud_account_id == root.cloud_account_id
            )
        )
        .scalars()
        .all()
    )

    adj: dict[str, list[ResourceRelationship]] = {}
    for rel in all_rels:
        adj.setdefault(rel.source_resource_id, []).append(rel)
        adj.setdefault(rel.target_resource_id, []).append(rel)

    visited_nodes: list[str] = [root.id]
    visited_set: set[str] = {root.id}
    collected_edges: dict[str, ResourceRelationship] = {}
    truncated = False

    queue: deque[tuple[str, int]] = deque([(root.id, 0)])
    while queue:
        curr_id, dist = queue.popleft()
        if dist >= depth:
            continue
        for rel in adj.get(curr_id, []):
            neighbor = rel.target_resource_id if rel.source_resource_id == curr_id else rel.source_resource_id
            if neighbor not in visited_set:
                if len(visited_nodes) >= max_nodes:
                    truncated = True
                    continue
                visited_set.add(neighbor)
                visited_nodes.append(neighbor)
                queue.append((neighbor, dist + 1))
            if rel.source_resource_id in visited_set and rel.target_resource_id in visited_set:
                collected_edges[rel.id] = rel

    node_rows = (
        db.execute(scoped_select(Resource, ctx).where(Resource.id.in_(visited_nodes)))
        .scalars()
        .all()
    )

    return ResourceGraphOut(
        root_resource_id=root.id,
        depth=depth,
        max_nodes=max_nodes,
        truncated=truncated,
        nodes=[
            GraphNodeOut(
                id=n.id,
                resource_type=n.resource_type,
                native_id=n.native_id,
                name=n.name,
                region=n.region,
                state=n.state,
            )
            for n in node_rows
        ],
        edges=[
            GraphEdgeOut(
                id=e.id,
                source_resource_id=e.source_resource_id,
                target_resource_id=e.target_resource_id,
                edge_type=e.edge_type,
                source_api=e.source_api,
                collected_at=e.collected_at,
                provenance_note=f"Recorded from {e.source_api}; does not imply network reachability.",
            )
            for e in collected_edges.values()
        ],
        disclaimer="Focused neighborhood from observed API relationships; does not imply network reachability or runtime dependency.",
        request_id=get_request_id(request),
    )
