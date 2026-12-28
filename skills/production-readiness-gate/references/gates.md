# Release evidence checklist

Use only applicable gates for the actual release. The reviewer may use synthetic logs, test outputs and architecture records; never publish production credentials or customer data.

| Gate | Minimum relevant evidence | Example blocker |
| --- | --- | --- |
| Artifact identity | exact commit/build, target, config verified | staging tested different version |
| Core functionality | representative journeys, expected failures and critical dependency checks | payment marked complete but order not fulfilled |
| Authorization/privacy | allowed and denied identity paths, encryption/secrets policy, redacted logs | cross-tenant read or export |
| Data migration | backward/forward compatibility where needed, lock/volume plan, verified recovery | destructive migration without tested recovery |
| External effects | retries, idempotency, reconciliation/backout when relevant | retry causes duplicate charge |
| Operations | health and signals, monitoring owner, alert path, documented runbook | critical outage cannot be detected or assigned |
| Rollout | limited exposure when warranted, rollback/forward fix, objective stop criteria | irreversible release without recovery |
| Costs/limits | realistic workload, quotas and bounds relevant to launch | required external quota exceeded in representative test |

## Evidence quality

- A test report needs version, environment, observed result, timestamp and scope.
- A backup is not proof of restoration. For irreversible migrations, verify restore or a tested forward recovery plan against representative data, including RPO/RTO requirements.
- A feature excluded from release must be disabled at the authoritative boundary (server, routes, jobs, direct access); preserve old data safely.
- A health endpoint reporting 200 alone cannot prove the critical user journey.
- Use an explicit stop condition, e.g. a statistically appropriate increase in error rate relative to a verified baseline, or any confirmed duplicate financial effect. Do not invent universal latency/SLO targets.
- A rollback that reverts code may not reverse external effects, data migrations or messages already sent. Document reconciliation/compensation or escalation.
- Do not introduce queues, microservices or observability platforms purely to satisfy a checklist when existing capabilities meet the risk.

## Minimal decision record

Version / target / owner / traffic scope / changed flows / excluded flows / evidence references / blockers / conditions / stop criteria / recovery procedure / residual risks and approval owner.

Use staged verification rather than asserting broad readiness from a local unit-test suite. Use no-go for a demonstrated blocker, needs-evidence for missing critical proof, and explicitly explain the distinction.
