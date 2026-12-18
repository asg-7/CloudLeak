"""EBS read-only collector for volumes and snapshots."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from cloudleak.collectors.base import (
    BaseCollector,
    CollectedRelationship,
    CollectedResource,
    CollectorClientProvider,
)
from cloudleak.collectors.ec2 import _tags_to_dict


class EBSCollector(BaseCollector):
    """Collects EBS volumes (ec2:DescribeVolumes) and snapshots (ec2:DescribeSnapshots)."""

    collector_name = "ebs"
    required_permissions = ("ec2:DescribeVolumes", "ec2:DescribeSnapshots")
    source_api = "ec2:DescribeVolumes"
    managed_resource_types = ("ebs_volume", "ebs_snapshot")

    def collect_region(
        self,
        account_id: str,
        region: str,
        client: CollectorClientProvider,
        collected_at: datetime,
    ) -> tuple[list[CollectedResource], list[CollectedRelationship], int]:
        resources: list[CollectedResource] = []
        relationships: list[CollectedRelationship] = []
        total_calls = 0

        vol_resp, attempts_v = self._call_with_retry(lambda: client.call("ec2", "DescribeVolumes", region))
        total_calls += attempts_v
        for vol in vol_resp.get("Volumes", []):
            vol_id = vol["VolumeId"]
            tags = _tags_to_dict(vol.get("Tags"))
            attachments = vol.get("Attachments", [])
            payload: dict[str, Any] = {
                "volume_id": vol_id,
                "size_gb": vol.get("Size", 0),
                "volume_type": vol.get("VolumeType", "gp3"),
                "iops": vol.get("Iops"),
                "create_time": vol.get("CreateTime"),
                "attachments": attachments,
                "availability_zone": vol.get("AvailabilityZone"),
            }
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="ebs_volume",
                    native_id=vol_id,
                    arn=f"arn:aws:ec2:{region}:{account_id}:volume/{vol_id}",
                    name=tags.get("Name") or vol_id,
                    state=vol.get("State", "unknown"),
                    tags=tags,
                    native_payload=payload,
                    source="ec2:DescribeVolumes",
                    collected_at=collected_at,
                )
            )

        snap_resp, attempts_s = self._call_with_retry(
            lambda: client.call("ec2", "DescribeSnapshots", region, OwnerIds=["self"])
        )
        total_calls += attempts_s
        for snap in snap_resp.get("Snapshots", []):
            snap_id = snap["SnapshotId"]
            tags = _tags_to_dict(snap.get("Tags"))
            vol_id = snap.get("VolumeId")
            payload = {
                "snapshot_id": snap_id,
                "volume_id": vol_id,
                "volume_size_gb": snap.get("VolumeSize", 0),
                "start_time": snap.get("StartTime"),
                "description": snap.get("Description", ""),
            }
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="ebs_snapshot",
                    native_id=snap_id,
                    arn=f"arn:aws:ec2:{region}:{account_id}:snapshot/{snap_id}",
                    name=tags.get("Name") or snap_id,
                    state=snap.get("State", "unknown"),
                    tags=tags,
                    native_payload=payload,
                    source="ec2:DescribeSnapshots",
                    collected_at=collected_at,
                )
            )
            if vol_id:
                relationships.append(
                    CollectedRelationship(
                        source_resource_key=("aws", account_id, region, "ebs_snapshot", snap_id),
                        target_resource_key=("aws", account_id, region, "ebs_volume", vol_id),
                        edge_type="snapshot_of_volume",
                        source_api="ec2:DescribeSnapshots",
                        region=region,
                        collected_at=collected_at,
                    )
                )

        return resources, relationships, total_calls
