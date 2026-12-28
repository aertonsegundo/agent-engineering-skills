# Agent Engineering Skills

Evidence-first engineering gates for coding agents. Review architectural complexity, financial correctness, authorization and release readiness.

[Português](README.pt-BR.md) · [Evaluation guide](evals/README.md) · [Contributing](CONTRIBUTING.md)

## Skills

| Skill | What it does | Upstream |
| --- | --- | --- |
| [Architecture Fit Gate](skills/architecture-fit-gate/SKILL.md) | Requires a demonstrated problem and evidence before adding architectural complexity. | [Original](https://github.com/aertonsegundo/architecture-fit-gate) |
| [Payment Systems Correctness](skills/payment-systems-correctness/SKILL.md) | Examines ledger integrity, idempotency, concurrency, webhooks and reconciliation. | [Original](https://github.com/aertonsegundo/payment-systems-correctness) |
| [Supabase RLS Audit](skills/supabase-rls-audit/SKILL.md) | Verifies authorization boundaries across RLS, RPC, views, Storage and privileged clients. | Authored here |
| [Production Readiness Gate](skills/production-readiness-gate/SKILL.md) | Produces a scoped go/no-go decision using relevant release evidence. | Authored here |

The two upstream skills retain their original Portuguese instructions. The two newly authored skills use English instructions. They are designed to work with Claude Code, Codex and compatible agents that support the Agent Skills format. See each skill's SKILL.md and references for activation criteria and limitations.

## Install

Clone this repository or download its ZIP and open a terminal in the extracted folder. Python 3.10+ is required only for the optional installer; the skills themselves have no runtime dependencies.

```bash
python3 scripts/install.py --target claude --dry-run
python3 scripts/install.py --target claude
python3 scripts/install.py --target codex
```

Install a single skill by adding `--skill architecture-fit-gate`, `--skill payment-systems-correctness`, `--skill supabase-rls-audit` or `--skill production-readiness-gate`.
Use `--dest /path/to/skills` for another Agent Skills-compatible directory. Existing skill paths are never overwritten; review and remove or back them up yourself before updating. Restart the agent or open a new session, then invoke the installed skill by name.

Prefer a project-local setup? Copy the desired folder from `skills/` to the project's skill directory instead, following your agent's configuration.

## Verify

```bash
python3 scripts/verify.py
python3 -m unittest discover -s tests -v
```

The manifest pins the upstream commits and Git blob hashes and records the locally authored skills; integrity checks verify exact files, licenses and required metadata. Installer tests cover dry runs, existing installations and directory selection. The [evaluation guide](evals/README.md) includes model evaluation scenarios and expected behavior. An [exploratory pilot](evals/reports/2026-12-28-pilot.md) matched 4/4 cases both with and without the skills; no accuracy benefit was established.

## Example

**Architecture:** "Our MVP has 50 users and a single database. Should we introduce Kafka?" The gate should request evidence and identify a simpler solution before accepting infrastructure.

**Payments:** "Two withdrawals can read the same balance and update it outside a transaction." The gate should distinguish proven evidence from hypotheses, identify double-spend risk, and require a safe invariant and reproducible test.

## Maintenance

The two original repositories remain authoritative for their initial skill content. This bundle contains byte-for-byte snapshots plus two original skills maintained here; `manifest.json` records provenance and integrity. Changes should be reviewed in the original repository or explicitly versioned here, with new hashes and evaluation results. Never copy proprietary, customer, government or personal data into this repository.

## Roadmap

Next proposal, not yet implemented: data pipeline reliability checks. Please open an issue with a concrete failure case rather than creating overlapping skills.

## License

MIT. See [LICENSE](LICENSE) and the license preserved with each upstream skill.
