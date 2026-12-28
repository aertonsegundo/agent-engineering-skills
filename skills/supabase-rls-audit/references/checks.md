# Authorization review references

## Read-only catalog inventory

Adapt schema filters to actual Data API configuration; a schema being named public alone does not prove exposure. The following queries return metadata, not user rows. Run only in authorized environment.

```sql
select n.nspname as schema_name, c.relname, c.relrowsecurity,
       c.relforcerowsecurity, pg_get_userbyid(c.relowner) as owner
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where c.relkind in ('r','p') and n.nspname in ('public')
order by 1,2;

select schemaname, tablename, policyname, permissive, roles, cmd, qual, with_check
from pg_policies where schemaname in ('public','storage')
order by 1,2,3;

select table_schema, table_name, grantee, privilege_type
from information_schema.table_privileges
where table_schema = 'public'
order by 1,2,3,4;

select n.nspname, p.proname, p.prosecdef, p.proconfig,
       pg_get_userbyid(p.proowner) as owner, p.proacl
from pg_proc p join pg_namespace n on n.oid=p.pronamespace
where n.nspname='public';
```

The inventory is not complete V1 proof: effective privileges include role hierarchy, default grants, schema usage, column privileges, function signatures and other exposed schemas. Inspect them as required. Do not infer PUBLIC execute from a null ACL without checking the applicable default privileges.

## RLS policy semantics

- SELECT/DELETE filter candidate rows with USING; INSERT evaluates WITH CHECK; UPDATE may need both (and an applicable SELECT policy). A USING clause can be inherited by WITH CHECK when no separate check is supplied where PostgreSQL supports that.
- Permissive policies can broaden each other; restrictive policies add constraints and need a permissive policy to allow access. Check all applicable roles and commands together.
- Do not grant clients unrestricted UPDATE on ownership fields when a user could move a row to an unauthorized tenant. Check post-update state and related memberships.
- Role grants and RLS are complementary; table owners and roles with BYPASSRLS have special behavior. No owner/admin test establishes browser-client isolation.
- For an owner-only resource, use a policy that checks trusted identity. Do not treat null auth.uid() as permission. Test membership change and JWT refresh/expiry where claims are used.

## RPC, views and server keys

Prefer SECURITY INVOKER unless a privileged operation is necessary. For SECURITY DEFINER, limit execution grants, validate the caller's authorization for the requested resource, pin search_path and schema-qualify relations. A grant to authenticated alone does not establish resource ownership. Assess function owners and effective privileges. For views on PostgreSQL 15+, evaluate security_invoker where appropriate; on older versions, use a restricted alternative and verify effective exposure.

Use elevated server-only keys for deliberately trusted components with explicit authorization checks. Never copy keys into front-end bundles, screenshots, logs, tests or public examples. A public/publishable key is not itself a secret; effective access depends on identity and grants.

Storage bucket visibility and object authorization differ. Confirm public downloads are intentional. Review signed URLs, their issuer authorization and expiry, plus operation-specific storage.objects policies.

Official reference material (reviewed 2026-12-28):
- https://supabase.com/docs/guides/database/postgres/row-level-security
- https://supabase.com/docs/guides/database/functions
- https://supabase.com/docs/guides/storage/security/access-control
- https://supabase.com/docs/guides/getting-started/api-keys
- https://supabase.com/docs/guides/database/postgres/column-level-security
