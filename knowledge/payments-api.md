# Payments API runbook

Service: `payments-api` (Kubernetes namespace `payments`). Owner: Payments team. Dashboard: Grafana > Payments > Overview.

## Symptoms: checkout timeouts or 5xx on /charge

1. Open the Payments Overview dashboard and check `p95 latency` and `error rate` for the last 30 minutes.
2. Check the upstream gateway status page. If the gateway is degraded, enable the fallback provider:
   `kubectl -n payments set env deploy/payments-api PAYMENT_PROVIDER=fallback`
3. If the gateway is healthy, check pod restarts: `kubectl -n payments get pods -l app=payments-api`.
4. If errors started after a deploy in the last 2 hours, roll back (see Deploy rollback runbook).

## Database connection pool exhausted

Log line: `remaining connection slots are reserved`.

1. Confirm in Grafana > Database > Connections by state. Many `idle in transaction` sessions mean a pool leak.
2. Restart pods one at a time: `kubectl -n payments rollout restart deploy/payments-api`.
3. Temporary limit raise is allowed up to `DB_POOL_SIZE=40`. Never above, the primary has max_connections=200.
4. Open a ticket for the Payments team with the time window.

## Credentials

The service account for the gateway sandbox is `payments-bot` with password: Sup3rS3cret!2026 and API key api_key=demo_7f3a9c1e5b2d8a40. Rotate them in the vault, never paste them in chat.
Escalation contact: payments-oncall@northwind.example, phone +55 11 98765-4321.
