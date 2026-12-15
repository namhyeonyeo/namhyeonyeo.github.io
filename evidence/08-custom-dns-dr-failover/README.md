# Custom CoreDNS — DR Resolver Path

**Evidence label:** SANITIZED PRODUCTION EXAMPLE
**Date:** 2026.06

## Problem

A workload in the production cluster reached a central API gateway by FQDN.

That gateway is not a Kubernetes component. It is the shared API entry point
for the site: VM-hosted business systems call through it as well, and in this
sector the enterprise integration (EAI) traffic between core and peripheral
systems goes through the same server. Kubernetes is one consumer among
several — which is why the cluster does not get to decide the gateway's
address, only which resolver it asks about the name.

That name was resolved by the production-site DNS, so the name and the site
were bound together: if the production site went down, every Pod kept asking
the production resolver for an address in a site that was no longer serving.

The DR site had its own DNS with its own answer for the same name. Nothing
in the cluster could reach it.

Changing the cluster's kube-dns upstream would have worked and was rejected:
kube-dns is shared by every namespace in the cluster, so that change moves
every workload at once, including the ones that must stay on production.

## Design

A second CoreDNS Deployment inside the cluster, owning only the external
view:

- `cluster.local`, `in-addr.arpa`, `ip6.arpa` are forwarded back to kube-dns,
  so Service discovery and PTR lookups are unchanged for anything that
  attaches to it.
- `.` is forwarded to the DR-site DNS.
- The Service holds a pinned ClusterIP. Consumers carry that address in
  `spec.dnsConfig.nameservers`, so the resolver can be recreated without
  editing every consumer.

Scope of the switch is therefore per workload, decided in that workload's Pod
template, and kube-dns is left alone.

## Scope boundary

This resolver changes the name-to-address mapping **as seen from inside the
cluster**, and nothing else. The VM-side consumers of the same gateway, and
the EAI integration path, resolve through their own resolvers and do not move
with it. A site-level failover is a larger procedure; this is the Kubernetes
share of it, prepared in advance so it is not improvised on the day.

## Why it is deployed before it is needed

The resolver is inert for any Pod that does not point at it. Deploying it
during an outage would mean a registry pull, a scheduling decision and a
first-time config validation at the worst possible moment. Deployed ahead of
time, the failover step is a Pod-template change on the consumer.

## Delivery

Deployed through ArgoCD as one Application per cluster; all three objects
carry the `argocd.argoproj.io/tracking-id` annotation. No `kubectl apply`
path — the Corefile is the switch, and it belongs in Git with the same
review and rollback as the rest of the platform.

## Hardening carried in the manifest

- `dnsPolicy: Default` on the resolver Pod, so CoreDNS does not resolve its
  own forward target through kube-dns.
- `readOnlyRootFilesystem: true`, `allowPrivilegeEscalation: false`,
  capabilities dropped to `ALL` plus `NET_BIND_SERVICE` for port 53.
- ConfigMap mounted read-only.
- `/health` (`:8080`) liveness and `/ready` (`:8181`) readiness probes.
- Prometheus metrics on `:9153` with scrape annotations on the Service.
- FIPS-validated CoreDNS build, pulled from the internal registry — the
  environment is air-gapped.

## Known gaps

`replicas: 1`. See `docs/failover-runbook.md`.

## Files

| Path | What it is |
| --- | --- |
| `manifests/configmap-corefile.yaml` | The Corefile. The zone split is the whole design. |
| `manifests/service.yaml` | Pinned ClusterIP + metrics port. |
| `manifests/deployment.yaml` | Resolver Pod, probes and security context. |
| `manifests/consumer-dnsconfig.yaml` | Illustrative consumer attachment. |
| `docs/validation.md` | How the resolver was checked after rollout. |
| `docs/failover-runbook.md` | Switch, timing, rollback, known gaps. |

## Public sanitization

The original material contained customer-internal addresses and an internal
FQDN. This public copy substitutes documentation values throughout:

| Original | Public |
| --- | --- |
| DR-site DNS server | `192.0.2.53` |
| kube-dns ClusterIP | `203.0.113.10` |
| custom-dns ClusterIP | `203.0.113.53` |
| production answer for the gateway FQDN | `198.51.100.34` |
| gateway FQDN | `api-gateway.apps.example.internal` |
| namespace / cluster / ArgoCD Application names | generic equivalents |
| container image path | `registry.internal/...` |
