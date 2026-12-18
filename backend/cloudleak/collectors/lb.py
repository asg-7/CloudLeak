"""Load Balancer collector for ALB, NLB (elbv2) and Classic LB (elb)."""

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


class LoadBalancerCollector(BaseCollector):
    """Collects ALB/NLB and Classic Load Balancers."""

    collector_name = "elb"
    required_permissions = (
        "elasticloadbalancing:DescribeLoadBalancers",
        "elasticloadbalancing:DescribeTargetGroups",
        "elasticloadbalancing:DescribeTags",
    )
    source_api = "elbv2:DescribeLoadBalancers"
    managed_resource_types = ("load_balancer", "target_group")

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

        lb_resp, a1 = self._call_with_retry(lambda: client.call("elbv2", "DescribeLoadBalancers", region))
        calls += a1
        lbs = lb_resp.get("LoadBalancers", [])
        arns = [lb["LoadBalancerArn"] for lb in lbs if "LoadBalancerArn" in lb]
        tags_by_arn: dict[str, dict[str, str]] = {}
        if arns:
            tag_resp, a_tag = self._call_with_retry(
                lambda: client.call("elbv2", "DescribeTags", region, ResourceArns=arns)
            )
            calls += a_tag
            for td in tag_resp.get("TagDescriptions", []):
                tags_by_arn[td["ResourceArn"]] = _tags_to_dict(td.get("Tags"))

        for lb in lbs:
            arn = lb["LoadBalancerArn"]
            lb_name = lb.get("LoadBalancerName", arn)
            tags = tags_by_arn.get(arn, {})
            payload: dict[str, Any] = {
                "lb_type": lb.get("Type", "application"),
                "scheme": lb.get("Scheme", "internet-facing"),
                "vpc_id": lb.get("VpcId"),
                "dns_name": lb.get("DNSName"),
            }
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="load_balancer",
                    native_id=lb_name,
                    arn=arn,
                    name=lb_name,
                    state=lb.get("State", {}).get("Code", "active"),
                    tags=tags,
                    native_payload=payload,
                    source="elbv2:DescribeLoadBalancers",
                    collected_at=collected_at,
                )
            )

        tg_resp, a2 = self._call_with_retry(lambda: client.call("elbv2", "DescribeTargetGroups", region))
        calls += a2
        for tg in tg_resp.get("TargetGroups", []):
            tg_arn = tg["TargetGroupArn"]
            tg_name = tg.get("TargetGroupName", tg_arn)
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="target_group",
                    native_id=tg_name,
                    arn=tg_arn,
                    name=tg_name,
                    state="active",
                    tags={},
                    native_payload={
                        "protocol": tg.get("Protocol"),
                        "port": tg.get("Port"),
                        "vpc_id": tg.get("VpcId"),
                        "load_balancer_arns": tg.get("LoadBalancerArns", []),
                    },
                    source="elbv2:DescribeTargetGroups",
                    collected_at=collected_at,
                )
            )
            for lb_arn in tg.get("LoadBalancerArns", []):
                matching_lb = next((lb for lb in lbs if lb["LoadBalancerArn"] == lb_arn), None)
                if matching_lb:
                    relationships.append(
                        CollectedRelationship(
                            source_resource_key=(
                                "aws",
                                account_id,
                                region,
                                "load_balancer",
                                matching_lb.get("LoadBalancerName", lb_arn),
                            ),
                            target_resource_key=("aws", account_id, region, "target_group", tg_name),
                            edge_type="routes_to_target_group",
                            source_api="elbv2:DescribeTargetGroups",
                            region=region,
                            collected_at=collected_at,
                        )
                    )

        clb_resp, a3 = self._call_with_retry(lambda: client.call("elb", "DescribeLoadBalancers", region))
        calls += a3
        for clb in clb_resp.get("LoadBalancerDescriptions", []):
            name = clb["LoadBalancerName"]
            resources.append(
                CollectedResource(
                    provider="aws",
                    account_id=account_id,
                    region=region,
                    resource_type="load_balancer",
                    native_id=f"clb/{name}",
                    arn=None,
                    name=name,
                    state="active",
                    tags={},
                    native_payload={
                        "lb_type": "classic",
                        "scheme": clb.get("Scheme", "internet-facing"),
                        "vpc_id": clb.get("VPCId"),
                        "dns_name": clb.get("DNSName"),
                    },
                    source="elb:DescribeLoadBalancers",
                    collected_at=collected_at,
                )
            )

        return resources, relationships, calls
