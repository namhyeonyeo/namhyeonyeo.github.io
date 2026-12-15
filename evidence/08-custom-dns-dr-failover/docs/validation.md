# Validation Procedure

Addresses and names below are sanitized placeholders.

## 1. Confirm the delivered objects

The resolver is delivered by ArgoCD, so the first check is that the three
objects exist and carry the tracking-id of the expected Application.

```bash
kubectl get po,cm,svc -n app-ns | grep custom
kubectl get svc custom-dns-svc -n app-ns -o jsonpath='{.spec.clusterIP}{"\n"}'
```

Expected: one `custom-dns` Pod `Running`, `custom-dns-config` present, and
`custom-dns-svc` holding the pinned ClusterIP that consumers reference.

## 2. Confirm the Pod is serving

```bash
kubectl get deploy custom-dns -n app-ns -o jsonpath='{.status.readyReplicas}{"\n"}'
kubectl logs -n app-ns deploy/custom-dns --tail=20
```

`readyReplicas: 1` only says the readiness probe on `:8181` passed. It does
not say the forward target answers — that is step 3.

## 3. Resolve the external name through this resolver

From an unrelated tool Pod, so the answer is not taken from the consumer's
own cache:

```bash
kubectl exec -n ops-tools deploy/ops-tools -it -- \
  nslookup api-gateway.apps.example.internal 203.0.113.53
```

Expected: an A record served by the DR-site DNS. Compare against the same
query sent to the production resolver:

```bash
kubectl exec -n ops-tools deploy/ops-tools -it -- \
  nslookup api-gateway.apps.example.internal 203.0.113.10
```

The two answers differing is the point of the build — it proves the second
resolver is genuinely reaching a different upstream, not shadowing kube-dns.

## 4. Confirm cluster-internal names still work

This is the check that catches a Corefile with only a `.:53` block. If the
zone delegations are missing, Service discovery inside the cluster breaks
for every Pod attached to this resolver.

```bash
kubectl exec -n ops-tools deploy/ops-tools -it -- \
  nslookup kubernetes.default.svc.cluster.local 203.0.113.53
```

Expected: the kube-dns answer, forwarded through.

## 5. Confirm the consumer is actually using it

```bash
kubectl exec -n app-ns sample-gateway-0 -- cat /etc/resolv.conf
```

Expected: `nameserver 203.0.113.53`. A workload that was rolled out before the
`dnsConfig` change keeps the old resolv.conf until its Pod is recreated.

## 6. Metrics path

```bash
kubectl exec -n ops-tools deploy/ops-tools -- \
  curl -s http://203.0.113.53:9153/metrics | grep -E 'coredns_dns_requests_total|coredns_forward'
```

`coredns_forward_healthcheck_broken_total` rising is the signal that the
configured upstream is unreachable — the failure this resolver exists to
survive, seen from the resolver itself.

## Troubleshooting sequence

```text
consumer /etc/resolv.conf
 -> custom-dns Service ClusterIP + Endpoints
 -> custom-dns Pod ready (/ready :8181)
 -> Corefile zone match (cluster.local vs .)
 -> forward target reachable (UDP/TCP 53)
 -> upstream DNS answer
 -> cache TTL (30s) before the change is visible
```
