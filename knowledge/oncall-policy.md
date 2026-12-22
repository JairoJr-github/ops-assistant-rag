# On-call and escalation policy

## Severity levels

- SEV1: customers cannot buy or log in. Page the primary on-call immediately, open a bridge call, update status page every 30 minutes.
- SEV2: degraded but working (slow checkout, one region down). Primary on-call acknowledges within 15 minutes.
- SEV3: internal impact only. Handle during business hours.

## Escalation

1. Primary on-call has 15 minutes to acknowledge.
2. If not acknowledged, page the secondary on-call.
3. After 30 minutes without mitigation on a SEV1, page the engineering manager of the owning team.
4. Security incidents (leaked credential, suspicious access) always go to the security on-call, whatever the severity.

## Handover

At the end of the shift, write in #oncall-handover: open incidents, silenced alerts and anything unusual.
