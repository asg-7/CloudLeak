"""EC2 read-only collector."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from cloudleak.collectors.base import (
    BaseCollector,
    CollectedRelationship,
    CollectedResource,
    CollectorClientProvider,
)


def _tags_to_dict(tag_list: list[dict[str, str]] | None) -> dict[str, str]:
    return {t["Key"]: t.get("Value", "") for t in (tag_list or []) if "Key" in t}


class EC2Collector(BaseCollector):
    """Collects EC2 instances via ec2:DescribeInstances."""

    collector_name = "ec2"
    required_permissions = ("ec2:DescribeInstances",)
    source_api = "ec2:DescribeInstances"
    managed_resource_types = ("ec2_instance",)

    def collect_region(
        self,
        account_id: str,
        region: str,
        client: CollectorClientProvider,
        collected_at: datetime,
    ) -> tuple[list[CollectedResource], list[CollectedRelationship], int]:
        resp, attempts = self._call_with_retry(lambda: client.call("ec2", "DescribeInstances", region))
        resources: list[CollectedResource] = []
        relationships: list[CollectedRelationship] = []

        for reservation in resp.get("Reservations", []):
            for inst in reservation.get("Instances", []):
                inst_id = inst["InstanceId"]
                tags = _tags_to_dict(inst.get("Tags"))
                attached_vols = [
                    bdm["Ebs"]["VolumeId"]
                    for bdm in inst.get("BlockDeviceMappings", [])
                    if isinstance(bdm.get("Ebs"), dict) and bdm["Ebs"].get("VolumeId")
                ]
                arn = f"arn:aws:ec2:{region}:{account_id}:instance/{inst_id}"
                payload: dict[str, Any] = {
                    "instance_id": inst_id,
                    "instance_type": inst.get("InstanceType", "unknown"),
                    "launch_time": inst.get("LaunchTime"),
                    "vpc_id": inst.get("VpcId"),
                    "subnet_id": inst.get("SubnetId"),
                    "attached_ebs_volume_ids": attached_vols,
                    "platform": inst.get("PlatformDetails", "Linux/UNIX"),
                }
                resources.append(
                    CollectedResource(
                        provider="aws",
                        account_id=account_id,
                        region=region,
                        resource_type="ec2_instance",
                        native_id=inst_id,
                        arn=arn,
                        name=tags.get("Name") or inst_id,
                        state=inst.get("State", {}).get("Name", "unknown"),
                        tags=tags,
                        native_payload=payload,
                        source="ec2:DescribeInstances",
                        collected_at=collected_at,
                    )
                )
                for vol_id in attached_vols:
                    relationships.append(
                        CollectedRelationship(
                            source_resource_key=("aws", account_id, region, "ec2_instance", inst_id),
                            target_resource_key=("aws", account_id, region, "ebs_volume", vol_id),
                            edge_type="attached_volume",
                            source_api="ec2:DescribeInstances",
                            region=region,
                            collected_at=collected_at,
                        )
                    )
        return resources, relationships, attempts
