# Agent Engineering Skills

Gates de engenharia baseados em evidências para agentes de programação. O objetivo é evitar complexidade sem necessidade e identificar falhas financeiras antes de produção.

[English](README.md) · [Avaliação](evals/README.md)

| Skill | Função |
| --- | --- |
| [Architecture Fit Gate](skills/architecture-fit-gate/SKILL.md) | Exige problema comprovado e evidência antes de adicionar complexidade arquitetural. |
| [Payment Systems Correctness](skills/payment-systems-correctness/SKILL.md) | Analisa ledger, idempotência, concorrência, webhooks, saques e conciliação. |

Compatíveis com Claude Code, Codex e agentes que leem o formato Agent Skills. As skills e referências são preservadas em português, sem mudanças.

## Instalação

Clone o repositório ou baixe o ZIP e abra o terminal dentro da pasta. Python 3.10+ é necessário apenas para o instalador opcional.

```bash
python3 scripts/install.py --target claude --dry-run
python3 scripts/install.py --target claude
python3 scripts/install.py --target codex
```

Para instalar uma única skill, use `--skill architecture-fit-gate` ou `--skill payment-systems-correctness`. Para escolher outro diretório, use `--dest /caminho/skills`. O instalador não sobrescreve instalações existentes. Reinicie o agente ou abra uma nova sessão.

## Validação

```bash
python3 scripts/verify.py
python3 -m unittest discover -s tests -v
```

O manifesto registra o commit de origem e o hash Git de cada arquivo. Os testes verificam integridade e comportamento do instalador. Os cenários de avaliação em `evals/` ainda precisam ser executados em modelos para medir qualidade real; não representam resultados simulados ou garantidos.

## Próximos passos

- Gate de prontidão para produção.
- Auditoria Supabase/RLS.
- Confiabilidade de pipelines de dados.

Essas são propostas, não skills já implementadas. O objetivo é desenvolver funcionalidades úteis com feedback real da comunidade. Nenhum código comercial ou governamental foi incluído.

Licença MIT. Consulte [LICENSE](LICENSE).
