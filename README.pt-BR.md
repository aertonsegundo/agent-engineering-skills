# Agent Engineering Skills

Gates de engenharia baseados em evidências para agentes de programação: arquitetura, correção financeira, autorização e prontidão para produção.

[English](README.md) · [Avaliação](evals/README.md)

| Skill | Função |
| --- | --- |
| [Architecture Fit Gate](skills/architecture-fit-gate/SKILL.md) | Exige problema comprovado e evidência antes de adicionar complexidade arquitetural. |
| [Payment Systems Correctness](skills/payment-systems-correctness/SKILL.md) | Analisa ledger, idempotência, concorrência, webhooks, saques e conciliação. |
| [Supabase RLS Audit](skills/supabase-rls-audit/SKILL.md) | Audita autorização por RLS, RPC, views, Storage e clientes privilegiados. |
| [Production Readiness Gate](skills/production-readiness-gate/SKILL.md) | Decide go/no-go para uma versão com evidências de prontidão. |

Compatíveis com Claude Code, Codex e agentes que leem o formato Agent Skills. As duas skills originais foram preservadas em português; as duas novas usam instruções em inglês.

## Instalação

Clone o repositório ou baixe o ZIP e abra o terminal dentro da pasta. Python 3.10+ é necessário apenas para o instalador opcional.

```bash
python3 scripts/install.py --target claude --dry-run
python3 scripts/install.py --target claude
python3 scripts/install.py --target codex
```

Para instalar uma única skill, use `--skill architecture-fit-gate` ou `--skill payment-systems-correctness`, `--skill supabase-rls-audit` e `--skill production-readiness-gate`. Para escolher outro diretório, use `--dest /caminho/skills`. O instalador não sobrescreve instalações existentes. Reinicie o agente ou abra uma nova sessão.

## Validação

```bash
python3 scripts/verify.py
python3 -m unittest discover -s tests -v
```

O manifesto registra o commit de origem e o hash Git de cada arquivo. Os testes verificam integridade e comportamento do instalador. O [piloto exploratório](evals/reports/2026-12-28-pilot.md) acertou 4/4 casos com e sem as skills; não demonstra ganho de precisão. Os demais cenários e as avaliações no Claude Code e no Codex CLI ainda estão pendentes.

## Próximos passos

- Confiabilidade de pipelines de dados.

Essa é uma proposta, não uma skill já implementada. O objetivo é desenvolver funcionalidades úteis com feedback real da comunidade. Nenhum código comercial ou governamental foi incluído.

Licença MIT. Consulte [LICENSE](LICENSE).
