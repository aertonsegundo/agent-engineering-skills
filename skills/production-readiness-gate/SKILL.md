---
name: production-readiness-gate
description: Evidence-based go/no-go review for shipping a service, application, migration, infrastructure change, or MVP. Use before production rollout, launch, major deploy, database migration, release approval, rollback review, or deciding whether an incident fix is ready. Assess user journeys, security, data migrations, recovery, observability, operational ownership and explicit release scope. Do not use for ordinary local edits or to design a whole architecture.
license: MIT
metadata:
  version: "1.0.0"
  domain: delivery
---

# Production Readiness Gate

Answer: **can this exact change be safely released to this exact environment now?** Reduce uncertainty rather than adding process. Never deploy, change production, apply migrations or purchase services solely because this review runs. A gate is a recommendation, not authorization.

## 1. Define the release boundary

Identify version/commit, target environment, critical user journeys, known changes and exclusions, dependencies, owner, release mechanism, time constraint, and impact if failure occurs. Identify risks from money, identity, private data, irreversible state, and external side effects. Use the smallest relevant gate; do not demand high-scale infrastructure for a low-risk MVP.

Classify feature exposure truthfully. Disabled, inaccessible features can be out of scope when server-side enforcement, default state, routes/jobs and no side effects are proven. A hidden button is not a feature flag.

## 2. Demand evidence for the applicable gates

Read [references/gates.md](references/gates.md) for the checklist. For each required gate, inspect the exact version and environment; gather tests, CI results, migration plans, backups, runtime health, configuration checks (not secrets), or concrete artifacts. Record source and time. Distinguish passing CI from a deployed smoke test. Never claim a test ran if it did not.

- Build/artifact identity, reproducible deployment, configuration parity and explicit dependencies.
- Critical user journeys including failure paths, cancellation, retries and external side effects; permissions, secret handling and isolation.
- Migration compatibility, safe recovery and restoration evidence proportional to the risk. A code rollback cannot automatically undo a destructive data migration.
- Health signals, logs, alert routing and responsible owner, with data/privacy-safe instrumentation and actionable thresholds.
- Rollout, stop conditions and a practical recovery path; prove rollback or forward recovery where applicable, with risk-appropriate acceptance.
- Limits, costs and capacity only where relevant; avoid blocking launch on speculative optimization.

If a specialist domain is relevant, invoke a compatible dedicated skill if installed (e.g., payment correctness for stored financial state; Supabase authorization audit for tenant boundaries). Do not duplicate its detailed work or assume it passed.

## 3. Classify findings and decide

**NO-GO**: verified release blocker such as a reproducible critical-journey failure, unauthorized access, uncontained irreversible data-loss risk, a required integration known broken, or no recoverable path for a high-risk change.

**NEEDS EVIDENCE**: critical evidence is missing, or only source/local evidence exists when staging/production readiness requires more. Missing proof is not a pass.

**GO WITH CONDITIONS**: no proven blocker and all critical evidence is present; residual risks are bounded, noncritical and explicitly assigned with mitigations and stop conditions. If a required condition is not met, deployment remains unauthorized.

**GO**: all applicable release gates verified for the exact scope; residual risks disclosed and accepted by the responsible decision maker. This is not permission for the assistant to deploy.

Classify each gate: PASS, FAIL, NOT VERIFIED or NOT APPLICABLE (with rationale). If a proven blocker and missing evidence coexist, verdict remains NO-GO.

Do not count tests alone as the gate. One P0 failed scenario outweighs thousands of unrelated passing tests.

## 4. Produce an actionable release decision

List P0 blockers, minimal fixes, owner or responsible role, evidence to unblock, sequence, and stop/recovery criteria. Avoid feature creep. Specify if a narrower safe release is plausible; exclude risky functionality only if the boundary is demonstrably enforced.

Use read-only evidence by default. Execute tests only in authorized environment; no unauthorized live traffic, schema changes, credential handling, or destructive fault injection.

```
PRODUCTION READINESS
Verdict: GO | GO WITH CONDITIONS | NEEDS EVIDENCE | NO-GO
Release version, scope, environment:
Gate matrix: [gate, status, evidence, owner]
P0 blockers and evidence gaps:
Minimal safe release / excluded scope:
Rollout and stop conditions:
Recovery and rollback limitations:
Unverified work:
Next decision and responsible owner:
```
