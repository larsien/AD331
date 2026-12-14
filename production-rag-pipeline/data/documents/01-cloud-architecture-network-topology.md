# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Northwind Cloud Platform: Cloud Architecture and Network Topology

This synthetic document describes the fictional Northwind Cloud Platform (NCP)
reference architecture. It exists so retrieval systems can be exercised against
realistic enterprise prose. All names, numbers, and policies are invented.

## Regions and availability zones

NCP operates in three regions: `us-east-1` (primary), `us-west-2` (secondary),
and `eu-central-1` (data-residency region for EU workloads). Each region has
three availability zones (AZs): `a`, `b`, and `c`. Production workloads must
span at least two AZs; single-AZ deployments are permitted only for development
accounts. Cross-region replication lag targets are under 2 seconds for the
control-plane database and under 15 seconds for object storage. The platform
cell model places each tenant in exactly one cell per region, and a cell never
spans regions, which bounds blast radius during regional failures.

## Hub-and-spoke network topology

The network uses a hub-and-spoke topology. The hub VPC (`hub-prod`) hosts shared
network services: centralized egress through NAT gateways, DNS resolution,
intrusion detection, and the firewall cluster. Every workload VPC (spoke)
peers with the hub over transit gateways and has no direct peering with other
spokes. East-west traffic between spokes is inspected at the hub firewall,
which is intentional: policy is enforced in one place. Spoke-to-spoke latency
adds roughly 0.4 ms per transit hop, accepted as the cost of central inspection.

## Network tiers

Each spoke VPC is divided into three tiers. The public tier hosts load
balancers only; no compute node accepts traffic directly from the internet.
The private application tier hosts services and has outbound-only internet
access via NAT. The data tier has no NAT route at all and is reachable only
from the application tier on database ports. A fourth management tier, present
only in the hub, hosts bastion hosts and break-glass access. Security group
rules are allow-listed per tier: data-tier security groups accept ingress only
from application-tier security group IDs, never from CIDR blocks.

## Addressing plan

The organization address space is `10.0.0.0/8`. The hub occupies
`10.0.0.0/16`. Spoke VPCs are allocated /16 blocks sequentially from
`10.16.0.0/16` upward. Within a spoke, public subnets are `/24` blocks at the
base of the range, private application subnets are `/20` blocks, and data
subnets are `/24` blocks at the top of the range. Overlapping allocations are
rejected by the provisioning API with error `ERR-NET-002` (address space
overlap). See the VPC provisioning document for allocation mechanics.

## Traffic flow and failure behavior

Ingress flows: internet → public load balancer → application tier → data tier.
Egress flows: application tier → NAT gateway in the hub → internet; data tier
egress is denied by route absence, not by firewall rule, so a firewall outage
cannot accidentally open data-tier egress. If an AZ fails, load balancers drain
its targets within 30 seconds and connection draining completes within 120
seconds. Regional failover is manual for data services (see the observability
document) and automated for stateless tiers, with a recovery time objective
(RTO) of 15 minutes and recovery point objective (RPO) of 5 minutes.
