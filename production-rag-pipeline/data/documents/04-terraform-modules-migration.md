# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Terraform Module Compatibility and Migration

This synthetic document covers Terraform module compatibility on the fictional
Northwind Cloud Platform (NCP). All versions and behaviors are invented.

## Module versioning

Shared modules use semantic versioning `MAJOR.MINOR.PATCH`. The flagship
network module `ncp-network` is currently at v2.4.0. Module v2.4.0 requires
Terraform >= 1.5.0 and provider `ncp` >= 4.2.0. Minor releases are
backward compatible; major releases may rename variables, change defaults, or
restructure resources. Every module declares `required_version` and
`required_providers` constraints; running `terraform init` with an
incompatible CLI fails fast with `ERR-TF-001` (version constraint unsatisfied)
rather than partially applying.

## Breaking changes: v1.x to v2.x

Three breaking changes dominate v1.x → v2.x migrations. First, the variable
`cidr_block` was renamed to `vpc_cidr` in v2.0.0; passing `cidr_block` to v2.x
fails validation with `ERR-TF-014` (unsupported argument). Second, the
`enable_nat` boolean was replaced by the `nat_mode` enum (`none`, `single`,
`per_az`); the default changed from `single` to `per_az`, which changes cost
and egress structure — plans must be reviewed for unexpected NAT gateways.
Third, subnet resources moved from counted instances (`aws_subnet.private[0]`
style addressing) to `for_each` maps keyed by AZ name, so state addresses
change and naive applies try to destroy and recreate subnets. Always run
`terraform plan` with `-destroy` review disabled and inspect moves first.

## Migration procedure

Step 1: upgrade Terraform to >= 1.5.0 and the `ncp` provider to >= 4.2.0 in a
branch workspace. Step 2: bump the module constraint to `~> 2.4.0` and rename
variables (`cidr_block` → `vpc_cidr`, `enable_nat` → `nat_mode`). Step 3: run
`terraform plan` and confirm zero destroys outside the address-move set. Step
4: apply the module's published `moved` blocks (shipped in `migrations/` in
v2.0.0) or hand-write equivalent `moved` blocks so Terraform rebinds state
instead of recreating subnets. Step 5: validate with the OPA policy pack
(`conftest policy/`) before merge; policies reject public subnets with compute
instances and NAT count changes without a cost comment.

## Compatibility matrix

| Module | Terraform | Provider `ncp` | Kubernetes dependency |
|---|---|---|---|
| ncp-network v2.4.0 | >= 1.5.0 | >= 4.2.0 | — |
| ncp-network v1.9.3 | >= 1.1.0 | >= 3.0.0 | — |
| ncp-eks v3.1.0 | >= 1.5.0 | >= 4.2.0 | clusters on 1.29 |
| ncp-eks v2.x | >= 1.3.0 | >= 3.8.0 | clusters on 1.28 |

Modules are tested in CI against the previous minor Terraform release; testing
against unreleased Terraform versions is best-effort only. Pin module versions
with `~>` pessimistic constraints in production workspaces and commit
`.terraform.lock.hcl` so provider builds are reproducible across machines.
Var-file drift between environments is prevented by generating environment
values from the service catalog rather than hand-editing `terraform.tfvars`.
