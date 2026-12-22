# Deploy rollback runbook

All services deploy with Argo CD from the `platform-manifests` repository.

## Decide fast

Roll back first, investigate later, when ANY of these is true within 2 hours of a deploy:
- error rate above 2% for 5 minutes;
- p95 latency doubled;
- a business alert such as NoOrders fired.

## Roll back

1. In Argo CD, open the application, click History and Rollback, pick the previous healthy revision.
2. CLI alternative: `argocd app rollback <app> <previous-revision-id>`.
3. Pause auto-sync so the bad version does not come back: `argocd app set <app> --sync-policy none`.
4. Post in #incidents with the app name, bad version and good version.

## After the rollback

Re-enable auto-sync only after the fix is merged and reviewed. Link the rollback in the release ticket.
