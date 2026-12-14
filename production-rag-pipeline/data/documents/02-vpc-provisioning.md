# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# VPC Provisioning on the Northwind Cloud Platform

This synthetic runbook explains how VPCs are provisioned on the fictional
Northwind Cloud Platform (NCP). All values are invented for training use.

## Default VPC shape

Every provisioned VPC is a `/16` CIDR block (65,536 addresses) allocated from
the organization range `10.0.0.0/8`; the hub uses `10.0.0.0/16` and spokes start
at `10.16.0.0/16`. A default VPC contains, per availability zone: one public
`/24` subnet (256 addresses) for load balancers, one private application
`/20` subnet (4,096 addresses) for compute, and one data `/24` subnet (256
addresses) for databases. Three AZs therefore yield nine subnets per VPC.
DNS resolution and DNS hostnames are enabled by default; disabling either
requires a security exception (see the IAM document).

## Provisioning workflow

Provisioning is API-driven: `POST /v1/vpcs` with a requested CIDR, region, and
tenant ID. The request is validated in four steps. First, the CIDR must be a
valid /16 (or /20–/24 for non-production sandboxes). Second, the range must not
overlap any existing allocation; overlaps fail with `ERR-VPC-014` (CIDR
overlap) and include the conflicting allocation ID in the error body. Third,
quota is checked: a tenant may hold at most 40 production VPCs per region.
Fourth, mandatory tags (`owner`, `cost-center`, `environment`) must be present,
otherwise provisioning fails with `ERR-VPC-021` (missing mandatory tag).
Successful provisioning returns within 90 seconds; subnet route tables are
programmed before the API responds, so the VPC is usable immediately.

## Routing

Each VPC has three route tables (public, private, data) per AZ. Public route
tables point `0.0.0.0/0` at the internet gateway. Private route tables point
`0.0.0.0/0` at the regional NAT gateway in the hub VPC (`nat-hub-prod`), which
is why private-subnet egress is centrally logged. Data route tables have no
default route at all; data-tier egress is impossible by construction. Local
routes for the VPC CIDR are implicit in every table. Peering routes to the hub
(`10.0.0.0/16`) are added automatically and are not editable by tenants.

## Deletion and update rules

A VPC cannot be deleted while it contains running instances, peering
connections, or load balancers; the API returns `ERR-VPC-030` listing blockers.
Deletion is a two-step soft delete: the VPC enters `pending-delete` for 24
hours (recoverable) and is then purged. CIDR blocks are immutable after
creation — changing a VPC's CIDR means provisioning a new VPC and migrating
workloads. Subnets can be added per AZ up to six additional `/24` blocks;
additional blocks require a change ticket because route-table propagation to
the hub can take up to 5 minutes.

## Common failures

`ERR-VPC-014` overlap requests happen when teams hard-code CIDRs from the
sandbox range (`10.240.0.0/16` and above) into production requests. Always
request "auto" allocation unless a peered network forces a specific range.
`ERR-VPC-052` (no capacity in AZ) is transient and usually clears within an
hour; retry with exponential backoff rather than switching regions, because
cross-region peering is not supported for spoke VPCs.
