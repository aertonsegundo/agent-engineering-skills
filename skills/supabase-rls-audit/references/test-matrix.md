# Minimal authorization test matrix

Use disposable synthetic identities, two distinct tenants, and representative resources. Explicitly declare whether each operation should be possible. Apply to the actual access path, including direct API calls available to the client rather than only UI controls.

| Case | Actor and resource | Expected for a private per-tenant resource |
| --- | --- | --- |
| 01 | anonymous, list/read | deny |
| 02 | member A, own tenant resource | allow operations permitted by role |
| 03 | member B, other tenant resource | deny read/update/delete |
| 04 | member A, create with other tenant ID | deny |
| 05 | member A, change existing row to other tenant ID | deny |
| 06 | member, call privileged RPC on arbitrary resource | deny unless authorized |
| 07 | member B, exposed view or storage path of A | deny |
| 08 | revoked member, refreshed session | deny |
| 09 | expected staff/service flow with valid authorization | allow only designated operation |
| 10 | normal member attempts staff-only server route | deny |

Adapt cases for public data and explicitly documented cross-tenant sharing. Do not blanket deny public content. Check absence of mutation when API returns success with no affected rows. Record which endpoint, role, fixture, result and state verification were actually run. Destroy synthetic fixtures only in disposable environments, with explicit authorization for cleanup of persisted data.
