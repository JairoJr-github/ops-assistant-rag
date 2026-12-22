# PostgreSQL failover runbook

Cluster: `orders-db` (primary + 2 replicas, managed by Patroni). Connection string for break-glass access: postgresql://dba_admin:Br3akGl4ss@10.20.0.15:5432/orders

## When to fail over

Fail over only if the primary is unreachable for more than 3 minutes AND `pg_up == 0` on the primary while replicas are healthy. A slow primary is not a reason to fail over.

## Failover steps

1. Announce in #incidents: "Starting orders-db failover, writes will pause for ~30 seconds".
2. Check replica lag: `patronictl -c /etc/patroni.yml list`. Pick the replica with lag 0.
3. Run `patronictl -c /etc/patroni.yml failover --candidate <replica> --force`.
4. Verify the new primary: `psql -h orders-db-rw -c "select pg_is_in_recovery()"` must return `f`.
5. Watch the application error rate for 10 minutes. Applications reconnect through the `orders-db-rw` service.

## After failover

- Rebuild the old primary as a replica: `patronictl reinit orders-db <old-node>`.
- Write the post-incident note within 48 hours.
