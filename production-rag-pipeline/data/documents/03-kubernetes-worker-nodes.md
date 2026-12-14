# SYNTHETIC ENTERPRISE DOCUMENTATION — Fictional training material for a university assignment. Not real company documentation.

# Kubernetes Worker Node Requirements

This synthetic document defines worker-node requirements for Kubernetes 1.29
clusters on the fictional Northwind Cloud Platform (NCP). Values are invented
for training use.

## Minimum node resources

Worker nodes must provide at least 4 vCPU and 16 GiB RAM. The standard general
purpose node type is `n2-standard-8` (8 vCPU, 32 GiB). System reservations are
mandatory: kubelet reserves 300m CPU and 384Mi memory for the OS, plus 1 GiB
memory for the container runtime on every node, so allocatable memory on a
4 vCPU / 16 GiB node is approximately 14.6 GiB. Nodes below the minimum fail
conformance checks at join time with `ERR-K8S-101` (insufficient resources).
Burstable node types with CPU overcommit above 2:1 are rejected by policy.

## Pod density and kubelet limits

The kubelet flag `--max-pods` is set to 110 per node by default, matching the
CNI's IPAM design (each pod receives a /26-equivalent share of the node subnet
budget). Raising `--max-pods` above 110 requires the CNI to be reconfigured and
is blocked by admission policy with `ERR-K8S-110`. Pods requesting more than
25% of node allocatable CPU or memory are scheduled only onto nodes labeled
`workload-type=large`. DaemonSets for logging and monitoring each reserve
100m CPU and 128Mi memory per node and count against the 110 pod budget.

## Operating system and runtime

Approved images are Ubuntu 22.04 LTS and Flatcar Stable 2024.x. The container
runtime is containerd 1.7 with the systemd cgroup driver; Docker is not
supported on Kubernetes 1.29 nodes. Kernel parameters: `vm.max_map_count=262144`
(for Elasticsearch-class workloads), `net.ipv4.ip_forward=1`, and
`net.core.somaxconn=32768`. Swap must be disabled; nodes booting with swap
enabled fail kubelet startup and report `ERR-K8S-118` (swap enabled). NTP sync
must be within 500 ms of cluster time, enforced by chrony with the hub DNS
servers; clock skew above 2 seconds triggers automatic node cordon.

## Labels, taints, and placement

Every worker node carries labels `topology.kubernetes.io/region`,
`topology.kubernetes.io/zone`, `nodepool`, and `workload-type` (one of
`general`, `large`, `gpu`, `network-optimized`). Control-plane and etcd nodes
carry the taint `node-role.kubernetes.io/control-plane=:NoSchedule` and never
run tenant workloads. GPU node pools (`n2-gpu-16`) carry
`accelerator=nvidia-t4:NoSchedule` unless the pool is dedicated. Node drains
during upgrades use a 10-minute grace period; PodDisruptionBudgets with
`minAvailable` above 50% can block drains and must be relaxed before upgrades.

## Version skew policy

Kubelet and kube-proxy must be within one minor version of the API server
(skew policy for 1.29: kubelets 1.28–1.29 are accepted; 1.27 is rejected at
join with `ERR-K8S-129`). Upgrades roll node pools one minor version at a time;
skipping versions (for example 1.28 directly to 1.30) is not supported because
feature gates removed between releases can change admission behavior. The
cluster autoscaler targets 70% average node utilization and scales between the
pool minimum (3 nodes for production pools) and maximum (configurable, default
50 nodes per pool).
