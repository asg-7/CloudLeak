"""S3 metadata-only collector (NEVER lists or reads objects)."""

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


class S3MetadataCollector(BaseCollector):
    """Collects S3 bucket metadata only. Object listing and reading are strictly prohibited."""

    collector_name = "s3_metadata"
    required_permissions = (
        "s3:ListAllMyBuckets",
        "s3:GetBucketLocation",
        "s3:GetBucketTagging",
        "s3:GetBucketVersioning",
        "s3:GetPublicAccessBlock",
    )
    source_api = "s3:ListAllMyBuckets"
    managed_resource_types = ("s3_bucket",)

    def collect_region(
        self,
        account_id: str,
        region: str,
        client: CollectorClientProvider,
        collected_at: datetime,
    ) -> tuple[list[CollectedResource], list[CollectedRelationship], int]:
        # S3 ListAllMyBuckets is global; execute once on the first requested region (e.g., us-east-1)
        if region != "us-east-1":
            return [], [], 0

        resp, calls = self._call_with_retry(lambda: client.call("s3", "ListAllMyBuckets", region))
        resources: list[CollectedResource] = []

        for bucket in resp.get("Buckets", []):
            name = bucket["Name"]
            loc_resp, c1 = self._call_with_retry(
                lambda b=name: client.call("s3", "GetBucketLocation", region, Bucket=b)
            )
            calls += c1
            bucket_region = loc_resp.get("LocationConstraint") or "us-east-1"

            tag_resp, c2 = self._call_with_retry(
                lambda b=name: client.call("s3", "GetBucketTagging", region, Bucket=b)
            )
            calls += c2
            tags = _tags_to_dict(tag_resp.get("TagSet"))

            ver_resp, c3 = self._call_with_retry(
                lambda b=name: client.call("s3", "GetBucketVersioning", region, Bucket=b)
            )
            calls += c3

            pab_resp, c4 = self._call_with_retry(
                lambda b=name: client.call("s3", "GetPublicAccessBlock", region, Bucket=b)
            )
            calls += c4

            payload: dict[str, Any] = {
                "bucket_name": name,
                "creation_date": bucket.get("CreationDate"),
                "versioning_status": ver_resp.get("Status", "Disabled"),
                "public_access_block": pab_resp.get("PublicAccessBlockConfiguration", {}),
                "metadata_only": True,
            }
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=bucket_region,
                    resource_type="s3_bucket",
                    native_id=name,
                    arn=f"arn:aws:s3:::{name}",
                    name=name,
                    state="active",
                    tags=tags,
                    native_payload=payload,
                    source="s3:ListAllMyBuckets",
                    collected_at=collected_at,
                )
            )

        return resources, [], calls
