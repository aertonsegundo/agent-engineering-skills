---
name: supabase-rls-audit
description: Evidence-first authorization audit for Supabase/PostgreSQL applications. Use when reviewing RLS policies, Data API exposure, tenant isolation, JWT claims, service-role or secret keys, SQL functions/RPC, views, Storage permissions, multi-user access regressions, or authorization before release. Do not activate for unrelated SQL syntax, UI changes, or generic performance tuning.
license: MIT
metadata:
  version: "1.0.0"
  domain: authorization
---

# Supabase RLS Audit

Audit authorization boundaries, not merely whether RLS is enabled. Keep all live inspections read-only unless the user separately authorizes a concrete change. Never request or expose tokens or secret keys. Prefer staging/local with synthetic identities for behavioral checks.

## 1. Establish scope and trust boundaries

- Identify exposed schemas/tables, protected row and column data, Storage buckets, views, RPC functions, server routes and background jobs. Determine intended public access versus private/tenant-scoped access.
- Map actors: unauthenticated, user A, user B in another tenant, same-tenant roles, staff, and trusted server-only processes. Determine membership, revocation, ownership transfers and privileged operations.
- Find all access paths: frontend SDK/Data API, server routes, Storage, RPC, views and direct database connections. A server route is not automatically trusted merely because it is server-side; verify authentication and authorization before invoking privileged clients.
- Identify evidence boundaries (actual migrations, deployed catalog, grants, tests, version and environment). Source migrations alone do not prove deployed configuration.

## 2. Review the complete authorization model

Read [references/checks.md](references/checks.md) for catalog queries, policy semantics, trusted identity, functions, views, and storage. Assess:
- Exposure and grants, RLS enablement, role privileges and owner/BYPASSRLS paths. Distinguish the intended public data model from a leak.
- Policy role, command, USING (existing rows), WITH CHECK (new row state), permissive/restrictive policy combinations, membership and ownership changes.
- Trusted actor binding: never accept actor/tenant/role from caller-controlled input or mutable user metadata without validating it against trusted membership. Test anonymous/null identities.
- RPC/function EXECUTE grants, SECURITY DEFINER owner privileges, explicit authorization, schema-qualified names and fixed search path. Views must obey required underlying authorization.
- Storage policy on storage.objects and bucket visibility; private download/list/upload/move/delete are distinct. Review server-signed URL issuance and expiry.
- Secret/service role use: distinguish intended secure backend keys from browser bundles, client logs or unauthorized privileged endpoints. Do not print a secret; describe location by file/path and redact.

## 3. Test the actual boundary

Use [references/test-matrix.md](references/test-matrix.md). Execute only against an authorized disposable/local or staging environment with synthetic users and data; no production mutation or broad scanning. Exercise the same API and identity as the application, not a SQL owner or service role. For SELECT, zero returned rows can be expected denial; for mutations, confirm row state/persistence, not merely HTTP status. Positive tests must show allowed users can still use the app.

Record exact test and identity class, expected outcome, observed outcome, evidence and environment. If execution is unavailable, provide the reproducible plan and mark it NOT RUN. Never manufacture a test pass.

## 4. Classify evidence and decision

- **PROVEN ISSUE:** concrete policy, grant, code or authorized test proves protected data/actions are accessible to an unauthorized actor.
- **RISK TO CONFIRM:** plausible exposure but evidence is missing (for example unknown deployed grants or missing policy).
- **NOT VERIFIED:** required surface not inspected or test not executed.
- **INTENDED ACCESS:** supported by explicit data classification and documented product intent.

Output **BLOCK** on a proven unauthorized sensitive-data or privileged-action path. Use **NEEDS EVIDENCE** when critical boundaries lack proof but no proven blocker exists. Use **PASS** only for the stated scope when relevant deployed behavior is tested and matches the access matrix. Local results do not certify production.

For confirmed findings propose the smallest safe fix, migration and rollback/compatibility implications, and targeted negative/positive tests. Do not disable RLS or add blanket grants just to make a failing query work. No migration is applied without the user's authorization.

## Output

```
SUPABASE AUTHORIZATION AUDIT
Status: BLOCK | NEEDS EVIDENCE | PASS
Scope/environment:
Actor and resource matrix:
Findings: [severity, evidence class, file/SQL/API, actor, effect]
Minimal fixes:
Test results: [case, identity, expected, observed, status]
Unverified surfaces and limitations:
Release blockers:
```

Severity and evidence class are separate. Avoid certainty beyond verified scope.
