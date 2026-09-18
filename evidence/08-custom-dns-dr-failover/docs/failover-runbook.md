# Failover Runbook — switching a workload to the DR resolver

Sanitized. The point of this page is the sequence and the checks, not the
addresses.

## What this changes and what it does not

Switching the resolver changes **which IP a name resolves to, for Pods that
point at this resolver**. It does not move data, does not fail over a
database, and does not repoint anything that holds a hardcoded IP instead of
an FQDN.

It also does not move the other consumers of the same gateway. That server is
a shared API entry point — VM-hosted systems and the EAI integration path
call through it too, resolving through their own resolvers. Running this
procedure moves the Kubernetes share of the traffic and nothing else. Stating
that before a drill is the difference between a partial failover you planned
and one you discover.

## Preconditions

- `custom-dns` is `Running` and `Ready` in the target cluster.
- The DR-site DNS server answers for the names in scope, from inside the
  cluster network. Verified with step 3 of `validation.md`.
- The consuming workload resolves its dependency by FQDN.

## Switch

1. Set `dnsPolicy: None` + `dnsConfig.nameservers: [<custom-dns ClusterIP>]`
   on the consumer's Pod template (Git, then ArgoCD sync — not `kubectl edit`).
2. Roll the consumer so the new `/etc/resolv.conf` is written. A running Pod
   does not pick this up.
3. Confirm from inside the consumer:
   ```bash
   kubectl exec -n app-ns <pod> -- cat /etc/resolv.conf
   kubectl exec -n app-ns <pod> -- nslookup api-gateway.apps.example.internal
   ```
4. Confirm the application actually reconnects. Some runtimes cache DNS for
   the life of the process, independent of the resolver.

## Timing

`cache 30` in the Corefile bounds how long a previously cached answer can
still be served. Expect up to ~30s of stale answers after an upstream record
changes, plus whatever the application's own DNS cache adds. Shortening the
cache speeds up switchover and increases query load on the upstream; 30s was
kept because the switch is a deliberate operation, not a per-second one.

## Rollback

Revert the `dnsConfig` block in Git and roll the consumer. The resolver
itself can stay deployed — it is inert for any workload that does not point
at it, which is why it can live in the cluster ahead of the event it exists
for.

## Known gaps

- **`replicas: 1`.** A single Pod on the DNS path of a failover mechanism is
  a single point of failure at exactly the wrong moment. The anti-affinity
  rule is already written for more than one replica; raising the count and
  adding a `PodDisruptionBudget` is the first change to make before this is
  relied on under load.
- **No synthetic check.** The metrics endpoint is scraped, but nothing
  periodically resolves a known name through this resolver and alerts on the
  answer. Until that exists, a broken upstream is only visible during a drill.
- **Drill cadence.** A failover path that is never exercised is a claim, not
  a capability.
- **No cross-platform sequencing.** The order in which the Kubernetes-side
  and VM/EAI-side consumers switch is not written down anywhere, and the two
  are owned by different teams. Until that sequence exists, a site failover
  has a window where half the callers are pointed at each site.
