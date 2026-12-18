"""RDS read-only collector for DB instances and clusters."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from cloudleak.collectors.base import (
    BaseCollector,
    CollectedRelationship,
    CollectedResource,
    CollectorClientProvider,
)


def _rds_tags(tag_list: list[dict[str, str]] | None) -> dict[str, str]:
    return {t["Key"]: t.get("Value", "") for t in (tag_list or []) if "Key" in t}


class RDSCollector(BaseCollector):
    """Collects RDS instances and Aurora/RDS clusters."""

    collector_name = "rds"
    required_permissions = ("rds:DescribeDBInstances", "rds:DescribeDBClusters")
    source_api = "rds:DescribeDBInstances"
    managed_resource_types = ("rds_instance", "rds_cluster")

    def collect_region(
        self,
        account_id: str,
        region: str,
        client: CollectorClientProvider,
        collected_at: datetime,
    ) -> tuple[list[CollectedResource], list[CollectedRelationship], int]:
        resources: list[CollectedResource] = []
        relationships: list[CollectedRelationship] = []
        calls = 0

        inst_resp, a1 = self._call_with_retry(lambda: client.call("rds", "DescribeDBInstances", region))
        calls += a1
        for db in inst_resp.get("DBInstances", []):
            db_id = db["DBInstanceIdentifier"]
            tags = _rds_tags(db.get("TagList"))
            subnet_ids = [
                s["SubnetIdentifier"]
                for s in db.get("DBSubnetGroup", {}).get("Subnets", [])
                if "SubnetIdentifier" in s
            ]
            sg_ids = [sg["VpcSecurityGroupId"] for sg in db.get("VpcSecurityGroups", []) if "VpcSecurityGroupId" in sg]
            payload: dict[str, Any] = {
                "db_instance_identifier": db_id,
                "db_instance_class": db.get("DBInstanceClass"),
                "engine": db.get("Engine"),
                "engine_version": db.get("EngineVersion"),
                "multi_az": db.get("MultiAZ", False),
                "allocated_storage_gb": db.get("AllocatedStorage"),
                "subnet_ids": subnet_ids,
                "security_group_ids": sg_ids,
            }
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="rds_instance",
                    native_id=db_id,
                    arn=db.get("DBInstanceArn"),
                    name=tags.get("Name") or db_id,
                    state=db.get("DBInstanceStatus", "unknown"),
                    tags=tags,
                    native_payload=payload,
                    source="rds:DescribeDBInstances",
                    collected_at=collected_at,
                )
            )
            for sn_id in subnet_ids:
                resources.append(
                    CollectedResource(
                        provider="aws",
                        account_id=account_id,
                        region=region,
                        resource_type="vpc_subnet",
                        native_id=sn_id,
                        arn=f"arn:aws:ec2:{region}:{account_id}:subnet/{sn_id}",
                        name=sn_id,
                        state="active",
                        tags={},
                        native_payload={"subnet_id": sn_id},
                        source="rds:DescribeDBInstances",
                        collected_at=collected_at,
                    )
                )
                relationships.append(
                    CollectedRelationship(
                        source_resource_key=("aws", account_id, region, "rds_instance", db_id),
                        target_resource_key=("aws", account_id, region, "vpc_subnet", sn_id),
                        edge_type="uses_subnet",
                        source_api="rds:DescribeDBInstances",
                        region=region,
                        collected_at=collected_at,
                    )
                )
            for sg_id in sg_ids:
                resources.append(
                    CollectedResource(
                        provider="aws",
                        account_id=account_id,
                        region=region,
                        resource_type="security_group",
                        native_id=sg_id,
                        arn=f"arn:aws:ec2:{region}:{account_id}:security-group/{sg_id}",
                        name=sg_id,
                        state="active",
                        tags={},
                        native_payload={"security_group_id": sg_id},
                        source="rds:DescribeDBInstances",
                        collected_at=collected_at,
                    )
                )
                relationships.append(
                    CollectedRelationship(
                        source_resource_key=("aws", account_id, region, "rds_instance", db_id),
                        target_resource_key=("aws", account_id, region, "security_group", sg_id),
                        edge_type="uses_security_group",
                        source_api="rds:DescribeDBInstances",
                        region=region,
                        collected_at=collected_at,
                    )
                )

        cluster_resp, a2 = self._call_with_retry(lambda: client.call("rds", "DescribeDBClusters", region))
        calls += a2
        for cl in cluster_resp.get("DBClusters", []):
            cl_id = cl["DBClusterIdentifier"]
            tags = _rds_tags(cl.get("TagList"))
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="rds_cluster",
                    native_id=cl_id,
                    arn=cl.get("DBClusterArn"),
                    name=tags.get("Name") or cl_id,
                    state=cl.get("Status", "unknown"),
                    tags=tags,
                    native_payload={
                        "db_cluster_identifier": cl_id,
                        "engine": cl.get("Engine"),
                        "multi_az": cl.get("MultiAZ", False),
                    },
                    source="rds:DescribeDBClusters",
                    collected_at=collected_at,
                )
            )

        return resources, relationships, calls
